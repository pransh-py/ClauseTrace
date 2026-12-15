"use strict";
const $ = s => document.querySelector(s);
const esc = s => String(s??'').replace(/[&<>"']/g,x=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[x]));
const icon = name => `<svg aria-hidden="true" class="ic"><use href="/assets/icons.svg#${name}"/></svg>`;
const btn = (act,content,cls="btn",attrs="") => `<button class="${cls}" data-act="${act}" ${attrs}>${content}</button>`;
const main = $("#main"), modal = $("#modal");
const dateLabel = s => s.length === 4 ? s : new Date(s+"T12:00:00Z").toLocaleDateString("en-GB",{day:"numeric",month:"short",year:"numeric",timeZone:"UTC"});
const copy = x => JSON.parse(JSON.stringify(x));
const routes = ["desk","sources","check","notice"];
let documentKey="amendment";
let corpus="calpine",contextArm="graph";
let epoch=0, lastBoot=0, ending=false;
const pending = new Set();
let data=null,selected="A03",deadline=0,locked=false,busy=false,mode="list",lastToast=0,claimResult=null,claimText="";
function tab(){
  const name=new URL(location.href).searchParams.get("view")||location.hash.slice(1);
  return routes.includes(name)?name:"desk";
}
const channel = "BroadcastChannel" in window ? new BroadcastChannel("ct-public-session") : null;
if(channel) channel.onmessage = ({data:event}) => {
  if(event.id !== data?.generation)return;
  if(event.action==="end") lockScreen();
  else if(!busy) boot(false);
};
const source = key => data.sources.find(s=>s.key===key);
const picked = () => data.rows.find(r=>r.id===selected) || data.rows[0];
const same = (a,b) => ["purpose","consent"].every(k=>[...a[k]].sort().join() === [...b[k]].sort().join()) && a.closing===b.closing;
function toast(msg) {
  $("#toast").textContent=msg;
  $("#toast").classList.add("show");
  clearTimeout(lastToast);
  lastToast=setTimeout(()=>$("#toast").classList.remove("show"),4400);
}
function lockScreen(error="",retryEnd=false) {
  epoch++;
  for(const req of pending)req.abort();
  clearTimeout(lastToast);$("#toast").classList.remove("show");$("#toast").textContent="";
  modal.close(); modal.innerHTML=""; locked=true;
  if(!retryEnd)data=null;
  claimText=""; claimResult=null; deadline=0;corpus="calpine";contextArm="graph";
  $("#remaining").textContent="Inactive";
  main.innerHTML=`<section class="panel unavailable"><h1>${error?"Review paused":"Session ended"}</h1>
    ${error?`<p>${esc(error)}</p>`:""}
    ${btn(retryEnd?"confirm-end":"reload",retryEnd?"Retry ending session":error?"Reconnect":"Start new session")}</section>`;
}
function tick(){
  if(!data||locked)return;
  const remaining=Math.ceil((deadline-Date.now())/1000);
  if(remaining<=0){lockScreen();return;}
  const e=$("#remaining");
  e.textContent=String(Math.floor(remaining/60)).padStart(2,"0")+":"+String(remaining%60).padStart(2,"0");
  e.classList.toggle("alert",remaining<=120);
  if(remaining===120)toast("Two minutes left. Select the clock to continue.");
}
async function api(path,method="GET",body=null) {
  const issued=epoch,controller=new AbortController();
  pending.add(controller);
  try{
  const headers={"X-ClauseTrace":"1","X-Review-ID":data?.generation||""};
  if(body!==null)headers["Content-Type"]="application/json";
  const response=await fetch("/api/"+path,{method,headers,body:body===null?undefined:JSON.stringify(body),cache:"no-store",signal:controller.signal});
  const obj=await response.json();
  if(issued!==epoch)throw Error("The session changed.");
  if(!response.ok){
    if(response.status===401) lockScreen();
    if(response.status===503 && path!=="status" && !obj.detail.includes("Claim check"))lockScreen(obj.detail);
    throw new Error(obj.detail||"The request could not be completed.");
  }
  if("seconds" in obj)deadline=Date.now()+obj.seconds*1000;
  return obj;
  }finally{pending.delete(controller);}
}
async function boot(fresh=true){
  const issued=epoch,serial=++lastBoot;
  try{
    const previous=data?.generation;
    const response=await api("session","POST",{});
    if(issued!==epoch||serial!==lastBoot)return;
    if(!fresh&&previous!==response.generation)return lockScreen();
    if(previous===response.generation&&data.version>response.version)return;
    if(fresh||previous!==response.generation){const request=new URL(location.href).searchParams.get("request");
      selected=response.rows.find(r=>r.id===request)?.id||"A03";
      mode="list";claimText="";claimResult=null;}
    if(response.local_review&&!document.getElementById("local-nda")){
      const link=document.createElement("a");
      link.id="local-nda";link.href="/agreements";link.textContent="My NDA";
      document.querySelector("nav").prepend(link);
    }
    locked=false;data=response;tick();render(true);
    if(tab()==="desk"&&fresh&&new URL(location.href).searchParams.has("request")&&innerWidth<=950)showTrail();
  }catch(e){if(issued===epoch&&serial===lastBoot)lockScreen(e.message);}
}
async function checkStatus(){
  if(locked||!data||busy||document.hidden)return;
  try{const status=await api("status");if(status.version!==data?.version) await boot(false); tick();}
  catch(e){if(!locked)lockScreen("Could not verify session status.");}
}
async function update(action,body={}){
  if(locked||!data)throw Error("The session has ended.");
  const id=data.generation;
  const obj=await api("change","POST",{version:data.version,action,...body});
  if(locked||id!==data?.generation)throw Error("Session changed.");
  if(obj.rows){
    const changed=data.version!==obj.version;
    data={...data,...obj};
    if(changed)channel?.postMessage({action:"changed",id});
  }
  tick();
  return obj;
}
function head(title,actions=""){
  return `<div class="intro"><h1>${title}</h1>${actions?`<div class="flex">${actions}</div>`:""}</div>`;
}
function tag(row){
  const kind=row.history?"alert":row.after.ready?"good":"hold";
  return `<span class="tag ${kind}">${icon(row.history?"circle-alert":row.after.ready?"circle-check":"clock-3")}${esc(row.after.label)}</span>`;
}
function compareDialog(){
  const name={closing:"Filing",purpose:"Purpose",consent:"Consent"};
  openDialog("Compare evidence",`<p class="note">Newly ready requests compared with revision ${data.version}.</p>
    <p class="note-box">Consent · ${data.scopes.consent.join(", ")||"No case selected"}<br>Purpose · ${data.scopes.purpose.join(", ")||"No case selected"}</p>
    ${data.alternatives.map((item,i)=>`<button class="alternative" data-act="alternative" data-item="${i}">
     <span><b>${item.keys.map(k=>name[k]).join(" + ")}</b><small>${item.newly_ready.join(", ")||"No new requests"}</small></span>
     <b>+${item.gain} ${icon("arrow-right")}</b></button>`).join("")}`);
}
function matchDialog(result){
  openDialog("Check a closing record",`
    ${["guadalupe","filing"].map(key=>`<button class="alternative" data-act="match" data-key="${key}"><span><b>${source(key).title}</b><small>${dateLabel(source(key).date)} · Calpine</small></span>${icon("arrow-right")}</button>`).join("")}
    ${result?`<div class="note-box gap-top" role="status">
      <strong>${result.linked?"Linked to the sale":"Excluded · Different transaction"}</strong>
      ${result.linked?"Calpine sold six plants to NatGen Southeast Power. The event reaches the purchaser condition through the sale agreement’s closing definition.":"Calpine was buying one plant through a subsidiary. That event has no link to the six-plant sale. Its earlier date cannot satisfy this closing condition."}
      <blockquote>${esc(source(result.source).fragments[0])}</blockquote>
      ${cite(result.source)} ${cite("sale")} ${cite("amendment")}
      </div>`:""}`);
}
function showTrail(){
  const trail=$("#trail");
  trail.focus({preventScroll:true});
  trail.scrollIntoView({block:"start"});
}
function options(){
  const {trial,evidence}=data;
  const dirty=!same(trial,evidence);
  const changes=data.newly_ready.length, lost=data.lost.length;
  const cases=data.rows.filter(r=>!r.history).length;
  const scope=k=>data.scopes[k].length>1?data.scopes[k].length+" requests":data.scopes[k][0]||"Select request";
  const item=(key,title,on,info)=>`<button class="option ${on?"on":""}" aria-pressed="${on}" data-act="evidence" data-key="${key}">
    <span class="checkbox">${on?icon("check"):""}</span><b>${title}</b><small>${info}</small></button>`;
  let outcome = changes ? `<b>+${changes} ready for counsel</b>` : lost?`<b>${lost} return to review</b>`:
    dirty?`<b>${data.changed.length} changed</b>`:`<b>Saved revision ${data.version}</b>`;
  if(lost&&changes)outcome+=` · ${lost} back to review`;
  return `<section class="panel chooser" aria-label="Preview evidence">
    <div class="options">
    ${item("closing","Closing filing",trial.closing,"3 Jul 2014")}
    ${item("consent","Prior consent",!!trial.consent.length,scope("consent"))}
    ${item("purpose","Purpose proof",!!trial.purpose.length,scope("purpose"))}
    </div>
    <div class="choicescope">${btn("scope","Choose requests","plain")} ${btn("compare","Compare options","plain")} ${btn("matching","Check a filing","plain")}</div>
    <div class="summary"><div class="flex">${icon("git-branch")}<span>${outcome} · ${data.rows.filter(r=>r.after.ready).length} of ${cases} ready</span></div>
      <div class="preview-actions">
        ${btn("reset",icon("undo-2")+"Reset","plain",dirty?"":"disabled")}
        ${btn("apply","Apply preview "+icon("arrow-right"),"btn",dirty?"":"disabled")}
      </div></div>
    </section>`;
}
function rowHtml(r){
  return `<button class="request ${r.id===selected?"chosen":""}" data-act="select" data-id="${r.id}" aria-pressed="${r.id===selected}">
    <span class="who"><b>${esc(r.recipient)}</b><small>${r.id} · ${esc(r.file)}</small></span>
    <span class="status-pair${r.before.label===r.after.label?" unchanged":""}"><span class="prev">${esc(r.before.label)}</span>${tag(r)}</span><span class="mark">${icon("chevron-right")}</span></button>`;
}
function graphView(){
  const rows=data.rows.filter(r=>r.revisited);
  const paths=rows.map((r,i)=>`<path d="M0,50 C52,50 45,${(i+.5)*100/rows.length} 100,${(i+.5)*100/rows.length}" vector-effect="non-scaling-stroke"/>`).join("");
  const facts=[data.trial.closing!==data.evidence.closing?"Closing record":"",...["consent","purpose"].filter(k=>[...data.trial[k]].sort().join()!==[...data.evidence[k]].sort().join())].filter(Boolean);
  return `<div class="map">
    ${rows.length?`<div class="map-grid"><div class="origin">${icon("git-branch")}<b>${facts.join(" + ")}</b><small>${rows.length} linked · ${data.changed.length} changed</small></div>
      <svg class="curves" aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none">${paths}</svg>
      <div class="map-stack">${rows.map(r=>`<button class="${r.id===selected?"chosen":""}" data-act="select" data-id="${r.id}"><b>${r.id} · ${esc(r.recipient)}</b>${tag(r)}</button>`).join("")}</div>
    </div>`:'<div class="note-box">No changes to preview.</div>'}
    ${rows.length?`<div class="note">Outside this change · ${data.rows.filter(r=>!r.revisited).map(r=>r.id).join(", ")||"None"}</div>`:""}</div>`;
}
function queue(){
  return `<section class="panel queue" aria-label="File requests"><div class="sectionhead">
    <span class="counter">${data.rows.length}</span>
    <div class="tabs">${["list","map"].map((m,i)=>btn(m,icon(i?"git-fork":"list")+(i?"Map":"List"),"tool "+(mode===m?"active":""),`aria-pressed="${mode===m}"`)).join("")}</div></div>
    ${mode==="list"?`<div class="colhead"><span>Recipient</span><span>Saved</span><span>Preview</span><span></span></div>
      ${data.rows.filter(r=>!r.history).map(rowHtml).join("")}
      <div class="past">${icon("history")} Prior disclosures</div>
      ${data.rows.filter(r=>r.history).map(rowHtml).join("")}`:graphView()}</section>`;
}
function cite(key,part=0){
  return btn("cite",icon("file-text")+esc(source(key).section)+icon("arrow-up-right"),"cite",`data-key="${key}" data-part="${part}"`);
}
function trail(){
  const row=picked(),out=row.after;
  const tip=row.history?"Verify consent on the original disclosure date.":
    out.ready?"Counsel must verify the full agreement before sharing.":
    out.missing.includes("late")?"Check for written consent dated before the request.":
    out.missing.includes("closing")?"Confirm the sale with the completion filing.":
    out.missing.includes("purpose")?"Does this recipient need the file to evaluate the transaction?":
    "Verify the recipient’s role or prior written consent.";
  return `<aside class="panel trail" tabindex="-1" id="trail"><div class="trail-head">
    ${btn("queue",icon("arrow-left")+"Queue","plain back")}<span class="request-id">${row.id}</span>${tag(row)}</div>
    <h2>${esc(row.recipient)}</h2><div class="subtitle">${esc(row.file)}</div>
    <div class="review-meta"><span class="flex">${icon("user-round")}${row.role[0].toUpperCase()+row.role.slice(1)}</span><span>${dateLabel(row.date_on)}</span></div>
    <div class="instruction">${tip}</div>
    <div class="flex spread wrap"><h3>${out.route}</h3>${row.changed?btn("why","Compare paths","plain"):""}</div>
    <ol>${out.steps.map(s=>`<li><span class="iconbox ${s.state==="match"?"good":s.state==="alert"?"alert":"hold"}">${icon(s.state==="match"?"check":s.state==="alert"?"circle-alert":"circle-dashed")}</span>
      <div><strong>${esc(s.title)}</strong><p class="muted">${esc(s.detail)}</p>
      ${s.citation?`<div class="evidence-cite">
        ${cite(s.citation.source,s.citation.part)}
        <details><summary>Quote</summary><blockquote>“${esc(source(s.citation.source).fragments[s.citation.part])}”</blockquote></details></div>`:""}</div></li>`).join("")}</ol>

    <button class="plain gap-top" data-act="assumptions">${icon("info")} Scope</button>
    </aside>`;
}
function desk(){
  return head("Calpine’s six-plant sale",btn("history",icon("history")+"History","btn alt")+btn("add",icon("plus")+"Add request"))+
    `<div class="desk"><div class="stack">${options()}${queue()}</div>${trail()}</div>`;
}

function exhibitPage(){
  const items=data.sources.filter(s=>!["notice","guadalupe"].includes(s.key));
  const doc=items.find(x=>x.key===documentKey)||items[0];
  return head("Calpine filings",btn("assumptions",icon("info")+"Scope","btn alt"))+
  `<div class="binder">
    <section class="binder-list" aria-label="Transaction documents">
      ${items.map(s=>btn("document",`<span>${esc(s.section)}</span><b>${esc(s.title)}</b><small>${dateLabel(s.date)}</small>`,"doc-row",`aria-pressed="${s===doc}" data-key="${s.key}"`)).join("")}
    </section>
    <article class="document">
      <div class="sectionhead note"><span>${esc(doc.section)}</span>${dateLabel(doc.date)}</div>
      <h2>${esc(doc.title)}</h2>
      ${doc.fragments.map((text,i)=>`<div class="fragment"><blockquote>“${esc(text)}”</blockquote>
        ${btn("cite",icon("scan-text")+"Inspect excerpt "+(i+1),"plain",`data-key="${doc.key}" data-part="${i}"`)}</div>`).join("")}
      <a class="btn" href="${esc(doc.url)}" target="_blank" rel="noopener noreferrer">Read SEC filing ${icon("external-link")}</a>
    </article></div>`;
}

function checkPage(){
  const standard=corpus==="commonpaper";
  const prompts=standard?["The receiving party must destroy every copy after a written request, including routine backups.","The existence of negotiations is confidential.","A party must always notify the other side before a disclosure required by law."]:["Potential purchasers are included from the closing date.","The sale closed on 2 July 2014.","The agreement states a five-year warranty."];
  return head("Check a claim",'<a class="plain" href="/assets/study/index.html">Benchmark '+icon("arrow-up-right")+'</a>')+
    `<div class="two claims"><section class="panel" aria-label="Claim">
    <div class="corpora" role="group" aria-label="Source documents">${["calpine","commonpaper"].map((name,i)=>btn("corpus",i?"Common Paper NDA":"Calpine filings","tool "+(name===corpus?"active":""),`data-key="${name}" aria-pressed="${name===corpus}"`)).join("")}</div>
    <form id="claim"><textarea name="claim" aria-label="Statement" required maxlength="400" minlength="4" placeholder="Enter a claim using public information only">${esc(claimText)}</textarea>
    <button type="submit" class="btn">${icon("scan-text")}${standard?"Compare answers":"Check claim"}</button>
    <div class="samples" role="group" aria-label="Example claims">${prompts.map(p=>btn("sample",esc(p),"chip",`type="button" data-value="${esc(p)}"`)).join("")}</div>
    </form>
    ${standard?`<p class="note gap-top"><a href="https://commonpaper.com/standards/mutual-nda/1.0/" target="_blank" rel="noopener noreferrer">Common Paper Mutual NDA</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a><br>Formatting removed and passages segmented for search.</p>`:""}</section>
    <section class="panel" id="answer" aria-live="polite">${claimResult?answerHtml():""}</section></div>`;
}
function answerHtml(){
  const r=claimResult;
  if(r.corpus==="commonpaper")return termAnswer(r);
  const copy={Entailment:"Supported",Contradiction:"Contradicted",NotMentioned:"Unresolved"};
  return `<h2>${copy[r.label]}</h2><p>${esc(claimText)}</p>
    ${r.citations.map(([key,i])=>`<blockquote>“${esc(source(key).fragments[i])}”</blockquote>${cite(key,i)}`).join("")}
    <details class="gap-top"><summary>Search path · ${r.searched.length} excerpts · ${r.tokens} tokens</summary>
      <p class="note">Qwen3 1.7B · Calpine filings</p>
      ${r.searched.map(p=>`<div class="actionrow"><div class="flex spread">${cite(p.source,p.part)}<small>${p.via==="rrf"?"Hybrid":esc(p.via)}</small></div>
      <p class="excerpt">${esc(source(p.source).fragments[p.part])}</p></div>`).join("")}</details>`;
}
function noticePage(){
  return head("Nimble and HPE")+
    `<div class="two notices"><section class="panel">
    <blockquote>“${esc(source("notice").fragments[0])}”</blockquote>
    ${cite("notice")}
    </section>
    <section class="panel">
    <h2>Draft notice</h2>
    <form id="disclose">
     <div class="form-pair">
       <label>Event ID<input name="event_id" pattern="[A-Za-z0-9_\\-]{1,32}" required maxlength="32" value="D-001"></label>
       <label>Disclosure date<input type="date" required name="event_date" value="2017-03-01"></label>
     </div>
     <label class="check"><input type="checkbox" required>Confidential information was shared with a qualifying purchasing associate under §9.</label>
     <button class="btn" type="submit">Save draft</button>
    </form>${data.tasks.length?`<h3 class="gap-top">Drafts · ${data.tasks.length}</h3>`:""}
    ${data.tasks.map(t=>`<div class="actionrow"><strong>${esc(t.id)} · ${dateLabel(t.date)}</strong><p>Notify the company within ${t.days} business days after disclosure. Document what was shared.</p><div class="flex spread wrap">${cite(t.source)}<span class="tag hold">${esc(t.status)}</span></div>
      ${t.proposed_date?`<p class="note-box">Proposed date · ${dateLabel(t.proposed_date)}. Resolve the conflict with counsel before scheduling.</p>`:btn("correction","Flag a date correction","plain",`data-id="${t.id}"`)}</div>`).join("")||'<p class="note gap-top">No drafts yet.</p>'}
    ${data.tasks.length?'<p class="note gap-top">Drafts expire when the session ends.</p>':""}
    </section></div>`;
}
function render(enter=false){
  if(locked||!data)return;
  const page=tab();
  for(const a of document.querySelectorAll("nav a")){
    const on=a.getAttribute("href")==="?view="+page;
    a.classList.toggle("active",on);
    if(on)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current");
  }
  main.dataset.page=page;
  main.innerHTML=`<div ${enter?"data-enter":""}>${{desk,sources:exhibitPage,check:checkPage,notice:noticePage}[page]()}</div>`;
  document.title=$("h1").textContent+" · ClauseTrace";
}
function openDialog(title,body){
  modal.innerHTML=`<div class="modalhead"><h2 id="dialog-title">${esc(title)}</h2>${btn("close",icon("x"),"close",'aria-label="Close"')}</div>${body}<div class="error" id="dialog-error" role="alert"></div>`;
  if(!modal.open)modal.showModal();
  modal.scrollTop=0;
}
function pathDialog(row,from="Saved",to="Preview"){
  const path=(name,status)=>`<section><div class="note">${name}</div><h3>${status.label}</h3>
    ${status.steps.map(step=>`<div class="actionrow">
     <strong>${step.state==="match"?"✓":"○"} ${esc(step.title)}</strong>
     <p class="note">${esc(step.detail)}</p>${step.citation?cite(step.citation.source,step.citation.part):""}</div>`).join("")}</section>`;
  openDialog("What changed for "+row.id+"?",`<p>${esc(row.recipient)} · ${esc(row.file)}</p>
    <div class="pathpair">${path(from,row.before)}${path(to,row.after)}</div>
    <p class="note-box">${row.history?"Never clear a past disclosure automatically. Verify the original facts.":"Scenario inputs are assumptions. Counsel must verify the full agreement."}</p>`);
}
function addDialog(){
  openDialog("Add a request",`<form id="new">
    <p class="note">Fictional requests only. 17 April to 31 July 2014.</p>
    <label>Recipient<input name="recipient" required maxlength="48"></label>
    <label>File or material<input name="file" required maxlength="65"></label>
    <div class="form-pair">
      <label>Role<select name="role"><option value="purchaser">Prospective purchaser</option><option value="lender">Lender</option><option value="other">Other or unknown</option></select></label>
      <label>Requested date<input name="date_on" type="date" required min="2014-04-17" max="2014-07-31" value="2014-07-03"></label>
    </div>
    <label>Purpose<select name="purpose"><option value="unknown">Awaiting evidence</option><option value="evaluation">Evaluation need to know</option><option value="participant">Direct participation in evaluation</option></select></label>
    <label class="check"><input name="history" type="checkbox">This file has already been shared</label>
    <p class="note">Adding a request updates the saved batch and resets any unsaved preview.</p>
    <button type="submit" class="btn">Add to review queue</button></form>`);
}
function scopedDialog(){
  openDialog("Choose evidence by request",`<form id="scopes">
    ${data.rows.map(r=>`<div class="actionrow"><b>${r.id} · ${esc(r.recipient)}</b> <span class="note">${esc(r.file)}</span>
      <div class="flex wrap gap-top">${["consent","purpose"].map(k=>`<label class="check"><input type="checkbox" name="${k}" value="${r.id}" ${data.trial[k].includes(r.id)?"checked":""}>${k==="consent"?"Prior consent":"Purpose proof"}</label>`).join("")}</div>
    </div>`).join("")}
    <button type="submit" class="btn">Preview selected evidence</button></form>`);
}
function sourceDialog(key,part){
  const s=source(key);
  openDialog(s.title,`<div class="flex wrap spread"><span class="note">${esc(s.section)}</span><span class="note">${dateLabel(s.date)}</span></div>
    ${s.fragments.map((text,i)=>`<blockquote class="${i===part?"match":""}">${esc(text)}</blockquote>`).join("")}
    <details class="reference"><summary>Provenance</summary>${s.ranges.map(([start,end],i)=>`Excerpt ${i+1} · [${start}, ${end})<br>`).join("")}SelfGraph source version<br><code>${esc(data.sources_by_version[key])}</code><br>Excerpt SHA-256<br><code>${esc(s.digest)}</code></details>
    <a class="btn ref-link" href="${esc(s.url)}" rel="noopener noreferrer" target="_blank">Read full SEC exhibit ${icon("external-link")}</a>`);
}
function historyDialog(){
  openDialog("Session history",`
    ${data.history.length?[...data.history].reverse().map(h=>`<details class="actionrow" open>
       <summary>Revision ${h.version} → ${h.version+1} · ${h.changed.length} changed</summary>
       <div class="note">Filing ${h.before.closing?"included":"absent"} → ${h.after.closing?"included":"absent"}<br>Consent ${h.after.consent.join(", ")||"none"} · Purpose ${h.after.purpose.join(", ")||"none"}</div>
       ${h.rows.filter(r=>r.changed).map(r=>`<div class="actionrow"><b>${r.id} · ${esc(r.recipient)}</b><br>${r.before.label} → ${r.after.label}<br>${btn("archive","Compare paths","plain",`data-id="${r.id}" data-version="${h.version}"`)}</div>`).join("")}
     </details>`).join(""):'<p class="note-box">No saved changes.</p>'}`);
}

async function perform(act,el){
  if(act==="reload"){return boot();}
  if(act==="queue"){
    const target=$(".queue .chosen")||$(".queue .active");
    target.focus({preventScroll:true});
    target.scrollIntoView({block:"center"});
    return;
  }
  if(act==="document"){
    documentKey=el.dataset.key;render();
    $(".binder-list [aria-pressed=true]").focus({preventScroll:true});
    return;
  }
  if(act==="close"){modal.close();return;}
  if(act==="confirm-end"){
    const id=data?.generation;
    if(!id||ending)return;
    ending=true;
    lockScreen("Ending this session…",true);
    main.querySelector('[data-act="confirm-end"]').disabled=true;
    try{
      await api("session","DELETE");
      channel?.postMessage({action:"end",id});
      lockScreen();
    }catch(e){if(data)lockScreen("The server has not confirmed revocation. Retry to finish.",true);}
    finally{ending=false;}
    return;
  }
  if(locked||!data)return;
  const key=el.dataset.key;
  if(act==="end"){
    openDialog("End this session?",`<p>Revoke this review in every tab and clear your temporary requests, revisions and drafts. The public exhibits stay available.</p><div class="form-end">${btn("close","Cancel","btn alt")}${btn("confirm-end","End session and clear","btn danger")}</div>`);
  }else if(act==="session"){
    openDialog("Temporary review",`<p>This workspace expires after 15 minutes without activity or two hours from creation. It only accepts fictional examples. Public documents remain available after the review ends.</p>
      <div class="form-end">${btn("end","End session","btn alt")}${btn("keep","Continue session")}</div>`);
  }else if(act==="keep"){
    await update("activity");modal.close();toast("Session continued within the two-hour limit.");
  }else if(act==="history"){historyDialog();}
  else if(act==="corpus"){
    if(corpus===key)return;
    corpus=key;claimResult=null;claimText="";contextArm="graph";render();
  }else if(act==="arm"){
    contextArm=key;
    $("#answer").innerHTML=termAnswer(claimResult);
    $("#answer [aria-pressed=true]")?.focus({preventScroll:true});
  }else if(act==="term"){
    await update("activity");
    termDialog(Number(el.dataset.id));
  }
  else if(act==="why"){pathDialog(picked());}
  else if(act==="archive"){
    const n=Number(el.dataset.version),saved=data.history.find(h=>h.version===n);
    pathDialog(saved.rows.find(r=>r.id===el.dataset.id),"Revision "+n,"Revision "+(n+1));
  }
  else if(act==="compare"){compareDialog();}
  else if(act==="alternative"){
    await update("preview",{evidence:data.alternatives[Number(el.dataset.item)].evidence});modal.close();render();
  }else if(act==="matching"){matchDialog();}
  else if(act==="match"){matchDialog(await update("match",{candidate:key}));}
  else if(act==="correction"){
    openDialog("Flag a disputed date",`<form id="flag"><p>Keep the original event and ask counsel to review the disagreement.</p>
      <input type="hidden" name="event_id" value="${el.dataset.id}">
      <label>Proposed date<input type="date" name="event_date" required></label>
      <button type="submit" class="btn">Flag for review</button></form>`);
  }
  else if(act==="add"){addDialog();}
  else if(act==="scope"){scopedDialog();}
  else if(act==="cite"){await update("activity");sourceDialog(key,Number(el.dataset.part||0));}
  else if(act==="assumptions"){
    openDialog("Review scope",`<ul class="info-list">
      <li>The filing excerpts are public. The file requests and assumed evidence are fictional.</li>
      <li>The review assumes identity, scope and term have been checked. Counsel decides whether to share a file.</li>
      <li>No files are sent or permissions changed. Keep private information out of this session.</li></ul>`);
  }else if(act==="evidence"||act==="reset"){
    const trial=copy(act==="reset"?data.evidence:data.trial);
    if(act==="evidence"){
      if(key==="closing")trial.closing=!trial.closing;
      else if(!trial[key].length&&!data.scopes[key].length)return scopedDialog();
      else trial[key]=trial[key].length?[]:data.scopes[key];
    }
    await update("preview",{evidence:trial});render();
  }else if(act==="apply"){
    openDialog("Apply this preview?",`<p>Save changes to ${data.changed.length} ${data.changed.length===1?"request":"requests"} in this session? Access stays unchanged.</p>
      <div class="form-end">${btn("close","Cancel","btn alt")}${btn("confirm-apply","Save revision")}</div>`);
  }else if(act==="confirm-apply"){
    await update("apply",{evidence:data.trial});modal.close();render();toast("Saved to session history");
  }else if(act==="select"){
    selected=el.dataset.id;render();
    if(innerWidth<=950)showTrail();
    else $(".queue .chosen")?.focus({preventScroll:true});
    void update("activity").catch(problem);
  }else if(act==="list"||act==="map"){mode=act;render();}
  else if(act==="sample"){$("#claim textarea").value=el.dataset.value;$("#claim textarea").focus();}
}
function problem(e){
  if(locked)return;
  if(modal.open)$("#dialog-error").textContent=e.message;
  else toast(e.message);
}
document.addEventListener("click", async e=>{
  const b=e.target.closest("[data-act]");
  if(!b||b.disabled)return;
  if(["end","confirm-end","close"].includes(b.dataset.act)){
    e.preventDefault();
    try{await perform(b.dataset.act,b);}catch(e){problem(e);}
    return;
  }
  if(busy){e.preventDefault();toast("Finishing the current request. Try again in a moment.");return;}
  e.preventDefault();busy=true;
  try{await perform(b.dataset.act,b);}
  catch(e){problem(e);}
  finally{busy=false;}
});
document.addEventListener("submit",async event=>{
  event.preventDefault();
  if(locked||busy)return;
  const form=event.target,fields=new FormData(form),obj=Object.fromEntries(fields);
  const submit=form.querySelector("[type=submit]"),text=submit.innerHTML;
  busy=true;submit.disabled=true;submit.textContent="Checking…";
  try{
    if(form.id==="new"){
      obj.history=fields.has("history");
      const response=await update("add",{entry:obj});
      selected=response.added;mode="list";modal.close();render();toast("Request added");
    }else if(form.id==="scopes"){
      await update("preview",{evidence:{closing:data.trial.closing,consent:fields.getAll("consent"),purpose:fields.getAll("purpose")}});
      modal.close();render();
    }else if(form.id==="claim"){
      claimText=obj.claim;claimResult=null;
      contextArm="graph";
      $("#answer").innerHTML=`<p role="status">Checking sources…</p>`;
      const reply=await update("claim",{claim:obj.claim,...(corpus==="commonpaper"?{corpus}:{})});
      claimResult=reply.result;render();
      if(tab()==="check" && innerWidth<=950)$("#answer").scrollIntoView({block:"start"});
    }else if(form.id==="flag"){
      await update("flag",{...obj,evidence:data.trial});
      modal.close();render();toast("Correction flagged. Original date retained.");
    }else if(form.id==="disclose"){
      const count=data.tasks.length;
      await update("notice",{...obj,evidence:data.trial});
      render();toast(count===data.tasks.length?"Existing draft retained":"Draft saved for calendar review");
    }
  }catch(e){if(form.id==="claim"&&!locked)render();problem(e);}
  finally{submit.innerHTML=text;submit.disabled=false;busy=false;}
});
function navigate(){
  modal.close();$("#toast").classList.remove("show");render(true);scrollTo(0,0);
}
document.addEventListener("click",e=>{
  const a=e.target.closest("header nav a");
  if(!a||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.button!==0)return;
  e.preventDefault();
  history.pushState(null,"",a.getAttribute("href"));navigate();
});
window.addEventListener("popstate",navigate);
window.addEventListener("pageshow",e=>{if(e.persisted)checkStatus();});
document.addEventListener("visibilitychange",checkStatus);
setInterval(tick,1000);
setInterval(checkStatus,30000);
boot();

function termCitation(r,i){
  return btn("term",icon("file-text")+"§"+r.passages[i].section+" · Passage "+(i+1)+" "+icon("arrow-up-right"),"cite",`data-id="${i}"`);
}
function termAnswer(r){
  const labels={Entailment:"Supported",Contradiction:"Contradicted",NotMentioned:"Unresolved"};
  const arms={dense:"Vector",hybrid:"Hybrid",graph:"Graph"};
  const context=r.contexts[contextArm];
  const display=ids=>ids.map(i=>"#"+(i+1)).join(", ")||"none";
  const related=new Set(r.relations.map(e=>e.span));
  const extra=r.contexts.graph.ids.filter(i=>!r.contexts.dense.ids.includes(i));
  const route=p=>p.via==="HydraDB"?(r.added.includes(p.span)?"Added via HydraDB":"Linked via HydraDB"):
    p.via==="list introduction"?"List for #"+(p.child+1):
    (p.via==="cosine"?"Cosine":"Fused")+" window "+p.rank;
  return `<h2 class="checked-claim">${esc(claimText)}</h2>
    <div class="corpora readings" role="group" aria-label="Compare model answers">
    ${Object.entries(arms).map(([key,title])=>{
      const answer=r.contexts[key];
      return btn("arm",`<strong>${title}</strong><span>${labels[answer.label]}</span>`,"tool "+(contextArm===key?"active":""),`data-key="${key}" aria-pressed="${contextArm===key}"`);
    }).join("")}</div>
    <div role="group" aria-label="${arms[contextArm]} · ${labels[context.label]}">
    ${context.citation_ids.map(i=>`<blockquote>${esc(r.passages[i].text)}</blockquote>${termCitation(r,i)}`).join("")||
      '<p class="note">No passage cited.</p>'}
    </div>
    <details class="comparison"><summary>Compare retrieval</summary>
      <p class="timings">${context.retrieval_ms.toFixed(1)} ms search · ${context.inference_ms.toFixed(1)} ms model</p>
      <div><strong>${r.relations.length} graph links</strong> · ${related.size} linked passages</div>
      <div>Passages in graph, absent from vector · ${display(extra)}</div>
      <div>${r.added.length+r.displaced.length?`Graph vs hybrid · added ${display(r.added)} · omitted ${display(r.displaced)}`:"Hybrid and graph selected the same passages."}</div>
    </details>
    <details class="terms-path"><summary>${arms[contextArm]} · ${context.ids.length} passages · ${context.tokens} tokens</summary>
     <p class="note">Qwen3 1.7B · Common Paper NDA v1.0</p>
     ${[...context.path].sort((a,b)=>contextArm==="graph"?Number(r.added.includes(b.span))-Number(r.added.includes(a.span)):0).map(p=>{
       const i=p.span;
       return `<div class="actionrow">
          <div class="flex spread wrap">${termCitation(r,i)}
          <small>${context.citation_ids.includes(i)?"Cited · ":""}${esc(route(p))}</small></div>
          <div class="excerpt">${esc(r.passages[i].text)}</div></div>`;
     }).join("")}
    </details>`;
}
function termDialog(i){
  const r=claimResult;
  if(!r||r.corpus!=="commonpaper")return;
  const p=r.passages[i],edges=contextArm==="graph"?r.relations.filter(x=>x.span===i):[];
  const describe=node=>node.startsWith("span:")?"Passage "+(Number(node.slice(5))+1):node.replace("topic:","Topic · ");
  openDialog("§"+p.section+" · "+p.heading,`
    ${r.passages.map((ref,id)=>ref.section===p.section?`<blockquote class="${id===i?"match":""}">${esc(ref.text)}</blockquote>`:"").join("")}
    ${edges.length?`<h3>Graph links for this passage</h3>${edges.map(e=>`<div class="actionrow">${esc(describe(e.src))} → ${esc(e.kind)} → ${esc(describe(e.dst))}
        ${[e.src,e.dst].filter(v=>v.startsWith("span:")&&Number(v.slice(5))!==i).map(v=>termCitation(r,Number(v.slice(5)))).join("")}</div>`).join("")}`:""}
    <details class="reference"><summary>Provenance</summary>
      Common Paper Mutual NDA v1.0 · Passage ${i+1}<br>
      Characters [${p.range[0]}, ${p.range[1]}) · Original line ${p.line}<br>
      <code>${esc(r.revision)}</code><br><code>${esc(r.source_sha256)}</code></details>
    <a class="btn ref-link" target="_blank" rel="noopener noreferrer" href="${esc(r.url)}#L${p.line}">Open original clause ${icon("external-link")}</a>`);
}
