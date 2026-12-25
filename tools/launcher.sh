#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
arch=${1:?Target architecture required}
case "$arch" in x86_64|aarch64) ;; *) exit 2;; esac
target=$arch-unknown-linux-musl
mkdir -p build
if ! rustup run stable rustc --version 2>/dev/null | awk -F'[ .]' 'NR==1 { ok=($2>1 || ($2==1 && $3>=89)) } END { exit !ok }'; then
    rustup toolchain install stable --profile minimal
fi
rustup target add --toolchain stable "$target"
RUSTFLAGS="-C linker=rust-lld -C target-feature=+crt-static" \
    rustup run stable cargo build --locked --release --target "$target" --target-dir build/cargo
install -m755 "build/cargo/$target/release/elutorium" "build/launcher-$arch"
python3 -B - "$arch" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, 'tools')
from offline import verify
verify(Path('build/launcher-' + sys.argv[1]), sys.argv[1])
PY
