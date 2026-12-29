# 06 · Restoring stock

[Guide index](README.md) · [Previous: NAND installation](05-nand-installation.md)

**Returning from a temporary boot** is documented below. On one EU v1 we also restored the original primary slot from that router’s own verified backup. TP-Link booted with the previous settings. This was a separate maintenance operation. The stock-install kit converts TP-Link firmware to OpenWrt only.

If a sysupgrade just started, keep the router powered and monitor the UART log. A disconnected SSH session or a lost browser connection is expected during reboot. Once Linux is back, use [the post-upgrade checks](07-sysupgrade.md#verify-the-reboot) before considering recovery.

## Choose the correct case

| Starting point | Expected outcome |
| --- | --- |
| Stock NAND, only the temporary test FIT was loaded | A normal reboot should return to stock |
| OpenWrt installed in the primary slot | A normal reboot can start OpenWrt again |
| Unknown boot selection, changed partitions or unreadable NAND | Preserve evidence and identify the current layout before choosing a recovery method |

## Return from a temporary boot

If you followed guides 01 through 04 without changing flash or saving U-Boot variables, there is no image to write back.

1. Disconnect the WAN and keep only the isolated PC link. Stop the TFTP server and disable automatic Space injection on the serial bridge.
2. Use **System > Reboot** in LuCI or `reboot` at the OpenWrt shell. Leave RESET and WPS untouched and let the U-Boot countdown finish.
3. Watch the UART log for the expected slot and vendor startup. Switch the PC to DHCP if the original firmware provides it. Verify the expected management page and network settings before reconnecting other devices.

If U-Boot is waiting at `IPQ5018#` after a failed transfer and no flash operation is running, a normal reset clears unsaved environment changes. Let the next boot proceed without keyboard input.

## What the secondary slot proves

On the test unit, the original TP-Link loader used `rootfs` by default. A temporary `tp_boot_idx` selection picked `rootfs_1` for one boot. The log showed MTD12, a mounted UBIFS root and the vendor console activation prompt. The boot selector was undefined again after reset.

The test took place **before** the primary installation. Stock startup changed data in the secondary slot, `tp_data` and `radio`. A preserved secondary kernel therefore gives one potential recovery path, with no assurance of automatic fallback, full service readiness or unchanged shared data.

## If normal startup fails

| Last visible event | What to check first |
| --- | --- |
| `IPQ5018#` after the countdown | The serial bridge may have interrupted startup. Check for automatic Space injection or stray characters. |
| FIT verification fails before Linux | Save the first error. For a temporary boot, repeat the [RAM transfer](04-booting-openwrt.md#load-the-fit-into-memory) from a fresh prompt. |
| Linux starts but LuCI is unreachable | Use UART to inspect `ip -br -4 addr` and `cat /proc/mounts`. A retained configuration may use a different LAN address. |
| UBI attach errors or a reboot loop | Stop repeated boot attempts. Keep the backup intact and record the selected slot and first failing stage. |

Keep a private UART capture from power-on through the first error. Record the board revision, selected slot, FIT verification result and UBI messages. Compare them with your [baseline](02-backup-and-recovery.md#check-the-flash-layout). Preserve the original backup separately from any later readbacks.

Do not upload the 128 MiB data-only backup to LuCI or a vendor updater. Do not write it back as a flat programmer image. Button-triggered TFTP recovery can write flash and is different from the temporary RAM boot in guide 04.

## References

- [Secondary boot and changed ranges](../nss/persistence/README.md#what-the-readbacks-established)
- [Installation checks](../nss/persistence/README.md#installation-checks) and [original installation boundaries](../README.md#installation-boundaries)

[Return to the guide index](README.md) · [Troubleshooting](troubleshooting.md)
