"""Graph storage abstraction.

AER never talks to a database directly; it uses this protocol. Graph algorithms that need a
whole (sub)graph (PPR, Steiner) call ``local_subgraph`` and run in NetworkX, so the algorithms
are independent of the storage engine.

Node dict: {"id", "type", "name", "text"?, "workspace_id", "acl", ...props}
Edge dict: {"src", "dst", "type", "key", ...props}  (facts carry "fact_id", "confidence", "evidence_ids")
"""

from __future__ import annotations

from typing import Any, Iterable, Protocol

import networkx as nx


class GraphStore(Protocol):
    def upsert_node(self, node_id: str, node_type: str, **props: Any) -> None: ...
    def upsert_edge(self, src: str, dst: str, edge_type: str, key: str, **props: Any) -> None: ...
    def get_node(self, node_id: str) -> dict[str, Any] | None: ...
    def neighbors(self, node_id: str, edge_types: Iterable[str] | None = None) -> list[tuple[str, dict[str, Any]]]: ...
    def degree(self, node_id: str) -> int: ...
    def remove_node(self, node_id: str) -> None: ...
    def remove_edge(self, src: str, dst: str, key: str) -> None: ...
    def nodes_by_type(self, node_type: str) -> list[dict[str, Any]]: ...
    def local_subgraph(self, seeds: Iterable[str], hops: int, max_nodes: int) -> nx.MultiDiGraph: ...
    def stats(self) -> dict[str, int]: ...


class MemoryGraphStore:
    """NetworkX MultiDiGraph backend. Edges are stored directed; traversal treats them as undirected."""

    def __init__(self) -> None:
        self.g = nx.MultiDiGraph()
        self.version = 0  # incremented on every mutation; lets derived structures (sparse cache) invalidate

    def upsert_node(self, node_id: str, node_type: str, **props: Any) -> None:
        self.version += 1
        if node_id in self.g:
            self.g.nodes[node_id].update(props, type=node_type)
        else:
            self.g.add_node(node_id, id=node_id, type=node_type, **props)

    def upsert_edge(self, src: str, dst: str, edge_type: str, key: str, **props: Any) -> None:
        self.version += 1
        for n in (src, dst):
            if n not in self.g:
                raise KeyError(f"edge endpoint {n} does not exist")
        if self.g.has_edge(src, dst, key):
            self.g.edges[src, dst, key].update(props, type=edge_type)
        else:
            self.g.add_edge(src, dst, key=key, type=edge_type, **props)

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        return dict(self.g.nodes[node_id]) if node_id in self.g else None

    def neighbors(self, node_id: str, edge_types: Iterable[str] | None = None) -> list[tuple[str, dict[str, Any]]]:
        if node_id not in self.g:
            return []
        allowed = set(edge_types) if edge_types is not None else None
        out: list[tuple[str, dict[str, Any]]] = []
        for _, v, k, d in self.g.out_edges(node_id, keys=True, data=True):
            if allowed is None or d["type"] in allowed:
                out.append((v, {**d, "src": node_id, "dst": v, "key": k, "direction": "out"}))
        for u, _, k, d in self.g.in_edges(node_id, keys=True, data=True):
            if allowed is None or d["type"] in allowed:
                out.append((u, {**d, "src": u, "dst": node_id, "key": k, "direction": "in"}))
        return out

    def degree(self, node_id: str) -> int:
        """Edge count incident to node (parallel edges counted). Cached per graph version."""
        if getattr(self, "_deg_version", None) != self.version:
            self._deg_cache: dict[str, int] = {}
            self._deg_version = self.version
        d = self._deg_cache.get(node_id)
        if d is None:
            d = self._deg_cache[node_id] = self.g.degree(node_id) if node_id in self.g else 0
        return d

    def remove_node(self, node_id: str) -> None:
        self.version += 1
        if node_id in self.g:
            self.g.remove_node(node_id)

    def remove_edge(self, src: str, dst: str, key: str) -> None:
        self.version += 1
        if self.g.has_edge(src, dst, key):
            self.g.remove_edge(src, dst, key)

    def nodes_by_type(self, node_type: str) -> list[dict[str, Any]]:
        return [dict(d) for _, d in self.g.nodes(data=True) if d.get("type") == node_type]

    def local_subgraph(self, seeds: Iterable[str], hops: int, max_nodes: int) -> nx.MultiDiGraph:
        frontier = [s for s in seeds if s in self.g]
        keep: set[str] = set(frontier)
        for _ in range(hops):
            nxt: list[str] = []
            for n in frontier:
                for m in nx.all_neighbors(self.g, n):
                    if m not in keep:
                        keep.add(m)
                        nxt.append(m)
                        if len(keep) >= max_nodes:
                            return self.g.subgraph(keep).copy()
            frontier = nxt
        return self.g.subgraph(keep).copy()

    def stats(self) -> dict[str, int]:
        counts: dict[str, int] = {"nodes": self.g.number_of_nodes(), "edges": self.g.number_of_edges()}
        for _, d in self.g.nodes(data=True):
            counts[f"node:{d.get('type')}"] = counts.get(f"node:{d.get('type')}", 0) + 1
        return counts
