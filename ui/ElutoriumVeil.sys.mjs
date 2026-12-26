// The module lives in Gecko's shared parent global. Never retain a window.
export const privateUndo=[];
let count = 0;
let epoch = 0;
export function enterVeil() {
  if (!count) epoch++;
  count++;
  return String(epoch);
}
export function leaveVeil(rootURL) {
  if (--count !== 0) return;
  privateUndo.length=0;
  void closeSession(rootURL,String(epoch));
}

async function closeSession(rootURL,id) {
  const {setTimeout} = ChromeUtils.importESModule("resource://gre/modules/Timer.sys.mjs");
  for (let attempt=0; attempt<22; attempt++) {
    if (attempt) await new Promise(resolve=>setTimeout(resolve,Math.min(4000,100*2**attempt)));
    try {
      const response = await fetch(rootURL+"veil-end",{
        headers:{"X-Elutorium-End":id}, signal:AbortSignal.timeout(3500),
        credentials:"omit",cache:"no-store",redirect:"error"
      });
      if (response.status===204) return;
    } catch {}
  }
  console.warn("Elutorium did not receive Veil shutdown acknowledgement");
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
