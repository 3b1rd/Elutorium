// Runs in the browser document, never in the visited page.
window.addEventListener("load", () => {
  const rootURL = Services.prefs.getStringPref("browser.startup.homepage");
  if (!/^http:\/\/127\.0\.0\.1:\d+\/$/.test(rootURL)) return;
  const veil = PrivateBrowsingUtils.isWindowPrivate(window);
  let sessionEpoch="0";
  let quiet = false;
  const home = veil ? rootURL+"veil/" : rootURL;
  // Also cover direct navigation to a normal history URL inside a private window.
  if (veil) {
    const {enterVeil,leaveVeil} = ChromeUtils.importESModule(
      "resource:///modules/ElutoriumVeil.sys.mjs"
    );
    const epoch = enterVeil();
    sessionEpoch=epoch;
    window.addEventListener("unload",()=>leaveVeil(rootURL),{once:true});
    const tagPrivate = subject => {
      const http = subject.QueryInterface(Ci.nsIHttpChannel);
      if (http.URI.spec.startsWith(rootURL) &&
          http.loadInfo.originAttributes.privateBrowsingId > 0) {
        http.setRequestHeader("X-Elutorium-Private",epoch,false);
      }
    };
    Services.obs.addObserver(tagPrivate,"http-on-modify-request");
    window.addEventListener("unload",()=>Services.obs.removeObserver(tagPrivate,"http-on-modify-request"),{once:true});
  }
  function openVeil() {
    if (!PrivateBrowsingUtils.enabled) return;
    const args = Cc["@mozilla.org/supports-string;1"].createInstance(Ci.nsISupportsString);
    args.data = rootURL+"veil/";
    OpenBrowserWindow({private:true,args});
  }
  const make = tag => document.createElementNS("http://www.w3.org/1999/xhtml",tag);
  const bar = make("nav");
  bar.id = "el-nav";
  bar.toggleAttribute("data-veil",veil);
  bar.addEventListener("el-private",openVeil);
  bar.setAttribute("aria-label","Navigation");
  const exitVeilPath = "M17 5.3a8.5 8.5 0 1 0 0 13.4M10 12h12m-4-4 4 4-4 4";
  const button = (name,title,d,action) => {
    const b = make("button");
    b.id = "el-"+name;
    b.setAttribute("aria-label", title);
    const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 24 24");
    const path = document.createElementNS(svg.namespaceURI,"path");
    path.setAttribute("d",d);
    svg.append(path);
    b.append(svg);
    b.addEventListener("click",action);
    bar.append(b);
    return b;
  };
  const back = button("back","Back (Alt+←)","M20 12H4m7-7-7 7 7 7",()=>gBrowser.goBack());
  const forward = button("forward","Forward (Alt+→)","M4 12h16m-7-7 7 7-7 7",()=>gBrowser.goForward());
  const homeButton = button("home","Home (Alt+Home)","M3 10 12 3l9 7v10h-6v-7H9v7H3Z",()=>openTrustedLinkIn(home,"current"));
  if (!veil) {
    const current = "1.1.7";
    const pref = "elutorium.updates.";
    homeButton.setAttribute("aria-description","Right-click to check for updates");
    async function checkUpdates(manual) {
      const now = Math.floor(Date.now()/1000);
      if (!manual && (!Services.prefs.getBoolPref(pref+"enabled",false) ||
          now-Services.prefs.getIntPref(pref+"checked",0)<86400)) return;
      Services.prefs.setIntPref(pref+"checked",now);
      try {
        const response = await window.fetch("https://api.github.com/repos/3b1rd/Elutorium/releases/latest",
          {credentials:"omit",redirect:"error",referrerPolicy:"no-referrer",signal:AbortSignal.timeout(8000)});
        if (!response.ok) throw Error();
        const {tag_name:tag} = await response.json();
        if (!/^v?\d+\.\d+\.\d+$/.test(tag)) throw Error();
        if (Services.vc.compare(tag.replace(/^v/,""),current)>0) {
          if (window.confirm("Elutorium "+tag+" is available. Open the release page?"))
            openTrustedLinkIn("https://github.com/3b1rd/Elutorium/releases/latest","tab");
        } else if (manual) window.alert("Elutorium "+current+" is up to date.");
      } catch {
        if (manual) window.alert("Could not check for updates.");
      }
    }
    homeButton.addEventListener("contextmenu",event=>{
      event.preventDefault();
      const prompt = Services.prompt;
      const daily = {value:Services.prefs.getBoolPref(pref+"enabled",false)};
      if (!prompt.confirmCheck(window,"Elutorium "+current,"Check GitHub for updates now?",
          "Check daily when starting a normal window",daily)) return;
      Services.prefs.setBoolPref(pref+"enabled",daily.value);
      checkUpdates(true);
    });
    checkUpdates(false);
  }
  const identity = button("identity","Site permissions","",()=>BrowserCommands.pageInfo(null,"permTab"));
  function siteInfo(browser) {
    const uri = browser.currentURI;
    const flags = Ci.nsIWebProgressListener;
    const state = browser.securityUI?.state || 0;
    const secure = uri.scheme==="https" && (state & flags.STATE_IS_SECURE) &&
      !(state & (flags.STATE_IS_BROKEN | flags.STATE_LOADED_MIXED_ACTIVE_CONTENT |
        flags.STATE_LOADED_MIXED_DISPLAY_CONTENT | flags.STATE_CERT_USER_OVERRIDDEN));
    const label = secure ? "HTTPS" : uri.scheme==="http" ? "HTTP" : uri.scheme==="https" ? "TLS!" : "Info";
    const origin = ["http","https"].includes(uri.scheme) ? uri.scheme+"://"+uri.asciiHostPort : uri.scheme+":";
    const title = label+" · "+origin+" · Site permissions";
    if (identity.getAttribute("aria-label")===title) return;
    identity.textContent = label;
    identity.setAttribute("aria-label",title);
    identity.toggleAttribute("data-warning",label==="HTTP" || label==="TLS!");
  }
  const input = make("input");
  input.id="el-address";
  input.placeholder="Search or enter address";
  input.setAttribute("aria-label","Search or enter address");
  input.setAttribute("autocomplete","off");
  input.setAttribute("enterkeyhint","go");
  input.spellcheck=false;
  bar.append(input);
  const reload = button("reload","Reload (Ctrl+R)","M20 10a8 8 0 1 0-1 7M20 4v6h-6",()=>BrowserCommands.reload());
  if (veil) {
    button("end-veil","Close private window",exitVeilPath,event=>BrowserCommands.tryToCloseWindow(event));
  } else {
    // The profile's extension state is authoritative, including after updates.
    const uboID = "uBlock0@raymondhill.net";
    const {AddonManager: addons} = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
    const shield = button("ubo","uBlock Origin","M12 2 3 6v5q0 7 9 11 9-4 9-11V6Z",toggleBlocker);
    function paintBlocker(addon, error=false) {
      const active = !!addon?.isActive;
      shield.setAttribute("aria-pressed", String(active));
      shield.toggleAttribute("data-error",error);
      shield.setAttribute("aria-label", "uBlock Origin " + (error ? "unavailable, retry" : active ? "on" : "off"));
    }
    async function toggleBlocker() {
      if (shield.disabled) return;
      shield.disabled = true;
      shield.setAttribute("aria-busy","true");
      let addon;
      try {
        addon = await addons.getAddonByID(uboID);
        if (!addon) {
          const install = await addons.getInstallForURL(
            "https://addons.mozilla.org/firefox/downloads/latest/ublock-origin/latest.xpi",
            {telemetryInfo:{source:"other"}}
          );
          install.addListener({
            onDownloadEnded(task) {
              const a = task.addon;
              if (a?.id !== uboID || a.type !== "extension" || a.appDisabled ||
                  !(a.signedState >= addons.SIGNEDSTATE_SIGNED)) {
                task.cancel();
                return false;
              }
              return true;
            }
          });
          await install.install();
          addon = await addons.getAddonByID(uboID);
          if (!addon || addon.appDisabled) throw Error("Incompatible uBlock Origin");
          if (addon.userDisabled) await addon.enable();
        } else if (addon.isActive) {
          await addon.disable();
        } else {
          if (addon.appDisabled) throw Error("uBlock Origin unavailable");
          await addon.enable();
        }
        paintBlocker(addon);
      } catch (error) {
        paintBlocker(addon,true);
        console.error("uBlock Origin",error);
      } finally {
        shield.disabled = false;
        shield.removeAttribute("aria-busy");
      }
    }
    const updateBlocker = a => { if (a.id === uboID) paintBlocker(a); };
    const events = {onEnabled:updateBlocker, onDisabled:updateBlocker, onInstalled:updateBlocker,
      onUninstalled(a) { if (a.id === uboID) paintBlocker(null); }};
    addons.addAddonListener(events);
    window.addEventListener("unload",()=>addons.removeAddonListener(events),{once:true});
    addons.getAddonByID(uboID).then(a=>paintBlocker(a),()=>paintBlocker(null,true));
    // No query, URL or typed character leaves the browser during warmup.
    let warmAt = -Infinity, pendingWarm;
    function cancelWarm() { clearTimeout(pendingWarm); pendingWarm=0; }
    function deferWarm() {
      if (!pendingWarm && !quiet && performance.now()-warmAt >= 5000)
        pendingWarm=setTimeout(()=>{pendingWarm=0;if(!quiet) warm();},220);
    }
    input.addEventListener("blur",cancelWarm);
    window.addEventListener("el-quiet",()=>{cancelWarm();warmAt=-Infinity;});
    window.addEventListener("unload",cancelWarm,{once:true});
    function warm() {
      if (performance.now()-warmAt < 5000) return;
      warmAt = performance.now();
      window.fetch(rootURL+"warm",{headers:{"X-Elutorium-Warm":"1"},
        credentials:"omit",cache:"no-store",redirect:"error"}).catch(()=>{});
    }
    input.addEventListener("focus",deferWarm);
    input.addEventListener("input",deferWarm);
    window.addEventListener("keydown",event=>{
      if (event.isTrusted && !event.ctrlKey && !event.altKey && !event.metaKey &&
          event.key.length===1 && gBrowser.currentURI.spec===home &&
          document.activeElement===gBrowser.selectedBrowser) deferWarm();
    },true);
  }
  document.getElementById("navigator-toolbox").append(bar);
  // Suppress provider-specific commands and always use this window's search route.
  const menu = document.getElementById("contentAreaContextMenu");
  if (menu) {
    const item = document.createXULElement("menuitem");
    item.id = "el-search-selection";
    item.setAttribute("label", veil ? "Search in Veil" : "Search in Elutorium");
    item.hidden = true;
    menu.insertBefore(item,document.getElementById("context-searchselect"));
    function selection() {
      if (!gContextMenu?.isTextSelected || gContextMenu.onPassword) return "";
      // Bound work even when the whole document is selected.
      let text = "", space = false, size = 0;
      for (const ch of gContextMenu.selectedText) {
        if (/\s/u.test(ch)) { space = size > 0; continue; }
        if (space) {
          if (size+2 > 1000) break;
          text += " ";
          size++;
          space = false;
        }
        text += ch;
        if (++size === 1000) break;
      }
      return text;
    }
    menu.addEventListener("popupshowing",e=>{
      if (e.target!==menu) return;
      for (const id of ["context-searchselect","context-searchselect-private"]) {
        const original = document.getElementById(id);
        if (original) original.hidden = true;
      }
      const ctx = gContextMenu;
      // Only suppress commands. Gecko owns availability and disabled states.
      menu.toggleAttribute("el-edit",!!(ctx?.onEditable || ctx?.onTextInput));
      menu.toggleAttribute("el-copy",!!ctx?.isTextSelected && !ctx.onPassword);
      menu.toggleAttribute("el-link",!!(ctx?.onLink || ctx?.onPlainTextLink));
      menu.toggleAttribute("el-image",!!(ctx?.onImage || ctx?.onCanvas));
      menu.toggleAttribute("el-video",!!ctx?.onVideo);
      menu.toggleAttribute("el-audio",!!ctx?.onAudio);
      item.hidden = !ctx?.isTextSelected || ctx.onPassword || !/\S/u.test(ctx.selectedText);
    });
    item.addEventListener("command",()=>{
      const text = selection();
      if (text) openTrustedLinkIn(home+"?q="+encodeURIComponent(text)+"&search=1","tab");
    });
  }
  let lastSpec, displayText;
  function refresh() {
    const browser = gBrowser.selectedBrowser;
    siteInfo(browser);
    const spec = gBrowser.currentURI.spec;
    if (back.disabled === browser.canGoBack) back.disabled = !browser.canGoBack;
    if (forward.disabled === browser.canGoForward) forward.disabled = !browser.canGoForward;
    if (lastSpec !== spec) {
      lastSpec = spec;
      const placeholder = spec===home ? (veil ? "Private" : "Home") : "Search or enter address";
      if (input.placeholder !== placeholder) input.placeholder = placeholder;
      displayText = spec === home ? "" : spec.startsWith(home+"?") ?
        new URL(spec).searchParams.get("q") || "" : spec;
    }
    if (document.activeElement!==input && input.value !== displayText) {
      input.value = displayText;
      input.scrollLeft = 0;
    }
  }
  input.addEventListener("focus",()=>input.select());
  input.addEventListener("blur",refresh);
  input.addEventListener("keydown",event=>{
    if(event.isComposing) return;
    if(event.key==="Escape") {
      event.preventDefault();
      gBrowser.selectedBrowser.focus();
    }
    if(event.key!=="Enter") return;
    event.preventDefault();
    const text=input.value.trim();
    if(!text) return;
    gBrowser.selectedBrowser.focus();
    openTrustedLinkIn(home+"?q="+encodeURIComponent(text),"current");
  });
  // Only trim a lone local page after a quiet interval.
  let trimTimer = 0, trimIdle = 0;
  let lastTrim = -Infinity;
  let startupTrim = true;
  let sawResults = false;
  function localPage() {
    const uri = gBrowser.currentURI.spec;
    return uri === home || uri.startsWith(home+"?q=");
  }
  function canTrim() {
    return gBrowser.tabs.length === 1 && localPage() &&
      !gBrowser.selectedTab.hasAttribute("busy") && document.activeElement !== input &&
      !bar.hasAttribute("data-reel") && !window.closed;
  }
  function scheduleTrim() {
    cancelTrim();
    if (quiet || !localPage()) return;
    if (gBrowser.currentURI.spec !== home) sawResults = true;
    if (!startupTrim && (!sawResults || gBrowser.currentURI.spec !== home ||
        performance.now() - lastTrim < 90000)) return;
    trimTimer = setTimeout(() => {
      if (!canTrim()) return;
      trimIdle = window.requestIdleCallback(() => {
        trimIdle = 0;
        if (!canTrim() || performance.now() - lastTrim < 90000) return;
        if (startupTrim) {
          startupTrim = false;
          sawResults = false;
        } else {
          lastTrim = performance.now();
          sawResults = false;
        }
        Services.obs.notifyObservers(null,"memory-pressure","heap-minimize");
      });
    }, startupTrim ? 4000 : 16000);
  }
  function cancelTrim() {
    clearTimeout(trimTimer);
    if (trimIdle) window.cancelIdleCallback(trimIdle);
  }
  window.addEventListener("keydown",cancelTrim,true);
  window.addEventListener("pointerdown",cancelTrim,true);
  window.addEventListener("unload",cancelTrim,{once:true});
  scheduleTrim();
  const listener = {onSecurityChange:refresh,onLocationChange(){ refresh(); scheduleTrim(); },onStateChange(browser,request,flags) {
    if(flags & Ci.nsIWebProgressListener.STATE_STOP) refresh();
  }};
  gBrowser.addProgressListener(listener);
  // Pulse slot
  // Elutorium reel slot
  window.addEventListener("unload",()=>gBrowser.removeProgressListener(listener),{once:true});
  refresh();
},{once:true});
