# AX53-NSS hardware tests

Results from one Archer AX53 (EU) v1. The Wi-Fi tests used a bridged access point and a wired Gigabit host.

| Test | Result |
| --- | --- |
| [First installation](../nss/persistence/README.md#installation-checks) | A locally built installer converted restored TP-Link firmware using the CI sysupgrade package. All 16 NAND ranges outside MTD11 matched the backup. |
| [CI installer](../nss/persistence/README.md#installation-checks) | The installer booted in RAM and rejected an existing OpenWrt installation with and without the original receipt. All 17 NAND ranges were unchanged. |
| [Updates](../nss/sysupgrade/README.md#what-we-verified-after-reboot) | Two LuCI upgrades and one SSH upgrade preserved all 34 backup files, including 14 UCI files. |
| [UART](../nss/persistence/README.md#uart-receive-routing-after-boot) | The serial console accepted commands in U-Boot and OpenWrt. |
| [Wi-Fi](../nss/sysupgrade/README.md#what-we-verified-after-reboot) | Both radios loaded calibration from ART. A client associated over WPA2 and reached LuCI on each band. |
| [Throughput](../README.md#local-wi-fi-throughput) | One TCP download stream reached 698 Mbit/s on the NSS build and 451 Mbit/s on the tuned build without NSS. |

[Known issues](KNOWN-ISSUES.md) · [Original port validation by Jick238](https://github.com/Jick238/experimental-openwrt-archer-ax53/blob/7596eacce7f39443e21074bcb11194bafe743087/docs/VALIDATION.md)
