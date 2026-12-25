#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
dest=${1:?staging root required}
arch=${2:?CPU required}
case "$arch" in x86_64|aarch64) ;; *) exit 2;; esac
[[ "$dest" == /* && "$dest" != / ]]
: "${ELUTORIUM_ENGINE:?Run package.sh from the project root}"
python3 tools/check_engine.py "$ELUTORIUM_ENGINE" "$arch"
p=$dest/usr/lib/elutorium
mkdir -p "$p/tools"
cp -r ui "$p/"
cp -a "$ELUTORIUM_ENGINE" "$p/engine"
python3 -B tools/brand.py "$p/engine"
install -Dm644 ui/policies.json "$p/engine/distribution/policies.json"
cp -r build/sx "$p/sx"
install -m644 packaging/version_frozen.py "$p/sx/searx/version_frozen.py"
cp -r "build/runtime-$arch" "$p/runtime"
cp tools/worker.py "$p/tools/"
python3 tools/core_patch.py "$p/sx/searx"
hostpy=${ELUTORIUM_BUILD_PYTHON:-}
if [[ -z "$hostpy" ]]; then
    hostpy=$(uv python find --managed-python 3.12.16 2>/dev/null || true)
    if [[ -z "$hostpy" ]]; then
        uv python install --no-bin 3.12.16
        hostpy=$(uv python find --managed-python 3.12.16)
    fi
fi
"$hostpy" -ISB tools/bytecode.py "$p"
python3 tools/pages.py "$p/ui"
install -m755 "build/launcher-$arch" "$p/launcher"
chmod -R u+rwX,go+rX,go-w "$p"
install -Dm755 packaging/elutorium "$dest/usr/bin/elutorium"
install -Dm644 packaging/elutorium.desktop "$dest/usr/share/applications/io.elutorium.Browser.desktop"
install -Dm644 ui/mark.svg "$dest/usr/share/icons/hicolor/scalable/apps/elutorium.svg"
install -Dm644 LICENSE "$dest/usr/share/doc/elutorium/copyright"
install -Dm644 packaging/search.lock "$dest/usr/share/doc/elutorium/search.lock"
