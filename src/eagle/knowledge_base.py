"""KnowledgeBase: ingestion -> chunking -> extraction -> entity resolution -> graph + indexes.

Idempotency & versioning
- source_id = f(workspace, uri); doc_id = f(source_id, content_hash).
- Same doc_id again                -> no-op ("unchanged").
- Same source, new content hash    -> new version; the previous version's chunks are removed from
  indexes and graph, its facts lose that version's evidence (facts with no remaining evidence are
  marked superseded and kept in history), its claims are archived with ``valid_until`` set.
- Everything derived is keyed by deterministic ids, so a crashed ingest can simply be retried.

Graph layout (heterogeneous, evidence-linked)
  Document -[CONTAINS]-> DocumentVersion -[CONTAINS]-> Section -[CONTAINS]-> Chunk -[MENTIONS]-> Entity
  Entity -[<predicate>]-> Entity          (fact edges: fact_id, confidence, verification, evidence_ids)
  Entity -[HAS_ATTRIBUTE]-> Claim -[DERIVED_FROM]-> Chunk
  Claim -[CONTRADICTS]-> Claim
"""

from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field

from eagle.canonical.models import CanonicalDocument
from eagle.config import AERConfig
from eagle.graph.store import GraphStore, MemoryGraphStore
from eagle.ids import stable_id
from eagle.ingestion.adapters.code import CodeAdapter
from eagle.ingestion.adapters.documents import HtmlAdapter, PypdfAdapter, TextAdapter
from eagle.ingestion.adapters.markdown import MarkdownAdapter
from eagle.ingestion.adapters.tabular import CsvAdapter, XlsxAdapter
from eagle.ingestion.base import AdapterRegistry
from eagle.ingestion.chunking import StructuralChunker
from eagle.ingestion.security import IngestionRejected, validate_payload
from eagle.knowledge.contradiction import Contradiction, detect_contradictions
from eagle.knowledge.entity_resolution import EntityResolver
from eagle.knowledge.extraction.structural import StructuralExtractor, resolve_code_references
from eagle.knowledge.extraction.text import GazetteerLinker, MentionExtractor, PatternExtractor
from eagle.knowledge.models import (
    Chunk,
    Claim,
    EdgeType,
    Entity,
    Evidence,
    ExtractionResult,
    Fact,
    NodeType,
)
from eagle.retrieval.indexes import BM25Index, Embedder, HashingEmbedder, VectorIndex

SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".mypy_cache",
             ".pytest_cache", ".tox", ".idea", ".vscode", "target"}


class IngestReport(BaseModel):
    uri: str
    status: str  # created | unchanged | new_version | rejected | unsupported
    doc_id: str | None = None
    version: int | None = None
    chunks: int = 0
    entities: int = 0
    facts: int = 0
    claims: int = 0
    warnings: list[str] = Field(default_factory=list)


class SourceVersion(BaseModel):
    doc_id: str
    version: int
    content_hash: str
    ingested_at: datetime
    retired_at: datetime | None = None


