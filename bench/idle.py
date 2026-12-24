"""Profile idle writes with inotify and per-process Linux counters, without tracing system calls."""
import ctypes as C,json,os,struct,subprocess,sys,time,threading,select
from pathlib import Path
import psutil
if not os.environ.get("ELUTORIUM_TEST_OFFLINE"):
    sys.exit("Use bash bench/offline.sh")
root=Path(sys.argv[2]).resolve()
root.mkdir(mode=0o700,parents=True,exist_ok=False)
lib=C.CDLL(None,use_errno=True)
fd=lib.inotify_init1(os.O_NONBLOCK|os.O_CLOEXEC)
if fd<0: raise OSError(C.get_errno(),'inotify')
watch={}
def register(p):
    for d,_,_ in os.walk(p):
        w=lib.inotify_add_watch(fd,os.fsencode(d),0x38a)
        if w>=0:watch[w]=Path(d)
register(root)
clock=time.monotonic
start=clock()
def record(*args):print(json.dumps([round(clock()-start,3),*args]),flush=True)
def events():
    while True:
        if not select.select([fd],[],[],1)[0]:continue
        buf=os.read(fd,65536)
        off=0
        while off<len(buf):
            w,mask,_,size=struct.unpack_from('iIII',buf,off)
            name=os.fsdecode(buf[off+16:off+16+size].split(b'\x00')[0])
            off+=16+size
            if mask&0x4000:record("overflow")
            if w not in watch:continue
            p=watch[w]/name
            if mask&0x40000000:
                if mask&0x180:register(p)
                continue
            try:length=p.stat().st_size
            except OSError:length=-1
            record('file',str(p.relative_to(root)),mask,length)
threading.Thread(target=events,daemon=True).start()
driver=subprocess.Popen([sys.executable,str(Path(__file__).with_name("plain.py")),sys.argv[1],str(root)],start_new_session=True,stdout=sys.stderr)
proc=psutil.Process(driver.pid)
def sample():
    last={}
    while driver.poll() is None:
        for p in [proc]+proc.children(recursive=True):
            try:
                io=p.io_counters()
                values=(io.write_bytes,io.write_chars)
                prev=last.get(p.pid,(0,0))
                if prev!=values:record('io',p.pid,p.name(),values[0]-prev[0],values[1]-prev[1])
                last[p.pid]=values
            except psutil.Error:pass
        time.sleep(.15)
threading.Thread(target=sample,daemon=True).start()
try:
    for i in range(500):
        if (root/"loaded").exists():break
        if driver.poll() is not None:raise RuntimeError("driver exited")
        time.sleep(.1)
    else:raise TimeoutError()
    record("idle")
    try:
        driver.wait(timeout=int(sys.argv[3]))
    except subprocess.TimeoutExpired:
        record("stop")
    else:
        raise RuntimeError("premature browser exit")
finally:
    if driver.poll() is None:
        os.killpg(driver.pid,15)
        driver.wait(timeout=10)
