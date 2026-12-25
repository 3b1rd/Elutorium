"""Generate architecture-independent CPython caches on the packaging host."""
from pathlib import Path
import py_compile
import sys
if sys.version_info[:2] != (3,12):
    raise SystemExit("Expected CPython 3.12")
root = Path(sys.argv[1])
stdlib = root/'runtime/lib/python3.12'
deps = root/'runtime/deps'
core = root/'sx/searx'
def selected():
    for path in stdlib.rglob('*.py'):
        if path.relative_to(stdlib).parts[0] not in {'test','idlelib','distutils','pydoc_data','lib2to3','unittest'}:
            yield path
    for name in ['babel','yaml','curl_cffi','cffi','certifi','msgspec','pytz','dateutil']:
        yield from (deps/name).rglob('*.py')
    for f in core.rglob('*.py'):
        parts = f.relative_to(core).parts
        if parts[0] == 'engines' and f.stem not in {'__init__','duckduckgo','google','google_cse','demo_offline'}:
            continue
        yield f
for src in selected():
    py_compile.compile(str(src), dfile=str(src.relative_to(root)), doraise=True,
        invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
