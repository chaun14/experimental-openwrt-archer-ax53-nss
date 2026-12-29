# 05 · NAND installation

[Guide index](README.md) · [Previous: Booting OpenWrt](04-booting-openwrt.md)

**Status: offline image build and hardware findings.** One AX53 EU v1 booted an earlier NSS build from NAND. The updated image below passed [write and readback checks](../nss/persistence/README.md#updated-primary-slot-readback) on the same unit. The [first NAND boot](../nss/persistence/README.md#first-boot-of-the-updated-image) confirmed a writable overlay, factory MAC assignments and an interactive UART console. The repository does not yet provide a general installer or a sysupgrade image. If you have the FIT from guide 03, the last supported step for that file is [the TFTP test](04-booting-openwrt.md).

## What changed on the test unit

We kept the original TP-Link U-Boot, its environment, both boot configuration records and the existing partition boundaries. Only the primary 42 MiB partition named `rootfs` changed during installation. A readback confirmed that the other 16 audited ranges matched their pre-installation contents.

| Component | Role on this device |
| --- | --- |
| Primary slot, MTD11 | Holds a UBI container with three OpenWrt volumes |
| `kernel` | Static FIT volume sized for 48 logical eraseblocks (LEBs) |
| `rootfs` inside UBI | SquashFS system image in a 112-LEB volume |
| `rootfs_data` | Writable UBIFS overlay, expanded to 152 LEBs on this unit |
| Secondary slot, MTD12 | Retains a TP-Link firmware image |

The new kernel needed 35 LEBs. The stock primary kernel volume had room for 17. Writing a replacement kernel to that volume would fail the size check. The separate NAND build also needed different root arguments from the test FIT.

## Build a private primary-slot image

This procedure stops at a local UBI file. Do not feed the result to LuCI, `sysupgrade`, a TP-Link updater or `bootm`. Replacing the primary slot would discard its current overlay. Keep a separate copy of the active configuration and both the original backup and a current readback.

Start with [the pinned source and feeds](03-building-openwrt.md#prepare-the-pinned-source-and-feeds) in a **fresh** build tree. Change `BUILD=ax53-build` to `BUILD=ax53-nand-build` in that block to keep the trees separate. Stay in the same shell after installing the feeds, with `PORT` and `ART` still set. Skip the initramfs build section of guide 03.

Apply [the NAND patch](../nss/persistence/0003-ax53-v1-nand.patch) on top of the two NSS patches. It enables the QPIC controller and DMA, selects the primary UBI root, and keeps all other ranges read-only. The separate WAN, LAN DHCP server and disabled Wi-Fi follow OpenWrt router defaults. This profile retains both sysupgrade guards.

```sh
set -eu
git apply --check "$PORT/persistence/0003-ax53-v1-nand.patch"
git apply "$PORT/persistence/0003-ax53-v1-nand.patch"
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

The test unit reported MTD11, `rootfs_data`, read-only SquashFS and writable UBIFS. On the earlier installation, all 14 saved UCI files matched after a warm reboot and a power cycle. On the updated installation, a marker file survived both a [warm reboot](../nss/persistence/README.md#warm-reboot-of-the-updated-image) and a [power cycle](../nss/persistence/README.md#cold-boot-of-the-updated-image). Both radios returned automatically each time. After the power cycle, every UCI file listed in the pre-shutdown manifest passed its SHA-256 check. Another unit can have a different file count or available space.

## References

- [NSS storage layout, readbacks and reboot tests](../nss/persistence/README.md)
- [Jick238's original validation](../docs/VALIDATION.md) · [AX53 hardware discussion](https://github.com/Jick238/experimental-openwrt-archer-ax53/issues/2)
- [Linux kernel documentation on UBI and UBIFS](https://www.kernel.org/doc/html/latest/filesystems/ubifs.html)

**Next:** [06 · Restoring stock](06-restoring-stock.md)
