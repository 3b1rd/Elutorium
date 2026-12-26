#!/usr/bin/env bash
# Install an adjacent release bundle or a file supplied as the first argument.
set -euo pipefail
dir=$(cd "$(dirname "$0")" && pwd -P)
arch=$(uname -m)
bundle=${1:-"$dir/elutorium-1.2.0.$arch.flatpak"}
[[ -s $bundle ]] || { echo "Missing bundle: $bundle" >&2; exit 1; }
case "$arch" in x86_64|aarch64) ;; *) echo "Unsupported CPU: $arch" >&2; exit 2 ;; esac
runtime=org.gnome.Platform/$arch/50
remote=flathub
url=https://dl.flathub.org/repo/flathub.flatpakrepo
if ! flatpak info --user --runtime "$runtime" >/dev/null 2>&1; then
    flatpak remote-add --user --if-not-exists "$remote" "$url"
    flatpak install --user -y "$remote" "runtime/$runtime"
fi
flatpak install --user --bundle -y "$bundle"
