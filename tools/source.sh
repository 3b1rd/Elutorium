#!/bin/bash
# Prepare a fresh release tree. Refuse to overwrite a developer's checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
project=$PWD
mkdir -p build
cd build
src=firefox-153.9.0
archive=firefox-153.9.0esr.source.tar.xz
digest=fbb4216481440e9c3ba390c3ca1522d751dfafade5e7c3befcf61a569fe0c7b7563b65d7cb94d817f88b781bc08d7b891d1ffba6f562beee083897c9c5317a23
if [[ -e "$src" ]]; then echo "Already exists: $PWD/$src" >&2; exit 1; fi
if [[ ! -f $archive ]]; then
  curl -fL --retry 3 "https://archive.mozilla.org/pub/firefox/releases/153.9.0esr/source/$archive" -o "$archive.part"
  mv "$archive.part" "$archive"
fi
echo "$digest  $archive" | sha512sum -c
tar xf "$archive"
python3 "$project/tools/overlay.py" "$src"
python3 "$project/tools/lean.py" "$src"
python3 "$project/tools/preloader.py" "$src"
cp "$project/packaging/mozconfig" "$src/mozconfig"
echo "Prepared $PWD/$src"
