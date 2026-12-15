// Hold a live HTTP response until after attempting to end the session in the same tab.
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const output=process.env.CT_PREVIEW||".local";
fs.mkdirSync(output,{recursive:true});
(async()=>{
 const b=await chromium.launch({channel:process.env.CT_BROWSER||"chrome"});
 try{
  const p=await b.newPage({viewport:{width:1320,height:820}});
  const issues=[];
  p.on("pageerror",err=>issues.push(err.message));
  await p.goto((process.env.CT_SITE||"http://127.0.0.1:8031/")+"?view=check",{waitUntil:"networkidle"});
  await p.click('[data-act=sample]');
  let signal,resume;
  const captured=new Promise(r=>signal=r),released=new Promise(r=>resume=r);
  await p.route("**/api/change",async route=>{
    if(route.request().postDataJSON()?.action!=="claim")return route.continue();
    const response=await route.fetch();
    assert.equal(response.status(),200);
    signal();await released;
    await route.fulfill({response}).catch(()=>{}); // The browser may already have aborted the fetch.
  });
  await p.click("#claim button[type=submit]");
  await Promise.race([captured,p.waitForTimeout(45000).then(()=>{throw Error("Claim timeout")})]);
  await p.click('[data-act=end]');
  const confirm=p.locator('[data-act=confirm-end]');
  try{
    await confirm.waitFor({state:"visible",timeout:1700});
    await confirm.click();
    await p.getByText("Session ended",{exact:true}).waitFor({timeout:8000});
  }finally{
    await p.screenshot({path:output+"/end-during-claim.png"});
    resume();
  }
  await p.waitForTimeout(500);
  assert.equal(await p.locator('h1').innerText(),"Session ended");
  assert.equal(await p.locator('#answer').count(),0);
  assert.deepEqual(issues,[]);
  console.log("End session is available in the same tab and a late claim cannot restore the review.");
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
