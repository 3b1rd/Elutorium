import os,sys,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import launcher as app
app.ROOT=Path(sys.argv[2])
run=subprocess.run
def headless(args,**kw):
    if not os.getenv("ELUTORIUM_TEST_OFFLINE"):
        raise RuntimeError("Run via bench/offline.sh")
    if any(Path("/proc/net/route").read_text().splitlines()[1:]):
        raise RuntimeError("Network isolation required")
    local=app.ROOT/"home.html"
    local.write_text(app.PAGE.substitute(title="Elutorium",css=app.STYLE,mode="home",heading=app.HEADING,focus="autofocus",value="",content=""))
    args[-1]=local.as_uri()
    (app.ROOT/"loaded").touch()
    run(args[:-1]+['--headless','--width','640','--height','480',args[-1]],**kw)
app.sp.run=headless
os.umask(0o077)
app.browser('http://127.0.0.1:1',Path(sys.argv[1]).resolve())
