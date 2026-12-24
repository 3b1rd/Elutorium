repo_url=${ELUTORIUM_RUNTIME_REPO:-}
if [[ -z $repo_url && -d .git ]]; then
    origin=$(git remote get-url origin 2>/dev/null || true)
    if [[ $origin =~ ^(https://github.com/|git@github.com:)([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)$ ]]; then
        repo=${BASH_REMATCH[2]%.git}
        if git diff --quiet HEAD -- packaging/fedora.flatpakrepo && git cat-file -e HEAD:packaging/fedora.flatpakrepo 2>/dev/null; then
            repo_url="https://raw.githubusercontent.com/$repo/$(git rev-parse HEAD)/packaging/fedora.flatpakrepo"
        fi
    fi
fi
export ELUTORIUM_RUNTIME_REPO=${repo_url:-https://raw.githubusercontent.com/3b1rd/Elutorium/main/packaging/fedora.flatpakrepo}
python3 - "$ELUTORIUM_RUNTIME_REPO" <<'CHECK'
from pathlib import Path
import sys, urllib.request
url = sys.argv[1]
if not url.startswith('https://') or not url.endswith('.flatpakrepo'):
    sys.exit('Expected a public HTTPS .flatpakrepo URL')
print('Verifying runtime repository:', url, flush=True)
try:
    with urllib.request.urlopen(url,timeout=12) as response:
        if response.read(8192) != Path('packaging/fedora.flatpakrepo').read_bytes():
            sys.exit('Published runtime descriptor differs from the release source.')
except OSError as error:
    sys.exit(f'Cannot verify {url}: {error}. Publish packaging/fedora.flatpakrepo or set ELUTORIUM_RUNTIME_REPO.')
CHECK
