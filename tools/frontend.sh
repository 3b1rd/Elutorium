#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
project=$PWD
cd build/firefox-153.9.0
export MOZCONFIG=$PWD/mozconfig.front
sed -e 's/obj-elutorium/obj-frontend/' -e '/--enable-optimize/d' -e '/--disable-debug-symbols/d' mozconfig > "$MOZCONFIG"
./mach configure --disable-bootstrap --disable-compile-environment
python3 "$project/tools/check_build.py" obj-frontend/config.status
./mach build faster
