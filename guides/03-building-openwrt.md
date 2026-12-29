# 03 · Building OpenWrt

[Guide index](README.md) · [Previous: Backup and recovery checks](02-backup-and-recovery.md)

**Goal:** produce a private AX53 EU v1 initramfs FIT with LuCI, both Wi-Fi firmware files and NSS support. The test image disables NAND access. It cannot be used for installation.

For a [NAND build](05-nand-installation.md), use only the shared source preparation below. For an [existing installation and a ready-made sysupgrade package](07-sysupgrade.md), skip this guide.

The earlier profile built locally. We checked the current patches, configuration and calibration preparation against local copies of the pinned repositories. The corrected UART mapping worked on a [separate diagnostic boot](../nss/persistence/README.md#uart-receive-routing-after-boot). A full rebuild from an empty cache and a boot of the exact profile below remain pending.

## Prepare a Linux build environment

Build as a non-root user on a case-sensitive Linux filesystem. Install the [OpenWrt build prerequisites](https://openwrt.org/docs/guide-developer/toolchain/install-buildsystem), Python 3.9 or later, GNU tar, zstd and `fdtget` (Debian package `device-tree-compiler`). Choose a path without spaces.

Start in the root of this fork. The preparation script stamps the [AX53-NSS version](../nss/README.md#ax53-nss-version) in the display templates of the build tree. The example expects a verified sibling directory named `ax53-backup` and creates a new sibling called `ax53-build`. Keep the backup, build tree and resulting FIT private. Only the TFTP test needs ART at build time. The NAND build reads calibration directly on the router. Keep a verified backup before any NAND write.

Here is the expected directory layout. Run the following build blocks in the **same terminal** so that `PORT` remains set.

```text
working-directory/
  experimental-openwrt-archer-ax53-nss/   start here
  ax53-backup/ART.bin                     required only for the RAM build
  ax53-build/                             created below for RAM
  ax53-nand-build/                        alternative for guide 05
```

## Prepare the pinned source and feeds

Run the following block in a fresh Bash shell at the fork root. For guide 05 only, change `BUILD=ax53-build` to `BUILD=ax53-nand-build` before running it. Stop at the first error. The patches in `nss/patches/` are for the NSS tree. The top-level `patches/` directory and `scripts/apply-to-openwrt.sh` belong to the separate original port. Do not mix the series.

```sh
set -eu
PORT="$PWD/nss"
cd ..
BUILD=ax53-build
mkdir -m 700 "$BUILD"
cd "$BUILD"
git init -q
git fetch --depth=1 https://github.com/kuncy7/openwrt-nss-edma.git 519cb93863b997c3e08ddaaa249fa5013d111fb6
git checkout -q --detach FETCH_HEAD
git apply --check "$PORT"/patches/*.patch
git apply "$PORT"/patches/*.patch

grep -E '^src-git (nss|packages|luci) ' feeds.conf.default > feeds.conf
mkdir -p feeds
checkout_feed() {
    git init -q "feeds/$1"
    git -C "feeds/$1" fetch --depth=1 "$2" "$3"
    git -C "feeds/$1" checkout -q --detach FETCH_HEAD
}
checkout_feed packages https://github.com/openwrt/packages.git 2cdd21341ffaff7d5c3f77776962ab0100c2267f
checkout_feed luci https://github.com/openwrt/luci.git c36cec6b1bb77b211c249b8506e0f0831d639ffd
checkout_feed nss https://github.com/kuncy7/nss-packages.git 8f066ac3d502199a7b073b4295add18d4b400c70
./scripts/feeds update -i packages luci nss
./scripts/feeds install -a -p nss
./scripts/feeds install luci-light
```

**Branch here.** For a NAND build, continue at [guide 05, apply the NAND patches](05-nand-installation.md#apply-the-nand-patches). For a temporary TFTP boot, continue below.

## Build the initramfs profile

Run inside `ax53-build`. This image cannot read the router's NAND, so it needs the ART file from [your verified backup](02-backup-and-recovery.md#capture-and-verify). Never use someone else's ART or publish the resulting FIT.

```sh
ART="$PORT/../../ax53-backup/ART.bin"
test -f "$ART"
cp "$PORT/ax53.config" .config
make defconfig
if ! grep -Fx -f .config "$PORT/ax53.config" | cmp - "$PORT/ax53.config"; then
    echo 'Profile changed during defconfig. Check the pinned feeds and .config.' >&2
    exit 1
fi
make -j4 download
python3 "$PORT/prepare-wifi.py" "$ART"
make -j4
```

The helper stamps the [fork version](../nss/README.md#ax53-nss-version) once and checks the ART size, calibration headers and checksums, and the downloaded ath11k archive. It refuses to merge an existing `files/` overlay. If compilation fails after the helper succeeds, retry only the failed build with `make -j1 V=s`.

## Identify the result

Run this in `ax53-build` after a successful build. Check for a single FIT and verify that the configuration used in guide 04 selects the expected kernel and AX53 device tree. Stop if the block exits without printing the byte count and CRC32.

```sh
set -eu
set -- bin/targets/qualcommax/ipq50xx/*archer-ax53-v1*initramfs*.itb
test "$#" -eq 1
test -f "$1"
config=/configurations/config@mp02.1
test "$(fdtget -t s "$1" "$config" kernel)" = kernel-1
test "$(fdtget -t s "$1" "$config" fdt)" = fdt-1
test "$(fdtget -t s "$1" /images/kernel-1 arch)" = arm64
test "$(fdtget -t x "$1" /images/kernel-1 load)" = 41000000
fdtget -t s "$1" /images/fdt-1 description | grep -F 'tplink_archer-ax53-v1'
python3 - "$1" <<'PY'
import pathlib, sys, zlib
image = pathlib.Path(sys.argv[1])
data = image.read_bytes()
if data[:4].hex() != "d00dfeed" or int.from_bytes(data[4:8], "big") != len(data):
    raise SystemExit("Unexpected FIT header or size")
print(image)
print(f"Bytes: {len(data)}   CRC32: {zlib.crc32(data):08x}")
PY
```

Keep the FIT path, byte count and CRC32 next to your UART terminal for guide 04. Record the `AX53-NSS v…` line printed by the preparation script too. They vary with the build and calibration. These checks cover the FIT metadata and file size. Only a hardware test can confirm a successful boot.

## References

- [Pinned repositories, feeds and patch notes](../nss/README.md#source-revisions)
- [kuncy7's IPQ50xx NSS integration](https://github.com/kuncy7/openwrt-nss-edma/blob/519cb93863b997c3e08ddaaa249fa5013d111fb6/README.ipq50xx.md)
- [Board configuration](../nss/ax53.config) · [Calibration helper](../nss/prepare-wifi.py) · [ART offsets](../docs/HARDWARE.md#native-calibration)

**Next:** [04 · Booting OpenWrt](04-booting-openwrt.md) · [Troubleshooting](troubleshooting.md)
