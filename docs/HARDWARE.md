# Archer AX53 (EU) v1 hardware

The tested board uses an IPQ5018, 256 MiB of RAM and 128 MiB of SPI NAND. The [NSS board patch](../nss/patches/0001-ipq50xx-add-archer-ax53-v1-initramfs.patch) builds on [Jick238's hardware findings](https://github.com/Jick238/experimental-openwrt-archer-ax53/blob/7596eacce7f39443e21074bcb11194bafe743087/docs/HARDWARE.md). These notes apply to the EU v1.

## Ethernet

The `rtl8365mb` DSA driver detects the RTL8367S on MDIO1 at address `0x1d`. GPIO36 carries MDC and GPIO37 carries MDIO. Switch port 6 connects internally to GMAC1 over 2500BASE-X. All five external Ethernet ports are Gigabit.

Use **LAN4** for the [backup](../guides/02-backup-and-recovery.md#connect-the-pc) and TFTP boot. OpenWrt bridges LAN1 through LAN4 by default and keeps WAN separate.

## Native calibration

The 1 MiB ART partition contains calibration data specific to each router. The [installer and installed firmware](../nss/sysupgrade/README.md#runtime-calibration) read it from read-only MTD9 (`audit-ART`) at boot. The [private RAM build](../guides/03-building-openwrt.md) embeds the same data from the owner's `ART.bin`. Keep that image and the backup private.

| Radio | ART offset | Extracted size | Tested firmware directory / filenames |
| --- | --- | --- | --- |
| IPQ5018 2.4 GHz | 0x1000 | 0x20000 (131072 bytes) | ath11k/IPQ5018/hw1.0/board.bin and cal-ahb-c000000.wifi.bin |
| QCN6102 family 5 GHz | 0x26800 | 0x20000 (131072 bytes) | ath11k/QCN6122/hw1.0/board.bin and cal-ahb-b00a040.wifi.bin |

The [ART reader](../nss/persistence/ax53-art.sh) checks the `01 00 04 04` header and a 16-bit little-endian XOR of `0xffff` for each block. It prepares the board files in RAM. See the [factory MAC offsets](../nss/persistence/README.md#factory-mac-and-uart-test-in-ram).

## Q6 and radio firmware

The board profile enables `q6v5_wcss`, `wifi` (PD1) and `wifi1` (PD2), with firmware memory mode 2 on both radios. It preserves the vendor Q6 boot arguments `<1 4 3 15 0 0 2 4 2 27 0 0>`. The external radio uses the QCN6122-compatible files from `ath11k-firmware-ipq5018-qcn6122`.

## Boot observations

The original U-Boot accepts the FIT configuration `config@mp02.1` using staged `bootm` commands. Follow the [stock installer](../nss/installer/README.md) for first installation or [guide 04](../guides/04-booting-openwrt.md) for the private RAM image.

The [UART console](../guides/01-hardware-and-uart.md) runs at 115200 8N1. The NSS device tree selects `blsp0_uart1` on GPIO28/29 so [interactive input works after Linux starts](../nss/persistence/README.md#uart-receive-routing-after-boot).

For the NAND layout, see the [primary and secondary slots](../nss/persistence/README.md#storage-layout).

## References

- [OpenWrt AX53 EU v1 device notes](https://openwrt.org/inbox/toh/tp-link/archer_ax53_eu_1.0) and [AX53 development discussion](https://forum.openwrt.org/t/add-support-for-tp-link-ax53/190809)
- [Samuzora's UART photos](https://samuzora.com/posts/ax53/archer-ax53)
- [defencore's AX53 work](https://github.com/defencore/openwrt_tp-link_archer_ax53_eu_1.0) and [kuncy7's AX55 port](https://github.com/kuncy7/openwrt-ax55-v1)
