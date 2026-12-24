"""Measure an isolated Elutorium session and an external SearXNG process tree on Linux."""
import sys, os, json, time, threading, subprocess as sp, socket, tempfile, statistics
from pathlib import Path
from urllib.parse import urlencode
import psutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import launcher as app

def driver(engine,base,folder,port):
    app.ROOT=Path(folder)
    original=sp.run
    def run(args,**kwargs):
        with (app.ROOT/'profile/user.js').open('a') as f:
            f.write(f'user_pref("marionette.port", {port});\n')
        original(args[:-1]+['--headless','--marionette',args[-1]],**kwargs)
    sp.run=run
    if not os.getenv('SX_START'):
        app.browser(base,Path(engine).resolve())
        return
    class Native(app.SearchService):
        def start(self):
            self.proc=sp.Popen([os.environ['SX_START']])
            (app.ROOT/'sxpid').write_text(str(self.proc.pid))
            for _ in range(150):
                try:
                    with app.HTTP.open(base+'/healthz',timeout=.5) as r:
                        if r.status==200:return base
                except OSError:time.sleep(.12)
            self.stop()
            raise TimeoutError('SearXNG')
        def stop(self):
            self.proc.terminate()
            self.proc.wait(timeout=12)
    service=Native()
    try:
        service.request()
        app.browser(service,Path(engine).resolve())
    finally:
        service.close()

def marionette(port):
    for _ in range(300):
        try:
            s=socket.create_connection(('127.0.0.1',port),timeout=45)
            break
        except OSError:time.sleep(.1)
    else: raise TimeoutError('Marionette')
    stream=s.makefile('rb')
    def read():
        n=b''
        while (v:=stream.read(1))!=b':':
            if not v:raise EOFError
            n+=v
        return json.loads(stream.read(int(n)))
    read()
    def send(name,params=None):
        data=json.dumps([0,1,name,params or {}]).encode()
        s.sendall(str(len(data)).encode()+b':'+data)
        reply=read()
        if reply[2]:raise RuntimeError(reply[2])
        return reply[3]
    send('WebDriver:NewSession',{'capabilities':{'alwaysMatch':{}}})
    send('WebDriver:SetWindowRect',{'width':640,'height':480})
    return send

def snapshot(roots):
    rows={}
    if 'native' in roots:
        folder=roots['native']
        roots={'browser':roots['browser']}
        try:roots['search']=psutil.Process(int((folder/'sxpid').read_text()))
        except (ValueError,psutil.NoSuchProcess,FileNotFoundError):pass
    for label,root in roots.items():
        for p in [root]+root.children(recursive=True):
            try:
                cpu=p.cpu_times()
                path=Path('/proc')/str(p.pid)
                try:
                    pss=int((path/'smaps_rollup').read_text().split('Pss:')[1].split()[0])
                except PermissionError:pss=None
                try:io=p.io_counters().write_bytes
                except psutil.AccessDenied:io=None
                rows[str(p.pid)]=[label,pss,p.memory_info().rss//1024,cpu.user+cpu.system,io]
            except (psutil.NoSuchProcess,FileNotFoundError,ProcessLookupError):pass
    return rows

def measure(roots,name,action):
    samples=[]
    done=threading.Event()
    start=time.monotonic()
    def sample():
        while not done.is_set():
            samples.append([time.monotonic()-start,snapshot(roots)])
            done.wait(.25)
    samples.append([0,snapshot(roots)])
    thread=threading.Thread(target=sample)
    thread.start()
    try: result=action()
    finally:done.set();thread.join()
    samples.append([time.monotonic()-start,snapshot(roots)])
    duration=samples[-1][0]
    stats={}
    for group in ['browser','search','total']:
        prev={}
        cpu=written=missing=0
        rss=[];pss=[]
        for t,rows in samples:
            a=b=0
            for pid,(label,m,r,c,w) in rows.items():
                if group not in ('total',label):continue
                if m is None or w is None: missing+=1
                a+=m or 0
                b+=r
                if pid in prev:
                    cpu+=max(0,c-prev[pid][0])
                    written+=max(0,(w or 0)-prev[pid][1])
                prev[pid]=(c,w or 0)
            pss.append(a/1024);rss.append(b/1024)
        stats[group]=dict(pss=statistics.mean(pss),peak=max(pss),rss=statistics.mean(rss),
            cpu=cpu/duration*100,cpu_s=cpu,write_KiB=written/1024,missing=missing)
    print(name,round(duration,2),result,stats['total'],flush=True)
    return dict(name=name,seconds=duration,result=result,stats=stats,samples=samples)

def main(engine,base,sxpid,out):
    with tempfile.TemporaryDirectory(dir='.') as folder,socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
        sock.close()
        child=sp.Popen([sys.executable,__file__,'--driver',engine,base,folder,str(port)],start_new_session=True)
        try:
            roots={'browser':psutil.Process(child.pid)}
            if os.getenv('SX_START'):roots['native']=Path(folder)
            else:roots['search']=psutil.Process(int(sxpid))
            send=marionette(port)
            home='http://127.0.0.1:'+Path(folder,'frontend-port').read_text()+'/'
            send('WebDriver:Navigate',{'url':home})
            time.sleep(12)
            data=[]
            def phase(name,action):
                data.append(measure(roots,name,action))
                Path(out).write_text(json.dumps(data))
            phase('idle',lambda:time.sleep(20))
            for query in ('Linux','Python','Fedora Linux'):
                def search():
                    send('WebDriver:Navigate',{'url':home+'?'+urlencode({'q':query})})
                    return send('WebDriver:ExecuteScript',{'script':"return document.querySelectorAll('article').length",'args':[]})['value']
                phase(query,search)
            send('WebDriver:Navigate',{'url':home})
            phase('after',lambda:time.sleep(15))
            if 'native' in roots:
                time.sleep(50)
                phase('sleep',lambda:time.sleep(15))
                assert data[-1]['stats']['search']['rss']==0
                query='Linux kernel'
                phase('resume',search)
            send('Marionette:Quit',{'flags':['eForceQuit']})
            child.wait(timeout=20)
        finally:
            if child.poll() is None:os.killpg(child.pid,15)
if __name__=='__main__':
    if sys.argv[1]=='--driver':driver(*sys.argv[2:])
    else:main(*sys.argv[1:])
