#!/usr/bin/env bash
set -euo pipefail
kit=$(cd "$(dirname "$0")" && pwd -P)
format=${2:-all}
sign_only=false
if [[ ${1:-} == sign ]]; then
    [[ $# == 1 ]] || { echo "Usage: bash package.sh sign" >&2; exit 2; }
    sign_only=true
    : "${ELUTORIUM_SIGN_KEY:?Set ELUTORIUM_SIGN_KEY to the full primary fingerprint}"
    targets=(x86_64 aarch64)
    cd "$kit"
else
    case $format in all|both|deb|rpm|flatpak|check) ;; *) echo "Use all, both, deb, rpm, flatpak or check" >&2; exit 2;; esac
    case ${1:-all} in all|amd64|arm64|x86_64|aarch64) ;; *) echo "Use amd64, arm64 or all" >&2; exit 2;; esac
    source "$kit/tools/build-deps.sh"
    ensure_build_tools "$format"
fi
if [[ $format != check && -n ${ELUTORIUM_SIGN_KEY:-} ]]; then
    [[ $ELUTORIUM_SIGN_KEY =~ ^[[:xdigit:]]{40}$ ]] || {
        echo "Set ELUTORIUM_SIGN_KEY to the full 40-digit primary fingerprint." >&2
        exit 1
    }
    gpg --batch --list-secret-keys "$ELUTORIUM_SIGN_KEY" >/dev/null
    if [[ -t 0 ]]; then export GPG_TTY="$(tty)"; fi
fi
if ! "$sign_only"; then
    source "$kit/tools/sdk.sh"
    for arch in "${targets[@]}"; do
        [[ -d $store/$arch ]] || { echo "Missing $store/$arch. Run export-gecko.sh $arch first." >&2; exit 1; }
        engine=$(realpath -e "$store/$arch")
        echo "Checking $arch: $engine"
        flags=()
        if [[ $format =~ ^(all|both|deb)$ ]]; then flags+=(--bookworm); fi
        python3 "$kit/tools/check_engine.py" "$engine" "$arch" "${flags[@]}"
        (cd "$engine"; sha256sum --quiet -c ../SHA256SUMS)
    done
    if [[ $format == check ]]; then echo "SDK verified."; exit 0; fi
    cd "$kit"
    mkdir -p build
fi
release=$(awk '/^Version:/ {print $2}' packaging/elutorium.spec)
outputs=()
for arch in "${targets[@]}"; do
    if ! "$sign_only"; then
        ELUTORIUM_ENGINE=$(realpath -e "$store/$arch")
        export ELUTORIUM_ENGINE
        bash tools/launcher.sh "$arch"
        export UV_PYTHON_INSTALL_DIR=${UV_PYTHON_INSTALL_DIR:-"$kit/build/interpreters"}
        python3 tools/offline.py "$arch"
        export ELUTORIUM_RUNTIME_READY=$arch
    fi
    if [[ $format =~ ^(all|both|deb)$ ]]; then
        if ! "$sign_only"; then bash tools/deb.sh "$arch"; fi
        deb=amd64
        if [[ $arch == aarch64 ]]; then deb=arm64; fi
        outputs+=("DEBS/elutorium_${release}-1_${deb}.deb")
    fi
    if [[ $format =~ ^(all|both|rpm)$ ]]; then
        if ! "$sign_only"; then bash tools/rpm.sh --target "$arch"; fi
        outputs+=("RPMS/$arch/elutorium-$release-1.$arch.rpm")
    fi
    if [[ $format == all || $format == flatpak ]]; then
        if ! "$sign_only"; then bash tools/flatpak.sh "$arch"; fi
        outputs+=("FLATPAKS/elutorium-$release.$arch.flatpak")
    fi
done
cd build
manifest=SHA256SUMS
if (( ${#outputs[@]} != 6 )); then manifest="SHA256SUMS-${1:-all}-$format"; fi
tmp=$(mktemp .checksums.XXXXXXXX)
trap 'rm -f -- "$tmp"' EXIT
for file in "${outputs[@]}"; do
    [[ -s $file ]] || { echo "Missing package: $file" >&2; exit 1; }
    (cd "$(dirname "$file")" && sha256sum "${file##*/}") >> "$tmp"
    echo "$PWD/$file"
done
if "$sign_only"; then
    if ! cmp -s "$tmp" "$manifest"; then
        echo "Missing or mismatched build/SHA256SUMS. Refusing to sign." >&2
        exit 1
    fi
    rm -f -- "$tmp"
else
    if [[ -e "$manifest.asc" ]]; then mv -f "$manifest.asc" "$manifest.asc.previous"; fi
    mv -f "$tmp" "$manifest"
fi
echo "$PWD/$manifest"
if [[ -n ${ELUTORIUM_SIGN_KEY:-} ]]; then
    tmp=$(mktemp .signature.XXXXXXXX)
    gpg --batch --yes --armor --detach-sign --local-user "$ELUTORIUM_SIGN_KEY" \
        --output "$tmp" "$manifest"
    gpg --verify "$tmp" "$manifest"
    mv -f "$tmp" "$manifest.asc"
fi

# Publish only complete builds. Stage a fresh set so signatures cannot go stale.
if (( ${#outputs[@]} == 6 )); then
    stage=$(mktemp -d .release.XXXXXXXX)
    trap 'rm -rf -- "$stage"' EXIT
    for file in "${outputs[@]}"; do
        cp --reflink=auto -- "$file" "$stage/"
    done
    cp "$manifest" "$stage/"
    (cd "$stage" && sha256sum --quiet --check SHA256SUMS)
    if [[ -n ${ELUTORIUM_SIGN_KEY:-} ]]; then
        cp "$manifest.asc" "$stage/"
        key="$stage/Elutorium-release-key.asc"
        gpg --batch --armor --export "$ELUTORIUM_SIGN_KEY" > "$key"
        [[ -s $key ]] || { echo "Public key export failed." >&2; exit 1; }
        # A regular --keyring is ignored when the user's GnuPG uses keyboxd.
        # Isolate both configuration and trust data from the signing account.
        verify="$PWD/$stage/verify"
        mkdir -m 700 "$verify"
        : > "$verify/common.conf"
        gpg --batch --dearmor --output "$verify/key.gpg" "$key"
        if command -v gpgv >/dev/null; then
            gpgv --homedir "$verify" --keyring "$verify/key.gpg" "$stage/$manifest.asc" "$stage/$manifest"
        else
            gpg --no-options --homedir "$verify" --batch --no-autostart --no-auto-key-retrieve                 --no-default-keyring --keyring "$verify/key.gpg"                 --verify "$stage/$manifest.asc" "$stage/$manifest"
        fi
        rm -rf -- "$verify"
    else
        echo "Unsigned build. Set ELUTORIUM_SIGN_KEY for a signed release." >&2
    fi
    if [[ -e release || -L release ]]; then
        [[ -d release && ! -L release ]] || { echo "Unexpected build/release path." >&2; exit 1; }
        previous=$(mktemp -d .old-release.XXXXXXXX)
        mv -T release "$previous/files"
        if ! mv -T "$stage" release; then
            mv -T "$previous/files" release
            exit 1
        fi
        # Keep unrelated files intact if someone added them to the output folder.
        (cd "$previous/files" && rm -f -- "${outputs[@]##*/}" SHA256SUMS SHA256SUMS.asc Elutorium-release-key.asc)
        rmdir "$previous/files" "$previous" 2>/dev/null || echo "Extra files retained in $PWD/$previous/files"
    else
        mv -T "$stage" release
    fi
    trap - EXIT
    echo "Release assets: $PWD/release"
fi
