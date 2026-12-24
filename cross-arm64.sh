#!/usr/bin/env bash
# Run from the Elutorium root after preparing the native Firefox tree.
set -euo pipefail
fail() { echo "$*" >&2; exit 1; }
case "${1:-}" in
    ""|--prepare-only|--configure-only) ;;
    *) fail "Usage: bash cross-arm64.sh [--prepare-only|--configure-only]" ;;
esac
kit=$(cd "$(dirname "$0")" && pwd -P)
project=$(pwd -P)
base_root=${ELUTORIUM_SYSROOT:-$project/build/sysroot-arm64}
export ELUTORIUM_SYSROOT=$base_root
tree=$project/build/firefox-153.9.0
obj=$tree/obj-elutorium-aarch64
target=aarch64-unknown-linux-gnu
base=$kit/packaging/mozconfig
[[ -x $tree/mach && -f $base && -f $kit/tools/check_build.py ]] ||
    fail "Run from the Elutorium root with the prepared Firefox 153.9.0 sources."
grep -Fq 'Elutorium: retain a warm cache' "$tree/js/xpconnect/loader/ScriptPreloader.cpp" ||
    fail "Elutorium preloader patch missing."
exec 9>>build/native.lock
flock -n 9 || fail "Another build is running."
[[ ! -L $obj && ! $obj -ef $tree/obj-elutorium ]] || fail "Unsafe ARM64 object directory."
unset MOZ_OBJDIR MOZCONFIG CC CXX LD AR AS RUSTC CARGO RUSTFLAGS CARGO_TARGET_DIR CARGO_BUILD_TARGET CFLAGS CXXFLAGS LDFLAGS PKG_CONFIG_PATH PKG_CONFIG_LIBDIR
python3 "$kit/tools/parent.py" "$tree"
export MOZCONFIG=$project/build/mozconfig-aarch64
tmp=$(mktemp "$project/build/mozconfig-aarch64.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
sed -e 's|^mk_add_options MOZ_OBJDIR=.*|mk_add_options MOZ_OBJDIR=@TOPSRCDIR@/obj-elutorium-aarch64|' \
    -e '/^if test .*uname -m.*x86_64.*then$/,/^fi$/d' "$base" >"$tmp"
printf '\nac_add_options --target=%s\nac_add_options --enable-bootstrap\n' "$target" >>"$tmp"
# Carry over only known host fixes. Never source the native mozconfig.
native=$tree/mozconfig
lib=${LIBCLANG_PATH:-}
if [[ -f $native ]]; then
    saved=$(sed -n 's/^ac_add_options --with-libclang-path=//p' "$native" | tail -1)
    lib=${lib:-$saved}
    if [[ ${ELUTORIUM_NO_WASM_SANDBOX:-0} != 1 ]] && grep -Fxq 'ac_add_options --without-wasm-sandboxed-libraries' "$native"; then
        echo "Native build disabled Wasm library isolation. ARM64 keeps it by default." >&2
    fi
fi
if [[ -z $lib ]]; then
    for candidate in /usr/lib64/llvm*/lib64/libclang.so /usr/lib64/libclang.so; do
        [[ -f $candidate ]] && lib=${candidate%/*}
    done
fi
if [[ -n $lib ]]; then
    [[ $lib =~ ^/[a-zA-Z0-9_./+-]+$ ]] || fail "Invalid LIBCLANG_PATH."
    compgen -G "$lib/libclang.so*" >/dev/null || fail "Missing libclang in $lib. Check clang-devel."
    export LIBCLANG_PATH="$lib"
    printf 'ac_add_options --with-libclang-path=%s\n' "$lib" >>"$tmp"
fi
if [[ ${ELUTORIUM_NO_WASM_SANDBOX:-0} == 1 ]]; then
    echo "Warning: Wasm library isolation disabled for this build." >&2
    echo 'ac_add_options --without-wasm-sandboxed-libraries' >>"$tmp"
fi
if [[ -n ${ELUTORIUM_SYSROOT:-} ]]; then
    [[ $ELUTORIUM_SYSROOT =~ ^/[a-zA-Z0-9_./+-]+$ && -f $ELUTORIUM_SYSROOT/usr/include/stdio.h ]] ||
        fail "Expected an absolute ARM64 Linux sysroot with development headers."
    if [[ ${1:-} != --prepare-only ]]; then
        probe=$(mktemp -d "$project/build/arm-link.XXXXXX")
        trap 'rm -f -- "$tmp" "$probe/test"; rmdir "$probe"' EXIT
        check_link() {
            printf '#include <cstddef>\nint main(){return 0;}\n' |
                clang++ --target=aarch64-linux-gnu --sysroot="$1" -fuse-ld=lld -std=gnu++20 -x c++ - -o "$probe/test"
        }
        if ! check_link "$base_root"; then
            echo "Retrying with a private Fedora library layout." >&2
            export ELUTORIUM_SYSROOT=$project/build/elutorium-arm64-view
            python3 "$kit/tools/sysroot_view.py" "$base_root" "$ELUTORIUM_SYSROOT"
            check_link "$ELUTORIUM_SYSROOT" || fail "ARM64 link failed before mach configure."
        fi
        echo "ARM64 link passed with $ELUTORIUM_SYSROOT"
    fi
    sed -i 's/^ac_add_options --enable-bootstrap$/ac_add_options --disable-bootstrap/' "$tmp"
    printf 'ac_add_options --with-sysroot=%s\n' "$ELUTORIUM_SYSROOT" >>"$tmp"
fi
bash -n "$tmp"
grep -Fxq 'mk_add_options MOZ_OBJDIR=@TOPSRCDIR@/obj-elutorium-aarch64' "$tmp" ||
    fail "Unexpected base mozconfig."
if [[ -L $MOZCONFIG ]] || ! cmp -s "$tmp" "$MOZCONFIG"; then
    mv -fT "$tmp" "$MOZCONFIG"
fi
echo "ARM64 configuration: $MOZCONFIG"
echo "ARM64 output: $obj"
[[ ${1:-} != --prepare-only ]] || exit 0
jobs=${ELUTORIUM_JOBS:-2}
[[ $jobs =~ ^[1-9][0-9]*$ ]] || fail "Invalid ELUTORIUM_JOBS."
command -v rustup >/dev/null || fail "Install rustup first."
export RUSTUP_TOOLCHAIN=${ELUTORIUM_RUST_TOOLCHAIN:-stable}
compiler=$(rustup which rustc)
export PATH="${compiler%/*}:$PATH"
libdir=$(rustc --target "$target" --print target-libdir)
compgen -G "$libdir/libstd-*.rlib" >/dev/null ||
    fail "Run rustup target add --toolchain $RUSTUP_TOOLCHAIN $target"
cd "$tree"
./mach configure
python3 "$kit/tools/check_build.py" "$obj/config.status"
grep -Fq "'RUST_TARGET': '$target'" "$obj/config.status" &&
    grep -Fq "'TARGET_CPU': CPU('aarch64')" "$obj/config.status" ||
    fail "Unexpected target in config.status. Build stopped."
[[ ${1:-} != --configure-only ]] || exit 0
./mach build -j"$jobs"
for binary in "$obj/dist/bin/"{firefox,libxul.so}; do
    header=$(LC_ALL=C readelf -h "$binary")
    grep -Eq 'Machine: +AArch64' <<<"$header" || fail "Unexpected ELF architecture: $binary"
done
install -Dm644 "$project/ui/policies.json" "$obj/dist/bin/distribution/policies.json"
python3 "$kit/tools/fix_manifest.py" "$tree"
make -C "$obj/browser/installer" make-package
find "$obj/dist" -maxdepth 1 -type f -name '*.tar.*' -print
