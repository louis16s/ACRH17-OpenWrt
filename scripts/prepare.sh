#!/bin/sh
set -eu
# Invoke with the OpenWrt source tree as the working directory.
# The space after CDPATH= scopes the empty value to cd and keeps a user's
# CDPATH from making cd print a path of its own; it is not a typo.
# shellcheck disable=SC1007
PROJECT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
. "$PROJECT/sources.env"
[ -f include/toplevel.mk ] || { echo 'Run inside an OpenWrt source tree' >&2; exit 1; }
# ImmortalWrt target defaults select OpenSSL's libustream provider, which
# conflicts with this project's luci-ssl (mbedTLS) configuration.
case "$OPENWRT_REPOSITORY" in
 *immortalwrt*) python3 "$PROJECT/scripts/patch-immortal-ssl-default.py" include/target.mk ;;
esac
# mwan3_init creates the directory that service_running checks.
patch -p1 < "$PROJECT/scripts/mwan3-hotplug.patch"
# The SmartDNS init script is in the upstream tarball, not the feed checkout.
sd_patches=feeds/packages/net/smartdns/patches
case "$PACKAGES_REPOSITORY" in
 *immortalwrt*) sd_variant=immortalwrt ;;
 *openwrt*) sd_variant=openwrt ;;
 *) echo "Unsupported SmartDNS feed: $PACKAGES_REPOSITORY" >&2; exit 1 ;;
esac
test -f feeds/packages/net/smartdns/Makefile
mkdir -p "$sd_patches"
cp "$PROJECT/scripts/smartdns-state-$sd_variant.patch" "$sd_patches/998-acrh17-state.patch"
cp "$PROJECT/scripts/smartdns-loopback.patch" "$sd_patches/999-acrh17-loopback.patch"
[ ! -e package/UA3F ] || { echo 'UA3F directory already exists' >&2; exit 1; }
fetch_source() {
 git -c init.defaultBranch=main init "$3" >/dev/null
 git -C "$3" remote add origin "$1"
 git -C "$3" fetch --depth=1 origin "$2"
 git -C "$3" checkout --detach FETCH_HEAD
}
fetch_source https://github.com/SunBK201/UA3F.git "$UA3F_COMMIT" package/UA3F
python3 "$PROJECT/scripts/patch-ua3f.py" package/UA3F/openwrt/Makefile
python3 "$PROJECT/scripts/patch-ua3f-mwan3.py" package/UA3F
fetch_source https://github.com/VizzleTF/luci-theme-footstrap.git "$FOOTSTRAP_COMMIT" footstrap-source
cp -R footstrap-source/luci-theme-footstrap package/
python3 "$PROJECT/scripts/patch-footstrap-version.py" package/luci-theme-footstrap "$FOOTSTRAP_VERSION"
fetch_source https://github.com/chenmozhijin/luci-app-turboacc.git "$TURBOACC_COMMIT" turboacc-source
cp -R turboacc-source/luci-app-turboacc package/
python3 "$PROJECT/scripts/patch-turboacc.py" package/luci-app-turboacc/Makefile
python3 "$PROJECT/scripts/patch-turboacc-runtime.py" package/luci-app-turboacc
cp -R "$PROJECT/package/uuplugin" package/
cp -R "$PROJECT/files" .
