# 04 · Booting OpenWrt

[Guide index](README.md) · [Previous: Building OpenWrt](03-building-openwrt.md)

**Goal:** test your private FIT over UART and TFTP. Earlier builds booted on one EU v1. We verified the updated UART mapping on a [separate diagnostic image](../nss/persistence/README.md#uart-receive-routing-after-boot). The exact guide 03 image still needs a hardware boot test.

## Before powering on

Have the FIT byte count and CRC32 from [guide 03](03-building-openwrt.md#identify-the-result) ready. Keep WAN disconnected. Use these three contexts in order.

| Where | What to do | Success looks like |
| --- | --- | --- |
| Linux PC | Serve the private FIT from the build directory | `dnsmasq` stays in the foreground |
| UART at `IPQ5018#` | Download, compare and boot the FIT | Exact byte count and CRC32, then two successful FIT integrity checks |
| UART in OpenWrt | Verify RAM mode before configuring LAN or Wi-Fi | Correct board, no persistent overlay, LuCI recovery banner |

## Serve one file

Keep the PC on the [isolated LAN4 connection](02-backup-and-recovery.md#connect-the-pc). Stop the backup receiver. If the PC firewall is active, check the [TFTP rules](02-backup-and-recovery.md#linux-firewall) before starting the server. For this step U-Boot downloads a file, so the PC needs a TFTP server with **read access**. Use a new directory containing only your own FIT under the name `ax53-ram.itb`. Never expose your backup directory.

The Linux example uses `dnsmasq` (Debian package `dnsmasq-base`) and `setpriv` from util-linux. We verified a download with test data on an isolated Linux network. Run it from `ax53-build` in a dedicated terminal with UDP port 69 available. Replace `<HOST_IP>` with the same wired host address used for the backup. The server runs as your user with permission to bind privileged ports. It serves TFTP in the foreground with DNS disabled.

```sh
(
    set -eu
    set -- bin/targets/qualcommax/ipq50xx/*archer-ax53-v1*initramfs*.itb
    test "$#" -eq 1
    test -f "$1"
    TFTP_DIR=$(mktemp -d)
    trap 'rm -f -- "$TFTP_DIR/ax53-ram.itb"; rmdir -- "$TFTP_DIR"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    install -m 600 "$1" "$TFTP_DIR/ax53-ram.itb"
    sudo setpriv --reuid="$(id -u)" --regid="$(id -g)" --init-groups \
        --inh-caps=+net_bind_service --ambient-caps=+net_bind_service --no-new-privs \
        dnsmasq --no-daemon --pid-file= --tftp-secure --conf-file=/dev/null \
        --port=0 --bind-interfaces --listen-address="<HOST_IP>" --enable-tftp --tftp-root="$TFTP_DIR"
)
```

Leave the recovery buttons untouched. Button-triggered TFTP recovery can write to flash.

## Load the FIT into memory

Start the router and interrupt autoboot. If it is still at `IPQ5018#` after the backup, stay there. Reuse the [addresses from guide 02](02-backup-and-recovery.md#connect-the-pc). Run each line separately and check that the host responds before downloading.

```text
setenv ipaddr <UBOOT_IP>
setenv serverip <HOST_IP>
setenv netmask <NETMASK>
setenv ethact eth1
setenv autostart no
ping ${serverip}
```

Only after a successful ping, run these two commands. U-Boot sets `filesize` after the transfer. Never reuse its previous value after a failed transfer.

```text
tftpboot 0x44000000 ax53-ram.itb
crc32 0x44000000 ${filesize}
```

Compare **both** the byte count and CRC32 with the [local values](03-building-openwrt.md#identify-the-result). Stop on any error or mismatch. After a successful transfer, stop the PC's TFTP server with Ctrl+C. The subshell removes the temporary copy on exit. Leave the router powered on.

## Start the tested FIT configuration

The vendor U-Boot on this unit used staged boot commands. Run each line separately and inspect its output. **If a stage fails, stop.** Continuing after a failed `bootm start` caused a data abort on the test unit.

```text
bootm start 0x44000000#config@mp02.1
bootm loados
bootm ramdisk
bootm fdt
bootm prep
bootm go
```

Check for successful kernel and FDT hash verification, then successful decompression. The QPIC fixup warning seen during `bootm prep` on earlier images is documented in [troubleshooting](troubleshooting.md). After `go`, wait for Linux and press Enter at the console.

## Verify the running system

Once Linux starts, the test profile uses **192.168.1.1/24** on LAN regardless of the temporary U-Boot settings. Keep the PC connected to LAN4. Switch its wired interface to DHCP if its static address is on a different subnet or conflicts with the router. The four LAN jacks share a bridge and WAN is separate.

```sh
cat /tmp/sysinfo/board_name
ubus call system board
cat /proc/mtd 2>/dev/null
cat /proc/mounts
ip -br addr
```

Expect `tplink,archer-ax53-v1` and an initramfs session. The release description should contain the [AX53-NSS version](../nss/README.md#ax53-nss-version) from the build. Guide 03 disables NAND, so an absent or empty MTD list is expected here. If a persistent UBIFS overlay is mounted, stop and identify what actually booted before changing any settings. Use `passwd` at the console after checking the mounts to set a temporary root password. Open LuCI at the LAN address shown for `br-lan`. The recovery banner is expected. **Do not use the firmware upgrade button.**

## Bring up both radios

1. Open **Status > Overview**. Match the model and **Firmware Version** to the local build. The AX53-NSS suffix identifies this fork separately from the OpenWrt revision.
2. Open **Network > Wireless**. On each radio choose **Edit** for an existing AP or **Add** if it has no interface. Set the correct country for your location.
3. Select **Access Point**, attach it to **lan** and choose distinct test SSIDs. Under **Wireless Security**, choose WPA2-PSK with CCMP and a strong temporary key. Save before enabling the AP. Apply the changes.
4. Start with a permitted non-DFS 5 GHz channel. Our indoor test in France used channel 1 at 20 MHz and channel 36 at 80 MHz. Automatic selection or 160 MHz can require a [radar check](troubleshooting.md#wireless-and-memory) before the SSID appears.
5. Connect a client to each SSID and open the LuCI login page over Wi-Fi. An isolated link can report no Internet access. Disable cellular fallback for this check.

Check the active APs and channel widths from the OpenWrt shell.

```sh
iw reg get
iw dev
cat /sys/module/ath11k/parameters/nss_offload
cat /proc/sys/dev/nss/n2hcfg/n2h_high_water_core0
grep MemAvailable /proc/meminfo
grep -E 'oom_kill|allocstall' /proc/vmstat
```

Look for two interfaces of type `AP` with the expected SSIDs. The two NSS values should be `1` and `4608` with both patches. These are configuration values. To check for traffic through NSS, compare these counters on the router before and during a TCP transfer.

```sh
cat /sys/kernel/debug/ecm/ecm_nss_ipv4/tcp_accelerated_count
grep -m1 ipv4_rx_pkts /sys/kernel/debug/qca-nss-drv/stats/ipv4
```

The first value is an active connection count. The second includes background traffic.

## Optional LAN throughput test

Run `ip -br -4 addr` on the wired PC again. Use its **current wired address** for `<LAN_HOST_IP>` on both devices. DHCP may have changed it since the TFTP stage. Start the server on the PC.

```sh
iperf3 -s -B "<LAN_HOST_IP>"
```

Connect a separate client to the AX53 test SSID. Confirm the band and run the download first, then the upload.

```sh
iperf3 -4 -c "<LAN_HOST_IP>" -t 10 -P 1 -R
iperf3 -4 -c "<LAN_HOST_IP>" -t 10 -P 1
```

Stop the server with Ctrl+C. To compare with the README, record the wired server's sender rate for downloads and receiver rate for uploads. Keep the channel width and client position fixed. Repeat both commands with `-P 4` for the four-stream test. See the [local performance tests](../README.md#local-wi-fi-throughput) for comparison conditions.

## End the test

Disconnect from any shared network, stop automatic UART input and reboot normally. The test session's settings disappear. With the original flash contents and boot selection intact, the existing firmware should start. See [returning to stock](06-restoring-stock.md) if it does not.

## References

- [setpriv options](https://man7.org/linux/man-pages/man1/setpriv.1.html) and [iperf3 test directions](https://software.es.net/iperf/invoking.html)
- [dnsmasq options for TFTP](https://thekelleys.org.uk/dnsmasq/docs/dnsmasq-man.html)
- [U-Boot FIT selection with bootm](https://docs.u-boot.org/en/latest/usage/cmd/bootm.html) · [Board-specific boot observations](../docs/HARDWARE.md#boot-observations)
- [NSS compatibility and validation](../nss/README.md#compatibility-and-validation)

**Optional reading:** [05 · NAND installation](05-nand-installation.md) · [Troubleshooting](troubleshooting.md)
