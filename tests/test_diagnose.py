import pytest
from scripts.diagnose import breakdown


def test_coverage_answer_and_citation_are_separate():
    rows=[]
    for arm, label, cited, full in [
        ("dense","Contradiction",[2],False),
        ("hybrid","NotMentioned",[],False),
        ("graph","Entailment",[3],True),
    ]:
        rows.append(dict(arm=arm,label=label,cited=cited,gold="Contradiction",
                         gold_evidence=[2],evidence_complete=full,correct=label=="Contradiction",
                         agreement_id="private",hypothesis_id="x"))
    result=breakdown(rows)
    assert result["arms"]["dense"]["citation_overlaps_gold"]==1
    assert result["arms"]["graph"]["citation_overlaps_gold"]==0
    assert result["arms"]["hybrid"]["unresolved"]==1
    assert result["graph_vs_dense"]["newly_complete"]==1
    assert result["graph_vs_dense"]["newly_complete_losses"]==1
    assert "private" not in str(result)
    with pytest.raises(ValueError):
        breakdown(rows[:-1])
    with pytest.raises(ValueError):
        breakdown(rows+rows)


def test_net_accuracy_decomposes_without_silently_dropping_unannotated_questions():
    rows=[]
    for i,(g,d,marked) in enumerate([(True,False,True), (False,True,True), (True,True,True),
                                      (False,False,True), (False,False,False)]):
        for arm in ("dense","hybrid","graph"):
            full=g if arm=="graph" else d
            success=arm=="graph" if i in (0,2) else arm!="graph"
            label="Contradiction" if success else "NotMentioned"
            rows.append(dict(arm=arm,label=label,cited=[],gold="Contradiction" if marked else "Entailment",
                             gold_evidence=[2] if marked else [],evidence_complete=full,correct=success,
                             agreement_id="synthetic",hypothesis_id=str(i)))
    out=breakdown(rows)
    groups=out["graph_vs_dense"]["coverage_partition"]
    assert all(g["questions"]==1 for g in groups.values()) and len(groups)==5
    assert groups["graph_only"]["net_answers"]==1 and groups["unannotated"]["net_answers"]==-1
    assert sum(g["net_answers"] for g in groups.values())==-1
    assert out["arms"]["graph"]["complete_contradictions"]["Contradiction"]==2
    assert out["arms"]["dense"]["complete_contradictions"]["NotMentioned"]==1
