// Optional browser-chrome smoke test. Use a disposable window with a single
// fully loaded local tab, no modal dialogs, and no open form or playing media.
(async () => {
  const button = name => document.getElementById("el-"+name);
  const assert = (ok, msg) => { if (!ok) throw Error(msg); };
  const wait = async fn => {
    for (let i=0;i<80;i++) {
      if (fn()) return;
      await new Promise(resolve=>setTimeout(resolve,50));
    }
    throw Error("Reel test timed out");
  };
  assert(gBrowser.visibleTabs.length===1 && !gDialogBox.isOpen,"Expected one tab and no modal");
  const original=gBrowser.selectedTab;
  button("reel").click();
  assert(button("nav").scrollWidth<=window.innerWidth,"Toolbar overflow");
  button("new").click();
  await wait(()=>gBrowser.selectedTab!==original);
  const second=gBrowser.selectedTab;
  button("reel").click();
  button("prev").click();
  assert(button("pick").textContent.startsWith("1/2"),"Incorrect candidate");
  assert(gBrowser.selectedTab===second,"Preview activated another page");
  button("sleep").click();
  await wait(()=>original.hasAttribute("pending"));
  button("pick").click();
  await wait(()=>gBrowser.selectedTab===original && !original.hasAttribute("pending"));
  button("reel").click();
  button("next").click();
  assert(button("pick").textContent.startsWith("2/2"),"Incorrect close target");
  button("close").click();
  await wait(()=>gBrowser.visibleTabs.length===1);
  assert(gBrowser.selectedTab===original,"Unexpected remaining tab");
  if (button("nav").hasAttribute("data-reel")) button("reel").click();
  button("reel").click();
  assert(!button("close").disabled,"Last tab cannot be closed");
  const order = ["veil","sleep","close","new"].map(button);
  assert(order.slice(1).every((el,i)=>order[i].nextElementSibling===el),"Unexpected action order");
  button("reel").click();
  return "Reel OK";
})();
