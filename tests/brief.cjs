const assert=require("node:assert/strict");
const {chromium}=require("playwright");
const fs=require("node:fs");
const site=process.env.CT_SITE||"http://127.0.0.1:8031/";
const out=process.env.CT_PREVIEW||".local/brief";
(async()=>{
 fs.mkdirSync(out,{recursive:true});
 const b=await chromium.launch({channel:"chrome"});
 try {
  for(const width of [1440,1024,820,768,390,320]){
   const page=await b.newPage({viewport:{width,height:width<500?844:900}});
   page.setDefaultTimeout(6000);
   const errors=[];
   page.on("pageerror",e=>errors.push(e.message));
   await page.goto(site+"?view=desk",{waitUntil:"networkidle"});
   const open=page.getByRole("button",{name:"Review brief",exact:true});
   const dialog=page.locator("dialog[open]");
   await open.waitFor();
   await page.getByText("4 open / 1 past",{exact:true}).waitFor();
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert(await page.locator(".queue .request").first().evaluate(el=>el.getBoundingClientRect().bottom<=innerHeight),"No complete request on first screen at "+width);
   await page.screenshot({path:out+"/review-"+width+".png"});
   await open.focus();await page.keyboard.press("Enter");
   await dialog.getByRole("heading",{name:"Review brief"}).waitFor();
   const text=await dialog.innerText();
   for(const phrase of ["3 of 4","Haven Capital","Riya Mehta","Oak Partners","Meridian Bank","Missing proof","Prior disclosure"]){
    assert(text.includes(phrase),phrase+" missing");
   }
   assert.equal(await dialog.locator("[data-brief-row]").count(),5);
   assert(await dialog.evaluate(e=>e.scrollWidth<=e.clientWidth));
   await dialog.evaluate(e=>Promise.all(e.getAnimations().map(a=>a.finished)));
   await page.screenshot({path:out+"/brief-"+width+".png"});
   await page.keyboard.press("Escape");
   assert(await open.evaluate(e=>document.activeElement===e));
   await open.click();
   await dialog.locator('[data-brief-row="H05"]').click();
   await page.locator('#trail').getByText("Haven Capital",{exact:true}).waitFor();
   assert.equal(await page.locator("dialog[open]").count(),0);
   assert(await page.locator("#trail").evaluate(e=>e.getBoundingClientRect().top<innerHeight));
   await page.click('[data-act=reset]');
   await page.getByText("Saved revision 1",{exact:true}).waitFor();
   await open.click();
   assert.match(await dialog.innerText(),/1 of 4/);
   await page.keyboard.press("Escape");
   await page.click('[data-act=end]');await page.click('[data-act=confirm-end]');
   await page.getByText("Session ended",{exact:true}).waitFor();
   assert.equal(await open.count(),0);
   assert.equal(await page.locator("[data-brief-row]").count(),0);
   assert.deepEqual(errors,[]);
   console.log("Verified",width);
   await page.close();
  }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
