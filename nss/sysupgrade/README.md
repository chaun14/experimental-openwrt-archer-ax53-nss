# Sysupgrade on the Archer AX53 (EU) v1 with NSS

**Hardware report, 29 December 2026.** Two LuCI upgrades with **Keep settings** succeeded on one AX53 EU v1 using private builds based on [kuncy7/openwrt-nss-edma at `519cb93`](../README.md#source-revisions) and Linux 6.18.68. All 34 files in the configuration backup matched after each upgrade. The installed image now passes validation for another upgrade.

**Optional NAND profile.** The [initramfs FIT](../../guides/04-booting-openwrt.md) and the default NAND build reject upgrades. Only an installed system with compatible upgrade hooks can accept this package. Never force a rejected image. Keep the ART backup and all resulting files private.

## Build a private package

Follow [guide 05](../../guides/05-nand-installation.md#build-a-private-primary-slot-image) through patch 0003 in a dedicated AX53 NAND tree. Keep the same shell and apply [0004](0004-ax53-v1-sysupgrade.patch) **before compiling**. The patch also changes how the shared NAND helper reports write failures, so use this tree only for this profile.

```sh
git apply --check "$PORT/sysupgrade/0004-ax53-v1-sysupgrade.patch"
git apply "$PORT/sysupgrade/0004-ax53-v1-sysupgrade.patch"
```

Run the [NAND compilation block](../../guides/05-nand-installation.md#compile-the-nand-profile) in guide 05.

### Package the compiled images

Run the following commands from the OpenWrt build root. Use a new private output directory on a Linux filesystem.

```sh
python3 "$PORT/persistence/build-ubi.py" --sysupgrade "$ART" ../ax53-upgrade
(cd ../ax53-upgrade && sha256sum -c SHA256SUMS)
```

| Output | Intended use |
| --- | --- |
| `primary.ubi` | Initial UBI contents with three dynamic volumes. Never upload this file to LuCI. |
| `ax53-v1-sysupgrade.bin` | Later upgrades of a compatible installation on the same unit. |
| `SHA256SUMS` | Local checksums of both files. |

The [builder](../persistence/build-ubi.py) verifies the FIT, calibration and embedded upgrade scripts. It checks both UBI tables, compares the payloads with the archive and reads back the metadata. It runs offline. Neither package installs OpenWrt through TP-Link's web interface. Replacing the whole slot would discard the overlay and any provisioning volume.

The patch produced the same platform and NAND scripts as the tested firmware. With the archived kernel and SquashFS, the builder reproduced both reference files byte for byte. A clean rebuild using the complete patch series and a boot of that exact output remain unverified.

## Check compatibility

On a compatible NAND installation, the following commands inspect the layout and validate a trusted local upload already in `/tmp`. The last command checks the package without starting an upgrade.

```sh
cat /sys/class/ubi/ubi0/mtd_num
ubinfo -a
sysupgrade -T /tmp/ax53-v1-sysupgrade.bin
```

Expect MTD11 and the volumes listed below. Stop on any error. A successful check alone cannot establish recovery after a failed write. Keep an independent [backup and recovery path](../../guides/02-backup-and-recovery.md).

## How the upgrade works

The original TP-Link U-Boot continued to load the FIT from the primary slot. The experiment updated the active 42 MiB MTD partition named `rootfs` (MTD11 on this unit). It left the secondary TP-Link slot in place. There is no automatic rollback to the previous OpenWrt installation.

1. **Package.** OpenWrt's [sysupgrade tar script](https://github.com/kuncy7/openwrt-nss-edma/blob/519cb93863b997c3e08ddaaa249fa5013d111fb6/scripts/sysupgrade-tar.sh) packaged the board identifier, FIT kernel and SquashFS root filesystem. The private build added SHA-256 digests of both payloads and the unit's ART partition to the firmware metadata. These checks detect mismatches. The package was unsigned.
2. **Validation.** The AX53 handler checked the active partition, UBI layout, board, target, archive members, payload sizes and digests before accepting the upload. It repeated these checks before writing. A package with an incorrect ART digest passed the generic board match but received a non-forceable rejection from LuCI. `sysupgrade -T` returned 1.
3. **Write and restore.** OpenWrt switched to a RAM filesystem. The [NAND helper](https://github.com/kuncy7/openwrt-nss-edma/blob/519cb93863b997c3e08ddaaa249fa5013d111fb6/package/base-files/files/lib/upgrade/nand.sh#L313-L378) recreated the system volumes and wrote the payloads. Patch 0004 propagates failures from both `ubiupdatevol` calls. **Keep settings** restored the selected backup files into a fresh overlay. Files outside that backup can be lost.

## Why the volume count changes

The test image starts with three dynamic volumes inside the [primary slot](../persistence/README.md#inside-the-primary-slot). The original U-Boot loaded the FIT from the dynamic `kernel` volume. The table shows allocations for the tested payloads in 124 KiB logical eraseblocks (LEBs).

| Volume and ID | Initial installation | After either upgrade |
| --- | ---: | ---: |
| `kernel` (0) | 35 | 35 |
| `rootfs` (1) | 80 | 80 |
| `rootfs_data` (2) | 197 | 195 |
| `provisioning` (127) | Absent | 2 |

The pinned [sysupgrade script](https://github.com/kuncy7/openwrt-nss-edma/blob/519cb93863b997c3e08ddaaa249fa5013d111fb6/package/base-files/files/sbin/sysupgrade#L90-L93) enables creation of a separate volume for sensitive data by default. The [volume creation code](https://github.com/kuncy7/openwrt-nss-edma/blob/519cb93863b997c3e08ddaaa249fa5013d111fb6/package/base-files/files/lib/upgrade/nand.sh#L216-L265) requests 128 KiB at the highest supported ID if the volume is absent. This takes two LEBs and leaves the system volume IDs unchanged. `--no-provisioning` skips creation. An existing volume stays in place. Settings restoration uses the configuration archive independently of this volume.

The **running firmware** validates the layout before installing an image. It accepts the three expected system volumes alone or with **one optional** dynamic `provisioning` volume at ID 127. On this layout it must occupy two LEBs and have clear corruption and update flags. An unexpected fourth volume or any additional volume fails validation. The repeat test required this check in the running overlay before the upgrade. The installed SquashFS now includes it.

## What we verified after reboot

- **Firmware.** After each successful upgrade the mounted overlay UUID matched the new UUID in the UART log. The kernel and root filesystem matched the padded package payloads. SHA-256 checks matched all 16 other NAND ranges to the baseline, including U-Boot, its environment, ART and the secondary slot.
- **Configuration.** Fresh backups matched all 34 original files byte for byte, including 14 UCI files. Both access points returned with the expected MAC addresses. The ath11k NSS offload flag was `1` and the core 0 high watermark was `4608`.
- **Repeatability.** The second successful upgrade recreated volumes 0, 1 and 2. Volume 127 was still healthy and the log showed no attempt to recreate it. We did not compare its contents before and after the write. The active validator matched the copy in `/rom` with no overlay override. LuCI accepted the revised package again and `sysupgrade -T` returned 0.

## Recovery limits

For passive logging, disconnect the serial adapter's TX lead and keep its RX and ground connected.

Both successful upgrades used the same base revision. Migration between different releases, upgrades without settings, and recovery after power loss during a write remain untested. An interrupted write to the active slot may require [UART and TFTP recovery](../../guides/02-backup-and-recovery.md). The [secondary boot test](../../guides/06-restoring-stock.md) established only that the vendor kernel reached early userspace.
