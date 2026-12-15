// Long-running check on an isolated loopback instance. No simulated clocks.
const {chromium}=require("playwright");
const fs=require("node:fs"), assert=require("node:assert/strict");
const {performance}=require("node:perf_hooks");
const url=new URL(process.env.CT_SITE||"http://127.0.0.1:8046/");
if(url.hostname!=="127.0.0.1"||url.protocol!=="http:"||process.env.CT_LIFETIME!=="isolated")
  throw Error("Use a disposable local server and set CT_LIFETIME=isolated");
const dir=process.env.CT_PREVIEW||".local/lifetime";
fs.mkdirSync(dir,{recursive:true});
const start=performance.now();
const seconds=()=>(performance.now()-start)/1000;
const log=(event,details={})=>console.log(JSON.stringify({event,elapsed:Math.round(seconds()),...details}));
const until=async t=>new Promise(resolve=>setTimeout(resolve,Math.max(0,t-seconds())*1000));

async function review(browser,kind){
  const ctx=await browser.newContext({viewport:{width:1024,height:810},reducedMotion:"reduce"});
  const p=await ctx.newPage();
  p.setDefaultTimeout(20000);
  const errors=[];
  p.on("pageerror",e=>errors.push(e.message));
  await p.goto(url.href+"?view=desk",{waitUntil:"networkidle"});
  await p.click("[data-act=add]");
  await p.fill("#new [name=recipient]",kind+" Example");
  await p.fill("#new [name=file]","Fictional meeting list");
  await p.click("#new button[type=submit]");
  await p.locator("#trail").getByText(kind+" Example",{exact:true}).waitFor();
  await p.click("#read-brief");await p.click("#prepare-note");
  await p.locator(".counsel-paper").getByText("Saved revision 2",{exact:true}).waitFor();
  const reviewID=await p.evaluate(()=>data.generation);
  const headers={"X-ClauseTrace":"1","X-Review-ID":reviewID};
  const state=async()=>ctx.request.get(url.href+"api/status",{headers});
  const before=await state();
  assert.equal(before.status(),200);
  const began=seconds(), base=(await before.json()).seconds;
  assert(base>=880&&base<=900);
  log(kind+" started",{seconds:base});
  await p.screenshot({path:dir+"/"+kind+"-start.png"});
  if(kind==="Active"){
    // Deliberate UI activity at +10 min intervals. Do not extend through status.
    for(let minute=10;minute<=110;minute+=10){
      await until(began+minute*60);
      await p.keyboard.press("Escape");
      await p.click("#read-brief");await p.click("#prepare-note");
      await p.locator("dialog[open] .counsel-paper").getByText("Saved revision 2",{exact:true}).waitFor();
      const current=await state();assert.equal(current.status(),200);
      const left=(await current.json()).seconds;
      log("Active refreshed",{minute,seconds:left});
      if(minute===110)assert(left>540&&left<=600);
      else assert(left>=870&&left<=900);
    }
  }
  const limit=kind==="Active"?7200:900;
  await until(began+limit-45);
  assert.equal((await state()).status(),200);
  assert(await p.locator("dialog[open] .counsel-paper").isVisible());
  log(kind+" pre-expiry check passed");
  await until(began+limit+5);
  await p.getByText("Session ended",{exact:true}).waitFor();
  assert.equal(await p.locator(".counsel-paper,.request,#print-note-copy,[data-brief-row]").count(),0);
  assert.equal((await state()).status(),401);
  const reply=await ctx.request.post(url.href+"api/change",{headers,data:{version:2,action:"brief",evidence:{}}});
  assert.equal(reply.status(),401);
  assert.equal("brief" in await reply.json(),false);
  await p.screenshot({path:dir+"/"+kind+"-expired.png"});
  await p.click("[data-act=reload]");
  await p.locator(".request[data-id=A03]").waitFor();
  assert.equal(await p.locator(".request").count(),5);
  assert.equal(await p.locator("body").innerText().then(t=>t.includes(kind+" Example")),false);
  assert.equal((await state()).status(),401);
  await p.click("[data-act=end]");await p.click("[data-act=confirm-end]");
  await p.getByText("Session ended",{exact:true}).waitFor();
  assert.deepEqual(errors,[]);
  await ctx.close();
  log(kind+" expired, stale note refused, new session clean",{limit});
}
(async()=>{
  const b=await chromium.launch({channel:process.env.CT_BROWSER||"chrome"});
  try{
    const probes=await Promise.allSettled(["Idle","Active"].map(k=>review(b,k)));
    for(const result of probes)if(result.status==="rejected")throw result.reason;
    log("Both real-clock session checks complete");
  }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