class KnowledgeBase:
    def __init__(self, *, graph: GraphStore | None = None, embedder: Embedder | None = None,
                 text_extractors: list | None = None, config: AERConfig | None = None,
                 max_upload_bytes: int = 50 * 1024 * 1024, extraction_workers: int = 8,
                 max_deferred_chunks: int | None = None) -> None:
        self.config = config or AERConfig()
        # extractors with ``deferred = True`` (LLM) run in finalize(), concurrently, over all queued chunks
        self.extraction_workers = extraction_workers
        self.max_deferred_chunks = max_deferred_chunks  # cost cap: chunks beyond it are not LLM-extracted
        self._deferred: list[Chunk] = []
        self.extraction_log: dict[str, int] = {"deferred_extracted": 0, "deferred_skipped_cap": 0,
                                               "deferred_failed": 0, "deferred_warnings": 0,
                                               "deferred_budget": 0}  # failed because a spending cap was reached
        self.extraction_warnings: list[str] = []  # sample (first 500) of deferred-extraction warnings
        self.graph: GraphStore = graph or MemoryGraphStore()
        self.embedder = embedder or HashingEmbedder()
        self.registry = AdapterRegistry()
        for a in (MarkdownAdapter(), CsvAdapter(), XlsxAdapter(), PypdfAdapter(), TextAdapter(), HtmlAdapter(), CodeAdapter()):
            self.registry.register(a)
        self.chunker = StructuralChunker()
        self.structural = StructuralExtractor()
        self.text_extractors = text_extractors if text_extractors is not None else [PatternExtractor(), MentionExtractor()]
        self.resolver = EntityResolver()
        self.linker = GazetteerLinker()
        self.max_upload_bytes = max_upload_bytes
        # canonical stores (in-memory MVP; Postgres-backed repository planned)
        self.documents: dict[str, CanonicalDocument] = {}
        self.sources: dict[str, list[SourceVersion]] = {}
        self.chunks: dict[str, Chunk] = {}
        self.evidence: dict[str, Evidence] = {}
        self.facts: dict[str, Fact] = {}
        self.fact_history: dict[str, Fact] = {}
        self.claims: dict[str, Claim] = {}
        self.claim_history: dict[str, Claim] = {}
        self.contradictions: dict[str, Contradiction] = {}
        self._pending_unresolved: list[Fact] = []
        # indexes
        self.chunk_bm25 = BM25Index()
        self.chunk_vec = VectorIndex(self.embedder)
        self.entity_bm25 = BM25Index()
        self.entity_vec = VectorIndex(self.embedder)
        self.fact_bm25 = BM25Index()

    # ================================================================== ingestion API
    def ingest_bytes(self, data: bytes, uri: str, *, workspace_id: str = "default", acl: list[str] | None = None,
                     repo_path: str | None = None, commit: str | None = None, finalize: bool = True) -> IngestReport:
        try:
            validate_payload(data, repo_path or uri, self.max_upload_bytes)
        except IngestionRejected as e:
            return IngestReport(uri=uri, status="rejected", warnings=[str(e)])
        adapter = self.registry.for_uri(repo_path or uri)
        if adapter is None:
            return IngestReport(uri=uri, status="unsupported", warnings=[f"no adapter for {uri}"])
        if isinstance(adapter, CodeAdapter):
            doc = adapter.parse(data, uri, workspace_id=workspace_id, repo_path=repo_path, commit=commit)
        else:
            doc = adapter.parse(data, uri, workspace_id=workspace_id)
        doc.metadata.acl = list(acl or [])
        if doc.id in self.documents:
            return IngestReport(uri=uri, status="unchanged", doc_id=doc.id,
                                version=self.documents[doc.id].metadata.version)
        sid = doc.metadata.source_id
        status = "created"
        history = self.sources.setdefault(sid, [])
        live = [v for v in history if v.retired_at is None]
        if live:
            doc.metadata.version = live[-1].version + 1
            status = "new_version"
            for v in live:
                self._retire_version(v)
        report = self._index_document(doc)
        history.append(SourceVersion(doc_id=doc.id, version=doc.metadata.version,
                                     content_hash=doc.metadata.content_hash, ingested_at=doc.metadata.ingested_at))
        report.status = status
        if finalize:
            self.finalize()
        return report

    def ingest_path(self, path: str | Path, *, workspace_id: str = "default", acl: list[str] | None = None) -> list[IngestReport]:
        p = Path(path)
        if p.is_file():
            return [self.ingest_bytes(p.read_bytes(), p.as_posix(), workspace_id=workspace_id, acl=acl)]
        commit = _git_head(p)
        repo_name = p.resolve().name
        reports: list[IngestReport] = []
        if commit:
            self._upsert_repository(repo_name, commit, workspace_id)
        for root, dirs, files in os.walk(p):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
            for f in sorted(files):
                fp = Path(root) / f
                if fp.is_symlink() or self.registry.for_uri(f) is None:
                    continue
                rel = fp.relative_to(p).as_posix()
                reports.append(self.ingest_bytes(fp.read_bytes(), f"{repo_name}/{rel}", workspace_id=workspace_id,
                                                 acl=acl, repo_path=rel, commit=commit, finalize=False))
        self.finalize()
        return reports

    # ================================================================== indexing
    def _index_document(self, doc: CanonicalDocument) -> IngestReport:
        m = doc.metadata
        ws = m.workspace_id
        self.documents[doc.id] = doc
        chunks = self.chunker.chunk(doc)
        rep = IngestReport(uri=m.uri, status="created", doc_id=doc.id, version=m.version, chunks=len(chunks),
                           warnings=list(doc.warnings))
        g = self.graph
        g.upsert_node(m.source_id, NodeType.DOCUMENT, name=m.title or m.uri, uri=m.uri, workspace_id=ws, acl=m.acl,
                      source_type=m.source_type.value)
        g.upsert_node(doc.id, NodeType.DOCUMENT_VERSION, name=f"{m.title or m.uri} v{m.version}", version=m.version,
                      content_hash=m.content_hash, workspace_id=ws, acl=m.acl, source_id=m.source_id)
        g.upsert_edge(m.source_id, doc.id, EdgeType.CONTAINS, key=f"ver:{doc.id}")
        for c in chunks:
            self.chunks[c.id] = c
            parent = doc.id
            if c.section_path[1:]:
                sec_id = stable_id("sec", doc.id, *c.section_path)
                if g.get_node(sec_id) is None:
                    g.upsert_node(sec_id, NodeType.SECTION, name=" > ".join(c.section_path), workspace_id=ws,
                                  acl=m.acl, doc_id=doc.id, source_id=m.source_id)
                    g.upsert_edge(doc.id, sec_id, EdgeType.CONTAINS, key=f"sec:{sec_id}")
                parent = sec_id
            g.upsert_node(c.id, NodeType.CHUNK, name=c.location.cite() or m.uri, text=c.text[:2000],
                          workspace_id=ws, acl=m.acl, doc_id=doc.id, source_id=m.source_id, kind=c.kind)
            g.upsert_edge(parent, c.id, EdgeType.CONTAINS, key=f"chk:{c.id}")
            self.chunk_bm25.add(c.id, c.context_text(), ws, m.acl)
        self.chunk_vec.add_many([(c.id, c.context_text(), ws, m.acl) for c in chunks])

        results: list[ExtractionResult] = [self.structural.extract(doc, chunks)]
        for c in chunks:
            if c.kind in ("text", "table_row"):
                for ex in self.text_extractors:
                    if getattr(ex, "deferred", False):
                        continue
                    results.append(ex.extract_chunk(c))
                # LLM extraction reads prose only: table rows already give exact facts (structural claims)
                if c.kind == "text" and any(getattr(ex, "deferred", False) for ex in self.text_extractors):
                    self._deferred.append(c)
        for r in results:
            rep.warnings.extend(r.warnings)
            rep.entities += len(r.entities)
            rep.facts += len(r.facts)
            rep.claims += len(r.claims)
            self._apply_extraction(r)
        return rep

    def _apply_extraction(self, r: ExtractionResult) -> None:
        for ev in r.evidence:
            self.evidence[ev.id] = ev
        for e in r.entities:
            cid = self.resolver.add(e)
            self._upsert_entity_node(cid)
        for chunk_id, eid in r.mentions:
            cid = self.resolver.canonical(eid)
            if chunk_id in self.chunks and self.graph.get_node(cid) is not None:
                self.graph.upsert_edge(chunk_id, cid, EdgeType.MENTIONS, key=f"m:{chunk_id}")
        for f in r.facts:
            if f.object_id.startswith("unresolved:") or "unresolved_object" in f.attributes:
                self._pending_unresolved.append(f)
                continue
            self._add_fact(f)
        for c in r.claims:
            self._add_claim(c)

    def _upsert_entity_node(self, cid: str) -> None:
        e = self.resolver.entities[cid]
        self.graph.upsert_node(cid, NodeType.ENTITY, name=e.name, entity_type=e.type, aliases=e.aliases,
                               description=e.description[:500], workspace_id=e.workspace_id)
        text = " ".join([e.name, *e.aliases, e.type, e.description[:300]])
        self.entity_bm25.add(cid, text, e.workspace_id)
        self.entity_vec.add_many([(cid, text, e.workspace_id, ())])

    def _add_fact(self, f: Fact) -> None:
        s, o = self.resolver.canonical(f.subject_id), self.resolver.canonical(f.object_id)
        if s == o:
            return
        for eid in (s, o):
            if self.graph.get_node(eid) is None:
                return  # endpoint unknown (e.g. external base class) — not stored as a fact
        fid = stable_id("fact", s, f.predicate, o)
        existing = self.facts.get(fid)
        if existing:
            for ev in f.evidence_ids:
                if ev not in existing.evidence_ids:
                    existing.evidence_ids.append(ev)
            for sid in f.source_ids:
                if sid not in existing.source_ids:
                    existing.source_ids.append(sid)
            existing.source_versions.update(f.source_versions)
            for raw in f.attributes.get("raw_predicates", []):
                raws = existing.attributes.setdefault("raw_predicates", [])
                if raw not in raws:
                    raws.append(raw)
            existing.extraction_confidence = max(existing.extraction_confidence, f.extraction_confidence)
            f = existing
        else:
            f = f.model_copy(update={"id": fid, "subject_id": s, "object_id": o})
            self.facts[fid] = f
        self.graph.upsert_edge(s, o, f.predicate, key=fid, fact_id=fid, confidence=f.extraction_confidence,
                               verification=f.verification_status.value, evidence_ids=f.evidence_ids,
                               n_sources=len(f.source_ids), description=f.description[:300],
                               relation_text=f.relation_text)
        self.fact_bm25.add(fid, f"{self._name(s)} {f.relation_text} {self._name(o)} {f.description}",
                           f.workspace_id)

    def _add_claim(self, c: Claim) -> None:
        c = c.model_copy(update={"subject_id": self.resolver.canonical(c.subject_id) if c.subject_id else None,
                                 "entity_ids": [self.resolver.canonical(e) for e in c.entity_ids]})
        self.claims[c.id] = c
        self.graph.upsert_node(c.id, NodeType.CLAIM, name=c.text[:200], attribute=c.attribute, value=c.value,
                               source_id=c.source_id, workspace_id=c.workspace_id)
        if c.subject_id and self.graph.get_node(c.subject_id):
            self.graph.upsert_edge(c.subject_id, c.id, EdgeType.HAS_ATTRIBUTE, key=f"attr:{c.id}")
        for ev_id in c.evidence_ids:
            ev = self.evidence.get(ev_id)
            if ev and ev.chunk_id in self.chunks:
                self.graph.upsert_edge(c.id, ev.chunk_id, EdgeType.DERIVED_FROM, key=f"from:{c.id}:{ev.chunk_id}")

    # ================================================================== finalize (corpus-level passes)
    def _run_deferred_extraction(self) -> None:
        """Run deferred extractors over queued chunks with a thread pool. Results are applied in ingestion
        order, so the resulting graph does not depend on thread scheduling. Chunks retired before this runs
        are skipped. ``max_deferred_chunks`` caps cost deterministically (first N chunks in ingestion order)."""
        from concurrent.futures import ThreadPoolExecutor

        queue, self._deferred = self._deferred, []
        queue = [c for c in queue if c.id in self.chunks]
        exs = [ex for ex in self.text_extractors if getattr(ex, "deferred", False)]
        if not queue or not exs:
            return
        if self.max_deferred_chunks is not None:
            done = self.extraction_log["deferred_extracted"] + self.extraction_log["deferred_failed"]
            room = max(0, self.max_deferred_chunks - done)
            self.extraction_log["deferred_skipped_cap"] += max(0, len(queue) - room)
            queue = queue[:room]
        jobs = [(ex, c) for c in queue for ex in exs]
        pool = ThreadPoolExecutor(max_workers=max(1, self.extraction_workers))
        try:
            for r in pool.map(lambda job: job[0].extract_chunk(job[1]), jobs):
                failed = any("extraction failed" in w for w in r.warnings)
                self.extraction_log["deferred_failed" if failed else "deferred_extracted"] += 1
                self.extraction_log["deferred_warnings"] += len(r.warnings)
                self.extraction_log["deferred_budget"] += any("exhausted" in w or "spending cap for" in w for w in r.warnings)
                self.extraction_warnings.extend(r.warnings[: max(0, 500 - len(self.extraction_warnings))])
                self._apply_extraction(r)
        finally:
            pool.shutdown(wait=True, cancel_futures=True)

    def finalize(self) -> None:
        """Corpus-level passes: deferred (LLM) extraction, cross-file code references, gazetteer linking,
        contradictions."""
        self._run_deferred_extraction()
        if self._pending_unresolved:
            pending, self._pending_unresolved = self._pending_unresolved, []
            remapped = [f.model_copy(update={"subject_id": self.resolver.canonical(f.subject_id)}) for f in pending]
            resolved, _warnings = resolve_code_references(remapped, self.resolver.entities)
            unresolved_again = []
            for f in resolved:
                if f.object_id.startswith("unresolved:") or f.object_id not in self.resolver.entities:
                    unresolved_again.append(f)
                else:
                    self._add_fact(f)
            # keep unresolved ones: a later ingest may define the target
            self._pending_unresolved = [f for f in unresolved_again]
        self.linker.build(list(self.resolver.entities.values()))
        for c in self.chunks.values():
            if c.kind == "code":
                continue  # code chunks are linked structurally; avoid identifier noise
            for chunk_id, eid in self.linker.link(c):
                if self.graph.get_node(eid) is not None:
                    self.graph.upsert_edge(chunk_id, eid, EdgeType.MENTIONS, key=f"m:{chunk_id}", linker="gazetteer")
        # contradictions
        for cid in list(self.contradictions):
            a, b = self.contradictions[cid].claim_ids
            self.graph.remove_edge(a, b, f"contra:{cid}")
        self.contradictions = {c.id: c for c in detect_contradictions(list(self.claims.values()), self.resolver.canonical)}
        for c in self.contradictions.values():
            a, b = c.claim_ids
            if self.graph.get_node(a) and self.graph.get_node(b):
                self.graph.upsert_edge(a, b, EdgeType.CONTRADICTS, key=f"contra:{c.id}", kind=c.kind)

    # ================================================================== versioning
    def _retire_version(self, v: SourceVersion) -> None:
        now = datetime.now(UTC)
        v.retired_at = now
        doc = self.documents.get(v.doc_id)
        if doc is None:
            return
        old_chunks = {cid for cid, c in self.chunks.items() if c.doc_id == v.doc_id}
        old_evidence = {eid for eid, e in self.evidence.items() if e.doc_id == v.doc_id}
        for fid, f in list(self.facts.items()):
            remaining = [e for e in f.evidence_ids if e not in old_evidence]
            if len(remaining) == len(f.evidence_ids):
                continue
            if remaining:
                f.evidence_ids = remaining
                self.graph.upsert_edge(f.subject_id, f.object_id, f.predicate, key=fid, evidence_ids=remaining)
            else:
                self.fact_history[f"{fid}@{v.doc_id}"] = f.model_copy(update={"valid_until": now,
                                                                             "superseded_by": f"source_version:{v.version + 1}"})
                del self.facts[fid]
                self.graph.remove_edge(f.subject_id, f.object_id, fid)
                self.fact_bm25.remove(fid)
        for cid, c in list(self.claims.items()):
            if c.source_id == doc.metadata.source_id and c.source_version == v.version:
                self.claim_history[f"{cid}@v{v.version}"] = c.model_copy(update={"valid_until": now})
                del self.claims[cid]
                self.graph.remove_node(cid)
        for cid in old_chunks:
            self.chunk_bm25.remove(cid)
            self.chunk_vec.remove(cid)
            self.graph.remove_node(cid)
            del self.chunks[cid]
        self.graph.upsert_node(v.doc_id, NodeType.DOCUMENT_VERSION, retired_at=now.isoformat())
        self.graph.upsert_edge(doc.metadata.source_id, v.doc_id, EdgeType.SUPERSEDES, key=f"retired:{v.doc_id}")

    def _upsert_repository(self, name: str, commit: str, ws: str) -> None:
        rid = stable_id("repo", ws, name)
        self.graph.upsert_node(rid, NodeType.REPOSITORY, name=name, commit=commit, workspace_id=ws)

    # ================================================================== helpers
    def _name(self, node_id: str) -> str:
        n = self.graph.get_node(node_id)
        return (n or {}).get("name", node_id)

    def entity(self, eid: str) -> Entity | None:
        return self.resolver.entities.get(self.resolver.canonical(eid))

    def stats(self) -> dict[str, int]:
        return {"documents": len(self.documents), "chunks": len(self.chunks), "entities": len(self.resolver.entities),
                "facts": len(self.facts), "claims": len(self.claims), "evidence": len(self.evidence),
                "contradictions": len(self.contradictions), "merge_proposals": len(self.resolver.proposals),
                **{f"graph_{k}": v for k, v in self.graph.stats().items() if k in ("nodes", "edges")}}


def _git_head(path: Path) -> str | None:
    if not (path / ".git").exists():
        return None
    try:
        out = subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or None if out.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None
