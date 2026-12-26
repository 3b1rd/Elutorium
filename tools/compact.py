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
            data = feather(entry.filename, old.read(entry))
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

def feather(name, data):
    marker = b'/* Elutorium Feather */'
    if name == 'chrome/toolkit/skin/classic/global/aboutNetError.css':
        if marker in data:
            return data
        return data + b"""
/* Elutorium Feather */
@media not (forced-colors: active) {
  body.el-feather {background:#131217;color:#ebe7f2;color-scheme:dark;padding:16px}
  body.el-feather .container {border-radius:24px;padding:clamp(14px,4vw,36px);
    background:#28262f;max-width:min(36rem,100%);box-sizing:border-box;overflow-wrap:anywhere}
  body.el-feather .title {background:url("chrome://branding/content/about-logo.svg")
    no-repeat left center / 38px 38px;padding-inline-start:50px;min-height:40px}
  body.el-feather .title-text {font-size:clamp(18px,4vw,26px)}
  body.el-feather button.primary {background:#cebdff;color:#342460;border-radius:32px}
}
"""
    if name == 'chrome/toolkit/content/global/aboutNetError.mjs':
        anchor = b'  document.body.classList.add("neterror");'
        insert = b"""  if (!gIsCertError && document.documentURI.startsWith("about:neterror?") &&
      ["netOffline","dnsNotFound","connectionFailure","netTimeout"].includes(gErrorCode)) {
    document.body.classList.add("el-feather");
  }
"""
    elif name == 'modules/DownloadCore.sys.mjs':
        anchor = b'              aSetProgressBytesFn(0, aRequest.contentLength);'
        insert = b"""              try {
                const free = new lazy.FileUtils.File(targetPath).parent.diskSpaceAvailable;
                if (free >= 0 && aRequest.contentLength > free) {
                  download._elNoSpace = true;
                  aRequest.cancel(Cr.NS_ERROR_FILE_NO_DEVICE_SPACE ?? Cr.NS_ERROR_FAILURE);
                  return;
                }
              } catch {}
"""
    else:
        return data
    if marker in data:
        return data
    if data.count(anchor) != 1:
        raise ValueError('Unexpected ESR layout in ' + name)
    return data.replace(anchor, marker+b'\n'+insert+anchor)
