"""Neo4j backend for ``GraphStore``.

STATUS: integration-tested against Neo4j 5.26 (tests/test_neo4j_store.py): retrieval gives the same results as
the in-memory store on the test corpus. Every call is one round trip, so loading a large corpus is slow.

Safety: all values are passed as query parameters. Labels and relationship types cannot be
parameterized in Cypher, so they are validated against a strict identifier allowlist pattern
before interpolation.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

import networkx as nx

_IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")


def _ident(s: str) -> str:
    if not _IDENT.match(s):
        raise ValueError(f"unsafe Cypher identifier: {s!r}")
    return s


def _clean_props(props: dict[str, Any]) -> dict[str, Any]:
    """Neo4j properties must be primitives or homogeneous lists; drop None, stringify the rest."""
    out: dict[str, Any] = {}
    for k, v in props.items():
        if v is None:
            continue
        if isinstance(v, (str, int, float, bool)) or (isinstance(v, list) and all(isinstance(x, (str, int, float, bool)) for x in v)):
            out[k] = v
        else:
            out[k] = str(v)
    return out


class Neo4jGraphStore:
    def __init__(self, uri: str, user: str, password: str, database: str | None = None) -> None:
        from neo4j import GraphDatabase

        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.database = database

    def close(self) -> None:
        self.driver.close()

    def ensure_schema(self) -> None:
        self._run("CREATE CONSTRAINT node_id IF NOT EXISTS FOR (n:Node) REQUIRE n.id IS UNIQUE")
        self._run("CREATE INDEX node_type IF NOT EXISTS FOR (n:Node) ON (n.type)")
        self._run("CREATE INDEX node_ws IF NOT EXISTS FOR (n:Node) ON (n.workspace_id)")

    def _run(self, query: str, **params: Any) -> list[dict[str, Any]]:
        with self.driver.session(database=self.database) as s:
            return [r.data() for r in s.run(query, **params)]

    def upsert_node(self, node_id: str, node_type: str, **props: Any) -> None:
        label = _ident(node_type)
        self._run(f"MERGE (n:Node {{id: $id}}) SET n:{label}, n += $props, n.type = $type",
                  id=node_id, type=node_type, props=_clean_props(props))

    def upsert_edge(self, src: str, dst: str, edge_type: str, key: str, **props: Any) -> None:
        rel = _ident(edge_type)
        res = self._run(
            f"MATCH (a:Node {{id: $src}}), (b:Node {{id: $dst}}) "
            f"MERGE (a)-[r:{rel} {{key: $key}}]->(b) SET r += $props RETURN count(r) AS c",
            src=src, dst=dst, key=key, props=_clean_props(props))
        if not res or res[0]["c"] == 0:
            raise KeyError(f"edge endpoint missing: {src} -> {dst}")

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        res = self._run("MATCH (n:Node {id: $id}) RETURN properties(n) AS p", id=node_id)
        return res[0]["p"] if res else None

    def neighbors(self, node_id: str, edge_types: Iterable[str] | None = None) -> list[tuple[str, dict[str, Any]]]:
        types = [_ident(t) for t in edge_types] if edge_types is not None else None
        res = self._run(
            "MATCH (a:Node {id: $id})-[r]-(b:Node) "
            "WHERE $types IS NULL OR type(r) IN $types "
            "RETURN b.id AS nid, type(r) AS type, properties(r) AS p, startNode(r).id AS src, endNode(r).id AS dst",
            id=node_id, types=types)
        return [(r["nid"], {**r["p"], "type": r["type"], "src": r["src"], "dst": r["dst"],
                            "direction": "out" if r["src"] == node_id else "in"}) for r in res]

    def degree(self, node_id: str) -> int:
        res = self._run("MATCH (n:Node {id: $id}) RETURN COUNT { (n)--() } AS d", id=node_id)
        return res[0]["d"] if res else 0

    def remove_node(self, node_id: str) -> None:
        self._run("MATCH (n:Node {id: $id}) DETACH DELETE n", id=node_id)

    def remove_edge(self, src: str, dst: str, key: str) -> None:
        self._run("MATCH (:Node {id: $src})-[r {key: $key}]->(:Node {id: $dst}) DELETE r", src=src, dst=dst, key=key)

    def nodes_by_type(self, node_type: str) -> list[dict[str, Any]]:
        return [r["p"] for r in self._run("MATCH (n:Node {type: $t}) RETURN properties(n) AS p", t=node_type)]

    def local_subgraph(self, seeds: Iterable[str], hops: int, max_nodes: int) -> nx.MultiDiGraph:
        """Breadth-first, one query per hop, like MemoryGraphStore (a variable-length Cypher path would enumerate
        every path, which explodes on hub nodes)."""
        frontier = sorted(set(seeds))
        frontier = [r["id"] for r in self._run("MATCH (n:Node) WHERE n.id IN $ids RETURN n.id AS id", ids=frontier)]
        keep: dict[str, None] = dict.fromkeys(frontier)
        for _ in range(int(hops)):
            if not frontier or len(keep) >= max_nodes:
                break
            rows = self._run("MATCH (a:Node)--(b:Node) WHERE a.id IN $ids RETURN DISTINCT b.id AS id ORDER BY id",
                             ids=frontier)
            nxt = [r["id"] for r in rows if r["id"] not in keep][: max(0, max_nodes - len(keep))]
            keep.update(dict.fromkeys(nxt))
            frontier = nxt
        ids = list(keep)
        g = nx.MultiDiGraph()
        for r in self._run("MATCH (n:Node) WHERE n.id IN $ids RETURN properties(n) AS p", ids=ids):
            g.add_node(r["p"]["id"], **r["p"])
        for r in self._run("MATCH (a:Node)-[r]->(b:Node) WHERE a.id IN $ids AND b.id IN $ids "
                           "RETURN a.id AS a, b.id AS b, type(r) AS t, properties(r) AS p", ids=ids):
            props = dict(r["p"])
            key = props.pop("key", None)
            g.add_edge(r["a"], r["b"], key=key, **{**props, "type": r["t"]})
        return g

    def stats(self) -> dict[str, int]:
        n = self._run("MATCH (n:Node) RETURN count(n) AS c")[0]["c"]
        e = self._run("MATCH ()-[r]->() RETURN count(r) AS c")[0]["c"]
        return {"nodes": n, "edges": e}
