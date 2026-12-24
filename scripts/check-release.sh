#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 GITHUB_RUN_ID" >&2
    exit 2
fi
case $1 in
    ''|*[!0-9]*) echo "Expected a numeric GitHub Actions run ID" >&2; exit 2 ;;
esac

release="https://github.com/louis16s/ACRH17-OpenWrt/releases/download/build-$1"
workdir=$(mktemp -d)
trap 'rm -rf "$workdir"' EXIT
cd "$workdir"

download() {
    curl -fsSL --max-time 90 --proxy "${ACRH17_GITHUB_PROXY-socks5h://127.0.0.1:10808}" \
        --output "$1" "$release/$1"
}

if ! download sha256sums; then
    echo "Cannot fetch the release checksums. Check the run or proxy connection." >&2
    echo "https://github.com/louis16s/ACRH17-OpenWrt/actions/runs/$1" >&2
    exit 1
fi

for variant in openwrt immortalwrt; do
    image="$variant-campus-$variant-ipq40xx-generic-asus_rt-ac42u-squashfs-sysupgrade.bin"
    awk -v name="$image" '
        NF == 2 && length($1) == 64 && $1 ~ /^[0-9a-f]+$/ &&
        ($2 == name || $2 == "*" name) { print $1 "  " name; count++ }
        END { if (count != 1) exit 1 }
    ' sha256sums > "$image.sha256" || {
        echo "Missing or duplicate SHA-256 entry for $image" >&2
        exit 1
    }
    download "$image"
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum -c "$image.sha256"
    else
        shasum -a 256 -c "$image.sha256"
    fi
done
