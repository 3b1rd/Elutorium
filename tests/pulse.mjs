import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const code=fs.readFileSync("ui/pulse.js","utf8");
const hooks={},saved=[],opened=[];
const env={
  bar:{addEventListener:(k,f)=>hooks[k]=f},
  window:{addEventListener:(k,f)=>hooks[k]=f},
  gBrowser:{tabContainer:{addEventListener:(k,f)=>hooks[k]=f},addTab:(url,opts)=>{
    opened.push(url);assert.equal(opts.triggeringPrincipal.privateBrowsingId,1);return {};
  }},
  Services:{scriptSecurityManager:{createNullPrincipal:x=>x}},URL,veil:true,privateUndo:[],
  hold:(_,fn)=>hooks.hold=fn
};
vm.runInNewContext(code.slice(code.indexOf("function installUndo"),code.indexOf("// Recognize")),env);
env.installUndo(null,()=>{});
for (const url of [...Array.from({length:6},(_,n)=>"https://example.org/"+n),
  "file:///tmp/one","javascript:void(0)","https://user@site.invalid/"]) {
  hooks.TabClose({target:{linkedBrowser:{currentURI:{spec:url}}}});
}
hooks.hold();
for(let i=0;i<6;i++)hooks["el-undo"]();
assert.deepEqual(opened,[5,4,3,2,1].map(n=>"https://example.org/"+n));
hooks.TabClose({target:{linkedBrowser:{currentURI:{spec:"https://site.invalid/"}}}});
hooks.unload();assert.equal(env.privateUndo.length,1);env.privateUndo.length=0;hooks.hold();assert.equal(opened.length,5);
const touch={addEventListener:(k,f)=>hooks[k]=f};
Object.assign(env,{performance:{now:()=>1},innerWidth:320});
Object.assign(env.gBrowser,{selectedBrowser:{canGoBack:true,canGoForward:true},
  goBack:()=>saved.push("back"),goForward:()=>saved.push("forward")});
vm.runInNewContext(code.slice(code.indexOf("function swipe"),code.indexOf("swipe(input,true)")),env);
env.swipe(touch,false);
for(const [x,y,dy] of [[4,100,2],[319,190,3],[130,220,1],[4,110,180]]){
  hooks.touchstart({isTrusted:true,touches:[{clientX:x,clientY:2}]});
  hooks.touchend({isTrusted:true,touches:[],changedTouches:[{clientX:y,clientY:dy}],preventDefault(){}});
}
assert.deepEqual(saved,["back","forward"]);
assert.match(code,/if\(!veil\) installHistory/);
assert.match(code,/veil\?Downloads.PRIVATE:Downloads.PUBLIC/);
console.log("Undo and touch checks passed");
