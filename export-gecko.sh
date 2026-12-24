#!/usr/bin/env bash
set -euo pipefail
project=$(pwd -P)
kit=$(cd "$(dirname "$0")" && pwd -P)
source "$kit/tools/sdk.sh"
tree=$project/build/firefox-$version
[[ -x $tree/mach ]] || { echo "Run from the original Elutorium project root." >&2; exit 1; }
exec 9>>"$project/build/native.lock"
flock -n 9 || { echo "Wait for the Gecko build to finish." >&2; exit 1; }
for arch in "${targets[@]}"; do
    obj=$tree/obj-elutorium
    cfg=$tree/mozconfig
    if [[ $arch == aarch64 ]]; then
        obj+=-aarch64
        cfg=$project/build/mozconfig-aarch64
    fi
    python3 "$kit/tools/check_engine.py" "$obj/dist/bin" "$arch" --raw
    python3 "$kit/tools/check_build.py" "$obj/config.status"
    python3 "$kit/tools/fix_manifest.py" "$tree"
    src=$obj/dist/firefox
    if [[ ! -s $src/browser/omni.ja || $obj/dist/bin/libxul.so -nt $src/libxul.so || ${ELUTORIUM_REPACK:-0} == 1 ]]; then
        [[ -s $cfg ]] || { echo "Missing $cfg" >&2; exit 1; }
        (cd "$tree"; export MOZCONFIG="$cfg"; unset MOZ_OBJDIR; make -C "$obj/browser/installer" make-package)
    fi
    python3 "$kit/tools/check_engine.py" "$src" "$arch"
    [[ -L $store/$arch || ! -e $store/$arch ]] || { echo "Existing directory preserved: $store/$arch" >&2; exit 1; }
    snapshot=$(mktemp -d "$store/$arch.XXXXXXXX")
    trap 'rm -rf -- "$snapshot"' EXIT
    cp -a --reflink=auto "$src" "$snapshot/engine"
    python3 "$kit/tools/check_engine.py" "$snapshot/engine" "$arch"
    (cd "$snapshot/engine"; find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > ../SHA256SUMS)
    ln -s "$(basename "$snapshot")/engine" "$snapshot/current"
    trap - EXIT
    mv -Tf "$snapshot/current" "$store/$arch"
    echo "Exported $arch to $store/$arch ($snapshot)"
done
