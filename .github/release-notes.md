Experimental OpenWrt with NSS offload for **TP-Link Archer AX53 (EU) v1** only.

OpenWrt `@REVISION@` · Linux `@KERNEL@` · [NSS source](@NSS@) · [Feeds](@SOURCE@/nss/README.md#source-revisions) · [Build configuration](@SOURCE@/nss/ax53.config) · [CI run](@RUN@)

## Release notes

<!-- Summarize the changes in this release here. -->

## Downloads

Download `SHA256SUMS` and [verify your file](@SOURCE@/nss/sysupgrade/README.md#downloads) before flashing. Never upload these files to the TP-Link web updater.

## First install from TP-Link firmware

[Start with the guide index](@SOURCE@/guides/README.md)

## Upgrade an existing AX53-NSS installation

Download `openwrt-ax53-v1-nss-@TAG@-sysupgrade.bin`. [Check compatibility and back up your settings](@SOURCE@/guides/07-sysupgrade.md). In LuCI, open **System > Backup / Flash Firmware > Flash image**, select the BIN and check the SHA-256. Keep settings enabled. Cancel if LuCI asks you to force the upgrade.

[Recovery](@SOURCE@/guides/06-restoring-stock.md) · [Known issues](@SOURCE@/docs/KNOWN-ISSUES.md)
