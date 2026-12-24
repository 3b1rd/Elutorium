#!/usr/bin/env bash
# Fedora x86_64 host with the native Elutorium build prerequisites.
set -euo pipefail
cd "$(dirname "$0")"
kit=$(pwd -P)
[[ $kit =~ ^/[a-zA-Z0-9_./+-]+$ && $(uname -m) == x86_64 && $EUID != 0 ]] || { echo "Use a regular x86_64 account and a path without spaces."; exit 1; }
jobs=${ELUTORIUM_JOBS:-4}
[[ $jobs =~ ^[1-9][0-9]*$ ]] || exit 2
mkdir -p build
exec 9>>build/native.lock
flock -n 9 || { echo "Build already running."; exit 1; }
export PYTHONDONTWRITEBYTECODE=1
exec > >(tee -a build/bookworm.log) 2>&1
trap 'echo "Stopped at line $LINENO. See build/bookworm.log" >&2' ERR
if ! command -v podman >/dev/null; then sudo dnf install -y podman; fi
for tool in clang clang++ ld.lld readelf pkg-config python3 make rustup curl tar xz; do
    command -v "$tool" >/dev/null || { echo "Missing host build tool: $tool"; exit 1; }
done
unset CC CXX HOST_CC HOST_CXX LD AR AS CFLAGS CXXFLAGS CPPFLAGS LDFLAGS RUSTFLAGS RUSTC CARGO MOZ_OBJDIR MOZCONFIG CARGO_TARGET_DIR CARGO_BUILD_TARGET PKG_CONFIG_PATH PKG_CONFIG_LIBDIR PKG_CONFIG_SYSROOT_DIR CPATH CPLUS_INCLUDE_PATH LIBRARY_PATH ELUTORIUM_TEST_DRIVER
export RUSTUP_TOOLCHAIN=${ELUTORIUM_RUST_TOOLCHAIN:-stable}
rustup target add x86_64-unknown-linux-gnu aarch64-unknown-linux-gnu
compiler=$(rustup which rustc)
export PATH="${compiler%/*}:$PATH"
for lib in /usr/lib64/llvm*/lib64/libclang.so /usr/lib64/libclang.so; do
    if [[ -f $lib && -z ${LIBCLANG_PATH:-} ]]; then export LIBCLANG_PATH=${lib%/*}; fi
done
tree=$kit/build/firefox-153.9.0
if [[ ! -d $tree ]]; then bash tools/source.sh; fi
python3 tools/fix_manifest.py "$tree"
python3 tools/overlay.py "$tree" --sync
if [[ -z ${ELUTORIUM_WASI_SYSROOT:-} ]]; then
    echo "Using the previous Fedora build setting: Wasm library isolation disabled. Supply ELUTORIUM_WASI_SYSROOT to enable it."
fi
archs=(x86_64 aarch64)
for cpu in "${archs[@]}"; do
    deb=amd64
    if [[ $cpu == aarch64 ]]; then deb=arm64; fi
    triple=$cpu-linux-gnu
    root=$kit/build/bookworm-$cpu
    if [[ ! -f $root/.ready ]]; then
        [[ ! -e $root ]] || { echo "Incomplete sysroot: $root"; exit 1; }
        tmp=$(mktemp -d "$kit/build/sysroot.XXXXXXXX")
        trap 'rm -rf -- "$tmp"' EXIT
        podman run --rm -i docker.io/library/debian:bookworm-slim bash -s -- "$deb" <tools/bookworm-root.sh |
            tar --no-same-owner -xf - -C "$tmp"
        python3 - "$tmp" <<'PY'
import os,sys
from pathlib import Path
root=Path(sys.argv[1])
for p in root.rglob('*'):
    if p.is_symlink() and (s:=os.readlink(p)).startswith('/'):
        p.unlink()
        p.symlink_to(os.path.relpath(root/s.lstrip('/'),p.parent))
PY
        touch "$tmp/.ready"
        mv -T "$tmp" "$root"
        trap - EXIT
    fi
    gcc=$root/usr/lib/gcc/$triple/12
    [[ -f $gcc/crtbeginS.o && -f $root/usr/include/$triple/c++/12/bits/c++config.h ]]
    cfg=$kit/build/mozconfig-bookworm-$cpu
    sed -e "s|^mk_add_options MOZ_OBJDIR=.*|mk_add_options MOZ_OBJDIR=@TOPSRCDIR@/obj-bookworm-$cpu|" \
        -e '/^if test .*uname -m.*x86_64.*then$/,/^fi$/d' packaging/mozconfig > "$cfg.new"
    {
        echo "ac_add_options --target=$cpu-unknown-linux-gnu"
        echo "ac_add_options --with-sysroot=$root"
        echo "ac_add_options --disable-bootstrap"
        echo "export CC='clang --gcc-install-dir=$gcc'"
        echo "export CXX='clang++ --gcc-install-dir=$gcc'"
        if [[ $cpu == x86_64 ]]; then echo "ac_add_options --disable-eme"; fi
        if [[ -n ${LIBCLANG_PATH:-} ]]; then echo "ac_add_options --with-libclang-path=$LIBCLANG_PATH"; fi
        if [[ -n ${ELUTORIUM_WASI_SYSROOT:-} ]]; then
            [[ $ELUTORIUM_WASI_SYSROOT =~ ^/[a-zA-Z0-9_./+-]+$ ]] || exit 2
            echo "ac_add_options --with-wasi-sysroot=$ELUTORIUM_WASI_SYSROOT"
        else
            echo "ac_add_options --without-wasm-sandboxed-libraries"
        fi
    } >> "$cfg.new"
    if cmp -s "$cfg" "$cfg.new"; then rm "$cfg.new"; else mv "$cfg.new" "$cfg"; fi
    clang++ --target="$triple" --sysroot="$root" --gcc-install-dir="$gcc" -fuse-ld=lld \
        -std=c++20 -x c++ - -o "build/probe-$cpu" <<'CPP'
#include <string>
#include <features.h>
static_assert(__GLIBC__ == 2 && __GLIBC_MINOR__ == 36);
int main(int argc,char** argv){ return std::string(argv[0]).size()==0; }
CPP
    PKG_CONFIG_SYSROOT_DIR="$root" PKG_CONFIG_LIBDIR="$root/usr/lib/$triple/pkgconfig:$root/usr/share/pkgconfig:$root/usr/lib/pkgconfig" pkg-config --print-errors --exists gtk+-3.0
    (cd "$tree"; MOZCONFIG="$cfg" ./mach configure)
    obj=$tree/obj-bookworm-$cpu
    python3 tools/check_build.py "$obj/config.status"
    grep -Fq "'RUST_TARGET': '$cpu-unknown-linux-gnu'" "$obj/config.status"
    grep -Fq "$root" "$obj/config.status"
done
for cpu in "${archs[@]}"; do
    obj=$tree/obj-bookworm-$cpu
    (cd "$tree"; export MOZCONFIG="$kit/build/mozconfig-bookworm-$cpu"
     ./mach build -j"$jobs"
     make -C "$obj/browser/installer" make-package)
    python3 tools/check_engine.py "$obj/dist/firefox" "$cpu" --glibc --bookworm
done
set -- all
source tools/sdk.sh
python3 tools/promote.py "$store" "$tree"
