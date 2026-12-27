"""Exercise provider failures without sending a query over the network."""
import sys
from pathlib import Path
from types import SimpleNamespace as Record
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import worker
from compact import feather

def result(error="", hits=()):
    return Record(close=lambda:None, get_ordered_results=lambda:hits,
                  unresponsive_engines=[Record(error_type=error)] if error else [])

def run(*items):
    source = iter(items)
    search = Record(Search=lambda q:Record(search=lambda:next(source)))
    models = Record(EngineRef=lambda *args:None, SearchQuery=lambda *args:None)
    with patch.dict(sys.modules, {"searx": Record(search=search), "searx.search":search,
                                  "searx.search.models":models}):
        return worker.run_query("example")

worker.LIGHT=True
for error,title in [('access denied','Search request blocked'),('too many requests','Search rate limited'),
                    ('timeout','Search timed out'),('other','Search unavailable')]:
    page=run(result(error),result())
    assert page.startswith('<section class=offline>') and title in page
    assert page.count('@RETRY@')==1 and 'name=search value=1' in page
assert 'No results found' in run(result(),result())
hit=Record(url='https://example.org/',title='<example>',content='Hello')
page=run(result('access denied'),result(hits=[hit]))
assert page.startswith('<article>') and '&lt;example&gt;' in page
worker.LIGHT=False
assert 'rate limited' in run(result('too many requests'))
css='chrome/toolkit/skin/classic/global/aboutNetError.css'
data=feather(css,b'body {}')
assert data==feather(css,data) and b'body.el-feather' in data
print('Search state and network stylesheet checks passed')
