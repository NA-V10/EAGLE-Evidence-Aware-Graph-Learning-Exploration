"""Provider wiring: .env settings -> embedder / LLM / KB, caching, batching, error policy. No network."""

from __future__ import annotations

import json

import httpx
import numpy as np
import pytest

from eagle.canonical.models import SourceLocation
from eagle.config import Settings
from eagle.factory import MissingCredentialError, build_embedder, build_kb, check_settings, describe
from eagle.knowledge.extraction.text import LLMExtractor
from eagle.knowledge.models import Chunk
from eagle.knowledge_base import KnowledgeBase
from eagle.llm.base import ScriptedLLM, StructuredLLM
from eagle.llm.providers import CachedProvider, OpenAICompatibleProvider, ProviderConfigError
from eagle.retrieval.indexes import CachedEmbedder, HashingEmbedder, OpenAICompatibleEmbedder, Principal, VectorIndex


class CountingEmbedder(HashingEmbedder):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[int] = []

    def embed(self, texts):
        self.calls.append(len(texts))
        return super().embed(texts)


def _resp(status: int, body: dict | str, headers: dict | None = None) -> httpx.Response:
    content = body if isinstance(body, str) else json.dumps(body)
    return httpx.Response(status, content=content.encode(), headers=headers or {},
                          request=httpx.Request("POST", "https://example.test"))


# ------------------------------------------------------------------ batching / caching
def test_vector_index_batches_deferred_adds():
    emb = CountingEmbedder()
    vi = VectorIndex(emb)
    for i in range(50):
        vi.add_many([(f"e{i}", f"entity number {i}", "default", ())])
    vi.add_many([("e3", "entity number three replaced", "default", ())])  # re-add pending id
    vi.remove("e7")
    assert emb.calls == []  # nothing embedded yet
    hits = vi.search("entity number 5", 3, Principal())
    assert sorted(emb.calls) == [1, 49]  # the query + ONE batch of 49 items (50 ids, e7 removed)
    assert hits and hits[0][0] == "e5"
    assert vi.vector("e7") is None and vi.vector("e3") is not None


def test_cached_embedder_reuses_vectors(tmp_path):
    inner = CountingEmbedder()
    c1 = CachedEmbedder(inner, tmp_path / "e.sqlite")
    a = c1.embed(["alpha", "beta", "alpha"])
    assert inner.calls == [2]  # duplicates de-duplicated
    c2 = CachedEmbedder(inner, tmp_path / "e.sqlite")  # new process, same cache file
    b = c2.embed(["beta", "alpha"])
    assert inner.calls == [2] and c2.hits == 2
    assert np.allclose(a[1], b[0]) and np.allclose(a[0], b[1])


def test_openai_embedder_batches_and_checks_dim(monkeypatch):
    sent: list[dict] = []

    def fake_post(url, headers, json, timeout):
        sent.append(json)
        return _resp(200, {"data": [{"index": i, "embedding": [1.0, 0.0, 0.0]} for i in range(len(json["input"]))]})

    monkeypatch.setattr(httpx, "post", fake_post)
    e = OpenAICompatibleEmbedder("text-embedding-3-small", 3, "k", batch_size=2)
    out = e.embed(["a", "b", "c"])
    assert out.shape == (3, 3) and len(sent) == 2 and sent[0]["dimensions"] == 3
    bad = OpenAICompatibleEmbedder("other-model", 5, "k")
    with pytest.raises(ValueError, match="EAGLE_EMBEDDING_DIM"):
        bad.embed(["a"])


# ------------------------------------------------------------------ LLM provider policy
def test_openai_provider_adapts_parameters(monkeypatch):
    seen: list[dict] = []

    def fake_post(url, headers, json, timeout):
        seen.append(dict(json))
        if "temperature" in json:
            return _resp(400, {"error": {"message": "Unsupported value: 'temperature' does not support 0"}})
        return _resp(200, {"choices": [{"message": {"content": "ok"}}], "usage": {"prompt_tokens": 3}})

    monkeypatch.setattr(httpx, "post", fake_post)
    p = OpenAICompatibleProvider("gpt-6-luna", "k")
    assert p.complete("s", "u") == "ok"
    assert "max_completion_tokens" in seen[0] and "temperature" not in seen[-1]
    assert p.complete("s", "u") == "ok" and len(seen) == 3  # adaptation remembered
    assert p.usage["calls"] == 2


def test_auth_error_is_not_swallowed(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _resp(401, {"error": "bad key"}))
    p = OpenAICompatibleProvider("gpt-6-luna", "k")
    with pytest.raises(ProviderConfigError):
        p.complete("s", "u")
    chunk = Chunk(id="c1", doc_id="d1", source_id="s1", source_version=1, text="Alpha uses Beta.",
                  element_ids=["e1"], location=SourceLocation(line_start=1))
    with pytest.raises(ProviderConfigError):  # extraction must not turn this into a per-chunk warning
        LLMExtractor(StructuredLLM(p)).extract_chunk(chunk)


def test_cached_provider(tmp_path):
    inner = ScriptedLLM(["one"])
    c = CachedProvider(inner, tmp_path / "l.sqlite")
    assert c.complete("s", "u") == "one" and c.complete("s", "u") == "one"
    assert c.hits == 1 and c.misses == 1


