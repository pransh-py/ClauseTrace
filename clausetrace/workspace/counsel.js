"use strict";

(() => {
  const scope=evidence=>[
    "Closing filing "+(evidence.closing?"included":"excluded"),
    "Purpose "+(evidence.purpose.join(", ")||"none"),
    "Consent "+(evidence.consent.join(", ")||"none")
  ].join(" · ");
  const changes={
    lost:"Back to review", newly_ready:"Newly ready", basis:"Basis changed",
    historical:"Prior evidence changed", evidence:"Evidence changed", unchanged:""
  };

  function instruction(item) {
    if(item.group==="history"){
      return "Check what was in force at the time of the share. Verify any earlier consent separately.";
    }
    if(item.route==="Prior written consent")return "Verify prior written consent for this file, recipient and date.";
    if(item.group==="ready")return "Verify the full terms, identity, scope and duties before sharing.";
    if(item.missing.includes("late"))return "The filing came later. Check for separate written consent before any disclosure.";
    const steps={
      purpose:"confirm the evaluation purpose",role:"verify the recipient category or prior consent",
      closing:"obtain the completion filing"
    };
    const next=item.missing.map(k=>steps[k]).filter(Boolean).join(" and ");
    return next?next[0].toUpperCase()+next.slice(1)+".":"Inspect the full agreement.";
  }

  function entry(row) {
    const changed=changes[row.change];
    const previous=changed?`<p class="note-previous">Previously ${esc(row.previous_label)} ·
      ${esc(row.previous_route)} ${[...new Set(row.previous_refs)].map(i=>"["+i+"]").join(" ")}</p>`:"";
    const chain=steps=>steps.map(step=>{
      const text=step.state==="match"?step.title:step.title+" · "+step.detail;
      return `<span class="note-step ${step.state}">${esc(text)}${step.ref?" ["+step.ref+"]":""}</span>`;
    }).join(" → ");
    const path=chain(row.steps);
    const alternate=row.alternative_steps.length?
      `<p class="note-other"><b>Separate representative check</b> · ${chain(row.alternative_steps)}</p>`:"";
    const basis=row.route==="Prior written consent"?path:"Representative · "+path;
    const scenario=row.assumptions.map(item=>item==="purpose"?"evaluation need":"prior written consent");
    const state=row.group==="history"?"alert":row.group==="ready"?"good":"hold";
    return `<article data-matter="${esc(row.id)}" data-group="${row.group}">
      <div class="matter-head"><strong>${esc(row.id)} · ${esc(row.recipient)}</strong>
        <span class="${state}">${esc(row.label)}</span></div>
      <p class="note-file">${esc(row.file)} · ${esc(row.role)} · ${dateLabel(row.date_on)}</p>
      ${changed?' <b class="note-change">'+changed+'</b>':""}
      ${previous}
      <p class="note-current">${basis}</p>
      ${alternate}
      ${scenario.length?"<p>Assumed for this request · "+scenario.join(" and ")+"</p>":""}
      <p class="note-next">${instruction(row)}</p>
    </article>`;
  }

  function paper(note) {
    const heading=(note.preview?"Preview against revision ":"Saved revision ")+note.version;
    const items=note.requests;
    const group=(key,title)=>{
      const rows=items.filter(r=>r.group===key);
      return rows.length?`<section class="note-group"><h3>${title} · ${rows.length}</h3>${rows.map(entry).join("")}</section>`:"";
    };
    const refs=note.citations.map((c,i)=>`<li>
        <a class="note-ref" href="${esc(c.url)}" rel="noopener noreferrer" target="_blank">
          [${i+1}] ${esc(c.title)} · ${esc(c.section)} ${icon("external-link")}</a>
        <p>“${esc(c.text)}”</p>
        <div class="printed-source">SelfGraph ${esc(c.version)} · Excerpt [${c.range.join(", ")})<br>SHA-256 ${esc(c.digest)}</div>
        <details class="note-version"><summary>Source version and excerpt bounds</summary>
          <code>${esc(c.version)}</code><br>Characters [${c.range.join(", ")}) in the selected exhibit text
          <br>SHA-256 <code>${esc(c.digest)}</code></details>
      </li>`).join("");
    const previous=note.compared_to===null?"":
      `<p>Revision ${note.compared_to} · ${esc(scope(note.saved))}</p>`;
    const basis=items.filter(r=>r.change==="basis").map(r=>r.id);
    const delta=note.compared_to===null?"":
      `<p class="note-movement">${note.newly_ready.length} newly ready · ${note.lost.length} back to review${basis.length?
        " · Basis changed for "+esc(basis.join(", ")):""}</p>`;
    return `<div class="counsel-paper">
      <div class="note-intro">
        <h2>Calpine sale · ${heading}</h2>
        <p class="note-tally">${note.ready} of ${note.active} open requests ready for counsel</p>
        ${delta}
        <p class="note-disclosure">Fictional requests on selected public excerpts. No access granted. A lawyer must verify the complete file.</p>
        <div class="note-assumptions">${previous}<p><b>${note.preview?"Preview":"Revision "+note.version}</b> · ${esc(scope(note.trial))}</p></div>
      </div>
      ${group("missing","Proof needed")}
      ${group("history","Prior disclosure · manual review")}
      ${group("ready","Ready for counsel")}
      <section class="note-sources"><h3>Source excerpts</h3>
        <ol>${refs}</ol>
      </section></div>`;
  }

  function removePrintCopy() { document.getElementById("print-note-copy")?.remove(); }
  window.addEventListener("afterprint",removePrintCopy);
  modal.addEventListener("close",()=>{
    removePrintCopy();
    if(!modal.open&&modal.querySelector(".counsel-paper,.proof-copy,.brief"))modal.replaceChildren();
  });
  new MutationObserver(()=>{
    removePrintCopy();
    if(modal.open&&modal.querySelector(".counsel-paper"))modal.close();
  }).observe(main,{childList:true});

  async function prepare(button) {
    if(!data||locked||busy||!modal.open)return;
    busy=true;button.disabled=true;
    const snapshot=data, evidence=copy(data.trial), printing=button.id==="print-note";
    try {
      const {brief}=await update("brief",{evidence});
      if(!modal.open||!button.isConnected||data!==snapshot||locked)return;
      const content=paper(brief);
      if(printing){
        if(content!==button._shownNote)throw Error("The review has changed. Reopen the counsel note.");
        removePrintCopy();
        const sheet=document.createElement("article");
        sheet.id="print-note-copy";sheet.innerHTML=content;
        document.body.append(sheet);
        window.print();
      }else{
        openDialog("Counsel note",`<div class="note-controls">
          <p class="note">All requests. Copies persist after the session ends.</p>
          <button class="btn" id="print-note" type="button">${icon("file-text")} Print or save PDF</button>
        </div>${content}`);
        const print=modal.querySelector("#print-note");
        print._shownNote=content;
        print.focus({preventScroll:true});
      }
    }catch(e){
      removePrintCopy();
      if(locked||!modal.open||!button.isConnected)return;
      openDialog("Counsel note withheld",
        '<p>We could not verify the current review. Reopen the saved revision before preparing a new copy. Unsaved assumptions will be cleared.</p>'+
        '<div class="form-end"><button id="refresh-note" class="btn" type="button">Reload saved review</button></div>');
      problem(e);
      const refresh=modal.querySelector("#refresh-note");
      refresh.onclick=()=>{modal.close();void boot(false)};
      refresh.focus({preventScroll:true});
    }
    finally{button.disabled=false;busy=false}
  }
  modal.addEventListener("click",event=>{
    const button=event.target.closest("#prepare-note,#print-note");
    if(button)void prepare(button);
  });
})();
