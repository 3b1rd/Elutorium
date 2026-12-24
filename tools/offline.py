"""Build a relocatable CPython + SearXNG dependency tree for Linux."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from vendor import prepare

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build'
PY = '3.12.16'
MACHINES = {'x86_64': 62, 'aarch64': 183}


def verify(path, arch):
    with path.open('rb') as binary:
        header = binary.read(20)
    if header[:6] != b'\x7fELF\x02\x01' or int.from_bytes(header[18:20], 'little') != MACHINES[arch]:
        raise RuntimeError(f'Wrong architecture for {arch}: {path}')


def build(arch):
    if arch not in MACHINES:
        raise SystemExit('Expected x86_64 or aarch64')
    prepare(BUILD/'sx')
    env = dict(os.environ)
    env.setdefault('UV_PYTHON_INSTALL_DIR', str(BUILD/'interpreters'))
    label = f'cpython-{PY}-linux-{arch}-gnu'
    subprocess.run(['uv','python','install','--no-bin',label], env=env, check=True)
    python = Path(env['UV_PYTHON_INSTALL_DIR']) / label
    out = BUILD / ('runtime-' + arch)
    lock = ROOT / 'packaging/search.lock'
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        tree = Path(tmp)/'runtime'
        exe = tree/'bin/python3.12'
        exe.parent.mkdir(parents=True)
        shutil.copy2(python/'bin/python3.12', exe)
        verify(exe, arch)
        lib = Path('lib/python3.12')
        shutil.copytree(python/lib, tree/lib, ignore=shutil.ignore_patterns(
            'site-packages','ensurepip','__pycache__','*.pyc','idlelib','tkinter','_tkinter*','turtledemo'))
        for f in (python/'lib').glob('libncursesw.so*'):
            shutil.copy2(f,tree/'lib'/f.name)
        deps = tree/'deps'
        subprocess.run(['uv','pip','install','--no-config','--link-mode','copy',
                        '--only-binary',':all:', '--python-version','3.12',
                        '--python-platform',arch+'-manylinux_2_28','--target',str(deps),
                        '-r',str(lock),'-r',str(BUILD/'sx/requirements.txt')],env=env,check=True)
        if (deps/'bin').exists():
            shutil.rmtree(deps/'bin')
        strip = shutil.which('llvm-strip')
        for f in tree.rglob('*.so*'):
            if not f.is_file() or not (f.name.endswith('.so') or '.so.' in f.name):
                continue
            verify(f,arch)
            if strip and deps in f.parents:
                subprocess.run([strip,'--strip-debug',str(f)],check=True)
        if out.exists():
            shutil.rmtree(out)
        tree.rename(out)


if __name__ == '__main__':
    build(sys.argv[1])
