from __future__ import annotations

import networkx as nx
import pytest

from eagle.graph.algorithms import (
    beam_paths,
    personalized_pagerank,
    prize_collecting_steiner_tree,
    spreading_activation,
)


def chain():
    g = nx.Graph()
    nx.add_path(g, ["a", "b", "c", "d", "e"])
    return g


def test_ppr_is_distribution_and_decays_with_distance():
    p = personalized_pagerank(chain(), {"a": 1.0}, alpha=0.5)
    assert sum(p.values()) == pytest.approx(1.0, abs=1e-6)
    assert p["a"] > p["b"] > p["c"] > p["d"] > p["e"]


def test_ppr_matches_networkx():
    g = nx.karate_club_graph()
    seeds = {0: 1.0, 33: 0.5}
    ours = personalized_pagerank(g, seeds, alpha=0.15, tol=1e-12, max_iter=1000)
    ref = nx.pagerank(g, alpha=0.85, personalization=seeds, tol=1e-12, max_iter=1000, weight=None)
    for n in g:
        assert ours[n] == pytest.approx(ref[n], abs=1e-6)


def test_hub_dampening_reduces_hub_mass():
    g = nx.star_graph(30)  # node 0 is a hub
    g.add_edge(1, 100)
    plain = personalized_pagerank(g, {1: 1.0}, alpha=0.3)
    damp = personalized_pagerank(g, {1: 1.0}, alpha=0.3, hub_beta=1.0)
    assert damp[0] < plain[0]
    assert damp[100] > plain[100]


def test_ppr_empty_seeds():
    assert personalized_pagerank(chain(), {"zzz": 1.0}) == {}


def test_spreading_activation_query_gating():
    g = chain()
    rel = {"a": 1, "b": 1, "c": 0.0, "d": 1, "e": 1}
    act = spreading_activation(g, {"a": 1.0}, lambda n: rel[n], decay=0.9, threshold=0.01)
    assert "b" in act and act.get("c", 0.0) == 0.0 and "d" not in act  # irrelevant node blocks spread


def test_beam_paths_finds_bridge_and_dedupes():
    g = nx.Graph()
    nx.add_path(g, ["A", "x", "B"])
    nx.add_path(g, ["A", "y", "z", "B"])
    paths = beam_paths(g, ["A"], ["B"], lambda n: 1.0, lambda e: 1.0, max_len=4)
    seqs = [p.nodes for p in paths]
    assert ["A", "x", "B"] in seqs and ["A", "y", "z", "B"] in seqs
    assert len(seqs) == len({tuple(s) for s in seqs})


def test_beam_paths_prefers_relevant_intermediate():
    g = nx.Graph()
    nx.add_path(g, ["A", "good", "B"])
    nx.add_path(g, ["A", "bad", "B"])
    score = {"good": 1.0, "bad": 0.1, "A": 1.0, "B": 1.0}
    paths = beam_paths(g, ["A"], ["B"], lambda n: score[n], lambda e: 1.0)
    assert paths[0].nodes == ["A", "good", "B"]


def test_pcst_connects_terminals_and_prunes():
    g = nx.Graph()
    nx.add_path(g, ["t1", "m", "t2"], cost=1.0)
    g.add_edge("m", "junk", cost=1.0)
    g.add_edge("t2", "far", cost=5.0)
    tree = prize_collecting_steiner_tree(g, {"t1": 3.0, "t2": 3.0, "junk": 0.1, "far": 1.0}, lambda d: d["cost"])
    assert set(tree.nodes()) == {"t1", "m", "t2"}  # bridge 'm' kept; unprofitable leaves pruned


def test_sparse_cache_and_degree_cache_invalidate_on_mutation():
    import numpy as np
    from eagle.graph.algorithms import ppr_csr
    from eagle.graph.sparse_cache import SparseGraphCache
    from eagle.graph.store import MemoryGraphStore

    s = MemoryGraphStore()
    for n in "abc":
        s.upsert_node(n, "Entity")
    s.upsert_edge("a", "b", "REL", key="1")
    cache = SparseGraphCache(s, lambda d: 1.0)
    assert cache.get().nnz == 2 and s.degree("b") == 1
    s.upsert_edge("b", "c", "REL", key="2")
    assert cache.get().nnz == 4 and s.degree("b") == 2  # both caches rebuilt after mutation
    reset = np.zeros(3); reset[cache.index["a"]] = 1.0
    full = ppr_csr(cache.get(), reset, alpha=0.5)
    masked = ppr_csr(cache.get(), reset, alpha=0.5, mask=np.array([n != "c" for n in cache.nodes]))
    assert full[cache.index["c"]] > 0 and masked[cache.index["c"]] == 0  # masked node gets no mass
    assert abs(masked.sum() - 1.0) < 1e-6
