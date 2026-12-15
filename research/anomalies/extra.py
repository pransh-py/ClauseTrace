"""Small source-level follow-up: selected span IDs and evidence cap feasibility."""
import json,csv,collections
from pathlib import Path
def rows(name):
    return list(csv.DictReader(open(name+'.csv')))
allcases=rows('cases')
fixed=['dense','near','lead','hybrid','both']
flagged=[r for r in allcases if r['label']!='NotMentioned' and all(r[m]!='all'for m in fixed)]
gaps=[]
for name in ['dev','train']:
    d={str(x['id']):x for x in json.load(open(name+'.json'))['documents']}
    scores={str(x['doc']):x for x in json.load(open('scores-'+name+'.json'))}
    for r in flagged:
        if r['split']!=name:continue
        ix=r['doc']
        lens=scores[ix]['lens']
        required=sum(lens[int(j)]for j in r['evidence_ids'].split())
        gaps.append(dict(split=name,doc=ix,check=r['check'],topic=r['topic'],label=r['label'],evidence_ids=r['evidence_ids'],gold_tokens=required,above_800=int(required>800),all_zero=int(all(r[m]=='zero' for m in fixed)),**{m:r[m] for m in fixed},source=d[ix].get('url')or ''))
with open('unresolved.csv','w',newline='')as f:
    w=csv.DictWriter(f,fieldnames=gaps[0].keys());w.writeheader();w.writerows(gaps)
for name in ['dev','train']:
    print('Over cap',name,sum(r['above_800'] for r in gaps if r['split']==name))
print('Over cap and zero hits', sum(r['above_800'] and r['all_zero'] for r in gaps))
print('Unresolved by doc length',collections.Counter('short'if int(r['span_tokens'])<=2000 else 'medium'if int(r['span_tokens'])<=4000 else 'long' for r in flagged))
for h in ('nda-15','nda-7','nda-18','nda-5','nda-20','nda-16','nda-4','nda-13','nda-19','nda-10'):
    g=[r for r in gaps if r['check']==h]
    print(h, len(g),sum(r['above_800']for r in g),sum(r['all_zero']for r in g))
print('Totals',len(gaps),sum(r['above_800']for r in gaps),sum(r['all_zero']for r in gaps),len(set(g['doc'] for g in gaps)))
