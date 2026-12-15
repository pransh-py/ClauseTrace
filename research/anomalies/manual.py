"""Exploratory, author-selected evidence groups. No official labels or legal predictions."""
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
doc=next(x for x in dataset["documents"] if x["id"]==610)
docs=[doc]
tok=Tokenizer.from_file("tokenizer.json")
tok.enable_truncation(max_length=512)
tok.enable_padding()
opt=ort.SessionOptions()
opt.intra_op_num_threads=5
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
import re,math
from collections import Counter
from statistics import mean
qs=[
    ("Can HPE's diligence team tell its purchasing team about a problem it found in Nimble's software? If so, what else must HPE do?",[53,54,55]),
    ("We found a bug during the deal review. Can we flag it to procurement and move on?",[53,54,55]),
    ("Under Section 9, what notice follows a disclosure of confidential information to HPE's purchasing associates?",[53,54,55]),
    ("After talks end, must HPE immediately destroy all confidential records, or can some be kept?",[57,58]),
    ("May an employee use a confidential detail they intentionally memorized after they lose access to the files?",[46,47,48,49,50,51])
]
q=embed(["Represent this sentence for searching relevant passages: "+prompt for prompt,ids in qs])
passages=[[d["text"][a:b] for a,b in d["spans"]]for d in docs]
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

ps=passages[0]; w=all_windows[0]; ln=lengths[0]; bm=bm25(w,ps)
rows=[]
for (question,ids),v in zip(qs,q@vectors.T):
    o=order(v);hh=rrf(o,order(bm(question)))
    row=dict(question=question,manual_evidence=" ".join(map(str,ids)),bge_ranks=" ".join(str(next(k for k,j in enumerate(o,1)if i in w[j]))for i in ids))
    for m in ('dense','near','lead','hybrid','both'):
        sel=pack(hh if m in ('hybrid','both')else o,w,ln,ps,m,800)
        row[m+'_found']=" ".join(str(j)for j in ids if j in sel)
    print(row)
    rows.append(row)
with open("manual-probes.csv","w",newline="")as f:
    wr=csv.DictWriter(f,fieldnames=rows[0].keys());wr.writeheader();wr.writerows(rows)
