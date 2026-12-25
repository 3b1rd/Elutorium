"""Parent startup changes for the pinned Firefox ESR 153.9.0 tree."""
from pathlib import Path
import sys

GLUE = 'modules/BrowserGlue.sys.mjs'
WINDOW = 'chrome/browser/content/browser/browser-init.js'
NATIVE = 'dom/base/nsJSEnvironment.cpp'
PRELOADER = 'js/xpconnect/loader/ScriptPreloader.cpp'
PATHS = {PRELOADER:PRELOADER, GLUE:'browser/components/BrowserGlue.sys.mjs',
         WINDOW:'browser/base/content/browser-init.js', NATIVE:NATIVE}
MARKER = '// Elutorium parent memory v1'

def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Unexpected ESR source near ' + old[:70])
    return text.replace(old, new)

def first_pass(name, data):
    text = data.decode()
    if name == PRELOADER:
        anchor = """void ScriptPreloader::CacheWriteComplete() {
  mSaveThread->AsyncShutdown();
  mSaveThread = nullptr;
  mSaveComplete = true;"""
        cleanup = """
  // Elutorium: discard decoded parent stencils after the writer is done.
  // Never unmap the backing store or disturb pending decodes or child data.
  if (XRE_IsParentProcess() && !Active()) {
    MonitorAutoLock lock(mMonitor);
    for (auto& script : IterHash(mScripts, Match<ScriptStatus::Saved>())) {
      if (!script->mReadyToExecute || !script->mStencil) {
        continue;
      }
      // A repeated lookup can decode the mapped range again. A run-once
      // script without a range can take GetStencil's normal cache-miss path.
      if (script->mIsRunOnce ||
          (script->HasRange() && script->IsMemMapped())) {
        script->mStencil = nullptr;
      }
    }
  }"""
        if anchor+cleanup not in text:
            text = replace(text, anchor, anchor+cleanup)
        return text.encode()
    if name == NATIVE:
        anchor = '  int32_t prefKB = Preferences::GetInt(aPrefName, -1);'
        tuning = """
  // Elutorium: cap the adaptive nursery in the browser process only.
  if (XRE_GetProcessType() == GeckoProcessType_Default &&
      (JSGCParamKey)(uintptr_t)aClosure == JSGC_MAX_NURSERY_BYTES &&
      prefKB == 65536 && !Preferences::HasUserValue(aPrefName) &&
      !Preferences::HasUserValue("javascript.options.mem.nursery.min_kb")) {
    prefKB = 16384;
  }"""
        if anchor+tuning not in text:
            text = replace(text, anchor, anchor+tuning)
        data = text.encode()
    if MARKER in text:
        return data
    if name == GLUE:
        for module in ('BrowserUsageTelemetry','SearchSERPTelemetry','Interactions','PageDataService'):
            text = replace(text, f'    lazy.{module}.init();', MARKER if module == 'BrowserUsageTelemetry' else '')
        for task in ('Services.logins','BrowserGlue._maybeShowDefaultBrowserPrompt',
                     'AWToolbarButton.SetupButton','ASRouterNewTabHook.createInstance',
                     'WeaveService','DAPTelemetrySender.startup'):
            key = '        name: "' + task + '",'
            if text.count(key) != 1:
                raise ValueError('Unexpected startup task ' + task)
            start = text.rindex('      {\n', 0, text.index(key))
            end = text.index('\n      },',text.index(key)) + len('\n      },')
            if text[start:end].count('        name: "') != 1 or end-start > 1200:
                raise ValueError('Unexpected task boundaries')
            text = text[:start] + text[end:]
    elif name == WINDOW:
        for module in ('gSync','gBrowserThumbnails'):
            comment = '      // Initialize the Sync UI\n' if module == 'gSync' else ''
            text = replace(text, '    scheduleIdleTask(() => {\n'+comment+
                           f'      {module}.init();\n    }});', '    '+MARKER if comment else '')
            text = replace(text, module+'.uninit();', '// No matching startup task.')
    elif name == NATIVE:
        # Adjust only upstream defaults in the parent. Respect explicit overrides.
        start = text.index('static void SetMemoryPrefChangedCallbackInt(')
        end = text.index('static void SetMemoryPrefChangedCallbackBool(',start)
        point = '  int32_t pref = Preferences::GetInt(aPrefName, -1);'
        code = """
  // Elutorium parent memory v1
  if (XRE_GetProcessType() == GeckoProcessType_Default &&
      !Preferences::HasUserValue(aPrefName)) {
    const auto key = (JSGCParamKey)(uintptr_t)aClosure;
    if (key == JSGC_ALLOCATION_THRESHOLD && pref == 27) {
      pref = 20;
    } else if (key == JSGC_MALLOC_THRESHOLD_BASE && pref == 38) {
      pref = 28;
    } else if (key == JSGC_MIN_EMPTY_CHUNK_COUNT && pref == 1) {
      pref = 0;
    }
  }"""
        text = text[:start] + replace(text[start:end], point, point+code) + text[end:]
    else:
        raise ValueError(name)
    return text.encode()

