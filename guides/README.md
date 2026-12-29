# Archer AX53 (EU) v1 guides

Start with the model and revision printed on the label. These guides cover the **EU v1 with IPQ5018, 256 MiB RAM and 128 MiB SPI NAND**. The AX53 v2 uses a different profile.

The guides assume a Linux host with a wired Ethernet interface. Start in a private directory on a case-sensitive filesystem with a path free of spaces.

```sh
git clone https://github.com/chaun14/experimental-openwrt-archer-ax53-nss.git
cd experimental-openwrt-archer-ax53-nss
```

Run host commands from this repository root unless a step specifies another directory. Keep one terminal open for UART and a second for Linux commands. The [address table](02-backup-and-recovery.md#connect-the-pc) explains what to substitute in the network commands.

## Using the NSS port

| Guide | Outcome | Validation |
| --- | --- | --- |
| [01 · Hardware and UART](01-hardware-and-uart.md) | Reach an interactive U-Boot prompt | Tested on one EU v1 |
| [02 · Backup and recovery checks](02-backup-and-recovery.md) | Save the NAND data and the unit's own ART calibration | Full 128 MiB capture verified on one EU v1 with the current receiver |
| [03 · Building OpenWrt](03-building-openwrt.md) | Build a private NSS initramfs FIT | Local build, UART verified on a separate diagnostic image |
| [04 · Booting OpenWrt](04-booting-openwrt.md) | Load the FIT over TFTP and check LAN, Wi-Fi and NSS | Earlier development images tested on hardware |

**Stop after 04 to evaluate OpenWrt without installing it.** The current test profile disables NAND access. Keep the router isolated from other DHCP servers.

## Persistent firmware

| Guide | Scope | Validation |
| --- | --- | --- |
| [05 · NAND installation](05-nand-installation.md) | Build and verify a private primary-slot UBI image offline | Primary-slot write, readback and first boot verified on one unit, no public installer |
| [06 · Restoring stock](06-restoring-stock.md) | Returning from a test boot, secondary slot and recovery limits | Secondary boot reached early userspace, full restore untested |

For a dynamic NAND layout and a private LuCI package, select the [optional sysupgrade profile](../nss/sysupgrade/README.md) before compiling in guide 05.

## Quick links

- [Troubleshooting by symptom](troubleshooting.md)
- [AX53 NSS discussion on Discord](https://discord.gg/dzy9uEprCu)
- [Backup tool and command-line options](scripts/README.md)
- [NSS source notes](../nss/README.md) · [Hardware validation report](../nss/persistence/README.md) · [Project overview](../README.md)
