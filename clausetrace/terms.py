"""Read-only public standard terms. No visitor-provided URLs or document content."""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from .config import HOME
from .validation import validate_reading

REVISION="2a3068b6c0ab6015c440f541d5b215bc3ac2f4cb"
RAW=f"https://raw.githubusercontent.com/CommonPaper/Mutual-NDA/{REVISION}/Mutual-NDA.md"
PAGE=f"https://github.com/CommonPaper/Mutual-NDA/blob/{REVISION}/Mutual-NDA.md"
SHA="51accb97035821280371ff3088871e3866927ef0ce60e64ed5244883f11b6cfe"
TARGET=HOME/"sources"/"Mutual-NDA.md"
_READING_CUE=re.compile(
    r"\b(?:to\s+the\s+extent\s+(?:legally\s+)?permitted|only\s+if|provided(?=\s*\()|"
    r"provided(?:\s*,?\s*however\s*,?)?\s+that|subject\s+to|other\s+than|"
    r"notwithstanding|unless|except(?:ion(?:s)?|(?:\s+(?:as|for|that))?)|however)\b",re.I)


def segment(markdown,expected=11):
    parts,refs,spans=[],[],[]
    cursor=0
    for line,raw in enumerate(markdown.splitlines(),1):
        match=re.match(r"^(\d+)\. \*\*(.+?)\*\*\. (.+)$",raw)
        if not match:
            continue
        section,title,body=match.groups()
        if int(section)!=len(parts)+1:
            raise ValueError("Unexpected section sequence")
        body=body.replace('<span class="coverpage_link">',"").replace("</span>","").replace("**","")
        heading=f"{section}. {title}. "
        paragraph=heading+body
        # Keep the heading on the first sentence. Offsets index the normalized text.
        boundaries=[0]+[len(heading)+m.end() for m in re.finditer(r"(?<=[.!?])\s+(?=[A-Z“])",body)]
        for start,end in zip(boundaries,boundaries[1:]+[len(paragraph)],strict=True):
            text=paragraph[start:end].rstrip()
            a=cursor+start
            span=[a,a+len(text)]
            spans.append(span)
            refs.append(dict(section=int(section),heading=title,line=line,text=text,range=span))
        parts.append(paragraph)
        cursor+=len(paragraph)+1
    if len(parts)!=expected:
        raise ValueError("Incomplete standard terms")
    text="\n".join(parts)
    return {"id":"commonpaper-"+sha256(text.encode()).hexdigest()[:16],"text":text,"spans":spans},refs


def read(path:Path=TARGET):
    raw=path.read_bytes()
    if sha256(raw).hexdigest()!=SHA:
        raise ValueError("Source hash mismatch")
    return segment(raw.decode("utf-8"))


def acquire():
    if not TARGET.exists():
        TARGET.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with TemporaryDirectory(dir=TARGET.parent) as tmp:
            dest=Path(tmp)/TARGET.name
            subprocess.run(["curl","--fail","--silent","--show-error","--retry","2","--max-time","18",
                            "--proto","=https",RAW,"--output",str(dest)],check=True)
            read(dest)
            dest.replace(TARGET)
    _,refs=read()
    print(f"Verified Common Paper Mutual NDA v1.0 · 11 clauses · {len(refs)} passages")


def review_cues(refs,contexts,relations):
    """Up to eight source-ordered language cues, not applicability or answer judgments.

    Keep the first literal cue per passage. Section proximity is independent of the
    graph; QUALIFIES must retain an actual returned edge's source-to-target direction.
    seen_by records retrieval input membership, not citation or model understanding.
    """
    arms=("dense","hybrid","graph")
    valid=lambda i:type(i) is int and 0<=i<len(refs)
    seen={arm:{i for i in contexts.get(arm,{}).get("ids",()) if valid(i)} for arm in arms}
    selected=set().union(*seen.values())
    cited={i for arm in arms for i in contexts.get(arm,{}).get("citation_ids",()) if i in seen[arm]}

    def endpoint(value):
        match=re.fullmatch(r"span:(0|[1-9][0-9]*)",value) if isinstance(value,str) else None
        if not match or len(match[1])>len(str(len(refs))):
            return None
        value=int(match[1])
        return value if value<len(refs) else None

    links={}
    for relation in relations:
        if not isinstance(relation,dict) or relation.get("kind")!="QUALIFIES":
            continue
        source,anchor=endpoint(relation.get("src")),endpoint(relation.get("dst"))
        path_span=relation.get("span")
        if (source is None or anchor is None or source==anchor or not valid(path_span)
                or path_span not in seen["graph"] or path_span not in (source,anchor)):
            continue
        links.setdefault(source,set()).add(anchor)
    cues=[]
    for span,ref in enumerate(refs):
        match=_READING_CUE.search(ref["text"])
        if not match:
            continue
        anchors=links.get(span)
        via="QUALIFIES" if anchors else "same section"
        if not anchors:
            anchors={i for i in selected if refs[i]["section"]==ref["section"]}
        if not anchors:
            continue
        distinct={i for i in anchors if i!=span}
        anchor=min(distinct or anchors,key=lambda i:(i not in cited,abs(i-span),i))
        cues.append(dict(span=span,anchor=anchor,via=via,cue=match[0],
                         seen_by=[arm for arm in arms if span in seen[arm]]))
        if len(cues)==8:
            break
    return cues


async def check(engine,claim,doc,refs):
    if engine.doc_id is None:
        await engine.index(doc)
    if engine.doc_id!=doc["id"]:
        raise ValueError("Public source revision unavailable")
    contexts={}
    for arm in ("dense","hybrid","graph"):
        result=await engine.ask(doc["id"],claim,arm)
        validate_reading(result,len(refs))
        timing,=result["attempts"]
        contexts[arm]=dict(
            ids=result["retrieved"],tokens=result["source_tokens"],label=result["label"],
            citation_ids=result["cited"],retrieval_ms=timing["retrieval_ms"],
            inference_ms=timing["inference_ms"],
            path=[{k:v for k,v in p.items() if k in ("span","via","rank","child")}
                  for p in result["path"]])
        if arm=="graph":
            relations=[{**{k:e[k] for k in ("src","dst","kind")},"span":p["span"]}
                       for p in result["path"] if p["via"]=="HydraDB" for e in p.get("edges",())]
    hybrid=set(contexts["hybrid"]["ids"])
    graph=contexts["graph"]
    selected=set(graph["ids"])
    added=[i for i in graph["ids"] if i not in hybrid]
    displaced=[i for i in contexts["hybrid"]["ids"] if i not in selected]
    return dict(corpus="commonpaper",label=graph["label"],citation_ids=graph["citation_ids"],
                contexts=contexts,relations=relations,added=added,displaced=displaced,
                review_cues=review_cues(refs,contexts,relations),
                passages=refs,url=PAGE,source_sha256=SHA,revision=REVISION)


if __name__=="__main__":
    acquire()
