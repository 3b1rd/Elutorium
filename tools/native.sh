#!/bin/bash
# Prepare once and resume in the same object directory on subsequent runs.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
exec 9>build/native.lock
flock -n 9 || { echo "Build already running. See build/native.log" >&2; exit 1; }
tree=build/firefox-153.9.0
log=$PWD/build/native.log
echo "Build log: $log"
trap 'echo "Build stopped. Last messages:" >&2; tail -12 "$log" >&2' ERR
if [[ ! -d $tree ]]; then
    bash tools/source.sh >>"$log" 2>&1
fi
if ! grep -Fq 'Elutorium: retain a warm cache' "$tree/js/xpconnect/loader/ScriptPreloader.cpp"; then
    python3 tools/preloader.py "$tree" >>"$log" 2>&1
fi
if [[ ! -f $tree/mozconfig ]]; then
    echo "Incomplete source tree. See $log" >&2
    exit 1
fi
if [[ ${1:-} == --bootstrap ]]; then
    (cd "$tree" && ./mach bootstrap --application-choice browser)
fi
python3 tools/overlay.py "$tree" --sync >>"$log" 2>&1
bash tools/compile.sh >>"$log" 2>&1
echo "Export the engine to the SDK, then run bash package.sh all."
