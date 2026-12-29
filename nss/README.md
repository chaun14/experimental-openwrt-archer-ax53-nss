# AX53 v1 NSS source notes

This variant reuses the board mapping and calibration findings from the [original AX53 port](../docs/HARDWARE.md). The current test profile builds an initramfs FIT (`config@mp02.1`) for the original TP-Link U-Boot. This profile disables the Linux NAND controller and sysupgrade. It uses standard router defaults with a separate WAN and LAN DHCP service. Test on an isolated network.

The [NAND persistence report](persistence/README.md) covers the boot selector, UBI volume layout and readback results. The [offline NAND build](../guides/05-nand-installation.md#build-a-private-primary-slot-image) adds [0003](persistence/0003-ax53-v1-nand.patch) in a separate tree. This patch enables NAND access and factory MAC handling. The optional [sysupgrade profile](sysupgrade/README.md) adds patch 0004 after 0003. Keep both patches out of the TFTP test build.

## Source revisions

| Component | Revision used for the local build |
| --- | --- |
| OpenWrt NSS, qualcommax/ipq50xx | [kuncy7/openwrt-nss-edma](https://github.com/kuncy7/openwrt-nss-edma/tree/519cb93863b997c3e08ddaaa249fa5013d111fb6) |
| NSS packages | [kuncy7/nss-packages](https://github.com/kuncy7/nss-packages/tree/8f066ac3d502199a7b073b4295add18d4b400c70) |
| Packages | [openwrt/packages](https://github.com/openwrt/packages/tree/2cdd21341ffaff7d5c3f77776962ab0100c2267f) |
| LuCI | [openwrt/luci](https://github.com/openwrt/luci/tree/c36cec6b1bb77b211c249b8506e0f0831d639ffd) |

## What the fork adds

- [0001](patches/0001-ipq50xx-add-archer-ax53-v1-initramfs.patch) adapts the device tree, FIT profile, network defaults and upgrade guards to the NSS source tree.
- [0002](patches/0002-limit-ax53-v1-nss-buffers.patch) changes only the AX53 v1 NSS-to-host high watermark on core 0 from 16336 to 4608. This experimental setting aims to reduce memory pressure. Omitting it retains the NSS baseline for comparison. The effect on available memory, packet loss and burst throughput still needs a controlled comparison.
- [ax53.config](ax53.config) selects initramfs, the low-memory NSS profile, ath11k NSS support and LuCI. An enabled offload flag alone cannot establish which flows are accelerated.
- [prepare-wifi.py](prepare-wifi.py) builds a private Wi-Fi overlay from a 1 MiB raw ART backup of the same unit and the pinned ath11k archive. Keep the backup, overlay and resulting FIT private. Factory MAC assignment remains unresolved in this RAM profile.

## Compatibility and validation

The [original stability patch](../patches/0002-ax53-integrated-stability.patch) targets a different OpenWrt revision. The NSS tree already includes the ath11k wake CE fix and uses different memory profiles and Q6 drivers. The Realtek and UNIPHY changes still need review before porting.

The local FIT passed kernel and device tree hash checks. Earlier hardware results are summarized in the [NSS test status](../README.md#nss-test-status). The [current test unit](persistence/README.md#inside-the-primary-slot) uses dynamic UBI volumes. Two [LuCI upgrades](sysupgrade/README.md) retained all 34 backup files on that development build. Long-term stability and routed WAN performance remain open.
