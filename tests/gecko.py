"""Smoke test with Marionette over loopback, using a fresh temporary profile."""
from pathlib import Path
import threading
import base64
import sqlite3,sys,socket,time,json,tempfile,subprocess
from unittest.mock import patch
import launcher as E
spawn=subprocess.Popen
def run(args,**kw):
    profile=Path(args[-2])
    home=args[-1]
    with socket.socket() as test:
        test.bind(('127.0.0.1',0))
        port=test.getsockname()[1]
    with (profile/'user.js').open('a') as f:
        f.write(f'user_pref("marionette.port", {port});\n')
    process=spawn(args[:-1]+['--headless','--remote-allow-system-access','--marionette',home])
    try:
        for i in range(150):
            try:
                sock=socket.create_connection(('127.0.0.1',port),timeout=15)
                break
            except OSError:
                time.sleep(.1)
        else:
            raise TimeoutError('Marionette')
        stream=sock.makefile('rb')
        def read():
            length=b''
            while (c:=stream.read(1))!=b':':
                if not c:raise EOFError
                length+=c
            return json.loads(stream.read(int(length)))
        print(read())
        def send(name,params=None):
            data=json.dumps([0,1,name,params or {}]).encode()
            sock.sendall(str(len(data)).encode()+b':'+data)
            reply=read()
            assert not reply[2],reply
            return reply[3]
        send('WebDriver:NewSession',{'capabilities':{'alwaysMatch':{}}})
        send('WebDriver:Navigate',{'url':home})
        def js(script):
            return send('WebDriver:ExecuteScript',{'script':script,'args':[]})['value']
        print(js('return [document.title,document.activeElement.tagName,matchMedia("(prefers-color-scheme: dark)").matches]'))
        assert js('return document.title')=='Elutorium'
        url=home+'?q=example+test'
        send('WebDriver:Navigate',{'url':url})
        send('Marionette:SetContext',{'value':'chrome'})
        def snap(width,height):
            assert js("""return !document.querySelector("#el-nav [title]") && !Services.prefs.getBoolPref("browser.uitour.enabled") && !JSON.parse(Services.prefs.getStringPref("browser.newtabpage.activity-stream.asrouter.providers.cfr")).enabled""")
            send("WebDriver:SetWindowRect",{"width":width,"height":height})
            time.sleep(.35)
            print(js("""return [window.innerWidth,window.innerHeight,...Array.from(document.querySelectorAll('#el-nav,#el-nav>*'),e=>[e.id,e.clientWidth,e.clientHeight,e.disabled])]"""))
            assert js("return document.getElementById('el-nav').scrollWidth<=window.innerWidth && getComputedStyle(document.getElementById('urlbar')).visibility==='hidden'")
            shot=send("WebDriver:TakeScreenshot",{"full":False})["value"]
            Path(f"preview-{width}.png").write_bytes(base64.b64decode(shot))
        def click(control):
            js(f'document.getElementById("el-{control}").click()')
            time.sleep(.6)
        click("back")
        assert js("return gBrowser.currentURI.spec")==home
        snap(1024,600)
        snap(480,320)
        snap(640,480)
        snap(320,240)
        click("forward")
        assert js("return gBrowser.currentURI.spec")==url
        click("reload")
        click("home")
        assert js("return gBrowser.currentURI.spec")==home
        send('WebDriver:PerformActions' ,{'actions':[{'id':'keyboard','type':'key','actions':[
            {'type':'keyDown','value':'\ue009'},{'type':'keyDown','value':'l'},
            {'type':'keyUp','value':'l'},{'type':'keyUp','value':'\ue009'}]}]})
        time.sleep(1)
        assert js('return document.activeElement.id')=="el-address"
        js("""let el=document.activeElement; el.value="example test";el.dispatchEvent(new KeyboardEvent("keydown",{key:"Enter",bubbles:true}))""")
        time.sleep(.8)
        print(js("return gBrowser.currentURI.spec"))
        assert js("return gBrowser.currentURI.spec").replace("%20","+")==url
        send("WebDriver:SetWindowRect",{"width":640,"height":480})
        target="http://127.0.0.1:"+str(other.server_port)+"/article"
        js('let e=document.getElementById("el-address"); e.focus();e.value="'+target+'";e.dispatchEvent(new KeyboardEvent("keydown",{key:"Enter",bubbles:true}))')
        time.sleep(1)
        assert js("return gBrowser.currentURI.spec")==target
        assert js('return document.getElementById("el-address").value')==target
        print("External navigation OK")
        send('Marionette:SetContext',{'value':'content'})
        send('Marionette:Quit',{'flags':['eForceQuit']})
        process.wait(timeout=15)
        with sqlite3.connect(profile/'places.sqlite') as db:
            assert db.execute('select 1 from moz_places where url=? and visit_count>0',(url,)).fetchone()
            print("Page size", db.execute("PRAGMA page_size").fetchone())
            assert db.execute("PRAGMA page_size").fetchone()==(4096,)
            assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
            print('History OK')
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
class Other(E.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'<title>Another site</title>')
with E.ThreadingHTTPServer(('127.0.0.1',0),Other) as other,tempfile.TemporaryDirectory() as d,patch.object(E.sp,'run',run):
    threading.Thread(target=other.serve_forever,daemon=True).start()
    E.ROOT=Path(d)
    E.browser('http://127.0.0.1:1',Path(sys.argv[1]).resolve())
