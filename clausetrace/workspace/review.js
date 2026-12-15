"use strict";

const reviewQueue = (() => {
  let words="", choice="all", owner="", batchSize=0;
  const groups={
    all:()=>true,
    missing:row=>!row.history && !row.after.ready,
    ready:row=>!row.history && row.after.ready,
    history:row=>row.history,
    changed:row=>row.changed
  };
  function reset() { words="";choice="all"; }
  function proofAction() {
    const area=main.querySelector("#trail:not([hidden]) .instruction");
    if(!area || area.querySelector("[data-proof]"))return;
    const row=picked(), gap=row.after.missing;
    const path=main.querySelector("#trail ol");
    if(row.after.route==="Prior written consent" && path && !path.dataset.split){
      path.dataset.split="consent";
      const letter=path.lastElementChild;
      const primary=document.createElement("ol");
      primary.append(letter);
      path.before(primary);
      path.insertAdjacentHTML("beforebegin",'<h3 class="independent">Separate representative check</h3>');
    }
    if(row.after.ready || row.after.route==="Prior written consent")return;
    const key=(row.history||gap.includes("late")||gap.includes("role"))?"consent":
      gap.includes("purpose")?"purpose":null;
    if(!key || data.trial[key].includes(row.id))return;
    const label=key==="purpose"?"purpose":"consent";
    area.insertAdjacentHTML("beforeend",`<button type="button" class="plain proof-link"
      data-proof="${key}" aria-haspopup="dialog">Preview ${label} for ${esc(row.id)} ${icon("arrow-right")}</button>`);
  }
  function filter() {
    const queue=main.querySelector(".queue");
    if(!queue?.querySelector("#find-request"))return;
    const terms=words.toLowerCase().trim().split(/\s+/);
    const matches=data.rows.filter(row=>{
      const name=[row.id,row.recipient,row.file,row.role].join(" ").toLowerCase();
      return groups[choice](row)&&terms.every(word=>name.includes(word));
    });
    const ids=new Set(matches.map(row=>row.id));
    const first=matches[0];
    const current=selected;
    if(first&&!ids.has(selected))selected=first.id;
    for(const button of queue.querySelectorAll(".request")){
      const id=button.dataset.id, active=ids.has(id)&&id===selected;
      button.hidden=!ids.has(id);
      button.classList.toggle("chosen",active);
      button.setAttribute("aria-pressed",String(active));
    }
    const count=queue.querySelector(".counter");
    const past=matches.filter(r=>r.history).length;
    count.textContent=(choice!=="all"||words.trim())?
      matches.length+" of "+data.rows.length+" shown":
      (matches.length-past)+" open / "+past+" past";
    queue.querySelector(".past").hidden=!past;
    queue.querySelector(".colhead").hidden=!first;
    queue.querySelector("#no-requests").hidden=!!first;
    const detail=main.querySelector("#trail");
    if(current!==selected)detail.outerHTML=trail();
    else detail.hidden=!first;
    proofAction();
  }
  function mount() {
    if(!data||locked||owner!==data.generation||batchSize!==data.rows.length||mode!=="list")reset();
    owner=locked?"":data?.generation||"";
    batchSize=locked?0:data?.rows.length||0;
    if(!data||locked||tab()!=="desk")return;
    const queue=main.querySelector(".queue");
    if(!queue||mode!=="list"){proofAction();return;}
    if(queue.querySelector(".queue-tools"))return;
    queue.querySelector(".counter").setAttribute("role","status");
    queue.querySelector(".sectionhead").insertAdjacentHTML("afterend",`
      <div class="queue-tools">
        <label class="find-box">${icon("search")}<input id="find-request" type="search" autocomplete="off"
          maxlength="120" placeholder="Search" aria-label="Find a request by ID, recipient, role or file"></label>
        <select id="filter-request" aria-label="Filter requests by review status">
          <option value="all">All requests</option><option value="missing">Missing proof</option>
          <option value="ready">Ready for counsel</option><option value="history">Prior disclosures</option>
          <option value="changed">Changed in preview</option>
        </select>
      </div>
      <div id="no-requests" hidden><p>No requests match these filters.</p>
        <button id="reset-filter" type="button" class="plain">Clear filters ${icon("undo-2")}</button></div>`);
    const input=queue.querySelector("#find-request"), menu=queue.querySelector("#filter-request");
    input.value=words;
    menu.value=choice;
    input.oninput=()=>{words=input.value;filter()};
    menu.onchange=()=>{choice=menu.value;filter()};
    input.onkeydown=event=>{
      if(event.key!=="Enter"||busy||locked)return;
      event.preventDefault();
      queue.querySelector(".chosen")?.click();
    };
    queue.querySelector("#reset-filter").onclick=()=>{
      reset();input.value=words;menu.value=choice;filter();input.focus();
    };
    filter();
  }

  function showProof(key) {
    const row=picked(), purpose=key==="purpose";
    const condition=purpose?"Confirm an evaluation need to know for this file.":
      "Verify written consent covering this recipient and file before the disclosure.";
    const caution=row.history?"This past disclosure will still need manual review.":
      purpose && row.after.missing.includes("closing")?"This request will still need proof of closing.":
      "Counsel must verify the facts before any release.";
    const nda=source("nda"), fragment=nda.fragments[purpose?2:0];
    openDialog(purpose?"Preview purpose evidence":"Preview prior consent",`
      <div class="proof-copy"><p class="note">${esc(row.id)} · ${dateLabel(row.date_on)}</p>
      <h3>${esc(row.recipient)}</h3><p class="muted">${esc(row.file)}</p>
      <p class="gap-top">${condition}</p>
      <blockquote>“${esc(fragment)}”</blockquote>
      <a class="plain" href="${esc(nda.url)}" target="_blank" rel="noopener noreferrer">
        ${esc(nda.section)} ${icon("external-link")}</a>
      <p class="note-box">${caution} Preview only.</p>
      <div class="form-end">${btn("close","Cancel","btn alt")}
      <button class="btn" id="confirm-proof" type="button">Preview for ${esc(row.id)} ${icon("arrow-right")}</button></div>
      </div>`);
    const submit=modal.querySelector("#confirm-proof");
    submit.onclick=async()=>{
      if(!data||locked||busy||row!==picked())return;
      const next=copy(data.trial);
      next[key]=[...new Set([...next[key],row.id])];
      busy=true;submit.disabled=true;
      const snapshot=data;
      const active=()=>!locked && modal.open && submit.isConnected && tab()==="desk" && data===snapshot;
      try{
        const result=await api("change","POST",{version:snapshot.version,action:"preview",evidence:next});
        if(!active() || result.generation!==snapshot.generation || result.version!==snapshot.version)return;
        data={...data,...result};
        reset();tick();
        if(locked)return;
        modal.close();render();showTrail();
      }catch(e){if(active())problem(e)}
      finally{busy=false;submit.disabled=false}
    };
  }
  main.addEventListener("click",event=>{
    const button=event.target.closest("[data-proof]");
    if(button&&data&&!locked&&!busy)showProof(button.dataset.proof);
  });
  new MutationObserver(()=>{
    if(modal.open&&modal.querySelector(".proof-copy"))modal.close();
    mount();
  }).observe(main,{childList:true});
  mount();
  return {reset};
})();

