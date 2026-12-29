# AX53 v1 NSS source notes

This variant reuses the board mapping and calibration findings from the [original AX53 port](../docs/HARDWARE.md). The private test profile builds an initramfs FIT (`config@mp02.1`) for the original TP-Link U-Boot. This profile disables the Linux NAND controller and sysupgrade. It uses standard router defaults with a separate WAN and LAN DHCP service. Test on an isolated network.

The [NAND persistence report](persistence/README.md) covers the boot selector, UBI volume layout and readback results. The [offline NAND build](../guides/05-nand-installation.md#build-a-primary-slot-image) adds [0003](persistence/0003-ax53-v1-nand.patch) in a separate tree. This patch enables NAND access and factory MAC handling. Apply [sysupgrade patch 0004](sysupgrade/README.md) after 0003 for the dynamic NAND layout. Keep both patches out of the TFTP test build.

The [stock installer](installer/README.md) is a third profile. [Patch 0005](installer/0005-ax53-v1-stock-installer.patch) applies only after packaging the NAND build. The [installer build](../guides/05-nand-installation.md#build-a-matching-installer) keeps runtime ART calibration, changes the boot arguments and restricts writes to the primary slot. The installed firmware retains the normal patch 0004 updater.

## AX53-NSS version

[VERSION](VERSION) holds the next planned version. The Wi-Fi preparation step stamps the OpenWrt display templates for both RAM and NAND builds. LuCI shows the label under **Status ? Overview ? Firmware Version**. SSH and UART show it in the login banner. Run `ubus call system board` to see the release description.

- A development build shows `AX53-NSS v0.1.0-dev+0123abcd`, with the first eight characters of this fork's commit.
- Changes under `nss/` or to the build workflow append `.dirty`. A source archive without Git metadata uses `-dev+local`.
- Only a clean build of a commit tagged exactly `v<version>` gets the plain version. Update `VERSION` for the next development cycle after a release.

The upstream revision still identifies the pinned OpenWrt source. The [sysupgrade package](sysupgrade/README.md#package-the-compiled-images) records the fork version separately in `ax53.version`. The compatibility version stays independent.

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
- [prepare-wifi.py](prepare-wifi.py) uses the pinned ath11k archive. For NAND, `--nand` installs the [runtime ART reader](persistence/ax53-art.sh) and two links into tmpfs. The RAM profile still embeds data from a 1 MiB ART backup. Keep its FIT and the backup private.

## Compatibility and validation

The [original stability patch](../patches/0002-ax53-integrated-stability.patch) targets a different OpenWrt revision. The NSS tree already includes the ath11k wake CE fix and uses different memory profiles and Q6 drivers. The Realtek and UNIPHY changes still need review before porting.

The local FIT passed kernel and device tree hash checks. Earlier hardware results are summarized in the [NSS test status](../README.md#nss-test-status). The [current test unit](persistence/README.md#inside-the-primary-slot) uses dynamic UBI volumes. Two LuCI upgrades and a later SSH transition retained all 34 backup files on that development build. See [guide 07](../guides/07-sysupgrade.md) for the procedure. Long-term stability and routed WAN performance remain open.
