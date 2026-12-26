// Runs in the same privileged closure as the navigation bar.
const control = action => window.fetch(rootURL+action,{
  credentials:"omit",cache:"no-store",redirect:"error",referrerPolicy:"no-referrer",
  headers:{"X-Elutorium-Warm":"1","X-Elutorium-Private":sessionEpoch},signal:AbortSignal.timeout(1800)
});
let suspended=false;
function visibility() {
  const hidden=suspended || document.hidden || window.windowState===window.STATE_MINIMIZED;
  if (quiet===hidden) return;
  quiet=hidden;
  if (quiet) {
    cancelTrim();
    void control("cool").catch(()=>{});
  } else scheduleTrim();
  window.dispatchEvent(new Event("el-quiet"));
}
const power=(_,topic,state)=>{
  suspended=topic==="sleep_notification" || (topic==="screen-state-changed" && state==="off");
  visibility();
};
for (const topic of ["sleep_notification","wake_notification","screen-state-changed"]) {
  Services.obs.addObserver(power,topic);
  window.addEventListener("unload",()=>Services.obs.removeObserver(power,topic),{once:true});
}
document.addEventListener("visibilitychange",visibility);
window.addEventListener("sizemodechange",visibility);
visibility();

function hold(node,action) {
  let timer,origin,used=false;
  function cancel(){clearTimeout(timer); origin=null;}
  node.addEventListener("pointerdown",e=>{
    if(e.button!==0 || !e.isPrimary) return;
    cancel();used=false;origin=[e.clientX,e.clientY];
    timer=setTimeout(()=>{used=true;action();},580);
  });
  node.addEventListener("pointermove",e=>{
    if(origin && Math.hypot(e.clientX-origin[0],e.clientY-origin[1])>9) cancel();
  });
  for(const name of ["pointerleave","pointerup","pointercancel"]) node.addEventListener(name,cancel);
  for(const name of ["click","contextmenu"]) node.addEventListener(name,e=>{
    if(used && (e.detail || name==="contextmenu")){
      e.preventDefault();e.stopImmediatePropagation();
    }
  },true);
}
hold(homeButton,()=>BrowserCommands.reloadSkipCache());

