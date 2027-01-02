# Sysupgrade on the Archer AX53 (EU) v1 with NSS

**Experimental NAND profile for the EU v1.** Build once without an ART input. Each router supplies its own calibration at boot. The same package works with the matching stock installer and with compatible installed upgrade hooks. The [TFTP test image](../../guides/04-booting-openwrt.md) blocks upgrades. Never force a rejected image.

## Downloads

Choose one asset from [Releases](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/releases) and download its `SHA256SUMS` into the same empty directory.

| Starting point | Release asset |
| --- | --- |
| Original TP-Link firmware | `*-stock-install.zip` contains the [installer](../installer/README.md) and its matching firmware. |
| Compatible AX53-NSS installation | `*-sysupgrade.bin` for [guide 07](../../guides/07-sysupgrade.md). |

On Linux, run `sha256sum --ignore-missing -c SHA256SUMS` and require `OK` for the file you chose. Extract the installer ZIP in a separate directory to keep its internal manifest intact.

To verify GitHub build provenance with a recent GitHub CLI, substitute the release tag and downloaded filename.

```sh
gh attestation verify '<FILENAME>' --repo chaun14/experimental-openwrt-archer-ax53-nss \
  --source-ref 'refs/tags/<TAG>' --deny-self-hosted-runners
```

## GitHub Actions

Open [Build Archer AX53 EU v1 firmware](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/actions/workflows/build-ax53.yml). Select a successful run for the intended commit. Maintainers can start a build with **Run workflow**. Download the artifact for your starting point and extract it before checking its manifest.

| Starting point | Artifact | Contents |
| --- | --- | --- |
| Compatible AX53-NSS installation | `ax53-eu-v1-nss-<commit>` | Versioned sysupgrade package and `SHA256SUMS`. Follow [guide 07](../../guides/07-sysupgrade.md). |
| Original TP-Link firmware | `ax53-eu-v1-stock-install-<commit>` | [First-install instructions](../installer/README.md), `ax53-install.itb`, matching sysupgrade package, `stock-receipt.py`, `TFTP.txt` and `SHA256SUMS`. |

The first pass produces the sysupgrade package. The second pass pins its SHA-256 inside the installer and reuses the toolchain. Even two builds from the same commit can have different hashes. Use the complete kit from one run. The job summary lists the TFTP byte count, CRC32 and SHA-256 values. Workflow artifacts expire after seven days. Keep backups, receipts and ART on the local PC.

### Prepare a release

Push a new tag matching [nss/VERSION](../VERSION) on the reviewed commit, for example `v0.1.0` for `0.1.0`. GitHub builds both artifacts. A separate job verifies their digests, checks the two firmware copies, and attests the BIN, ZIP and `SHA256SUMS`.

Fill in **Release notes** in the draft on [Releases](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/releases), check all three assets and publish it manually. An existing draft or release blocks replacement. Manual runs upload artifacts without creating a release.

## Runtime calibration

[Preinit](../persistence/08_ax53_boards) calls the [ART reader](../persistence/ax53-art.sh) before ath11k starts. It requires the read-only `audit-ART` character device at MTD9, offset `0x4c0000`, size 1 MiB, with 2048-byte pages. It reads two 128 KiB blocks at offsets `0x1000` and `0x26800`. Both must have the expected header and a 16-bit XOR of `0xffff`. Only then does it publish both board files under `/tmp/ax53-boards`. SquashFS supplies symlinks. The hotplug handler applies factory MAC offsets to separate calibration copies.

The upload check and the final check before writing each reread both ART blocks. Neither relies on the copies in RAM. Missing, writable, misplaced, unreadable or structurally invalid ART fails validation. These checks cannot identify a valid calibration copied from another unit.

**Migration.** The previous private validator required an exact ART digest in the incoming metadata. It rejects the common archive. The test unit used a one-time private package with that extra digest and the same kernel and SquashFS as the common build. The standard package carries the `runtime-art-v1` marker. Do not bypass the installed validator.

## Build a sysupgrade package

