"""Offline launcher smoke test. Pass a staged usr/lib/elutorium directory."""
import http.client
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

src = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root/'engine').mkdir()
    (root/'tools').mkdir()
    for name in ('ui', 'runtime', 'sx'):
        (root/name).symlink_to(src/name)
    shutil.copy2(src/'launcher',root/'launcher')
    fake = root/'engine/firefox'
    fake.write_text('#!/bin/sh\nwhile [ ! -f "$HOME/done" ]; do sleep 0.1; done\n')
    fake.chmod(0o700)
    # Keep process setup, real imports and the channel. Replace provider I/O.
    code = (src/'tools/worker.py').read_text()
    code = code.replace("packet = query(stream.read(size).decode()).encode()", """
                        stream.read(size)
                        packet = f'PROBE-{os.getpid()}-{PRIVATE}-END'.encode()""")
    code = code.replace('        setup(folder)', """        (ROOT / f'pid-{os.getpid()}').touch()
        setup(folder)""")
    (root/'tools/worker.py').write_text(code)
    profile = root/'elutorium'
    env = dict(os.environ, HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
    proc = subprocess.Popen([root/'launcher'],env=env)
    def workers():
        return sum(Path('/proc',p.name[4:]).exists() for p in root.glob('pid-*'))
    def wait(fn):
        for _ in range(120):
            if fn():return
            time.sleep(.04)
        raise TimeoutError()
    def get(path,headers=None,retries=40):
        conn=http.client.HTTPConnection('127.0.0.1',port,timeout=10)
        conn.request('GET',path,headers=headers or {})
        response=conn.getresponse()
        data=response.read().decode()
        conn.close()
        if response.status==202 and path=="/veil-end" and retries:
            time.sleep(.05)
            return get(path,headers,retries-1)
        assert response.status in (200,204),response.status
        return data
    def probe(path,epoch=0):
        page=get(path,{"X-Elutorium-Private":str(epoch)} if epoch else {})
        assert 'PROBE-' in page, page[-180:]
        return page.split('PROBE-')[1].split('-END')[0]
    try:
        wait(lambda:(profile/'frontend-port').exists())
        port=int((profile/'frontend-port').read_text())
        assert 'Elutorium' in get('/') and 'Veil' in get('/veil/')
        assert workers()==0
        get('/warm',{'X-Elutorium-Warm':'1'})
        wait(lambda:workers()==1)
        assert get('/budget',{'X-Elutorium-Warm':'1'}) in ('15','45','120','300')
        get('/cool',{'X-Elutorium-Warm':'1'})
        wait(lambda:workers()==0)
        get('/warm',{'X-Elutorium-Warm':'1'})
        wait(lambda:workers()==1)
        warmed = set(root.glob('pid-*'))
        ordinary=probe('/?q=first')
        assert set(root.glob('pid-*')) == warmed
        assert ordinary==probe("/?q=example.org&search=1")
        assert ordinary.endswith('False') and ordinary==probe('/?q=second')
        private=probe('/veil/?q=elutorium-canary-2837',1)
        assert private.endswith('True') and ordinary.split('-')[0]!=private.split('-')[0]
        assert private == probe('/veil/?q=fourth',1)
        get('/veil-end',{'X-Elutorium-End':'1'})
        wait(lambda:workers()==0)
        assert not list(Path('/dev/shm').glob(f'elutorium-{proc.pid}-*'))
        assert all(b'elutorium-canary-2837' not in f.read_bytes() for f in profile.rglob('*') if f.is_file())
        other = probe('/veil/?q=new',2)
        assert other != private
        get('/veil-end',{'X-Elutorium-End':'1'})
        assert other == probe('/veil/?q=again',2)
        time.sleep(9)
        assert workers()==1
        wait(lambda:workers()==0)
        print('No startup worker, normal reuse and private teardown OK')
    finally:
        (root/'done').touch()
        proc.wait(timeout=5)
