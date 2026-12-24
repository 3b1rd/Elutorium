#!/bin/bash
# Local build, incremental by default. Packaging is opt-in.
set -euo pipefail
cd "$(dirname "$0")/.."
project=$PWD
cd build/firefox-153.9.0
export MOZCONFIG="$PWD/mozconfig"
obj=$PWD/obj-elutorium
if [[ ! -s "$obj/config.status" || "$MOZCONFIG" -nt "$obj/config.status" ]]; then
    ./mach configure
fi
python3 "$project/tools/check_build.py" "$obj/config.status"
./mach build -j"${ELUTORIUM_JOBS:-2}"
test -x "$obj/dist/bin/firefox"
test -s "$obj/dist/bin/libxul.so"
install -Dm644 "$project/ui/policies.json" "$obj/dist/bin/distribution/policies.json"
if [[ ${ELUTORIUM_PACKAGE:-0} == 1 ]]; then python3 "$project/tools/fix_manifest.py" "$PWD"; make -C "$obj/browser/installer" make-package; fi
if [[ -e "$project/engine" && ! -L "$project/engine" ]]; then
    echo "Existing engine directory preserved. Build in $obj/dist/bin" >&2
    exit 1
fi
ln -sfnT "$obj/dist/bin" "$project/engine"
echo "Export the engine to the SDK, then run bash package.sh all."
