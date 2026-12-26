// Test the actual browser-chrome idle hook with a deterministic clock.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const code = fs.readFileSync("ui/navigation.js","utf8");
const hooks = code.slice(code.indexOf("  let trimTimer"),code.indexOf("  const listener ="));
let now=0, timer, idle, calls=0;
const events = {};
const home = "http://127.0.0.1:9000/";
const env = {
  home, quiet:false, document:{activeElement:null}, performance:{now:()=>now}, input:{value:""}, bar:{hasAttribute:()=>false},
  gBrowser:{tabs:[{}],currentURI:{spec:home},selectedTab:{hasAttribute:()=>false}},
  window:{
    addEventListener:(name,fn)=>events[name]=fn,
    requestIdleCallback:fn=>{idle=fn; return 1;},
    cancelIdleCallback:()=>idle=null
  },
  setTimeout:(fn,delay)=>{assert.equal(delay,calls ? 16000 : 4000);timer=fn;return 1;},
  clearTimeout:()=>timer=null,
  Services:{obs:{notifyObservers:(subject,topic,reason)=>{
    assert.deepEqual([subject,topic,reason],[null,"memory-pressure","heap-minimize"]);
    calls++;
  }}}
};
vm.runInNewContext(hooks,env);
events.keydown();
assert.ok(!timer);
env.scheduleTrim();
timer();
events.pointerdown();
assert.ok(!idle);
env.scheduleTrim();
timer();
env.gBrowser.tabs.push({});
idle();
assert.equal(calls,0);
env.gBrowser.tabs.pop();
env.scheduleTrim();
timer();
env.gBrowser.currentURI.spec="https://example.org/";
idle();
assert.equal(calls,0);
env.gBrowser.currentURI.spec=home+"?q=test";
env.scheduleTrim();
timer();
idle();
assert.equal(calls,1);
env.gBrowser.currentURI.spec=home;
env.scheduleTrim();
assert.ok(!timer);
env.gBrowser.currentURI.spec=home+"?q=second";
env.scheduleTrim();
assert.ok(!timer);
env.gBrowser.currentURI.spec=home;
env.scheduleTrim();
timer();
idle();
assert.equal(calls,2);
now=89999;
env.gBrowser.currentURI.spec=home+"?q=third";
env.scheduleTrim();
env.gBrowser.currentURI.spec=home;
env.scheduleTrim();
assert.ok(!timer);
now=90000;
env.scheduleTrim();
assert.ok(timer);
events.unload();
assert.ok(!timer);
