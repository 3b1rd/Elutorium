#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-$(uname -m)}" in
    x86_64|amd64) arch=x86_64; deb=amd64;;
    aarch64|arm64) arch=aarch64; deb=arm64;;
    *) echo "Use amd64 or arm64" >&2; exit 2;;
esac
mkdir -p build/{tmp,DEBS}
export TMPDIR="$PWD/build/tmp"
glibc=$(python3 tools/check_engine.py "${ELUTORIUM_ENGINE:?Use package.sh}" "$arch" --glibc --bookworm)
echo "Minimum glibc for $arch: $glibc"
[[ ${ELUTORIUM_RUNTIME_READY:-} == "$arch" ]] || python3 tools/offline.py "$arch"
dest=$(mktemp -d)
trap 'rm -rf -- "$dest"' EXIT
chmod 755 "$dest"
bash tools/stage.sh "$dest" "$arch"
mkdir -p "$dest/DEBIAN"
version=$(awk '/^Version:/ {print $2}' packaging/elutorium.spec)
size=$(du -sk "$dest/usr" | cut -f1)
sed -e "s/@GLIBC@/$glibc/g" -e "s/@ARCH@/$deb/g" -e "s/@VERSION@/$version/g" -e "s/@SIZE@/$size/g" packaging/control.in >"$dest/DEBIAN/control"
dpkg-deb --root-owner-group -Zxz -z2 --build "$dest" "build/DEBS/elutorium_${version}-1_${deb}.deb"