(() => {
  function inspect() {
    const report=claimResult;
    if(!data||locked||report?.corpus!=="commonpaper"||!report.review_cues?.length)return;
    const result=main.querySelector("#answer");
    if(!result?.querySelector(".terms-path")||result.querySelector(".cues"))return;
    const arm={graph:"Graph",hybrid:"Hybrid",dense:"Vector"}[contextArm];
    const outside=cue=>!cue.seen_by.includes(contextArm);
    const words=text=>new Set((text.toLowerCase().match(/[a-z]{4,}/g)||[])
      .map(w=>w.length>4?w.replace(/s$/,""):w));
    const query=words(claimText);
    const texts=report.passages.map(p=>words(p.text));
    const weights=new Map([...query].map(w=>[w,1/Math.max(1,texts.filter(set=>set.has(w)).length)]));
    const overlap=cue=>[...texts[cue.span]].reduce((sum,w)=>sum+(weights.get(w)||0),0);
    const entries=report.review_cues.slice().sort((a,b)=>overlap(b)-overlap(a)||Number(outside(b))-Number(outside(a)));
    const absent=entries.slice(1).filter(outside).length;
    function item(cue) {
      const p=report.passages[cue.span], offset=p.text.indexOf(cue.cue);
      const quote=esc(p.text.slice(0,offset))+"<mark>"+esc(cue.cue)+"</mark>"+esc(p.text.slice(offset+cue.cue.length));
      const connection=cue.via==="QUALIFIES"?
        "HydraDB · QUALIFIES → passage "+(cue.anchor+1):
        cue.span===cue.anchor?"In this passage":"Same section as passage "+(cue.anchor+1);
      return `<article class="cue" data-span="${cue.span}">
        <div class="cue-label"><strong>${esc(p.heading)}</strong>
          <span class="${outside(cue)?"hold":"muted"}">${outside(cue)?"Outside":"In"} ${arm} input</span></div>
        <p>${quote}</p>
        <div class="flex spread wrap">${termCitation(report,cue.span)}<small>${connection}</small></div>
      </article>`;
    }
    const label=absent?" · "+absent+" outside "+arm+" input":"";
    const others=entries.slice(1);
    const more=others.length?`<details>
      <summary>Review ${others.length} more ${others.length===1?"passage":"passages"}${label}</summary>
      ${others.map(item).join("")}</details>`:"";
    result.querySelector(".comparison").insertAdjacentHTML("beforebegin",`
      <section class="cues">
        <h3>Possible exceptions</h3>
        ${item(entries[0])}${more}
      </section>`);
  }
  new MutationObserver(inspect).observe(main,{childList:true,subtree:true});
  inspect();
})();
