# NAND persistence on the Archer AX53 (EU) v1

**Hardware report, 28-29 December 2026.** On one 256 MiB IPQ5018 unit, the original TP-Link U-Boot loaded OpenWrt with NSS from the primary NAND slot. Linux mounted a read-only SquashFS system and a writable UBIFS overlay. All 14 UCI configuration files survived one unattended warm reboot and one cold boot after power removal.

[Jick238's original port](../../docs/VALIDATION.md) demonstrated NAND boot with SquashFS and UBIFS on this board. This fork adapted that layout to the [IPQ50xx NSS source tree](../README.md#source-revisions), examined the vendor slot selector and checked which parts of flash changed.

The NAND build tested here was a separate development image containing this unit's Wi-Fi calibration. The [test profile in this repository](../ax53.config) builds an initramfs with NAND disabled. **Do not flash the initramfs FIT.** This report covers the design and measurements. Installation and upgrade procedures are outside its scope.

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

The name `rootfs` occurs at two levels. U-Boot selects the **MTD partition**. Inside it, UBI manages three volumes, one of which is also named `rootfs`. Each logical eraseblock (LEB) holds 124 KiB after UBI headers.

| UBI ID | Volume | Type | Allocation | Purpose |
| ---: | --- | --- | --- | --- |
| 0 | `kernel` | Static | 48 LEBs | FIT containing Linux 6.18.68 and the device tree, configuration `config@mp02.1` |
| 1 | `rootfs` | Dynamic | 112 LEBs | Read-only SquashFS exposed through `/dev/ubiblock0_1` |
| 2 | `rootfs_data` | Dynamic | Auto-resize | Writable UBIFS mounted at `/overlay` |

The NSS FIT needed 35 LEBs, more than the stock primary kernel volume's 17. Allocating 48 LEBs for the kernel and 112 for the 80-LEB SquashFS image left 13 and 32 whole LEBs respectively for future growth. Increasing either allocation would reduce the space available for the overlay.

Of the slot's 336 physical eraseblocks, UBI reserved 20 for bad-block replacement and used 4 internally. No bad blocks were reported. After the two fixed allocations, `rootfs_data` grew to the remaining 152 LEBs on this unit.

The device tree used `bootargs-override` to select the primary UBI partition and SquashFS block device instead of inheriting the vendor UBIFS root arguments. OpenWrt mounted the base system at `/rom` and combined it with the writable overlay at `/`. The first running sample showed **14.3 MiB available** on the overlay.

## What the readbacks established

1. **Baseline.** A diagnostic kernel exposed 17 read-only ranges, including the space after the last vendor partition. With no UBI device attached, SHA-256 comparisons matched the full 128 MiB data backup. The comparison excluded NAND out-of-band bytes. The driver reported no bad blocks or uncorrectable ECC errors.
2. **Secondary boot.** A temporary `tp_boot_idx` selection booted the TP-Link kernel from `rootfs_1`. Linux attached MTD12 and reached early userspace. The selector was again undefined after reset. A second audit found changes in `rootfs_1`, `tp_data` and `radio`, while the secondary kernel remained identical. We used this post-boot snapshot as the installation baseline.
3. **Primary slot.** The maintenance kernel exposed only MTD11 for writing. The primary readback passed UBI header, payload, unused-space and FIT checks. All **16 other ranges** matched the post-boot snapshot, including U-Boot, its environment, both boot selectors, ART and the secondary slot.

The secondary boot test preceded the primary installation. It did not establish full TP-Link service availability, automatic fallback after a Linux hang or successful restoration of the entire device.

## Runtime observations

During the first NAND boot, the UART adapter interrupted autoboot. A manual `bootipq` selected MTD11 and verified the FIT. Linux attached all 336 physical eraseblocks. NSS core 0 and ECM started, both ath11k radios registered NSS interfaces, and the running system reported `nss_offload=1` and a core 0 high watermark of 4608.

Separate 90-second, four-stream TCP tests between a wired host and a 5 GHz client averaged **666 Mbit/s down and 584 Mbit/s up** at the wired endpoint. No synchronized router telemetry was collected during that pair. A later upload on DFS channel 52 stalled before completion. Its cause remains unresolved.

## Warm reboot test

On 29 December 2026 we requested a normal reboot over SSH. U-Boot continued without manual intervention. SSH returned with the same host key, a new Linux boot ID and 28 seconds of uptime. Linux again used MTD11, SquashFS and the writable UBIFS volume `rootfs_data`.

| Check | Result |
| --- | --- |
| Saved settings | All 14 files in `/etc/config` matched their pre-reboot SHA-256 digests, including network, wireless, DHCP, firewall and NSS settings. Each matched its copy in the overlay. UCI reported no pending changes before or after reboot. |
| Fresh write | A temporary file containing the previous boot ID was synced to the overlay before reboot. Its contents survived. We removed it and verified its absence from both the merged filesystem and the overlay. |
| Connectivity | The configured LAN address remained active. Both access points returned. The 2.4 GHz radio stayed on channel 1. Automatic channel selection moved 5 GHz from channel 36 to 40 at 80 MHz while the configured value stayed `auto`. |
| NSS | The running system again reported `nss_offload=1` and a core 0 high watermark of 4608. |

## Cold boot test

On 29 December 2026 the operator disconnected and restored power. SSH reconnected with the same host key. At the first check Linux reported a new boot ID and 110 seconds of uptime. MTD11, SquashFS and the writable UBIFS overlay were active again.

All 14 UCI files matched the SHA-256 digests recorded before the warm reboot. Their overlay copies matched and UCI reported no pending changes. The configured LAN address and both access points returned. Automatic 5 GHz channel selection picked channel 36 this time. The ath11k NSS setting remained enabled and the high watermark remained 4608.

### UART receive routing after boot

The stock U-Boot console accepted input. After the cold boot, Linux still sent console output through `ttyMSM0` at 115200 baud, but input from the serial bridge no longer reached `askfirst`. The console controller stayed at `0x078af000` throughout.

| Source | GPIO20 / GPIO21 | GPIO28 / GPIO29 |
| --- | --- | --- |
| TP-Link U-Boot, MP02.1 (machine ID `0x08040000`) | GPIO mode, function 0 | UART RX / TX, function 3 |
| Both stock Linux device trees | No UART assignment found on this pair | UART pin group defined as `blsp0_uart1` |
| Earlier OpenWrt and NSS device trees | UART group `blsp0_uart0`, function 1 | No explicit assignment |
| Running NSS build before the test | Function 1, GPIO20 low at idle | Function 3 retained, GPIO28 high at idle |

Changing only GPIO20 back to GPIO mode at runtime restored interactive input. The MSM driver's receive counter rose from 2 to 46, the break counter stayed at 2 and a shell command returned the expected output. This change lasts until reboot. The proposed board fix selects `blsp0_uart1` on GPIO28/29 and leaves GPIO20/21 as configured by U-Boot. The modified device trees compiled offline. Boot validation of that change remains pending.

## Open validation

- **Persistence and recovery.** Repeat both boot tests to assess reliability and validate full recovery.
- **Factory addresses.** A follow-up build passed offline checks using the label MAC for LAN, label + 1 for WAN, label - 1 for 2.4 GHz and label - 2 for 5 GHz. It reads `tp_data` and ART through read-only partitions and edits working calibration copies. Hardware validation is pending.
- **Upgrades.** Generic sysupgrade remains blocked. Future validation must cover volume sizing, configuration retention and recovery from an interrupted update.
