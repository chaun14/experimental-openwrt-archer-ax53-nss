# First installation on the TP-Link Archer AX53 (EU) v1

Use the complete **stock-install** artifact from one successful workflow run. The installer checks the SHA-256 of its companion sysupgrade file. Neither image belongs in the TP-Link web updater. For an existing compatible AX53-NSS installation, use [guide 07](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/blob/main/guides/07-sysupgrade.md).

**Experimental.** The conversion worked on one EU v1 after restoring its original primary firmware and booting TP-Link with its previous settings. It requires the stock bootloader, the default primary slot, two intact OEM slots and the tested NAND geometry. A failed write may require UART recovery. There is no verified automatic fallback.

## 1. Back up the router

Follow [UART setup](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/blob/main/guides/01-hardware-and-uart.md) and [NAND backup](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/blob/main/guides/02-backup-and-recovery.md). Use a direct Linux PC to LAN4 connection and stable power. Leave WAN and all other Ethernet ports unplugged. Stop for another revision, bad blocks, uncertain slot selection or a different layout. Keep a second verified backup offline. The receipt binds the environment, ART and primary slot to the backup. It cannot determine the active slot.

From the extracted kit directory on Linux, replace the backup path. Run one command at a time and stop on any error.

```sh
sha256sum -c SHA256SUMS
cat TFTP.txt
BACKUP=/absolute/path/to/ax53-backup
(cd "$BACKUP" && sha256sum -c SHA256SUMS)
umask 077
python3 stock-receipt.py "$BACKUP" "$BACKUP/ax53-stock.sha256"
```

Keep the backup, receipt and any serial logs private. **Stay in U-Boot.** A vendor boot can change the primary slot. If TP-Link starts again, take a fresh backup and generate a new receipt in a new directory. Never bypass a rejection.

## 2. Boot the matching RAM installer

Stop the backup receiver. Serve only `ax53-install.itb` over TFTP. The [Linux TFTP example](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/blob/main/guides/04-booting-openwrt.md#serve-one-file) also works here. In a separate terminal in the extracted kit, replace the example’s `set -- bin/targets/...` line with `set -- ax53-install.itb` and change every `ax53-ram.itb` to `ax53-install.itb` in the server command. Return here for the U-Boot commands. Allow TFTP on the isolated link through the host firewall. Reserve `192.168.1.1` for OpenWrt. Substitute the host and U-Boot addresses from the backup step.

At `IPQ5018#` run each line separately. Never use `saveenv`. Stop on any error.

```text
setenv ipaddr <UBOOT_IP>
setenv serverip <HOST_IP>
setenv netmask <NETMASK>
setenv ethact eth1
setenv autostart no
ping ${serverip}
tftpboot 0x44000000 ax53-install.itb
crc32 0x44000000 ${filesize}
```

Compare both the transferred byte count and CRC32 with `TFTP.txt`. Stop on any difference. Stop the TFTP server, then run one line at a time. Verify both FIT hashes before continuing past the first command.

```text
bootm start 0x44000000#config@mp02.1
bootm loados
bootm ramdisk
bootm fdt
bootm prep
bootm go
```

In the OpenWrt UART shell, inspect the boot before proceeding.

```sh
ubus call system board
cat /proc/cmdline /proc/mtd
cat /sys/class/mtd/mtd11/flags
cat /proc/mounts
dmesg | grep 'AX53:'
```

Require `tplink,archer-ax53-v1`, `initramfs`, `AX53-NSS stock installer RAM`, `ax53_install=1` without `root=` or `ubi.mtd=`, no persistent overlay, MTD11 `ax53-stock` with flags `0x400` and both ART files verified in RAM. **MTD11 is writable.** Keep it unattached. Do not mount or format it manually.

## 3. Transfer and validate

The isolated LAN uses `192.168.1.1/24` with DHCP. Switch the PC to DHCP if necessary. Set a temporary password on the UART console and note the SSH fingerprint.

```sh
passwd
dropbearkey -y -f /etc/dropbear/dropbear_ed25519_host_key
```

On Linux, use the same terminal as in step 1. Check the SSH fingerprint against UART before accepting. Only the receipt and package go to the router.

```sh
KEYS=$(mktemp)
scp -O -o UserKnownHostsFile="$KEYS" "$BACKUP/ax53-stock.sha256" root@192.168.1.1:/tmp/ax53-stock.sha256
scp -O -o UserKnownHostsFile="$KEYS" openwrt-ax53-v1-nss-v*-sysupgrade.bin root@192.168.1.1:/tmp/ax53.bin
```

On UART compare the digest with the `.bin` line of `SHA256SUMS`, then test the image.

```sh
sha256sum /tmp/ax53.bin
sysupgrade -T /tmp/ax53.bin && echo PREFLIGHT_OK
```

Require `PREFLIGHT_OK` with no errors. The preflight checks the matching package, ART, geometry and receipt. The installer checks the live OEM volumes during conversion. Never force an upgrade.

## 4. Replace the primary firmware

**This discards the original primary firmware.** The installer targets MTD11 only. The bootloader, its environment, the secondary slot and factory data are marked read-only. OpenWrt starts with default settings, DHCP enabled and no root password.

Stay in the same RAM session. Disconnect Ethernet before reboot to prevent address conflicts. Run this command once over UART.

```sh
sysupgrade -n /tmp/ax53.bin
```

Keep power connected and wait for automatic reboot. Prevent the serial adapter from interrupting autoboot. If an error appears, save the log and investigate before retrying.

After reboot, expect SquashFS, UBI0 mapped to MTD11, a writable UBIFS overlay on volume 2, both ART board files verified and NSS offload set to 1.

```sh
ubus call system board
cat /sys/class/ubi/ubi0/mtd_num
ubinfo -a
mount | grep overlay
dmesg | grep 'AX53:'
cat /sys/module/ath11k/parameters/nss_offload
passwd
```

Set the permanent password and check LAN addressing and DHCP before reconnecting. Verify that settings survive a reboot.
