"""Generate pages in isolation and check the packaged UI transforms."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "tools")
from overlay import COMMANDS, THEME, transform

with tempfile.TemporaryDirectory() as tmp:
    ui = Path(tmp)/"ui"
    shutil.copytree("ui", ui)
    subprocess.run([sys.executable, "tools/pages.py", ui], check=True)
    for prefix, route in [("", "/"), ("veil-", "/veil/")]:
        assert f'action="{route}"' in (ui/f"{prefix}home.html").read_text()
        home = (ui/f"{prefix}home.html").read_text()
        assert "search-hint" not in home and "force a search" not in home
        assert "<aside" not in home and "Look for P" not in home
        assert 'id="search-hint"' not in (ui/f"{prefix}results.html").read_text()
        assert "@BODY@" in (ui/f"{prefix}results.html").read_text()

for name, source in [(COMMANDS,b"switch (event.target.id) {}"), (THEME,b"body {}")]:
    data = transform(name, source)
    assert b"el-search-hint" not in data
    assert transform(name, data) == data
    if name == COMMANDS:
        assert b"async function park" in data
        subprocess.run(["node","--check"],input=data,check=True)
