# 05 · NAND installation

[Guide index](README.md) · [Previous: Booting OpenWrt](04-booting-openwrt.md)

**Scope.** Build and verify a private primary-slot UBI image offline. An optional profile also generates a private LuCI package. There is no general installer. The guide 03 FIT is for [TFTP testing](04-booting-openwrt.md) only.

## Storage on the test unit

The original TP-Link U-Boot loads the FIT from the primary 42 MiB partition named `rootfs` (MTD11). Linux mounts a read-only SquashFS system and a writable UBIFS overlay. Readbacks confirmed that the 16 other NAND ranges, including the secondary slot and factory data, remained unchanged.

The [running development build](../nss/persistence/README.md#inside-the-primary-slot) uses dynamically sized volumes and accepts an optional `provisioning` volume. The default profile uses [fixed kernel and root filesystem allocations](../nss/persistence/primary.ini) and keeps upgrades disabled.

## Build a private primary-slot image

Both profiles build images offline. Do not feed `primary.ubi` to LuCI, `sysupgrade`, a TP-Link updater or `bootm`. Replacing the primary slot would discard its current overlay. Keep a separate copy of the active configuration and both the original backup and a current readback.

Start with [the pinned source and feeds](03-building-openwrt.md#prepare-the-pinned-source-and-feeds) in a **fresh** build tree. Change `BUILD=ax53-build` to `BUILD=ax53-nand-build` in that block to keep the trees separate. Stay in the same shell after installing the feeds, with `PORT` and `ART` still set. Skip the initramfs build section of guide 03.

Apply [the NAND patch](../nss/persistence/0003-ax53-v1-nand.patch) on top of the two NSS patches. It enables the QPIC controller and DMA, selects the primary UBI root, and keeps all other ranges read-only. The separate WAN, LAN DHCP server and disabled Wi-Fi follow OpenWrt router defaults. Patch 0003 retains both sysupgrade guards.

```sh
set -eu
git apply --check "$PORT/persistence/0003-ax53-v1-nand.patch"
git apply "$PORT/persistence/0003-ax53-v1-nand.patch"
```

**Choose the profile now.** For the default fixed layout, continue below. For dynamic volumes and a private LuCI package, [apply patch 0004](../nss/sysupgrade/README.md#build-a-private-package) first.

## Compile the NAND profile

Both profiles use the same build commands.

```sh
sed -e 's/^CONFIG_TARGET_ROOTFS_INITRAMFS=y$/# CONFIG_TARGET_ROOTFS_INITRAMFS is not set/' \
    -e 's/^# CONFIG_TARGET_ROOTFS_SQUASHFS is not set$/CONFIG_TARGET_ROOTFS_SQUASHFS=y/' \
    "$PORT/ax53.config" > .config
make defconfig
grep -qx 'CONFIG_TARGET_ROOTFS_SQUASHFS=y' .config
grep -qx '# CONFIG_TARGET_ROOTFS_INITRAMFS is not set' .config
grep -qx 'CONFIG_ATH11K_NSS_SUPPORT=y' .config
make -j4 download
python3 "$PORT/prepare-wifi.py" "$ART"
make -j4
```

**If you applied 0004**, return to the [sysupgrade packaging commands](../nss/sysupgrade/README.md#package-the-compiled-images). Skip the default packaging block below.

## Package the default profile

```sh
python3 "$PORT/persistence/build-ubi.py" "$ART" ../ax53-primary
(cd ../ax53-primary && sha256sum -c SHA256SUMS)
```

The [packaging tool](../nss/persistence/build-ubi.py) uses the build tree's `unsquashfs4` and `ubinize`. It expects a new output directory. It checks the FIT hashes, boot arguments, partition protections, calibration files and upgrade guards. It then builds the [three volumes](../nss/persistence/primary.ini), verifies both volume tables and compares the embedded payloads with the build outputs.

| Private output | Purpose |
| --- | --- |
| `kernel.itb` | NAND kernel and device tree, expects the SquashFS volume at boot |
| `rootfs.squashfs` | Read-only filesystem containing this router's board data |
| `primary.ubi` | Initial UBI contents for the primary slot, with an empty autoresizing overlay |
| `SHA256SUMS` | Local checksums for the three files |

Keep the entire directory private. On the local cached build, the kernel used 35 of 48 LEBs and SquashFS used 80 of 112. The generated UBI file occupied 117 physical eraseblocks including the two layout copies. Its length differs from the partition capacity because empty reserved space is allocated on flash. Compare checksums within the same build. The UBI image sequence can differ between runs.

**Stop here.** Passing these checks does not identify a safe target on a live router or validate a recovery procedure.

## Readiness checks for a future installer

| Check | Evidence needed before any write |
| --- | --- |
| Board identity and boot selection | Matching revision, NAND geometry, partition offsets and known active slot |
| Backup and recovery | Two verified copies of this unit's backup, working UART and a tested recovery path |
| Live contents | Fresh read-only comparison with the latest known state, including both slots and factory data |
| Target isolation | The maintenance image exposes only the intended primary slot for writing and has no UBI attachment to it |
| Image identity | Board-specific kernel, device tree and SquashFS fit the planned volumes and match the build outputs |

The diagnostic boot used for readback, the maintenance environment and the installed firmware were separate builds. None is interchangeable with the published initramfs profile. A passed checklist alone does not establish a safe write procedure.

## How persistence was verified

On the installed system, these read-only commands identify the active storage and overlay.

```sh
cat /sys/class/ubi/ubi0/mtd_num
cat /sys/class/ubi/ubi0_2/name
grep -E ' /rom | /overlay ' /proc/mounts
df -h /overlay
```

Expect MTD11, `rootfs_data`, read-only SquashFS and writable UBIFS on the tested unit. The [reboot checks](../nss/persistence/README.md#settings-and-reboot-checks) cover warm and cold boots of the fixed-allocation profile. On the dynamic profile, two LuCI upgrades retained all 34 backup files.

## References

- [NSS storage layout, readbacks and reboot tests](../nss/persistence/README.md)
- [LuCI sysupgrade tests and optional provisioning volume](../nss/sysupgrade/README.md)
- [Jick238's original validation](../docs/VALIDATION.md) · [AX53 hardware discussion](https://github.com/Jick238/experimental-openwrt-archer-ax53/issues/2)
- [Linux kernel documentation on UBI and UBIFS](https://www.kernel.org/doc/html/latest/filesystems/ubifs.html)

**Next:** [06 · Restoring stock](06-restoring-stock.md)
