#!/usr/bin/env python3
"""Build a private AX53 EU v1 primary-slot UBI file from local OpenWrt outputs."""
import argparse
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

TOOLS = Path("staging_dir/host/bin").resolve()
BIN = Path("bin/targets/qualcommax/ipq50xx")
LAYOUT = Path(__file__).with_name("primary.ini").resolve()
PEB = 131072
LEB = PEB - 4096
# Reserved LEBs, volume type, name, autoresize flag.
VOLUMES = [(48, 2, b"kernel", 0), (112, 1, b"rootfs", 0), (1, 1, b"rootfs_data", 1)]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nodes(blob):
    """Read inline properties from a locally built flattened device tree."""
    magic, total, pos, strings = struct.unpack_from(">4I", blob)
    require(magic == 0xd00dfeed and total == len(blob), "Invalid FIT/DTB")
    tree = {}
    path = []
    while pos < total:
        token, = struct.unpack_from(">I", blob, pos)
        pos += 4
        if token == 1:
            end = blob.index(0, pos)
            path.append(blob[pos:end].decode())
            pos = (end + 4) & ~3
            require("/".join(path) not in tree, "Duplicate FDT node")
            tree["/".join(path)] = {}
        elif token == 2:
            path.pop()
        elif token == 3:
            length, key = struct.unpack_from(">II", blob, pos)
            pos += 8
            key += strings
            name = blob[key:blob.index(0, key)].decode()
            tree["/".join(path)][name] = blob[pos:pos + length]
            pos = (pos + length + 3) & ~3
        elif token == 9:
            return tree
        else:
            require(token == 4, "Unknown FDT token")
    raise ValueError("Missing FDT end")


def check_fit(blob):
    tree = nodes(blob)
    config = tree["/configurations/config@mp02.1"]
    for role in ("kernel", "fdt"):
        name = role + "-1"
        require(config[role] == name.encode() + b"\0", "Unexpected FIT " + role)
        key = "/images/" + name
        data = tree[key]["data"]
        hashes = {v["algo"]: v["value"] for k, v in tree.items() if k.startswith(key + "/hash")}
        require(hashes == {b"crc32\0": struct.pack(">I", zlib.crc32(data)),
                           b"sha1\0": hashlib.sha1(data).digest()}, "Bad FIT hashes for " + role)
    kernel = tree["/images/kernel-1"]
    require(kernel["arch"] == b"arm64\0" and kernel["compression"] == b"lzma\0"
            and kernel["load"] == kernel["entry"] == struct.pack(">I", 0x41000000),
            "Wrong kernel architecture, compression or address")

    dt = nodes(tree["/images/fdt-1"]["data"])
    require(b"tplink,archer-ax53-v1" in dt[""]["compatible"].split(b"\0"), "Wrong board")
    require(dt["/chosen"]["bootargs-override"] ==
            b"ubi.mtd=rootfs root=/dev/ubiblock0_1 rootfstype=squashfs rootwait coherent_pool=512K\0",
            "Wrong NAND boot arguments")
    bus = "/soc@0/spi@79b0000"
    flash = bus + "/flash@0"
    require(dt[bus]["status"] == dt["/soc@0/dma-controller@7984000"]["status"] == b"okay\0",
            "NAND controller or DMA disabled")
    require(dt[flash]["nand-ecc-strength"] == struct.pack(">I", 4) and
            dt[flash]["nand-ecc-step-size"] == struct.pack(">I", 512), "Unexpected ECC geometry")
    parts = flash + "/partitions"
    layout = [v for k, v in dt.items() if k.startswith(parts + "/")]
    require(len(layout) == 17 and dt[parts]["compatible"] == b"fixed-partitions\0", "Partition map")
    end = 0
    for i, props in enumerate(layout):
        start, size = struct.unpack(">II", props["reg"])
        require(start == end and size > 0 and size % PEB == 0, "Invalid NAND bounds")
        require(("read-only" in props) == (i != 11), f"Wrong write protection on MTD{i}")
        if i == 11:
            require((props["label"], start, size) == (b"rootfs\0", 0x640000, 0x2a00000),
                    "Wrong primary slot")
        end += size
    require(end == 128 << 20, "Expected 128 MiB of NAND")


