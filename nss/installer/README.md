# First installation on the TP-Link Archer AX53 (EU) v1

> [!WARNING]
> First installation requires opening the router, a UART adapter compatible with the board's logic levels, and **precision soldering** to bridge tiny pads on the PCB.

Get the [stock-install ZIP](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/blob/main/nss/sysupgrade/README.md#downloads) from Releases or the `ax53-eu-v1-stock-install-<commit>` artifact from [one successful workflow run](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/actions/workflows/build-ax53.yml). Extract it into an empty directory. Keep its `.itb`, `.bin` and checksums together. The installer requires the exact SHA-256 of its companion sysupgrade file. Even a rebuild of the same commit can produce a different digest.

**Already running AX53-NSS?** Use [guide 07](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/blob/main/guides/07-sysupgrade.md) for a compatible installation. The stock installer rejects an existing OpenWrt layout. Never upload either image to the TP-Link web updater.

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

### Serve the installer from Linux

Stop the backup receiver and leave U-Boot at `IPQ5018#`. Keep the PC directly connected to **LAN4** with WAN unplugged. Use the same `<HOST_IP>` (PC), `<UBOOT_IP>` (router) and `<NETMASK>` as for the backup. Replace each placeholder including the angle brackets. Check the [Linux firewall rules](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/blob/main/guides/02-backup-and-recovery.md#linux-firewall) if UDP port 69 is blocked.

Open a second terminal in the extracted kit directory. This example uses `dnsmasq` (Debian package `dnsmasq-base`) and `setpriv` from `util-linux`. It serves only a temporary copy of the installer. Keep the backup and receipt outside the TFTP directory.

```sh
(
    set -eu
    HOST_IP='<HOST_IP>'
    test -f ax53-install.itb
    TFTP_DIR=$(mktemp -d)
    trap 'rm -f -- "$TFTP_DIR/ax53-install.itb"; rmdir -- "$TFTP_DIR"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    install -m 600 ax53-install.itb "$TFTP_DIR/ax53-install.itb"
    sudo setpriv --reuid="$(id -u)" --regid="$(id -g)" --init-groups \
        --inh-caps=+net_bind_service --ambient-caps=+net_bind_service --no-new-privs \
        dnsmasq --no-daemon --pid-file= --tftp-secure --conf-file=/dev/null \
        --port=0 --bind-interfaces --listen-address="$HOST_IP" --enable-tftp --tftp-root="$TFTP_DIR"
)
```

Leave this terminal running while U-Boot downloads the file. Keep the recovery buttons untouched. Button-triggered TFTP recovery can write to flash.

### Download and boot over UART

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

Compare both the transferred byte count and CRC32 with **this kit's** `TFTP.txt`. Stop on any difference. Press Ctrl+C in the TFTP terminal after the transfer. Unplug LAN4 before booting so the installer's DHCP server and default IP cannot conflict with the PC's TFTP settings.

Run one line at a time. Verify both FIT hashes before continuing past the first command.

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
cat /sys/class/ubi/ubi*/mtd_num
cat /proc/mounts
dmesg | grep 'AX53:'
```

Require `tplink,archer-ax53-v1`, `initramfs`, `AX53-NSS stock installer RAM`, `ax53_install=1` without `root=` or `ubi.mtd=`, no persistent overlay, MTD11 `ax53-stock` with flags `0x400` and both ART files verified in RAM. **MTD11 is writable.** The UBI device list above must exclude `11`. On the test unit it showed only `13` (`tp_data`). Leave MTD11 unattached. Do not mount or format it manually.

## 3. Transfer and validate

The installer starts a DHCP server at **192.168.1.1/24**. The temporary U-Boot address no longer applies. With Ethernet still unplugged, set a temporary password on UART and note the SSH host key fingerprint.

```sh
passwd
dropbearkey -y -f /etc/dropbear/dropbear_ed25519_host_key
```

Set the PC's wired interface to DHCP, then reconnect **LAN4 only**. WAN is separate. Run `ip -br -4 addr` on the PC and check that its wired address is in `192.168.1.0/24` and differs from `192.168.1.1`. If SSH times out, check `cat /sys/class/net/lan4/carrier` on UART. Expect `1`.

On Linux, use the same terminal as in step 1. Check the SSH fingerprint against UART before accepting. Only the receipt and package go to the router.

```sh
KEYS=$(mktemp)
scp -O -o UserKnownHostsFile="$KEYS" "$BACKUP/ax53-stock.sha256" root@192.168.1.1:/tmp/ax53-stock.sha256
scp -O -o UserKnownHostsFile="$KEYS" openwrt-ax53-v1-nss-v*-sysupgrade.bin root@192.168.1.1:/tmp/ax53.bin
```

On UART, run the checksum command first. Compare the digest with the `.bin` line of `SHA256SUMS`. Run the second command only if they match.

```sh
sha256sum /tmp/ax53.bin
sysupgrade -T /tmp/ax53.bin && echo PREFLIGHT_OK
```

**Stop unless you see `PREFLIGHT_OK` with no errors.** This checks the package, ART, geometry and receipt. The installer checks the live OEM volumes during conversion.

If the check fails, keep the first error. A missing receipt points to the transfer above. A layout mismatch can mean the primary firmware changed after backup. An AX53 already running OpenWrt is expected to fail this check, even with its original TP-Link receipt. See [installer troubleshooting](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/blob/main/guides/troubleshooting.md#first-installation-from-tp-link-firmware). Never force an upgrade.

## 4. Replace the primary firmware

**This discards the original primary firmware.** The installer targets MTD11 only. The bootloader, its environment, the secondary slot and factory data are marked read-only. OpenWrt starts with default settings, DHCP enabled and no root password.

Stay in the same RAM session. **Unplug LAN4 before issuing the command** because the router reboots automatically. Run this command once over UART.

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
