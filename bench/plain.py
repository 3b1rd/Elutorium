"""Start Gecko alone under the idle write monitor."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

if not os.getenv('ELUTORIUM_TEST_OFFLINE') or Path('/proc/net/route').read_text().splitlines()[1:]:
    raise RuntimeError('Network isolation required. Use bench/offline.sh')
os.umask(0o077)
repo = Path(__file__).resolve().parents[1]
root = Path(sys.argv[2]).resolve()
ui = root/'ui'
profile = root/'profile'
profile.mkdir()
shutil.copytree(repo/'ui',ui)
subprocess.run([sys.executable, str(repo/'tools/pages.py'), str(ui)],check=True)
shutil.copyfile(ui/'places.seed',profile/'places.sqlite')
shutil.copyfile(ui/'defaults.js',profile/'user.js')
(root/'loaded').touch()
subprocess.run([sys.argv[1],'--no-remote','--profile',str(profile),'--headless',
                '--width','640','--height','480',(ui/'home.html').as_uri()],check=True)
