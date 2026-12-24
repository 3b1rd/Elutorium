// Runs in the browser document, never in the visited page.
window.addEventListener("load", () => {
  const home = Services.prefs.getStringPref("browser.startup.homepage");
  if (!/^http:\/\/127\.0\.0\.1:\d+\/$/.test(home)) return;
  const make = tag => document.createElementNS("http://www.w3.org/1999/xhtml",tag);
  const bar = make("nav");
  bar.id = "el-nav";
  bar.setAttribute("aria-label","Navigation");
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
  button("home","Home (Alt+Home)","M3 10 12 3l9 7v10h-6v-7H9v7H3Z",()=>BrowserCommands.home());
  const input = make("input");
  input.id="el-address";
  input.placeholder="Search or enter address";
  input.setAttribute("aria-label","Search or enter address");
  input.setAttribute("autocomplete","off");
  input.setAttribute("enterkeyhint","go");
  input.spellcheck=false;
  bar.append(input);
  const reload = button("reload","Reload (Ctrl+R)","M20 10a8 8 0 1 0-1 7M20 4v6h-6",()=>BrowserCommands.reload());
  document.getElementById("navigator-toolbox").append(bar);
  function refresh() {
    const spec = gBrowser.currentURI.spec;
    back.disabled = !gBrowser.selectedBrowser.canGoBack;
    forward.disabled = !gBrowser.selectedBrowser.canGoForward;
    const local = spec === home || spec.startsWith(home+"?");
    input.placeholder = spec===home ? "Home" : "Search or enter address";
    if (document.activeElement!==input) {
      input.value = local ? new URL(spec).searchParams.get("q") || "" : spec;
      input.scrollLeft=0;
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
  const listener = {onLocationChange:refresh,onStateChange(browser,request,flags) {
    if(flags & Ci.nsIWebProgressListener.STATE_STOP) refresh();
  }};
  gBrowser.addProgressListener(listener);
  // Elutorium reel slot
  window.addEventListener("unload",()=>gBrowser.removeProgressListener(listener),{once:true});
  refresh();
},{once:true});
