"""Reproduce the upstream SearXNG runtime tree, independent of tar metadata."""
import hashlib
from pathlib import Path
import shutil
import tarfile
import tempfile
import urllib.request

REVISION = '83df62b08fba75f8bc54de31e44a105291cbd125'
SHA256 = 'f8844f807757fae9cd7f732d54cf02a68ce5b1afd570f18febe6cf09759d9e31'


def digest(folder):
    h = hashlib.sha256()
    for path in sorted(folder.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts:
            h.update(path.relative_to(folder).as_posix().encode() + b'\0')
            h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def prepare(dest):
    if dest.exists():
        if digest(dest) != SHA256:
            raise RuntimeError('Unexpected SearXNG source tree')
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        tmp = Path(tmp)
        archive = tmp/'source.tar.gz'
        with urllib.request.urlopen('https://codeload.github.com/searxng/searxng/tar.gz/'+REVISION,
                                    timeout=60) as response, archive.open('wb') as out:
            shutil.copyfileobj(response, out)
        tree = tmp/'sx'
        tree.mkdir()
        with tarfile.open(archive) as tar:
            for member in tar:
                parts = Path(member.name).parts[1:]
                if not member.isfile() or not parts or parts[0] not in (
                        'searx', 'LICENSE', 'AUTHORS.rst', 'requirements.txt'):
                    continue
                member.name = '/'.join(parts)
                tar.extract(member, tree, filter='data')
        if digest(tree) != SHA256:
            raise RuntimeError('SearXNG source checksum mismatch')
        tree.rename(dest)


if __name__ == '__main__':
    prepare(Path(__file__).resolve().parents[1]/'build/sx')