def check_rootfs(path, art):
    def read(name):
        return subprocess.check_output([TOOLS / "unsquashfs4", "-cat", path, name])

    require(len(art) == 0x100000, "Expected this unit's 1 MiB ART")
    for chip, offset in (("IPQ5018", 0x1000), ("QCN6122", 0x26800)):
        board = read(f"lib/firmware/ath11k/{chip}/hw1.0/board.bin")
        require(board == art[offset:offset+0x20000], "ART mismatch for " + chip)
    require(b"ax53_caldata()" in read("etc/hotplug.d/firmware/11-ath11k-caldata"),
            "Missing factory calibration handler")
    require(read("lib/upgrade/platform.sh").count(b"AX53 v1: NAND upgrades disabled") == 2,
            "Missing upgrade guards")


def check_ubi(image, payloads):
    def crc(data):
        return zlib.crc32(data) ^ 0xffffffff

    def check_crc(data):
        require(crc(data[:-4]) == int.from_bytes(data[-4:], "big"), "UBI header or record CRC")

    require(0 < len(image) <= 0x2a00000 and not len(image) % PEB, "Invalid UBI size")
    tables = []
    chunks = [[], []]
    for pos in range(0, len(image), PEB):
        block = image[pos:pos+PEB]
        ec, vid, data = block[:64], block[2048:2112], block[4096:]
        check_crc(ec)
        check_crc(vid)
        require(ec[:5] == b"UBI#\x01" and vid[:5] == b"UBI!\x01" and
                struct.unpack_from(">II", ec, 16) == (2048, 4096), "Invalid UBI geometry")
        volume, index = struct.unpack_from(">II", vid, 8)
        if volume == 0x7fffefff:
            require(index == len(tables), "Invalid layout index")
            tables.append(data[:128*172])
            continue
        require(volume in (0, 1) and index == len(chunks[volume]) and
                vid[5] == VOLUMES[volume][1], "Unexpected UBI block")
        if volume == 0:
            length = min(LEB, len(payloads[0]) - index * LEB)
            require(length > 0 and int.from_bytes(vid[20:24], "big") == length and
                    int.from_bytes(vid[32:36], "big") == crc(data[:length]), "Static kernel CRC")
        chunks[volume].append(data)

    require(len(tables) == 2 and tables[0] == tables[1], "Volume table mismatch")
    for i in range(128):
        record = tables[0][172*i:172*(i+1)]
        check_crc(record)
        size = int.from_bytes(record[:4], "big")
        if i < len(VOLUMES):
            require((size, record[12], record[16:144].rstrip(b"\0"), record[144]) == VOLUMES[i],
                    f"Unexpected layout for volume {i}")
        else:
            require(size == 0, "Extra UBI volume")
    for blocks, raw in zip(chunks, payloads):
        require(b"".join(blocks) == raw + b"\xff" * (-len(raw) % LEB), "Payload mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("art", type=Path, help="Verified ART.bin from this unit")
    parser.add_argument("output", type=Path, help="New private directory outside the build tree")
    args = parser.parse_args()
    out = args.output.resolve()
    require(Path.cwd() not in (out, *out.parents) and not out.exists(), "Use a new sibling directory")
    os.umask(0o077)
    payloads = []
    for i, suffix in enumerate(("uImage.itb", "squashfs-rootfs.bin")):
        files = list(BIN.glob("*-tplink_archer-ax53-v1-" + suffix))
        require(len(files) == 1, "Expected exactly one AX53 v1 " + suffix)
        limit = VOLUMES[i][0]
        size = files[0].stat().st_size
        require(0 < size <= limit * LEB, "Volume size exceeded or empty input: " + suffix)
        print(f"{suffix}: {size} bytes, {(size + LEB - 1) // LEB}/{limit} LEBs")
        payloads.append(files[0].read_bytes())
    check_fit(payloads[0])
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp)
        (folder / "kernel.itb").write_bytes(payloads[0])
        (folder / "rootfs.squashfs").write_bytes(payloads[1])
        check_rootfs(folder / "rootfs.squashfs", args.art.read_bytes())
        subprocess.run([TOOLS / "ubinize", "-p", str(PEB), "-m", "2048", "-s", "2048",
                        "-o", "primary.ubi", LAYOUT], cwd=folder, check=True)
        image = (folder / "primary.ubi").read_bytes()
        check_ubi(image, payloads)
        with (folder / "SHA256SUMS").open("x") as sums:
            for name in ("kernel.itb", "rootfs.squashfs", "primary.ubi"):
                digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()
                print(f"{digest}  {name}", file=sums)
        out.mkdir(mode=0o700)
        for file in folder.iterdir():
            file.rename(out / file.name)
    print(f"Verified private UBI candidate in {out}. Offline testing only.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, struct.error, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Cannot build AX53 image: {error}")
