#!/usr/bin/env python3
"""Fedora Linux, Python 3.11+. Run from Elutorium 1.2.0 project root."""
import socket
import csv, hashlib, os, platform, shutil, signal, statistics, subprocess as sp
import tempfile, time, threading, zipfile, struct, re, sys, json, secrets
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from concurrent.futures import ThreadPoolExecutor
import argparse
P=Path
arch=platform.machine()
def check(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
JS=r"""
window.addEventListener("load",async()=>{
 const wait=t=>new Promise(r=>setTimeout(r,t));
 const env=k=>Services.env.get("EB_"+k);
 const el=env("APP")==="Elutorium";
 const base="http://127.0.0.1:"+env("PORT");
 const home=el?Services.prefs.getStringPref("browser.startup.homepage"):base+"/home";
 const report=(phase,extra={})=>dump(env("KEY")+JSON.stringify({phase,tabs:gBrowser.tabs.length,
  sleeping:Array.from(gBrowser.tabs,(t,i)=>t.hasAttribute("pending")?i+1:0).filter(Boolean),
  fission:Services.appinfo.fissionAutostart,sandbox:Services.prefs.getIntPref("security.sandbox.content.level",-1),
  version:Services.appinfo.version,...extra})+"\n");
 const until=async fn=>{for(let i=0;i<80;i++){if(fn())return;await wait(100)}throw Error("Page timeout")};
 const go=async(url,title)=>{openTrustedLinkIn(url,"current");await wait(180);await until(()=>gBrowser.selectedTab.label===title&&!gBrowser.selectedTab.hasAttribute("busy"))};
 const diag=env("DIAG")==="1", quick=env("QUICK")==="1";
 function counters(label){
   if(!diag)return;
   const values={};
   try{
     const mm=Cc["@mozilla.org/memory-reporter-manager;1"].getService(Ci.nsIMemoryReporterManager);
     for(const key of ["heapAllocated","heapOverheadFraction","JSMainRuntimeGCHeap","storageSQLite","imagesContentUsedUncompressed","residentUnique"]){
       try{values[key]=mm[key];}catch{}
     }
   }catch{}
   report("counters",{label,values});
 }
 async function inspect(label){
   if(!diag)return;
   try{
   const mm=Cc["@mozilla.org/memory-reporter-manager;1"].getService(Ci.nsIMemoryReporterManager);
   const totals={};
   const rules=[["extensions",/moz-extension|extension\(/],["sqlite",/sqlite/i],["images",/images|image-cache/],["network",/network|http-cache/],["layout",/layout|style-sets/],["dom",/\/dom[/-]/],["gc",/gc-heap|gc-chunks|gc-committed/],["js",/js-|javascript|script-source/],["allocator",/heap-(?:overhead|unused)/]];
   const done=new Promise(resolve=>mm.getReports((proc,path,kind,units,n)=>{
     if(units!==0 || n<0 || !path.startsWith("explicit/"))return;
     const key=(!proc || proc.startsWith("Main Process")?"parent":"children")+"_"+(rules.find(r=>r[1].test(path))?.[0]||"other");
     totals[key]=(totals[key]||0)+n;
   },null,()=>resolve(true),null,true));
   const complete=await Promise.race([done,wait(2500).then(()=>false)]);
   report("memory",{label,complete,totals,heap:mm.heapAllocated,overhead:mm.heapOverheadFraction});
   }catch{report("memory",{label,complete:false,totals:{}});}
 }
 const sample=async phase=>{report(phase);await wait(1250);report("-")};
 try{
  await wait(1800);
  if(gDialogBox.isOpen)document.getElementById("window-modal-dialog")?.close();
  await wait(400);
  const {AddonManager:am}=ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
  const addon=()=>am.getAddonByID("uBlock0@raymondhill.net");
  if(env("MODE")==="cold"){
   if(await addon())throw Error("Expected clean profile");
   await wait(3500);await sample("idle");
   await inspect("idle");counters("before_query");report("search");
   await go(el?home+"?q=Linux":base+"/results","Linux");
   const loaded=performance.now();counters("loaded");await wait(900);counters("loaded_900ms");report("-");await sample("results");
   counters("results");await inspect("results");
   if(diag)for(const sec of [5,15,30]){
     await wait(Math.max(0,loaded+1000*sec-performance.now()));
     await sample("results_"+sec+"s");await inspect("results_"+sec+"s");
   }
   await go(home,"Elutorium");await wait(quick?6500:11300);await sample("home_again");
   await inspect("home_again");
   if(!quick){
   const file=Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile);
   file.initWithPath(env("XPI"));
   const task=await am.getInstallForFile(file);
   await task.install();await wait(5000);
   if(!(await addon())?.isActive)throw Error("uBlock install failed");
   }
  }else{
   const u=await addon();
   if(!u?.isActive||u.version!=="1.78.2")throw Error("uBlock inactive");
   await wait(5400);await sample("ubo_idle");
   for(let i=1;i<=5;i++){
    const url="http://127.0.0."+i+":"+env("PORT")+"/tab";
    if(i===1)openTrustedLinkIn(url,"current");
    else gBrowser.selectedTab=gBrowser.addTrustedTab(url,{inBackground:false});
    await wait(300);
   }
   await wait(1550);
   await until(()=>gBrowser.tabs.length===5&&Array.from(gBrowser.tabs).every((t,i)=>t.linkedBrowser.currentURI.spec==="http://127.0.0."+(i+1)+":"+env("PORT")+"/tab"&&!t.hasAttribute("busy")));
   if(gBrowser.tabs.some(t=>t.hasAttribute("pending")))throw Error("Early discard");
   await sample("tabs_loaded");await wait(4600);await sample("same_pause");
   if(!el){
    const target=JSON.parse(env("MATCH"));
    for(const i of target){
     const t=gBrowser.tabs[i-1];
     if(t.selected)throw Error("Invalid discard target");
     await gBrowser.prepareDiscardBrowser(t);
     if(!gBrowser.discardBrowser(t,false))throw Error("Firefox declined discard");
    }
    await wait(1800);
   }else await wait(1800);
   await sample("matched");await inspect("matched");
   if(diag){
     for(const tab of Array.from(gBrowser.tabs))if(!tab.selected)gBrowser.removeTab(tab,{animate:false});
     await wait(2400);await sample("tabs_closed");await inspect("tabs_closed");
   }
   if(!u.isActive)throw Error("uBlock disabled");
  }
  report("done");
 }catch(e){report("failed",{error:String(e)})}
 Services.startup.quit(Ci.nsIAppStartup.eForceQuit);
},{once:true});
"""
def instrument(engine,el):
    jar=engine/'browser/omni.ja'
    check(not jar.is_symlink() and jar.resolve().is_relative_to(engine.resolve()),'External browser archive')
    with jar.open('r+b') as f:
        if f.read(8)[4:]==b'PK\x01\x02':
            f.seek(-22,2);end=f.read(22);size,off=struct.unpack_from('<II',end,12)
            check(off==4 and end[:4]==b'PK\x05\x06','Unknown jar layout')
            f.seek(off);idx=f.read(size);f.seek(0,2);pos=f.tell()
            f.write(idx+end[:16]+struct.pack('<I',pos)+end[20:])
    tmp=jar.with_suffix('.tmp')
    with zipfile.ZipFile(jar) as old,zipfile.ZipFile(tmp,'w') as new:
        target='chrome/browser/content/browser/browser-sets.js'
        check(target in old.namelist(),'Firefox browser-sets.js missing')
        for e in old.infolist():
            b=old.read(e)
            if e.filename==target:
                if el:
                    anchor=b'const age = 5 * 60 * 1000;'
                    check(b.count(anchor)==1,'Expected 1.2.0 Hibernate timer')
                    b=b.replace(anchor,b'const age = 6000;')
                b+=JS.encode()
            new.writestr(e,b)
    tmp.replace(jar)

def monitor(pid):
    children={}
    for f in P('/proc').glob('[0-9]*/stat'):
        try:
            a=f.read_bytes().rsplit(b') ',1)[1].split()
            children.setdefault(int(a[1]),[]).append(int(f.parent.name))
        except OSError:pass
    ids=[pid];total=parent=worker=ext=n=0
    write_bytes=cancelled=unreadable=0
    for i in ids:
        ids.extend(children.get(i,[]))
        d=P('/proc')/str(i)
        try:
            name=(d/'comm').read_text().strip()
            cmd=(d/'cmdline').read_bytes()
            pss=next(int(l.split()[1]) for l in (d/'smaps_rollup').read_text().splitlines() if l.startswith('Pss:'))/1024
        except (FileNotFoundError,ProcessLookupError,StopIteration):continue
        try:
            io=dict(line.split(": ") for line in (d/"io").read_text().splitlines())
            write_bytes+=int(io["write_bytes"])
            cancelled+=int(io["cancelled_write_bytes"])
        except (OSError,KeyError,ValueError):
            unreadable+=1
        n+=1;total+=pss
        if b'/tools/worker.py' in cmd:worker+=pss
        if name=='WebExtensions':ext+=pss
        if i==pid or i in children.get(pid,[]):
            if name in ('firefox','firefox-bin'):parent+=pss
    return total,parent,worker,ext,n,write_bytes,cancelled,unreadable

def profile_state(profile):
    state={}
    for root,dirs,files in os.walk(profile):
        for name in files:
            f=P(root)/name
            try:
                st=f.lstat()
                state[str(f.relative_to(profile))]=(st.st_mtime_ns,st.st_size,st.st_ino)
            except OSError:pass
    return state

def run(name,mode,cmd,profile,match):
    print(name,mode,flush=True)
    env=dict(os.environ,HOME=str(profile),XDG_DATA_HOME=str(profile/'data'),XDG_CACHE_HOME=str(profile/'cache'),XDG_CONFIG_HOME=str(profile/'config'),MOZ_HEADLESS='1',MOZ_HEADLESS_WIDTH='800',MOZ_HEADLESS_HEIGHT='600',EB_DIAG=str(int(args.diagnostics)),EB_QUICK=str(int(args.quick)),EB_PORT=str(port),EB_APP=name,EB_MODE=mode,EB_XPI=str(xpi),EB_KEY=token,EB_MATCH=json.dumps(match))
    log=tmp/'browser.log'
    with log.open('wb') as out:
        proc=sp.Popen(cmd,env=env,stdout=out,stderr=out,start_new_session=True)
    audit=profile_state(profile) if args.diagnostics else {}
    start=time.monotonic();phase='-';rows=[];last=[]
    try:
        with log.open(errors='replace') as f:
            while time.monotonic()-start<120:
                for line in f:
                    if not line.startswith(token):continue
                    event=json.loads(line[len(token):])
                    if event["phase"]=="counters":
                        details.append(dict(event,browser=name,mode=mode,seconds=round(time.monotonic()-start,3)))
                        continue
                    m=event
                    phase=m["phase"]
                    if phase=='memory':
                        m.update(browser=name,mode=mode,seconds=round(time.monotonic()-start,3))
                        details.append(m)
                        phase='-'
                        continue
                    if args.diagnostics and phase!='-':
                        current=profile_state(profile)
                        changed={}
                        for file in current.keys()|audit.keys():
                            if current.get(file)!=audit.get(file):
                                group=next((x for x in ('user.js','prefs.js','places.sqlite','cookies.sqlite','sessionstore','storage','cache2','startupCache','extensions','favicons.sqlite') if P(file).name.startswith(x) or x in P(file).parts),'other')
                                changed[group]=changed.get(group,0)+1
                        details.append(dict(browser=name,mode=mode,phase=phase,seconds=round(time.monotonic()-start,3),changed_since_previous_marker=changed))
                        audit=current
                    check(phase!='failed' ,m.get('error','Browser error'))
                    check(m['fission'] and m['sandbox']>0,'Missing isolation')
                    if phase=='done':
                        proc.wait(timeout=12)
                        check(proc.returncode==0,'Browser exit failed')
                        return last
                    if phase!='-':
                        print(' ',phase,flush=True)
                        if phase=='matched':last=m['sleeping']
                if proc.poll() is not None:break
                if phase!='-':
                    row=monitor(proc.pid)
                    check(row[0]>0,'Empty process tree')
                    writer.writerow([name,m['version'],arch,mode,phase,round(time.monotonic()-start,3),*row,m['tabs'],'|'.join(map(str,last)),m['fission'],m['sandbox'],'1.78.2' if mode=='warm' else 'off',hashes[name],fixture])
                    csvfile.flush()
                    if name=='Elutorium' and phase=='home_again':check(row[2]==0,'Worker still active')
                    if name=='Elutorium' and phase=='results':check(row[2]>0,'Search worker missing')
                time.sleep(.095)
        raise RuntimeError('No completion marker')
    finally:
        if proc.poll() is None:
            try:os.killpg(proc.pid,signal.SIGTERM)
            except ProcessLookupError:pass
        if sys.exc_info()[0]:
            print(log.read_text(errors='replace')[-900:],file=sys.stderr)

class Server(ThreadingHTTPServer):allow_reuse_address=True
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        i=int(self.server.server_address[0][-1])
        body=pages[i-1] if self.path=='/tab' else html.get(self.path,b'')
        if self.path=='/control.png':probes.add('control')
        if self.path=='/ads/banners/sample.png':probes.add('ad')
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',f"default-src 'none'; style-src 'unsafe-inline'; img-src http://127.0.0.5:{port} data:; base-uri 'none'; form-action 'none'")
        self.end_headers();self.wfile.write(body)

def prepare():
    data=P(os.getenv('XDG_DATA_HOME',P.home()/'.local/share'))
    sdk=P(os.getenv('ELUTORIUM_SDK',data/'elutorium-sdk'))/'gecko/153.9.0'/arch
    rpm=P(f'build/RPMS/{arch}/elutorium-1.2.0-1.{arch}.rpm').resolve()
    check(rpm.exists(),f'Build the RPM first: bash package.sh {arch} rpm')
    ff=next((x for x in [P('/usr/lib64/firefox'),P('/usr/lib/firefox'),P('/opt/firefox')] if (x/'browser/omni.ja').exists()),None)
    missing=[x for x in ['rpm2cpio','cpio','curl'] if not shutil.which(x)]
    if not ff:missing.append('firefox')
    if missing:
        sp.run(['sudo','dnf','install','-y',*['rpm' if x=='rpm2cpio' else x for x in missing]],check=True)
        if not ff:ff=P('/usr/lib64/firefox')
    with sp.Popen(['rpm2cpio',rpm],stdout=sp.PIPE) as src:
        sp.run(['cpio','-idm','--no-absolute-filenames','--quiet'],cwd=tmp,stdin=src.stdout,check=True)
        check(src.wait()==0,'RPM extraction failed')
    check(sha(app/'engine/libxul.so')==sha(sdk/'libxul.so'),'Rebuild RPM from active SDK')
    shutil.copytree(ff,tmp/'ff',symlinks=True)
    for name in ['browser/omni.ja','omni.ja']:
        j=tmp/'ff'/name
        if j.is_symlink():
            j.unlink();shutil.copyfile(ff/name,j)

def download(pair):
    url,dest=pair
    sp.run(['curl','-fsSL','--proto','=https','--retry','1','--max-time','25','-o',dest,url],check=True)
    check(dest.stat().st_size>10000,'Incomplete download: '+url)

def execute():
    global port,fixture,pages,html,writer,csvfile
    prepare()
    urls=['https://en.wikipedia.org/wiki/Linux','https://www.python.org/','https://www.kernel.org/','https://news.ycombinator.com/','https://www.rust-lang.org/']
    files=[]
    if not args.quick:
        cache=P('build/bench-cache').resolve()
        cache.mkdir(exist_ok=True)
        files=[cache/f'page{i}.html' for i in range(1,6)]
        cached=cache/xpi.name
        pairs=list(zip(urls,files))+[('https://addons.mozilla.org/firefox/downloads/file/5456990/ublock_origin-1.78.2.xpi',cached)]
        def fetch(pair):
            url,dest=pair
            if args.refresh or not dest.is_file() or dest.stat().st_size<=10000:
                part=tmp/(dest.name+'.part')
                download((url,part))
                part.replace(dest)
        with ThreadPoolExecutor(6) as pool:list(pool.map(fetch,pairs))
        shutil.copyfile(cached,xpi)
        check(sha(xpi)=='8e2ab7a53250b3543318fe5bf98c5017333296b5d24d6070add67142818d10fe','Unexpected uBlock XPI checksum')
    fixture=hashlib.sha256(''.join(map(sha,files)).encode()).hexdigest()
    for name,engine in [('Elutorium',app/'engine'),('Firefox',tmp/'ff')]:
        hashes[name]=sha(engine/'libxul.so')
        instrument(engine,name=='Elutorium')
    worker=app/'tools/worker.py'
    s=worker.read_text()
    check('def query(text):' in s,'Unexpected worker')
    worker.write_text(s.replace('def query(text):','''    from searx.result_types import EngineResults
    def response(q, params):
        results=EngineResults()
        for i in range(15):
            results.add(results.types.MainResult(url=f'https://example.org/{i}', title=f'Linux {i}',content='Example result for Linux. '*6))
        return results
    for name in NAMES:
        PROCESSORS[name]._search_basic=response

def query(text):'''))
    body=sp.check_output([app/'runtime/bin/python3.12','-ISB','-c',"""import sys,tempfile
sys.path.insert(0,'tools')
import worker
with tempfile.TemporaryDirectory() as t:
 worker.setup(t)
 print(worker.query('Linux'),end='')
"""],cwd=app,timeout=12)
    check(body.count(b'<article>')==15,'Invalid search fixture')
    html={'/home':(app/'ui/home.html').read_bytes(),'/results':(app/'ui/results.html').read_bytes().replace(b'@QUERY@',b'Linux').replace(b'@BODY@',body)}
    port=0
    for i in range(1,6):
        h=Server(('127.0.0.'+str(i),port),Handler);port=h.server_port
        threading.Thread(target=h.serve_forever,daemon=True).start()
    pages=[f.read_bytes()+f'<img src="http://127.0.0.5:{port}/control.png"><img src="http://127.0.0.5:{port}/ads/banners/sample.png">'.encode() for f in files]
    # Reserve a non-listening loopback port. Fail closed for non-local HTTP(S).
    blocked=socket.socket()
    blocked.bind(('127.0.0.1',0))
    deny=blocked.getsockname()[1]
    prefs={'browser.dom.window.dump.enabled':True,'network.proxy.type':1,
           'network.proxy.http':'127.0.0.1','network.proxy.http_port':deny,
           'network.proxy.ssl':'127.0.0.1','network.proxy.ssl_port':deny,
           'network.proxy.no_proxies_on':','.join('127.0.0.'+str(i) for i in range(1,6)),
           'network.proxy.failover_direct':False,'network.dns.disablePrefetch':True,
           'network.trr.mode':5,'network.captive-portal-service.enabled':False,
           'network.connectivity-service.enabled':False}
    defaults=''.join(f'user_pref("{k}",{json.dumps(v)});\n' for k,v in prefs.items())
    with (app/'ui/defaults.js').open('a') as f:f.write('\n'+defaults)
    path=P(time.strftime('elutorium-bench-%Y%m%d-%H%M%S.csv'))
    match=[]
    with path.open('x') as csvfile:
        writer=csv.writer(csvfile)
        writer.writerow('browser version arch mode phase seconds pss_MiB parent_MiB searxng_MiB extensions_MiB processes write_bytes cancelled_write_bytes io_unreadable tabs sleeping_indices fission sandbox_level ublock libxul_sha256 snapshots_sha256'.split())
        for name in ('Elutorium','Firefox'):
            profile=tmp/name;profile.mkdir()
            cmd=[app/'launcher']
            if name=='Firefox':
                ffprofile=profile/'profile';ffprofile.mkdir()
                (ffprofile/'user.js').write_text(defaults)
                cmd=[tmp/'ff/firefox','--no-remote','--profile',ffprofile,'about:home']
            run(name,'cold',cmd,profile,[])
            if args.quick:continue
            probes.clear()
            asleep=run(name,'warm',cmd,profile,match)
            check(probes=={'control'},'Ad blocking probe failed: '+name)
            if name=='Elutorium':match=asleep
            else:check(match==asleep,'Discard mismatch')
    with path.open() as f:
        rows=list(csv.DictReader(f))
    for name in hashes:
        for phase in ('idle','search','results','home_again','ubo_idle','tabs_loaded','same_pause','matched'):
            if args.quick and phase=='ubo_idle':break
            a=[float(r['pss_MiB']) for r in rows if r['browser']==name and r['phase']==phase]
            check(len(a)>=3,'Insufficient samples: '+phase)
            print(name,phase,round((max if phase=='search' else statistics.median)(a),1),'MiB')
    print('CSV:',path.resolve())
    if args.diagnostics:
        output=path.with_suffix('.json')
        output.write_text(json.dumps(details,indent=2))
        print('Diagnostics:',output.resolve())
        if any(d.get('complete') is False for d in details):
            print('Some memory reports were incomplete. See the JSON file.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--diagnostics',action='store_true')
    parser.add_argument('--quick',action='store_true')
    parser.add_argument('--refresh',action='store_true')
    args=parser.parse_args()
    details=[dict(version='1.2.0',quick=args.quick,malloc_trial=os.getenv('ELUTORIUM_PYTHON_MALLOC')=='1')]
    check(os.geteuid()!=0,'Run without sudo')
    P('build').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=P.cwd()/'build',prefix='bench-') as folder:
        tmp=P(folder);app=tmp/'usr/lib/elutorium';xpi=tmp/'ubo.xpi'
        token='EB'+secrets.token_hex(10);probes=set();hashes={}
        execute()
