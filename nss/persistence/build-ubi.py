#!/usr/bin/env python3
"""Package AX53 EU v1 NAND images using on-device ART calibration."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import struct
import subprocess
import tarfile
import tempfile
import zlib

TOOLS = Path("staging_dir/host/bin").resolve()
BIN = Path("bin/targets/qualcommax/ipq50xx")
PEB = 131072
LEB = PEB - 4096
# Match the installed validator's payload limits. UBI allocates only the LEBs needed.
MAX_LEBS = (48, 112)  # kernel, SquashFS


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


def check_fit(blob, *, installer=False):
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
    bootargs = (b"coherent_pool=512K ax53_install=1" if installer else
                b"ubi.mtd=rootfs root=/dev/ubiblock0_1 rootfstype=squashfs rootwait coherent_pool=512K")
    require(dt["/chosen"]["bootargs-override"] == bootargs + bytes(1), "Wrong boot arguments")
    primary = b"ax53-stock" if installer else b"rootfs"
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
            require((props["label"], start, size) == (primary + bytes(1), 0x640000, 0x2a00000),
                    "Wrong primary slot")
        end += size
    require(layout[9]["label"] == b"audit-ART\0" and
            struct.unpack(">II", layout[9]["reg"]) == (0x4c0000, 0x100000), "Wrong ART partition")
    require(end == 128 << 20, "Expected 128 MiB of NAND")
    require(layout[7]["label"] == b"audit-APPSBLENV\0" and
            layout[12]["label"] == b"audit-rootfs_1\0" and
            struct.unpack(">II", layout[12]["reg"]) == (0x3040000, 0x2a00000), "Wrong secondary slot or environment")
    return kernel["data"]


def check_package_manager(read):
    menu = read("usr/share/luci/menu.d/luci-app-package-manager.json")
    require(b'admin/system/package-manager' in menu, "Missing LuCI Software menu")
    feeds = read("etc/apk/repositories.d/distfeeds.list").splitlines()
    require(any(line.endswith(b"/luci/packages.adb") and not line.startswith(b"#") for line in feeds),
            "Missing LuCI package repository")
    require(not any(b"/nss/packages.adb" in line for line in feeds), "Unexpected NSS package repository")


def check_rootfs(path):
    def read(name):
        return subprocess.check_output([TOOLS / "unsquashfs4", "-cat", path, name])

    check_package_manager(read)

    # Never follow board.bin links on the build host. Check the actual SquashFS entries.
    listing = subprocess.check_output([TOOLS / "unsquashfs4", "-lln", path], text=True)
    entries = [line.split("squashfs-root/", 1)[1] for line in listing.splitlines()
               if "squashfs-root/" in line]
    for chip in ("IPQ5018", "QCN6122"):
        prefix = f"lib/firmware/ath11k/{chip}/hw1.0/"
        link = f"{prefix}board.bin -> /tmp/ax53-boards/{chip}.bin"
        require([entry for entry in entries if entry.startswith(prefix + "board.bin")] == [link],
                "Expected a runtime board link for " + chip)
        require(not any(entry.startswith(prefix + "cal-") for entry in entries),
                "Refusing preinstalled calibration for " + chip)
    board = read("lib/firmware/ath11k/IPQ5018/hw1.0/board-2.bin")
    require(hashlib.sha256(board).hexdigest() ==
            "dfc1f2246d65385bf30a414d140e1b6e1ef60b57ea13e3b14f0c8cda25eac9ca",
            "Wrong generic IPQ5018 board database")
    for directory, name in (("functions", "ax53-art.sh"), ("preinit", "08_ax53_boards")):
        require(read(f"lib/{directory}/{name}") == Path(__file__).with_name(name).read_bytes(),
                "Missing or stale runtime ART handler: " + name)
    require(b"ax53_caldata()" in read("etc/hotplug.d/firmware/11-ath11k-caldata"),
            "Missing factory calibration handler")
    # Use the version in the compiled system even if the checkout has moved on.
    release = read("etc/openwrt_release").decode().splitlines()
    description = next((line for line in release if line.startswith("DISTRIB_DESCRIPTION=")), "")
    match = re.search(r" / AX53-NSS v([0-9]+\.[0-9]+\.[0-9]+(?:-dev\+(?:[0-9a-f]{8}(?:\.dirty)?|local))?)'$",
                      description)
    require(match, "Missing or invalid AX53 build version")
    version = match.group(1)
    label = f"AX53-NSS v{version}"
    require(label in (line.strip() for line in read("etc/banner").decode().splitlines())
            and f' / {label}"' in read("usr/lib/os-release").decode(), "Inconsistent AX53 build version")
    # These are the three generic scripts from the validated build, independent of ART.
    expected = {
        "lib/upgrade/platform.sh": "6adb22855b3b765d1acc273470a7ee8ad41400dbd7136076b002daf9fb8e1ab8",
        "lib/upgrade/nand.sh": "256a3e9212e73f65f9bf81d0b003d1bb4e44aea2e5ff2c8d63620ec8af1459b0",
        "sbin/sysupgrade": "4e05ecd976caadafd0d169e1a592a0d2a4b365f8922099e660fca927fa57e6a4",
    }
    for name, digest in expected.items():
        require(hashlib.sha256(read(name)).hexdigest() == digest,
                f"Unexpected {name}. Check the pinned sources and patch 0004.")
    require("DISTRIB_TARGET='qualcommax/ipq50xx'" in release, "Wrong target")
    require("DISTRIB_RELEASE='SNAPSHOT'" in release, "Wrong release")
    revision = next((line.split("=", 1)[1].strip("'") for line in release
                     if line.startswith("DISTRIB_REVISION=")), None)
    require(revision, "Missing build revision")
    return revision, version


def check_ubi(image, payloads, volumes):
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
                vid[5] == volumes[volume][1], "Unexpected UBI block")
        chunks[volume].append(data)

    require(len(tables) == 2 and tables[0] == tables[1], "Volume table mismatch")
    for i in range(128):
        record = tables[0][172*i:172*(i+1)]
        check_crc(record)
        size = int.from_bytes(record[:4], "big")
        if i < len(volumes):
            require((size, record[12], record[16:144].rstrip(b"\0"), record[144]) == volumes[i],
                    f"Unexpected layout for volume {i}")
        else:
            require(size == 0, "Extra UBI volume")
    for blocks, raw in zip(chunks, payloads):
        require(b"".join(blocks) == raw + b"\xff" * (-len(raw) % LEB), "Payload mismatch")


def build_upgrade(folder, payloads, revision, version):
    """Package one pair of payloads for first installation and later upgrades."""
    board = "tplink_archer-ax53-v1"
    name = f"openwrt-ax53-v1-nss-v{version}-sysupgrade.bin"
    archive = folder / name
    scripts = Path.cwd() / "scripts"
    epoch = struct.unpack_from("<I", payloads[1], 8)[0]
    env = dict(PATH=f"{TOOLS}:/usr/bin:/bin", TMPDIR=str(folder), TOPDIR=str(Path.cwd()),
               SOURCE_DATE_EPOCH=str(epoch))

    def run(*cmd, **kwargs):
        subprocess.run(cmd, check=True, cwd=folder, env=env, **kwargs)

    # sysupgrade-tar.sh pads SquashFS to a KiB boundary. Use those exact bytes in UBI.
    run("sh", scripts / "sysupgrade-tar.sh", "--board", board, "--kernel", "kernel.itb",
        "--rootfs", "rootfs.squashfs", name)
    kernel, root = payloads
    root += bytes(-len(root) % 1024)
    require(len(root) <= MAX_LEBS[1] * LEB, "Padded SquashFS exceeds the upgrade limit")
    meta = {
        "metadata_version": "1.1", "compat_version": "1.0",
        "supported_devices": ["tplink,archer-ax53-v1"],
        "version": {"dist": "OpenWrt", "version": "SNAPSHOT", "revision": revision,
                    "target": "qualcommax/ipq50xx", "board": board},
        "ax53": {"version": version, "calibration": "runtime-art-v1",
                 "kernel": hashlib.sha256(kernel).hexdigest(),
                 "root": hashlib.sha256(root).hexdigest()},
    }
    run(TOOLS / "fwtool", "-I", "-", name, input=(json.dumps(meta) + "\n").encode())
    require(json.loads(subprocess.check_output([TOOLS / "fwtool", "-i", "-", archive])) == meta,
            "Firmware metadata mismatch")
    prefix = "sysupgrade-" + board
    members = {"CONTROL": f"BOARD={board}\n".encode(), "kernel": kernel, "root": root}
    with tarfile.open(archive) as tar:
        require(tar.getnames() == [prefix] + [prefix + "/" + key for key in members],
                "Unexpected archive layout")
        for key, data in members.items():
            require(tar.extractfile(prefix + "/" + key).read() == data, "Mismatch in " + key)

    (folder / "rootfs.squashfs").write_bytes(root)
    run("sh", scripts / "ubinize-image.sh", "--kernel", "kernel.itb", "--rootfs",
        "rootfs.squashfs", "primary.ubi", "-p", str(PEB), "-m", "2048", "-s", "2048")

    def blocks(size):
        return (size + LEB - 1) // LEB

    # The pinned generator starts rootfs_data at 1 MiB and sets autoresize.
    volumes = [(blocks(len(kernel)), 1, b"kernel", 0), (blocks(len(root)), 1, b"rootfs", 0),
               (blocks(1 << 20), 1, b"rootfs_data", 1)]
    check_ubi((folder / "primary.ubi").read_bytes(), [kernel, root], volumes)
    return name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory outside the build tree")
    parser.add_argument("--sysupgrade", action="store_true", required=True,
                        help="Require patch 0004 and build dynamic UBI plus a sysupgrade archive")
    args = parser.parse_args()
    out = args.output.resolve()
    require(Path.cwd() not in (out, *out.parents) and not out.exists(), "Use a new sibling directory")
    os.umask(0o077)
    payloads = []
    for i, suffix in enumerate(("uImage.itb", "squashfs-rootfs.bin")):
        files = list(BIN.glob("*-tplink_archer-ax53-v1-" + suffix))
        require(len(files) == 1, "Expected exactly one AX53 v1 " + suffix)
        limit = MAX_LEBS[i]
        size = files[0].stat().st_size
        require(0 < size <= limit * LEB, "Volume size exceeded or empty input: " + suffix)
        print(f"{suffix}: {size} bytes, {(size + LEB - 1) // LEB}/{limit} LEBs")
        payloads.append(files[0].read_bytes())
    check_fit(payloads[0])
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp)
        (folder / "kernel.itb").write_bytes(payloads[0])
        (folder / "rootfs.squashfs").write_bytes(payloads[1])
        identity = check_rootfs(folder / "rootfs.squashfs")
        archive = build_upgrade(folder, payloads, *identity)
        outputs = ["primary.ubi", archive]
        with (folder / "SHA256SUMS").open("x") as sums:
            for name in outputs:
                digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()
                print(f"{digest}  {name}", file=sums)
        out.mkdir(mode=0o700)
        for name in outputs + ["SHA256SUMS"]:
            (folder / name).rename(out / name)
    print(f"Verified NAND build outputs in {out}. No device was modified.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, struct.error, tarfile.TarError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Cannot build AX53 image: {error}")
