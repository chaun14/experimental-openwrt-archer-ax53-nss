# Archer AX53 (EU) v1 · NSS guides

Check the label **before downloading anything**. These guides cover the Archer AX53 **EU v1** with IPQ5018, 256 MiB RAM and 128 MiB SPI NAND. Stop for another revision or a different flash layout. The hardware results come from one unit.

## Choose a starting point

| What is running now? | What you can do |
| --- | --- |
| TP-Link firmware, first installation | Get the [stock-install artifact](../nss/sysupgrade/README.md#github-actions) and follow its [UART and backup procedure](../nss/installer/README.md). |
| TP-Link firmware, temporary test | Try OpenWrt temporarily. Follow [01](01-hardware-and-uart.md) → [02](02-backup-and-recovery.md) → [03](03-building-openwrt.md) → [04](04-booting-openwrt.md). A normal reboot ends the test. |
| Private guide 03 initramfs | [Check Wi-Fi and NSS](04-booting-openwrt.md#verify-the-running-system). Keep the firmware upgrade button untouched. Settings disappear at reboot. |
| AX53-NSS already installed on NAND | Start with [07 · Updating an installed system](07-sysupgrade.md). Check the running validator before choosing an image. Some earlier builds block upgrades. |
| No normal boot or uncertain firmware | Save the UART log and start with [06 · Recovery and stock firmware](06-restoring-stock.md). |
| Building NAND images for development | [05 · Build the NAND images](05-nand-installation.md) covers offline packaging and building an installer locally. |

**There is no file here for the TP-Link web updater.** The stock installer has write access to MTD11. The private RAM test from guide 03 disables NAND access.

## What you need for a first RAM boot

- An isolated Ethernet link from a Linux PC to **LAN4**. Leave WAN and the other LAN ports unplugged. OpenWrt starts a DHCP server.
- A compatible serial bridge, terminal and access to JP1. [01 · Hardware and UART](01-hardware-and-uart.md) covers orientation and signal levels.
- A case-sensitive Linux filesystem, with a private working directory and no spaces in its path. Keep the backup outside the checkout. Internet access is needed for the build, not for the transfers.
- Two terminals. Run Linux commands on the PC. Enter U-Boot commands one at a time at `IPQ5018#`. OpenWrt shell commands belong at the `root@OpenWrt` prompt. Never paste prompts or log lines.

```sh
git clone https://github.com/chaun14/experimental-openwrt-archer-ax53-nss.git
cd experimental-openwrt-archer-ax53-nss
```

Start host commands here unless a guide names another directory. Replace angle-bracket placeholders using the [address table](02-backup-and-recovery.md#connect-the-pc).

| Step | Check before continuing |
| --- | --- |
| [01 · Hardware and UART](01-hardware-and-uart.md) | `version` responds at `IPQ5018#`. Seeing boot logs alone only proves reception. |
| [02 · Backup](02-backup-and-recovery.md) | All eight transfers and ten file checksums pass. Keep two private copies. |
| [03 · Build](03-building-openwrt.md) | One private initramfs FIT, its exact byte count and CRC32. |
| [04 · Boot and test](04-booting-openwrt.md) | The transfer matches, both FIT hashes pass and OpenWrt starts in RAM. |

## Which file goes where?

| File | Destination |
| --- | --- |
| `ART.bin` and `AX53-NAND-128MiB.bin` | Private backup. Only the local RAM build needs `ART.bin`. Never upload either file to CI. |
| `*initramfs*.itb` from guide 03 | TFTP into RAM as `ax53-ram.itb`. Contains this router's calibration. |
| `ax53-install.itb` | Boot the installer via TFTP. Use its bundled sysupgrade file only after the [stock checks](../nss/installer/README.md). |
| `primary.ubi` | Offline NAND image. Keep it out of LuCI and the RAM boot procedure. |
| `openwrt-ax53-v1-nss-v<version>-sysupgrade.bin` | [Guide 07](07-sysupgrade.md) on a compatible installation. Verify it against the matching `SHA256SUMS`. |
| LuCI backup `.tar.gz` | Saved configuration. Keep it private and separate from firmware files. |

[Troubleshooting](troubleshooting.md) · [Backup receiver](scripts/README.md) · [Build versions](../nss/README.md#ax53-nss-version) · [Hardware results](../nss/persistence/README.md) · [Discord](https://discord.gg/dzy9uEprCu) · [Project overview](../README.md)
