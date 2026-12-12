"""Versioned CSR snapshot of an in-memory graph, for whole-graph PPR without per-query subgraph export.

Rebuilt only when the store's ``version`` changes. Authorization is applied per query as a boolean
node mask (see ``ppr_csr(mask=...)``), so one matrix serves every principal.
Stores without a ``version``/``g`` (e.g. Neo4j) are not supported here; AER falls back to
``GraphStore.local_subgraph`` for them.
"""

from __future__ import annotations

from typing import Callable

import numpy as np
from scipy import sparse


class SparseGraphCache:
    def __init__(self, store, edge_weight: Callable[[dict], float]) -> None:
        self.store = store
        self.edge_weight = edge_weight
        self.version = -1
        self.nodes: list[str] = []
        self.index: dict[str, int] = {}
        self.adj: sparse.csr_matrix | None = None
        self._masks: dict[tuple, np.ndarray] = {}

    @staticmethod
    def supported(store) -> bool:
        return hasattr(store, "version") and hasattr(store, "g")

    def get(self) -> sparse.csr_matrix:
        if self.adj is None or self.version != self.store.version:
            self._rebuild()
        return self.adj

    def _rebuild(self) -> None:
        g = self.store.g
        self.nodes = list(g.nodes())
        self.index = {n: i for i, n in enumerate(self.nodes)}
        rows, cols, vals = [], [], []
        idx = self.index
        for u, v, d in g.edges(data=True):
            if u == v:
                continue
            w = self.edge_weight(d)
            if w > 0:
                iu, iv = idx[u], idx[v]
                rows += (iu, iv)
                cols += (iv, iu)
                vals += (w, w)
        n = len(self.nodes)
        self.adj = sparse.csr_matrix((vals, (rows, cols)), shape=(n, n))
        self.adj.sum_duplicates()
        self.version = self.store.version
        self._masks.clear()

    def mask(self, key: tuple, visible: Callable[[dict], bool]) -> np.ndarray:
        """Boolean visibility vector, cached per (graph version, principal key)."""
        self.get()
        k = (self.version, key)
        m = self._masks.get(k)
        if m is None:
            g = self.store.g
            m = np.fromiter((visible(g.nodes[n]) for n in self.nodes), dtype=bool, count=len(self.nodes))
            self._masks[k] = m
        return m
