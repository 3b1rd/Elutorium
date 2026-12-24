# Shared by export and package commands.
version=153.9.0
sdk=${ELUTORIUM_SDK:-${XDG_DATA_HOME:-$HOME/.local/share}/elutorium-sdk}
[[ $sdk == /* ]] || { echo "Use an absolute SDK path." >&2; exit 2; }
store=$sdk/gecko/$version
case ${1:-all} in
    x86_64|amd64) targets=(x86_64);;
    aarch64|arm64) targets=(aarch64);;
    all) targets=(x86_64 aarch64);;
    *) echo "Use amd64, arm64 or all" >&2; exit 2;;
esac
mkdir -p "$store"
exec 8>>"$store/.lock"
flock -n 8 || { echo "Another SDK operation is active." >&2; exit 1; }
