#!/usr/bin/env python3
"""Prepare a private Wi-Fi overlay in a fresh, patched AX53 v1 build tree."""
from functools import reduce
from hashlib import sha256
from operator import xor
from pathlib import Path
import shutil
import struct
import subprocess
import sys

if len(sys.argv) != 2:
    sys.exit("Usage: python3 prepare-wifi.py /private/path/ART.bin")
if Path("files").exists():
    sys.exit("Refusing to merge an existing files/ overlay. Use a fresh checkout.")
config = Path(".config").read_text().splitlines()
nand = "CONFIG_TARGET_ROOTFS_SQUASHFS=y" in config
ram = "CONFIG_TARGET_ROOTFS_INITRAMFS=y" in config
if ram == nand:
    sys.exit("Select exactly one AX53 profile (initramfs or SquashFS).")
for option in ("TARGET_qualcommax_ipq50xx_DEVICE_tplink_archer-ax53-v1", "ATH11K_NSS_SUPPORT"):
    if f"CONFIG_{option}=y" not in config:
        sys.exit(f"Missing CONFIG_{option}")
target = Path("target/linux/qualcommax")
dts = (target / "dts/ipq5018-archer-ax53-v1.dts").read_text()
hotplug = (target / "ipq50xx/base-files/etc/hotplug.d/firmware/11-ath11k-caldata").read_text()
if nand != ("ubi.mtd=rootfs " in dts) or nand != ("ax53_caldata()" in hotplug):
    sys.exit("AX53 build configuration and NAND patch do not match.")

art = Path(sys.argv[1]).read_bytes()
if len(art) != 0x100000:
    sys.exit("Expected a 1 MiB raw ART partition without OOB bytes.")
files = {}
for chip, offset, bus in (("IPQ5018", 0x1000, "c000000"), ("QCN6122", 0x26800, "b00a040")):
    block = art[offset:offset+0x20000]
    if block[:4] != bytes.fromhex("01000404") or reduce(xor, struct.unpack("<65536H", block)) != 0xffff:
        sys.exit(f"Unexpected {chip} calibration header or checksum.")
    files[f"{chip}/hw1.0/board.bin"] = block
    # The NAND hotplug handler reads ART at runtime and assigns the radio MAC.
    # A preinstalled cal file would bypass it.
    if ram:
        files[f"{chip}/hw1.0/cal-ahb-{bus}.wifi.bin"] = block

archive = Path("dl/ath11k-firmware-2024.10.14~15f05012.tar.zst")
if not archive.is_file() or sha256(archive.read_bytes()).hexdigest() != (
        "e7a89d1570f32552ade539376181494724b5eafb31d00451ff2dcf5a2922a0cb"):
    sys.exit("Missing or unexpected ath11k archive. Check the source revision and make download.")
zstd = shutil.which("zstd") or "staging_dir/host/bin/zstd"
board = subprocess.check_output(["tar", "-I", zstd, "-xOf", str(archive),
                                 archive.name[:-8] + "/IPQ5018/hw1.0/board-2.bin"])
if not board.startswith(b"QCA-ATH11K-BOARD"):
    sys.exit("Unexpected upstream board database.")
files["IPQ5018/hw1.0/board-2.bin"] = board

Path("files").mkdir(mode=0o700)
for name, data in files.items():
    path = Path("files/lib/firmware/ath11k") / name
    path.parent.mkdir(parents=True, exist_ok=True)
    for parent in path.parents:
        if parent == Path("files"):
            break
        parent.chmod(0o755)
    path.write_bytes(data)
    path.chmod(0o600)
print("Wi-Fi overlay ready. Keep files/ and all resulting images private.")
