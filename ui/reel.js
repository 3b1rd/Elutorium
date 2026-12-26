// Installed once inside the browser window's navigation closure.
function installReel() {
  let candidate = null, startX = null, dragged = false, parking = false;
  const tabs = () => gBrowser.visibleTabs;
  const reel = button("reel", "Tabs", "", () => {
    candidate ? exit() : browse(0);
  });
  reel.replaceChildren();
  reel.setAttribute("aria-keyshortcuts", "Alt+T");
  const tool = (...args) => {
    const b = button(...args);
    b.className = "el-slot";
    return b;
  };
  tool("prev","Previous tab","M15 5l-7 7 7 7",()=>browse(-1));
  const pick = tool("pick","Switch to tab","",commit);
  pick.replaceChildren();
  pick.dir = "auto";
  pick.setAttribute("aria-live","polite");
  tool("next","Next tab","M9 5l7 7-7 7",()=>browse(1));
  const eclipse = tool("veil",veil ? "Close private window" : "New private window (Ctrl+Shift+P)",
    veil ? exitVeilPath : "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M8 4a9 9 0 0 1 0 16M2 17l20-10",event=>{
      exit();
      if (veil) BrowserCommands.tryToCloseWindow(event);
      else openVeil();
    });
  eclipse.disabled = !PrivateBrowsingUtils.enabled;
  const sleep = tool("sleep","Unload background tab","M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z",()=>park());
  const close = tool("close","Close highlighted tab","M6 6l12 12M6 18 18 6",event=>{
    if (!candidate || candidate.closing || !tabs().includes(candidate)) return;
    if (gBrowser.tabs.length === 1) BrowserCommands.tryToCloseWindow(event);
    else gBrowser.removeTab(candidate,{animate:false});
  });
  const create = tool("new","New tab (Ctrl+T)","M12 5v14M5 12h14",()=>{
    exit();
    gBrowser.selectedTab = gBrowser.addTrustedTab(home, {inBackground:false});
    gBrowser.selectedBrowser.focus();
  });
  installUndo(create,exit);
  // A single deadline per window. Do not keep closed tabs alive.
  const due = new WeakMap();
  let timer, closed = false;
  const age = 5 * 60 * 1000;
  let delay=age, sampled=-Infinity, checking=false, trim=0;
  async function budget() {
    if(checking || closed || quiet || performance.now()-sampled<14000) return;
    checking=true;
    sampled=performance.now();
    try {
      const seconds=Number(await (await control("budget")).text());
      if ([15,45,120,300].includes(seconds)) delay=Math.min(age,seconds*1000);
    } catch {} finally { checking=false; schedule(); }
  }
  function afterPark() {
    clearTimeout(trim);
    trim=setTimeout(()=>{
      if (!closed && !quiet && !parking && !gBrowser.selectedTab.hasAttribute("busy") &&
          performance.now()-lastTrim>60000) {
        lastTrim=performance.now();
        Services.obs.notifyObservers(null,"memory-pressure","heap-minimize");
      }
    },1800);
  }
  function available(t) {
    return t && t.isConnected && !t.selected && !t.closing && !t.pinned &&
      !["busy","pending","soundplaying","sharing","undiscardable","pictureinpicture","activemedia-blocked"]
        .some(a=>t.hasAttribute(a)) && t.linkedBrowser?.isRemoteBrowser &&
      /^https?:/.test(t.linkedBrowser.currentURI.spec) && !t.linkedBrowser.hasBeforeUnload;
  }
  async function park(t = candidate, automatic = false) {
    if (parking || !available(t)) return;
    parking = true;
    sleep.disabled = true;
    let timer;
    const deadline = new Promise((_,reject)=>{
      timer = setTimeout(()=>reject(new Error("Hibernate timed out")),3000);
    });
    const bounded = task => Promise.race([task,deadline]);
    try {
      const browser = t.linkedBrowser;
      const accessed = t.lastAccessed;
      const frame = browser.browsingContext;
      const global = frame.currentWindowGlobal;
      const {Downloads} = ChromeUtils.importESModule("resource://gre/modules/Downloads.sys.mjs");
      const summary = await bounded(Downloads.getSummary(veil ? Downloads.PRIVATE : Downloads.PUBLIC));
      if (!summary.allHaveStopped || !available(t)) return;
      const {registerGuard} = ChromeUtils.importESModule("resource:///modules/ElutoriumVeil.sys.mjs");
      registerGuard();
      const frames = () => frame.getAllBrowsingContextsInSubtree().map(c=>c.currentWindowGlobal);
      const before = frames();
      if (!global || !before.includes(global) || global.hasActivePeerConnections()) return;
      await bounded(gBrowser.prepareDiscardBrowser(t));
      const safe = await bounded(Promise.all(before.map(w=>w.getActor("ElutoriumGuard").sendQuery("CanSleep"))));
      if (closed || (automatic && quiet) || !safe.every(Boolean) || !summary.allHaveStopped || !available(t) ||
          accessed !== t.lastAccessed || browser !== t.linkedBrowser || frame !== browser.browsingContext ||
          (!automatic && candidate !== t) || global.hasActivePeerConnections()) return;
      const after = frames();
      if (before.length === after.length && after.every((w,i)=>w===before[i]) &&
          gBrowser.discardBrowser(t,false)) afterPark();
    } catch (error) {
      // Navigation or a disappearing frame must leave the tab awake.
      console.debug("Elutorium skipped hibernation",error);
    } finally {
      clearTimeout(timer);
      parking = false;
      if (!closed) show();
    }
  }
  function schedule() {
    clearTimeout(timer);
    if (closed || quiet) return;
    let next = Infinity;
    const now = performance.now();
    for (const t of tabs()) {
      if (t.selected || t.hasAttribute("pending") || t.closing || t.pinned) {
        due.delete(t);
        continue;
      }
      if (!due.has(t)) due.set(t,now);
      next = Math.min(next,due.get(t)+delay);
    }
    if (Number.isFinite(next)) {
      void budget();
      timer=setTimeout(()=>hibernate(false),Math.max(1,Math.min(15000,next-now)));
    }
  }
  async function hibernate(pressure) {
    if (quiet && !pressure) return;
    if (closed || parking) {
      if (!pressure && !closed) timer = setTimeout(schedule,1000);
      return;
    }
    const now = performance.now();
    let oldest;
    for (const t of tabs()) {
      if (!due.has(t) || (!pressure && due.get(t)+delay>now)) continue;
      if (!available(t)) { due.set(t,now); continue; }
      if (!oldest || due.get(t)<due.get(oldest)) oldest=t;
    }
    if (oldest) {
      due.set(oldest,now);
      await park(oldest,true);
    }
    schedule();
  }
  const pressure = (_,topic,reason)=>{
    if (reason==="low-memory" || reason==="low-memory-ongoing") hibernate(true);
  };
  window.addEventListener("el-quiet",schedule);
  Services.obs.addObserver(pressure,"memory-pressure");
  window.addEventListener("unload",()=>{
    closed=true;
    clearTimeout(trim);
    clearTimeout(timer);
    Services.obs.removeObserver(pressure,"memory-pressure");
  },{once:true});
  schedule();
  function show() {
    const list = tabs();
    if (candidate && !list.includes(candidate)) candidate = gBrowser.selectedTab;
    const t = candidate || gBrowser.selectedTab;
    const n = list.indexOf(t)+1;
    const dial = candidate ? "×" : (veil ? "P" + n : String(n).padStart(2,"0"));
    if (reel.textContent !== dial) reel.textContent = dial;
    const title = candidate ? "Exit tab reel" : (veil ? "Private tabs " : "Tabs ")+n+" / "+list.length;
    if (reel.getAttribute("aria-label") !== title) reel.setAttribute("aria-label",title);
    if (reel.getAttribute("aria-expanded") !== String(!!candidate)) reel.setAttribute("aria-expanded",String(!!candidate));
    bar.toggleAttribute("data-reel",!!candidate);
    if (!candidate) { if (pick.firstChild) pick.textContent = ""; return; }
    const label = n+"/"+list.length+"  "+(t.hasAttribute("pending") ? "☾ " : "")+(t.label || "…");
    pick.toggleAttribute("data-asleep",t.hasAttribute("pending"));
    if (pick.textContent !== label) {
      pick.textContent = label;
      pick.setAttribute("aria-label","Go · "+label);
    }
    const action = gBrowser.tabs.length === 1 ? "Close window (last tab)" : "Close highlighted tab";
    if (close.getAttribute("aria-label") !== action) close.setAttribute("aria-label",action);
    sleep.disabled = parking || !available(t);
  }
  function exit() {
    candidate = null;
    show();
    gBrowser.selectedBrowser.focus();
    refresh();
  }
  function commit() {
    if (candidate && tabs().includes(candidate)) gBrowser.selectedTab = candidate;
    exit();
  }
  function browse(step) {
    const list = tabs();
    if (!list.length) return;
    candidate = list[(list.indexOf(candidate || gBrowser.selectedTab)+step+list.length)%list.length];
    show();
    if (startX===null) pick.focus();
  }
  for (const b of [reel,pick]) {
    b.addEventListener("wheel", e=>{
      e.preventDefault();
      const delta = e.deltaY || e.deltaX;
      if (delta) browse(Math.sign(delta));
    },{passive:false});
    b.addEventListener("pointerdown",e=>{
      if (e.button!==0) return;
      dragged=false;
      startX=e.clientX;
      b.setPointerCapture(e.pointerId);
    });
    b.addEventListener("pointermove",e=>{
      if (startX===null || !b.hasPointerCapture(e.pointerId)) return;
      const dx=e.clientX-startX;
      if (Math.abs(dx)<32) return;
      startX=e.clientX;
      dragged=true;
      browse(-Math.sign(dx));
    });
    b.addEventListener("lostpointercapture",()=>{
      startX=null;
      if (dragged && candidate) pick.focus();
    });
    b.addEventListener("click",e=>{
      if (dragged && e.detail) {
        e.stopImmediatePropagation();
        dragged=false;
      }
    },true);
  }
  window.addEventListener("keydown",e=>{
    if (e.isComposing || e.ctrlKey || e.metaKey || e.shiftKey) return;
    if (e.altKey && e.code==="KeyT") candidate ? exit() : browse(0);
    else if (!candidate || e.altKey) return;
    else if (e.key==="Home") {candidate=tabs()[0];browse(0);}
    else if (e.key==="End") {candidate=tabs().at(-1);browse(0);}
    else if (e.key==="Delete" && !e.repeat) close.click();
    else if (e.code==="KeyS" && !e.repeat) sleep.click();
    else if (e.code==="KeyN" && !e.repeat) create.click();
    else if (e.code==="KeyP" && !e.repeat && !veil) eclipse.click();
    else if (e.key==="Escape") exit();
    else if (e.key==="ArrowLeft") browse(-1);
    else if (e.key==="ArrowRight") browse(1);
    else return;
    e.preventDefault();
    e.stopPropagation();
  },true);
  window.addEventListener("pointerdown",e=>{
    if (candidate && !bar.contains(e.target)) exit();
  },true);
  bar.addEventListener("el-location",()=>{ if (candidate) exit(); });
  const container = gBrowser.tabContainer;
  container.addEventListener("TabSelect",()=>{
    candidate=null;
    schedule();
    input.blur();
    show();
    refresh();
  });
  let queued = false;
  function updateTabs() {
    if (queued) return;
    queued=true;
    queueMicrotask(()=>{queued=false; if (!closed) {schedule();show();}});
  }
  for (const type of ["TabPinned","TabUnpinned","TabOpen","TabClose","TabMove","TabShow","TabHide"]) {
    container.addEventListener(type,updateTabs);
  }
  container.addEventListener("TabAttrModified",e=>{
    if (candidate && e.target===candidate) show();
    if (e.detail?.changed?.includes("pending")) updateTabs();
  });
  show();
}
installReel();
