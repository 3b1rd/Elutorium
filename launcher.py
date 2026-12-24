#!/usr/bin/python3
"""Elutorium desktop launcher."""
import base64
from string import Template
from tools.engine import prepare
import fcntl
import html
import json
import os
from pathlib import Path
import re
from tools import search
import shutil
import selectors
import socket
import signal
import subprocess as sp
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import build_opener, ProxyHandler, Request

ROOT = Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share") / "elutorium"
HTTP = build_opener(ProxyHandler({}))

def notify(message):
    print(message, file=sys.stderr, flush=True)
    if shutil.which("notify-send"):
        sp.run(["notify-send", "Elutorium", message], check=False)

UI = Path(__file__).resolve().parent/'ui'
ICON = base64.b64encode((UI/'icons/32.png').read_bytes()).decode('ascii')
PAGE = Template((UI/'page.html').read_text().replace('$favicon', ICON))
STYLE = (UI/'theme.css').read_text()
HEADING = '<header>'+(UI/'mark.svg').read_text()+'<h1>Elutorium</h1></header>'

def valid_url(url):
    try:
        parts = urlsplit(url)
        return parts.scheme in ("http","https") and bool(parts.hostname) and not parts.username
    except ValueError:
        return False

def results(base,q):
    if not isinstance(base,str):
        hits = base.query(q)
    else:
        data = urlencode({"q":q,"format":"json"}).encode()
        req = Request(base+"/search",data=data,headers={"Accept":"application/json","X-Real-IP":"127.0.0.1"})
        with HTTP.open(req,timeout=30) as reply:
            hits = json.load(reply)["results"]
    out = []
    for item in hits:
        url = item.get("url") or ""
        if valid_url(url):
            out.append('<article><small>%s</small><a href="%s">%s</a><p>%s</p></article>' %
                       tuple(html.escape(x) for x in (urlsplit(url).hostname,url,
                             item.get("title") or url,item.get("content") or "")))
    return "".join(out) or "<p>No results found.</p>"

