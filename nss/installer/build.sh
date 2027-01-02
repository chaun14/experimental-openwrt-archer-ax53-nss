#!/usr/bin/env bash
# Run once from the completed NAND tree. Keep the two outputs outside it.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
images=$(realpath "${1:?Pass the build-ubi.py output directory}")
output=${2:?Pass a new installer directory}
test ! -e "$output"
(cd "$images" && sha256sum -c SHA256SUMS)
packages=("$images"/openwrt-ax53-v1-nss-v*-sysupgrade.bin)
test "${#packages[@]}" -eq 1
package=${packages[0]}
digest=$(sha256sum "$package" | cut -d' ' -f1)
grep -Fxq "$digest  ${package##*/}" "$images/SHA256SUMS"

# Reuse the NAND build's runtime ART overlay, toolchain, feeds and package cache.
grep -qx 'CONFIG_TARGET_ROOTFS_SQUASHFS=y' .config
grep -qx '# CONFIG_TARGET_ROOTFS_INITRAMFS is not set' .config
cmp "$here/../persistence/ax53-art.sh" files/lib/functions/ax53-art.sh
patch="$here/0005-ax53-v1-stock-installer.patch"
git apply --check "$patch"
git apply "$patch"
platform=target/linux/qualcommax/ipq50xx/base-files/lib/upgrade/platform.sh
test "$(grep -c '@AX53_SYSUPGRADE_SHA256@' "$platform")" -eq 1
sed -i "s/@AX53_SYSUPGRADE_SHA256@/$digest/" "$platform"
sh -n "$platform"
sh -n package/base-files/files/lib/upgrade/nand.sh
sed -i 's/AX53-NSS v/AX53-NSS stock installer RAM v/' \
    package/base-files/files/{etc/openwrt_release,etc/banner,usr/lib/os-release}

sed -i -e 's/^CONFIG_TARGET_ROOTFS_SQUASHFS=y$/# CONFIG_TARGET_ROOTFS_SQUASHFS is not set/' \
       -e 's/^# CONFIG_TARGET_ROOTFS_INITRAMFS is not set$/CONFIG_TARGET_ROOTFS_INITRAMFS=y/' .config
echo CONFIG_TARGET_INITRAMFS_COMPRESSION_GZIP=y >> .config
make defconfig
grep -qx '# CONFIG_TARGET_ROOTFS_SQUASHFS is not set' .config
for option in TARGET_ROOTFS_INITRAMFS TARGET_INITRAMFS_COMPRESSION_GZIP ATH11K_NSS_SUPPORT PACKAGE_luci-light PACKAGE_luci-app-package-manager; do
    grep -qx "CONFIG_${option}=y" .config
done
grep -qxF '# CONFIG_FEED_nss is not set' .config
jobs=${JOBS:-$(nproc)}
make -j"$jobs" download
make package/base-files/clean
make -j"$jobs" || make -j1 V=s
python3 "$here/package.py" "$package" "$output"
