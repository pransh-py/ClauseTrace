// Exercise the full fixed public agreement without fetching or scoring any benchmark examples.
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const out=process.env.CT_PREVIEW||".local";
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const b=await chromium.launch({channel:process.env.CT_BROWSER||"chrome"});
 try{
  for(const width of [1440,390]){
   const p=await b.newPage({viewport:{width,height:905},reducedMotion:"reduce"});
   const errors=[];
   p.on("pageerror",e=>errors.push(e.message));
   p.setDefaultTimeout(18000);
   await p.goto((process.env.CT_SITE||"http://127.0.0.1:8031/")+"?view=check",{waitUntil:"networkidle"});
   await p.click('[data-act=corpus][data-key=commonpaper]');
   await p.locator("[data-act=sample]").nth(width===390?0:2).click();
   const wait=p.waitForResponse(r=>r.url().endsWith("/api/change")&&r.request().method()==="POST",{timeout:60000});
   await p.click("#claim button[type=submit]");
   const res=await wait, obj=await res.json();
   assert.equal(res.status(),200,obj.detail);const r=obj.result;
   assert.equal(r.corpus,"commonpaper");assert.equal(r.passages.length,30);
   const distinct=new Set(Object.values(r.contexts).map(v=>v.ids.join(',')));
   console.log(width,r.label,"different selections",distinct.size,"links",r.relations.length,"adds",r.added.length);
   await p.waitForSelector('.terms-path');
   const verdict={Entailment:"Supported",Contradiction:"Contradicted",NotMentioned:"Unresolved"};
   assert.equal(await p.locator('.checked-claim').innerText(),await p.locator('#claim textarea').inputValue());
   assert.doesNotMatch(await p.locator('#answer').innerText(),/same reading|readings disagree/i);
   assert.equal(await p.locator('.terms-path[open],.comparison[open]').count(),0);
   console.log("Answers",Object.entries(r.contexts).map(([k,c])=>[k,c.label,c.citation_ids,c.tokens]));
   assert.equal(await p.locator('[data-act=arm]').count(),3);
   await p.screenshot({path:out+"/terms-"+width+".png"});
   for(const key of ["dense","hybrid","graph"]){
     await p.click('[data-act=arm][data-key='+key+']');
     assert.equal(await p.locator('.terms-path .actionrow').count(),r.contexts[key].ids.length);
     const ctx=r.contexts[key];
     assert.equal(await p.locator('[aria-pressed=true][data-act=arm] span').innerText(),verdict[ctx.label]);
     const reading=p.locator('#answer > div[role=group]:not(.readings)');
     assert.equal(await reading.getAttribute("aria-label"),({dense:"Vector",hybrid:"Hybrid",graph:"Graph"})[key]+" · "+verdict[ctx.label]);
     assert.deepEqual(await reading.locator('blockquote').allTextContents(),ctx.citation_ids.map(i=>r.passages[i].text));
     await p.click('.comparison summary');
     await p.click('.terms-path summary');
     await p.locator('.terms-path .actionrow').first().waitFor();
     assert.deepEqual(ctx.path.map(p=>p.span),ctx.ids);
     assert(ctx.inference_ms>0&&ctx.retrieval_ms>0);
     assert(ctx.citation_ids.every(i=>ctx.ids.includes(i)));
     assert.equal(await p.locator(".terms-path .actionrow small").count(),ctx.ids.length);
     assert.equal(await p.locator("#answer .timings").innerText(),ctx.retrieval_ms.toFixed(1)+" ms search · "+ctx.inference_ms.toFixed(1)+" ms model");
     assert(r.contexts[key].tokens<=800);
     assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   }
   const anchor=width===390?"backup":"legally permitted";
   const target=r.review_cues.find(c=>r.passages[c.span].text.includes(anchor));
   assert(target, "Expected an independently surfaced qualification");
   assert.deepEqual(target.seen_by,["dense","hybrid","graph"].filter(k=>r.contexts[k].ids.includes(target.span)));
   const lead=p.locator(".cues > .cue");
   assert.equal(await lead.count(),1,"Most relevant cue must be visible before expanding the others");
   assert.equal(Number(await lead.getAttribute("data-span")),target.span);
   const cues=p.locator(".cues details");
   if(await cues.count())assert.equal(await cues.evaluate(e=>e.open),false);
   const item=lead;
   assert.equal(await item.locator("mark").textContent(),target.cue);
   assert.equal(await item.locator("p").textContent(),r.passages[target.span].text);
   assert.equal(await item.locator(".cue-label span").innerText(),(target.seen_by.includes("graph")?"In":"Outside")+" Graph input");
   if(target.via==="QUALIFIES")assert(r.relations.some(e=>e.kind==="QUALIFIES"&&e.src==="span:"+target.span&&e.dst==="span:"+target.anchor));
   await item.evaluate(el=>el.scrollIntoView({block:"center"}));
   await p.screenshot({path:out+"/qualifier-"+width+".png"});
   await item.locator("[data-act=term]").click();
   await p.waitForSelector("dialog[open] blockquote.match");
   assert.equal(await p.locator("dialog blockquote.match").textContent(),r.passages[target.span].text);
   assert((await p.locator("dialog .ref-link").getAttribute("href")).endsWith("#L"+r.passages[target.span].line));
   await p.click("dialog .reference summary");
   assert((await p.locator("dialog .reference").innerText()).includes(r.source_sha256));
   console.log("Qualifier",target.cue,"at",target.span+1,"via",target.via,"in",target.seen_by);
   await p.keyboard.press("Escape");
   const row=p.locator('.terms-path .actionrow').filter({hasText:"HydraDB"}).first();
   const source=await row.count()?row:p.locator('.terms-path .actionrow').first();
   await source.locator('[data-act=term]').click();
   await p.waitForSelector("dialog[open] blockquote.match");
   const link=await p.locator("dialog .ref-link").getAttribute("href");
   assert.match(link,/^https:\/\/github.com\/CommonPaper\/Mutual-NDA\/blob\/[a-f0-9]+\/Mutual-NDA.md#L[0-9]+$/);
   await p.screenshot({path:out+"/terms-source-"+width+".png"});
   assert(await p.evaluate(()=>document.querySelector("dialog").scrollWidth<=document.querySelector("dialog").clientWidth+1));
   await p.keyboard.press("Escape");
   await p.click('[data-act=corpus][data-key=calpine]');
   assert.equal(await p.locator(".terms-path").count(),0);
   await p.click('[data-act=end]');await p.click("[data-act=confirm-end]");await p.getByText("Session ended",{exact:true}).waitFor();
   assert.deepEqual(errors,[]);await p.close();
   console.log("Verified "+width+" px");
  }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
