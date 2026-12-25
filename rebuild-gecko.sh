#!/usr/bin/env bash
# Fedora x86_64 host with the native Elutorium build prerequisites.
set -euo pipefail
cd "$(dirname "$0")"
kit=$(pwd -P)
[[ $(uname -m) == x86_64 && $EUID != 0 ]] || { echo "Use a regular x86_64 account."; exit 1; }
[[ $kit =~ ^/[[:alnum:]_./+-]+$ ]] || { echo "Unsupported build path: $kit. Avoid spaces and shell metacharacters."; exit 1; }
jobs=${ELUTORIUM_JOBS:-4}
[[ $jobs =~ ^[1-9][0-9]*$ ]] || exit 2
mkdir -p build
exec 9>>build/native.lock
flock -n 9 || { echo "Build already running."; exit 1; }
export PYTHONDONTWRITEBYTECODE=1
exec > >(tee -a build/bookworm.log) 2>&1
trap 'echo "Stopped at line $LINENO. See build/bookworm.log" >&2' ERR
missing=()
python3 -c 'import sysconfig, pathlib, sys; sys.exit(not (pathlib.Path(sysconfig.get_path("include"))/"Python.h").is_file())' || missing+=(python3-devel)
command -v apt-get >/dev/null || missing+=(apt)
command -v dpkg-deb >/dev/null || missing+=(dpkg)
if (( ${#missing[@]} )); then sudo dnf install -y "${missing[@]}"; fi
for tool in apt-get dpkg-deb clang clang++ ld.lld readelf pkg-config python3 make rustup curl tar xz; do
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
# Use a host toolchain for both WebAssembly builds, independent of mach taskgraph.
if [[ -z ${ELUTORIUM_WASI_SYSROOT:-} ]]; then
    sdk=$kit/build/wasi-sdk-27.0-x86_64-linux
    if [[ ! -x $sdk/bin/clang++ ]]; then
        archive=$sdk.tar.gz
        digest=b7d4d944c88503e4f21d84af07ac293e3440b1b6210bfd7fe78e0afd92c23bc2
        curl -fL --retry 3 "https://github.com/WebAssembly/wasi-sdk/releases/download/wasi-sdk-27/${archive##*/}" -o "$archive.part"
        echo "$digest  $archive.part" | sha256sum -c -
        temp_sdk=$(mktemp -d "$kit/build/wasi.XXXXXXXX")
        trap 'rm -rf -- "$temp_sdk"' EXIT
        tar -xzf "$archive.part" --strip-components=1 -C "$temp_sdk"
        [[ -x $temp_sdk/bin/clang++ && -d $temp_sdk/share/wasi-sysroot ]]
        mv -T "$temp_sdk" "$sdk"
        trap - EXIT
        rm -f "$archive.part"
    fi
    ELUTORIUM_WASI_SYSROOT=$sdk/share/wasi-sysroot
    export WASM_CC=$sdk/bin/clang WASM_CXX=$sdk/bin/clang++
fi
[[ $ELUTORIUM_WASI_SYSROOT =~ ^/[[:alnum:]_./+-]+$ ]] || {
    echo "Unsupported WASI path: $ELUTORIUM_WASI_SYSROOT. Avoid spaces and shell metacharacters." >&2
    exit 1
}
[[ -d $ELUTORIUM_WASI_SYSROOT ]] || {
    echo "Missing WASI sysroot: $ELUTORIUM_WASI_SYSROOT" >&2
    exit 1
}
for lang in c c++; do
    compiler=${WASM_CC:-clang}
    header=string.h
    if [[ $lang == c++ ]]; then compiler=${WASM_CXX:-clang++}; header=cstring; fi
    wasm_target=wasm32-wasi
    if [[ $("$compiler" -dumpversion | cut -d. -f1) -ge 22 ]]; then wasm_target=wasm32-wasip1; fi
    printf '#include <%s>\nint main(void) { return 0; }\n' "$header" |
        "$compiler" --target="$wasm_target" --sysroot="$ELUTORIUM_WASI_SYSROOT" -x "$lang" - -o build/probe.wasm
done
echo "WASI C and C++ link checks passed."
# pkgconf may escape individual UTF-8 bytes. Gecko splits flags without unescaping.
pc=$kit/build/elutorium-pkg-config
cat > "$pc.new" <<'PY'
#!/usr/bin/env python3
import re, subprocess, sys
p = subprocess.run(["pkg-config", *sys.argv[1:]], stdout=subprocess.PIPE)
sys.stdout.buffer.write(re.sub(rb'\\(?=[\x80-\xff])', b'', p.stdout))
sys.exit(p.returncode)
PY
chmod +x "$pc.new"
if cmp -s "$pc" "$pc.new"; then rm "$pc.new"; else mv "$pc.new" "$pc"; fi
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
        bash "$kit/tools/bookworm-root.sh" "$deb" "$tmp"
        python3 - "$tmp" <<'PY'
import os,sys
from pathlib import Path
root=Path(sys.argv[1])
for p in root.rglob('*'):
    if p.is_symlink() and (s:=os.readlink(p)).startswith('/'):
        p.unlink()
        p.symlink_to(os.path.relpath(root/s.lstrip('/'),p.parent))
PY
        [[ -s $tmp/usr/lib/gcc/$triple/12/crtbeginS.o && -s $tmp/usr/include/$triple/c++/12/bits/c++config.h ]] ||
            { echo "Incomplete $deb development tree" >&2; exit 1; }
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
        echo "ac_add_options --enable-sandbox"
        echo "export PKG_CONFIG='$pc'"
        echo "export CC='clang --gcc-install-dir=$gcc'"
        echo "export CXX='clang++ --gcc-install-dir=$gcc'"
        if [[ $cpu == x86_64 ]]; then echo "ac_add_options --disable-eme"; fi
        if [[ -n ${LIBCLANG_PATH:-} ]]; then echo "ac_add_options --with-libclang-path=$LIBCLANG_PATH"; fi
        echo "ac_add_options --disable-bootstrap"
        echo "ac_add_options --with-wasi-sysroot=$ELUTORIUM_WASI_SYSROOT"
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
    grep -Fq "'MOZ_USING_WASM_SANDBOXING': '1'" "$obj/config.status" || { echo "Wasm library sandbox missing for $cpu"; exit 1; }
    grep -Fq "'RUST_TARGET': '$cpu-unknown-linux-gnu'" "$obj/config.status"
    grep -Fq "$root" "$obj/config.status"
    python3 - "$obj" "$root" "$triple" "$gcc" <<'PY'
import ast, sys, subprocess
from pathlib import Path
obj,root,triple,gcc=sys.argv[1:]
obj=Path(obj)
for stmt in ast.parse((obj/'config.status').read_text()).body:
    if isinstance(stmt,ast.Assign) and isinstance(stmt.value,ast.Dict):
        for key,value in zip(stmt.value.keys, stmt.value.values):
            if getattr(key,'value',None)=='GLIB_CFLAGS':
                flags=ast.literal_eval(value)
                break
        else:
            continue
        break
else:
    sys.exit('GLIB_CFLAGS missing in config.status')
print('Checking GLib for',triple,flags,flush=True)
for path in ('usr/include/glib-2.0/glib.h',f'usr/lib/{triple}/glib-2.0/include/glibconfig.h'):
    if not (Path(root)/path).is_file():
        sys.exit(f'Missing Debian libglib2.0-dev header: {root}/{path}')
subprocess.run(['clang++','--target='+triple,'--sysroot='+root,'--gcc-install-dir='+gcc,
    '-I'+str(obj/'dist/system_wrappers'),*flags,'-std=c++20','-fsyntax-only','-x','c++','-'],
    input=b'#include <glib.h>\n',check=True)
PY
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
