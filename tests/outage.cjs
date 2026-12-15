const {chromium}=require('playwright');
const {execFileSync}=require('node:child_process');const assert=require('node:assert/strict');
const {mkdtempSync,rmSync}=require('node:fs'),path=require('node:path');
const runtime=path.resolve(process.env.CT_HOME||".runtime");
const home=mkdtempSync(path.join(runtime,"outage-"));
require("node:fs").mkdirSync(".local",{recursive:true});
const env={...process.env,CT_HOME:home,CT_GRAPH_PORT:"17692",COMPOSE_PROJECT_NAME:"ct-outage-"+require("node:crypto").randomBytes(8).toString("hex")};
const run=(cmd,...args)=>execFileSync(cmd,args,{env,timeout:80000,stdio:"inherit"});
const compose=(...args)=>run("docker","compose","-p",env.COMPOSE_PROJECT_NAME,...args);
const python=path.join(runtime,"venv/bin/python");
(async()=>{
 let server,b;
 try{
  run(python,"-m","clausetrace.prepare","--token-only");
  const free=port=>new Promise((resolve,reject)=>{
    const tmp=require("node:net").createServer();
    tmp.on("error",reject);tmp.listen(port,"127.0.0.1",()=>tmp.close(resolve));
  });
  await free(8036);await free(17692);
  compose("up","-d");run(python,"-m","clausetrace.health");
  server=require("node:child_process").spawn(python,["-m","uvicorn","clausetrace.web:app","--port","8036","--host","127.0.0.1","--no-access-log"],{env,stdio:"inherit"});
  b=await chromium.launch({channel:"chrome"});
  const p=await b.newPage({viewport:{width:1240,height:830},reducedMotion:"reduce"});
  const base='http://127.0.0.1:8036/';
  for(let i=0;i<40;i++){
   if(server.exitCode!==null)throw Error("Isolated server did not start");
   try{const r=await fetch(base);if(r.status===200)break;}catch{}
   await p.waitForTimeout(500);
  }
  if(server.exitCode!==null)throw Error("Dedicated staging app could not bind port 8036");
  await p.goto(base+"?view=desk",{waitUntil:"networkidle"});await p.waitForSelector(".queue");
  await p.screenshot({path:".local/outage-up.png"});
  compose('stop','graph');
  const reply=p.waitForResponse(r=>r.url().endsWith("/api/change"),{timeout:20000});
  await p.click("[data-act=reset]");const response=await reply;console.log("Offline response",response.status());
  assert.equal(response.status(),503);
  await p.locator("h1",{hasText:"Review paused"}).waitFor();
  assert.equal(await p.locator(".queue").count(),0);
  await p.screenshot({path:".local/outage-locked.png"});
  compose("start","graph");
  run(python,"-m","clausetrace.health");
  await p.click("[data-act=reload]");await p.waitForSelector(".queue");
  await p.screenshot({path:".local/outage-recovered.png"});
  console.log("PASS · unavailable evidence withheld, queue restored after recovery");
 }finally{
  if(b)await b.close();
  if(server){server.kill("SIGTERM");await new Promise(r=>setTimeout(r,800))}
  compose("down","--volumes");
  rmSync(home,{recursive:true,force:true});
 }
})().catch(err=>{console.error(err);process.exitCode=1});