Follow [guide 05](../../guides/05-nand-installation.md#build-a-primary-slot-image) from a fresh build tree. It includes patch 0004 and the packaging commands in build order.

### Package the compiled images

The [packaging step](../../guides/05-nand-installation.md#package-the-compiled-images) produces `primary.ubi`, the versioned archive and `SHA256SUMS`. The archive name and `ax53.version` metadata come from the [version embedded in SquashFS](../README.md#ax53-nss-version). For example, `openwrt-ax53-v1-nss-v0.1.0-dev+0123abcd-sysupgrade.bin` identifies a development build.

The [builder](../persistence/build-ubi.py) verifies the FIT, runtime board links, generic board database, version strings and embedded scripts. It checks both UBI tables, compares the payloads with the archive and reads back the metadata. It runs offline. A whole-slot replacement discards the overlay and any provisioning volume.

## Check compatibility

Use [guide 07](../../guides/07-sysupgrade.md) for identifying an installed system, saving settings, checking the SHA-256 and testing with LuCI or `sysupgrade -T`. Only the versioned sysupgrade archive belongs in LuCI. An accepted image can still fail during writing or startup.

## How the upgrade works

The original TP-Link U-Boot continued to load the FIT from the primary slot. The experiment updated the active 42 MiB MTD partition named `rootfs` (MTD11 on this unit). It left the secondary TP-Link slot in place. There is no automatic rollback to the previous OpenWrt installation.

1. **Package.** OpenWrt's [sysupgrade tar script](https://github.com/kuncy7/openwrt-nss-edma/blob/5c3d450023b891fd8e07a4dfbca03d9c1e27f865/scripts/sysupgrade-tar.sh) packaged the board identifier, FIT kernel and SquashFS root filesystem. The builder adds SHA-256 digests of both payloads to the firmware metadata. These checks detect mismatches. The package was unsigned.
2. **Validation.** The AX53 handler checked the active partition, UBI layout, board, target, archive members, payload sizes and digests before accepting the upload. It repeated these checks before writing. A package missing the calibration marker passed the generic board match but received a non-forceable rejection from LuCI. `sysupgrade -T` returned 1.
3. **Write and restore.** OpenWrt switched to a RAM filesystem. The [NAND helper](https://github.com/kuncy7/openwrt-nss-edma/blob/5c3d450023b891fd8e07a4dfbca03d9c1e27f865/package/base-files/files/lib/upgrade/nand.sh#L313-L378) recreated the system volumes and wrote the payloads. Patch 0004 propagates failures from both `ubiupdatevol` calls. **Keep settings** restored the selected backup files into a fresh overlay. Files outside that backup can be lost.

## Why the volume count changes

The test image starts with three dynamic volumes inside the [primary slot](../persistence/README.md#inside-the-primary-slot). The original U-Boot loaded the FIT from the dynamic `kernel` volume. The table shows allocations for the tested payloads in 124 KiB logical eraseblocks (LEBs).

| Volume and ID | Initial installation | After sysupgrade |
| --- | ---: | ---: |
| `kernel` (0) | 35 | 35 |
| `rootfs` (1) | 80 | 80 |
| `rootfs_data` (2) | 197 | 195 |
| `provisioning` (127) | Absent | 2 |

The pinned [sysupgrade script](https://github.com/kuncy7/openwrt-nss-edma/blob/5c3d450023b891fd8e07a4dfbca03d9c1e27f865/package/base-files/files/sbin/sysupgrade#L90-L93) enables creation of a separate volume for sensitive data by default. The [volume creation code](https://github.com/kuncy7/openwrt-nss-edma/blob/5c3d450023b891fd8e07a4dfbca03d9c1e27f865/package/base-files/files/lib/upgrade/nand.sh#L216-L265) requests 128 KiB at the highest supported ID if the volume is absent. This takes two LEBs and leaves the system volume IDs unchanged. `--no-provisioning` skips creation. An existing volume stays in place. Settings restoration uses the configuration archive independently of this volume.

The **running firmware** validates the layout before installing an image. It accepts the three expected system volumes alone or with **one optional** dynamic `provisioning` volume at ID 127. On this layout it must occupy two LEBs and have clear corruption and update flags. An unexpected fourth volume or any additional volume fails validation. The repeat test required this check in the running overlay before the upgrade. The installed SquashFS now includes it.

## What we verified after reboot

On one EU v1, two LuCI upgrades and one SSH upgrade on the same base revision preserved all 34 backup files, including 14 UCI files.

- The installed kernel and root filesystem matched the archive. All 16 NAND ranges outside MTD11 and the optional provisioning volume matched their pre-upgrade checksums.
- Both radios came back with the expected factory MAC addresses. NSS offload was active with a high watermark of `4608`.
- LuCI and `sysupgrade -T` accepted the matching archive and rejected a copy missing the calibration marker.

A separate RAM test confirmed WPA2 association and web access on both bands. Offline tests rejected missing, writable or damaged ART data and incorrect partition geometry.

## Recovery limits

For passive logging, disconnect the serial adapter's TX lead and keep its RX and ground connected.

An interrupted write to the active slot may require [UART and TFTP recovery](../../guides/02-backup-and-recovery.md). The [secondary boot test](../../guides/06-restoring-stock.md) reached early userspace on the vendor kernel. Do not rely on automatic rollback.