V2 = '// Elutorium parent memory v2'

def transform(name, data):
    text = first_pass(name, data).decode()
    if V2 in text:
        return text.encode()
    if name == WINDOW:
        text = replace(text, '    gURLBar.initPlaceHolder();', '    '+V2)
        text = replace(text, '    gURLBar.delayedStartupInit();', '')
        for task in ('NewTabPagePreloading.maybeCreatePreloadedBrowser(window);',
                     'await gProfiles.init();'):
            text = replace(text, '    scheduleIdleTask(async () => {\n      '+task+'\n    });', '')
    elif name == GLUE:
        text = replace(text, """      function searchBackgroundChecks() {
        lazy.SearchService.runBackgroundChecks();
      },""", '      '+V2)
    elif name == NATIVE:
        # Keep the existing GC/CC sequencing. Extra cleanup is limited to the
        # main process when the foreground content page cache pref is off.
        anchor = 'void nsJSContext::EndCycleCollectionCallback('
        helper = """#if defined(MOZ_MEMORY)
// Elutorium parent memory v2
static bool ShouldReclaimBrowserPages() {
  if (StaticPrefs::
          dom_memory_foreground_content_processes_have_larger_page_cache()) {
    return true;
  }
  if (sShuttingDown || XRE_GetProcessType() != GeckoProcessType_Default) {
    return false;
  }
  MOZ_ASSERT(NS_IsMainThread());
  static TimeStamp sLastRequest;
  const TimeStamp now = TimeStamp::Now();
  if (!sLastRequest.IsNull() &&
      now - sLastRequest < TimeDuration::FromSeconds(30)) {
    return false;
  }
  sLastRequest = now;
  return true;
}
#endif

"""
        pref = 'dom_memory_foreground_content_processes_have_larger_page_cache()'
        text = replace(text, 'else if (\n      StaticPrefs::\n          '+pref+') {',
                       'else if (ShouldReclaimBrowserPages()) {')
        text = replace(text, 'if (freeDirty &&\n          StaticPrefs::\n              '+pref+') {',
                       'if (freeDirty && ShouldReclaimBrowserPages()) {')
        text = replace(text, anchor, helper+anchor)
        text = replace(text, '      pref = 20;\n    } else if (key == JSGC_MALLOC_THRESHOLD_BASE',
                       '''      pref = 20;
    } else if (key == JSGC_LOW_FREQUENCY_HEAP_GROWTH && pref == 150) {
      pref = 135;
    } else if (key == JSGC_MALLOC_THRESHOLD_BASE''')
    elif name == PRELOADER:
        # Cache entries are ordered by load time. Keep large stencils off
        # the main thread. The existing else branch enables on-demand decode.
        text = replace(text, '      if (script->mOriginalProcessTypes.contains(CurrentProcessType())) {',
                       """      // Elutorium parent memory v2
      constexpr size_t kEagerPrefix = 8 * 1024 * 1024;
      const bool deferSmall = XRE_IsParentProcess() && mChildCache &&
                              script->mOffset >= kEagerPrefix &&
                              script->mSize < MAX_MAINTHREAD_DECODE_SIZE;
      if (!deferSmall &&
          script->mOriginalProcessTypes.contains(CurrentProcessType())) {""")
    else:
        raise ValueError(name)
    return text.encode()


def apply(tree):
    if __package__:
        from . import compact
    else:
        import compact
    if (tree/'browser/config/version.txt').read_text().strip() != '153.9.0':
        raise ValueError('Expected Gecko 153.9.0')
    edits = {}
    for rel, change in [(compact.CONTENT,compact.media),(compact.SOURCE,compact.patch)]:
        path = tree/rel
        before = path.read_bytes()
        after = change(before)
        if after != before:
            edits[path] = after
    for key, rel in PATHS.items():
        path = tree/rel
        before = path.read_bytes()
        after = transform(key, before)
        if after != before:
            edits[path] = after
    for path, data in edits.items():
        path.write_bytes(data)

if __name__ == '__main__':
    apply(Path(sys.argv[1]))
