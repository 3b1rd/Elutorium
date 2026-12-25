#!/usr/bin/env bash
# Install an adjacent release bundle or a file supplied as the first argument.
set -euo pipefail
dir=$(cd "$(dirname "$0")" && pwd -P)
arch=$(uname -m)
bundle=${1:-"$dir/elutorium-1.1.6.$arch.flatpak"}
[[ -s $bundle ]] || { echo "Missing bundle: $bundle" >&2; exit 1; }
runtime=org.fedoraproject.Platform/$arch/f45
if ! flatpak info --user --runtime "$runtime" >/dev/null 2>&1; then
    flatpak remote-add --user --if-not-exists fedora oci+https://registry.fedoraproject.org
    flatpak install --user -y fedora "$runtime"
fi
flatpak install --user --bundle -y "$bundle"
