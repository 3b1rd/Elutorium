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
  const sleep = tool("sleep","Unload background tab","M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z",park);
  const close = tool("close","Close highlighted tab","M6 6l12 12M6 18 18 6",()=>{
    if (candidate && tabs().length>1) gBrowser.removeTab(candidate,{animate:false});
  });
  const eclipse = tool("veil",veil ? "Close private window" : "New private window (Ctrl+Shift+P)",
    "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M8 4a9 9 0 0 1 0 16M2 17l20-10",event=>{
      exit();
      if (veil) BrowserCommands.tryToCloseWindow(event);
      else openVeil();
    });
  eclipse.setAttribute("title",eclipse.getAttribute("aria-label"));
  eclipse.disabled = !PrivateBrowsingUtils.enabled;
  tool("new","New tab (Ctrl+T)","M12 5v14M5 12h14",()=>{
    exit();
    gBrowser.selectedTab = gBrowser.addTrustedTab(home, {inBackground:false});
    gBrowser.selectedBrowser.focus();
  });
  function available(t) {
    return t && t.isConnected && !t.selected && !t.closing && !t.pinned &&
      !["busy","pending","soundplaying","sharing","undiscardable","pictureinpicture"]
        .some(a=>t.hasAttribute(a));
  }
  async function park() {
    const t = candidate;
    if (parking || !available(t)) return;
    parking = true;
    sleep.disabled = true;
    try {
      await gBrowser.prepareDiscardBrowser(t);
      if (available(t) && candidate===t) gBrowser.discardBrowser(t,false);
    } finally {
      parking = false;
      show();
    }
  }
  function show() {
    const list = tabs();
    if (candidate && !list.includes(candidate)) candidate = gBrowser.selectedTab;
    const t = candidate || gBrowser.selectedTab;
    const n = list.indexOf(t)+1;
    reel.textContent = candidate ? "×" : (veil ? "P" + n : String(n).padStart(2,"0"));
    reel.setAttribute("aria-label", candidate ? "Exit tab reel" : (veil ? "Private tabs " : "Tabs ")+n+" / "+list.length);
    reel.setAttribute("aria-expanded",String(!!candidate));
    bar.toggleAttribute("data-reel",!!candidate);
    if (!candidate) { pick.textContent = ""; return; }
    const label = n+"/"+list.length+"  "+(t.hasAttribute("pending") ? "☾ " : "")+(t.label || "…");
    pick.textContent = label;
    pick.setAttribute("aria-label","Go · "+label);
    close.disabled = list.length<=1;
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
    input.blur();
    show();
    refresh();
  });
  for (const type of ["TabOpen","TabClose","TabMove","TabShow","TabHide"]) {
    container.addEventListener(type,()=>queueMicrotask(show));
  }
  container.addEventListener("TabAttrModified",e=>{
    if (candidate && e.target===candidate) show();
  });
  show();
}
installReel();
