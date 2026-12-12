from __future__ import annotations

import pytest

from eagle.evaluation.metrics import (
    abstention_scores, all_recall_at_k, irrelevant_context_ratio, mrr, ndcg_at_k, paired_bootstrap,
    precision_at_k, recall_at_k, recall_at_tokens,
)


def test_rank_metrics():
    ranked = ["a", "x", "b", "y"]
    gold = {"a", "b"}
    assert recall_at_k(ranked, gold, 2) == 0.5
    assert all_recall_at_k(ranked, gold, 3) == 1.0
    assert precision_at_k(ranked, gold, 4) == 0.5
    assert mrr(["x", "a"], gold) == 0.5
    assert ndcg_at_k(["a", "b"], gold, 10) == pytest.approx(1.0)
    assert ndcg_at_k(["x", "a", "b"], gold, 10) < 1.0


def test_token_budget_metrics():
    rt = [("a", 500), ("x", 600), ("b", 500)]
    assert recall_at_tokens(rt, {"a", "b"}, 1000) == 0.5
    assert recall_at_tokens(rt, {"a", "b"}, 2000) == 1.0
    assert irrelevant_context_ratio(rt, {"a", "b"}) == pytest.approx(600 / 1600)


def test_abstention_and_bootstrap():
    s = abstention_scores([True, False, True], [True, False, False])
    assert s["abstain_precision"] == 0.5 and s["abstain_recall"] == 1.0
    t = paired_bootstrap([0.0] * 50, [1.0] * 50, n=500)
    assert t["delta"] == 1.0 and t["p_value"] == 0.0


def test_custom_runner_end_to_end(tmp_path):
    from conftest import CORPUS
    from eagle.evaluation.runner import main
    main(["--custom", "evaluation/datasets/orion_custom.json", "--corpus-dir", str(CORPUS), "--out", str(tmp_path)])
    assert (tmp_path / "summary.md").exists() and (tmp_path / "results.json").exists()


def test_musique_gold_is_the_exact_passage_not_the_title(tmp_path):
    import json

    from eagle.evaluation.datasets import load_hipporag_corpus, load_hipporag_queries

    (tmp_path / "c.json").write_text(json.dumps([{"title": "Veldt", "text": "A town."}, {"title": "Veldt", "text": "A river."}]))
    (tmp_path / "q.json").write_text(json.dumps([{"id": "2hop__1", "question": "q", "paragraphs": [
        {"title": "Veldt", "paragraph_text": "A river.", "is_supporting": True}]}]))
    corpus = load_hipporag_corpus(tmp_path / "c.json")
    (q,) = load_hipporag_queries(tmp_path / "q.json", corpus=corpus)
    assert q.gold == {"Veldt#1"} and q.qtype == "2hop"


def test_question_splitting_and_its_control_run_in_the_ladder():
    import json

    from eagle.evaluation.datasets import BenchQuery, Passage
    from eagle.evaluation.runner import PICK, SPLIT, Experiment, build_passage_kb
    from eagle.llm.base import ScriptedLLM, StructuredLLM
    from eagle.retrieval.split import QuestionSplitter

    def model(system, user):
        if "Passages:" not in user:
            return json.dumps({"steps": ["Who made Beta?"]})
        return json.dumps({"answer": "x", "passages": [2]})

    ps = [Passage(key=k, text=f"{k}\n{k} was made by someone in a town.") for k in ("Alpha", "Beta", "Gamma")]
    kb, u = build_passage_kb(ps)
    q = BenchQuery(id="1", question="Who made Beta?", answer="", gold={"Beta"})
    exp = Experiment(kb, u, QuestionSplitter(StructuredLLM(ScriptedLLM(fn=model))))
    res = exp.run([q], only=["E0h_hybrid", PICK, SPLIT])
    second = res["per_query"]["E0h_hybrid"][0]["retrieved"][1]
    assert res["per_query"][PICK][0]["retrieved"][0] == second  # the picked passage moves to the top
    assert res["per_query"][PICK][0]["tokens"] < res["per_query"]["E0h_hybrid"][0]["tokens"]
    assert len(exp.split_log) == 1


def test_no_graph_ablation_never_touches_the_graph(monkeypatch):
    import json

    from eagle.evaluation.datasets import BenchQuery, Passage
    from eagle.evaluation.runner import SPLIT_PICK_NG, Experiment, build_passage_kb
    from eagle.llm.base import ScriptedLLM, StructuredLLM
    from eagle.retrieval.aer import AdaptiveEvidenceRetriever
    from eagle.retrieval.split import QuestionSplitter

    def model(system, user):
        if "Passages:" not in user:
            return json.dumps({"steps": ["Who made Beta?"]})
        return json.dumps({"answer": "x", "passages": [1]})

    def used(*a, **k):
        raise AssertionError("graph component used")
    for name in ("_anchor", "_ppr", "_expand", "_paths", "_steiner_chunks", "_follow_hops"):
        monkeypatch.setattr(AdaptiveEvidenceRetriever, name, used)
    kb, u = build_passage_kb([Passage(key=k, text=f"{k}\n{k} was made in a town.") for k in ("Alpha", "Beta")])
    exp = Experiment(kb, u, QuestionSplitter(StructuredLLM(ScriptedLLM(fn=model))))
    res = exp.run([BenchQuery(id="1", question="Who made Beta?", gold={"Beta"})], only=[SPLIT_PICK_NG])
    assert res["per_query"][SPLIT_PICK_NG][0]["R@2"] == 1.0
