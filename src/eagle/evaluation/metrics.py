"""Deterministic, ID-based retrieval metrics (no LLM judge). Definitions follow
research/evaluation_methodology.md §2. Queries with empty gold sets are excluded from averages
(reported separately) rather than scored 0.
"""

from __future__ import annotations

import math
import random
from statistics import mean
from typing import Sequence


def recall_at_k(ranked: Sequence[str], gold: set[str], k: int) -> float:
    return len(set(ranked[:k]) & gold) / len(gold)


def all_recall_at_k(ranked: Sequence[str], gold: set[str], k: int) -> float:
    return float(gold <= set(ranked[:k]))


def precision_at_k(ranked: Sequence[str], gold: set[str], k: int) -> float:
    top = list(dict.fromkeys(ranked))[:k]
    return len(set(top) & gold) / max(len(top), 1)


def mrr(ranked: Sequence[str], gold: set[str]) -> float:
    for i, r in enumerate(ranked, 1):
        if r in gold:
            return 1.0 / i
    return 0.0


def ndcg_at_k(ranked: Sequence[str], gold: set[str], k: int) -> float:
    seen: set[str] = set()
    dcg = 0.0
    for i, r in enumerate(ranked[:k], 1):
        if r in gold and r not in seen:
            dcg += 1.0 / math.log2(i + 1)
            seen.add(r)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(gold), k) + 1))
    return dcg / idcg if idcg else 0.0


def recall_at_tokens(ranked_with_tokens: Sequence[tuple[str, int]], gold: set[str], budget: int) -> float:
    """Evidence recall when the context is truncated to ``budget`` tokens (matched-budget metric)."""
    used, got = 0, set()
    for doc, toks in ranked_with_tokens:
        if used + toks > budget:
            break
        used += toks
        if doc in gold:
            got.add(doc)
    return len(got) / len(gold)


def irrelevant_context_ratio(ranked_with_tokens: Sequence[tuple[str, int]], gold: set[str]) -> float:
    """Share of context tokens that come from non-gold passages."""
    total = sum(t for _, t in ranked_with_tokens)
    bad = sum(t for d, t in ranked_with_tokens if d not in gold)
    return bad / total if total else 0.0


def abstention_scores(predicted_abstain: Sequence[bool], should_abstain: Sequence[bool]) -> dict[str, float]:
    tp = sum(p and s for p, s in zip(predicted_abstain, should_abstain))
    fp = sum(p and not s for p, s in zip(predicted_abstain, should_abstain))
    fn = sum((not p) and s for p, s in zip(predicted_abstain, should_abstain))
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"abstain_precision": prec, "abstain_recall": rec, "abstain_f1": f1}


def paired_bootstrap(a: Sequence[float], b: Sequence[float], n: int = 10_000, seed: int = 0) -> dict[str, float]:
    """Paired bootstrap over queries for mean(b) - mean(a). Returns delta, 95% CI and one-sided p (b <= a)."""
    assert len(a) == len(b) and a
    rng = random.Random(seed)
    m = len(a)
    diffs = [y - x for x, y in zip(a, b)]
    deltas = []
    for _ in range(n):
        s = [diffs[rng.randrange(m)] for _ in range(m)]
        deltas.append(sum(s) / m)
    deltas.sort()
    return {"delta": mean(diffs), "ci_low": deltas[int(0.025 * n)], "ci_high": deltas[int(0.975 * n) - 1],
            "p_value": sum(d <= 0 for d in deltas) / n}
