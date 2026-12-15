'use strict';
// All fields, request IDs and citations die with this tab's temporary review.
const Impact=(()=>{
  const selected=new Set();
  function ready(){
    if(!report||busy)return false;
    if($('cutoff').value!==report.as_of||[...$('dates').querySelectorAll('input')].some(n=>n.value!==n.defaultValue)){
      message('Apply the date changes first.',true);$('cutoff').focus();return false;
    }
    return true;
  }
  function options(){
    const query=$('findGround').value.trim().toLowerCase(),list=$('options');
    list.replaceChildren();
    for(const c of records.values()){
      const text=c.live_text??c.text;
      if(c.status!=='active'||!text.trim()||![c.id,c.section,text].some(v=>v?.toLowerCase().includes(query)))continue;
      const row=el('label'),check=el('input'),caption=el('span');
      check.type='checkbox';check.checked=selected.has(c.id);
      check.onchange=()=>{
        if(check.checked&&selected.size>=8){check.checked=false;message('Choose up to eight passages.',true);return}
        if(check.checked)selected.add(c.id);else selected.delete(c.id);
        $('count').textContent=selected.size?'· '+selected.size:'';
      };
      caption.append(el('strong',[c.id,c.section?'§ '+c.section:'',report.documents[c.doc].name].filter(Boolean).join(' · ')),el('span',text));
      row.append(check,caption);list.append(row);
    }
    if(!list.childElementCount)list.append(el('p','No active passage matches.','note'));
  }
  function reset(){
    selected.clear();$('grounds').open=false;$('findGround').value='';
    $('count').textContent='';$('options').replaceChildren();
  }
  function clear(){
    reset();$('more').value='';$('includeFiles').replaceChildren();
    $('impact').replaceChildren();$('impact').hidden=true;
  }
  function fields(){
    return {recipient:$('who').value.trim(),file:$('what').value.trim(),reason:$('why').value.trim(),grounds:[...selected]};
  }
  function open(id){
    const change=report.changes.find(c=>c.instruction===id);
    if(change)viewChange(change);else inspect(id);
  }
  function compareText(text,other){
    if(!text)return el('p','No wording located here. Check the original.');
    const words=text.split(/(\s+)/), second=other.split(/(\s+)/);
    let start=0,end=0;
    while(start<words.length&&words[start]===second[start])start++;
    while(end<Math.min(words.length,second.length)-start&&words.at(-1-end)===second.at(-1-end))end++;
    const p=el('p');
    if(!other||text===other||start+end===words.length){p.textContent=text;return p}
    p.append(document.createTextNode(words.slice(0,start).join('')),
      el('mark',words.slice(start,words.length-end).join('')),
      document.createTextNode(words.slice(words.length-end).join('')));
    return p;
  }
  function detail(box,item){
    box.append(el('p',item.reason+' · Saved as of '+item.baseline+' · Reviewing '+item.current,'note'));
    for(const issue of item.issues)box.append(el('p',issue,'attention'));
    for(const id of item.possible)box.append(button('Check '+id,()=>open(id)));
    for(const event of item.events){
      const section=event.target?'§ '+event.target:'Amendment';
      const action=event.direction==='excluded'?'Excluded from this view':({
        adds:'Addition',replaces:'Replacement',modifies:'Partial edit',supplements:'Supplement',
        removes:'Removal',renumbers:'Renumbered'})[event.kind]||event.kind;
      const text=[section,action,event.date].filter(Boolean).join(' · ');
      const block=el('div',undefined,'changeText');
      const path=el('div',undefined,'path');
      path.append(el('span','Source path','ref'));
      for(const id of new Set([...event.path,event.instruction,...event.sources])){
        path.append(el('span','→'),button(id,()=>open(id)));
      }
      block.append(el('strong',text),path);
      const pair=el('div',undefined,'wording');
      for(const [label,value] of [['When saved',event.before],['In this comparison',event.after]]){
        const col=el('div');
        col.append(el('strong',label),compareText(value,value===event.before?event.after:event.before));
        pair.append(col);
      }
      block.append(pair);box.append(block);
    }
    if(item.total>item.events.length)box.append(el('p','Showing the first 15 changes. Review the full timeline.','note'));
    const list=el('details',undefined,'groundList');
    list.append(el('summary',(item.source==='reviewer'?'Your sources':'Suggested sources')+' ('+item.grounds.length+')'));
    for(const g of item.grounds){
      const line=el('div');
      line.append(button([g.id,g.section?'§ '+g.section:'',g.changed?'Recheck':'Tracked'].filter(Boolean).join(' · '),()=>inspect(g.id)),el('p',g.excerpt));
      list.append(line);
    }
    if(item.grounds.length)box.append(list);
    const tools=el('div',undefined,'rowTools');
    tools.append(button('Review again',()=>{
      if(!ready())return;
      $('mode').value='request';setMode();reset();
      $('who').value=item.recipient;$('what').value=item.file;$('why').value=item.reason;
      $('who').focus();
      message('Choose sources for a new comparison. The earlier request stays available.');
    }),button('Remove request',()=>{
      if(ready())run('Removing request…',()=>({forget:item.id}),data=>{render(data);message('Request removed.')});
    }));
    box.append(tools);
  }
  function queue(saved){
    const items=report.impact||[], panel=$('impact');
    panel.replaceChildren();panel.hidden=!items.length;
    if(!items.length)return;
    const priority=i=>i.total?0:i.status==='review'?1:2;
    const ordered=[...items].sort((a,b)=>priority(a)-priority(b));
    const count=items.filter(i=>i.status!=='unchanged').length;
    const header=el('div',undefined,'trackHead');
    header.append(el('h2','Tracked requests'),el('span',count+' of '+items.length+' to recheck'));
    panel.append(header,el('p','Only linked evidence is compared. Check the sources before relying on a result.','note'));
    for(const item of ordered){
      const box=el('details',undefined,'requestItem');
      const state=item.status==='review'?(item.total?'Changed · check scope':'Check scope'):item.total?'Evidence changed':'No linked change';
      box.dataset.status=item.status;
      const title=el('summary'),line=el('span');
      line.append(el('strong',item.file),el('span',item.recipient));
      title.append(line,el('span',state,'requestStatus'));
      box.open=saved?item.id===saved:item===ordered[0];
      box.append(title);detail(box,item);panel.append(box);
    }
  }
  function refresh(data){
    reset();queue();
    const container=$('includeFiles');
    container.replaceChildren();
    if(data.documents.length>1){
      const all=data.documents.slice(1).map((_,i)=>i+1), original=data.excluded.length===all.length;
      container.append(el('h3','Amendments'),
        el('p','Track a request against the original, then restore the amendments to see its impact.','note'),
        button(original?'Restore all amendments':'Preview original only',()=>{
          if(ready())run('Rechecking requests…',()=>({exclude:original?[]:all}),render);
        }));
    }
    data.documents.forEach((doc,index)=>{
      if(!index)return;
      const excluded=new Set(data.excluded);
      const skip=excluded.has(index),line=el('div');
      const toggle=button(skip?'Restore':'Exclude',()=>{
        if(!ready())return;
        if(skip)excluded.delete(index);else excluded.add(index);
        run('Comparing the selected amendments…',()=>({exclude:[...excluded]}),render);
      });
      toggle.setAttribute('aria-label',(skip?'Restore ':'Exclude ')+doc.name);

      line.append(el('span',doc.name+(skip?' · excluded':'')),toggle);container.append(line);
    });
    if(!data.impact?.length&&data.excluded.length){
      container.append(el('p','Previewing without '+data.excluded.length+' amendment'+(data.excluded.length===1?'':'s')+'.','attention'));
    }
    if(data.impact?.length)$('impact').focus();
  }

  document.addEventListener('DOMContentLoaded',()=>{
    $('findGround').oninput=options;
    $('grounds').ontoggle=()=>{if($('grounds').open&&records)options()};
  });
  return {ready,reset,clear,fields,queue,render:refresh};
})();
