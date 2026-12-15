// Whole-queue review on the maximum supported batch. Fictional requests only.
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const out=process.env.CT_PREVIEW||".local/batch";
const base=process.env.CT_SITE||"http://127.0.0.1:8031/";
if(new URL(base).hostname!=="127.0.0.1")throw Error("Only run against a local instance");
fs.mkdirSync(out,{recursive:true});

async function run(b,width){
 const ctx=await b.newContext({viewport:{width,height:width<420?844:960},reducedMotion:"reduce"});
 const p=await ctx.newPage(),errors=[];
 p.on("pageerror",e=>errors.push(e.message));
 p.setDefaultTimeout(10000);
 const req=ctx.request;
 const session=await req.post(base+"api/session",{headers:{"X-ClauseTrace":"1"},data:{}});
 assert.equal(session.status(),200);
 const start=await session.json();
 let version=start.version;
 const headers={"X-ClauseTrace":"1","X-Review-ID":start.generation};
 const call=(action,params)=>req.post(base+"api/change",{headers,data:{version,action,...params}});
 const seed="North & South Insurance / Example";
 for(let n=6;n<=24;n++){
   const entry={recipient:n<8?seed:("Example <X> & Co. "+n+"a".repeat(40)).slice(0,48),
     file:n<8?"Release schedule":("Exhibit "+n+"-"+"W".repeat(65)).slice(0,65),
     role:n<=8?"purchaser":n%2?"other":"lender",purpose:"unknown",
     date_on:n%2?"2014-07-02":"2014-07-03",history:n%5===0};
   const response=await call("add",{entry});
   assert.equal(response.status(),200);
   version=(await response.json()).version;
 }
 assert.equal(version,20);
 const overflow=await call("add",{entry:{recipient:"Over limit",file:"Fictional memo",role:"other",date_on:"2014-07-03"}});
 assert.equal(overflow.status(),422);
 await p.goto(base+"?view=desk",{waitUntil:"networkidle"});
 assert.equal(await p.locator(".queue .request").count(),24);
 await p.fill("#find-request","north schedule");
 assert.deepEqual(await p.locator(".request:visible").evaluateAll(nodes=>nodes.map(n=>n.dataset.id)),["A06","A07"]);
 await p.click(".request[data-id=A06]");
 await p.click("[data-proof=purpose]");
 await p.click("#confirm-proof");
 await p.locator("#trail .tag").getByText("Closing unverified",{exact:true}).waitFor();
 await p.click("[data-act=evidence][data-key=closing]");
 await p.waitForSelector(".request[data-id=A06] .tag.good");
 await p.waitForSelector(".request[data-id=A07] .tag.hold");
 await p.fill("#find-request","A07");
 await p.locator("#trail .tag").getByText("Before closing",{exact:true}).waitFor();
 await p.click("#read-brief");
 await p.click("#prepare-note");
 const sheet=p.locator("dialog[open] .counsel-paper");
 await sheet.waitFor();
 assert.equal(await sheet.locator("[data-matter]").count(),24);
 assert.equal(await sheet.locator("[data-group=history]").count(),4);
 assert.equal(await sheet.locator("[data-matter=A06][data-group=ready]").count(),1);
 assert.equal(await sheet.locator("[data-matter=A07][data-group=missing]").count(),1);
 assert(!await sheet.locator("x").count());
 assert((await sheet.innerText()).includes("<X>"));

 const full=await sheet.locator("[data-matter=A24]").innerText();
 assert(full.includes("W".repeat(48)));
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
       document.getElementById("modal").scrollWidth<=document.getElementById("modal").clientWidth+1));
 await sheet.locator("[data-matter=A24]").evaluate(el=>el.scrollIntoView({block:"center"}));
 await p.screenshot({path:out+"/large-queue-"+width+".png"});
 await p.evaluate(()=>window.print=()=>window.printAttempts=(window.printAttempts||0)+1);
 const print=async()=>{await p.click("#print-note");await p.waitForFunction(()=>!busy)};
 if(width===1440){
   await print();
   assert.equal(await p.evaluate(()=>window.printAttempts),1);
   const printed=p.locator("#print-note-copy");
   assert.equal(await printed.locator("[data-matter]").count(),24);
   const refs=await printed.locator(".printed-source").allTextContents();
   assert(refs.length>=4&&refs.every(v=>/SHA-256 [0-9a-f]{64}/.test(v)));
   await p.pdf({path:out+"/batch-note.pdf",format:"A4",preferCSSPageSize:true,printBackground:true});
   await p.evaluate(()=>window.dispatchEvent(new Event("afterprint")));
 }
 // Another API client saves a change without broadcasting in the browser.
 const changed=await call("apply",{evidence:{closing:true}});
 assert.equal(changed.status(),200);
 const issued=await p.evaluate(()=>window.printAttempts||0);
 await print();
 assert.equal(await p.evaluate(()=>window.printAttempts||0),issued);
 assert.equal(await p.locator("#print-note-copy").count(),0);
 assert.match(await p.locator("#dialog-error").textContent(),/another tab/i);
 await p.screenshot({path:out+"/stale-"+(process.env.CT_CAPTURE||"verified")+"-"+width+".png"});
 assert.equal(await sheet.count(),0);
 assert(await p.locator("#dialog-error").evaluate(e=>e.getBoundingClientRect().bottom<innerHeight));
 assert.equal(await p.locator("dialog[open] #print-note").count(),0);
 await p.click("#refresh-note");
 await p.getByText("Saved revision 21",{exact:true}).waitFor();
 assert.equal(await p.locator(".request[data-id=A06] .tag.good").count(),0);
 await p.click("[data-act=end]");await p.click("[data-act=confirm-end]");
 await p.getByText("Session ended",{exact:true}).waitFor();
 assert.equal(await p.locator(".counsel-paper").count(),0);
 assert.deepEqual(errors,[]);
 console.log(width,"24 requests, ambiguous name, scoped proof, escaped long labels and stale print refusal passed");
 await ctx.close();
}
(async()=>{
 const b=await chromium.launch({channel:process.env.CT_BROWSER||"chrome"});
 try{for(const w of [1440,390,320])await run(b,w)}
 finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
