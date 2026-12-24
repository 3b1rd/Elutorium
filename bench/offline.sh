#!/bin/bash
set -euo pipefail
umask 077
engine=$(realpath -e "${1:?Firefox executable required}")
out=${2:?New output directory required}
mkdir -- "$out"
runtime=$(mktemp -d /dev/shm/elutorium-XXXXXXXX)
export XDG_RUNTIME_DIR="$runtime"
trap 'rm -rf -- "$runtime"' EXIT
export ELUTORIUM_TEST_OFFLINE=1
unshare -Urn python3 "$(dirname "$0")/idle.py" "$engine" "$out/profile-data" "${3:-150}" >"$out/log.jsonl" 2>"$out/stderr"
du -ab "$XDG_RUNTIME_DIR" >"$out/runtime-sizes.txt"
