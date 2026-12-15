// Optional layout and keyboard checks against three browser engines.
const assert=require("node:assert/strict"),fs=require("node:fs"),browserTypes=require("playwright");
const base=process.env.CT_SITE||"http://127.0.0.1:8031/";
if(new URL(base).hostname!=="127.0.0.1")throw Error("Run on a loopback instance only");
const out=process.env.CT_PREVIEW||".local/browser-engines";
fs.mkdirSync(out,{recursive:true});
async function check(b,kind,width){
 const page=await b.newPage({viewport:{width,height:width>=900?940:844},reducedMotion:"reduce",
    ...(kind==="webkit"&&width<500?{isMobile:true,hasTouch:true}:{})});
 page.setDefaultTimeout(15000);
 const errors=[];
 page.on("pageerror",err=>errors.push(err.message));
 const key=async k=>page.keyboard.press(k);
 const click=async sel=>page.locator(sel).click();
 const open=async sel=>{await page.locator(sel).focus();await key("Enter")};
 const room=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1&&
   ![...document.querySelectorAll("dialog[open],.queue,.desk,.counsel-paper")].some(n=>n.scrollWidth>n.clientWidth+1)));
 const shoot=async name=>page.screenshot({path:out+"/"+kind+"-"+width+"-"+name+".png"});
 await page.goto(base+"?view=desk",{waitUntil:"networkidle"});
 await page.waitForSelector("#read-brief");
 await page.evaluate(()=>document.fonts.ready);
 await room();
 await shoot("desk");
 await open("#read-brief");
 await page.waitForSelector("dialog[open] [data-brief-row=A03]");
 await key("Escape");await page.waitForSelector("dialog[open]",{state:"hidden"});
 assert(await page.evaluate(()=>document.activeElement.id==="read-brief"),"Escape should return focus to the launcher");
 await page.fill("#find-request","Haven");
 await key("Enter");
 await page.locator("#trail").getByText("Haven Capital",{exact:true}).waitFor();
 assert.equal((await page.locator(".request:visible").count()),1);
 await page.fill("#find-request","Riya");
 await key("Enter");
 await page.locator("#trail").getByText("Riya Mehta",{exact:true}).waitFor();
 await open("[data-proof=purpose]");
 await page.waitForSelector("#confirm-proof");await room();
 await open("#confirm-proof");await page.waitForSelector("#trail .tag.good");
 assert.equal(await page.locator(".request:visible").count(),5);
 await open("#read-brief");await open("#prepare-note");
 await page.waitForSelector("dialog[open] .counsel-paper");
 assert.equal(await page.locator("[data-matter]").count(),5);
 assert.equal(await page.locator(".counsel-paper .note-ref").count(),5);
 await room();await shoot("brief");
 await key("Escape");
 await page.waitForSelector("dialog[open]",{state:"hidden"});
 await click("[data-act=map]");await click(".map-stack [data-id=H05]");
 await page.locator("#trail").getByText("Haven Capital",{exact:true}).waitFor();
 await page.locator('#trail [data-key=filing]').first().click();
 await page.locator("dialog[open] blockquote.match").getByText("completed the sale of six",{exact:false}).waitFor();
 await room();
 await key("Escape");
 await click("[data-act=end]");await click("[data-act=confirm-end]");
 await page.getByText("Session ended",{exact:true}).waitFor();
 assert.equal(await page.locator(".counsel-paper,[data-brief-row],.request,#find-request").count(),0);
 assert.deepEqual(errors,[]);
 console.log(kind,width,"keyboard, scope, note, map, citation, end passed");
 await page.close();
}
(async()=>{
 for(const name of (process.env.CT_ENGINES||"webkit,firefox,chromium").split(",")){
   const browser=await browserTypes[name].launch(name==="chromium"?{channel:process.env.CT_BROWSER||"chrome"}:{});
   try{for(const w of [1280,390,320])await check(browser,name,w)}
   finally{await browser.close()}
 }
})().catch(e=>{console.error(e);process.exitCode=1});
