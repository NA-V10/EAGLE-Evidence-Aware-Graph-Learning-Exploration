"""Neo4j backend for ``GraphStore``.

STATUS: implemented against the Neo4j Python driver API but NOT yet integration-tested
(Docker daemon was unavailable during development). See docs/IMPLEMENTATION_STATUS.md.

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
        hops = int(hops)
        res = self._run(
            f"MATCH (s:Node) WHERE s.id IN $seeds "
            f"MATCH p=(s)-[*0..{hops}]-(m:Node) WITH DISTINCT m LIMIT $max "
            "WITH collect(m) AS ns UNWIND ns AS a "
            "OPTIONAL MATCH (a)-[r]->(b) WHERE b IN ns "
            "RETURN properties(a) AS a, type(r) AS t, properties(r) AS rp, b.id AS b",
            seeds=list(seeds), max=max_nodes)
        g = nx.MultiDiGraph()
        for row in res:
            g.add_node(row["a"]["id"], **row["a"])
        for row in res:
            if row["t"] is not None:
                g.add_edge(row["a"]["id"], row["b"], key=row["rp"].get("key"), type=row["t"], **row["rp"])
        return g

    def stats(self) -> dict[str, int]:
        n = self._run("MATCH (n:Node) RETURN count(n) AS c")[0]["c"]
        e = self._run("MATCH ()-[r]->() RETURN count(r) AS c")[0]["c"]
        return {"nodes": n, "edges": e}
