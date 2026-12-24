"""Build a disposable Fedora ARM64 library view without modifying the RPM tree."""
from pathlib import Path
import os, sys, tempfile, shutil

root = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).absolute()
if root == Path('/') or root == out or out.is_symlink():
    sys.exit('Unsafe sysroot path')
def local(p):
    try:
        return p.resolve(strict=True).is_relative_to(root)
    except (OSError, RuntimeError):
        return False

dirs = [root / d for d in ('usr/lib64','lib64','usr/lib','lib')]
def locate(name):
    for d in dirs:
        p = d / name
        if local(p) and p.is_file():
            return p
        if p.is_symlink() and os.path.isabs(os.readlink(p)):
            q = root / os.readlink(p).lstrip('/')
            if local(q) and q.is_file():
                return q
    sys.exit(f'Missing {name} in {root}. Check ARM64 glibc and glibc-devel RPMs.')
libs = {n:locate(n) for n in ('libc.so.6','libc.so','libc_nonshared.a','ld-linux-aarch64.so.1')}
for n in ('libc.so.6','ld-linux-aarch64.so.1'):
    with libs[n].open('rb') as f:
        h = f.read(20)
    if h[:6] != b'\x7fELF\x02\x01' or h[18:] != b'\xb7\x00':
        sys.exit(f'Expected AArch64 ELF in {libs[n]}')
view = Path(tempfile.mkdtemp(dir=out.parent,prefix='.arm-view-'))
try:
    (view/'usr').mkdir()
    for sub in ('lib','lib64'):
        dest = view/'usr'/sub
        dest.mkdir()
        (view/sub).symlink_to('usr/'+sub)
        for d in (root/'usr'/sub,root/sub):
            if not local(d): continue
            for p in d.iterdir():
                q = dest/p.name
                if not q.is_symlink() and local(p):
                    q.symlink_to(p)
    for p in (root/'usr').iterdir():
        if p.name not in ('lib','lib64') and local(p):
            (view/'usr'/p.name).symlink_to(p)
    for name,p in libs.items():
        dest = view/('lib' if name.startswith('ld-') else 'lib64')/name
        dest.unlink(missing_ok=True)
        if name == 'libc.so':
            shutil.copyfile(p,dest)
        else:
            dest.symlink_to(p.resolve())
    (view/'.elutorium-view').touch()
    if out.exists():
        if not (out/'.elutorium-view').is_file():
            sys.exit(f'Refusing to replace {out}')
        shutil.rmtree(out)
    view.rename(out)
finally:
    if view.exists(): shutil.rmtree(view)
