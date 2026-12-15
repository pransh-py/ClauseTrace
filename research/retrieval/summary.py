"""Recompute descriptive results from locally supplied research inputs and rank files."""
import csv,json,statistics as stats,collections,zipfile
from tokenizers import Tokenizer
doc={str(d["id"]):d for d in json.load(open("dev.json"))["documents"]}
tok=Tokenizer.from_file("tokenizer.json")
lens={k:[len(x.ids) for x in tok.encode_batch([d["text"][a:b] for a,b in d["spans"]],add_special_tokens=False)] for k,d in doc.items()}
print(len(doc),"NDAs,",sum(len(d["spans"]) for d in doc.values()),"spans.")
print("Median words per NDA",stats.median(len(d["text"].split())for d in doc.values()))
print(collections.Counter(a["choice"]for d in doc.values() for a in d['annotation_sets'][0]['annotations'].values()))
for file,ks in [("dev-ranks.csv",[5,10]),("dev-windows.csv",[3,5])]:
    rows=list(csv.DictReader(open(file)))
    print(file,len(rows),"checks with evidence,",sum(int(r["n"])>1 for r in rows),"with multiple spans.")
    if "noncontiguous" in rows[0]:
        print(sum(int(r["noncontiguous"])for r in rows),"with noncontiguous spans.")
    for k in ks:
        counts=[sum(lens[r["doc_id"]][int(i)]for i in r["top10"].split()[:k]) if "top10" in r else int(r["tokens"+str(k)]) for r in rows]
        print("k",k,"median tokens",stats.median(counts))
        for name,sub in [("total",rows),("multiple",[r for r in rows if int(r["n"])>1])]:
            print(name,len(sub),"any",sum(int(r["first"])<=k for r in sub),"all",sum(int(r["last"])<=k for r in sub))
    for r in rows:
        if (r["doc_id"],r["check"]) in {("37","nda-20"),("547","nda-20"),("595","nda-7")}:
            print("Doc",r["doc_id"],r["check"],"span IDs",r["gold"],"ranks",r["ranks"])
with zipfile.ZipFile("nli.zip") as z:
    read=lambda s:json.loads(z.read("Complete_dataset/"+s+".json"))
    records=read("test")
    assert set(records)==set(read("Gold_test"))
    print("NLI4CT",len(records),collections.Counter(x['Type']for x in records.values()))
    section_lengths=[]
    for x in records.values():
        texts=[v for field in ("Primary_id","Secondary_id") if field in x for v in read("CT json/"+x[field])[x["Section_id"]]]
        section_lengths.append(len(" ".join(texts).split()))
    print("Median words in specified sections",stats.median(section_lengths))
