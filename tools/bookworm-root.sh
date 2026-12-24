#!/usr/bin/env bash
# Resolve dependencies without installing packages or running maintainer scripts.
set -euo pipefail
arch=${1:?Expected amd64 or arm64}
dest=${2:?Expected empty staging directory}
case $arch in amd64|arm64) ;; *) exit 2;; esac
kit=$(cd "$(dirname "$0")/.." && pwd -P)
[[ -d $dest && ! -L $dest && -z $(ls -A "$dest") ]] || exit 2
key=$kit/packaging/debian-bookworm.gpg
[[ -s $key ]] || { echo "Missing Debian archive keyring: $key" >&2; exit 1; }
base=$kit/build/apt-$arch
mkdir -p "$base"/{etc/apt.conf.d,etc/sources.list.d,etc/preferences.d,etc/trusted.gpg.d,state/lists/partial,cache/archives/partial,log}
: > "$base/state/status"
: > "$base/etc/apt.conf"
export APT_CONFIG=$base/isolated.conf
cat > "$APT_CONFIG" <<CONF
Dir::Etc "$base/etc";
Dir::Etc::parts "$base/etc/apt.conf.d";
Dir::Etc::main "$base/etc/apt.conf";
Dir::State "$base/state";
Dir::State::status "$base/state/status";
Dir::Cache "$base/cache";
Dir::Log "$base/log";
APT::Architecture "$arch";
#clear APT::Architectures;
APT::Architectures { "$arch"; };
Acquire::Languages "none";
Acquire::Retries "3";
APT::Update::Error-Mode "any";
CONF
cat > "$base/etc/sources.list" <<SOURCES
deb [arch=$arch signed-by=$key] https://deb.debian.org/debian bookworm main
deb [arch=$arch signed-by=$key] https://deb.debian.org/debian bookworm-updates main
deb [arch=$arch signed-by=$key] https://deb.debian.org/debian-security bookworm-security main
SOURCES
packages=(libc6-dev libgcc-12-dev libstdc++-12-dev libgtk-3-dev libdbus-glib-1-dev
 libxt-dev libx11-xcb-dev libxcomposite-dev libxdamage-dev libxrandr-dev libxfixes-dev
 libasound2-dev libpulse-dev libdrm-dev libgbm-dev libegl-dev libgl-dev libwayland-dev
 libxkbcommon-dev libnss3-dev libnspr4-dev libfontconfig-dev libfreetype-dev
 libatomic1 libffi-dev libv4l-dev libevent-dev libnotify-dev zlib1g-dev)
echo "Resolving Debian 12 packages for $arch"
apt-get update
find "$base/cache/archives" -maxdepth 1 -type f -name '*.deb' -delete
apt-get -y --download-only --no-install-recommends install "${packages[@]}"
shopt -s nullglob
archives=("$base"/cache/archives/*.deb)
(( ${#archives[@]} )) || { echo 'No Debian packages downloaded.' >&2; exit 1; }
echo "Extracting ${#archives[@]} packages into the $arch sysroot"
for file in "${archives[@]}"; do
    case "$file" in *_"$arch".deb|*_all.deb) ;; *) echo "Unexpected architecture: $file" >&2; exit 1;; esac
    dpkg-deb -x "$file" "$dest"
done
mkdir -p "$dest/etc"
echo 12 > "$dest/etc/debian_version"
rm -rf -- "$dest/usr/share/doc" "$dest/usr/share/man" "$dest/usr/share/locale"
rm -f -- "${archives[@]}"
