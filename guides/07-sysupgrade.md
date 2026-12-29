# 07 · Updating an installed AX53-NSS system

[Guide index](README.md) · [NAND build](05-nand-installation.md) · [How validation works](../nss/sysupgrade/README.md)

**Use this only on an Archer AX53 EU v1 already running the dynamic AX53-NSS profile with runtime ART validation.** This procedure replaces the active firmware on MTD11 and recreates the overlay. It has no automatic rollback. Plan for downtime, keep power stable and have a working [UART](01-hardware-and-uart.md) and [verified NAND backup](02-backup-and-recovery.md). Use a wired LAN connection.

If you have TP-Link firmware, a recovery banner, or another OpenWrt port, [choose another path](README.md#choose-a-starting-point). Earlier private builds can reject the common image because they expect a per-device digest. [That transition](../nss/sysupgrade/README.md#runtime-calibration) was tested separately. Never force an upload.

## Identify the installed firmware

On the **router** over SSH or UART, record these results privately before the upgrade.

```sh
cat /tmp/sysinfo/board_name
ubus call system board
cat /proc/sys/kernel/random/boot_id
cat /proc/cmdline
grep ' /overlay ' /proc/mounts
cat /sys/class/ubi/ubi0/mtd_num
ubinfo -a
cat /sys/class/mtd/mtd9/name /sys/class/mtd/mtd9/flags
grep -F 'runtime-art-v1' /lib/upgrade/platform.sh
ip -br -4 addr show br-lan
```

| Check | Expected on this profile |
| --- | --- |
| Board and boot | `tplink,archer-ax53-v1`, `ubi.mtd=rootfs` and `root=/dev/ubiblock0_1` |
| Storage | Writable UBIFS at `/overlay` on `ubi0_2`. `ubi0` maps to MTD number `11`. |
| Volumes on `ubi0` | Dynamic `kernel` (0), `rootfs` (1), `rootfs_data` (2). [Provisioning](../nss/sysupgrade/README.md#why-the-volume-count-changes) (127) is optional. `tp_data` on `ubi1` is separate. |
| Calibration | `audit-ART`, flags `0x0` and a matching `runtime-art-v1` check in the installed validator |
| LAN | Record the current address. You will need it after reboot. |

**Stop on a mismatch.** These observations identify the profile. The installed validator performs additional checks, including reading both calibration blocks directly from ART.

## Back up the current settings

1. Open **System > Backup / Flash Firmware** in LuCI. Use **Generate archive** and save the archive on the PC. Keep this archive private.
2. On the PC, inspect it with `tar -tzf "<BACKUP_PATH>"`. Check for your network, wireless and other essential files under `etc/config/`. Back up any missing custom files separately.
3. On the router, `sysupgrade -l` lists the files selected for preservation. Keeping settings does not preserve every file or reinstall extra packages. The original NAND dump and this configuration backup serve different purposes.

For passive UART monitoring, leave the bridge RX and ground connected. Disable automatic Space injection or disconnect the bridge TX lead before reboot.

## Verify the package on the PC

Use a [local dynamic build](05-nand-installation.md#dynamic-profile) or a trusted [workflow artifact](../nss/sysupgrade/README.md#github-actions) when available. Extract the artifact ZIP on the PC. Keep the matching `SHA256SUMS` with the files. A matching checksum detects corruption. The package is unsigned, so check the source and build commit too.

Run in the extracted artifact directory or the **complete** local `ax53-upgrade` output directory. The local manifest also checks `primary.ubi`.

```sh
(
    set -eu
    set -- openwrt-ax53-v1-nss-v*-sysupgrade.bin
    test "$#" -eq 1 && test -f "$1" || exit 1
    sha256sum -c SHA256SUMS
    digest=$(sha256sum "$1")
    grep -Fx "$digest" SHA256SUMS
    wc -c < "$1"
)
```

Expect `OK` for every entry, then the exact SHA-256, filename and byte count. Stop if anything is missing or fails. Keep these values for the upload. A `-dev+` suffix identifies a development build. [Version details](../nss/README.md#ax53-nss-version).

## Check without flashing

Choose **one** method. Avoid keeping two copies of the archive in router RAM.

- **LuCI:** Under **System > Backup / Flash Firmware**, select **Flash image…** and upload only the verified `-sysupgrade.bin`. Compare the entire SHA-256 with the PC result. LuCI rounds the size in MiB. Choose **Cancel** to finish a test without writing. For an actual update, review the next section before confirming.
- **Shell test only:** You can copy the archive over an existing trusted SSH connection instead. On the PC, replace the filename and address with the verified file and current LAN IP. Use this method only if the temporary path is unused and there is enough space in the router's `/tmp`.

```sh
ssh "root@<ROUTER_IP>" 'df -h /tmp'
ssh "root@<ROUTER_IP>" 'set -C; cat > /tmp/ax53-v1-sysupgrade.bin' < "<VERIFIED_BIN_PATH>"
```

On the **router**, compare the first line with the PC digest before running the second command. A zero status indicates acceptance. Stop on any error or mismatch.

```sh
sha256sum /tmp/ax53-v1-sysupgrade.bin
sysupgrade -T /tmp/ax53-v1-sysupgrade.bin && echo 'Image accepted for this installation'
```

After a shell test, remove only the temporary copy you just uploaded with `rm /tmp/ax53-v1-sysupgrade.bin` before using LuCI.

Neither a successful upload nor `sysupgrade -T` proves that a write will complete or that the new build will boot. [Rejection messages](troubleshooting.md#nand-and-sysupgrade) are reasons to stop.

## Apply with LuCI

**Continue starts the write.** If the backup, SHA-256 or compatibility check is missing, cancel. Use the LuCI upload above and leave **Keep settings and retain the current configuration** selected. Leave the other options at their defaults. If LuCI asks to force the image or cannot keep settings, cancel.

Select **Continue** once. Leave the router powered and wait for it to reboot. The wired link and browser session will drop. Use the UART log to follow progress. A timeout alone does not establish failure. Do not retry the upload while the device is restarting.

## Verify the reboot

Reconnect to the previously recorded LAN address. Repeat [the identification checks](#identify-the-installed-firmware). Confirm a new boot ID, the intended AX53-NSS version in **Status > Overview**, a writable overlay and your saved settings. Then run on the router:

```sh
dmesg | grep 'AX53:'
cat /sys/module/ath11k/parameters/nss_offload
cat /proc/sys/dev/nss/n2hcfg/n2h_high_water_core0
iw dev
df -h /overlay
```

Look for `both ART board files verified in RAM`, NSS values `1` and `4608` with the supplied patches, and the APs you previously enabled. A DFS channel can delay the 5 GHz SSID. Test client access on both bands. If startup fails, keep the UART log and follow [guide 06](06-restoring-stock.md#if-normal-startup-fails).

## Test coverage

One EU v1 completed two LuCI upgrades and a private transition over SSH with settings retained. The installed validator accepted the common archive in both LuCI and `sysupgrade -T`. A locally built installer successfully converted a restored stock unit using the hosted sysupgrade package from commit `8042760e`. Upgrading an existing OpenWrt installation without keeping settings and recovery after an interrupted write remain unverified. [Detailed measurements](../nss/sysupgrade/README.md#what-we-verified-after-reboot).
