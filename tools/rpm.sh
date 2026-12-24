#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/tmp
arch=$(uname -m)
if [[ ${1:-} == --target ]]; then arch=$2; fi
glibc=$(python3 tools/check_engine.py "${ELUTORIUM_ENGINE:?Use package.sh}" "$arch" --glibc)
echo "Minimum glibc for $arch: $glibc"
[[ ${ELUTORIUM_RUNTIME_READY:-} == "$arch" ]] || python3 tools/offline.py "$arch"
export TMPDIR="$PWD/build/tmp"
rpmbuild -bb --define "engine_glibc $glibc" --define "_buildhost localhost" "$@" --define "_topdir $PWD/build" --define "_sourcedir $PWD" \
  --define "_tmppath $PWD/build/tmp" --define '__os_install_post %{nil}' packaging/elutorium.spec
