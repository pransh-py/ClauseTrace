"""Summary of repeated dependencies, retrieval misses, and audit checks."""
import csv,json,statistics,collections,itertools
from pathlib import Path
def read(stem):
    with open(stem+'.csv')as f:return list(csv.DictReader(f))
def write(stem,data):
    with open(stem+'.csv','w',newline='')as f:
        w=csv.DictWriter(f,fieldnames=data[0].keys());w.writeheader();w.writerows(data)
rows=read('cases')
groups=read('pairs')
anchors=[];topics=[];buckets=[];scenarios=[]
for name in ['dev','train']:
    docs={d['id']:d for d in json.load(open(name+'.json'))['documents']}
    sub=[r for r in rows if r["split"]==name]
    assert len(sub)==17*len(docs)
    print(name,len(docs),len(sub),'unmentioned',sum(t['label']=='NotMentioned'for t in sub))
    keyed={(int(r['doc']),r['check']):r for r in sub}
    counts=collections.Counter()
    for key,d in docs.items():
        deps=collections.defaultdict(list)
        for h,a in d['annotation_sets'][0]['annotations'].items():
            for j in a['spans']:deps[j].append(h)
        counts[max(map(len,deps.values()),default=0)]+=1
        for j,links in deps.items():
            txt=d['text'][slice(*d['spans'][j])]
            missing=[h for h in links if str(j) in keyed[key,h]['missed_ids'].split()]
            anchors.append(dict(split=name,doc=key,span_index=j,checks=' '.join(links),times_cited=len(links),top5_misses=len(missing),missing_for=' '.join(missing),empty=int(not txt.strip()),ends_in_colon=int(txt.rstrip().endswith(':'))))
    print('most-cited span per document',sorted(counts.items()))
    an=[x for x in anchors if x['split']==name]
    print('spans',len(an),'cited more than once',sum(a['times_cited']>1 for a in an),'empty gold',[(a['doc'],a['span_index']) for a in an if a['empty']])
    for k in (2,3,4,5):
        print('at least',k,'docs',sum(t for i,t in counts.items() if i>=k),'docs w repeated miss',len({a['doc']for a in an if a['top5_misses']>=k}))
    print('vs hybrid',[(m,sum(r[m]=='all' and r['hybrid']!='all' for r in sub), sum(r[m]!='all' and r['hybrid']=='all' for r in sub)) for m in ['dense','lead','both']])
    for low,high in [(0,2000),(2001,4000),(4001,1000000)]:
        c=[x for x in sub if x["label"]!="NotMentioned" and low<=int(x['span_tokens'])<=high]
        b=dict(split=name,low=low,high=high,agreements=len({x['doc']for x in c}),checks=len(c),**{m:sum(x[m]=='all'for x in c)for m in ['top5','dense','near','lead','hybrid','both']})
        print(b)
        buckets.append(b)
    for i,j,p,q in [(5,7,"Entailment","Contradiction"),(5,7,'Entailment','NotMentioned'),(12,13,'NotMentioned','Entailment'),(12,13,'Entailment','NotMentioned'),(16,20,'Entailment','Entailment'),(16,20,'Entailment','Contradiction'),(16,20,'Entailment','NotMentioned'),(3,1,'Entailment','Entailment'),(3,1,'Entailment','Contradiction'),(19,16,'Entailment','NotMentioned')]:
        z=[x for x in groups if x['split']==name and (x['a'],x['b'])==('nda-'+str(i),'nda-'+str(j))and (x['label_a'],x['label_b'])==(p,q)]
        st=dict(split=name,pair=f'{i}/{j}',labels=p[0]+q[0],n=len(z),same_first=sum(int(x['same_top1'])for x in z),overlap=sum(bool(x['shared_evidence'])for x in z))
        scenarios.append(st);print(st)
    for h in set(r['check'] for r in sub):
        controls=['dense','near','lead','hybrid','both']
        z=[r for r in sub if r['check']==h and r['label']!='NotMentioned']
        topics.append(dict(split=name,check=h,topic=z[0]['topic'],evidence_cases=len(z),never_full=sum(all(x[m]!='all'for m in controls)for x in z),always_zero=sum(all(x[m]=='zero' for m in controls)for x in z)))
    print('never_full',sum(t['never_full']for t in topics if t['split']==name))
    print('always_zero',sum(t['always_zero']for t in topics if t['split']==name))
write('anchors',anchors)
write('lengths',buckets)
write('challenge',sorted(topics,key=lambda x:(x['split'],-x['never_full'],x['check'])))
write('scenarios',scenarios)
