import launcher as E
from unittest.mock import patch
import tempfile,threading,os
from pathlib import Path
calls=[]
ready=threading.Event()
class Stub:
    def __init__(self,*args):
        calls.append("start")
        ready.set()
    def query(self,q):
        assert q=="Hello, café"
        return [{"title":"<script>","url":"https://example.com/"},{"url":"javascript:alert(1)"}]
    def close(self):
        calls.append("stop")
def firefox(args,**kw):
    url=args[-1]
    assert 'Elutorium' in E.HTTP.open(url).read().decode()
    assert ready.wait(1) and calls[-1]=='start'
    ready.clear()
    response=E.HTTP.open(url+'?'+E.urlencode({'q':'Hello, café'})).read().decode()
    assert '&lt;script&gt;' in response and 'javascript:' not in response
    prior=len(calls)
    E.launch()
    assert len(calls)==prior
with patch.object(E,"prepare",return_value="test-engine"),tempfile.TemporaryDirectory() as d,patch.object(E,'notify'),patch.object(E.search,'Worker',Stub),patch.object(E.search,'dependencies',return_value='deps'),patch.object(E.sp,'run',firefox):
    E.ROOT=Path(d)/'elutorium'
    E.ROOT.mkdir()
    E.launch()
    E.launch()
    assert calls==['start','stop','start','stop']

print('OK',calls)

# No writes on unchanged launches. Keep all existing Places files as they are.
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'profile'
    p.mkdir()
    E.create_history(p)
    assert (p/'places.sqlite').read_bytes()[16:18]==b'\x10\x00'
    assert not (p/'favicons.sqlite').exists()
    path=p/'user.js'
    E.write_changed(path,'foo')
    identity=path.stat().st_ino
    E.write_changed(path,'foo')
    assert path.stat().st_ino==identity

class Service(E.SearchService):
    def start(self):
        calls.append('wake')
        return 'test'
    def stop(self):
        calls.append('sleep')
service=Service(delay=.05)
calls.clear()
service.request()
service.timer.join(1)
assert calls==['wake','sleep']
with patch.object(E,'results',return_value='OK'):
    assert service.request('Linux')=='OK'
service.close()
assert calls==['wake','sleep','wake','sleep']
print('Idle/resume and write suppression OK')
with tempfile.TemporaryDirectory(dir='/dev/shm') as runtime, patch.dict(os.environ, XDG_RUNTIME_DIR=runtime):
    with patch.object(E.shutil,'disk_usage') as disk:
        disk.return_value.free=64*1024*1024
        profile=Path(runtime)/'profile'
        first=E.ram_cache(profile)
        assert first and Path(first).parent.parent==Path(runtime)
        assert first==E.ram_cache(profile) and first!=E.ram_cache(profile.parent)
        disk.return_value.free=0
        assert E.ram_cache(profile) is None
        disk.return_value.free=64*1024*1024
        os.chmod(runtime,0o755)
        assert E.ram_cache(profile) is None
print('Startup cache OK')
