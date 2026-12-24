"""One local query against an unpacked package. Run under its private Python."""
import importlib.util
import secrets
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1]).resolve() / 'usr/lib/elutorium'
assert Path(sys.executable).resolve() == root / 'runtime/bin/python3.12'
assert importlib.util.find_spec("pip") is None
sys.path.insert(0, str(root))
from tools import search
import launcher

settings = """use_default_settings:
  engines:
    keep_only: []
engines:
  - name: offline
    engine: demo_offline
    shortcut: demo
    disabled: false
general:
  enable_metrics: false
server:
  secret_key: "%s"
  limiter: false
search:
  formats: [html, json]
""" % secrets.token_hex(32)

with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp:
    worker = search.Worker(search.SOURCE, search.dependencies(), tmp, settings)
    try:
        assert len(worker.query('!demo sample')) == 4
    finally:
        worker.close()
print('Offline search OK')
