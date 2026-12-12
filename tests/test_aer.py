from __future__ import annotations

import pytest

from conftest import CORPUS
from eagle.knowledge_base import KnowledgeBase
from eagle.retrieval.aer import AdaptiveEvidenceRetriever, AERFlags
from eagle.retrieval.coverage import ReqStatus
from eagle.retrieval.indexes import Principal
from eagle.retrieval.query import Intent, ReqKind, RuleBasedPlanner


def test_planner_multi_hop_and_attribute():
    p = RuleBasedPlanner().plan("How is the Ingest Service related to the Platform Cluster?")
    assert p.intent == Intent.MULTI_HOP
    assert p.entities == ["Ingest Service", "Platform Cluster"]
    assert [r.kind for r in p.requirements].count(ReqKind.RELATION) == 1
    p = RuleBasedPlanner().plan("What is the latency of Query Engine?")
    assert p.requirements[0].kind == ReqKind.ATTRIBUTE and p.requirements[0].attribute == "latency"
    p = RuleBasedPlanner().plan("Compare Orion and Vega in terms of latency")
    assert p.intent == Intent.COMPARISON and len(p.requirements) == 2


def test_simple_query_has_no_unnecessary_subrequirements():
    p = RuleBasedPlanner().plan("what does the system do")
    assert len(p.requirements) == 1 and p.requirements[0].kind == ReqKind.TOPIC


def test_multi_hop_bridge_retrieval(corpus_kb):
    r = AdaptiveEvidenceRetriever(corpus_kb).retrieve("How is the Ingest Service related to the Platform Cluster?")
    assert r.status == "answerable" and r.coverage.complete
    texts = " ".join(c.text for c in r.chunks)
    assert "depends on the Message Queue" in texts and "part of the Platform Cluster" in texts
    assert any("Message Queue" in p.labels for p in r.paths)  # bridge entity on a reasoning path
    rel = next(x for x in r.coverage.results if x.kind == ReqKind.RELATION)
    assert rel.status == ReqStatus.SATISFIED and rel.independent_sources == 2
    assert all(c.reasons for c in r.chunks)  # every chunk explains why it was retrieved


def test_contradiction_is_surfaced_not_resolved(corpus_kb):
    r = AdaptiveEvidenceRetriever(corpus_kb).retrieve("What is the latency of Query Engine?")
    assert r.status == "partial"
    assert r.contradictions and set(r.contradictions[0].values) == {"95 ms", "120 ms"}
    cites = " ".join(r.contradictions[0].citations)
    assert "metrics.csv" in cites and "architecture.md" in cites
    assert r.coverage.results[0].status == ReqStatus.CONFLICTING


def test_unknown_entity_yields_insufficient_evidence(corpus_kb):
    r = AdaptiveEvidenceRetriever(corpus_kb).retrieve("Which team maintains the Zephyr Gateway?")
    assert r.status == "insufficient_evidence"
    assert r.unresolved_entities == ["Zephyr Gateway"]
    assert "entity 'Zephyr Gateway' unknown" in r.coverage.missing


def test_cross_format_code_and_prose(corpus_kb):
    r = AdaptiveEvidenceRetriever(corpus_kb).retrieve("How does the Query Engine use the VectorStore?")
    assert r.status == "answerable"
    kinds = {c.uri.split(".")[-1] for c in r.chunks}
    assert {"md", "py"} <= kinds  # design doc + implementation retrieved together


def test_relevance_floor_keeps_context_small(corpus_kb):
    r = AdaptiveEvidenceRetriever(corpus_kb).retrieve("How is the Ingest Service related to the Platform Cluster?")
    assert len(r.chunks) <= 6


def test_ablation_flags_run(corpus_kb):
    q = "How is the Ingest Service related to the Platform Cluster?"
    for flags in (AERFlags(False, False, False, False, False, False), AERFlags(True, False, False, False, False, False),
                  AERFlags(True, True, False, False, False, False), AERFlags()):
        r = AdaptiveEvidenceRetriever(corpus_kb, flags=flags).retrieve(q)
        assert r.chunks
        assert (r.coverage is None) == (not flags.use_completeness)