# ------------------------------------------------------------------ factory / settings
def test_factory_offline_default_and_placeholder_keys():
    s = Settings()
    assert build_embedder(s).name.startswith("hashing")
    check_settings(s)
    bad = Settings(embedding_provider="openai_compatible", embedding_api_key="YOUR_OPENAI_API_KEY_HERE")
    with pytest.raises(MissingCredentialError):
        check_settings(bad)
    with pytest.raises(MissingCredentialError):
        build_embedder(bad)
    with pytest.raises(MissingCredentialError):
        check_settings(Settings(llm_provider="openai_compatible", llm_model="gpt-6-luna", llm_api_key=""))
    kb = build_kb(s)
    assert [e.name for e in kb.text_extractors] == ["pattern@1", "mention@1"]
    assert "embedder" in describe(kb)


# ------------------------------------------------------------------ deferred concurrent extraction
def _llm_answer(system: str, user: str) -> str:
    name = "Alpha" if "Alpha" in user else "Gamma"
    other = "Beta" if name == "Alpha" else "Delta"
    return json.dumps({"entities": [{"name": name, "type": "System"}, {"name": other, "type": "System"}],
                       "relations": [{"subject": name, "predicate": "uses", "object": other,
                                      "quote": f"{name} uses {other}", "confidence": 0.9}],
                       "claims": []})


def test_kb_deferred_llm_extraction_concurrent_and_capped():
    docs = {"a.txt": "Alpha uses Beta for storage.", "b.txt": "Gamma uses Delta for queues."}
    kb = KnowledgeBase(text_extractors=[LLMExtractor(StructuredLLM(ScriptedLLM(fn=_llm_answer)))],
                       extraction_workers=4)
    for uri, text in docs.items():
        kb.ingest_bytes(text.encode(), uri, finalize=False)
    assert not kb.facts  # deferred until finalize
    kb.finalize()
    assert len(kb.facts) == 2 and kb.extraction_log["deferred_extracted"] == 2

    capped = KnowledgeBase(text_extractors=[LLMExtractor(StructuredLLM(ScriptedLLM(fn=_llm_answer)))],
                           max_deferred_chunks=1)
    for uri, text in docs.items():
        capped.ingest_bytes(text.encode(), uri, finalize=False)
    capped.finalize()
    assert len(capped.facts) == 1 and capped.extraction_log["deferred_skipped_cap"] == 1


def test_openai_provider_race_and_model_error(monkeypatch):
    body = {"error": {"message": "Unsupported value: 'temperature' does not support 0 with this model.",
                      "type": "invalid_request_error", "param": "temperature", "code": "unsupported_value"}}
    p = OpenAICompatibleProvider("gpt-6-luna", "k")
    calls = {"n": 0}

    def fake_post(url, headers, json, timeout):
        calls["n"] += 1
        if calls["n"] == 1:
            p._send_temperature = False  # another thread adapted while this request was in flight
            return _resp(400, body)
        return _resp(200, {"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    assert p.complete("s", "u") == "ok"  # retried without temperature, not misreported as a model error
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _resp(400, {"error": {
        "message": "The model `gpt-x` does not exist", "param": "model", "code": "model_not_found"}}))
    with pytest.raises(ProviderConfigError):
        OpenAICompatibleProvider("gpt-x", "k").complete("s", "u")


def test_cached_provider_is_thread_safe(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    c = CachedProvider(ScriptedLLM(fn=lambda s, u: u.upper()), tmp_path / "l.sqlite")
    with ThreadPoolExecutor(8) as pool:
        outs = list(pool.map(lambda i: c.complete("s", f"q{i % 20}"), range(400)))
    assert outs == [f"Q{i % 20}" for i in range(400)]


# ------------------------------------------------------------------ graph backend and extraction scope
def test_graph_backend_setting_is_used(monkeypatch):
    made = []

    class FakeNeo4j:
        def __init__(self, uri, user, password, database=None):
            made.append((uri, user, password, database))

        def ensure_schema(self):
            made.append("schema")
    monkeypatch.setattr("eagle.graph.neo4j_store.Neo4jGraphStore", FakeNeo4j)
    kb = build_kb(Settings(_env_file=None, graph_backend="neo4j", neo4j_password="pw1234567"))
    assert isinstance(kb.graph, FakeNeo4j) and made == [("bolt://localhost:7687", "neo4j", "pw1234567", None), "schema"]
    assert type(build_kb(Settings(_env_file=None)).graph).__name__ == "MemoryGraphStore"


@pytest.mark.parametrize("over", [{"graph_backend": "neo4j"}, {"graph_backend": "sqlite"}])
def test_graph_backend_is_checked_at_startup(over):
    with pytest.raises((ValueError, MissingCredentialError)):
        check_settings(Settings(_env_file=None, **over))  # neo4j without a password, or an unknown backend


def test_llm_extraction_reads_prose_only():
    seen = []

    def model(system, user):
        seen.append(user)
        return '{"entities": [], "relations": [], "claims": []}'
    kb = KnowledgeBase(text_extractors=[LLMExtractor(StructuredLLM(ScriptedLLM(fn=model)))])
    kb.ingest_bytes(b"# T\n\nThe Ingest Service depends on the Message Queue.\n\n| Component | Language |\n|---|---|\n"
                    b"| Query Engine | Python |\n", "a.md")
    assert len(seen) == 1 and "Ingest Service" in seen[0] and "Python" not in seen[0]
