# 05 · Build the NAND images

[Guide index](README.md) · [Previous: Booting OpenWrt](04-booting-openwrt.md)

**For a first installation from stock**, download the [complete workflow kit](../nss/sysupgrade/README.md#github-actions) and follow the [installer guide](../nss/installer/README.md). This page covers building the files yourself. The guide 03 FIT is for [TFTP testing](04-booting-openwrt.md) only.

## Storage on the test unit

The original TP-Link U-Boot loads the FIT from the primary 42 MiB partition named `rootfs` (MTD11). Linux mounts a read-only SquashFS system and a writable UBIFS overlay. Readbacks confirmed that the 16 other NAND ranges, including the secondary slot and factory data, remained unchanged.

The [primary slot](../nss/persistence/README.md#inside-the-primary-slot) uses three dynamic UBI volumes. OpenWrt may create an optional fourth volume, `provisioning`, on upgrade. The archive works with either volume count on a compatible installation.

## Build a primary-slot image

If you already have a trusted sysupgrade archive, [guide 07](07-sysupgrade.md) starts with checks on the installed system.

The build runs without a local ART file. The firmware reads calibration from the [read-only factory partition](../nss/sysupgrade/README.md#runtime-calibration) at boot. Keep a verified NAND backup for recovery.

### Prepare a clean tree

Start in the root of this fork. Follow [guide 03](03-building-openwrt.md#prepare-a-linux-build-environment) through **Prepare the pinned source and feeds** with `BUILD=ax53-nand-build`. Stop at **Branch here**. Stay in that terminal inside `ax53-nand-build` with `PORT` set. Skip the private RAM overlay.

### Apply the NAND patches

Guide 03 already applied patches 0001 and 0002. Apply the remaining two in order.

```sh
set -eu
test -f "$PORT/ax53.config"
git apply --check "$PORT/persistence/0003-ax53-v1-nand.patch"
git apply "$PORT/persistence/0003-ax53-v1-nand.patch"
git apply --check "$PORT/sysupgrade/0004-ax53-v1-sysupgrade.patch"
git apply "$PORT/sysupgrade/0004-ax53-v1-sysupgrade.patch"
```

[0003](../nss/persistence/0003-ax53-v1-nand.patch) selects the primary UBI root and protects every other range. [0004](../nss/sysupgrade/0004-ax53-v1-sysupgrade.patch) adds the AX53 upgrade checks and changes how the shared NAND helper reports write failures. Use a dedicated tree. A fresh system uses router defaults with a separate WAN, a LAN DHCP server and Wi-Fi initially disabled.

## Compile the NAND profile

```sh
sed -e 's/^CONFIG_TARGET_ROOTFS_INITRAMFS=y$/# CONFIG_TARGET_ROOTFS_INITRAMFS is not set/' \
    -e 's/^# CONFIG_TARGET_ROOTFS_SQUASHFS is not set$/CONFIG_TARGET_ROOTFS_SQUASHFS=y/' \
    "$PORT/ax53.config" > .config
make defconfig
grep -qx 'CONFIG_TARGET_ROOTFS_SQUASHFS=y' .config
grep -qx '# CONFIG_TARGET_ROOTFS_INITRAMFS is not set' .config
grep -qx 'CONFIG_ATH11K_NSS_SUPPORT=y' .config
grep -qx 'CONFIG_PACKAGE_luci-app-package-manager=y' .config
grep -qx '# CONFIG_FEED_nss is not set' .config
make -j4 download
python3 "$PORT/prepare-wifi.py" --nand
make -j4
```

Record the [version](../nss/README.md#ax53-nss-version) printed by the helper. It stamps the display templates once. If only the last build command fails, retry it with `make -j1 V=s`.

## Package the compiled images

Use a fresh output directory. The [builder](../nss/persistence/build-ubi.py) checks the board, firmware version, partition protections, ART hooks, upgrade scripts and payload hashes. It verifies both UBI volume tables and compares the embedded data to the archive.

```sh
python3 "$PORT/persistence/build-ubi.py" --sysupgrade ../ax53-upgrade
(cd ../ax53-upgrade && sha256sum -c SHA256SUMS)
```

### Dynamic profile

Expect two successful checks in `../ax53-upgrade`.

| File | Purpose |
| --- | --- |
| `openwrt-ax53-v1-nss-v<version>-sysupgrade.bin` | Update a compatible AX53-NSS installation using [guide 07](07-sysupgrade.md). |
| `primary.ubi` | Initial dynamic volume contents for offline inspection. Never upload to LuCI or the TP-Link web interface. |
| `SHA256SUMS` | Local manifest covering both outputs. The smaller CI artifact contains this archive and its checksum. |

### Build a matching installer

For a first installation, stay in the completed NAND tree and run the second build once. It modifies the disposable tree for RAM boot, applies patch 0005 and pins the exact sysupgrade archive. Use a fresh checkout for subsequent NAND builds. Keep the output directory new and outside the build tree.

```sh
JOBS=4 bash "$PORT/installer/build.sh" ../ax53-upgrade ../ax53-installer
(cd ../ax53-installer && sha256sum -c SHA256SUMS && cat TFTP.txt)
```

Follow the [installer guide](../nss/installer/README.md) using only the verified files in `ax53-installer`. Keep `primary.ubi` offline. It contains no backup or existing overlay.

## Installation checks

| Check | Evidence needed before any write |
| --- | --- |
| Board identity and boot selection | Matching revision, NAND geometry, partition offsets and known active slot |
| Backup and recovery | Two verified copies of this unit's backup, working UART and a tested recovery path |
| Live contents | Fresh read-only comparison with the latest known state, including both slots and factory data |
| Target isolation | The maintenance image exposes only the intended primary slot for writing and has no UBI attachment to it |
| Image identity | Board-specific kernel, device tree and SquashFS fit the planned volumes and match the build outputs |

The installer exposes MTD11 as `ax53-stock` and leaves it unattached until conversion. The private guide 03 initramfs disables NAND. Confirm which one booted before proceeding.

## How persistence was verified

On the installed system, these read-only commands identify the active storage and overlay.

```sh
cat /sys/class/ubi/ubi0/mtd_num
cat /sys/class/ubi/ubi0_2/name
grep -E ' /rom | /overlay ' /proc/mounts
df -h /overlay
```

Expect MTD11, `rootfs_data`, read-only SquashFS and writable UBIFS on the tested unit. The [reboot checks](../nss/persistence/README.md#settings-and-reboot-checks) confirmed that two LuCI upgrades and a later SSH transition retained all 34 backup files. See the [post-upgrade checks](07-sysupgrade.md#verify-the-reboot).

## References

- [NSS storage layout, readbacks and reboot tests](../nss/persistence/README.md)
- [LuCI sysupgrade tests and optional provisioning volume](../nss/sysupgrade/README.md)
- [AX53-NSS test results](../docs/VALIDATION.md) · [AX53 hardware discussion](https://github.com/Jick238/experimental-openwrt-archer-ax53/issues/2)
- [Linux kernel documentation on UBI and UBIFS](https://www.kernel.org/doc/html/latest/filesystems/ubifs.html)

[06 · Recovery and stock firmware](06-restoring-stock.md) · [07 · Updating an installed system](07-sysupgrade.md)
