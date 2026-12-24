"""Align the Firefox 153.9.0 packaging manifest with server-only DevTools."""
from pathlib import Path
import sys


def fix(tree):
    browser = tree / 'browser'
    if (browser/'config/version.txt').read_text().strip() != '153.9.0' or 'imply_option("MOZ_DEVTOOLS", "server")' not in (browser/'moz.configure').read_text():
        sys.exit('Expected Elutorium 153.9.0 with server-only DevTools')
    path = browser/'installer/package-manifest.in'
    data = path.read_bytes()
    item = b'@RESPATH@/browser/@PREF_DIR@/debugger.js\n'
    marker = b'; Elutorium omits the client-only debugger preferences.\n'
    if marker in data and item not in data:
        return
    if data.count(item) != 1:
        sys.exit('Unexpected DevTools manifest. No changes made.')
    path.write_bytes(data.replace(item, marker))
    print('Updated server-only DevTools packaging manifest.')


if __name__ == '__main__':
    fix(Path(sys.argv[1]))
