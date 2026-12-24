"""Render with the actual Gecko executable, without network search."""
import launcher as E,sys,tempfile
from unittest.mock import patch
from pathlib import Path
run=E.sp.run
def render(args,**kw):
    run(args[:-1]+['--headless','--window-size','1280,800','--screenshot',str(Path('Elutorium.png').resolve()),args[-1]],check=True,timeout=40)
with tempfile.TemporaryDirectory() as d,patch.object(E.sp,'run',render):
    E.ROOT=Path(d)
    E.browser('http://127.0.0.1:1',Path(sys.argv[1]).resolve())
