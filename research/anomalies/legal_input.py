"""Download public research inputs into this directory, verifying each SHA-256."""
from hashlib import sha256
from pathlib import Path
import subprocess
bge="https://huggingface.co/BAAI/bge-small-en-v1.5/resolve/5c38ec7c405ec4b44b94cc5a9bb96e735b38267a/"
sources=[
  ("train.json","https://huggingface.co/datasets/domallen/ContractNLI/resolve/c008640dcd0f63434e59d379dde5b3a4d513dea7/train.json","dbceb356cd6203b35b27be94a5fa85e499a81c34c42c89ad53060b39f0257ba5"),
  ("dev.json","https://huggingface.co/datasets/domallen/ContractNLI/resolve/c008640dcd0f63434e59d379dde5b3a4d513dea7/dev.json","310af7d661d2ab50ee3700169cef524c75f39fb296bbf5a515c229eb0f42e68e"),
  ("tokenizer.json",bge+"tokenizer.json","d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"),
  ("bge.onnx",bge+"onnx/model.onnx","828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35"),]
for name,url,digest in sources:
    p=Path(name)
    if not p.exists():
        subprocess.run(["curl","--fail","--silent","--show-error","--location","--retry","2",url,"--output",name],check=True)
    if sha256(p.read_bytes()).hexdigest()!=digest:
        raise ValueError("Different input hash for "+name)
    print(name,"OK")
