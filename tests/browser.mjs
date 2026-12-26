import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const reel = fs.readFileSync("ui/reel.js","utf8");
let expire, late, discarded=0;
const frame = {
  currentWindowGlobal:{
    hasActivePeerConnections:()=>false,
    getActor:()=>({sendQuery:()=>late ? true : new Promise(resolve=>late=resolve)})
  },
  getAllBrowsingContextsInSubtree:()=>[frame]
};
const env = {
  quiet:false,candidate:{linkedBrowser:{browsingContext:frame}},parking:false,closed:false,
  sleep:{},veil:false,available:()=>true,show(){},
  setTimeout(fn,ms){assert.equal(ms,3000);expire=fn;}, clearTimeout(){},
  ChromeUtils:{importESModule:()=>({
    Downloads:{getSummary:()=>({allHaveStopped:true})},registerGuard(){}
  })},
  gBrowser:{prepareDiscardBrowser(){},discardBrowser(){discarded++;}}
};
vm.runInNewContext(reel.slice(reel.indexOf("  async function park"),reel.indexOf("  function schedule")),env);
const first = env.park();
await new Promise(setImmediate);
expire();
await first;
assert.equal(env.parking,false);
late(true);
await env.park();
assert.equal(discarded,1);

const ids=[];
globalThis.ChromeUtils={importESModule:()=>({setTimeout:queueMicrotask})};
globalThis.fetch=async (_,options)=>{
  ids.push(options.headers["X-Elutorium-End"]);
  if (ids.length===1) throw Error("busy");
  return {status:ids.length===2 ? 503 : 204};
};
const veil=await import("../ui/ElutoriumVeil.sys.mjs");
veil.enterVeil();
veil.enterVeil();
veil.privateUndo.push("https://example.org");
veil.leaveVeil("/");
assert.equal(veil.privateUndo.length,1);
assert.equal(ids.length,0);
veil.leaveVeil("/");
assert.equal(veil.privateUndo.length,0);
veil.enterVeil();
await new Promise(setImmediate);
assert.deepEqual(ids,["1","1","1"]);

const nav=fs.readFileSync("ui/navigation.js","utf8");
let open;
const attrs=new Set();
const menu={
  insertBefore(){}, addEventListener(_,fn){open=fn;},
  toggleAttribute(key,on){if(on) attrs.add(key); else attrs.delete(key);}
};
const ctx={veil:false,document:{
  getElementById:id=>id==="contentAreaContextMenu" ? menu : null,
  createXULElement:()=>({setAttribute(){},addEventListener(){}})
}};
vm.runInNewContext(nav.slice(nav.indexOf("  const menu ="),nav.indexOf("  let lastSpec")),ctx);
for (const [target,expected] of [
  [{onLink:true},["el-link"]], [{onImage:true},["el-image"]],
  [{isTextSelected:true,selectedText:"hello"},["el-copy"]],
  [{onPassword:true,onTextInput:true,isTextSelected:true},["el-edit"]], [{},[]]
]) {
  ctx.gContextMenu=target;
  open({target:menu});
  assert.deepEqual([...attrs],expected);
}

