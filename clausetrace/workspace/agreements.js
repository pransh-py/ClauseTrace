'use strict';
const $=id=>document.getElementById(id);
let key='', amendments=[], report, records, deadline=0, serial=0, busy=false;
const el=(tag,text,cls)=>{
  const n=document.createElement(tag);
  if(text!==undefined)n.textContent=text;
  if(cls)n.className=cls;
  return n;
};
const button=(text,handler,cls='plain')=>{
  const b=el('button',text,cls); b.type='button'; b.onclick=handler; return b;
};
function overview(open){
  if(key||busy)return;
  $('how').hidden=!open;
  $('picker').hidden=open;
  $('returnHome').hidden=!open;
  $('architecture').hidden=open;
  $('architecture').setAttribute('aria-expanded',String(open));
  $('demo').hidden=open;
  (open?$('architectureTitle'):$('architecture')).focus({preventScroll:true});
  window.scrollTo(0,0);
}
$('architecture').onclick=()=>overview(true);
$('returnHome').onclick=()=>overview(false);
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&!$('how').hidden)overview(false);
});
function openDocuments(date=false){
  if(!report||busy)return;
  if(!$('documents').open)$('documents').showModal();
  if(date)$('cutoff').focus();
}
function closeDocuments(){
  if($('documents').open)$('documents').close();
  $('drawerNote').textContent='';
}
$('manage').onclick=()=>openDocuments();
$('dateButton').onclick=()=>openDocuments(true);
$('closeDocuments').onclick=closeDocuments;
$('documents').addEventListener('click',e=>{
  if(e.target!==$('documents'))return;
  const r=e.target.getBoundingClientRect();
  if(e.clientX<r.left||e.clientY<r.top)closeDocuments();
});
function readingMode(change){
  closeDocuments();
  $('changeList').hidden=!change;
  $('backToChanges').hidden=change;
  $('backToChanges').textContent=report?.changes.length?'← All changes':'← Agreement';
  $('reading').className='';
  $('reading').removeAttribute('aria-busy');
}
function showDefault(){
  readingMode(true);
  $('reading').replaceChildren();
  if(report.changes.length)viewChange(report.changes.find(c=>c.status!=='future')||report.changes[0],false);
  else{
    $('changeList').hidden=true;
    group('Opening passages',report.clauses.slice(0,2).map(c=>c.id));
  }
}
$('backToChanges').onclick=()=>{
  if(busy)return;
  $('question').value='';resizeQuestion();
  showDefault();
  $('matter').scrollIntoView({block:'nearest'});
};
function headingFor(ch){
  const first=displayText(ch.version?.text||'').split('\n')[0];
  const heading=first.replace(/^[“"\s]*(?:section\s+|article\s+)?[0-9]+(?:\.[0-9]+)*[.)]?\s+/i,'').split(/[.:]/)[0].trim();
  if(first===heading||heading.length>39||heading.split(/\s+/).length>6||/\b(?:is|shall|must|means|agrees|will|may)\b/i.test(heading))return '';
  return heading;
}
function resizeQuestion(){
  const field=$('question');
  if(field.hidden)return;
  field.style.height='auto';
  field.style.height=Math.min(172,field.scrollHeight+2)+'px';
}
$('question').addEventListener('input',()=>{
  resizeQuestion();
  if($('reading').classList.contains('answerView'))$('reading').classList.add('editing');
});
$('question').addEventListener('keydown',e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){
    e.preventDefault();
    if(!busy)$('ask').requestSubmit();
  }
});
let clearFeedback;
function message(text,error=false){
  clearTimeout(clearFeedback);
  if(!error&&text==='Review ended.')clearFeedback=setTimeout(()=>message(''),4000);
  $('drawerNote').textContent=$('documents').open?text:'';
  $('feedback').textContent=text;
  $('feedback').classList.toggle('pending',busy&&!error&&!!text);
  $('feedback').classList.toggle('error',error);
}
let previewRound=0;
const displayText=text=>text.replace(/^[\t \u00a0|]+(?=\S)/gm,'').replace(/[\t \u00a0]+\|[\t \u00a0]+/g,'  ').replace(/\n{3,}/g,'\n\n').trim();
function resetPaper(){
  previewRound++;
  $('previewTabs').replaceChildren();
  $('previewBody').replaceChildren();
  $('previewPaper').hidden=true;
  $('folio').hidden=false;
}
function showPaper(){
  resetPaper();
  const files=[$('base').files[0],...amendments];
  if(!files[0])return;
  $('previewPaper').hidden=false;
  $('folio').hidden=true;
  const tabs=$('previewTabs'),body=$('previewBody');
  async function read(i){
    const file=files[i],round=++previewRound;
    for(const [j,b] of Array.from(tabs.children).entries())b.setAttribute('aria-pressed',String(i===j));
    body.replaceChildren();
    const name=el('strong',file.name);
    if(!/\.txt$/i.test(file.name)||file.size>8388608){
      body.append(name,el('p',Math.ceil(file.size/1024).toLocaleString()+' KB'));
      return;
    }
    try{
      const value=await file.text();
      if(round===previewRound){body.textContent=displayText(value);body.scrollTop=0}
    }catch{
      if(round===previewRound)body.append(name);
    }
  }
  files.forEach((file,i)=>{
    const tab=button(i?'Amendment '+i:'Original',()=>read(i),'');
    tab.title=file.name;tabs.append(tab);
  });
  read(files.length-1);
  tabs.scrollLeft=tabs.scrollWidth;
}
function names(){
  $('selection').hidden=!$('base').files.length;
  if(!$('picker').hidden)showPaper();
  $('filename').textContent=$('base').files[0]?.name||'Choose NDA';
  $('names').replaceChildren();
  amendments.forEach((f,i)=>{
    const li=el('li'),remove=button('Remove',()=>{amendments.splice(i,1);names()});
    remove.setAttribute('aria-label','Remove '+f.name);
    li.append(el('span',f.name),remove);
    $('names').append(li);
  });
  $('start').disabled=busy||!$('base').files.length;
}
$('choose').onclick=()=>$('base').click();
$('add').onclick=()=>$('changes').click();
$('base').onchange=names;
$('changes').onchange=e=>{
  amendments.push(...e.target.files);
  e.target.value='';
  names();
};
function tick(){
  if(!key)return;
  const secs=Math.ceil((deadline-Date.now())/1000);
  if(secs<=0){end(false,'Review expired.');return;}
  $('remaining').hidden=false;
  $('remaining').textContent=Math.floor(secs/60)+':'+String(secs%60).padStart(2,'0');
}
setInterval(tick,1000);
async function api(body,method='POST',token=key){
  const headers={'X-ClauseTrace':'1','Content-Type':'application/json'};
  if(token)headers['X-Workspace']=token;
  const res=await fetch('/api/agreements',{method,headers,cache:'no-store',keepalive:method==='DELETE',
    body:body===undefined?undefined:JSON.stringify(body)});
  const obj=await res.json();
  if(!res.ok)throw Object.assign(new Error(obj.detail||'Request failed.'),{status:res.status});
  return obj;
}
function clear(keep){
  closeDocuments();
  $('architecture').hidden=false;$('architecture').setAttribute('aria-expanded','false');
  $('how').hidden=true;$('returnHome').hidden=true;
  closeSource();
  $('docList').replaceChildren();$('asOf').textContent='';
  $('reading').className='';$('reading').removeAttribute('aria-busy');
  $('question').style.height='';
  Impact.clear();
  key=''; report=null; records=null; busy=false;
  $('remaining').hidden=true;
  $('end').hidden=true; $('demo').hidden=false; $('reviewView').hidden=true;
  $('picker').hidden=false; $('ask').reset(); setMode(); $('period').reset(); $('filter').value='';
  for(const id of ['dates','warnings','timeline','index','reading','remaining','matter','topics'])$(id).replaceChildren();
  if(!keep){amendments=[];$('files').reset()}
  document.querySelector('.privacy').open=false;
  $('catalog').open=false; $('obligations').open=false;
  toggle(false); names();
}
async function end(keep=false,note='Review ended.'){
  const token=key,round=++serial;
  clear(keep);
  message(token?'Closing review…':'');
  if(token){
    try{
      const result=await api(undefined,'DELETE',token);
      if(round===serial)message(result.cleanup?note:'Access ended. Cleanup pending.');
    }catch(e){if(round===serial)message(e.status===401?'Review closed.':'Cleanup status unavailable.',true)}
  }
}
$('end').onclick=()=>end();
$('edit').onclick=()=>{
  if(report.impact?.length&&!confirm('Changing files ends this review and clears all tracked requests. To keep them, use Add amendment. Continue?'))return;
  end(true,'Select the files to include in the new review.');
};
$('append').onclick=()=>{if(Impact.ready())$('more').click()};
$('more').onchange=()=>{
  const extra=[...$('more').files];$('more').value='';
  if(!extra.length||!Impact.ready())return;
  const files=[$('base').files[0],...amendments,...extra];
  if(files.length>12||files.some(f=>f.size>8388608)||files.reduce((s,f)=>s+f.size,0)>17*1048576){
    message('Choose up to 12 files, 8 MiB each and 17 MiB total.',true);return;
  }
  run('Linking the new wording and rechecking requests…',async()=>({extend:await Promise.all(files.map(fileData))}),data=>{
    amendments.push(...extra);names();render(data);
  });
};
window.addEventListener('pagehide',()=>end());
window.addEventListener('pageshow',e=>{if(e.persisted)clear(false)});
function toggle(flag){
  busy=flag;
  for(const id of ['dateButton','manage','backToChanges','architecture'])$(id).disabled=flag;
  if(!flag)$('feedback').classList.remove('pending');
  for(const f of ['files','ask','period']) for(const field of $(f).elements)field.disabled=flag;
  $('edit').disabled=flag;$('append').disabled=flag;
  for(const field of document.querySelectorAll('#impact button,#includeFiles button'))field.disabled=flag;
  if(!flag)setMode();
  $('start').disabled=flag||!$('base').files.length;
}
function fileData(file){
  return new Promise((resolve,reject)=>{
    const reader=new FileReader();
    reader.onerror=()=>reject(new Error('Unable to read this file.'));
    reader.onload=()=>resolve({name:file.name,data:reader.result.split(',')[1]});
    reader.readAsDataURL(file);
  });
}
async function run(text,prepare,finish){
  if(busy)return;
  const round=++serial;
  toggle(true);message(text);
  try{
    if(!key){
      const start=await api({});
      if(round!==serial){await api(undefined,'DELETE',start.key);return}
      key=start.key;deadline=Date.now()+start.seconds*1000;
      $('architecture').hidden=true;$('end').hidden=false;$('demo').hidden=true;tick();
    }
    const payload=await prepare();
    if(round!==serial)return;
    const data=await api(payload);
    if(round!==serial)return;
    deadline=Date.now()+data.seconds*1000;
    tick();if(round!==serial)return;message('');finish(data);
  }catch(e){
    if(round!==serial)return;
    if(report&&$('reading').hasAttribute('aria-busy'))showDefault();
    if(!report||[401,503].includes(e.status)||!e.status)await end(e.status===422);
    if(serial===round||serial===round+1)message(e.status?e.message:'The review service is unavailable.',true);
  }finally{
    if(round===serial)toggle(false);
  }
}
$('files').onsubmit=e=>{
  e.preventDefault();
  const files=[$('base').files[0],...amendments];
  if(files.length>12||files.some(f=>f.size>8388608)||files.reduce((s,f)=>s+f.size,0)>17*1048576){
    message('Choose up to 12 files, 8 MiB each and 17 MiB total.',true);return;
  }
  run('Reading documents and linking clauses…',async()=>({documents:await Promise.all(files.map(fileData))}),render);
};
$('period').onsubmit=e=>{
  e.preventDefault();
  const dates=[...$('dates').querySelectorAll('input')].map(n=>n.value||null);
  run('Checking dates…',()=>({as_of:$('cutoff').value,dates}),render);
};
function source(parent,id){
  const c=records.get(id);
  if(!c)return;
  const item=el('div',undefined,'source');
  const name=report.documents[c.doc].name;
  const coords=[name, c.section?'§ '+c.section+(c.source_section?' (original § '+c.source_section+')':''):'',name.toLowerCase().endsWith('.pdf')?'p. '+c.page:'',
    c.status].filter(Boolean);
  item.append(el('p',coords.join('  /  '),'ref'));
  if(c.status==='active'&&c.live_text&&c.live_text!==c.text&&c.changed_fragments){
    item.append(el('blockquote',c.live_text));
    const original=el('details');
    original.append(el('summary','Original excerpt'),el('blockquote',c.text));
    item.append(original);
  }else item.append(el('blockquote',c.text));
  for(const ref of c.references)if(records.has(ref)){
    item.append(button('See '+sectionName(records.get(ref)),()=>inspect(ref)));
  }
  parent.append(item);
}
function group(title,ids,open=true){
  if(!ids.length)return;
  const box=el('details');
  box.open=open;
  box.append(el('summary',title+' ('+ids.length+')'));
  ids.forEach(id=>source(box,id));
  $('reading').append(box);
}
function inspect(id){
  if(!records.has(id)||busy)return;
  const c=records.get(id);
  readingMode(false);
  $('reading').replaceChildren();
  source($('reading'),id);
  for(const ch of report.changes){
    if(ch.previous.includes(id)||ch.passages.includes(id)){
      $('reading').append(button('Compare versions',()=>viewChange(ch)));
    }
  }
  if(c.changed_by)$('reading').append(button('Open replacement',()=>inspect(c.changed_by)));
  $('reading').focus();
}
function showIndex(){
  const q=$('filter').value.toLowerCase();
  const list=$('index');list.replaceChildren();
  for(const c of report.clauses){
    if(![c.id,c.text,c.section].join(' ').toLowerCase().includes(q))continue;
    const b=button(sectionName(c)+' · '+displayText(c.text).slice(0,82)+(c.text.length>82?'…':''),()=>inspect(c.id),'');
    list.append(b);
  }
  if(!list.childElementCount)list.append(el('p','No matches.'));
}
$('filter').oninput=showIndex;
function showVersion(ch,open){
  const version=ch.version;
  if(!version||!version.text||version.scope==='related instruction')return;
  const details=el('details');
  details.open=open;
  const period=ch.valid_until?' until '+readableDate(ch.valid_until):'';
  details.append(el('summary','Wording from '+readableDate(ch.date)+period));
  if(ch.caution)details.append(el('p',ch.caution,'muted'));
  const quote=el('blockquote');
  quote.style.whiteSpace='pre-wrap';
  const ids=new Set();
  for(const part of version.pieces){
    const c=records.get(part.id);
    if(!c)return;
    const words=Array.from(c.text).slice(part.start-c.start,part.end-c.start).join('');
    const fragment=el('span',words);
    fragment.title=report.documents[c.doc].name+' · '+sectionName(c);
    if(ch.passages.includes(part.id)&&ch.kind==='modifies')fragment.style.backgroundColor='#f4efb8';
    quote.append(document.createTextNode(part.join),fragment);
    ids.add(part.id);
  }
  details.append(quote);
  for(const id of ids)details.append(button(sectionName(records.get(id)),()=>inspect(id)));
  $('reading').append(details);
}
const readableDate=iso=>iso?new Date(iso+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}):'';
const sectionName=c=>c?.section?'Section '+c.section:'Passage';
function changedWords(before,after){
  const content=c=>displayText(c.text)
    .replace(/^section\s+\S+\s+is\s+(?:hereby\s+)?replaced\b[^:]{0,90}following:\s*/i,'')
    .replace(/^Section\s+\S+\.\s+(?:[A-Z][a-z]+\.\s+)?/,'');
  const [a,b]=[before,after].map(c=>content(c).split(/\s+/));
  let left=0,right=0;
  const end=Math.min(a.length,b.length);
  while(left<end&&a[left]===b[left])left++;
  while(right<end-left&&a[a.length-right-1]===b[b.length-right-1])right++;
  const common=left+right;
  if(common<8||common===end||Math.max(a.length,b.length)-common>10)return;
  if(right&&/^(?:years?|months?|weeks?|days?|hours?|minutes?)\b/i.test(a[a.length-right]))right--;
  return [a,b].map(words=>words.slice(left,words.length-right).join(' '));
}
function comparison(ch,match){
  if(ch.kind!=='replaces'||ch.status!=='applied'||ch.caution)return;
  const pairs=[];
  for(const id of ch.passages){
    const after=records.get(id);
    if(!after?.section||after.status!=='active'||after.changed_fragments)continue;
    for(const prior of ch.previous){
      const before=records.get(prior);
      if(before?.section!==after.section||before.status!=='superseded'||before.changed_fragments)continue;
      const phrases=changedWords(before,after);
      if(phrases)pairs.push({before,after,phrases});
    }
  }
  const unique=pairs.filter(p=>pairs.filter(q=>q.after.section===p.after.section).length===1);
  const pair=match?unique.find(p=>p.after.id===match):unique.length===1?unique[0]:null;
  if(!pair)return;
  const box=el('div',undefined,'revisionPair');
  [pair.before,pair.after].forEach((c,i)=>{
    const b=button('',()=>inspect(c.id),'');
    const doc=report.documents[c.doc];
    b.append(el('small',sectionName(c)+' · '+doc.name),el('strong',pair.phrases[i]));
    box.append(b);
  });
  return box;
}
function passageText(value){
  const quote=el('p',undefined,'directText');
  const words=displayText(value);
  const highlights=/\b(?:[a-z-]+\s+\(\d+\)|\d+)\s+(?:business\s+|calendar\s+)?(?:days?|years?|hours?|months?|weeks?)\b|\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}\b/gi;
  let cursor=0;
  for(const hit of words.matchAll(highlights)){
    quote.append(words.slice(cursor,hit.index),el('mark',hit[0]));
    cursor=hit.index+hit[0].length;
  }
  quote.append(words.slice(cursor));
  return quote;
}
function viewChange(ch,focus=true){
  readingMode(true);
  for(const [i,b] of [...$('timeline').children].entries())b.setAttribute('aria-pressed',report.changes[i]===ch);
  $('reading').replaceChildren(el('h2',headingFor(ch)||(ch.target?'Section '+ch.target:ch.kind==='supplements'?'Supplement':'Unresolved amendment')));
  const txt=ch.reason||({applied:report.documents[ch.doc].name,future:'Takes effect after the review date'})[ch.status];
  $('reading').append(el('p',[readableDate(ch.date),txt].filter(Boolean).join(' · '),'muted'));
  if(ch.date_quote)$('reading').append(el('blockquote',ch.date_quote));
  if(ch.substitution)$('reading').append(el('p','“'+ch.substitution.before+'” → “'+ch.substitution.after+'”','result'));
  const pair=comparison(ch);
  if(pair)$('reading').append(pair);
  showVersion(ch,ch.kind==='modifies');
  group('Amendment',ch.passages,!pair);
  group('Earlier wording',ch.previous,!pair);
  if(ch.candidate)group('Possible match · verify manually',[ch.candidate]);
  if(focus)$('reading').focus();
}
function render(data){
  resetPaper();
  report=data;records=new Map(data.clauses.map(c=>[c.id,c]));
  $('picker').hidden=true;$('reviewView').hidden=false;
  $('matter').textContent=data.documents[0].name.replace(/\.(txt|pdf|docx)$/i,'');
  $('cutoff').value=data.as_of;
  $('asOf').textContent='As of '+readableDate(data.as_of);
  $('docList').replaceChildren();
  $('dateButton').setAttribute('aria-label','Change review date. '+$('asOf').textContent);
  for(const id of ['warnings','timeline','dates','reading'])$(id).replaceChildren();
  $('dateDetails').open=false;
  data.documents.forEach((doc,i)=>{
    const docRow=el('div');
    docRow.append(el('strong',doc.name),el('small',readableDate(doc.effective)||'Date unconfirmed'));
    $('docList').append(docRow);
    const label=el('label',doc.name),field=el('input');
    field.type='date';field.id='date'+i;label.htmlFor=field.id;
    if(doc.basis==='entered')field.defaultValue=doc.effective;
    const hint=doc.basis==='unknown'?'Set a date to confirm timing.':doc.basis==='suggested'?
      'Possible date · '+doc.effective+' · Confirm below.':doc.basis==='entered'?'Entered for this review':'From the document · '+doc.effective;
    if(['suggested','unknown'].includes(doc.basis))$('dateDetails').open=true;
    $('dates').append(label,el('p',hint),field);
    if(doc.date_quote)$('dates').append(el('p',doc.date_quote));
  });
  data.warnings.forEach(w=>{
    const line=el('p',w);
    for(const id of w.match(/\bC\d+\b/g)||[])if(records.has(id)){
      line.append(button('Open '+id,()=>inspect(id)));
    }
    $('warnings').append(line);
  });
  if(data.excluded.length)$('warnings').append(el('p',data.excluded.length+' amendment'+(data.excluded.length===1?'':'s')+' excluded from this review.'));
  if($('dateDetails').open)$('warnings').append(button('Review effective dates',()=>openDocuments(true)));
  for(const ch of data.changes){
    const b=button('',()=>viewChange(ch),'');
    const action=({replaces:'Replaced',adds:'Added',modifies:'Modified',deletes:'Deleted'})[ch.kind]||ch.kind;
    const state=ch.status==='applied'?action:ch.status;
    const name=ch.target?'Section '+ch.target+(ch.destination?' → '+ch.destination:''):ch.kind==='supplements'?'Supplement':'Check amendment';
    b.append(el('strong',name),el('small',state));
    if(ch.status!=='applied'||data.documents.length>2)b.append(el('small',readableDate(ch.date)||'Undated'));
    if(data.documents.length>2||ch.status!=='applied')b.append(el('small',data.documents[ch.doc].name));
    $('timeline').append(b);
  }
  $('topics').replaceChildren();
  for(const field of ['notices','disclosures']){
    const ids=data[field];
    const title=field==='notices'?'Notice references':'Disclosure references';
    const show=button(title+' ('+ids.length+')',()=>{
      readingMode(false);
      $('reading').replaceChildren();
      group(title,ids);
      $('reading').focus();
    });
    show.disabled=!ids.length;
    $('topics').append(show);
  }
  Impact.render(data);
  showIndex();
  showDefault();
  resizeQuestion();
}
function setMode(){
  const mode=$('mode').value;
  $('recipientFields').hidden=mode!=='request';
  $('ask').querySelector('button[type=submit]').textContent=mode==='request'?'Check and track':mode==='claim'?'Check':'Ask';
  for(const id of ['who','what','why'])$(id).required=mode==='request';
  $('question').hidden=mode==='request';
  $('question').placeholder=mode==='claim'?'Enter a statement to check':'Ask a question about this agreement';
  $('question').required=mode!=='request';
  $('question').disabled=mode==='request';
  const label=document.querySelector('#ask>label');
  label.htmlFor=mode==='request'?'who':'question';
  label.textContent=mode==='request'?'Review a file request':mode==='claim'?'Check a statement':'Ask about the agreement';
}
$('mode').onchange=setMode;
function closeSource(){
  $('sourceViewer').close();
  $('sourceText').replaceChildren();
  $('sourceHeading').textContent='';
}
function readSource(id){
  const clause=records.get(id);
  if(!clause)return;
  const doc=report.documents[clause.doc];
  const heading=[doc.name,clause.section?'§ '+clause.section:''].filter(Boolean);
  if(/\.pdf$/i.test(doc.name))heading.push('p. '+clause.page);
  $('sourceHeading').textContent=heading.join(' · ');
  const info=[readableDate(doc.effective),clause.status==='active'?'':clause.status].filter(Boolean);
  $('sourceText').replaceChildren(el('p',info.join(' · '),'muted'),el('blockquote',displayText(clause.text)));
  $('sourceViewer').showModal();
}
$('closeSource').onclick=closeSource;
$('sourceViewer').oncancel=closeSource;
function sourcePath(ids){
  const route=el('ol',undefined,'sourcePath');
  for(const id of ids){
    const c=records.get(id);
    if(!c)return;
    const change=report.changes.find(ch=>ch.instruction===id);
    const label=change?.target?'Amendment to section '+change.target:
      (c.doc?'Amended ':'Original ')+sectionName(c).toLowerCase();
    const step=el('li');
    step.append(button(label,()=>readSource(id)));
    route.append(step);
  }
  return route;
}
function showAnswer(panel,result){
  panel.className='answerView';
  const main=el('div',undefined,'answerBody');
  const refs=el('aside',undefined,'answerSources');
  panel.append(main,refs);
  const answer=el('section',undefined,'directAnswer');
  const date=readableDate(result.as_of);
  const status=result.selection==='needs_review'?'Unresolved amendment · ':result.selection==='provisional'?'Check the wording · ':result.selected?'':'No direct answer · ';
  if(status)answer.append(el('p',status+'As of '+date,'ref'));
  const selected=result.citations[0]?.sources;
  for(const [i,b] of [...$('timeline').children].entries()){
    const ch=report.changes[i];
    if(ch)b.setAttribute('aria-pressed',result.changes.includes(ch.instruction));
  }
  if(result.selection==='grounded'&&selected?.length===1){
    const change=report.changes.find(ch=>result.changes.includes(ch.instruction)&&ch.passages.includes(selected[0].id));
    const pair=change&&comparison(change,selected[0].id);
    if(pair)answer.append(pair);
  }
  const quote=passageText(result.answer);
  if(result.answer.length<52)quote.classList.add('shortAnswer');
  answer.append(quote);
  main.append(answer);
  for(const warning of result.warnings)main.append(el('p',warning,'answerCaution'));
  for(const candidate of result.review_excerpts||[]){
    const doc=report.documents[candidate.file-1];
    const box=el('details',undefined,'boundText');
    box.open=result.selection==='needs_review';
    box.append(el('summary',['Unconfirmed',doc.name,candidate.date||'Date unconfirmed',candidate.id].join(' · ')),
      el('blockquote',candidate.text),
      button('Open full passage',()=>inspect(candidate.id)));
    main.append(box);
  }
  const ids=new Set();
  if(result.citations.length)refs.append(el('h3','Sources'));
  for(const citation of result.citations){
    const block=el('div',undefined,'boundText');
    for(const p of citation.sources)ids.add(p.id);
    if(!result.answer.includes(citation.text)){
      const line=el('blockquote');
      const wording=displayText(citation.text);
      const start=wording.indexOf(result.answer);
      if(start>=0){
        line.append(wording.slice(0,start),el('mark',result.answer),wording.slice(start+result.answer.length));
      }else line.textContent=wording;
      main.append(line);
    }
    const links=el('div',undefined,'boundLinks');
    const seen=new Set();
    for(const p of citation.sources){
      if(seen.has(p.id))continue;
      seen.add(p.id);
      const doc=report.documents[p.file-1];
      const identity=[doc.name,p.section?'§ '+p.section:'',/\.pdf$/i.test(doc.name)?'p. '+p.page:''].filter(Boolean).join(' · ');
      const item=el('details');
      item.append(el('summary',identity));
      for(const part of citation.sources.filter(part=>part.id===p.id)){
        item.append(el('blockquote',displayText(part.text)));
      }
      item.append(button('Open full passage',()=>inspect(p.id)));
      const row=result.path.find(r=>r.id===p.id&&r.via.length>1&&r.via.at(-1)===p.id);
      const route=row&&sourcePath(row.via);
      if(route)links.append(route);
      links.append(item);
    }
    block.append(links);
    refs.append(block);
  }
  for(const ch of report.changes){
    if(!result.changes.includes(ch.instruction))continue;
    const change=el('details');
    const title=ch.target?'Compare versions of section '+ch.target:'Compare versions';
    change.append(el('summary',title));
    if(ch.previous.length)change.append(el('h3','Earlier wording'));
    for(const id of ch.previous)source(change,id);
    change.append(el('h3','Amendment'));
    for(const id of ch.passages)source(change,id);
    refs.append(change);
  }
  const trail=el('details');
  trail.append(el('summary','How the passages connect'));
  const listed=new Set();
  for(const row of result.path){
    if(listed.has(row.id))continue;
    listed.add(row.id);
    const route=sourcePath(row.via);
    if(route)trail.append(route);
    if(row.relations.length)trail.append(el('p',row.relations.join(' · '),'ref'));
    if(!ids.has(row.id))source(trail,row.id);
  }
  if(listed.size)refs.append(trail);
  if(!refs.childElementCount)refs.remove();
  panel.focus({preventScroll:true});
  if(matchMedia('(max-width:950px)').matches||panel.getBoundingClientRect().top>innerHeight-140)panel.scrollIntoView({block:'start'});
}
$('ask').onsubmit=e=>{
  e.preventDefault();
  if($('cutoff').value!==report.as_of||[...$('dates').querySelectorAll('input')].some(n=>n.value!==n.defaultValue)){
    openDocuments(true);message('Apply your date changes before asking a question.',true);return;
  }
  const request=$('mode').value==='request';
  const question=request?'What disclosure restrictions, exceptions and consent requirements apply to sharing '+$('what').value+
    ' with '+$('who').value+' for '+$('why').value+'?':$('question').value;
  const payload=request?{track:Impact.fields()}:{question,mode:$('mode').value};
  readingMode(false);
  $('reading').setAttribute('aria-busy','true');
  $('reading').replaceChildren(el('p','Checking the agreement…','working'));
  run('',()=>payload,result=>{
    if(result.snapshot)render(result.snapshot);
    readingMode(false);
    const panel=$('reading');
    if(result.reader?.method==='evidence-v2'){
      panel.replaceChildren();
      showAnswer(panel,result);
      return;
    }
    panel.replaceChildren(el('h2',result.label));
    if(request){
      report.impact=result.impact;
      Impact.queue(result.tracked);
      panel.append(el('p',question,'result'),el('p','For counsel to verify. No access is granted.','muted'));
    }
    if(result.selection==='retrieval')panel.append(el('p','The reader abstained. This passage came from the disclosure search.','muted'));
    if(result.selected)source(panel,result.selected);
    else {
      const near=request?null:result.path[0];
      if(near){
        panel.append(el('p','Closest match · verify manually','muted'));
        source(panel,near.id);
      }else panel.append(el('p','No matching clause was identified. Verify the original document.','muted'));
    }
    const shown=new Set([result.selected,...(result.support||[])]);
    for(const path of result.support_paths||[]){
      panel.append(el('p',path.relation+' · '+path.via.join(' → '),'ref'));
      source(panel,path.id);
    }
    for(const ch of report.changes){
      if(!result.changes.includes(ch.instruction))continue;
      showVersion(ch,!!result.selected&&!ch.valid_until&&ch.kind==='modifies');
      group(ch.kind==='supplements'?'Supplement':'Change to § '+(ch.target||'?'),ch.passages.filter(i=>!shown.has(i)),ch.passages.length<7);
      group('Earlier wording',ch.previous.filter(i=>!shown.has(i)),true);
    }
    if(request)group('Other disclosure references',report.disclosures.filter(k=>!shown.has(k)),false);
    const trail=el('details');
    trail.open=false;
    trail.append(el('summary','Related passages'));
    for(const row of result.path){
      trail.append(el('p',row.via.join(' → '),'ref'));source(trail,row.id);
    }
    panel.append(trail);
    if(request){Impact.reset();$('impact').focus()}else panel.focus();
  });
};
clear(false);
