#!/usr/bin/env bash
# Run inside an ephemeral Debian amd64 container. Never execute target packages.
set -euo pipefail
arch=$1
case $arch in amd64) ;; arm64) dpkg --add-architecture arm64;; *) exit 2;; esac
apt-get update >&2
mkdir -p /tmp/debs/partial /tmp/root
touch /tmp/empty-status
packages=(libc6-dev libgcc-12-dev libstdc++-12-dev libgtk-3-dev libdbus-glib-1-dev
 libxt-dev libx11-xcb-dev libxcomposite-dev libxdamage-dev libxrandr-dev libxfixes-dev
 libasound2-dev libpulse-dev libdrm-dev libgbm-dev libegl-dev libgl-dev libwayland-dev
 libxkbcommon-dev libnss3-dev libnspr4-dev libfontconfig-dev libfreetype-dev
 libatomic1 libffi-dev libv4l-dev libevent-dev libnotify-dev zlib1g-dev)
apt-get -o Dir::State::status=/tmp/empty-status -o Dir::Cache::archives=/tmp/debs \
  -o Acquire::Retries=3 --no-install-recommends --download-only -y install "${packages[@]/%/:$arch}" >&2
for f in /tmp/debs/*_"$arch".deb /tmp/debs/*_all.deb; do
    [[ -f $f ]] || continue
    dpkg-deb -x "$f" /tmp/root
done
cd /tmp/root
mkdir -p etc
cp /etc/debian_version etc/
tar -cf - etc/debian_version usr/include usr/lib usr/share/pkgconfig lib
