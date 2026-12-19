"""Configuration. All settings come from environment variables (prefix ``EAGLE_``) or .env."""

from __future__ import annotations

from pydantic import BaseModel, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ExpansionWeights(BaseModel):
    """Weights of the AER expansion score (starting hypothesis — tuned experimentally)."""

    semantic: float = 0.40
    structural: float = 0.25
    relation: float = 0.15
    evidence: float = 0.10
    redundancy: float = 0.05
    cost: float = 0.05


class AERConfig(BaseModel):
    # candidate generation
    candidates_per_retriever: int = 20
    rrf_k: int = 60
    retriever_weights: dict[str, float] = Field(
        default_factory=lambda: {"dense": 1.0, "lexical": 1.0, "entity": 1.0}
    )
    # PPR
    ppr_alpha: float = 0.5  # restart probability (HippoRAG uses damping 0.5)
    ppr_degree_normalize: bool = True  # dampen hub nodes
    ppr_max_iter: int = 100
    ppr_tol: float = 1e-6
    # expansion
    expansion: ExpansionWeights = Field(default_factory=ExpansionWeights)
    beam_width: int = 8
    max_expansions: int = 200  # node-pop budget per round
    min_expansion_score: float = 0.05  # adaptive stopping threshold
    max_hops: int = 4  # safety bound only; expansion stops adaptively earlier
    hub_degree_threshold: int = 50
    # paths
    max_paths: int = 10
    max_path_len: int = 4
    # subgraph / context
    context_token_budget: int = 3000
    max_chunks: int = 12
    # final chunk score = sum_k w_k * component_k (hybrid, ppr and expansion normalized to [0,1]; boost = targeted/pinned)
    score_weights: dict[str, float] = Field(
        default_factory=lambda: {"hybrid": 0.6, "ppr": 0.2, "expansion": 0.3, "one_hop": 0.2, "hop": 0.9,
                                 "step": 1.5, "pick": 3.0, "boost": 1.0})
    min_relative_score: float = 0.35  # non-pinned chunks must score >= this fraction of the best chunk
    pinned_min_relative_score: float = 0.15  # pinned (path/claim/Steiner) evidence still needs this much relevance
    max_pinned_chunks: int = 4  # pins are capped so structural evidence cannot crowd out relevance
    max_pinned_paths: int = 3  # only the top-ranked paths pin their chunks
    path_entity_max_mentions: int = 50  # entities mentioned more often are 'generic' and skipped in path/Steiner search
    # adaptive loop
    # hop following (E7)
    hop_start_passages: int = 1  # passages describing the named entity to read the relation from
    hop_fanout: int = 2  # candidate role holders followed per passage
    hop_max_gap: int = 80  # characters between the role wording and a candidate name
    # one model pick over the hybrid results (only when a picker is configured)
    pick_candidates: int = 20  # passages shown to the model
    pick_search_depth: int = 100  # per index; a shallower search gives the model different passages than measured
    # LLM question splitting (E8, only when a splitter is configured)
    split_max_steps: int = 4
    split_read_passages: int = 6  # passages the model reads at a time
    split_read_batches: int = 2  # if a step stays unanswered, read the next batch(es) too
    split_pick: int = 12  # after the steps, the model orders this many top passages for the whole question (0 = off)
    split_use_graph: bool = False  # let PPR, paths and pins affect the ranking too (worse in runs 11-13)
    max_rounds: int = 1  # 1 = assess completeness once; more rounds add targeted searches (no gain on 2Wiki dev)
    max_query_seconds: float = 20.0
    coverage_threshold: float = 0.8
    min_independent_sources: int = 1

    @field_validator("ppr_alpha")
    @classmethod
    def _alpha_range(cls, v: float) -> float:
        if not 0.0 < v < 1.0:
            raise ValueError("ppr_alpha must be in (0, 1)")
        return v


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EAGLE_", env_file=".env", extra="ignore", env_nested_delimiter="__")

    env: str = "dev"
    data_dir: str = "./data"
    max_upload_bytes: int = 50 * 1024 * 1024
    allowed_url_schemes: list[str] = Field(default_factory=lambda: ["https"])

    graph_backend: str = "memory"  # memory | neo4j
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: SecretStr = SecretStr("")
    neo4j_database: str | None = None  # None = the server's default database

    vector_backend: str = "memory"  # memory | qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: SecretStr | None = None

    postgres_dsn: SecretStr | None = None

    embedding_provider: str = "hashing"  # hashing (offline, deterministic) | openai_compatible
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 384
    embedding_base_url: str | None = None
    embedding_api_key: SecretStr | None = None

    llm_provider: str = "none"  # none | openai_compatible | anthropic
    llm_model: str = ""
    llm_base_url: str | None = None
    llm_api_key: SecretStr | None = None
    llm_max_calls_per_query: int = 8
    llm_reasoning_effort: str | None = "low"  # reasoning models only; ignored/dropped where unsupported
    # API options on /retrieve that call the LLM. Each needs an LLM provider, its prices and the spending cap
    model_pick: bool = False  # allow {"pick_passages": true}: one call per question
    question_splitting: bool = False  # allow {"split_questions": true}: several calls, for multi-step questions
    api_llm_budget_inr: float | None = None  # shared cap; total, not per day; raise it to allow more
    # published prices of the LLM, used for the spending cap (USD per million tokens)
    llm_input_usd_per_m: float | None = None
    llm_output_usd_per_m: float | None = None
    inr_per_usd: float = 88.0
    # LLM extraction at ingestion costs one call per text chunk: off unless enabled explicitly
    llm_extraction: bool = False
    llm_max_extraction_chunks: int | None = None  # cost cap (first N chunks in ingestion order)
    extraction_workers: int = 8

    aer: AERConfig = Field(default_factory=AERConfig)


def get_settings() -> Settings:
    return Settings()
