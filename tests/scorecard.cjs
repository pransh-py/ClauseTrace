// Test the staged study, including the honest empty state of a source-only checkout.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const {chromium}=require("playwright");
const site=process.env.CT_SITE||"http://127.0.0.1:8031/";
const out=process.env.CT_PREVIEW||".local";
const followup="benchmark/evidence/observed/test/summary.json";
const report=fs.existsSync(followup)?followup:"benchmark/official/summary.json";
const results=fs.existsSync(report)?JSON.parse(fs.readFileSync(report,"utf8")):null;
(async()=>{
  fs.mkdirSync(out,{recursive:true});
  const browser=await chromium.launch({channel:process.env.CT_BROWSER||"chrome"});
  try{
    for(const width of [1440,390,320]){
      const p=await browser.newPage({viewport:{width,height:920}});
      const errors=[];
      p.on("pageerror",err=>errors.push(err.message));
      p.on("request",req=>{if(!req.url().startsWith(site))errors.push("External request")});
      await p.goto(site+"assets/study/index.html",{waitUntil:"networkidle"});
      await p.getByRole("heading",{name:"ContractNLI",exact:true}).waitFor();
      assert.equal(await p.locator(".eyebrow").count(),0);
      assert.equal(await p.locator(".uploadStudy").count(),0);
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      assert.equal(await p.locator("script").count(),0);
      assert.equal(await p.locator("table").count(),results?1:0);
      if(results){
        const actual=await p.locator("tbody tr:first-child td").allTextContents();
        assert.deepEqual(actual,["dense","hybrid","graph"].map(a=>(results.arms[a].accuracy*100).toFixed(2)+"%"));
        assert.equal(await p.locator("tbody tr").count(),12);
        assert.equal(await p.locator(".paired section").count(),2);
        assert((await p.locator("details").textContent()).includes(results.manifest_sha256));
        if(report===followup){
          assert.match(await p.locator("main").innerText(),/Comparing graph with hybrid/);
          const previous=await p.request.get(site+"assets/study/original.html");
          assert.equal(previous.status(),200);
          const original=JSON.parse(fs.readFileSync("benchmark/official/summary.json","utf8"));
          const body=await previous.text();
          assert(body.includes(original.manifest_sha256)&&body.includes("make eval-original"));
        }
      }else{
        assert((await p.locator("main").innerText()).includes("No verified score"));
        assert.equal(await p.locator(".delta").count(),0);
      }
      await p.screenshot({path:out+"/study-"+width+".png",fullPage:true});
      assert.deepEqual(errors,[]);await p.close();
      console.log("Study",width,results?"published aggregates":"protocol only");
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
