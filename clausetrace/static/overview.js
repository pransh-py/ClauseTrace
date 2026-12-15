const $=q=>document.querySelector(q);
function el(tag,text,cls){
  const node=document.createElement(tag);
  if(cls)node.className=cls;
  if(text!=null)node.textContent=text;
  return node;
}
async function exhibit(){
  const response=await fetch("/api/overview",{
    method:"POST",headers:{"X-ClauseTrace":"1","Content-Type":"application/json"},
    body:"{}",credentials:"omit",cache:"no-store"
  });
  if(!response.ok)throw Error();
  const {rows,sources,local_review}=await response.json();
  if(local_review){
    const open=el("a","My NDA");
    open.href="/agreements";
    $("nav").prepend(open);
  }
  const list=$("#cases"),reading=$("#reading");
  const pick=row=>{
    for(const b of list.children)b.setAttribute("aria-pressed",b.dataset.id===row.id);
    const state=row.after;
    const h=el("div",null,"case-heading");
    h.append(el("h2",row.recipient));
    const route=el("ol",null,"review-chain");
    for(const step of state.steps){
      const line=el("li");
      line.dataset.state=step.state;
      line.append(el("strong",step.title),el("p",step.detail));
      if(step.citation){
        const source=sources.find(s=>s.key===step.citation.source);
        if(source){
          const link=el("a",source.section+" ↗");
          link.href=source.url;
          link.target="_blank";
          link.rel="noopener noreferrer";
          line.append(link);
        }
      }
      route.append(line);
    }
    const link=el("a","Inspect "+row.id,"inspect");
    link.href="/?view=desk&request="+encodeURIComponent(row.id);
    h.append(link);
    reading.replaceChildren(h,el("p",row.file+" · "+state.label,"case-sub"),route);
    reading.parentElement.scrollTop=0;
  };
  list.replaceChildren();
  for(const row of rows){
    const b=el("button");
    b.dataset.id=row.id;
    b.setAttribute("aria-label",row.id+" · "+row.recipient+" · "+row.file);
    const text=el("span");
    text.append(el("strong",row.recipient),el("span",row.file));
    const arrow=document.createElementNS("http://www.w3.org/2000/svg","svg");
    arrow.setAttribute("class","ic");
    arrow.setAttribute("aria-hidden","true");
    const use=document.createElementNS(arrow.namespaceURI,"use");
    use.setAttribute("href","/assets/icons.svg#chevron-right");
    arrow.append(use);
    b.append(el("span",row.id,"mono"),text,arrow);
    b.addEventListener("click",()=>pick(row));
    list.append(b);
  }
  pick(rows.find(r=>r.id==="A03")||rows[0]);
}
exhibit().catch(()=>{
  $("#cases").replaceChildren(el("p","The evidence graph is unavailable. Reload to reconnect.","unavailable"));
  $("#reading").replaceChildren();
});
const pct=x=>x==null?"—":(x*100).toFixed(2)+"%";
function drawScores(entries){
  const chart=$("#scores svg");
  const width=chart.clientWidth,small=width<650;
  if(!width)return;
  const x=small?0:Math.min(265,width*.26),right=width-(small?65:110);
  const rowHeight=small?79:84,points=[];
  const shape=(tag,attrs,content)=>{
    const part=document.createElementNS(chart.namespaceURI,tag);
    for(const [key,v] of Object.entries(attrs))part.setAttribute(key,v);
    if(content!==undefined)part.textContent=content;
    points.push(part);
  };
  function label(text,left,y,anchor="start",size=small?14:18,fill="#181715"){
    shape("text",{x:left,y,"text-anchor":anchor,"font-size":size,fill},text);
  }
  chart.setAttribute("viewBox","0 0 "+width+" "+rowHeight*entries.length);
  chart.setAttribute("height",rowHeight*entries.length);
  const series=[["accuracy","#242321"],["complete_evidence_coverage","#968810"]];
  entries.forEach((item,i)=>{
    const top=i*rowHeight;
    const ms=item.mean_latency_ms;
    label(item.title,0,top+(small?17:34),"start",small?16:21);
    if(ms!=null)label((ms/1000).toFixed(2)+" s",small?width:0,top+(small?17:59),small?"end":"start",small?14:16,"#59574e");
    for(const [j,[field,colour]] of series.entries()){
      const value=item[field];
      if(value==null)continue;
      const y=top+(small?29:18)+j*(small?21:28);
      shape("rect",{x,y,width:right-x,height:small?10:15,fill:"#d6d5cb"});
      shape("rect",{x,y,width:(right-x)*value,height:small?10:15,fill:colour});
      label(pct(value),width,y+(small?10:14),"end");
    }
  });
  chart.replaceChildren(...points);
}
async function scores(){
  const res=await fetch("/assets/study/overview.json");
  const entries=await res.json();
  if(entries.length!==4)throw Error();
  const legend=el("div",null,"legend");
  legend.append(el("span","Answer accuracy"),el("span","Evidence coverage"));
  const chart=document.createElementNS("http://www.w3.org/2000/svg","svg");
  chart.setAttribute("role","img");
  chart.setAttribute("aria-label",entries.map(x=>x.title+" accuracy "+pct(x.accuracy)+(x.complete_evidence_coverage==null?"":", coverage "+pct(x.complete_evidence_coverage)+", average "+(x.mean_latency_ms/1000).toFixed(2)+" seconds")).join(". "));
  $("#scores").replaceChildren(legend,chart);
  drawScores(entries);
  new ResizeObserver(()=>drawScores(entries)).observe($("#scores"));
}
scores().catch(()=>{$("#scores").textContent="No verified scores available.";});
