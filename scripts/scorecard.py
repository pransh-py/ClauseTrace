"""Render an aggregate-only study page from the reviewed release, outside inference."""
from hashlib import sha256
from html import escape
from pathlib import Path
import json
import re
from tempfile import TemporaryDirectory

from scripts.package import ROOT, verified_report


def points(number):
    return f"{number*100:+.2f}".replace("-", "−")+" pp"


def comparison(data, arm, name):
    delta=data["comparisons"]["graph-minus-"+arm]
    lo,hi=delta["ci95"]
    note=" The interval includes zero." if lo<=0<=hi else ""
    pairs=" · ".join(f"{delta[key]:,} {single if delta[key]==1 else key}"
                    for key,single in (("wins","win"),("losses","loss"),("ties","tie")))
    return f"""<section class="panel padded">
      <h2>Graph vs. {name}</h2>
      <p class="delta">{points(delta['accuracy_difference'])}</p>
      <p>{pairs}</p>
      <p class="note">95% interval from {points(lo)} to {points(hi)}.{note}</p>
    </section>"""


def table(arms):
    def cost(v):
        return "Unknown" if v is None else f"${v:.6f}"

    metrics=[
        ("Accuracy",lambda x:f"{x['accuracy']:.2%}"),
        ("Correct",lambda x:f"{x['correct']:,}"),
        ("Macro F1",lambda x:f"{x['macro_f1']:.4f}"),
        ("Contradiction recall",lambda x:f"{x['contradiction_recall']:.2%}"),
        ("Full evidence",lambda x:f"{x['complete_evidence_coverage']:.2%}"),
        ("Invalid",lambda x:f"{x['invalid_predictions']:,}"),
        ("Mean latency",lambda x:f"{x['mean_latency_ms']:,.1f} ms"),
        ("Median",lambda x:f"{x['p50_latency_ms']:,.1f} ms"),
        ("95th percentile",lambda x:f"{x['p95_latency_ms']:,.1f} ms"),
        ("Setup",lambda x:f"{x['setup_elapsed_ms']/1000:,.1f} s"),
        ("Mean with setup",lambda x:f"{x['mean_latency_ms']+x['setup_elapsed_ms']/x['questions']:,.1f} ms"),
        ("API USD per check",lambda x:cost(x["fully_loaded_cost_per_question_usd"])),
    ]
    rows=[]
    for label,display in metrics:
        cells="".join("<td>"+display(arms[k])+"</td>" for k in ("dense","hybrid","graph"))
        rows.append(f'<tr><th scope="row">{label}</th>{cells}</tr>')
    return """<div class="panel score-table"><table>
      <caption>Measured results · 2,091 questions per method</caption>
      <thead><tr><th scope="col">Metric</th><th scope="col">Vector</th><th scope="col">Hybrid</th>
      <th scope="col">Graph</th></tr></thead><tbody>"""+"".join(rows)+"</tbody></table></div>"


def upload_results():
    """Render the separate human audit only when its published totals are available."""
    source=ROOT/"docs/WEB-READER.md"
    if not source.exists():
        return ""
    report=source.read_text(encoding="utf-8")
    rows=[]
    for heading,title in (("First try","First attempt"),("Replay after safeguards","Same questions after safeguards")):
        text=report.partition("### "+heading+"\n")[2].partition("\n### ")[0]
        total=re.search(r"^\| Total \|(?: \d+ \|){5}$",text,re.MULTILINE)
        if not total:
            return ""
        counts=[int(x) for x in total.group().split("|")[2:-1]]
        full,partial,wrong,declined,review=counts
        rows.append(f"""<div><h3>{title}</h3><strong>{full} of {sum(counts)} complete</strong>
          <p>{partial} partial · {wrong} wrong · {declined} declined · {review} for review</p></div>""")
    return f"""<section class="uploadStudy"><h2>Free-form questions</h2>
      <p>Reviewers scored answers across ten public NDA files and their amendments.
      This small study is separate from ContractNLI. The replay uses the same documents and questions.</p>
      <div class="attempts">{''.join(rows)}</div></section>"""


