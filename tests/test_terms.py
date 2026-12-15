import pytest

from clausetrace import terms


def test_numbered_standard_terms_keep_characters_and_line_numbers():
    content = "# Terms\n\n1. **Disclosure**. Use the text. Keep the 🐋.\n\n2. **Term**. End on notice.\n\nCredits."
    doc, refs = terms.segment(content, expected=2)
    assert doc["text"]=="1. Disclosure. Use the text. Keep the 🐋.\n2. Term. End on notice."
    assert [p["line"] for p in refs]==[3,3,5]
    assert [p["section"] for p in refs]==[1,1,2]
    for ref,(a,b) in zip(refs,doc["spans"],strict=True):
        assert ref["text"]==doc["text"][a:b] and ref["range"]==[a,b]
    with pytest.raises(ValueError):
        terms.segment(content.replace("2. **","3. **"),expected=2)


def test_wrong_source_bytes_never_reach_index(tmp_path):
    file=tmp_path/"terms.md"
    file.write_bytes(b"unknown source")
    with pytest.raises(ValueError,match="hash"):
        terms.read(file)


@pytest.mark.asyncio
async def test_three_independent_readings_use_one_document_and_statement():
    doc, refs=terms.segment("1. **Entry**. First. Second. Third.",expected=1)
    calls=[]
    class Engine:
        doc_id=doc["id"]
        async def ask(self,did,q,arm):
            calls.append((did,q,arm))
            label,ids,cited={
                "dense":("Contradiction",[0,1],[1]),
                "hybrid":("NotMentioned",[0],[]),
                "graph":("Entailment",[0,2],[2]),
            }[arm]
            path=[{"via":"cosine" if arm=="dense" else "rrf","span":i,"rank":1} for i in ids]
            if arm=="graph":
                path[-1]={"via":"HydraDB","span":2,"edges":[
                    {"src":"span:0","dst":"span:2","kind":"REFERS_TO"}]}
            return dict(label=label,cited=cited,retrieved=ids,source_tokens=12*len(ids),
                        path=path,attempts=[{"retrieval_ms":0.1,"inference_ms":15.5}])
    result=await terms.check(Engine(),"Text",doc,refs)
    assert calls==[(doc["id"],"Text",arm) for arm in ("dense","hybrid","graph")]
    assert result["added"]==[2] and result["displaced"]==[]
    vector, hybrid, graph=(result["contexts"][name] for name in ("dense","hybrid","graph"))
    assert vector["ids"]==[0,1] and vector["citation_ids"]==[1]
    assert vector["label"]=="Contradiction" and vector["path"][1]["via"]=="cosine"
    assert hybrid["ids"]==[0] and hybrid["label"]=="NotMentioned" and hybrid["citation_ids"]==[]
    assert graph["label"]==result["label"]=="Entailment"
    assert graph["citation_ids"]==result["citation_ids"]==[2]
    assert result["passages"][2]["text"]=="Third."
    assert result["relations"][0]["kind"]=="REFERS_TO"
    assert graph["retrieval_ms"]==0.1 and graph["inference_ms"]==15.5
    for ctx in result["contexts"].values():
        assert [p["span"] for p in ctx["path"]]==ctx["ids"]


@pytest.mark.asyncio
async def test_no_partial_comparison_after_an_unavailable_arm():
    doc,refs=terms.segment("1. **Duty**. File a notice.",expected=1)
    class Engine:
        doc_id=doc["id"]
        async def ask(self,did,q,arm):
            if arm=="hybrid":
                raise RuntimeError("Model busy")
            return dict(label="Entailment",cited=[0],retrieved=[0],source_tokens=4,
                        path=[{"via":"cosine","rank":1,"span":0}],
                        attempts=[{"retrieval_ms":1.0,"inference_ms":10.0}])
    with pytest.raises(RuntimeError,match="Model busy"):
        await terms.check(Engine(),"File a notice",doc,refs)
