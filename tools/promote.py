"""Publish both verified builds under the SDK lock held by rebuild-gecko.sh."""
from pathlib import Path
import os, subprocess, sys, tempfile, shutil
from check_engine import check

store, tree = map(Path, sys.argv[1:])
archs = ('x86_64', 'aarch64')
old, new = {}, {}
for arch in archs:
    link = store/arch
    if link.is_symlink():
        old[arch] = os.readlink(link)
    elif link.exists():
        sys.exit(f'Refusing to overwrite {link}')
    src = tree/f'obj-bookworm-{arch}/dist/firefox'
    check(src, arch, bookworm=True)

with tempfile.TemporaryDirectory(dir=store, prefix='.staging-') as tmp:
    stage = Path(tmp)
    for arch in archs:
        src = tree/f'obj-bookworm-{arch}/dist/firefox'
        snap = stage/arch
        dest = snap/'engine'
        shutil.copytree(src, dest, symlinks=True)
        check(dest, arch, bookworm=True)
        with (snap/'SHA256SUMS').open('wb') as output:
            subprocess.run(['bash','-o','pipefail','-c',
                "find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum"],
                cwd=dest,stdout=output,check=True)
        subprocess.run(['sha256sum','-c','--quiet','../SHA256SUMS'],cwd=dest,check=True)
    release = Path(tempfile.mkdtemp(dir=store,prefix='bookworm-'))
    for arch in archs:
        (stage/arch).rename(release/arch)
        new[arch] = f'{release.name}/{arch}/engine'
        (stage/arch).symlink_to(new[arch])
        if arch in old:
            (release/f'previous-{arch}').write_text(old[arch]+'\n')
    try:
        for arch in archs:
            (stage/arch).replace(store/arch)
    except BaseException:
        for arch in archs:
            link = store/arch
            if link.is_symlink() and os.readlink(link)==new[arch]:
                if arch in old:
                    backup = stage/f'old-{arch}'
                    backup.symlink_to(old[arch])
                    backup.replace(link)
                else:
                    link.unlink()
        raise
    print('Activated both SDK engines:', release)
    print('Previous snapshots retained:', old)