class Page(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        if self.headers.get("Host")!=self.server.host or self.headers.get("Sec-Fetch-Site")=="cross-site":
            return self.send_error(403)
        path = urlsplit(self.path)
        if path.path!="/":
            return self.send_error(404)
        q = parse_qs(path.query).get("q",[""])[0].strip()
        body = HEADING
        content = ""
        if q:
            dest = q if "://" in q else "https://"+q
            if ("://" in q or re.fullmatch(r"[\w.-]+\.[\w-]{2,}(:\d+)?([/?#].*)?",q)) and not re.search(r"\s",q) and valid_url(dest) and q.isascii():
                self.send_response(303)
                self.send_header("Location",dest)
                self.end_headers()
                return
            body = ""
            try:
                content = self.server.search(q)
            except (OSError,ValueError,KeyError,TypeError,RuntimeError,sp.SubprocessError):
                content = "<p>Local search is unavailable. Reload to try again.</p>"
        value = html.escape(q)
        data = PAGE.substitute(title=value or 'Elutorium',css=STYLE,mode='results' if q else 'home',
            heading=body,focus='' if q else 'autofocus',value=value,content=content).encode()
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Content-Security-Policy","default-src 'none'; img-src data:; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(data)

def serve(server,wakeup):
    # Block on sockets. No polling timer while the reader is idle.
    with selectors.DefaultSelector() as selector:
        selector.register(server,selectors.EVENT_READ)
        selector.register(wakeup,selectors.EVENT_READ)
        while True:
            for key,_ in selector.select():
                if key.fileobj is wakeup:
                    return
                server.handle_request()

def write_changed(path,text):
    if path.is_file() and path.read_text()==text:
        return
    tmp=path.with_suffix(".pending")
    tmp.write_text(text)
    tmp.replace(path)

def create_history(profile):
    # Only seed a new profile. Never rewrite a pre-existing SQLite file or WAL.
    import sqlite3
    path=profile/"places.sqlite"
    with path.open("xb"):
        pass
    db=sqlite3.connect(path)
    try:
        db.execute("PRAGMA page_size=4096")
        db.execute("VACUUM")
    finally:
        db.close()

class SearchService:
    """One local search process. Stop after a quiet minute, never mid-query."""
    def __init__(self,delay=60):
        self.delay=delay
        self.lock=threading.RLock()
        self.timer=None
        self.base=None
        self.closed=False
        self.directory=None

    def warmup(self):
        try:
            self.request()
        except (OSError,ValueError,RuntimeError,sp.SubprocessError) as error:
            print("Search warmup failed:",error,file=sys.stderr)

    def start(self):
        deps=search.dependencies()
        if self.directory is None:
            self.directory=search.workspace(ROOT)
        return search.Worker(search.SOURCE,deps,self.directory.name)

    def stop(self):
        self.base.close()

    def expire(self):
        with self.lock:
            if self.timer is not threading.current_thread() or self.closed:
                return
            self.timer=None
            try:
                self.stop()
            except (OSError,RuntimeError,sp.SubprocessError) as error:
                print(error,file=sys.stderr)
            finally:
                self.base=None

    def request(self,q=None):
        with self.lock:
            if self.closed:
                raise RuntimeError("Search service closed")
            if self.timer:
                self.timer.cancel()
                self.timer=None
            if self.base is None:
                self.base=self.start()
            try:
                if q is not None:
                    return results(self.base,q)
            except (OSError,ValueError,RuntimeError):
                self.stop()
                self.base=None
                raise
            finally:
                if self.base is not None:
                    self.schedule()

    def schedule(self):
        self.timer=threading.Timer(self.delay,self.expire)
        self.timer.daemon=True
        self.timer.start()

    def close(self):
        with self.lock:
            self.closed=True
            if self.timer:
                self.timer.cancel()
            if self.base:
                self.stop()
                self.base=None
            if self.directory:
                self.directory.cleanup()

def ram_cache(profile):
    # MOZ_STARTUP_CACHE only redirects the startup cache, not Places or site data.
    import hashlib
    runtime=Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    try:
        if not runtime.is_absolute() or runtime.is_symlink():
            return None
        info=runtime.stat()
        if info.st_uid!=os.getuid() or info.st_mode & 0o077:
            return None
        dev=f"{os.major(info.st_dev)}:{os.minor(info.st_dev)}"
        mounts=Path("/proc/self/mountinfo").read_text().splitlines()
        if not any(row.split()[2]==dev and " - tmpfs " in row for row in mounts):
            return None
        if shutil.disk_usage(runtime).free<32*1024*1024:
            return None
        key=hashlib.sha256(os.fsencode(profile.resolve())).hexdigest()[:20]
        cache=runtime/("elutorium-gecko-"+key)
        cache.mkdir(mode=0o700,exist_ok=True)
        if cache.is_symlink() or cache.stat().st_uid!=os.getuid() or cache.stat().st_mode & 0o077:
            return None
        return str(cache/"startupCache.8.little")
    except OSError:
        return None

def browser(base,engine):
    profile = ROOT/"profile"
    if not profile.exists():
        profile.mkdir(parents=True)
        create_history(profile)
    # Preserve search URLs in Places when the previous port remains available.
    portfile = ROOT/"frontend-port"
    try:
        port = int(portfile.read_text())
        if not 1024 <= port <= 65535:
            raise ValueError()
        listener = ThreadingHTTPServer(("127.0.0.1",port),Page)
    except (OSError,ValueError):
        listener = ThreadingHTTPServer(("127.0.0.1",0),Page)
    rx,tx=socket.socketpair()
    with listener as server,rx,tx:
        write_changed(portfile,str(server.server_port))
        server.search = base.request if isinstance(base,SearchService) else lambda q: results(base,q)
        server.host = "127.0.0.1:"+str(server.server_port)
        home = "http://"+server.host+"/"
        prefs = json.loads((UI/'prefs.json').read_text())
        prefs['browser.startup.homepage'] = home
        write_changed(profile/"user.js","".join(f'user_pref("{k}", {json.dumps(v)});\n' for k,v in prefs.items()))
        worker=threading.Thread(target=serve,args=(server,rx),daemon=True)
        worker.start()
        try:
            env=os.environ.copy()
            cache=ram_cache(profile)
            if cache:
                env["MOZ_STARTUP_CACHE"]=cache
            sp.run([str(engine),"--name","elutorium","--no-remote","--profile",str(profile),home],check=True,env=env)
        finally:
            tx.sendall(b'x')
            worker.join()

def launch():
    with (ROOT/"lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            notify("Elutorium is already running or starting up.")
            return
        engine = prepare(ROOT,notify)
        service=SearchService()
        try:
            threading.Thread(target=service.warmup,daemon=True).start()
            browser(service,engine)
        finally:
            service.close()

if __name__=="__main__":
    os.umask(0o077)
    try:
        if os.getuid()==0:
            raise RuntimeError("Run Elutorium as a regular user without sudo.")
        ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
        signal.signal(signal.SIGTERM,lambda *_: sys.exit(0))
        launch()
    except Exception as error:
        notify(str(error))
        sys.exit(1)
