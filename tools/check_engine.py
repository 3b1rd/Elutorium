"""Check Linux release payloads without executing target code."""
import os, re, subprocess
from pathlib import Path
import sys


def check(root, arch, raw=False, bookworm=False):
    minimum = (2, 28)
    cpu = {'x86_64': 62, 'aarch64': 183}[arch]
    required = ['firefox', 'libxul.so']
    if not raw:
        required += ['omni.ja', 'browser/omni.ja', 'application.ini', 'platform.ini']
    for name in required:
        p = root/name
        if not p.is_file() or not p.stat().st_size:
            sys.exit(f'Missing Gecko file: {p}')
    if bookworm:
        import configparser
        config = configparser.ConfigParser(interpolation=None)
        config.read(root/'application.ini')
        if config.get('App','Version',fallback='') not in ('153.9.0','153.9.0esr'):
            sys.exit(f'Unexpected application version in {root}')
    if not os.access(root/'firefox', os.X_OK):
        sys.exit('Gecko executable is not executable')
    files = [root/n for n in required] if raw else root.rglob('*')
    for p in files:
        if not raw and p.is_symlink() and (os.path.isabs(os.readlink(p)) or
                not p.resolve().is_relative_to(root.resolve()) or not p.exists()):
            sys.exit(f'Non-portable Gecko symlink: {p}')
        if not p.is_file():
            continue
        with p.open('rb') as f:
            h = f.read(20)
        if h.startswith(b'\x7fELF') or p.name in ('firefox', 'libxul.so'):
            if h[:6] != b'\x7fELF\x02\x01' or int.from_bytes(h[18:], 'little') != cpu:
                sys.exit(f'Expected {arch} ELF: {p}')

            if (bookworm or '--glibc' in sys.argv) and not p.is_symlink():
                info = subprocess.check_output(['readelf', '-V', str(p)], env=dict(os.environ, LC_ALL='C'))
                if bookworm:
                    for symbol, limit in [(b'GLIBC',(2,36)), (b'GLIBCXX',(3,4,30)), (b'CXXABI',(1,3,13))]:
                        for value in re.findall(rb'Name: '+symbol+rb'_([0-9.]+)',info):
                            if tuple(map(int,value.split(b'.'))) > limit:
                                sys.exit(f'{p} requires {symbol.decode()}_{value.decode()} above Debian 12 baseline')
                for version in re.findall(rb'Name: GLIBC_([0-9.]+)', info):
                    minimum = max(minimum, tuple(map(int, version.split(b'.'))))
    if '--glibc' in sys.argv:
        print('.'.join(map(str, minimum)))


if __name__ == '__main__':
    check(Path(sys.argv[1]), sys.argv[2], '--raw' in sys.argv, '--bookworm' in sys.argv)
