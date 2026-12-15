"""Exploratory ContractNLI development-set retrieval analysis. No test-set data or answer prediction."""
from pathlib import Path
import json, csv, hashlib
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

def check(name, sha):
    if hashlib.sha256(Path(name).read_bytes()).hexdigest() != sha:
        raise ValueError(name)

check("dev.json","310af7d661d2ab50ee3700169cef524c75f39fb296bbf5a515c229eb0f42e68e")
check("bge.onnx","828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35")
check("tokenizer.json","d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66")
dataset=json.loads(Path("dev.json").read_text())
docs=dataset["documents"]
labels=dataset["labels"]
assert len(docs)==61 and len(labels)==17 and all(len(d["annotation_sets"])==1 for d in docs)
tok=Tokenizer.from_file("tokenizer.json")
tok.enable_truncation(max_length=512)
tok.enable_padding()
opt=ort.SessionOptions()
opt.intra_op_num_threads=4
model=ort.InferenceSession("bge.onnx",opt,providers=["CPUExecutionProvider"])

def embed(texts):
    # BGE v1.5 retrieves passages using the normalised CLS representation.
    indices=sorted(range(len(texts)),key=lambda i:len(texts[i]))
    array=np.empty((len(texts),384),dtype=np.float32)
    for k in range(0,len(texts),24):
        sel=indices[k:k+24]
        tokens=tok.encode_batch([texts[i] for i in sel])
        inputs={name: np.array([getattr(t,attr) for t in tokens],dtype=np.int64) for name,attr in
          [("input_ids","ids"),("attention_mask","attention_mask"),("token_type_ids","type_ids")]}
        v=model.run(["last_hidden_state"],inputs)[0][:,0,:]
        array[sel]=v/np.linalg.norm(v,axis=1,keepdims=True)
    return array

q=embed(["Represent this sentence for searching relevant passages: "+v["hypothesis"] for v in labels.values()])
passages=[[d["text"][a:b] for a,b in d["spans"]]for d in docs]
assert sum(map(len,passages))==5102

# A. Individual evidence candidates
vectors=embed([s for group in passages for s in group])
rows=[]
for d,v in zip(docs,np.split(vectors,np.cumsum(list(map(len,passages)))[:-1])):
    sims=q@v.T
    for h,s in zip(labels,sims):
        order=np.argsort(-s,kind="stable").tolist()
        a=d["annotation_sets"][0]["annotations"][h]
        ids=sorted(set(a["spans"]))
        if not ids:
            assert a['choice']=="NotMentioned"
            continue
        ranks=[order.index(i)+1 for i in ids]
        rows.append(dict(doc_id=d["id"],check=h,topic=labels[h]["short_description"],label=a["choice"],
          n=len(ids),noncontiguous=int(max(ids)-min(ids)+1>len(ids)),first=min(ranks),last=max(ranks),
          gold=" ".join(map(str,ids)),ranks=" ".join(map(str,ranks)),top10=" ".join(map(str,order[:10]))))
with open("dev-ranks.csv","w",newline="") as fh:
    writer=csv.DictWriter(fh,fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
for subset,got in [("all",rows),("one",[r for r in rows if r['n']==1]),("multi",[r for r in rows if r['n']>1]),("noncontiguous",[r for r in rows if r['noncontiguous']]),("contradiction",[r for r in rows if r['label']=="Contradiction"])]:
    for k in [5,10]:
        print(subset,k,len(got),"any",sum(r["first"]<=k for r in got),"all",sum(r["last"]<=k for r in got))

# B. Whole spans in overlapping windows
all_windows=[]
tok.no_padding()
tok.no_truncation()
lengths=[]
for group in passages:
    lens=[len(t.ids) for t in tok.encode_batch(group,add_special_tokens=False)]
    lengths.append(lens)
    windows=[]
    start=0
    while start<len(lens):
        stop=start+1
        while stop<len(lens) and sum(lens[start:stop+1])<=200:
            stop+=1
        windows.append(list(range(start,stop)))
        if stop==len(lens):
            break
        start=max(start+1,stop-1)
    all_windows.append(windows)
texts=[" ".join(group[i] for i in ids) for group,windows in zip(passages,all_windows) for ids in windows]
print(len(texts),max(len(t.ids) for t in tok.encode_batch(texts)),flush=True)
tok.enable_truncation(max_length=512)
tok.enable_padding()
vectors=embed(texts)
rows=[]
for d,windows,lens,v in zip(docs,all_windows,lengths,np.split(vectors,np.cumsum(list(map(len,all_windows)))[:-1])):
    sims=q@v.T
    for h,s in zip(labels,sims):
        order=np.argsort(-s,kind="stable").tolist()
        a=d["annotation_sets"][0]["annotations"][h]
        ids=sorted(set(a["spans"]))
        if not ids:
            continue
        ranks=[next(k for k,j in enumerate(order,1) if i in windows[j]) for i in ids]
        row=dict(doc_id=d["id"],check=h,n=len(ids),first=min(ranks),last=max(ranks),
          gold=" ".join(map(str,ids)),ranks=" ".join(map(str,ranks)),top5=" ".join(str(windows[i][0])+"-"+str(windows[i][-1]) for i in order[:5]))
        for k in [3,5]:
            row["tokens"+str(k)]=sum(lens[i] for i in {i for j in order[:k] for i in windows[j]})
        rows.append(row)
with open("dev-windows.csv","w",newline="") as fh:
    writer=csv.DictWriter(fh,fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
for subset,got in [("all",rows),("multi",[r for r in rows if r['n']>1])]:
    for k in [3,5]:
        print(subset,k,len(got),"any",sum(r["first"]<=k for r in got),"all",sum(r["last"]<=k for r in got),"median tokens",np.median([r["tokens"+str(k)] for r in got]))
print(next(r for r in rows if str(r['doc_id'])=='37' and r['check']=='nda-20'))
