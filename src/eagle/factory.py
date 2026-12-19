"""Build runtime components from ``Settings`` (environment variables / ``.env``).

This is the only place where provider settings become objects, so the API, the CLI and the evaluation
tools behave the same way. Nothing here logs or returns API keys; ``describe()`` gives a key-free summary.

    EAGLE_EMBEDDING_PROVIDER = hashing | openai_compatible
    EAGLE_LLM_PROVIDER       = none | openai_compatible | anthropic

Remote embeddings and LLM completions are cached on disk under ``<data_dir>/cache/`` (hashes and vectors /
response text only), so reruns of the same corpus do not pay again.
"""

from __future__ import annotations

from pathlib import Path

from eagle.config import Settings
from eagle.knowledge.extraction.text import LLMExtractor, MentionExtractor, PatternExtractor
from eagle.llm.base import StructuredLLM
from eagle.retrieval.indexes import CachedEmbedder, HashingEmbedder, OpenAICompatibleEmbedder

_PLACEHOLDER_MARKERS = ("your_", "_here", "placeholder", "changeme", "xxx")


class MissingCredentialError(RuntimeError):
    pass


def _key(secret, what: str) -> str:
    value = secret.get_secret_value().strip() if secret is not None else ""
    if not value or any(m in value.lower() for m in _PLACEHOLDER_MARKERS):
        raise MissingCredentialError(
            f"{what} is not set (or still the placeholder). Put the real key in .env; it is never logged.")
    return value


def _cache_dir(settings: Settings) -> Path:
    return Path(settings.data_dir) / "cache"


def build_embedder(settings: Settings, *, cache: bool = True):
    provider = settings.embedding_provider.lower()
    if provider == "hashing":
        return HashingEmbedder(dim=settings.embedding_dim)
    if provider == "openai_compatible":
        inner = OpenAICompatibleEmbedder(
            model=settings.embedding_model, dim=settings.embedding_dim,
            api_key=_key(settings.embedding_api_key, "EAGLE_EMBEDDING_API_KEY"),
            base_url=settings.embedding_base_url or "https://api.openai.com/v1")
        return CachedEmbedder(inner, _cache_dir(settings) / "embeddings.sqlite") if cache else inner
    raise ValueError(f"unknown EAGLE_EMBEDDING_PROVIDER '{settings.embedding_provider}'")


def build_llm_provider(settings: Settings, *, cache: bool = True, ledger=None):
    """Returns a raw provider (``complete(system, user)``) or None when EAGLE_LLM_PROVIDER=none.
    With a ``ledger`` (SpendLedger) every uncached call counts towards its rupee cap."""
    from eagle.llm.providers import AnthropicProvider, CachedProvider, OpenAICompatibleProvider

    provider = settings.llm_provider.lower()
    if provider == "none":
        return None
    if not settings.llm_model:
        raise ValueError("EAGLE_LLM_MODEL is empty")
    if provider == "openai_compatible":
        p = OpenAICompatibleProvider(settings.llm_model, _key(settings.llm_api_key, "EAGLE_LLM_API_KEY"),
                                     base_url=settings.llm_base_url or "https://api.openai.com/v1",
                                     reasoning_effort=settings.llm_reasoning_effort)
    elif provider == "anthropic":
        p = AnthropicProvider(settings.llm_model, _key(settings.llm_api_key, "EAGLE_LLM_API_KEY"),
                              base_url=settings.llm_base_url or "https://api.anthropic.com")
    else:
        raise ValueError(f"unknown EAGLE_LLM_PROVIDER '{settings.llm_provider}'")
    if ledger is not None:
        from eagle.llm.budget import MeteredProvider, Prices

        if settings.llm_input_usd_per_m is None or settings.llm_output_usd_per_m is None:
            raise ValueError("a spending cap needs EAGLE_LLM_INPUT_USD_PER_M and EAGLE_LLM_OUTPUT_USD_PER_M")
        p = MeteredProvider(p, ledger, Prices(settings.llm_input_usd_per_m, settings.llm_output_usd_per_m,
                                              settings.inr_per_usd))
    return CachedProvider(p, _cache_dir(settings) / "llm.sqlite") if cache else p


def build_splitter(settings: Settings, *, budget_inr: float, budget_name: str = "question-splitting"):
    """LLM question splitting for AER. Always capped: total spend under ``budget_name`` never passes
    ``budget_inr``, across runs (ledger in ``<data_dir>/spend.sqlite``)."""
    from eagle.llm.budget import SpendLedger
    from eagle.retrieval.split import QuestionSplitter

    ledger = SpendLedger(Path(settings.data_dir) / "spend.sqlite", budget_name, budget_inr)
    provider = build_llm_provider(settings, ledger=ledger)
    if provider is None:
        raise ValueError("question splitting needs EAGLE_LLM_PROVIDER")
    splitter = QuestionSplitter(StructuredLLM(provider, max_retries=1, max_tokens=1500))
    splitter.ledger = ledger
    return splitter