function installUndo(create,exit) {
  const stack=veil?privateUndo:[];
  gBrowser.tabContainer.addEventListener("TabClose",e=>{
    const tab=e.target;
    if(e.detail?.adoptedBy || window.closed) return;
    const url=tab.linkedBrowser?.currentURI?.spec;
    if(!url || url.length>8192 || !/^https?:\/\//i.test(url)) return;
    try {
      const uri=new URL(url);
      if(uri.username || uri.password) return;
    } catch {return;}
    stack.unshift(url);
    if(stack.length>5)stack.pop();
  });
  function undo(){
    if(!stack.length)return;
    exit();
    const item=stack[0];
    const tab=gBrowser.addTab(item,{
      triggeringPrincipal:Services.scriptSecurityManager.createNullPrincipal(
        {privateBrowsingId:veil?1:0}),inBackground:false
    });
    if(tab){stack.shift();gBrowser.selectedTab=tab;}
  }
  bar.addEventListener("el-undo",undo);
  hold(create,undo);
  window.addEventListener("unload",()=>{if(!veil)stack.length=0;},{once:true});
}

// Recognize horizontal touch movement only. Leave page interiors to Gecko.
function swipe(node,field) {
  let start;
  node.addEventListener("touchstart",e=>{
    start=null;
    if(!e.isTrusted || e.touches.length!==1 || e.defaultPrevented) return;
    const {clientX:x,clientY:y}=e.touches[0];
    const side=x<18?1:x>innerWidth-18?-1:0;
    if(field || side) start={x,y,side,time:performance.now()};
  },{passive:true,capture:true});
  node.addEventListener("touchcancel",()=>{start=null;},true);
  node.addEventListener("touchend",e=>{
    const s=start;start=null;
    if(!s || !e.isTrusted || e.touches.length || e.defaultPrevented ||
       performance.now()-s.time>700 || !e.changedTouches.length)return;
    const t=e.changedTouches[0], dx=t.clientX-s.x;
    if(Math.abs(dx)<55 || Math.abs(dx)<2*Math.abs(t.clientY-s.y))return;
    if(field){
      if(gBrowser.visibleTabs.length<2)return;
      input.blur();
      gBrowser.tabContainer.advanceSelectedTab(dx<0?1:-1,true);
    }else if(dx*s.side>0){
      if(s.side===1 && gBrowser.selectedBrowser.canGoBack)gBrowser.goBack();
      else if(s.side===-1 && gBrowser.selectedBrowser.canGoForward)gBrowser.goForward();
      else return;
    }else return;
    e.preventDefault();
  },{capture:true,passive:false});
}
swipe(input,true);
swipe(gBrowser.tabpanels || document.getElementById("browser"),false);

if(!veil) installHistory();
function installHistory(){
  const list=make("div");
  list.id="el-history";list.hidden=true;
  list.setAttribute("role","listbox");list.setAttribute("aria-label","Recent history");
  input.setAttribute("role","combobox");input.setAttribute("aria-controls",list.id);
  input.setAttribute("aria-autocomplete","list");input.setAttribute("aria-expanded","false");
  document.documentElement.append(list);
  let timer,generation=0,index=-1,rows=[];
  function clear(){
    clearTimeout(timer);generation++;index=-1;rows=[];
    list.hidden=true;list.replaceChildren();
    input.setAttribute("aria-expanded","false");input.removeAttribute("aria-activedescendant");
  }
  function visit(i){
    const dest=rows[i];clear();
    if(!dest)return;
    gBrowser.selectedBrowser.focus();
    openLinkIn(dest,"current",{triggeringPrincipal:Services.scriptSecurityManager.createNullPrincipal({})});
  }
  async function find(text,id){
    try{
      const {PlacesUtils}=ChromeUtils.importESModule("resource://gre/modules/PlacesUtils.sys.mjs");
      const db=await PlacesUtils.promiseDBConnection();
      if(id!==generation)return;
      const result=await db.executeCached(
        "SELECT url,title FROM moz_places WHERE last_visit_date IS NOT NULL AND hidden=0 ORDER BY last_visit_date DESC LIMIT 100");
      if(id!==generation || quiet || document.activeElement!==input)return;
      for(const row of result){
        const url=row.getResultByName("url"),title=row.getResultByName("title")||"";
        if(!/^https?:\/\//i.test(url) || url.startsWith(rootURL) ||
           !(url+" "+title).toLowerCase().includes(text))continue;
        const u=new URL(url);
        if(u.username || u.password)continue;
        const i=rows.push(url)-1,b=make("button");
        b.id="el-hit-"+i;b.tabIndex=-1;b.setAttribute("role","option");
        b.textContent=u.host+"  ·  "+(title||url);b.dir="ltr";
        b.addEventListener("mousedown",e=>e.preventDefault());
        b.addEventListener("click",()=>visit(i));list.append(b);
        if(rows.length===3)break;
      }
      if(rows.length){list.hidden=false;input.setAttribute("aria-expanded","true");}
    }catch{if(id===generation)clear();}
  }
  input.addEventListener("input",e=>{
    clear();
    const text=input.value.trim().toLowerCase();
    if(!e.isComposing && text.length>=2 && !text.startsWith("? ") && !quiet){
      const id=generation;
      timer=setTimeout(()=>find(text,id),160);
    }
  });
  input.addEventListener("keydown",e=>{
    if(e.isComposing || !rows.length)return;
    if(e.key==="Escape") clear();
    else if(e.key==="Enter" && index>=0)visit(index);
    else if(["ArrowDown","ArrowUp"].includes(e.key)){
      index=index<0?(e.key==="ArrowDown"?0:rows.length-1):
        (index+(e.key==="ArrowDown"?1:-1)+rows.length)%rows.length;
      Array.from(list.children).forEach((b,i)=>b.setAttribute("aria-selected",String(i===index)));
      input.setAttribute("aria-activedescendant",list.children[index].id);
    }else return;
    e.preventDefault();e.stopImmediatePropagation();
  },true);
  input.addEventListener("blur",clear);
  window.addEventListener("el-quiet",clear);
  gBrowser.tabContainer.addEventListener("TabSelect",clear);
}

// Observe Gecko's existing list. Never open files outside Gecko's checks.
const openedPulse=Date.now();
let requestedPulse=false;
bar.addEventListener("el-pulse-open",()=>{requestedPulse=true;startPulse();});
let pulseStarted=false;
function startPulse(){
  if(!pulseStarted && !window.closed){
    pulseStarted=true;
    installPulse().catch(console.error);
  }
}
async function installPulse(){
  const {Downloads}=ChromeUtils.importESModule("resource://gre/modules/Downloads.sys.mjs");
  const opened=openedPulse;
  const list=await Downloads.getList(veil?Downloads.PRIVATE:Downloads.PUBLIC);
  if(window.closed)return;
  const items=new Set(),waiting=new Set();
  let current,box,name,detail,fill,count,primary,secondary,hide,clock;
  let last=-Infinity,problem="";
  let latest;
  const checked=new WeakSet();
  const paused=d=>d.hasPartialData && (d.canceled || (d.error && !d.error.becauseBlocked));
  const finished=d=>d.succeeded || (d.error && !paused(d)) || (d.canceled && !d.hasPartialData);
  const bytes=n=>n<1024?n+" B":n>=1048576?(n/1048576).toFixed(1)+" MiB":Math.round(n/1024)+" KiB";
  function createBox(){
    box=make("section");box.id="el-pulse";
    box.toggleAttribute("data-veil",veil);
    box.setAttribute("aria-label","Downloads");
    function add(tag,action){
      const el=make(tag);
      if(action)el.addEventListener("click",action);
      box.append(el);return el;
    }
    count=add("button",()=>{
      const rows=Array.from(items);
      choose(rows[(rows.indexOf(current)+1)%rows.length]);
    });
    count.setAttribute("aria-label","Next download");
    name=add("b");name.setAttribute("role","status");
    detail=add("span");
    const rail=add("div");fill=make("div");rail.append(fill);
    rail.tabIndex=0;
    rail.setAttribute("role","button");
    rail.setAttribute("aria-label","Toggle compact download progress");
    rail.addEventListener("click",()=>box.toggleAttribute("data-mini"));
    rail.addEventListener("keydown",e=>{
      if(["Enter"," "].includes(e.key)){e.preventDefault();rail.click();}
    });
    primary=add("button",()=>act(false));
    secondary=add("button",()=>act(true));
    document.documentElement.append(box);
  }
  async function act(second){
    const d=current;
    if(!d || waiting.has(d))return;
    clearTimeout(hide);hide=0;
    problem="";
    try{
      if(d.succeeded){
        await (second?d.showContainingDirectory():d.launch());
      }else if(second){
        if(!d.error || paused(d)){
          waiting.add(d);
          await d.cancel();
          await d.removePartialData();
        }
        remove(d);
      }else if(paused(d)){
        checked.delete(d);d._elNoSpace=false;void d.start().catch(()=>queue());
      }else if(!d.stopped && d.tryToKeepPartialData){
        waiting.add(d);await d.cancel();
      }else if(d.error)remove(d);
    }catch{if(current===d)problem="Action unavailable";}
    finally{waiting.delete(d);queue();}
  }
  function choose(d){
    clearTimeout(hide);hide=0;current=d;problem="";queue();
  }
  function remove(d){
    items.delete(d);
    if(current===d)choose(items.values().next().value);
    else queue();
  }
  function queue(){
    if(!clock && !quiet && !window.closed)
      clock=setTimeout(draw,Math.max(0,last+500-performance.now()));
  }
  function draw(){
    clock=0;last=performance.now();
    const d=current;
    if(!d){box?.remove();box=null;return;}
    if(!box)createBox();
    count.textContent=items.size>1?Array.from(items).indexOf(d)+1+"/"+items.size:"↓";
    count.disabled=items.size<2;
    name.textContent=d.target.path.split("/").pop().replace(/[\u202A-\u202E\u2066-\u2069]/g,"");
    const pct=d.succeeded?100:d.hasProgress?d.progress:null;
    const left=d.speed>0 && d.totalBytes>d.currentBytes?Math.ceil((d.totalBytes-d.currentBytes)/d.speed):0;
    const eta=left>60?Math.ceil(left/60)+" min":left+" s";
    if(d.stopped)box.removeAttribute("data-mini");
    let active=0,rate=0;
    for(const item of items)if(!item.stopped){active++;rate+=item.speed||0;}
    detail.textContent=d._elNoSpace?"Not enough space":problem || (d.succeeded?"Saved · "+bytes(d.target.size ?? d.currentBytes):
      paused(d)?"Paused · "+bytes(d.currentBytes):
      d.error?(d.error.becauseBlocked?"Blocked":"Download failed"):
      active>1?active+" active · "+bytes(rate)+"/s total":
      (pct===null?bytes(d.currentBytes):pct+"%")+(d.speed?" · "+bytes(d.speed)+"/s":"")+(left?" · "+eta:""));
    fill.style.width=(pct??0)+"%";
    primary.hidden=(!!d.error && !paused(d)) || (!d.succeeded && !paused(d) && !d.tryToKeepPartialData);
    primary.textContent=d.succeeded?"Open":paused(d)?"Resume":"Pause";
    secondary.textContent=d.succeeded?"Folder":d.error && !paused(d)?"Dismiss":"Cancel";
    primary.disabled=secondary.disabled=waiting.has(d);
    if(finished(d) && !hide)hide=setTimeout(()=>remove(d),6000);
    if(!finished(d)){clearTimeout(hide);hide=0;}
  }
  function update(d){
    if(d.canceled && !d.hasPartialData && !d._elNoSpace && latest===d)latest=null;
    if((!d.canceled || d.hasPartialData || d._elNoSpace) &&
       (!latest || d.startTime>=latest.startTime))latest=d;
    if(!d.stopped && d.totalBytes>0 && d.target.path && !checked.has(d)){
      checked.add(d);
      try{
        const file=Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile);
        file.initWithPath(d.target.path);
        const free=file.parent.diskSpaceAvailable;
        if(free>=0 && free<d.totalBytes-d.currentBytes){
          d._elNoSpace=true;
          d.cancel().catch(console.error);
        }
      }catch{}
    }
    if(!d._elNoSpace && d.canceled && !d.hasPartialData && !waiting.has(d)){remove(d);return;}
    if(d.stopped && !paused(d) && (!items.has(d) && d.startTime?.getTime()<opened))return;
    if(!items.has(d)){
      if(!d._elNoSpace && finished(d) && !d.succeeded && !d.error)return;
      items.add(d);
      if(!current)choose(d);
    }
    queue();
  }
  const view={onDownloadAdded:update,onDownloadChanged:update,onDownloadRemoved(d){if(latest===d)latest=null;remove(d);}};
  await list.addView(view);
  if(window.closed){list.removeView(view);return;}
  function reveal(){
    requestedPulse=false;
    if(!latest)return;
    items.add(latest);choose(latest);
    box?.removeAttribute("data-mini");
  }
  bar.addEventListener("el-pulse-open",reveal);
  if(requestedPulse)reveal();
  window.addEventListener("el-quiet",()=>{
    if(quiet){clearTimeout(clock);clock=0;clearTimeout(hide);hide=0;}
    else if(current || box)queue();
  });
  window.addEventListener("unload",()=>{
    list.removeView(view);clearTimeout(clock);clearTimeout(hide);items.clear();
  },{once:true});
}
window.requestIdleCallback(startPulse,{timeout:600});
