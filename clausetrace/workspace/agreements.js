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
function message(text,error=false){
  $('feedback').textContent=text;
  $('feedback').classList.toggle('error',error);
}
function names(){
  $('filename').textContent=$('base').files[0]?.name||'PDF, DOCX or TXT · 8 MiB per file';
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
  Impact.clear();
  key=''; report=null; records=null; busy=false;
  $('remaining').hidden=true;
  $('end').hidden=true; $('demo').hidden=false; $('reviewView').hidden=true;
  $('picker').hidden=false; $('ask').reset(); setMode(); $('period').reset(); $('filter').value='';
  for(const id of ['dates','warnings','timeline','index','reading','remaining','matter','topics'])$(id).replaceChildren();
  if(!keep){amendments=[];$('files').reset()}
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
      $('end').hidden=false;$('demo').hidden=true;tick();
    }
    const payload=await prepare();
    if(round!==serial)return;
    const data=await api(payload);
    if(round!==serial)return;
    deadline=Date.now()+data.seconds*1000;
    tick();if(round!==serial)return;message('');finish(data);
  }catch(e){
    if(round!==serial)return;
    if(!report||[401,503].includes(e.status)||!e.status)await end(e.status===422);
    if(serial===round||serial===round+1)message(e.status?e.message:'The local service is unavailable.',true);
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
    id+' · '+c.status].filter(Boolean);
  item.append(el('p',coords.join('  /  '),'ref'));
  if(c.status==='active'&&c.live_text&&c.live_text!==c.text&&c.changed_fragments){
    item.append(el('blockquote',c.live_text));
    const original=el('details');
    original.append(el('summary','Original excerpt'),el('blockquote',c.text));
    item.append(original);
  }else item.append(el('blockquote',c.text));
  for(const ref of c.references)if(records.has(ref)){
    item.append(button('See '+ref,()=>inspect(ref)));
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
  const c=records.get(id);
  $('reading').replaceChildren();
  source($('reading'),id);
  for(const ch of report.changes){
    if(ch.previous.includes(id)||ch.passages.includes(id)){
      $('reading').append(button('Compare '+ch.instruction,()=>viewChange(ch)));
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
    const b=button(c.id+' · '+c.text.slice(0,82)+(c.text.length>82?'…':''),()=>inspect(c.id),'');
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
  const period=ch.valid_until?' until '+ch.valid_until:'';
  details.append(el('summary','§ '+ch.target+' · wording from '+ch.date+period));
  if(ch.caution)details.append(el('p',ch.caution,'muted'));
  const quote=el('blockquote');
  quote.style.whiteSpace='pre-wrap';
  const ids=new Set();
  for(const part of version.pieces){
    const c=records.get(part.id);
    if(!c)return;
    const words=Array.from(c.text).slice(part.start-c.start,part.end-c.start).join('');
    const fragment=el('span',words);
    fragment.title=report.documents[c.doc].name+' · '+part.id;
    if(ch.passages.includes(part.id)&&ch.kind==='modifies')fragment.style.backgroundColor='#f4efb8';
    quote.append(document.createTextNode(part.join),fragment);
    ids.add(part.id);
  }
  details.append(quote);
  for(const id of ids)details.append(button(id,()=>inspect(id)));
  $('reading').append(details);
}
function viewChange(ch,focus=true){
  for(const [i,b] of [...$('timeline').children].entries())b.setAttribute('aria-pressed',report.changes[i]===ch);
  $('reading').replaceChildren(el('h2',ch.target?'Section '+ch.target:ch.kind==='supplements'?'Supplement':'Unresolved amendment'));
  const txt=ch.reason||({applied:'Included in this review',future:'Takes effect after the review date'})[ch.status];
  $('reading').append(el('p',[ch.date,txt].filter(Boolean).join(' · '),'muted'));
  if(ch.date_quote)$('reading').append(el('blockquote',ch.date_quote));
  if(ch.substitution)$('reading').append(el('p','“'+ch.substitution.before+'” → “'+ch.substitution.after+'”','result'));
  showVersion(ch,ch.kind==='modifies');
  group('Amendment',ch.passages);
  group('Earlier wording',ch.previous);
  if(ch.candidate)group('Possible match · verify manually',[ch.candidate]);
  if(focus)$('reading').focus();
}
function render(data){
  report=data;records=new Map(data.clauses.map(c=>[c.id,c]));
  $('picker').hidden=true;$('reviewView').hidden=false;
  $('matter').textContent=data.documents[0].name;
  $('cutoff').value=data.as_of;
  for(const id of ['warnings','timeline','dates','reading'])$(id).replaceChildren();
  $('dateDetails').open=false;
  data.documents.forEach((doc,i)=>{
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
  for(const ch of data.changes){
    const b=button('',()=>viewChange(ch),'');
    b.append(el('strong',ch.target?'§ '+ch.target+(ch.destination?' → § '+ch.destination:'')+' · '+ch.kind:ch.kind==='supplements'?'Supplement':'Check amendment'),
        el('small',(ch.date||'Undated')+' · '+ch.status),el('small',data.documents[ch.doc].name));
    $('timeline').append(b);
  }
  $('topics').replaceChildren();
  for(const field of ['notices','disclosures']){
    const ids=data[field];
    const title=field==='notices'?'Notice references':'Disclosure references';
    const show=button(title+' ('+ids.length+')',()=>{
      $('reading').replaceChildren();
      group(title,ids);
      $('reading').focus();
    });
    show.disabled=!ids.length;
    $('topics').append(show);
  }
  Impact.render(data);
  showIndex();
  if(data.changes.length)viewChange(data.changes.find(c=>c.status!=='future')||data.changes[0],false);
  else{
    $('timeline').append(el('p','Original agreement only.'));
    group('Opening passages',data.clauses.slice(0,2).map(c=>c.id));
  }
}
function setMode(){
  const mode=$('mode').value;
  $('recipientFields').hidden=mode!=='request';
  $('ask').querySelector('button[type=submit]').textContent=mode==='request'?'Check and track':'Check sources';
  for(const id of ['who','what','why'])$(id).required=mode==='request';
  $('question').hidden=mode==='request';
  $('question').required=mode!=='request';
  $('question').disabled=mode==='request';
  const label=document.querySelector('#ask>label');
  label.htmlFor=mode==='request'?'who':'question';
  label.textContent=mode==='request'?'Review a file request':mode==='claim'?'Check a statement':'Ask about the agreement';
}
$('mode').onchange=setMode;
function showAnswer(panel,result){
  const answer=el('section',undefined,'directAnswer');
  const date=result.as_of.split('-').reverse().join('/');
  const status=result.selection==='needs_review'?'Unresolved amendment · ':result.selection==='provisional'?'Check the wording · ':result.selected?'':'No direct answer · ';
  answer.append(el('p',status+'As of '+date,'ref'));
  const quote=el('p',result.answer,'directText');
  if(result.answer.length<115)quote.classList.add('shortAnswer');
  answer.append(quote);
  panel.append(answer);
  for(const warning of result.warnings)panel.append(el('p',warning,'answerCaution'));
  for(const candidate of result.review_excerpts||[]){
    const doc=report.documents[candidate.file-1];
    const box=el('details',undefined,'boundText');
    box.open=result.selection==='needs_review';
    box.append(el('summary',['Unconfirmed',doc.name,candidate.date||'Date unconfirmed',candidate.id].join(' · ')),
      el('blockquote',candidate.text),
      button('Open full passage',()=>inspect(candidate.id)));
    panel.append(box);
  }
  const ids=new Set();
  for(const citation of result.citations){
    const block=el('div',undefined,'boundText');
    for(const p of citation.sources)ids.add(p.id);
    if(!result.answer.includes(citation.text)){
      const line=el('blockquote');
      const start=citation.text.indexOf(result.answer);
      if(start>=0){
        line.append(citation.text.slice(0,start),el('mark',result.answer),citation.text.slice(start+result.answer.length));
      }else line.textContent=citation.text;
      block.append(line);
    }
    const links=el('div',undefined,'boundLinks');
    const seen=new Set();
    for(const p of citation.sources){
      if(seen.has(p.id))continue;
      seen.add(p.id);
      const doc=report.documents[p.file-1];
      const identity=[doc.name,p.section?'§ '+p.section:'',/\.pdf$/i.test(doc.name)?'p. '+p.page:'',p.id].filter(Boolean).join(' · ');
      const item=el('details');
      item.append(el('summary',identity));
      for(const part of citation.sources.filter(part=>part.id===p.id)){
        item.append(el('p','Characters '+part.start+'–'+part.end,'ref'),el('blockquote',part.text));
      }
      item.append(button('Open full passage',()=>inspect(p.id)));
      links.append(item);
    }
    block.append(links);
    panel.append(block);
  }
  for(const ch of report.changes){
    if(!result.changes.includes(ch.instruction))continue;
    const change=el('details');
    const title=[ch.target?'§ '+ch.target:'Amendment',ch.date,ch.kind].filter(Boolean).join(' · ');
    change.append(el('summary',title));
    if(ch.previous.length)change.append(el('h3','Earlier wording'));
    for(const id of ch.previous)source(change,id);
    change.append(el('h3','Amendment'));
    for(const id of ch.passages)source(change,id);
    panel.append(change);
  }
  const trail=el('details');
  trail.append(el('summary','Retrieval path · '+result.model));
  const listed=new Set();
  for(const row of result.path){
    if(listed.has(row.id))continue;
    listed.add(row.id);
    trail.append(el('p',[row.via.join(' → '),row.relations.join(', ')].filter(Boolean).join(' · '),'ref'));
    if(!ids.has(row.id))source(trail,row.id);
  }
  if(listed.size)panel.append(trail);
  panel.focus();
  if(matchMedia('(max-width:950px)').matches)panel.scrollIntoView({block:'start'});
}
$('ask').onsubmit=e=>{
  e.preventDefault();
  if($('cutoff').value!==report.as_of||[...$('dates').querySelectorAll('input')].some(n=>n.value!==n.defaultValue)){
    message('Apply your date changes before asking a question.',true);
    $('cutoff').focus();return;
  }
  const request=$('mode').value==='request';
  const question=request?'What disclosure restrictions, exceptions and consent requirements apply to sharing '+$('what').value+
    ' with '+$('who').value+' for '+$('why').value+'?':$('question').value;
  const payload=request?{track:Impact.fields()}:{question,mode:$('mode').value};
  run('Checking the passages on this computer…',()=>payload,result=>{
    if(result.snapshot)render(result.snapshot);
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
    trail.append(el('summary','Retrieved passages · '+result.model));
    for(const row of result.path){
      trail.append(el('p',row.via.join(' → '),'ref'));source(trail,row.id);
    }
    panel.append(trail);
    if(request){Impact.reset();$('impact').focus()}else panel.focus();
  });
};
clear(false);