def build_graph(settings: Settings):
    """The graph store: in memory (default) or Neo4j. Neo4j holds the graph only; chunks, evidence and indexes stay
    in memory, so it does not replace saving the knowledge base."""
    backend = settings.graph_backend.lower()
    if backend == "memory":
        return None  # KnowledgeBase creates a MemoryGraphStore
    if backend != "neo4j":
        raise ValueError(f"unknown EAGLE_GRAPH_BACKEND '{settings.graph_backend}'")
    from eagle.graph.neo4j_store import Neo4jGraphStore

    store = Neo4jGraphStore(settings.neo4j_uri, settings.neo4j_user,
                            _key(settings.neo4j_password, "EAGLE_NEO4J_PASSWORD"), database=settings.neo4j_database)
    store.ensure_schema()
    return store


def build_text_extractors(settings: Settings, *, llm_extract: bool, max_llm_calls: int | None = None,
                          ledger=None) -> list:
    """Offline extractors always run. The LLM extractor is added only when asked for (it costs money) and a
    provider is configured. With a ``ledger`` its spending is capped in rupees."""
    extractors: list = [PatternExtractor(), MentionExtractor()]
    if llm_extract:
        provider = build_llm_provider(settings, ledger=ledger)
        if provider is None:
            raise ValueError("LLM extraction requested but EAGLE_LLM_PROVIDER=none")
        model = settings.llm_model.replace("/", "_")
        extractors.append(LLMExtractor(StructuredLLM(provider, max_calls=max_llm_calls), name=f"llm:{model}@2"))
    return extractors


def build_kb(settings: Settings | None = None, *, llm_extract: bool | None = None,
             max_llm_chunks: int | None = None, workers: int | None = None, extraction_ledger=None):
    """KnowledgeBase wired from settings. ``max_llm_chunks`` caps how many chunks get LLM extraction
    (first N in ingestion order); the call budget allows 3 attempts per chunk."""
    from eagle.knowledge_base import KnowledgeBase

    settings = settings or Settings()
    llm_extract = settings.llm_extraction if llm_extract is None else llm_extract
    max_llm_chunks = settings.llm_max_extraction_chunks if max_llm_chunks is None else max_llm_chunks
    workers = settings.extraction_workers if workers is None else workers
    max_calls = None if max_llm_chunks is None else 3 * max_llm_chunks
    return KnowledgeBase(embedder=build_embedder(settings),
                         graph=build_graph(settings),
                         text_extractors=build_text_extractors(settings, llm_extract=llm_extract,
                                                               max_llm_calls=max_calls, ledger=extraction_ledger),
                         config=settings.aer, max_upload_bytes=settings.max_upload_bytes,
                         extraction_workers=workers, max_deferred_chunks=max_llm_chunks)


def describe(kb) -> dict:
    """Key-free summary of the models and their usage/caching, for run metadata."""
    out: dict = {"embedder": kb.embedder.name}
    if hasattr(kb.embedder, "hits"):
        out["embedding_cache"] = {"hits": kb.embedder.hits, "misses": kb.embedder.misses}
        inner = getattr(kb.embedder, "inner", None)
        if inner is not None and hasattr(inner, "requests"):
            out["embedding_requests"] = inner.requests
    for ex in kb.text_extractors:
        llm = getattr(ex, "llm", None)
        if llm is None:
            continue
        prov = llm.provider
        out["llm"] = {"extractor": ex.name, "calls": llm.calls, "budget": llm.max_calls,
                      "usage": dict(getattr(prov, "usage", {}) or {})}
        if hasattr(prov, "hits"):
            out["llm"]["cache"] = {"hits": prov.hits, "misses": prov.misses}
    out["extraction"] = dict(getattr(kb, "extraction_log", {}))
    return out


def check_settings(settings: Settings) -> None:
    """Fail fast (at startup) on missing/placeholder credentials or unknown providers. No network calls."""
    if settings.embedding_provider.lower() == "openai_compatible":
        _key(settings.embedding_api_key, "EAGLE_EMBEDDING_API_KEY")
    elif settings.embedding_provider.lower() != "hashing":
        raise ValueError(f"unknown EAGLE_EMBEDDING_PROVIDER '{settings.embedding_provider}'")
    if settings.llm_provider.lower() != "none":
        if settings.llm_provider.lower() not in ("openai_compatible", "anthropic"):
            raise ValueError(f"unknown EAGLE_LLM_PROVIDER '{settings.llm_provider}'")
        _key(settings.llm_api_key, "EAGLE_LLM_API_KEY")
    if settings.graph_backend.lower() == "neo4j":
        _key(settings.neo4j_password, "EAGLE_NEO4J_PASSWORD")
    elif settings.graph_backend.lower() != "memory":
        raise ValueError(f"unknown EAGLE_GRAPH_BACKEND '{settings.graph_backend}'")
    for on, name in ((settings.model_pick, "EAGLE_MODEL_PICK"), (settings.question_splitting, "EAGLE_QUESTION_SPLITTING")):
        if not on:
            continue
        if settings.llm_provider.lower() == "none":
            raise ValueError(f"{name}=true needs EAGLE_LLM_PROVIDER")
        if not settings.api_llm_budget_inr:
            raise ValueError(f"{name}=true needs a cap: EAGLE_API_LLM_BUDGET_INR")
        if settings.llm_input_usd_per_m is None or settings.llm_output_usd_per_m is None:
            raise ValueError(f"{name}=true needs EAGLE_LLM_INPUT_USD_PER_M and EAGLE_LLM_OUTPUT_USD_PER_M")
