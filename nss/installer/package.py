#!/usr/bin/env python3
"""Verify the installer FIT and package the matching public files."""
import argparse
import hashlib
import lzma
from pathlib import Path
import re
import runpy
import stat
import struct
import zlib

HERE = Path(__file__).resolve().parent
NAND = runpy.run_path(str(HERE.parent / "persistence/build-ubi.py"))
require = NAND["require"]


def ram_files(kernel):
    """Read the embedded gzip/newc archive without extracting links onto the host."""
    raw = lzma.decompress(kernel, format=lzma.FORMAT_ALONE)
    require(0x41000000 + len(raw) < 0x44000000, "Kernel overlaps the FIT load address")
    for match in re.finditer(b"\x1f\x8b\x08", raw):
        gzip = zlib.decompressobj(31)
        try:
            data = gzip.decompress(raw[match.start():], 64 << 20)
        except zlib.error:
            continue
        if gzip.eof and data.startswith(b"070701") and b"ax53-art.sh" in data:
            break
    else:
        raise ValueError("Missing gzip initramfs")

    entries = {}
    pos = 0
    while data[pos:pos+6] == b"070701":
        fields = struct.unpack_from("6x" + "8s" * 13, data, pos)
        mode, size, length = (int(fields[i], 16) for i in (1, 6, 11))
        pos += 110
        name = data[pos:pos+length-1].decode().removeprefix("./").lstrip("/")
        if name == "TRAILER!!!":
            return entries
        pos = (pos + length + 3) & ~3
        require(name not in entries and pos + size <= len(data), "Invalid CPIO entry " + name)
        entries[name] = mode, data[pos:pos+size]
        pos = (pos + size + 3) & ~3
    raise ValueError("Incomplete initramfs")


def verify(fit, digest, version):
    kernel = NAND["check_fit"](fit, installer=True)
    require(len(fit) < 0x4a3e9000 - 0x44000000, "FIT reaches the U-Boot FDT area")
    files = ram_files(kernel)
    for name in files:
        require(not re.search(r"authorized_keys|_host_key|^etc/config/(wireless|network)$|"
                              r"^lib/firmware/ath11k/.*/cal-|\bART\.bin$|ax53-stock\.sha256", name),
                "Unexpected private or device-specific file " + name)
    NAND["check_package_manager"](lambda name: files[name][1])
    for chip in ("IPQ5018", "QCN6122"):
        mode, target = files[f"lib/firmware/ath11k/{chip}/hw1.0/board.bin"]
        require(stat.S_ISLNK(mode) and target.removesuffix(b"\0") == f"/tmp/ax53-boards/{chip}.bin".encode(),
                "Missing runtime board link for " + chip)
    for name in ("lib/functions/ax53-art.sh", "lib/preinit/08_ax53_boards"):
        expected = HERE.parent / "persistence" / Path(name).name
        require(files[name][1] == expected.read_bytes(), "Stale ART handler " + name)
    for tool in ("sysupgrade", "ubiattach", "ubimkvol", "ubirmvol", "ubiupdatevol",
                 "fwtool", "jsonfilter", "sha256sum", "hexdump", "mktemp"):
        require(any(name.endswith("/" + tool) for name in files), "Missing " + tool)
    platform = files["lib/upgrade/platform.sh"][1]
    require(b"ax53_factory_layout()" in platform and b"ax53-stock.sha256" in platform and
            b"CI_UBIPART=ax53-stock" in platform and b"ax53_v1_layout()" not in platform and
            b'[ "${digest%% *}" = ' + digest.encode() + b' ]' in platform,
            "Missing factory guard or incorrect sysupgrade SHA-256")
    for name, source in (
        ("lib/upgrade/platform.sh", "target/linux/qualcommax/ipq50xx/base-files"),
        ("lib/upgrade/nand.sh", "package/base-files/files"),
    ):
        require(files[name][1] == (Path(source) / name).read_bytes(), "Stale " + name)
    label = ("AX53-NSS stock installer RAM v" + version).encode()
    for name in ("etc/openwrt_release", "etc/banner", "usr/lib/os-release"):
        require(label in files[name][1], "Wrong installer version in " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    match = re.fullmatch(r"openwrt-ax53-v1-nss-v([0-9A-Za-z.+-]+)-sysupgrade\.bin", args.package.name)
    require(match, "Unexpected sysupgrade name")
    fits = list(NAND["BIN"].glob("*-tplink_archer-ax53-v1-initramfs-uImage.itb"))
    require(len(fits) == 1, "Expected one installer FIT")
    fit = fits[0].read_bytes()
    package = args.package.read_bytes()
    verify(fit, hashlib.sha256(package).hexdigest(), match.group(1))
    info = f"ax53-install.itb\nBytes: {len(fit)}\nCRC32: {zlib.crc32(fit):08x}\n"
    outputs = {
        "ax53-install.itb": fit,
        args.package.name: package,
        "stock-receipt.py": (HERE / "stock-receipt.py").read_bytes(),
        "README.md": (HERE / "README.md").read_bytes(),
        "TFTP.txt": info.encode(),
    }
    args.output.mkdir()
    with (args.output / "SHA256SUMS").open("x") as sums:
        for name, data in outputs.items():
            (args.output / name).write_bytes(data)
            print(f"{hashlib.sha256(data).hexdigest()}  {name}", file=sums)
    print(info, end="")


if __name__ == "__main__":
    main()
