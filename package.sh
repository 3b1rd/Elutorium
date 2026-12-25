#!/usr/bin/env bash
set -euo pipefail
kit=$(cd "$(dirname "$0")" && pwd -P)
format=${2:-all}
case $format in all|both|deb|rpm|flatpak|check) ;; *) echo "Use all, both, deb, rpm, flatpak or check" >&2; exit 2;; esac
case ${1:-all} in all|amd64|arm64|x86_64|aarch64) ;; *) echo "Use amd64, arm64 or all" >&2; exit 2;; esac
source "$kit/tools/build-deps.sh"
ensure_build_tools "$format"
source "$kit/tools/sdk.sh"
for arch in "${targets[@]}"; do
    [[ -d $store/$arch ]] || { echo "Missing $store/$arch. Run export-gecko.sh $arch first." >&2; exit 1; }
    engine=$(realpath -e "$store/$arch")
    echo "Checking $arch: $engine"
    flags=()
    if [[ $format =~ ^(all|both|deb)$ ]]; then flags+=(--bookworm); fi
    python3 "$kit/tools/check_engine.py" "$engine" "$arch" "${flags[@]}"
    (cd "$engine"; sha256sum --quiet -c ../SHA256SUMS)
done
if [[ $format == check ]]; then echo "SDK verified."; exit 0; fi
cd "$kit"
if [[ $format == all || $format == flatpak ]]; then source tools/runtime-repo.sh; fi
mkdir -p build
release=$(awk '/^Version:/ {print $2}' packaging/elutorium.spec)
outputs=()
for arch in "${targets[@]}"; do
    ELUTORIUM_ENGINE=$(realpath -e "$store/$arch")
    export ELUTORIUM_ENGINE
    bash tools/launcher.sh "$arch"
    export UV_PYTHON_INSTALL_DIR=${UV_PYTHON_INSTALL_DIR:-"$kit/build/interpreters"}
    python3 tools/offline.py "$arch"
    export ELUTORIUM_RUNTIME_READY=$arch
    if [[ $format =~ ^(all|both|deb)$ ]]; then
        bash tools/deb.sh "$arch"
        deb=amd64
        if [[ $arch == aarch64 ]]; then deb=arm64; fi
        outputs+=("DEBS/elutorium_${release}-1_${deb}.deb")
    fi
    if [[ $format =~ ^(all|both|rpm)$ ]]; then
        bash tools/rpm.sh --target "$arch"
        outputs+=("RPMS/$arch/elutorium-$release-1.$arch.rpm")
    fi
    if [[ $format == all || $format == flatpak ]]; then
        bash tools/flatpak.sh "$arch"
        outputs+=("FLATPAKS/elutorium-$release.$arch.flatpak")
    fi
done
cd build
manifest=SHA256SUMS
if (( ${#outputs[@]} != 6 )); then manifest="SHA256SUMS-${1:-all}-$format"; fi
tmp=$(mktemp .checksums.XXXXXXXX)
trap 'rm -f -- "$tmp"' EXIT
for file in "${outputs[@]}"; do
    [[ -s $file ]] || { echo "Missing package: $file" >&2; exit 1; }
    (cd "$(dirname "$file")" && sha256sum "${file##*/}") >> "$tmp"
    echo "$PWD/$file"
done
mv -f "$tmp" "$manifest"
echo "$PWD/$manifest"
