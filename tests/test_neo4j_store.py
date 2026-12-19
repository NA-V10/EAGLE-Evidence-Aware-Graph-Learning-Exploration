from __future__ import annotations

import os

import pytest

from eagle.graph.neo4j_store import _clean_props, _ident


def test_cypher_identifier_allowlist():
    assert _ident("DEPENDS_ON") == "DEPENDS_ON"
    for bad in ("X`]->() DETACH DELETE n //", "a b", "1abc", "", "x" * 65):
        with pytest.raises(ValueError):
            _ident(bad)


def test_clean_props():
    assert _clean_props({"a": None, "b": [1, 2], "c": {"x": 1}, "d": "s"}) == {"b": [1, 2], "c": "{'x': 1}", "d": "s"}


@pytest.mark.integration
@pytest.mark.skipif(not os.environ.get("EAGLE_NEO4J_TEST_URI"), reason="set EAGLE_NEO4J_TEST_URI/USER/PASSWORD")
def test_neo4j_roundtrip():
    from eagle.graph.neo4j_store import Neo4jGraphStore

    s = Neo4jGraphStore(os.environ["EAGLE_NEO4J_TEST_URI"], os.environ.get("EAGLE_NEO4J_TEST_USER", "neo4j"),
                        os.environ["EAGLE_NEO4J_TEST_PASSWORD"])
    try:
        s.ensure_schema()
        s.upsert_node("t_a", "Entity", name="A", workspace_id="test")
        s.upsert_node("t_b", "Entity", name="B", workspace_id="test")
        s.upsert_edge("t_a", "t_b", "DEPENDS_ON", key="k1", confidence=0.9)
        nbrs = s.neighbors("t_a")
        assert nbrs and nbrs[0][0] == "t_b" and nbrs[0][1]["type"] == "DEPENDS_ON"
        sub = s.local_subgraph(["t_a"], hops=1, max_nodes=10)
        assert set(sub.nodes()) == {"t_a", "t_b"}
    finally:
        s.remove_node("t_a")
        s.remove_node("t_b")
        s.close()


@pytest.mark.integration
@pytest.mark.skipif(not os.environ.get("EAGLE_NEO4J_TEST_URI"), reason="set EAGLE_NEO4J_TEST_URI/USER/PASSWORD")
def test_retrieval_is_the_same_on_neo4j_and_in_memory():
    """The whole pipeline on a real Neo4j: same passages, scores, facts and contradictions as in memory."""
    from conftest import CORPUS
    from eagle.graph.neo4j_store import Neo4jGraphStore
    from eagle.knowledge_base import KnowledgeBase
    from eagle.retrieval.aer import AdaptiveEvidenceRetriever

    s = Neo4jGraphStore(os.environ["EAGLE_NEO4J_TEST_URI"], os.environ.get("EAGLE_NEO4J_TEST_USER", "neo4j"),
                        os.environ["EAGLE_NEO4J_TEST_PASSWORD"])
    try:
        assert s.stats()["nodes"] == 0, "use an empty test database"
        s.ensure_schema()
        kbs = [KnowledgeBase(), KnowledgeBase(graph=s)]
        for kb in kbs:
            kb.ingest_path(CORPUS)
        mem = kbs[0].graph.stats()
        assert s.stats() == {"nodes": mem["nodes"], "edges": mem["edges"]}
        for q in ("How is the Ingest Service related to the Platform Cluster?", "What is the latency of the Query Engine?",
                  "What does the Ingest Service depend on?"):
            a, b = (AdaptiveEvidenceRetriever(kb).retrieve(q) for kb in kbs)
            assert [(c.chunk_id, c.score) for c in a.chunks] == [(c.chunk_id, c.score) for c in b.chunks], q
            # Neo4j returns neighbours in another order, so facts may be listed in another order
            assert a.status == b.status and {f.fact_id for f in a.facts} == {f.fact_id for f in b.facts}
            assert sorted(c.model_dump_json() for c in a.contradictions) == sorted(c.model_dump_json() for c in b.contradictions)
    finally:
        s._run("MATCH (n:Node) DETACH DELETE n")
        s.close()
