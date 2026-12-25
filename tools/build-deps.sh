# Sourced by package.sh. Only fixed Fedora package names reach sudo.
ensure_build_tools() {
    local format=$1 tool
    local -a required=(python3 flock sha256sum realpath) missing=() elevate=()
    local -A package=([gpg]=gnupg2 [python3]=python3 [flock]=util-linux-core [sha256sum]=coreutils
        [realpath]=coreutils [uv]=uv [rustup]=rustup [readelf]=binutils [rpmbuild]=rpm-build
        [dpkg-deb]=dpkg [flatpak]=flatpak [awk]=gawk [sed]=sed [find]=findutils)
    if [[ $format != check ]]; then
        if [[ -n ${ELUTORIUM_SIGN_KEY:-} ]]; then required+=(gpg); fi
        required+=(uv rustup awk sed find)
        if [[ $format != flatpak ]]; then required+=(readelf); fi
        if [[ $format =~ ^(all|both|rpm)$ ]]; then required+=(rpmbuild); fi
        if [[ $format =~ ^(all|both|deb)$ ]]; then required+=(dpkg-deb); fi
        if [[ $format == all || $format == flatpak ]]; then required+=(flatpak); fi
    fi
    for tool in "${required[@]}"; do
        if ! command -v "$tool" >/dev/null; then
            [[ " ${missing[*]} " == *" ${package[$tool]} "* ]] || missing+=("${package[$tool]}")
        fi
    done
    (( ${#missing[@]} )) || return 0
    echo "Missing build packages: ${missing[*]}" >&2
    if [[ $format == check || ${ELUTORIUM_AUTO_INSTALL:-1} != 1 || ! -r /etc/os-release ]] ||
       ! ( . /etc/os-release; [[ ${ID:-} == fedora ]] ); then
        echo "Install the missing tools manually and retry." >&2
        return 1
    fi
    [[ -x /usr/bin/dnf ]] || { echo "DNF is unavailable." >&2; return 1; }
    if (( EUID != 0 )); then
        command -v sudo >/dev/null || { echo "Install sudo or ask an administrator to install the packages." >&2; return 1; }
        elevate=(sudo)
    fi
    "${elevate[@]}" /usr/bin/dnf install -y "${missing[@]}"
    hash -r
    for tool in "${required[@]}"; do
        command -v "$tool" >/dev/null || { echo "Still missing after DNF: $tool" >&2; return 1; }
    done
}
