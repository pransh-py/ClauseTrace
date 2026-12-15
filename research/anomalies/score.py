"""Score public ContractNLI candidate windows. No test-set data or answer prediction."""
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
import sys
name=sys.argv[1]
assert name in ("dev","train")
check("train.json","dbceb356cd6203b35b27be94a5fa85e499a81c34c42c89ad53060b39f0257ba5")
dataset=json.loads(Path(name+".json").read_text())
docs=dataset["documents"]
labels=dataset["labels"]
assert len(docs) in (61,423) and len(labels)==17 and all(len(d["annotation_sets"])==1 for d in docs)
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

q=embed(["Represent this sentence for searching relevant passages: "+v["hypothesis"] for v in labels.values()])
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

output=[]
for d,windows,lens,v in zip(docs,all_windows,lengths,np.split(vectors,np.cumsum(list(map(len,all_windows)))[:-1])):
    out={"doc":d["id"],"windows":windows,"lens":lens,"scores":{}}
    for h,s in zip(labels,q@v.T):
        out["scores"][h]=s.tolist()
    output.append(out)
Path("scores-"+name+".json").write_text(json.dumps(output,separators=(",",":")))
print(name,len(output),"documents")
