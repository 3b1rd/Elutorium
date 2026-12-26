// Runs in the browser document, never in the visited page.
window.addEventListener("load", () => {
  const rootURL = Services.prefs.getStringPref("browser.startup.homepage");
  if (!/^http:\/\/127\.0\.0\.1:\d+\/$/.test(rootURL)) return;
  const veil = PrivateBrowsingUtils.isWindowPrivate(window);
  let privateUndo;
  let sessionEpoch="0";
  let quiet = false;
  const home = veil ? rootURL+"veil/" : rootURL;
  // Also cover direct navigation to a normal history URL inside a private window.
  if (veil) {
    const {enterVeil,leaveVeil} = ChromeUtils.importESModule(
      "resource:///modules/ElutoriumVeil.sys.mjs"
    );
    privateUndo=ChromeUtils.importESModule("resource:///modules/ElutoriumVeil.sys.mjs").privateUndo;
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
    const current = "1.2.0";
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
    shield.setAttribute("aria-description","Right-click for uBlock Origin settings");
    shield.addEventListener("contextmenu",async event=>{
      event.preventDefault();
      event.stopPropagation();
      if(!event.isTrusted || shield.disabled)return;
      try {
        const addon=await addons.getAddonByID(uboID);
        if(window.closed || shield.disabled)return;
        if(!addon?.isActive){
          Services.prompt.alert(window,"uBlock Origin",addon ?
            "Left-click the shield to enable uBlock Origin first." :
            "Left-click the shield to install uBlock Origin first.");
          return;
        }
        const policy=WebExtensionPolicy.getByID(uboID);
        if(!policy)throw Error("Extension is not ready");
        const root=policy.getURL("/");
        const url=addon.optionsURL || policy.getURL("/dashboard.html");
        if(!url.startsWith(root))throw Error("Unexpected options URL");
        const page=url.split(/[?#]/)[0];
        const existing=gBrowser.visibleTabs.find(tab=>!tab.closing &&
          tab.linkedBrowser?.currentURI?.spec.split(/[?#]/)[0]===page);
        if(existing)gBrowser.selectedTab=existing;
        else openTrustedLinkIn(url,"tab",{inBackground:false});
      } catch(error) {
        console.error("uBlock Origin settings",error);
        if(!window.closed)Services.prompt.alert(window,"uBlock Origin","Could not open settings. Try again.");
      }
    });
    function paintBlocker(addon, error=false) {
      const active = !!addon?.isActive;
      if(shield.getAttribute("aria-pressed")===String(active) && shield.hasAttribute("data-error")===error)return;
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
    window.requestIdleCallback(()=>{
      if(!window.closed && !shield.disabled)
        addons.getAddonByID(uboID).then(a=>paintBlocker(a),()=>paintBlocker(null,true));
    },{timeout:500});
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
  // Focus mode keeps identity visible on origin changes and security warnings.
  let focusOrigin=null, finder=null, field, count, findTimer;
  function origin(){
    const uri=gBrowser.currentURI;
    return ["https","http"].includes(uri.scheme)?uri.prePath:null;
  }
  function focusMode(on){
    const url=gBrowser.currentURI.spec;
    focusOrigin=on && (url.startsWith(home) || !identity.hasAttribute("data-warning"))?origin():null;
    bar.toggleAttribute("data-focus",!!focusOrigin);
    if(focusOrigin)gBrowser.selectedBrowser.focus();
  }
  function checkOrigin(){
    if(focusOrigin && (origin()!==focusOrigin || (identity.hasAttribute("data-warning") && !gBrowser.currentURI.spec.startsWith(home)) ||
        gBrowser.selectedBrowser.documentURI?.spec.startsWith("about:")))focusMode(false);
  }
  bar.addEventListener("dblclick",e=>{
    if(e.isTrusted && e.target===bar)focusMode(!focusOrigin);
  });
  const resultListener={
    onHighlightFinished(){},onCurrentSelection(){},
    onFindResult(){if(finder && field.value)finder.requestMatchesCount(field.value);},
    onMatchesCountResult(r){
      if(finder && r.searchString===field.value)
        count.textContent=r.current+"/"+(r.total<0?r.limit+"+":r.total);
    }
  };
  function closeFind(){
    if(!finder)return;
    clearTimeout(findTimer);
    const old=finder;finder=null;
    bar.removeAttribute("data-find");
    field.value=count.textContent="";
    old.removeResultListener(resultListener);
    try{old.removeSelection(false);}catch{}
  }
  function openFind(){
    bar.dispatchEvent(new Event("el-location"));
    if(!field){
      field=make("input");field.id="el-find";field.placeholder="Find in page";
      field.setAttribute("aria-label","Find in page");field.autocomplete="off";
      count=make("span");count.id="el-count";count.setAttribute("role","status");
      bar.append(field,count);
      field.addEventListener("input",()=>{
        clearTimeout(findTimer);count.textContent="";
        if(!field.value){finder?.removeSelection(false);return;}
        findTimer=setTimeout(()=>{findTimer=0;finder?.fastFind(field.value,false,false);},100);
      });
      field.addEventListener("keydown",e=>{
        if(e.isComposing)return;
        if(e.key==="Escape"){closeFind();gBrowser.selectedBrowser.focus();}
        else if(e.key==="Enter" && field.value){
          if(findTimer){clearTimeout(findTimer);findTimer=0;finder.fastFind(field.value,false,false);}
          else finder.findAgain(field.value,e.shiftKey,false,false);
        }else return;
        e.preventDefault();e.stopPropagation();
      });
      field.addEventListener("blur",closeFind);
    }
    finder=gBrowser.selectedBrowser.finder;
    finder.addResultListener(resultListener);
    bar.setAttribute("data-find","");
    field.focus();field.select();
  }
  bar.addEventListener("el-location",closeFind);
  bar.addEventListener("el-find",openFind);
  gBrowser.tabContainer.addEventListener("TabSelect",()=>{closeFind();focusMode(false);});
  window.addEventListener("keydown",e=>{
    if(!e.isTrusted || e.isComposing || !e.ctrlKey || e.altKey || e.metaKey)return;
    if(e.code==="KeyF" && !e.shiftKey)openFind();
    else if(e.code==="KeyM" && e.shiftKey){if(!e.repeat)focusMode(!focusOrigin);}
    else return;
    e.preventDefault();e.stopImmediatePropagation();
  },true);
  const menu = document.getElementById("contentAreaContextMenu");
  if (menu) {
    function cleanLink(raw){
      if(!/^https?:\/\//i.test(raw))return "";
      const [base,...fragment]=raw.split("#");
      const q=base.indexOf("?");
      if(q<0)return "";
      const parts=base.slice(q+1).split("&");
      const kept=parts.filter(pair=>!/^(utm_[a-z0-9_]+|fbclid|gclid|msclkid|dclid|mc_cid|mc_eid|yclid)$/i.test(pair.split("=")[0]));
      if(kept.length===parts.length)return "";
      return base.slice(0,q)+(kept.length?"?"+kept.join("&"):"")+(fragment.length?"#"+fragment.join("#"):"");
    }
    const clean=document.createXULElement("menuitem");
    clean.setAttribute("label","Copy clean link");
    clean.hidden=true;
    clean.addEventListener("command",()=>{
      const url=cleanLink(gContextMenu?.linkURL);
      if(url)Cc["@mozilla.org/widget/clipboardhelper;1"].getService(Ci.nsIClipboardHelper).copyString(url);
    });
    menu.insertBefore(clean,document.getElementById("context-copylink"));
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
      clean.hidden=!ctx?.onLink || !cleanLink(ctx.linkURL);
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
  let resultTimer=0, lastResultTrim=-Infinity;
  function resultCleanup(){
    clearTimeout(resultTimer);
    if(!gBrowser.currentURI.spec.startsWith(home+"?") || quiet)return;
    const url=gBrowser.currentURI.spec;
    async function check(second){
      if(!canTrim() || quiet || url!==gBrowser.currentURI.spec || performance.now()-lastResultTrim<60000)return;
      try{
        const running=await (await control("worker-status")).text();
        if(running==="1"){
          if(!second)resultTimer=setTimeout(()=>check(true),16000);
          return;
        }
        if(running!=="0" || !canTrim() || quiet || url!==gBrowser.currentURI.spec)return;
        lastResultTrim=performance.now();
        Services.obs.notifyObservers(null,"memory-pressure","heap-minimize");
      }catch{}
    }
    resultTimer=setTimeout(()=>check(false),veil?11500:6300);
  }
  function localPage() {
    const uri = gBrowser.currentURI.spec;
    return uri === home || uri.startsWith(home+"?q=");
  }
  function canTrim() {
    return !quiet && !bar.hasAttribute("data-find") && gBrowser.tabs.length === 1 && localPage() &&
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
    }, startupTrim ? 4000 : 6000);
  }
  function cancelTrim() {
    clearTimeout(trimTimer);clearTimeout(resultTimer);
    if (trimIdle) window.cancelIdleCallback(trimIdle);
  }
  window.addEventListener("keydown",cancelTrim,true);
  window.addEventListener("pointerdown",cancelTrim,true);
  window.addEventListener("unload",cancelTrim,{once:true});
  scheduleTrim();
  const listener = {onSecurityChange(){refresh();checkOrigin();},onLocationChange(){closeFind();refresh();checkOrigin();scheduleTrim();},onStateChange(browser,request,flags) {
    if(flags & Ci.nsIWebProgressListener.STATE_STOP && flags & Ci.nsIWebProgressListener.STATE_IS_WINDOW){refresh();checkOrigin();scheduleTrim();resultCleanup();}
  }};
  gBrowser.addProgressListener(listener);
  // Pulse slot
  // Elutorium reel slot
  window.addEventListener("unload",()=>gBrowser.removeProgressListener(listener),{once:true});
  refresh();
},{once:true});
