// Run with node tests/guard.mjs. Model Gecko's missing checkbox value.
import assert from "node:assert/strict";
globalThis.JSWindowActorChild = class {};
const {ElutoriumGuardChild} = await import("../ui/ElutoriumGuardChild.sys.mjs");
const guard = new ElutoriumGuardChild();
function safe(...inputs) {
  guard.document = {readyState:"complete", querySelectorAll:()=>inputs.map(input=>({
    type:"checkbox", value:"on", defaultValue:"", checked:false, defaultChecked:false,
    id:"", className:"", name:"", form:null,
    matches:s=>s.split(",").includes("input") || (s==='[role="button"][aria-haspopup]' && input.popup),
    ...input
  }))};
  return guard.receiveMessage();
}
const menu = {id:"mobile-nav-toggle",checked:true};
assert.ok(safe({}, menu, {popup:true,checked:true}, {type:"radio"}));
assert.ok(safe({defaultChecked:true,checked:true}));
assert.ok(!safe({...menu,form:{}}));
assert.ok(!safe({...menu,name:"option"}));
assert.ok(!safe({checked:true}));
assert.ok(!safe({type:"radio",defaultChecked:true}));
assert.ok(!safe(menu,{type:"text",value:"draft"}));
assert.ok(!safe({type:"checkbox",defaultChecked:true}));
console.log("Hibernate guard checks passed");