for (const source of [nav,reel]) {
  assert.doesNotMatch(source,/\.title\s*=|setAttribute\(\s*["'](?:title|tooltip|tooltiptext)["']/);
}
const identity={
  setAttribute(name,value){this[name]=value;},
  getAttribute(name){return this[name];},
  toggleAttribute(){}
};
const site={identity,Ci:{nsIWebProgressListener:{STATE_IS_SECURE:1,STATE_IS_BROKEN:2,
  STATE_LOADED_MIXED_ACTIVE_CONTENT:4,STATE_LOADED_MIXED_DISPLAY_CONTENT:8,
  STATE_CERT_USER_OVERRIDDEN:16}}};
vm.runInNewContext(nav.slice(nav.indexOf("  function siteInfo"),nav.indexOf("  const input = make")),site);
for (const [scheme,state,label] of [["https",1,"HTTPS"],["http",1,"HTTP"],["https",0,"TLS!"],
  ["https",3,"TLS!"],["https",5,"TLS!"],["https",17,"TLS!"]]) {
  site.siteInfo({currentURI:{scheme,asciiHostPort:"example.org:8080"},securityUI:{state}});
  assert.equal(identity.textContent,label);
  assert.ok(identity["aria-label"].includes(scheme+"://example.org:8080"));
}

const selected = vm.runInNewContext("selection",ctx);
ctx.gContextMenu={isTextSelected:true,selectedText:"  Hello\n  世界   "};
assert.equal(selected(),"Hello 世界");
ctx.gContextMenu.selectedText="🌍".repeat(50000);
assert.equal(selected(),"🌍".repeat(1000));
ctx.gContextMenu.onPassword=true;
assert.equal(selected(),"");

const hooks={}, requests=[];
let fire;
let now=0;
const rootURL="http://127.0.0.1:8000/";
const browser={};
const events={addEventListener:(name,fn)=>hooks[name]=fn};
vm.runInNewContext(nav.slice(nav.indexOf("    let warmAt"),nav.indexOf('  }\n  document.getElementById("navigator-toolbox").append(bar)')),{
  quiet:false,setTimeout(fn,ms){assert.equal(ms,220);fire=fn;return 1;},
  clearTimeout(){fire=null;},input:events,window:{...events,fetch:async (url,options)=>requests.push([url,options])},
  performance:{now:()=>now},rootURL,home:rootURL,document:{activeElement:browser},
  gBrowser:{selectedBrowser:browser,currentURI:{spec:rootURL}}
});
assert.equal(requests.length,0);
hooks.focus();
assert.equal(requests.length,0);
hooks.blur();
assert.equal(fire,null);
hooks.focus();
hooks.input();
fire();
assert.equal(requests.length,1);
now=5100;
hooks.keydown({isTrusted:true,key:"é"});
fire();
assert.equal(requests.length,2);
for (const [url,opts] of requests) {
  assert.equal(url,rootURL+"warm");
  assert.equal(opts.headers["X-Elutorium-Warm"],"1");
  assert.equal(opts.body,undefined);
}

{
  const root="moz-extension://test/";
  let handler,opened,notice,addon;
  const tabs={visibleTabs:[]};
  const source=nav.slice(nav.indexOf('    shield.setAttribute("aria-description"'),nav.indexOf('    function paintBlocker'));
  vm.runInNewContext(source,{
    shield:{setAttribute(){},addEventListener(k,f){assert.equal(k,"contextmenu");handler=f;}},
    window:{},addons:{getAddonByID:async()=>addon},uboID:"test",gBrowser:tabs,
    WebExtensionPolicy:{getByID:()=>({getURL:p=>root+p.slice(1)})},
    Services:{prompt:{alert(w,t,s){notice=s;}}},
    openTrustedLinkIn(url,where){opened=[url,where];}
  });
  const click=()=>handler({isTrusted:true,preventDefault(){},stopPropagation(){}});
  await click();assert.match(notice,/install/);
  addon={isActive:false};await click();assert.match(notice,/enable/);
  addon={isActive:true,optionsURL:root+"dashboard.html"};
  await click();assert.deepEqual(opened,[addon.optionsURL,"tab"]);
  opened=null;
  tabs.visibleTabs.push({linkedBrowser:{currentURI:{spec:addon.optionsURL+"#settings.html"}}});
  await click();assert.equal(tabs.selectedTab,tabs.visibleTabs[0]);assert.equal(opened,null);
  addon.optionsURL="https://example.org/";
  await click();assert.equal(opened,null);assert.match(notice,/Could not/);
}

{
  const code=nav.slice(nav.indexOf("    function cleanLink"),nav.indexOf("    const clean=document"));
  const c={};
  vm.runInNewContext(code,c);
  assert.equal(c.cleanLink("https://example.org/a?utm_source=abc&x=3%20a&gclid=q#part"),"https://example.org/a?x=3%20a#part");
  assert.equal(c.cleanLink("https://example.org/?x=1"),"");
  assert.equal(c.cleanLink("mailto:x?utm_source=abc"),"");
}
