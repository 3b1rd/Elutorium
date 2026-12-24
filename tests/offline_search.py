"""Run with the private interpreter. Replace only online provider I/O."""
import importlib.util
from pathlib import Path
import sys
import tempfile

root = Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/'tools'))
import worker

with tempfile.TemporaryDirectory() as temp:
    worker.setup(temp)
    for name in ('flask','werkzeug','searx.plugins'):
        assert importlib.util.find_spec(name) is None, name
    from searx.search import PROCESSORS
    from searx.result_types import EngineResults
    def response(q, params):
        result = EngineResults()
        result.add(result.types.MainResult(url='https://example.org/',title=q,content='test'))
        return result
    for name in worker.NAMES:
        PROCESSORS[name]._search_basic = response
    body = worker.query('<test>')
    assert 'example.org' in body and '&lt;test&gt;' in body and '<test>' not in body, body
    print('Offline provider and escaping checks passed')
