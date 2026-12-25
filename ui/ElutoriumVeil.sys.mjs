// The module lives in Gecko's shared parent global. Never retain a window.
let count = 0;
let epoch = 0;
export function enterVeil() {
  if (!count) epoch++;
  count++;
  return String(epoch);
}
export function leaveVeil(rootURL) {
  if (--count !== 0) return;
  fetch(rootURL+"veil-end",{headers:{"X-Elutorium-End":String(epoch)},
    credentials:"omit",cache:"no-store",redirect:"error"}).catch(()=>{});
}

let registered = false;
export function registerGuard() {
  if (registered) return;
  ChromeUtils.registerWindowActor("ElutoriumGuard", {
    child:{esModuleURI:"resource:///modules/ElutoriumGuardChild.sys.mjs"},
    allFrames:true
  });
  registered = true;
}
