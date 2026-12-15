// Live loopback regression. Use public or synthetic inputs only.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const site=new URL(process.env.CT_SITE||'http://127.0.0.1:8047/');
assert(['127.0.0.1','localhost'].includes(site.hostname));
const file=(name,text)=>({name,mimeType:'text/plain',buffer:Buffer.from(text)});
const original=file('Review.txt','Confidentiality agreement effective January 1, 2025\n1. “Specialists” means auditors and consultants.\n2. The recipient may disclose reports to Specialists.\n3. Tax forecasts may be shown to the tax team.');
const change=file('New scope.txt','Amendment effective June 1, 2025\nSection 1 is replaced in its entirety with the following:\n1. “Specialists” means consultants only.');
(async()=>{
  const b=await chromium.launch({channel:'chrome',args:['--disable-gpu']});
  const errors=[];
  try{
    const p=await b.newPage({viewport:{width:390,height:844}});
    p.setDefaultTimeout(90000);
    p.on('pageerror',e=>errors.push(e.message));
    await p.goto(new URL('/agreements',site).href);
    await p.locator('#base').setInputFiles(original);
    await p.locator('#start').click();
    await p.locator('#reviewView').waitFor();
    await p.click('#dateButton');
    await p.locator('#cutoff').fill('2025-07-01');
    await p.locator('#period button').first().click();
    await p.locator('#dateButton:enabled').filter({hasText:'1 Jul 2025'}).waitFor();
    await p.selectOption('#mode','request');
    for(const [who,what,why,words] of [['Outside auditors','Supplier reports','Audit','recipient may disclose'],['Tax team','Tax forecasts','Filing','may be shown']]){
      await p.fill('#who',who);await p.fill('#what',what);await p.fill('#why',why);
      await p.locator('#grounds summary').click();
      await p.fill('#findGround',words);
      await p.locator('#options input').check();
      await p.locator('#ask button[type=submit]').click();
      await p.locator('#impact').getByText(what,{exact:true}).waitFor();
    }
    await p.locator('#more').setInputFiles(change);
    await p.locator('#date1:enabled').waitFor({state:'attached'});
    await p.click('#manage');
    await p.getByRole('button',{name:'Exclude New scope.txt'}).waitFor();
    await p.keyboard.press('Escape');
    const changed=p.locator('#impact .requestItem[data-status=changed]');
    assert.equal(await changed.count(),1);
    assert.match(await changed.innerText(),/Supplier reports/);
    assert.match(await changed.innerText(),/consultants only/);
    assert.match(await changed.locator('.path').innerText(),/C3[\s\S]*C2/);
    assert.match(await p.locator('#impact .requestItem[data-status=unchanged]').innerText(),/Tax forecasts/);
    for(const width of [320,390,768,1024,1440]){
      await p.setViewportSize({width,height:860});
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    }
    await p.click('#manage');
    await p.getByRole('button',{name:'Preview original only'}).click();
    await p.getByText('0 of 2 to recheck').waitFor();
    await p.click('#manage');
    await p.getByRole('button',{name:'Restore all amendments'}).click();
    await p.getByText('1 of 2 to recheck').waitFor();
    await p.click('#manage');
    await p.getByRole('button',{name:'Exclude New scope.txt'}).click();
    await p.getByText('0 of 2 to recheck').waitFor();
    await p.click('#manage');
    await p.getByRole('button',{name:'Restore New scope.txt'}).click();
    await p.getByText('1 of 2 to recheck').waitFor();
    await changed.getByRole('button',{name:'Remove request'}).click();
    await p.getByText('0 of 1 to recheck').waitFor();
    await p.locator('#end').click();
    await p.getByText('Review ended.',{exact:true}).waitFor();
    assert.equal(await p.locator('#impact').textContent(),'');
    assert.equal(await p.locator('#more').inputValue(),'');
    assert.equal(await p.locator('#who').inputValue(),'');
    assert.deepEqual(errors,[]);
    console.log('Passed upload, two independent requests, definition update, exclusion, restoration, removal, cleanup and five widths.');
  }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