def test_acl_prevents_leakage():
    kb = KnowledgeBase()
    kb.ingest_bytes((CORPUS / "architecture.md").read_bytes(), "architecture.md", finalize=False)
    kb.ingest_bytes(b"# Secret\n\nThe Platform Cluster stores data in Vault Prime.\n", "secret.md", acl=["admins"])
    q = "Where does the Platform Cluster store data?"
    outsider = AdaptiveEvidenceRetriever(kb).retrieve(q, Principal("default", frozenset({"alice"})))
    assert all("Vault Prime" not in c.text for c in outsider.chunks)
    assert all("Vault Prime" not in f.object for f in outsider.facts)
    insider = AdaptiveEvidenceRetriever(kb).retrieve(q, Principal("default", frozenset({"admins"})))
    assert any("Vault Prime" in c.text for c in insider.chunks)


def test_workspace_isolation():
    kb = KnowledgeBase()
    kb.ingest_bytes(b"# A\n\nThe Orion system uses Kafka.\n", "a.md", workspace_id="ws1")
    r = AdaptiveEvidenceRetriever(kb).retrieve("What does Orion use?", Principal("ws2"))
    assert r.chunks == []


def test_result_is_json_serializable(corpus_kb):
    r = AdaptiveEvidenceRetriever(corpus_kb).retrieve("How is the Ingest Service related to the Platform Cluster?")
    js = r.model_dump_json()
    assert "coverage" in js and r.to_text().startswith("QUERY:")


def test_textual_mention_satisfies_entity_without_graph_entity():
    """Regression (2Wiki dev run 1): entities absent from the graph caused 100% abstention."""
    from eagle.retrieval.coverage import CompletenessEngine, EvidenceState
    plan = RuleBasedPlanner().plan("When did Lothair Ii's mother die?")
    st = EvidenceState(anchors={}, chunk_ids=["c1"], chunk_text={"c1": "Lothair II was a king. His mother was Ermengarde."},
                       chunk_source={"c1": "s1"})
    cov = CompletenessEngine().evaluate(plan, st)
    assert cov.results[0].status == ReqStatus.SATISFIED and "verbatim" in cov.results[0].reason
    st_empty = EvidenceState(anchors={}, chunk_ids=["c1"], chunk_text={"c1": "Unrelated text."})
    assert CompletenessEngine().evaluate(plan, st_empty).status == "insufficient"


def test_open_relation_requirement(corpus_kb):
    plan = RuleBasedPlanner().plan("What does the Ingest Service depend on?")
    assert any(r.kind == ReqKind.RELATION and r.entities == ["Ingest Service"] for r in plan.requirements)
    r = AdaptiveEvidenceRetriever(corpus_kb).retrieve("What does the Ingest Service depend on?")
    rel = next(x for x in r.coverage.results if x.kind == ReqKind.RELATION)
    assert rel.status == ReqStatus.SATISFIED and rel.supporting_fact_ids
    r2 = AdaptiveEvidenceRetriever(corpus_kb).retrieve("What does the Platform Cluster import?")
    rel2 = next(x for x in r2.coverage.results if x.kind == ReqKind.RELATION)
    assert rel2.status != ReqStatus.SATISFIED  # no import relation exists -> not complete


def test_ranked_candidates_extend_selected_context(corpus_kb):
    r = AdaptiveEvidenceRetriever(corpus_kb).retrieve("How is the Ingest Service related to the Platform Cluster?")
    sel = [c.chunk_id for c in r.chunks]
    assert r.ranked_candidates[: len(sel)] == sel
    assert len(set(r.ranked_candidates)) == len(r.ranked_candidates)


def test_conflict_only_coverage_stops_early(corpus_kb):
    from eagle.config import AERConfig
    r = AdaptiveEvidenceRetriever(corpus_kb, config=AERConfig(max_rounds=3)).retrieve("What is the latency of Query Engine?")
    assert r.rounds == 1
    assert any(t.get("reason", "").startswith("only unresolved conflicts") for t in r.trace)


def test_pinned_evidence_is_capped(corpus_kb):
    from eagle.config import AERConfig
    cfg = AERConfig(max_pinned_chunks=1, min_relative_score=0.99)
    r = AdaptiveEvidenceRetriever(corpus_kb, config=cfg).retrieve(
        "How is the Ingest Service related to the Platform Cluster?")
    pinned_reasons = ("lies on a reasoning path", "evidence for fact on reasoning path", "part of the compact")
    # with a near-1.0 relevance floor, only the top chunk and at most one pin can enter
    assert len(r.chunks) <= 2
    assert all(c.reasons for c in r.chunks)
