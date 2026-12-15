// Run with a local Playwright installation and the public demo already serving.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const fs = require('node:fs');
const site = process.env.CT_SITE || 'http://127.0.0.1:8031/';
const url = site+"?view=desk";
const out = process.env.CT_PREVIEW || '.local';
fs.mkdirSync(out,{recursive:true});
const act = a=>'[data-act="'+a+'"]';
const waitForDesk = p=>p.locator('.queue').waitFor();
const snap = async(p,label)=>{await p.waitForTimeout(310);
   return p.screenshot({path:out+'/'+label+'.png',fullPage:!(await p.locator("dialog[open]").count())});
 };
async function race(b){
  const ctx=await b.newContext();
  const p=await ctx.newPage(), q=await ctx.newPage();
  await p.goto(url);await waitForDesk(p);
  await q.goto(url);await waitForDesk(q);
  let pending, signal;
  const captured=new Promise(r=>signal=r);
  const release=new Promise(r=>pending=r);
  await p.route('**/api/session',async route=>{
    if(route.request().method()!=='POST')return route.continue();
    const response=await route.fetch();
    signal();await release;
    await route.fulfill({response});
  });
  await q.click(act('apply'));await q.click(act('confirm-apply'));
  await captured;
  await q.click(act('end'));await q.click(act('confirm-end'));
  await p.getByText('Session ended',{exact:true}).waitFor();
  pending();await p.waitForTimeout(600);
  if(process.env.CT_RACE)await snap(p,process.env.CT_RACE);
  assert.equal(await p.locator('h1').innerText(),'Session ended');
  await ctx.close();console.log("Revocation during refresh stays locked");
}
async function journey(b,width){
 const ctx=await b.newContext({viewport:{width,height:width===390?844:920}});
 const p=await ctx.newPage(); const errors=[];
 p.setDefaultTimeout(13000);
 p.on("pageerror",e=>errors.push(e.message));
 p.on("console",m=>{if(m.type()==="error")errors.push(m.text().slice(0,130))});
 const click=async(a,selector="")=>p.locator(act(a)+selector).first().click();
 const expectText=async s=>p.getByText(s,{exact:false}).first().waitFor();
 const fits=async()=>assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 const close=async()=>p.keyboard.press("Escape");
 const file=async name=>{await fits();await snap(p,name+'-'+width)};
 try{
 await p.goto(url,{waitUntil:"networkidle"});await waitForDesk(p);await file("desk");
 assert(await p.locator('.request[data-id=A03] .prev').isVisible(),"Keep the saved assessment visible beside a changed preview");
 await click("why");await expectText("What changed for A03");await file("paths");await close();
 await click("matching");await click("match",'[data-key="guadalupe"]');await expectText("Excluded");
 await file("exclude");await click("match",'[data-key="filing"]');await expectText("Linked to the sale");await close();
 await click("compare");await expectText("Filing + Purpose");await file('options');
 await click("alternative",'[data-item="4"]');await expectText("+3 ready for counsel");
 await click('reset');await expectText('Saved revision 1');await click("evidence",'[data-key="closing"]');
 await expectText('+2 ready for counsel');
 await click('map');await expectText("4 linked");await file("map");
 await click("select",'[data-id="H05"]');await p.locator('#trail .tag.alert').getByText('Check consent',{exact:true}).waitFor();
 await p.locator('#trail '+act("cite")+'[data-key="filing"]').click();await p.locator("dialog blockquote.match").getByText("completed the sale of six",{exact:false}).waitFor();
 await p.locator("dialog summary").click();await file("source");
 assert.match(await p.locator("dialog a").getAttribute('href'),/^https:\/\/www\.sec\.gov\//);
 await close();await click('list');await click('apply');await click('confirm-apply');
 await expectText('Saved revision 2');await click('history');await expectText('Revision 1');await click('archive');await expectText('What changed for A01');await close();
 await click('scope');await p.check('input[name=purpose][value=A03]');await p.click('#scopes button');await expectText('+1 ready for counsel');
 await click("add");await p.fill('input[name=recipient]','A <co> & Partners');await p.fill('input[name=file]','Updated ledger');
 await p.selectOption("select[name=role]","lender");await p.selectOption("select[name=purpose]","evaluation");await p.click("#new button");
 await expectText("A <co> & Partners");await fits();
 assert.equal(await p.locator('co').count(),0);
 await p.click('nav [href="?view=sources"]');await expectText("Calpine filings");await file('sources');
 await p.click('nav [href="?view=notice"]');await expectText('No drafts yet');
 for(let i=0;i<2;i++){
  await p.check('#disclose [type=checkbox]');await p.click('#disclose button');
  await p.locator('#disclose input[type=checkbox]:not(:checked)').waitFor();await expectText("Drafts · 1");
 }
 await click("correction");await p.fill('#flag input[type=date]','2017-03-02');await p.click('#flag button');
 await expectText('Date disputed'); await file('notice');
 await p.click('nav [href="?view=check"]');await expectText("Check a claim");await click("sample");
 if(width>500 && !process.env.CT_SKIP_MODEL){
   await p.click('#claim button[type=submit]');
   await p.locator('#answer summary').waitFor({timeout:60000});
   await p.click('#answer summary');
   await p.locator('#answer').getByText('Qwen3 1.7B',{exact:false}).waitFor();
   console.log((await p.locator('#answer').innerText()).slice(0,280));await file("claim");
 }else await fits();
 const other=await ctx.newPage();await other.goto(url);await waitForDesk(other);await other.getByText('A <co> & Partners').first().waitFor();
 await click("end");await click("confirm-end");await expectText("Session ended");await other.locator('h1').filter({hasText:'Session ended'}).waitFor();
 await click('reload');await p.click('nav [href="?view=desk"]');await waitForDesk(p);
 assert.equal(await p.locator(".request").count(),5);assert.deepEqual(errors,[]);
 console.log(width+" review, comparison, identity, sources, history, notices, session reset OK");
 }catch(e){await snap(p,"browser-error");console.error(errors);throw e}
 finally{await ctx.close()}
}
(async()=>{
 const b=await chromium.launch({channel:process.env.CT_BROWSER||"chrome",headless:true});
 try{
  if(!process.env.CT_RACE)for(const w of [1440,390])await journey(b,w);
  await race(b);
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
