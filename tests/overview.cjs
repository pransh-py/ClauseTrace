// Follow the public example into the temporary review. Read the real linked sources.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const fs=require('node:fs');
const site=process.env.CT_SITE||'http://127.0.0.1:8031/';
const out=process.env.CT_PREVIEW||'.local';
const published=fs.existsSync('benchmark/official/summary.json');
(async()=>{
  fs.mkdirSync(out,{recursive:true});
  const browser=await chromium.launch({channel:process.env.CT_BROWSER||'chrome'});
  try{
    for(const width of [1440,1024,820,768,390,320]){
      const p=await browser.newPage({viewport:{width,height:width<500?844:900}});
      p.setDefaultTimeout(12000);
      const errors=[];
      p.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url())});
      p.on('pageerror',e=>errors.push(e.message));
      p.on('console',m=>{if(m.type()==='error')errors.push(m.text()+' '+m.location().url)});
      const fits=async()=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+width);
      const clean=async()=>{
        assert.equal(await p.locator('.eyebrow,.crumb,.hero__proof,.hero__lead,.close__word').count(),0);
        assert.doesNotMatch(await p.locator('body').innerText(),/Practice session|Release rehearsal|No files are shared|Evidence report|Source material|Notice lab|Try a statement|Selected source text/i);
        assert.equal(await p.evaluate(()=>document.createTreeWalker(document.body,NodeFilter.SHOW_COMMENT).nextNode()===null),true);
        await fits();
      };
      const overview=p.waitForResponse(r=>r.url()===site+'api/overview');
      await p.goto(site,{waitUntil:'networkidle'});
      const preview=await overview;
      assert.equal(preview.request().postData(),'{}','The HTTPS tunnel requires a nonempty overview body');
      assert.equal(preview.status(),200);
      assert.equal(await p.locator('#cases button').count(),5);
      assert.equal(await p.locator('#scores svg').count(),published?1:0);
      if(published){
        await p.locator('#benchmark summary').click();
        await p.locator('#scores rect').first().waitFor();
        assert.equal(await p.locator('#scores rect').count(),14);
        await p.locator('#benchmark summary').click();
        await p.evaluate(()=>scrollTo(0,0));
        assert.match(await p.locator('#scores svg').getAttribute('aria-label'),/Graph accuracy/);
      }
      assert.equal((await p.context().cookies()).filter(x=>x.name==='ct_session').length,0);
      await clean();
      assert(await p.locator('#cases button').first().evaluate(el=>el.getBoundingClientRect().bottom<innerHeight));
      await p.screenshot({path:out+'/overview-'+width+'.png',fullPage:true,animations:"disabled"});
      await p.locator('#timeline summary').click();
      assert.equal(await p.locator('#timeline time:visible').count(),3);
      await p.locator('[data-id=H05]').click();
      await p.getByText('Haven Capital',{exact:true}).last().waitFor();
      assert.match(await p.locator('#reading .review-chain a').first().getAttribute('href'),/^https:\/\/www\.sec\.gov\//);
      await p.locator('#reading .inspect').click();
      await p.locator('.queue').waitFor();
      assert.match(await p.locator('#trail h2').innerText(),/Haven Capital/);
      await p.locator('#trail .tag.alert').getByText('Check consent',{exact:true}).waitFor();
      await clean();
      await p.click('[data-act=select][data-id=A03]');
      await p.locator('#trail details summary').first().click();
      assert((await p.locator('#trail blockquote').first().textContent()).length>35);
      await p.click('[href="?view=sources"]');
      await p.click('[data-act=document][data-key=filing]');
      assert.match(await p.locator('.document a').getAttribute('href'),/^https:\/\/www\.sec\.gov\//);
      await clean();
      await p.screenshot({path:out+'/binder-'+width+'.png',fullPage:true,animations:"disabled"});
      await p.click('[href="?view=check"]');
      await p.getByRole('textbox',{name:'Statement'}).waitFor();
      assert.equal(await p.locator('#answer:visible').count(),0);
      await clean();
      await p.screenshot({path:out+'/check-'+width+'.png',fullPage:true,animations:"disabled"});
      await p.click('[href="?view=notice"]');await clean();
      await p.screenshot({path:out+'/notice-form-'+width+'.png',fullPage:true,animations:"disabled"});
      await p.click('[href="?view=desk"]');await clean();
      await p.click('[data-act=end]');await p.click('[data-act=confirm-end]');
      await p.getByText('Session ended',{exact:true}).waitFor();
      assert.deepEqual(errors,[]);
      await p.close();
      console.log(width,'overview to H05, inline quote, source reader, claim form and session OK');
    }
    const p=await browser.newPage();
    await p.route('**/api/overview',r=>r.fulfill({status:503,body:'{}'}));
    await p.goto(site);await p.getByText(/graph is unavailable/).waitFor();
    assert.equal(await p.locator('#cases button').count(),0);
    assert(await p.locator('#scores').count());
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