def results(data):
    if data is None:
        return """<div class="panel padded"><h2>No verified score in this build</h2>
        <p>The report appears here after all predictions are sealed, scored and replayed.
        Neither the public examples nor a partial test run provide an accuracy estimate.</p></div>"""
    ref=data["arms"]["train_majority"]
    dense,graph=(data["arms"][key] for key in ("dense","graph"))
    answers=graph["correct"]-dense["correct"]
    line=(f"Graph retrieval gave Qwen {abs(answers)} {'more' if answers>0 else 'fewer'} correct answers than vector search."
          if answers else "Graph and vector retrieval produced the same number of correct answers.")
    audit=data["context_audit"]
    if "answer_changed" in audit:
        line=(f"The graph pipeline answered {graph['correct']:,} questions correctly. "
              f"Vector search answered {dense['correct']:,} and reranked hybrid answered "
              f"{data['arms']['hybrid']['correct']:,}.")
    scores="".join(
        f'<div><dt>{name}</dt><dd>{data["arms"][key]["accuracy"]:.2%}</dd></div>'
        for key,name in (("dense","Vector"),("hybrid","Hybrid"),("graph","Graph"))
    )
    return f"""<dl class="scores" aria-label="Accuracy">{scores}</dl>
    <p class="finding">{line} The graph retrieved the full annotated evidence in
      {graph['complete_evidence_coverage']:.2%} of checks with evidence, compared with
      {dense['complete_evidence_coverage']:.2%} for vector search.</p>
    <div class="paired">
      {comparison(data,"dense","vector")}{comparison(data,"hybrid","hybrid")}
    </div>
    <p class="note">A win means the graph alone was right in that pair. Ties include shared mistakes.
      Intervals use 2,000 paired draws of whole agreements. Each pp is one percentage point.</p>
    {table(data["arms"])}
    <p class="costNote">Mean latency includes retrieval, inference and validation. The last two rows include setup.
      API charges exclude hardware, energy and hosting.</p>
    <details class="methodNotes"><summary>How the numbers were calculated</summary>
    <p><strong>Training majority</strong> got {ref['correct']:,} right ({ref['accuracy']:.2%}).
      This reference always uses the most common training label per hypothesis. It reads no agreement.</p>
    <p>Graph paths supplied passages for {audit['graph_augmented']:,} checks. The graph and hybrid selections
      differed on {audit['changed']:,} checks. Full evidence measures retrieval of every annotated span
      on checks with evidence. It does not measure answer accuracy.</p>
    <p>Hardware, energy and hosting are unpriced. Measurements vary with load on the shared Apple Silicon host.</p>
    <p>Run manifest SHA-256<br><code>{escape(data['manifest_sha256'])}</code></p></details>"""


