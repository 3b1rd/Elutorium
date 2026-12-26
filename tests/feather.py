"""No network or installed browser required."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import worker
from compact import feather

calls = []
def fixture(text):
    calls.append(text)
    return '<article>'+text+'</article>'
worker.run_query = fixture
worker.query('one')
worker.query('one')
assert calls == ['one']
worker.cache['one'] = (0,'expired')
worker.query('one')
assert len(calls)==2
for word in ['two','three','four']:
    worker.query(word)
assert list(worker.cache)==['two','three','four']
worker.PRIVATE=True
worker.query('four')
worker.query('private')
assert calls[-2:]==['four','private']
assert 'private' not in worker.cache
name='chrome/toolkit/content/global/aboutNetError.mjs'
data=feather(name,b'  document.body.classList.add("neterror");')
assert b'!gIsCertError' in data and feather(name,data)==data
assert feather('unrelated',b'original')==b'original'
print('Search cache, Veil isolation and error page checks passed')
