const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const site = process.env.CT_SITE || 'http://127.0.0.1:8047/';
const sample = (name,text) => ({name, mimeType:'text/plain',buffer:Buffer.from(text)});
const nda = sample('Original.txt','Confidentiality Agreement effective January 1, 2024\n1. Confidential Information means all nonpublic business information.\n2. The recipient must destroy all copies of the confidential information within thirty days of a written request.\n3. This agreement is governed by the laws of Oregon.');
const amendment = sample('Revision.txt','First Amendment effective May 1, 2025\nSection 2 is amended by replacing “thirty days” with “seven business days”.');
const question = 'How much time do we have to destroy copies after a written request?';

(async()=>{
  const browser=await chromium.launch({channel:'chrome'});
  const page=await browser.newPage({viewport:{width:1280,height:900},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',err=>errors.push(err.message));
  const panel=page.locator('#reading');
  async function ask(text,expected){
    await page.fill('#question',text);
    const response=page.waitForResponse(r=>r.url().endsWith('/api/agreements') && r.request().method()==='POST',{timeout:135000});
    await page.click('#ask button[type=submit]');
    const data=await (await response).json();
    assert.equal(data.reader?.method,'evidence-v2');
    assert.match(data.reader.checkpoint_sha256,/^[a-f0-9]{64}$/);
    await panel.locator('.directText').filter({hasText:expected}).waitFor();
    assert.equal(await panel.locator('.directText').textContent(),data.answer);
    return data;
  }
  try {
    await page.goto(site+'agreements');
    await page.locator('#base').setInputFiles(nda);
    await page.click('#start');
    await page.locator('#reviewView').waitFor();
    await ask(question,/thirty days/);
    await page.locator('#more').setInputFiles(amendment);
    await page.locator('#date1:enabled').waitFor({state:'attached'});
    assert.equal(await panel.locator('.directText').count(),0);
    const answer=await ask(question,/seven business days/);
    assert.deepEqual(answer.citations[0].sources.map(x=>x.file),[1,2,1]);
    assert.equal(await panel.locator('.boundLinks summary').count(),2);
    assert.equal(await page.locator('#timeline').isVisible(),false);
    assert(await page.locator('#backToChanges').isVisible());
    const amendmentLink=panel.locator('.boundLinks details').filter({hasText:'Revision.txt'});
    await amendmentLink.locator('summary').click();
    assert.match(await amendmentLink.innerText(),/seven business days/);
    await amendmentLink.getByRole('button',{name:'Open full passage'}).click();
    assert.match(await panel.innerText(),/Revision.txt/);
    await page.setViewportSize({width:320,height:800});
    const early=await ask('As of 2025-03-11, '+question,/thirty days/);
    assert.equal(early.as_of,'2025-03-11');
    assert.equal(await page.inputValue('#cutoff'),early.as_of);
    assert(!early.citations.some(r=>r.sources.some(p=>p.file!==1)));
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const miss=await ask('What is the maximum fee for consultants?',/couldn.t find/);
    assert.equal(miss.selection,'abstained');
    assert.equal(await panel.locator('.boundLinks').count(),0);
    const unclear = sample('Unnumbered.txt','Second Amendment effective June 1, 2025\nThe parties agree that the time to destroy copies after a written request is now four days.\nAll other terms remain in full force.');
    await page.locator('#more').setInputFiles(unclear);
    await page.locator('#timeline').getByText(/Unnumbered/).first().waitFor();
    const unresolved=await ask('As of 2025-10-15, '+question,/can.t confirm/);
    assert.equal(unresolved.selection,'needs_review');
    assert.equal(unresolved.selected,null);
    assert.equal(unresolved.citations.length,0);
    assert.match(await panel.locator('.boundText').first().innerText(),/four days/);
    assert.deepEqual(errors,[]);
    console.log('Upload, append, current and earlier answers, fragment sources and abstention passed.');
  } finally {
    if(await page.locator('#end').isVisible()){
      await page.click('#end');
      await page.locator('#picker').waitFor();
      assert.equal(await panel.locator('.directText').count(),0);
    }
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1});
