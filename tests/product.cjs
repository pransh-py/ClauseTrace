// One public practice matter from the queue through a dated counsel handoff.
const assert=require("node:assert/strict");
const {chromium}=require("playwright");
const fs=require("node:fs");
const out=process.env.CT_PREVIEW||".local/product";
const site=(process.env.CT_SITE||"http://127.0.0.1:8031/")+"?view=desk";
fs.mkdirSync(out,{recursive:true});

async function journey(b,width) {
  const ctx=await b.newContext({viewport:{width,height:width<500?844:940},reducedMotion:"reduce"});
  const p=await ctx.newPage(), errors=[], changes=[];
  p.setDefaultTimeout(8000);
  p.on("pageerror",e=>errors.push(e.message));
  p.on("request",r=>{if(r.url().endsWith("/api/change"))changes.push(r.postDataJSON().action)});
  const snap=async label=>p.screenshot({path:out+"/"+label+"-"+width+".png"});
  const search=p.locator("#find-request"),filter=p.locator("#filter-request");
  const visible=()=>p.locator(".request:visible").evaluateAll(es=>es.map(e=>e.dataset.id));
  const click=sel=>p.locator(sel).click();
  const close=()=>p.keyboard.press("Escape");
  const fits=async()=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
    [...document.querySelectorAll("dialog[open],.counsel-paper,.queue-tools")].every(e=>e.scrollWidth<=e.clientWidth+1)));
  const note=async()=>{await click("#read-brief");await click("#prepare-note");await p.locator("dialog[open] .counsel-paper").waitFor();await fits()};
  const revision=async n=>{
    await click("[data-act=apply]");await click("[data-act=confirm-apply]");
    await p.getByText("Saved revision "+n,{exact:true}).waitFor();
  };
  await p.goto(site,{waitUntil:"networkidle"});
  await search.fill("oAk");
  assert.deepEqual(await visible(),["A01","A02"]);
  await filter.selectOption("missing");
  assert.deepEqual(await visible(),[]);
  assert.equal(await p.locator("#trail [data-proof]:visible").count(),0);
  await click("#reset-filter");
  assert.equal((await visible()).length,5);
  await filter.selectOption("changed");
  assert.deepEqual(await visible(),["A01","A02","A03","H05"]);
  await filter.selectOption("ready");
  assert.deepEqual(await visible(),["A01","A02","A04"]);
  await search.fill("financing");
  assert.deepEqual(await visible(),["A04"]);
  await p.locator("#trail").getByText("Meridian Bank",{exact:true}).waitFor();
  await search.fill("");await filter.selectOption("missing");
  assert.deepEqual(await visible(),["A03"]);
  assert.deepEqual(changes,[],"local filters must not send search terms to the API");
  await fits();await p.locator(".queue").scrollIntoViewIfNeeded();await snap("blocked");
  await click(".request[data-id=A03]");
  await click("[data-proof=purpose]");
  await fits();await snap("scope");
  await close();assert.deepEqual(await visible(),["A03"]);
  await click("[data-proof=purpose]");await click("#confirm-proof");
  await p.locator("#trail .tag.good").waitFor();
  assert.equal((await visible()).length,5);
  assert.equal(changes.filter(x=>x==="preview").length,1);
  await note();await snap("counsel");
  const paper=p.locator("dialog[open] .counsel-paper");
  const excerpt=await paper.innerText();
  for(const phrase of ["4 of 4","H05","Riya Mehta","Haven Capital","Prior disclosure","Preview","Ex. 10.5","Closing Date"]){
    assert(excerpt.toLowerCase().includes(phrase.toLowerCase()),phrase);
  }
  assert.equal(await paper.locator("[data-matter]").count(),5);
  assert.equal(await paper.locator('[data-matter=H05][data-group=history]').count(),1);
  const refs=await paper.locator(".note-ref").evaluateAll(els=>els.map(e=>e.href));
  assert(refs.length>3&&refs.every(ref=>ref.startsWith("https://www.sec.gov/Archives/")));
  const printNote=async name=>{
    // Chromium's automation print function reads print CSS. Hold the print event
    // open so we can inspect exactly what would be passed to the local dialog.
    await p.evaluate(()=>{window.print=()=>window.printRequested=true});
    await click("#print-note");await p.waitForFunction(()=>window.printRequested);
    await p.emulateMedia({media:"print"});
    await p.locator("#print-note-copy").waitFor();
    assert.equal(await p.locator("#print-note-copy [data-matter]").count(),5);
    assert.equal(await p.locator("#main:visible").count(),0);
    const sources=p.locator("#print-note-copy .note-sources");
    // A forced break can strand the last short request on a nearly blank page.
    assert.equal(await sources.evaluate(el=>getComputedStyle(el).breakBefore),"auto");
    assert.equal(await sources.locator(".printed-source").count(),6);
    await p.pdf({path:out+"/"+name+".pdf",format:"A4",preferCSSPageSize:true,printBackground:true});
    await p.evaluate(()=>{window.printRequested=false;window.dispatchEvent(new Event("afterprint"))});
    assert.equal(await p.locator("#print-note-copy").count(),0);
    await p.emulateMedia({media:"screen"});
  };
  await close();await revision(2);
  if(width===1440){
    // Two files for the same buyer. Only the first has an alternative basis.
    await click('[data-act=evidence][data-key=closing]');
    await p.getByText("3 return to review",{exact:true}).waitFor();
    await click("[data-act=scope]");
    await p.check('#scopes [value=A01][name=consent]');
    await click("#scopes button[type=submit]");
    await p.getByText("2 return to review",{exact:true}).waitFor();
    await search.fill("Oak");assert.deepEqual(await visible(),["A01","A02"]);
    await note();
    const ids=group=>paper.locator('[data-group='+group+']').evaluateAll(es=>es.map(e=>e.dataset.matter));
    assert.deepEqual(await ids("ready"),["A01","A04"]);
    assert.deepEqual(await ids("missing"),["A02","A03"]);
    assert.deepEqual(await ids("history"),["H05"]);
    assert.match(await paper.locator("[data-matter=A01]").innerText(),/Basis changed/);
    assert(!/Prior written consent/.test(await paper.locator("[data-matter=A02]").innerText()));
    await printNote("withdrawn-note");
    await close();await search.fill("");await click("[data-act=reset]");
    await p.getByText("Saved revision 2",{exact:true}).waitFor();
  }
  await filter.selectOption("history");assert.deepEqual(await visible(),["H05"]);
  await click(".request[data-id=H05]");await click("[data-proof=consent]");
  await click("#confirm-proof");
  await p.locator("#trail .tag.alert").getByText("Review prior share",{exact:true}).waitFor();
  await click("[data-act=scope]");
  await p.check('#scopes [value=A01][name=consent]');await click("#scopes button[type=submit]");
  await p.locator(".summary").getByText("2 changed",{exact:true}).waitFor();
  await revision(3);
  await note();
  const a=paper.locator("[data-matter=A01]");
  assert.match(await a.innerText(),/basis changed/i);
  assert.match(await a.innerText(),/Prior written consent/i);
  assert.match(await paper.innerText(),/Saved revision 3/i);
  assert.equal(await paper.locator("[data-matter=H05][data-group=history]").count(),1);
  await snap("note-revision");
  if(width===1440)await printNote("review-note");
  await close();
  await click("[data-act=history]");
  await click('dialog [data-act=archive][data-id=A03][data-version="1"]');
  await click("dialog .pathpair section:last-child [data-act=cite][data-key=filing]");
  assert.match(await p.locator("dialog blockquote.match").innerText(),/completed the sale of six/);
  await close();
  await note();
  const q=await ctx.newPage();
  await q.goto(site,{waitUntil:"networkidle"});
  await q.click("[data-act=end]");await q.click("[data-act=confirm-end]");
  await p.getByText("Session ended",{exact:true}).waitFor();
  assert.equal(await p.locator(".counsel-paper,#find-request,#print-note-copy").count(),0);
  assert.equal(changes.includes("claim"),false);
  assert.deepEqual(errors,[]);
  console.log(width,"queue → exact scope → revision → note → old source → revoke passed");
  await ctx.close();
}

(async()=>{
 const b=await chromium.launch({channel:process.env.CT_BROWSER||"chrome"});
 try{for(const width of [1440,390,320])await journey(b,width)}
 finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
