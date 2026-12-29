# Troubleshooting the AX53 EU v1

[Guide index](README.md) · Start with the last stage that worked. Save the first error before retrying.

## Serial console

| Symptom | Check |
| --- | --- |
| No readable output from power-on | Verify common ground, TX to RX, compatible logic levels, the correct serial device and 115200 8N1 with flow control off. Recheck [JP1 orientation](01-hardware-and-uart.md#locate-jp1) with power disconnected. |
| Boot log appears but autoboot continues | Check the bridge's transmit path to router RX. Send Space during the countdown. Verify that U-Boot accepts a typed command. |
| Every reboot stops at the prompt | Disable automatic Space injection on the ESP32 or disconnect its TX lead before the next boot. |
| U-Boot accepts input but Linux does not | Press Enter with LF or CR+LF. If SSH works, check the Linux console and RX counters below. |

Run these over SSH before and after sending a line over UART.

```sh
cat /sys/class/tty/console/active
cat /proc/tty/driver/msm_serial
ps | grep '[a]skfirst'
```

On an earlier build, `ttyMSM0` was active but the RX counter stayed at 2. Selecting GPIO28/29 in the board definition matches the vendor UART mapping. See the [runtime test](../nss/persistence/README.md#uart-receive-routing-after-boot) before changing any wiring.

## Backup and TFTP

| Symptom | Check |
| --- | --- |
| `Permission denied` binding UDP 69 | Use the [receiver launch command](scripts/README.md#receive-and-verify) with `setpriv`. Check that the output parent is writable by your own account. |
| `Address already in use` | On the PC, run `sudo ss -lunp 'sport = :69'`. Only one TFTP service should listen on the wired address at a time. |
| Ping fails | Confirm the PC address, LAN4 cable, isolated link and [temporary U-Boot settings](02-backup-and-recovery.md#connect-the-pc). |
| Ping works but TFTP times out | Check the wired address, the service listening on UDP 69 and the [Linux firewall](02-backup-and-recovery.md#linux-firewall). If the transfer starts and stalls, check the negotiated UDP port. The backup receiver accepts uploads. Booting requires a server that allows downloads. |
| Backup stops on a bad block or wrong CRC | Stop the capture. Keep partial output separate. Check the original NAND read count, offset and CRC before starting a new session. |
| FIT size or CRC differs | Do not boot. Verify the server root, file name and build host checksum, then repeat the transfer. |

## Building and starting Linux

| Symptom | Check |
| --- | --- |
| Patch fails | Check the [pinned NSS revision](../nss/README.md#source-revisions) and use only `nss/patches/` on a clean tree. |
| Calibration helper refuses input | Verify the raw 1 MiB ART file against this unit's backup, the downloaded archive and the absence of an existing overlay. Never substitute calibration from another router. |
| `Wrong Image Format` or `can't get kernel image` | Stop the staged commands. A ping does not load an image. Repeat the [FIT transfer](04-booting-openwrt.md#load-the-fit-into-memory) after every reset. |
| QPIC node missing during `bootm prep` | The test profile disables NAND. Earlier boots continued after this warning. Stop on any separate hash, decompression or boot-stage failure. |
| Quiet console after `bootm go` | Allow up to two minutes, then check LAN4 and the [OpenWrt LAN address and host settings](04-booting-openwrt.md#verify-the-running-system). The U-Boot address no longer applies. |
| LuCI reports recovery mode | Expected for initramfs. Test settings disappear on reboot. Do not flash the FIT. |

## First installation from TP-Link firmware

Use the [stock installer](../nss/installer/README.md) only for the original TP-Link layout. If `sysupgrade -T` fails, stop and read the first error above `Image check failed`. Never force the upgrade or edit the receipt.

| Symptom | Next check |
| --- | --- |
| The download has no `.itb` | The `ax53-eu-v1-nss-<commit>` artifact contains only the update and its checksum. For first installation, extract the complete [stock-install kit](../nss/sysupgrade/README.md#github-actions) from one run. For a RAM test with NAND disabled, use [guide 03](03-building-openwrt.md#build-the-initramfs-profile). |
| TFTP succeeded but SSH times out | Connect the isolated PC to **LAN4** and leave WAN unplugged. The installer uses `192.168.1.1/24` with DHCP. Switch the PC to DHCP and remove any conflicting static address. On UART check `cat /sys/class/net/lan4/carrier` for `1` and `ip -4 addr show br-lan` for the router address. |
| `wrong installer payload` | Run `sha256sum -c SHA256SUMS` in the extracted kit. Compare the `.bin` digest with `sha256sum /tmp/ax53.bin` on UART. The running installer pins the exact package from its own build. Check the original TFTP byte count and CRC32 against that kit's `TFTP.txt`. |
| `invalid ART` | Check `dmesg` and the read-only `audit-ART` partition on MTD9. Stop if either calibration block fails verification. Never write to ART. |
| `missing backup receipt` | On UART, `wc -c < /tmp/ax53-stock.sha256` should return `65`. If the file is missing or truncated, copy it again from this unit's verified stock backup. A RAM reboot clears `/tmp`. |
| `require unattached factory MTD11 and matching stock backup` | Check any preceding receipt error first. MTD11 must be `ax53-stock` and unattached. On UART, `cat /sys/class/ubi/ubi*/mtd_num` must not list `11`. If TP-Link booted again, [take a fresh backup](02-backup-and-recovery.md) and regenerate the receipt while still in U-Boot. Do not detach, erase or resize volumes to pass this check. |

An existing OpenWrt installation [fails this check](../nss/persistence/README.md#installation-checks) even with the original TP-Link receipt. For a compatible AX53-NSS installation, reboot into the installed system and follow [guide 07](07-sysupgrade.md).

## NAND and sysupgrade

Use [guide 07](07-sysupgrade.md#identify-the-installed-firmware) to check the running system before retrying. Never force a rejected image.

| Symptom | Next check |
| --- | --- |
| `Expected a runtime board link` or `Missing or invalid AX53 build version` | Check the pinned sources, clean build directory and [NAND preparation step](05-nand-installation.md#compile-the-nand-profile). Repackaging an old root filesystem cannot add the missing files. |
| `unexpected active NAND layout` | Compare `ubinfo -a` and `/proc/cmdline` with the [primary slot](../nss/persistence/README.md#inside-the-primary-slot). Three volumes are valid. A fourth must be the expected `provisioning` volume. Do not remove or resize volumes. |
| `missing or invalid read-only ART` | Record `cat /proc/mtd`, `cat /sys/class/mtd/mtd9/flags` and `dmesg` errors privately. The validator expects read-only `audit-ART` and two valid calibration blocks. Stop without writing to ART. |
| `incompatible archive or payload` or LuCI rejects the file | Check the running profile, target, versioned filename and full SHA-256. A ZIP, `.ubi`, FIT or old per-device package is not the common sysupgrade archive. |
| `provisioning` appears after the first upgrade | Expected for the tested defaults. The [volume table](../nss/sysupgrade/README.md#why-the-volume-count-changes) explains the two-LEB reduction in overlay space. |
| Browser or SSH times out during reboot | Keep power on and monitor UART. Check the [new boot ID, version and overlay](07-sysupgrade.md#verify-the-reboot) before deciding whether startup failed. |

## Wireless and memory

If `wifi status` returns `{}`, check the PHYs and the saved interface settings before changing anything. These commands omit wireless keys.

```sh
ls /sys/class/ieee80211/
uci show wireless | grep -E '=wifi-device$|=wifi-iface$|[.]disabled='
iw dev
```

Wait until startup finishes and check `wifi status` again. If it is still empty, try `wifi reload` alone from UART or a wired connection and check again after five seconds. Use `wifi config` to detect missing radios if their device sections are absent.

A radio can report `up: true` while its `interfaces` list is empty. Check whether `wifi-iface` sections exist. If `uci set wireless.default_radio0.…` returns `Invalid argument` and only `wifi-device` sections are listed, create each missing AP with **Add** in LuCI. [Set the country, encryption and passphrase](04-booting-openwrt.md#bring-up-both-radios) before enabling it.

For a missing 5 GHz SSID, check the selected country, channel and DFS events. During `DFS-CAC-START` the SSID may be invisible. Read `cac_time` and wait for `AP-ENABLED`. On the test unit we saw 60 seconds after a radar event and 600 seconds on channel 124 at 160 MHz. For comparisons, use a permitted non-DFS channel and keep the client position fixed.

```sh
iw reg get
iw dev
logread | grep -E 'DFS-|AP-ENABLED|AP-DISABLED' | tail -20
grep MemAvailable /proc/meminfo
grep -E 'oom_kill|allocstall' /proc/vmstat
```

If memory pressure increases or clients disconnect, stop the load test and compare the counters with the [NSS measurements](../README.md#sustained-traffic-and-memory). Redact credentials, addresses and client identifiers before sharing logs. Never post raw backups or the output of commands that expose Wi-Fi keys.
