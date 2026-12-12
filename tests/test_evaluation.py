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