def page(data,followup=False):
    lock="benchmark/evidence/protocol.lock.json" if followup else "benchmark/protocol.lock.json"
    protocol=sha256((ROOT/lock).read_bytes()).hexdigest()
    command="make eval" if followup or data is None else "make eval-original"
    context=""
    if followup:
        audit=data["context_audit"]
        matched=audit["with_matching_citation"]["graph"]
        evidence=data["arms"]["graph"]["annotated_questions"]
        context=f"""<section><h2>Graph evidence on ContractNLI</h2><p>Following graph links changed {audit['answer_changed']} answers compared with hybrid.
        The graph found all supporting passages on {audit['evidence_gained']} checks
        where hybrid missed some. It lost complete coverage on {audit['evidence_lost']} others.
        On {matched:,} of {evidence:,} checks with sources, it returned the right answer
        and cited at least one passage marked by the annotators.</p>
        <p>These results cover the 17 fixed statements in the NDA checklist.
        <a class="plain" href="/assets/study/original.html">See the first run on this split</a>.</p></section>"""
        method="""<p><strong>Hybrid</strong> combines vector and keyword search. A ranker trained
        on the 423 training agreements selects passages for the reader.</p>
        <p><strong>Graph</strong> uses that same ranker and follows SelfGraph links in HydraDB.
        Comparing graph with hybrid isolates what the links change. Comparing graph with vector
        measures the whole retrieval pipeline.</p>
        <p>All three use the same documents, 800-token evidence limit, frozen Qwen3 1.7B
        and trained classifier. The reader scores each passage against the statement.
        Only retrieval sees graph links.</p>"""
    else:
        method="""<p><strong>Hybrid</strong> combines those rankings with BM25 and the text introducing a list.</p>
        <p><strong>Graph</strong> starts with hybrid retrieval and follows SelfGraph relationships in HydraDB.
        A linked exception can displace another passage within the same budget.</p>
        <p>All methods use the same source documents, an 800-token evidence limit, the same prompt
        and local Qwen3 1.7B in 4-bit precision. The benchmark assesses a single contract at a time.
        The deal room demonstrates a separate multi-document workflow.</p>"""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ClauseTrace · ContractNLI comparison</title>
<link rel="icon" href="/assets/mark.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/identity.css"><link rel="stylesheet" href="/assets/site.css"><link rel="stylesheet" href="/assets/study.css"></head>
<body><header><div class="frame top">
<a class="brand" href="/"><img width="32" height="32" src="/assets/mark.svg" alt="">ClauseTrace</a>
<a class="quiet" href="/?view=check">Check a claim</a></div></header>
<main class="frame study">
<h1>ContractNLI</h1>
<p>Accuracy on the official test split across 123 agreements, 17 statements each and 2,091 checks per method. Failed checks count as wrong.</p>
{results(data)}
{upload_results() if followup else ""}
{context}
<section class="panel padded"><h2>Retrieval methods</h2>
<p><strong>Vector</strong> ranks BGE passage windows by cosine similarity.</p>
{method}</section>
<section><h2>Reproduction</h2>
<p>Run <code>{command}</code> from a clean checkout on Apple Silicon with Python 3.13 and Docker.
The report includes costs and latencies for every question. The scorer opens the answer key
only after all 6,273 predictions are sealed.</p>
<p class="note">Frozen protocol SHA-256<br><code>{protocol}</code></p>
<div class="flex wrap"><a class="btn alt" href="https://stanfordnlp.github.io/contract-nli/">Dataset and paper</a>
</div></section>
</main></body></html>
"""


def write(report,destination,evidence=None):
    data=None
    if report.exists():
        data=json.loads(verified_report(report.resolve())["summary.json"])
    original=None
    if evidence is not None and evidence.exists():
        from scripts.evidence_report import verify_pair
        _,files=verify_pair(evidence.resolve())
        if data is None:
            raise ValueError("The initial comparison is missing")
        original=page(data)
        data=json.loads(files["summary.json"])
        data["context_audit"]=json.loads(files["context.json"])
    html=page(data,original is not None)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as folder:
        if original:
            previous=Path(folder)/"original.html"
            previous.write_text(original,encoding="utf-8")
            previous.replace(destination.with_name("original.html"))
        stage=Path(folder)/"index.html"
        stage.write_text(html,encoding="utf-8")
        stage.replace(destination)
        public = []
        if data:
            for key,title in (("dense","Vector"), ("hybrid","Hybrid"), ("graph","Graph"), ("train_majority","Training majority")):
                arm = data["arms"][key]
                public.append({"title":title, **{k:arm.get(k) for k in (
                    "correct","accuracy","complete_evidence_coverage","mean_latency_ms")}})
        stats = Path(folder)/"summary.json"
        stats.write_text(json.dumps(public))
        stats.replace(destination.with_name("overview.json"))


if __name__=="__main__":
    write(ROOT/"benchmark/official",ROOT/"clausetrace/static/study/index.html",
          ROOT/"benchmark/evidence/observed")
