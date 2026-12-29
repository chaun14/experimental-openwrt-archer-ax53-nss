# NAND persistence on the Archer AX53 (EU) v1

**Tested on one EU v1, 29 December 2026.** The original TP-Link U-Boot loads OpenWrt NSS from the primary slot. Linux 6.18.68 mounts SquashFS and a writable UBIFS overlay. Two [LuCI sysupgrades](../sysupgrade/README.md) retained all 34 backup files, including 14 UCI configuration files.

[Jick238's original port](https://github.com/Jick238/experimental-openwrt-archer-ax53/blob/7596eacce7f39443e21074bcb11194bafe743087/docs/VALIDATION.md) demonstrated NAND boot with SquashFS and UBIFS on this board. This fork adapted the layout to the [IPQ50xx NSS source tree](../README.md#source-revisions). [Guide 05](../../guides/05-nand-installation.md#build-a-primary-slot-image) builds the dynamic UBI layout and the matching [sysupgrade package](../sysupgrade/README.md#build-a-sysupgrade-package). The firmware reads [ART at boot](../sysupgrade/README.md#runtime-calibration).

## Storage layout

The device reported 128 MiB of SPI NAND with 2 KiB pages and 128 KiB physical eraseblocks. Both vendor firmware slots retained their original boundaries. The names and MTD indices below refer to the tested unit.

| NAND region | Start offset | Size | What changed during installation |
| --- | --- | ---: | --- |
| Boot chain, environment, both BOOTCONFIG records, ART and training data | `0x00000000` | 6.25 MiB | Unchanged |
| `rootfs` (MTD11) | `0x00640000` | 42 MiB | Rebuilt the UBI volumes for OpenWrt |
| `rootfs_1` (MTD12) | `0x03040000` | 42 MiB | Retained the secondary TP-Link firmware |
| `tp_data`, `radio`, `data` | `0x05a40000` | 13 MiB | Unchanged |
| Space beyond the last vendor partition | `0x06740000` | 24.75 MiB | Unchanged |

### Inside the primary slot

The device tree selects `ubi.mtd=rootfs` and `root=/dev/ubiblock0_1`. The first identifies the MTD partition. The second selects volume 1 inside UBI0. On the running system all four volumes are dynamic. One logical eraseblock (LEB) holds 124 KiB.

| UBI ID | Volume | LEBs | Purpose |
| ---: | --- | ---: | --- |
| 0 | `kernel` | 35 | FIT with configuration `config@mp02.1`, read by TP-Link U-Boot |
| 1 | `rootfs` | 80 | SquashFS mounted read-only at `/rom` |
| 2 | `rootfs_data` | 195 | UBIFS mounted at `/overlay` and combined with `/rom` at `/` |
| 127 | `provisioning` | 2 | Optional storage created by OpenWrt on the first default upgrade |

UBI reserved 20 of the 336 physical eraseblocks for bad-block replacement and used four internally. The 312 remaining blocks were allocated as shown. The overlay reported 19,024 KiB available after the runtime ART upgrade. Payload sizes and available blocks determine the allocation on each installation.

## What the readbacks established

- SHA-256 checks matched the active kernel and root filesystem to the padded upgrade payloads. The driver reported no uncorrectable ECC errors. All 16 NAND ranges outside MTD11 matched the pre-installation backup, including the space after the last vendor partition. Comparisons cover data bytes only.
- A temporary `tp_boot_idx` selection booted the TP-Link kernel from MTD12 and reached early userspace. The selector was undefined again after reset. The boot changed data in `rootfs_1`, `tp_data` and `radio`, so the installation baseline includes those changes. See [recovery limits](../../guides/06-restoring-stock.md).
- The separate read-only `tp_data` partition on UBI1 reported ten of twenty requested spare blocks. The primary slot on UBI0 had all twenty.

## Settings and reboot checks

After reboot, the [upgrade checks](../sysupgrade/README.md#what-we-verified-after-reboot) confirmed a fresh overlay, restored settings, both access points and NSS offload. See [guide 07](../../guides/07-sysupgrade.md#verify-the-reboot) to repeat these checks.

## UART receive routing after boot

The stock U-Boot console accepted input. During an earlier cold boot test, Linux still sent console output through `ttyMSM0` at 115200 baud, but input from the serial bridge no longer reached `askfirst`. The console controller stayed at `0x078af000` throughout.

| Source | GPIO20 / GPIO21 | GPIO28 / GPIO29 |
| --- | --- | --- |
| TP-Link U-Boot, MP02.1 (machine ID `0x08040000`) | GPIO mode, function 0 | UART RX / TX, function 3 |
| Both stock Linux device trees | No UART assignment found on this pair | UART pin group defined as `blsp0_uart1` |
| Earlier OpenWrt and NSS device trees | UART group `blsp0_uart0`, function 1 | No explicit assignment |
| Running NSS build before the test | Function 1, GPIO20 low at idle | Function 3 retained, GPIO28 high at idle |

Changing only GPIO20 back to GPIO mode at runtime restored interactive input. The MSM driver's receive counter rose from 2 to 46, the break counter stayed at 2 and a shell command returned the expected output. This change lasts until reboot. The board fix in [0001](../patches/0001-ipq50xx-add-archer-ax53-v1-initramfs.patch) selects `blsp0_uart1` on GPIO28/29 and leaves GPIO20/21 as configured by U-Boot. With the new pin group in a diagnostic initramfs, pressing Enter opened the console and a typed shell command returned the expected output. No runtime GPIO change was needed.

## Factory MAC and UART test in RAM

The [NAND profile](../../guides/05-nand-installation.md#build-a-primary-slot-image) built locally using cached tools and sources. To exercise its startup scripts without replacing the installed system, we also booted a private diagnostic initramfs. Its device tree marked all 17 ranges read-only and omitted the UBI root arguments. The ordinary guide 03 image disables NAND entirely.

We compared the extracted network, preinit, ath11k hotplug, NSS buffer and upgrade scripts and both radio board files with the new SquashFS. They matched byte for byte. The diagnostic image used temporary network and login settings. Linux reported `initramfs`, all 17 MTD devices lacked the write flag and `tp_data` mounted read-only. UBIFS reported deferred recovery on this volume. It still exposed the factory address.

| Interface | Address observed relative to the label |
| --- | --- |
| Ethernet controller and LAN bridge | Label |
| WAN | Label + 1 |
| IPQ5018, 2.4 GHz PHY | Label - 1 |
| QCN6122, 5 GHz PHY | Label - 2 |

Both 128 KiB calibration copies passed their XOR checks. Compared with the ART backup, only the MAC, flag and checksum fields differed. Both radios initialized NSS, offload reported `1` and the core 0 high watermark was `4608`. We checked PHY addresses with the access points disabled.

The installed firmware uses the same address offsets. After both LuCI upgrades, the Ethernet controller, WAN port and active AP addresses matched the expected values. The console accepted input on the NAND profile with the corrected UART mapping.

## Installation checks

- **From restored TP-Link firmware.** The [installer](../installer/README.md) installed OpenWrt on MTD11. The other 16 NAND ranges matched the backup, and all 14 UCI files survived reboot.
- **With OpenWrt already installed.** The [CI installer](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/actions/runs/52561263102) booted in RAM, verified both ART files and enabled NSS. `sysupgrade -T` rejected conversion with and without the original TP-Link receipt. All 17 NAND ranges remained unchanged.
