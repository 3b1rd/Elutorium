"""Check both source and packaged UI without touching a Gecko tree."""
from pathlib import Path
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import parent

def check(name, data):
    changed = parent.transform(name,data)
    assert parent.transform(name,changed) == changed
    assert parent.V2.encode() in changed
    assert parent.transform(name, parent.first_pass(name,data)) == changed
    if name == parent.WINDOW:
        for unused in (b'gProfiles.init()',b'NewTabPagePreloading.maybeCreatePreloadedBrowser',
                       b'gURLBar.delayedStartupInit()', b'gURLBar.initPlaceHolder()'):
            assert unused not in changed
        assert b'gURLBar.addGBrowserListeners()' in changed
    if name == parent.GLUE:
        assert b'lazy.SearchService.runBackgroundChecks()' not in changed
    if name == parent.PRELOADER:
        assert b'XRE_IsParentProcess() && mChildCache &&' in changed
        assert b'script->mSize < MAX_MAINTHREAD_DECODE_SIZE' in changed
        assert b'script->mReadyToExecute = true;' in changed
        assert b'script->mReadyToExecute' in changed
        assert b'script->HasRange() && script->IsMemMapped()' in changed
        assert b'script->mStencil = nullptr;' in changed
        return
    if name == parent.NATIVE:
        assert b'prefKB = 16384;' in changed
        assert b'JSGC_LOW_FREQUENCY_HEAP_GROWTH && pref == 150' in changed
        assert changed.count(b'ShouldReclaimBrowserPages()') == 3
        assert b'freeDirty && ShouldReclaimBrowserPages()' in changed
        assert b'sShuttingDown || XRE_GetProcessType() != GeckoProcessType_Default' in changed
        assert b'now - sLastRequest < TimeDuration::FromSeconds(30)' in changed
    for keep in {parent.GLUE:[b'LoginDetection.init',b'lazy.SafeBrowsing.init()',b'lazy.ExtensionsUI.init()',b'lazy.RemoteSettings.init()',b'ChromeUtils.ensureJSOracleStarted()'],
                 parent.WINDOW:[b'gProtectionsHandler.init()',b'gTrustPanelHandler.init()'],
                 parent.NATIVE:[b'XRE_GetProcessType() == GeckoProcessType_Default',b'!Preferences::HasUserValue(aPrefName)']}[name]:
        assert keep in changed, keep
    assert b'lazy.SearchSERPTelemetry.init();' not in changed
    assert b'gBrowserThumbnails.init();' not in changed
    assert parent.MARKER.encode() in changed

for key, rel in parent.PATHS.items():
    check(key,(Path(sys.argv[1])/rel).read_bytes())
if len(sys.argv)>2:
    with zipfile.ZipFile(sys.argv[2]) as jar:
        for key in (parent.GLUE,parent.WINDOW):
            check(key,jar.read(key))
print('Parent patch checks passed')
