"""Repack the staged Linux runtime and defer two browser-supplied helpers."""
import zipfile

BACKGROUND = 'chrome/toolkit/content/extensions/parent/ext-backgroundPage.js'
SOURCE = 'toolkit/components/extensions/parent/ext-backgroundPage.js'
MARK = '// Elutorium: defer bundled site helpers'
DEFER = '''    // Elutorium: defer bundled site helpers
    if (extension.isAppProvided &&
        ["webcompat@mozilla.org", "pictureinpicture@mozilla.org"].includes(extension.id)) {
      const home = Services.prefs.getStringPref("browser.startup.homepage", "");
      const wake = subject => {
        const channel = subject.QueryInterface(Ci.nsIHttpChannel);
        if (channel.loadInfo.externalContentPolicyType !== Ci.nsIContentPolicy.TYPE_DOCUMENT ||
            (home.startsWith("http://127.0.0.1:") && channel.URI.spec.startsWith(home))) {
          return;
        }
        this.stopWaiting();
        if (!extension.hasShutdown && !Services.startup.shuttingDown) {
          extension.emit("start-background-script");
        }
      };
      this.stopWaiting = () => {
        Services.obs.removeObserver(wake, "http-on-modify-request");
        this.stopWaiting = null;
      };
      Services.obs.addObserver(wake, "http-on-modify-request");
      return;
    }
'''

def patch(data):
    text = data.decode()
    if MARK in text:
        return data
    for anchor, new in [
        ('    this.backgroundBuilder.primeBackground();', '\n'+DEFER),
        ('  onShutdown(isAppShutdown) {\n    if (this.backgroundBuilder)', None)]:
        if text.count(anchor)!=1:
            raise ValueError('Unexpected background page module')
        text = text.replace(anchor,anchor+new if new else anchor.replace('    if (','    this.stopWaiting?.();\n    if ('))
    return text.encode()

def compress_core(path, archive):
    if path.is_symlink() or path.stat().st_nlink != 1:
        raise ValueError('Expected independent staged omni.ja')
    tmp = path.with_suffix('.compact')
    with archive(path) as old, zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as new:
        if BACKGROUND not in old.namelist():
            raise ValueError('Missing background module')
        for entry in old.infolist():
            data = old.read(entry)
            new.writestr(entry.filename,patch(data) if entry.filename==BACKGROUND else data)
    tmp.replace(path)

CONTENT = 'dom/ipc/ContentParent.cpp'
STARTUP = """  if (StaticPrefs::media_rdd_process_enabled()) {
    // Ensure the RDD process has been started.
    RDDProcessManager* rdd = RDDProcessManager::Get();
    rdd->LaunchRDDProcess();
  }"""
DEMAND = """  // Elutorium: let the remote decoder request its sandboxed process
  // through BackgroundParentImpl::RecvEnsureRDDProcessAndCreateBridge.
  // Leave decoder selection, codec probing and media sandbox policy intact."""

def media(data):
    text = data.decode()
    if DEMAND in text:
        return data
    if text.count(STARTUP)!=1:
        raise ValueError('Unexpected ContentParent RDD launch site')
    return text.replace(STARTUP, DEMAND).encode()
