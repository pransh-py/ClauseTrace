// A real browser, a synthetic purchaser, same public evidence and the real API.
// Capture the exact fault before enforcing the UI and evidence invariants.
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const site=(process.env.CT_SITE||"http://127.0.0.1:8031/")+"?view=desk";
const out=process.env.CT_PREVIEW||".local/product",tag=process.env.CT_CAPTURE||"verified";
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const b=await chromium.launch({channel:"chrome"});
 try{
 const p=await b.newPage({viewport:{width:1060,height:845},reducedMotion:"reduce"});
 const errors=[];
 p.on("pageerror",e=>errors.push(e.message));
 p.setDefaultTimeout(9000);
 await p.goto(site,{waitUntil:"networkidle"});
 await p.click("[data-act=add]");
 await p.fill("[name=recipient]","Sample Capital");
 await p.fill("[name=file]","Forecast workbook");
 await p.fill("[name=date_on]","2014-07-02");
 await p.click("#new [type=submit]");
 await p.locator("#trail").getByText("Sample Capital",{exact:true}).waitFor();
 await p.click("[data-act=scope]");await p.check("#scopes [name=consent][value=A06]");
 await p.click("#scopes [type=submit]");
 await p.waitForSelector("[data-id=A06] .tag.good");
 await p.click("#read-brief");
 const response=p.waitForResponse(r=>r.url().endsWith("/api/change")&&r.request().postDataJSON().action==="brief");
 await p.click("#prepare-note");
 const note=(await (await response).json()).brief;
 const item=note.requests.find(r=>r.id==="A06");
 const entry=p.locator("dialog[open] [data-matter=A06]");
 await entry.waitFor();
 await entry.evaluate(el=>el.scrollIntoView({block:"center"}));
 await p.waitForTimeout(140);
 await p.screenshot({path:out+"/consent-"+tag+".png"});
 const words=await entry.innerText();
 console.log("2 July sample",words,"primary",item.steps.map(s=>s.title),"separate",item.alternative_steps?.map(s=>s.title));
 await p.keyboard.press("Escape");
 await p.click("[data-act=reset]");
 await p.getByText("Saved revision 2",{exact:true}).waitFor();
 await p.click("#trail [data-proof=purpose]");
 let resume,received;
 const ready=new Promise(r=>received=r),hold=new Promise(r=>resume=r);
 await p.route('**/api/change',async route=>{
   const payload=route.request().postDataJSON();
   if(payload.action!=="preview")return route.continue();
   const res=await route.fetch();received();await hold;await route.fulfill({response:res});
 });
 await p.click("#confirm-proof");await ready;
 await p.keyboard.press("Escape");
 await p.click('nav a[href="?view=sources"]');
 await p.waitForSelector(".binder-list");resume();
 await p.waitForLoadState("networkidle");await p.waitForTimeout(260);
 const overlay=await p.locator("#toast").innerText();
 console.log("After navigation",await p.title(),"toast",overlay);
 await p.screenshot({path:out+"/navigate-"+tag+".png"});
 await p.click("[data-act=end]");await p.click("[data-act=confirm-end]");
 await p.getByText("Session ended",{exact:true}).waitFor();
 assert.deepEqual(item.steps.map(s=>s.title),["Prior written consent"]);
 assert(item.alternative_steps.some(s=>s.title==="No closing record"));
 assert.match(words,/Separate representative check/);
 assert(!/Cannot read|undefined|null/.test(overlay));
 assert.deepEqual(errors,[]);
 console.log("Separate branches and late-preview navigation verified.");
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
