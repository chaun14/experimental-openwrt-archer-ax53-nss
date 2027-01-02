# AX53 v1 NSS source notes

The NSS profiles use the [AX53 board mapping and calibration offsets](../docs/HARDWARE.md) established by [Jick238](https://github.com/Jick238/experimental-openwrt-archer-ax53/blob/7596eacce7f39443e21074bcb11194bafe743087/docs/HARDWARE.md). The private test profile builds an initramfs FIT (`config@mp02.1`) for the original TP-Link U-Boot. This profile disables the Linux NAND controller and sysupgrade. It uses standard router defaults with a separate WAN and LAN DHCP service. Test on an isolated network.

The [NAND persistence report](persistence/README.md) covers the boot selector, UBI volume layout and readback results. The [offline NAND build](../guides/05-nand-installation.md#build-a-primary-slot-image) adds [0003](persistence/0003-ax53-v1-nand.patch) in a separate tree. This patch enables NAND access and factory MAC handling. Apply [sysupgrade patch 0004](sysupgrade/README.md) after 0003 for the dynamic NAND layout. Keep both patches out of the TFTP test build.

The [stock installer](installer/README.md) is a third profile. [Patch 0005](installer/0005-ax53-v1-stock-installer.patch) applies only after packaging the NAND build. The [installer build](../guides/05-nand-installation.md#build-a-matching-installer) keeps runtime ART calibration, changes the boot arguments and restricts writes to the primary slot. The installed firmware retains the normal patch 0004 updater.

## AX53-NSS version

[VERSION](VERSION) holds the next planned version. The Wi-Fi preparation step stamps the OpenWrt display templates for both RAM and NAND builds. LuCI shows the label under **Status > Overview > Firmware Version**. SSH and UART show it in the login banner. Run `ubus call system board` to see the release description.

- A development build shows `AX53-NSS v0.1.1-dev+0123abcd`, with the first eight characters of this fork's commit.
- Changes under `nss/` or to the build workflow append `.dirty`. A source archive without Git metadata uses `-dev+local`.
- Only a clean build of a commit tagged exactly `v<version>` gets the plain version. Update `VERSION` for the next development cycle after a release.

The upstream revision still identifies the pinned OpenWrt source. The [sysupgrade package](sysupgrade/README.md#package-the-compiled-images) records the fork version separately in `ax53.version`. The compatibility version stays independent.

## Source revisions

| Component | Pinned revision |
| --- | --- |
| OpenWrt NSS, qualcommax/ipq50xx | [kuncy7/openwrt-nss-edma](https://github.com/kuncy7/openwrt-nss-edma/tree/5c3d450023b891fd8e07a4dfbca03d9c1e27f865) |
| NSS packages | [kuncy7/nss-packages](https://github.com/kuncy7/nss-packages/tree/3e0f15825fd1e1cae821352925f4195bbd1a55c7) |
| Packages | [openwrt/packages](https://github.com/openwrt/packages/tree/fd96727ede82637deb2ea6438559a6f6411ba4cf) |
| LuCI | [openwrt/luci](https://github.com/openwrt/luci/tree/e323cbcfa54eee0b74501d0433ef12847cab7b29) |

The NSS tree selects Linux 6.18.68 for IPQ50xx. The pinned LuCI revision includes the [upstream fix for the ubus connection leak in getOdhcp6cStats](https://github.com/openwrt/luci/commit/db453b7baf916c2fb0c87bec01b7d1c0e32c03b8) triggered by **Status > Overview**.

## What the fork adds

- [0001](patches/0001-ipq50xx-add-archer-ax53-v1-initramfs.patch) adapts the device tree, FIT profile, network defaults and upgrade guards to the NSS source tree.
- [0002](patches/0002-limit-ax53-v1-nss-buffers.patch) changes only the AX53 v1 NSS-to-host high watermark on core 0 from 16336 to 4608. This experimental setting aims to reduce memory pressure. Omitting it retains the NSS baseline for comparison. The effect on available memory, packet loss and burst throughput still needs a controlled comparison.
- [ax53.config](ax53.config) selects initramfs, the low-memory NSS profile, ath11k NSS support and **System > Software** in LuCI. The build uses the NSS feed to compile the drivers. It omits the NSS URL from the device's APK repositories because the OpenWrt download server does not host those packages.
- [prepare-wifi.py](prepare-wifi.py) uses the pinned ath11k archive. For NAND, `--nand` installs the [runtime ART reader](persistence/ax53-art.sh) and two links into tmpfs. The RAM profile still embeds data from a 1 MiB ART backup. Keep its FIT and the backup private.

## Compatibility and validation

Apply only the patches listed for the selected profile. The [original stability patch](https://github.com/Jick238/experimental-openwrt-archer-ax53/blob/7596eacce7f39443e21074bcb11194bafe743087/patches/0002-ax53-integrated-stability.patch) targets a different OpenWrt revision.

See [hardware test results](../docs/VALIDATION.md) and [known issues](../docs/KNOWN-ISSUES.md).
