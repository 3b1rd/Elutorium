#!/usr/bin/env bash
# Assemble prebuilt target binaries without starting a target process.
set -euo pipefail
cd "$(dirname "$0")/.."
arch=${1:?Use package.sh}
case $arch in x86_64|aarch64) ;; *) exit 2;; esac
id=io.elutorium.Browser
platform=org.gnome
branch=50
runtime_repo=https://dl.flathub.org/repo/flathub.flatpakrepo
version=$(awk '/^Version:/ {print $2}' packaging/elutorium.spec)
out=$PWD/build/FLATPAKS
mkdir -p "$out" build/tmp
tmp=$(mktemp -d "$PWD/build/tmp/flatpak.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
app=$tmp/app
mkdir -p "$app/var"
bash tools/stage.sh "$tmp/root" "$arch"
mv "$tmp/root/usr" "$app/files"
files=$app/files
sed -i 's/"browser.download.useDownloadDir", true/"browser.download.useDownloadDir", false/' "$files/lib/elutorium/ui/defaults.js"
sed -i 's|/usr/lib/elutorium|/app/lib/elutorium|g' "$files/bin/elutorium"
sed -i "s|^Exec=.*|Exec=elutorium|;s|^Icon=.*|Icon=$id|" "$files/share/applications/$id.desktop"
icons=$files/share/icons/hicolor/scalable/apps
mv "$icons/elutorium.svg" "$icons/$id.svg"
python3 - "$files/lib/elutorium/runtime/bin/python3.12" "$arch" <<'PY'
from pathlib import Path
import sys
with Path(sys.argv[1]).open('rb') as f:
    h = f.read(20)
if h[:6] != b'\x7fELF\x02\x01' or int.from_bytes(h[18:], 'little') != {'x86_64':62,'aarch64':183}[sys.argv[2]]:
    sys.exit('Python runtime architecture mismatch')
PY
cat > "$app/metadata" <<META
[Application]
name=$id
runtime=${platform}.Platform/$arch/$branch
sdk=${platform}.Sdk/$arch/$branch
META
flatpak build-finish --command=elutorium --share=network --share=ipc \
    --socket=wayland --socket=fallback-x11 --socket=pulseaudio --device=dri \
    --env=GTK_USE_PORTAL=1 "$app"
flatpak build-export --arch="$arch" "$tmp/repo" "$app" stable
install -m755 install-flatpak.sh "$out/install-flatpak.sh"
flatpak build-bundle --arch="$arch" "--runtime-repo=$runtime_repo" \
    "$tmp/repo" "$tmp/app.flatpak" "$id" stable
test -s "$tmp/app.flatpak"
mv -f "$tmp/app.flatpak" "$out/elutorium-$version.$arch.flatpak"
