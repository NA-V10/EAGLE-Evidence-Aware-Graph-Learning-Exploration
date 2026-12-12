"""Storage-independent graph algorithms used by AER.

All functions take a NetworkX (Multi)(Di)Graph snapshot and treat it as UNDIRECTED for
reachability (knowledge-graph edge direction is semantic, not navigational).
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from typing import Callable, Iterable

import networkx as nx
import numpy as np
from scipy import sparse


# --------------------------------------------------------------------------- PPR
def personalized_pagerank(
    g: nx.Graph,
    seeds: dict[str, float],
    *,
    alpha: float = 0.5,
    edge_weight: Callable[[dict], float] | None = None,
    hub_beta: float = 0.0,
    max_iter: int = 100,
    tol: float = 1e-6,
) -> dict[str, float]:
    """Personalized PageRank by power iteration on a sparse matrix.

    alpha: restart (teleport) probability. HippoRAG uses damping 0.5, i.e. alpha = 0.5.
    seeds: node -> non-negative reset weight (normalized internally).
    edge_weight: edge-attribute dict -> weight (default 1). Parallel edges are summed.
    hub_beta: hub dampening. The weight of every edge entering v is multiplied by deg(v)^-hub_beta,
              so random-walk mass is not funnelled into high-degree hubs (0 = plain PPR).
    Dangling mass is returned to the seed distribution.
    """
    nodes = list(g.nodes())
    if not nodes:
        return {}
    idx = {n: i for i, n in enumerate(nodes)}
    reset = np.zeros(len(nodes))
    for n, w in seeds.items():
        if n in idx and w > 0:
            reset[idx[n]] += w
    if reset.sum() == 0:
        return {}
    reset /= reset.sum()

    rows, cols, vals = [], [], []
    multi = g.is_multigraph()
    edges = g.edges(keys=True, data=True) if multi else ((u, v, None, d) for u, v, d in g.edges(data=True))
    for u, v, _, d in edges:
        if u == v:
            continue
        w = edge_weight(d) if edge_weight else 1.0
        if w <= 0:
            continue
        rows += [idx[u], idx[v]]
        cols += [idx[v], idx[u]]
        vals += [w, w]
    n = len(nodes)
    a = sparse.csr_matrix((vals, (rows, cols)), shape=(n, n))  # duplicates summed
    x = ppr_csr(a, reset, alpha=alpha, hub_beta=hub_beta, max_iter=max_iter, tol=tol)
    return {nodes[i]: float(x[i]) for i in range(n) if x[i] > 0}


def ppr_csr(a: sparse.csr_matrix, reset: np.ndarray, *, alpha: float = 0.5, hub_beta: float = 0.0,
            max_iter: int = 100, tol: float = 1e-6, mask: np.ndarray | None = None) -> np.ndarray:
    """PPR core on a symmetric weighted adjacency matrix.

    mask: optional boolean vector; masked-out nodes are removed exactly (A' = M A M), which is how
    retrieval-time authorization is applied without rebuilding the matrix.
    """
    if mask is not None:
        m = sparse.diags(mask.astype(np.float64))
        a = (m @ a @ m).tocsr()
        reset = reset * mask
    total = reset.sum()
    if total <= 0:
        return np.zeros(a.shape[0])
    reset = reset / total
    if hub_beta > 0:
        deg = np.diff(a.indptr) if (a.data > 0).all() else np.asarray((a > 0).sum(axis=0)).ravel()
        a = a @ sparse.diags(np.power(np.maximum(deg, 1), -hub_beta))
    out_w = np.asarray(a.sum(axis=1)).ravel()
    dangling = out_w == 0
    inv = np.where(dangling, 0.0, 1.0 / np.where(dangling, 1.0, out_w))
    p_t = (sparse.diags(inv) @ a).T.tocsr()  # column-stochastic transpose
    x = reset.copy()
    for _ in range(max_iter):
        x_new = (1 - alpha) * (p_t @ x + x[dangling].sum() * reset) + alpha * reset
        if np.abs(x_new - x).sum() < tol:
            return x_new
        x = x_new
    return x


# --------------------------------------------------------------------------- spreading activation
def spreading_activation(
    g: nx.Graph,
    seeds: dict[str, float],
    relevance: Callable[[str], float],
    *,
    decay: float = 0.6,
    threshold: float = 0.02,
    max_fanout: int = 30,
    max_steps: int = 4,
    edge_weight: Callable[[dict], float] | None = None,
) -> dict[str, float]:
    """Query-aware constrained spreading activation.

    A node fires if its activation >= threshold. Activation passed to a neighbour m is
        a(n) * decay * w(n,m) * relevance(m) / sqrt(deg(n))
    — gating by the neighbour's query relevance (the 'query-aware' part), and fan-out damping by
    sqrt degree (hub constraint). Nodes with degree > max_fanout fire only to their top-relevance
    max_fanout neighbours. Each node fires at most once (cycle safety).
    """
    act: dict[str, float] = {n: s for n, s in seeds.items() if n in g}
    fired: set[str] = set()
    frontier = [n for n in act if act[n] >= threshold]
    und = g.to_undirected(as_view=True) if g.is_directed() else g
    for _ in range(max_steps):
        nxt: set[str] = set()
        for n in frontier:
            if n in fired:
                continue
            fired.add(n)
            nbrs = list(und.neighbors(n))
            if len(nbrs) > max_fanout:
                nbrs = sorted(nbrs, key=lambda m: (-relevance(m), m))[:max_fanout]
            norm = math.sqrt(max(len(nbrs), 1))
            for m in nbrs:
                w = 1.0
                if edge_weight is not None:
                    data = und.get_edge_data(n, m) or {}
                    if g.is_multigraph():
                        w = max((edge_weight(d) for d in data.values()), default=1.0)
                    else:
                        w = edge_weight(data)
                delta = act[n] * decay * w * relevance(m) / norm
                if delta <= 0:
                    continue
                act[m] = act.get(m, 0.0) + delta
                if act[m] >= threshold and m not in fired:
                    nxt.add(m)
        if not nxt:
            break
        frontier = sorted(nxt)
    return act


# --------------------------------------------------------------------------- paths
@dataclass(order=True)
class ScoredPath:
    score: float
    nodes: list[str] = field(compare=False)
    edges: list[dict] = field(compare=False)


def beam_paths(
    g: nx.Graph,
    sources: Iterable[str],
    targets: Iterable[str] | None,
    node_score: Callable[[str], float],
    edge_score: Callable[[dict], float],
    *,
    beam_width: int = 8,
    max_len: int = 4,
    max_paths: int = 10,
) -> list[ScoredPath]:
    """Beam search over a NetworkX graph (undirected view). See ``beam_paths_fn``."""
    und = g.to_undirected(as_view=True) if g.is_directed() else g

    def nbrs(n: str) -> list[tuple[str, dict]]:
        out = []
        for m in und.neighbors(n):
            data = und.get_edge_data(n, m) or {}
            out.append((m, max(data.values(), key=edge_score) if g.is_multigraph() else data))
        return out

    return beam_paths_fn(nbrs, [s for s in sources if s in g], targets, node_score, edge_score,
                         beam_width=beam_width, max_len=max_len, max_paths=max_paths)


def beam_paths_fn(
    neighbors: Callable[[str], list[tuple[str, dict]]],
    sources: Iterable[str],
    targets: Iterable[str] | None,
    node_score: Callable[[str], float],
    edge_score: Callable[[dict], float],
    *,
    beam_width: int = 8,
    max_len: int = 4,
    max_paths: int = 10,
    max_fanout: int = 200,
) -> list[ScoredPath]:
    """Query-conditioned beam search over simple paths, driven by a neighbour function (storage-agnostic).

    Path score = mean over steps of (edge_score(e) * node_score(next)): length-normalized, so longer paths
    are neither automatically preferred nor penalized; per-step quality counts. Parallel edges between the
    same pair: the best-scoring one is used. With ``targets``, only paths ending in a target are returned.
    ``max_fanout`` bounds work at hub nodes (highest edge scores kept).
    """
    tgt = set(targets) if targets is not None else None
    beam: list[tuple[float, list[str], list[dict], float]] = [(0.0, [s], [], 0.0) for s in sources]
    results: list[ScoredPath] = []
    for _ in range(max_len):
        cand: list[tuple[float, list[str], list[dict], float]] = []
        for _, nodes, edges, total in beam:
            last = nodes[-1]
            best_edge: dict[str, tuple[float, dict]] = {}
            for m, ed in neighbors(last):
                if m in nodes:
                    continue
                es = edge_score(ed)
                if m not in best_edge or es > best_edge[m][0]:
                    best_edge[m] = (es, ed)
            items = sorted(best_edge.items(), key=lambda kv: (-kv[1][0], kv[0]))[:max_fanout]
            for m, (es, ed) in items:
                step = es * node_score(m)
                if step <= 0:
                    continue
                new_total = total + step
                avg = new_total / (len(edges) + 1)
                path = (avg, nodes + [m], edges + [{**ed, "_u": last, "_v": m}], new_total)
                cand.append(path)
                if tgt is None or m in tgt:
                    results.append(ScoredPath(avg, path[1], path[2]))
        if not cand:
            break
        cand.sort(key=lambda x: (-x[0], x[1]))
        beam = cand[:beam_width]
    seen: set[tuple[str, ...]] = set()
    uniq: list[ScoredPath] = []
    for p in sorted(results, key=lambda p: (-p.score, p.nodes)):
        key = tuple(p.nodes)
        if key in seen or tuple(reversed(key)) in seen:
            continue
        seen.add(key)
        uniq.append(p)
        if len(uniq) >= max_paths:
            break
    return uniq


# --------------------------------------------------------------------------- PCST
def prize_collecting_steiner_tree(
    g: nx.Graph,
    prizes: dict[str, float],
    edge_cost: Callable[[dict], float],
    *,
    root: str | None = None,
    max_nodes: int = 60,
) -> nx.Graph:
    """Greedy Prize-Collecting Steiner Tree heuristic (NOT the Goemans–Williamson approximation).

    1. Start from ``root`` (or the highest-prize node).
    2. Repeatedly attach the prize node whose cheapest connecting path to the current tree has the
       best net gain  prize(v) - pathcost  (> 0), adding all intermediate (bridge) nodes.
    3. Strong pruning: repeatedly remove leaves whose prize < cost of their attaching edge.
    Complexity: O(T * (E + V log V)) for T terminals via multi-source Dijkstra from the tree.
    """
    und = nx.Graph()
    for u, v, d in (g.edges(data=True) if not g.is_multigraph() else ((u, v, d) for u, v, _, d in g.edges(keys=True, data=True))):
        if u == v:
            continue
        c = max(edge_cost(d), 1e-9)
        if not und.has_edge(u, v) or und[u][v]["cost"] > c:
            und.add_edge(u, v, cost=c, data=d)
    for n in g.nodes():
        und.add_node(n)
    terminals = {n: p for n, p in prizes.items() if n in und and p > 0}
    if not terminals:
        return nx.Graph()
    start = root if root in und else max(terminals, key=lambda n: (terminals[n], n))
    tree = nx.Graph()
    tree.add_node(start)
    remaining = dict(terminals)
    remaining.pop(start, None)
    while remaining and tree.number_of_nodes() < max_nodes:
        dist, paths = nx.multi_source_dijkstra(und, set(tree.nodes()), weight="cost")
        best, best_gain = None, 0.0
        for v, p in remaining.items():
            if v in dist:
                gain = p - dist[v]
                if gain > best_gain or (gain == best_gain and best is not None and v < best):
                    best, best_gain = v, gain
        if best is None:
            break
        path = paths[best]
        for a, b in zip(path, path[1:]):
            tree.add_edge(a, b, cost=und[a][b]["cost"], data=und[a][b]["data"])
        for n in path:
            remaining.pop(n, None)
    # strong pruning of unprofitable leaves (never prune the start node)
    changed = True
    while changed:
        changed = False
        for leaf in [n for n in tree.nodes() if tree.degree(n) == 1 and n != start]:
            nbr = next(iter(tree.neighbors(leaf)))
            if prizes.get(leaf, 0.0) < tree[leaf][nbr]["cost"]:
                tree.remove_node(leaf)
                changed = True
    return tree


def leiden_or_louvain_communities(g: nx.Graph, seed: int = 42, resolution: float = 1.0) -> list[set[str]]:
    """Community detection. NetworkX provides Louvain; Leiden (via graspologic/igraph) is a planned upgrade."""
    und = nx.Graph()
    for u, v in g.edges():
        if u != v:
            und.add_edge(u, v)
    und.add_nodes_from(g.nodes())
    return [set(c) for c in nx.community.louvain_communities(und, seed=seed, resolution=resolution)]


def top_k(scores: dict[str, float], k: int) -> list[tuple[str, float]]:
    return heapq.nlargest(k, scores.items(), key=lambda x: (x[1], x[0]))
