// Record actual browser states from a clean public session. No fixture API or page replacement.
const {chromium}=require("playwright");
const fs=require("node:fs");
const dir=process.env.CT_FOOTAGE||".local/footage";
fs.mkdirSync(dir,{recursive:true});
(async()=>{
 const browser=await chromium.launch({channel:"chrome",headless:true});
 try {
 const p=await browser.newPage({viewport:{width:488,height:1120},deviceScaleFactor:2,reducedMotion:"reduce"});
 const click=async a=>p.locator('[data-act="'+a+'"]').first().click();
 const shot=async(name,selector)=>{
   const el=p.locator(selector);
   await el.waitFor();await p.mouse.move(0,0);await p.waitForTimeout(300);
   console.log(name,await el.boundingBox());
   await el.screenshot({path:dir+"/"+name+".png",animations:"disabled"});
 };
 await p.goto((process.env.CT_SITE||"http://127.0.0.1:8031/")+"?view=desk",{waitUntil:'networkidle'});
 await click("reset");await p.getByText("Saved revision 1").waitFor();await shot("before",".queue");
 await click("matching");await p.click('[data-act="match"][data-key="guadalupe"]');
 await p.getByText("Excluded",{exact:false}).waitFor();await shot("excluded","dialog");
 await p.keyboard.press('Escape');await p.click("[data-act=evidence][data-key=closing]");await p.getByText("+2 ready",{exact:false}).waitFor();
 await shot("closing",".chooser");await shot("after",".queue");await click("map");await shot("map",".queue");
 await p.click('#trail [data-act=cite][data-key=filing]');await shot("proof","dialog");await p.keyboard.press('Escape');
 await shot("riya","#trail");await p.click('[data-act=select][data-id=H05]');await shot("prior","#trail");
 await click('compare');await shot("compare","dialog");await p.click('[data-act=alternative][data-item="4"]');
 await p.getByText("+3 ready",{exact:false}).waitFor();await shot("three",".chooser");await shot("mapped",".queue");
 await click("end");await click("confirm-end");await p.getByText('Session ended',{exact:true}).waitFor();
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
