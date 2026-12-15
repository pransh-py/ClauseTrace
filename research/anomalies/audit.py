"""Offline diagnostics for train/dev ranks. Does not run a graph or predict with an LLM."""
from pathlib import Path
from collections import Counter, defaultdict
from statistics import median,mean
import json, csv, re, math, sys
from itertools import combinations
from random import Random
rng=Random(70)
def save(name,rows):
    with open(name+".csv","w",newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
def split_terms(t):
    return re.findall(r'[a-z0-9]+', t.lower())
def bm25(windows,passages):
    freqs=[Counter(split_terms(" ".join(passages[j] for j in group))) for group in windows]
    lengths=[sum(f.values()) for f in freqs]
    avg=mean(lengths)
    df=Counter(k for f in freqs for k in f)
    def scores(q):
        terms=set(split_terms(q))
        return [sum(math.log(1+(len(windows)-df[w]+0.5)/(df[w]+0.5))*2.5*f[w]/(f[w]+1.5*(.25+.75*size/avg)) for w in sorted(terms) if f[w]) for f,size in zip(freqs,lengths)]
    return scores
def order(scores):return sorted(range(len(scores)),key=lambda i:-scores[i])
def rrf(one,two):
    return sorted(one,key=lambda i: -(1/(61+one.index(i))+1/(61+two.index(i))))
def pack(ranks,windows,lens,text,mode,cap):
    # All variants take whole, unique source spans under the same cap.
    result=set()
    def take(group):
        nonlocal cap
        new=set(group)-result
        size=sum(lens[i]for i in new)
        if size<=cap:
            result.update(new)
            cap-=size
    for n,k in enumerate(ranks):
        w=windows[k]
        take(w)
        if n>=2:continue
        if mode=="near":
            if w[0]>0:take([w[0]-1])
            if w[-1]+1<len(lens):take([w[-1]+1])
        elif mode in ('lead','both'):
            # Diagnostic. Pull the closest preceding colon-ended lead-in at most 8 spans back.
            for j in range(w[0]-1,max(-1,w[0]-9),-1):
                if text[j].rstrip().endswith(':'):
                    take([j])
                    break
    # Use the remaining room for whole spans, prioritizing higher-ranked windows.
    for k in ranks:
        for j in windows[k]:take([j])
    return result
def fmt(ids):return ' '.join(map(str,sorted(ids)))
def status(g,sel):
    if not g:return 'silent'
    if g<=sel:return 'all'
    return 'part' if g & sel else 'zero'
def gap(g,selected):
    if not g-selected:return 0
    return max(min(abs(i-j) for j in selected) for i in g-selected)
def flag(p,txt):return int(bool(re.search(p,txt,re.I)))
train=json.load(open('train.json'))
labels=train['labels']
major={h:Counter(d['annotation_sets'][0]['annotations'][h]['choice']for d in train['documents']).most_common()[0][0]for h in labels}
pairs=[(5,7),(12,13),(16,20),(3,1),(19,16),(4,10),(3,2),(8,10)]
traces=[];pairrows=[];annotations=[];summary=[];diagnostics=[];per_topic=[]
modes=['dense','near','lead','hybrid','both']
for name in sys.argv[1:] or ['dev','train']:
    dataset=json.load(open(name+'.json'))
    sc=json.load(open("scores-"+name+".json"))
    assert len(dataset['documents'])==len(sc)
    table=[]
    for d,item in zip(dataset['documents'],sc):
        hmap=d['annotation_sets'][0]['annotations']
        assert item["doc"]==d["id"]
        w,ln=item["windows"],item["lens"]
        ps=[d["text"][a:b]for a,b in d["spans"]]
        bm=bm25(w,ps)
        ranks={};selected={}
        for h,lab in labels.items():
            vals=item['scores'][h];oo=order(vals);ranks[h]=oo
            hh=rrf(oo,order(bm(lab['hypothesis'])))
            top={i for k in oo[:5]for i in w[k]}
            sels={m:pack(hh if m in ("hybrid","both") else oo,w,ln,ps,m,800) for m in modes}
            selected[h]=top
            if name=='dev' and d['id'] in {82,547,563,582,586,590,595,610}:
                traces.append(dict(doc=d['id'],check=h,top5_selected=fmt(top),window_ranks=" ".join(str(next(k for k,j in enumerate(oo,1) if i in w[j]))for i in range(len(ln))),**{m:fmt(sel)for m,sel in sels.items()}))
            a=hmap[h];g=set(a["spans"]);missing=g-top
            row=dict(split=name,doc=d["id"],check=h,topic=lab['short_description'],label=a['choice'],majority=major[h],
                max_similarity=round(max(vals),7),top_window=oo[0],top5=status(g,top),evidence_ids=fmt(g),missed_ids=fmt(missing),gap=gap(g,top),evidence_count=len(g),
                missed_colon=int(any(ps[i].rstrip().endswith(':')for i in missing)),
                missed_exception=int(any(flag(r'\b(unless|except|notwithstanding|provided (?:that|however)|subject to|excluding|excepted)\b',ps[i]) for i in missing)),
                missed_definition=int(any(flag(r'\b(defined|shall mean|means|meaning|includes?|consists? of)\b',ps[i])for i in missing)),
                span_tokens=sum(ln),top5_tokens=sum(ln[i]for i in top))
            for m,sel in sels.items():
                row[m]=status(g,sel)
                row[m+'_tokens']=sum(ln[i] for i in sel)
                assert row[m+'_tokens']<=800
            table.append(row)
        for i,j in pairs:
            x,y='nda-'+str(i),'nda-'+str(j)
            p,q=hmap[x],hmap[y]
            a,b=set(p['spans']),set(q['spans'])
            pairrows.append(dict(split=name,doc=d['id'],a=x,b=y,label_a=p['choice'],label_b=q['choice'],shared_evidence=fmt(a&b),same_top1=int(ranks[x][0]==ranks[y][0]),same_top5=int(selected[x]==selected[y]),url=d.get('url','')))
    annotations+=table
    cited=[t for t in table if t['evidence_count']]
    partial=[t for t in table if t['top5']=='part']
    print(name,len(table),'cited',len(cited),'majority',sum(t['label']==t['majority']for t in table))
    print('partial max closest gap: 1/2/5/10',[(k,sum(t['gap']<=k for t in partial)) for k in [1,2,5,10]])
    print('partial with missed cues',[(k,sum(t[k] for t in partial))for k in ['missed_colon','missed_exception','missed_definition']])
    for m in ['top5']+modes:
        wins=sum(t[m]=='all' and t['dense']!='all'for t in cited)
        losses=sum(t[m]!='all' and t['dense']=='all'for t in cited)
        bydoc=defaultdict(lambda:[0,0])
        for t in cited:
            bydoc[t['doc']][0]+=int(t[m]=='all')-int(t['dense']=='all')
            bydoc[t['doc']][1]+=1
        grouped=list(bydoc.values())
        vals=[]
        if m in ('near','lead','hybrid','both'):
            for b in range(2000):
                sample=rng.choices(grouped,k=len(grouped))
                vals.append(100*sum(x for x,y in sample)/sum(y for x,y in sample))
            vals.sort()
        r=dict(split=name,method=m,n=len(cited),complete=sum(t[m]=='all'for t in cited),part=sum(t[m]=='part'for t in cited),zero=sum(t[m]=='zero'for t in cited),median_tokens=median(t[m+'_tokens']for t in cited),wins=wins,losses=losses,low=round(vals[50],2)if vals else '',high=round(vals[1949],2)if vals else '')
        print(r)
        summary.append(r)
    print('changes by topic')
    for h in labels:
        sub=[t for t in table if t['check']==h];present=[t for t in sub if t['evidence_count']]
        u=[t['max_similarity']for t in sub if not t['evidence_count']];v=[t['max_similarity']for t in present]
        auc=mean((p>q)+.5*(p==q) for p in v for q in u) if u and v else None
        row=dict(split=name,check=h,topic=labels[h]['short_description'],n=len(sub),cited=len(present),top5_full=sum(t['top5']=='all'for t in present),top5_part=sum(t['top5']=='part'for t in present),top5_miss=sum(t['top5']=='zero'for t in present),dense_full=sum(t['dense']=='all'for t in present),near_full=sum(t['near']=='all'for t in present),lead_full=sum(t['lead']=='all'for t in present),hybrid_full=sum(t['hybrid']=='all'for t in present),both_full=sum(t['both']=='all'for t in present),max_score_auc=round(auc,4) if auc is not None else '')
        per_topic.append(row)
        print(h,*list(row.values())[4:])
    print('agreement groups')
    for a,b in [(0,2000),(2001,4000),(4001,9999999)]:
        group=[t for t in cited if a<=t['span_tokens']<=b]
        print(a,b,len(set(x['doc']for x in group)),len(group),sum(t['dense']=='all' for t in group),sum(t['top5']=='all' for t in group))
    for i,j in pairs:
        sub=[r for r in pairrows if r['split']==name and r['a']=='nda-'+str(i)and r['b']=='nda-'+str(j)]
        for (p,q),n in sorted(Counter((r['label_a'],r['label_b']) for r in sub).items()):
            rows=[r for r in sub if (r['label_a'],r['label_b'])==(p,q)]
            diagnostics.append(dict(split=name,a=i,b=j,first=p,second=q,n=n,overlap=sum(bool(r['shared_evidence']) for r in rows),same_first=sum(r['same_top1'] for r in rows),same_set=sum(r['same_top5']for r in rows)))
    if name=='dev' and Path('dev-windows.csv').exists():
        with open('dev-windows.csv')as f:
            old={(int(x["doc_id"]),x["check"]):("zero" if int(x["first"])>5 else "part" if int(x['last'])>5 else "all")for x in csv.DictReader(f)}
        assert old=={(x['doc'],x['check']):x['top5'] for x in cited}
for f,rows in [('traces',traces),('cases',annotations),('pairs',pairrows),('profiles',diagnostics),('methods',summary),('topics',per_topic)]:save(f,rows)
