const fs=require('node:fs');
const path=require('node:path');
const {pathToFileURL}=require("node:url");
const {chromium}=require('playwright');
const dir=process.env.CT_PREVIEW||".local";
const official=process.argv[2];
const out="output/video";
const images={};
const scenes=[];
const add=(title,content,side,cue)=>scenes.push({title,...content,side,cue});
const screen=(name,top=0,height=0)=>{
 images[name]="data:image/png;base64,"+fs.readFileSync(path.join(dir,name+"-1440.png")).toString('base64');
 return {image:name,top,height};
};
const excerpt=(file,first,last)=>({file,lines:fs.readFileSync(file,"utf8").split("\n").slice(first-1,last).map((s,i)=>(i+first)+"   "+s)});
add("Who can see the next deal file?",screen("desk",201,820),["The buyer","M&A practice leads","","The user","Deal coordinators"],
 "A deal coordinator has an NDA, an amendment and a list of people waiting for documents. When a transaction closes, which requests should counsel recheck? I built ClauseTrace to answer that question. These are public exhibits with fictional requests.");
add("One company can have two different closings",screen("exclude"),["Identity first","Acquisition of one plant","","Wrong event","No release change"],
 "This is another real Calpine transaction. It happened earlier, but Calpine bought a Texas plant. Using that date for a sale of six plants would reopen the wrong requests. I check the transaction link first.");
add("Follow the definition back to the role",excerpt("clausetrace/exhibits.py",163,172),["SelfGraph","Typed source edges","","HydraDB","Reverse traversal"],
 "I use a scoped extractor with SelfGraph to turn text into quoted relationships. HydraDB follows the observed date back through the completion event, its definition and the dependent role. Every lookup is bound to a namespace. An unavailable graph blocks the review.");
add("Two files advance. An earlier share needs scrutiny.",screen("map",206,835),["Closing record","A01 and A02 advance","","H05 stays open","Check prior consent"],
 "Adding the filing makes both Oak files ready for counsel. The lender has a separate route. The earlier disclosure needs scrutiny because it happened before completion. The software has no authority to send files or change access.");
add("A changed reason can matter as much as a changed status",screen("paths"),["A03","Closing confirmed","","Next question","Why this file?"],
 "Riya is waiting on two things. Resolving closing changes the question we need to ask. Does she need the document to evaluate the deal? These links take counsel directly to the exact language.");
add("Evaluate combinations from the same saved review",screen("options"),["Seven options","Filing alone adds two","Purpose alone adds zero","Together they add three"],
 "The comparison reruns each combination against the same saved state. That catches interactions between evidence. Consent can also be limited to one specific file. I compare the affected rows with a full recomputation in the workflow test.");
add("A model can miss a relevant passage",screen("claim",135,773),["Inspect the evidence","Six short excerpts","","Unresolved","Read the amendment"],
 "I kept the local model’s answer visible here. It marked this claim unresolved, although the amendment mentions purchasers. Showing every searched passage lets a lawyer catch the model’s mistake. The queue uses explicit rules for this transaction.");
if(fs.existsSync(path.join(dir,"terms-1440.png"))){
 add("Trace an answer across a full public standard",screen("terms"),
 ["Common Paper","11 clauses","30 passages","","One local model","Three separate calls"],
 "The Calpine excerpts fit in one search. For a longer example I indexed the eleven clauses of Common Paper’s mutual NDA standard terms. I run the same local four-bit Qwen3 1.7 billion parameter model separately on the vector, hybrid and graph selections. Each shows its own label, timings and evidence. The graph brought in another passage compared with hybrid, yet all three readings still left the claim unresolved.");
}
add("Keep local decoding within memory limits",excerpt("clausetrace/answer.py",39,49),["Engineering issue","Large prompt logits","","Change","Process in blocks","Project the final state"],
 "Early inference hit heavy memory pressure because it projected a full vocabulary for each input token. I processed the prompt in blocks and projected only the last state. I also constrained each digit of multi-digit citation numbers, so only supplied passages can be cited.");
add("Run the same model over the same source budget",{file:"Makefile   /   benchmark   /   scripts",lines:[
 "$ make eval","", "A   Cosine similarity over BGE passage windows","B   BGE + BM25 + list introductions","C   B + SelfGraph and HydraDB expansion","",
 "All arms   Qwen3 1.7B, 4-bit, one prompt, 800 source tokens",
 "123 agreements × 17 hypotheses × 3 arms","",
 "$ make replay RUN=benchmark/results/<run>","$ make report RUN=benchmark/results/<run>"]},["ContractNLI","Official test split","","Scoring","Seal predictions first","Keep every failure"],
 "The official task is single-contract inference. I fixed the three retrieval methods before seeing test results, and gave all arms identical documents, prompt, answer model and source budget. The separate scorer joins gold only after predictions are sealed. The public transaction is outside the benchmark.");
