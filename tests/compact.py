"""Check the ESR patch and a staged package without modifying the SDK."""
from pathlib import Path
import json
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import compact

tree = Path(sys.argv[1])
for rel, change in [(compact.CONTENT,compact.media),(compact.SOURCE,compact.patch)]:
    result = change((tree/rel).read_bytes())
    assert change(result) == result
assert b'rdd->LaunchRDDProcess();' not in compact.media((tree/compact.CONTENT).read_bytes())
assert 'EnsureRDDProcessAndCreateBridge' in (tree/'ipc/glue/BackgroundParentImpl.cpp').read_text()
assert 'LaunchRDDProcess()->Then(' in (tree/'dom/media/ipc/RDDProcessManager.cpp').read_text()
if len(sys.argv)>2:
    stage = Path(sys.argv[2])
    with zipfile.ZipFile(stage/'omni.ja') as z:
        assert compact.MARK.encode() in z.read(compact.BACKGROUND)
        assert z.getinfo(compact.BACKGROUND).compress_type==zipfile.ZIP_DEFLATED
    with zipfile.ZipFile(stage/'browser/omni.ja') as z:
        data=json.loads(z.read('chrome/browser/content/browser/built_in_addons.json'))
        ids={a['addon_id'] for a in data['builtins']}
        assert {'webcompat@mozilla.org','pictureinpicture@mozilla.org'} <= ids
        assert not {'newtab@mozilla.org','addons-search-detection@mozilla.com'} & ids
        assert z.getinfo('modules/BrowserGlue.sys.mjs').compress_type==zipfile.ZIP_DEFLATED
print('Compact Gecko checks passed')