if(official){
 const x=JSON.parse(fs.readFileSync(path.join(official,"report","summary.json")));
 if(!x.headline_eligible||x.split!=="test"||x.prediction_rows!==6273)throw Error("Complete test run required");
 const table=["Arm                Correct    Accuracy    Mean ms    p95 ms   USD / check"];
 const pct=v=>(v*100).toFixed(2)+"%";
 for(const name of ["dense","hybrid","graph","train_majority"]){
  const a=x.arms[name];
  table.push(name.padEnd(18)+String(a.correct).padStart(8)+pct(a.accuracy).padStart(12)+
    (a.mean_latency_ms===undefined?"    Reference only":a.mean_latency_ms.toFixed(1).padStart(11)+a.p95_latency_ms.toFixed(1).padStart(10)+
      (a.fully_loaded_cost_per_question_usd?.toFixed(6)??"unknown").padStart(14)));
 }
 const pp=v=>(v*100).toFixed(2);
 const delta=s=>{const v=x.comparisons["graph-minus-"+s];return "Graph vs "+s+"  "+pp(v.accuracy_difference)+" pp   95% CI ["+v.ci95.map(pp).join(", ")+"]"};
 table.push("",delta("dense"),delta("hybrid"),"","Metered API charges only. Local computation is unpriced.","Intervals resample whole agreements. Timing varies by device.");
 add("What the official comparison showed",{file:"ContractNLI   /   2,091 questions per arm",lines:table},
 ["Reproduce","make eval","","Full report","All questions","Wins and losses"],
 "The graph scored "+pct(x.arms.graph.accuracy)+", dense scored "+pct(x.arms.dense.accuracy)+" and hybrid scored "+pct(x.arms.hybrid.accuracy)+". Both confidence intervals include zero. Our graph did not beat vector retrieval. Training majority reached "+pct(x.arms.train_majority.accuracy)+". The graph found the full evidence more often, yet Qwen missed many contradictions. We paid zero in metered API fees and ran everything on local hardware. The graph averaged "+(x.arms.graph.mean_latency_ms/1000).toFixed(2)+" seconds per question. The experiment does not validate legal advice or multi-document decisions.");
}
add("Test willingness to pay in a supervised pilot",screen("source"),["Pilot hypothesis","$49 per reviewer","per month","","Measure","Time and misses"],
 "I would test forty-nine dollars per reviewer per month with an M&A practice lead. Measure time to a defensible decision and missed restrictions. This is a price hypothesis. Private uploads remain disabled until isolation and deletion are verified in a customer environment.");
const bundle=JSON.stringify({scenes,images}).replaceAll("<","\\u003c");
fs.mkdirSync(out,{recursive:true});
fs.mkdirSync(".local",{recursive:true});
const dest=path.resolve(out,official?"Record-walkthrough.html":"Rehearsal.html");
const type=[["FunnelDisplay","funnel-display"],["FunnelSans","funnel-sans"]].map(([face,key])=>{
 const file="clausetrace/static/"+key;
 const font=fs.readFileSync(file+".woff2").toString("base64");
 const license=fs.readFileSync(file+"-license.txt","utf8");
 return "/* "+license+" */\n@font-face{font-family:"+face+";font-weight:400 600;src:url(data:font/woff2;base64,"+font+") format('woff2')}";
}).join("\n");
fs.writeFileSync(dest,fs.readFileSync("media/studio.html","utf8").replace("/*__TYPE__*/",()=>type).replace("__BUNDLE__",()=>bundle));
fs.writeFileSync(out+"/Speaking-notes.md",scenes.map((s,i)=>"## "+(i+1)+" · "+s.title+"\n\n"+s.cue).join("\n\n")+"\n");
(async()=>{
 const browser=await chromium.launch({channel:"chrome"});
 try{
  const ctx=await browser.newContext({viewport:{width:1360,height:845},permissions:[]});
  const p=await ctx.newPage(),errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(!r.url().startsWith("file:")&&!r.url().startsWith("data:"))errors.push("External request")});
  await p.goto(pathToFileURL(dest).href);await p.waitForSelector('body[data-ready=true]');
  for(let i=0;i<scenes.length;i++){
    if(i)await p.keyboard.press("ArrowRight");
    if(!(await p.locator('#scene').innerText()).startsWith((i+1)+" of "))throw Error("Scene not visible");
    const data=await p.evaluate(()=>document.querySelector("canvas").toDataURL("image/png").split(",")[1]);
    fs.writeFileSync(".local/studio-"+String(i+1).padStart(2,"0")+".png",Buffer.from(data,'base64'));
  }
  await p.screenshot({path:".local/studio-screen.png"});
  if(errors.length)throw Error(JSON.stringify(errors));
  console.log(scenes.length,"offline scenes verified, devices off");
 }finally{await browser.close()}
 if(process.env.CT_SCREEN_TRACK==="1"){
   const {execFileSync}=require("node:child_process");
   const frames=scenes.map((s,i)=>"file 'studio-"+String(i+1).padStart(2,"0")+".png'\nduration "+Math.max(10,Math.ceil(s.cue.split(/\s+/).length/2.25)+2));
   frames.push("file 'studio-"+String(scenes.length).padStart(2,"0")+".png'");
   fs.writeFileSync(".local/studio.concat",frames.join("\n")+"\n");
   const target=out+"/"+(official?"Technical-screen-track":"Rehearsal-screen-track")+".mp4";
   execFileSync("ffmpeg",["-v","error","-y","-f","concat","-safe","1","-i",".local/studio.concat","-vf","fps=24,format=yuv420p","-an","-c:v","libx264","-threads","2","-preset","veryfast","-crf","17","-movflags","+faststart",target],{stdio:"inherit"});
   console.log("Silent screen track only. Add your own live camera and narration.",target);
 }
})().catch(e=>{console.error(e);process.exitCode=1})
