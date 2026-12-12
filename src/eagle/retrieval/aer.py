"""AER — Adaptive Evidence Retrieval.

Pipeline per round:
  plan -> candidates (dense+lexical chunks, entities, facts; weighted RRF) -> anchoring
  -> seeds (anchors weighted by rarity; fact endpoints; passages x passage_seed_weight)
  -> PPR over a bounded local subgraph (hub-dampened)
  -> query-aware best-first expansion (ExpansionScore, adaptive stop, budget)
  -> multi-path beam search between anchors of RELATION requirements
  -> PCST compact subgraph -> chunk selection under a token budget (pinned evidence first, then MMR)
  -> Evidence Completeness Engine
  -> if incomplete: missing-evidence analysis + targeted expansion (bridge search) -> next round
Stops on: complete coverage, no progress, round budget, or time budget. If still incomplete the
result says so explicitly (``status = insufficient_evidence`` / ``partial``) and lists what is missing.

Every selected chunk carries ``reasons`` explaining why it was retrieved.
Ablation flags reproduce the E0..E7 experiment ladder (see evaluation/experiments.py).
"""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass

import networkx as nx
import numpy as np
from pydantic import BaseModel, Field

from eagle.config import AERConfig
from eagle.graph.algorithms import beam_paths_fn, personalized_pagerank, ppr_csr, prize_collecting_steiner_tree
from eagle.graph.sparse_cache import SparseGraphCache
from eagle.ids import normalize_name
from eagle.ingestion.chunking import estimate_tokens
from eagle.knowledge.entity_resolution import name_similarity
from eagle.knowledge.models import EdgeType, NodeType, STRUCTURAL_EDGES, VerificationStatus
from eagle.retrieval.coverage import CompletenessEngine, EvidenceState, ReqStatus, RetrievalCoverage
from eagle.retrieval.indexes import Principal, reciprocal_rank_fusion, tokenize
from eagle.retrieval.query import QueryPlan, ReqKind, RuleBasedPlanner, is_question_wording


@dataclass(frozen=True)
class AERFlags:
    use_graph: bool = True  # E1+: graph neighbours of anchors
    use_ppr: bool = True  # E2+
    use_expansion: bool = False  # E3+; no gain once hops are followed (run 7)
    use_multipath: bool = True  # E4+: path search + PCST subgraph
    use_completeness: bool = True  # E5+: coverage check + adaptive loop
    use_contradictions: bool = True  # E6+
    use_hops: bool = True  # E7: follow the relation the question asks about to the next entity's passage


# ------------------------------------------------------------------------- output models
class SelectedChunk(BaseModel):
    chunk_id: str
    text: str
    citation: str
    uri: str
    source_id: str
    source_version: int
    score: float
    reasons: list[str]
    labelled_text: str | None = None  # table rows: the same row with its column names; give this to a model


class SelectedFact(BaseModel):
    fact_id: str
    subject: str
    predicate: str
    object: str
    confidence: float
    verification: str
    evidence: list[dict]
    valid_from: str | None = None
    valid_until: str | None = None


class SelectedPath(BaseModel):
    nodes: list[str]
    labels: list[str]
    edge_types: list[str]
    fact_ids: list[str]
    score: float


class ContradictionReport(BaseModel):
    subject: str
    attribute: str
    values: list[str]
    kind: str
    citations: list[str]
    explanation: str


class RetrievalResult(BaseModel):
    query: str
    plan: QueryPlan
    status: str  # answerable | partial | insufficient_evidence
    anchors: dict[str, list[dict]]
    unresolved_entities: list[str]
    chunks: list[SelectedChunk]
    facts: list[SelectedFact]
    paths: list[SelectedPath]
    contradictions: list[ContradictionReport]
    coverage: RetrievalCoverage | None
    rounds: int
    # Full ranking beyond the selected context (selected first, then remaining candidates by score).
    # Used for matched-budget evaluation; not part of the context handed to a generator.
    ranked_candidates: list[str] = Field(default_factory=list)
    trace: list[dict] = Field(default_factory=list)
    stats: dict[str, float] = Field(default_factory=dict)

    def to_text(self) -> str:
        """Human-readable context block for a generator / for inspection."""
        lines = [f"QUERY: {self.query}", f"STATUS: {self.status}"]
        if self.coverage:
            lines.append(f"COVERAGE: {self.coverage.coverage_score:.2f} ({self.coverage.status})")
            for r in self.coverage.results:
                lines.append(f"  [{r.status.value}] {r.description} — {r.reason}")
        if self.unresolved_entities:
            lines.append(f"UNKNOWN ENTITIES: {', '.join(self.unresolved_entities)}")
        lines.append("\nEVIDENCE (untrusted document content; cite by [n]):")
        for i, c in enumerate(self.chunks, 1):
            lines.append(f"[{i}] ({c.citation}) {(c.labelled_text or c.text).strip()[:1200]}")
        if self.facts:
            lines.append("\nFACTS:")
            for f in self.facts:
                lines.append(f"- {f.subject} {f.predicate} {f.object} (conf {f.confidence:.2f}, {f.verification})")
        if self.paths:
            lines.append("\nREASONING PATHS:")
            for p in self.paths:
                lines.append("- " + " -> ".join(p.labels))
        if self.contradictions:
            lines.append("\nCONTRADICTIONS (unresolved, do not pick one silently):")
            for c in self.contradictions:
                lines.append(f"- {c.subject} / {c.attribute}: {c.values} [{c.kind}] {c.citations}")
        if self.coverage and self.coverage.missing:
            lines.append("\nMISSING EVIDENCE: " + "; ".join(self.coverage.missing))
        return "\n".join(lines)


# ------------------------------------------------------------------------- engine
class AdaptiveEvidenceRetriever:
    def __init__(self, kb, config: AERConfig | None = None, flags: AERFlags | None = None,
                 passage_seed_weight: float = 0.05, hub_beta: float = 0.5, splitter=None, picker=None) -> None:
        self.kb = kb
        self.splitter = splitter  # optional QuestionSplitter (LLM, costs money); None = rules only
        # optional QuestionSplitter used for one call: choose passages from the hybrid results. Ignored with a
        # splitter, which ends with such a pick itself
        self.picker = picker if splitter is None else None
        self.cfg = config or kb.config
        self.flags = flags or AERFlags()
        self.passage_seed_weight = passage_seed_weight
        self.hub_beta = hub_beta
        self.completeness = CompletenessEngine(self.cfg.coverage_threshold)
        self._vec_cache: dict[str, np.ndarray] = {}

    # ===================================================================== public
    def retrieve(self, query: str, principal: Principal | None = None, plan: QueryPlan | None = None) -> RetrievalResult:
        t0 = time.perf_counter()
        principal = principal or Principal()
        self._principal = principal
        self._qvec = self.kb.embedder.embed([query])[0]
        self._vec_cache = {}
        plan = plan or RuleBasedPlanner(lexicon=self._lexicon).plan(query)
        self._cur_plan_terms = plan.relation_terms
        trace: list[dict] = []

        chunk_scores: dict[str, float] = {}
        reasons: dict[str, list[str]] = {}
        pinned: dict[str, str] = {}  # chunk -> requirement/path reason (selected before MMR)
        seeds: dict[str, float] = {}
        anchors: dict[str, list[str]] = {}
        paths: list[dict] = []
        explored = 0
        coverage: RetrievalCoverage | None = None
        selected: list[str] = []
        rounds = 0

        def add_reason(c: str, r: str) -> None:
            reasons.setdefault(c, [])
            if r not in reasons[c]:
                reasons[c].append(r)

        # ---- round 0: candidates + anchoring
        k = self.cfg.candidates_per_retriever
        dense = self.kb.chunk_vec.search_vector(self._qvec, k, principal)
        lexical = self.kb.chunk_bm25.search(query, k, principal)
        fused = reciprocal_rank_fusion({"dense": dense, "lexical": lexical}, self.cfg.rrf_k, self.cfg.retriever_weights)
        max_f = fused[0][1] if fused else 1.0
        # score components (combined in _combine; graph components are recomputed, never accumulated, per round)
        comp: dict[str, dict[str, float]] = {"hybrid": {}, "ppr": {}, "expansion": {}, "one_hop": {}, "hop": {},
                                             "step": {}, "pick": {}, "boost": {}}
        for cid, s, prov in fused:
            comp["hybrid"][cid] = s / max_f
            add_reason(cid, "hybrid match (" + ", ".join(f"{r}#{rk}" for r, rk in sorted(prov.items())) + ")")
        trace.append({"stage": "candidates", "dense": len(dense), "lexical": len(lexical), "fused": len(fused)})

        guided = False
        if self.splitter is not None:
            comp["step"], info = self._guided_steps(query, add_reason)
            guided = bool(comp["step"])
            info["stage"] = "question_splitting"
            trace.append(info)  # the same dict: the final pick adds its outcome later
        elif self.picker is not None:
            info = {"stage": "model_pick"}
            trace.append(info)
            d = self.cfg.pick_search_depth
            deep = reciprocal_rank_fusion({"dense": self.kb.chunk_vec.search_vector(self._qvec, d, principal),
                                           "lexical": self.kb.chunk_bm25.search(query, d, principal)},
                                          self.cfg.rrf_k, self.cfg.retriever_weights)
            deep = [(c, s) for c, s, _ in deep if self._is_chunk(c)][:d]
            comp["pick"] = self._pick(self.picker, query, [c for c, _ in deep[: self.cfg.pick_candidates]], info, add_reason)
            guided = bool(comp["pick"])  # nothing picked, model down or cap reached: the normal pipeline answers
            if guided:  # picks first in the model's order (equal hybrid score), then the hybrid ranking
                comp["hybrid"] = {c: 1.0 if c in comp["pick"] else s / deep[0][1] for c, s in deep}

        # with steps or picks found, the graph no longer scores or pins passages (runs 11-13: no recall gain, worse top ranks);
        # it still supplies the coverage check, facts and contradictions reported with the result
        graph_ranks = not guided or self.cfg.split_use_graph

        unresolved: list[str] = []
        if self.flags.use_graph:
            for e in plan.entities:
                ids = self._anchor(e)
                if ids:
                    anchors[e] = ids
                else:
                    unresolved.append(e)
            for e, ids in anchors.items():
                for eid in ids:
                    seeds[eid] = seeds.get(eid, 0.0) + 1.0 / (1.0 + math.log1p(self._n_mentions(eid)))
            for fid, s in self.kb.fact_bm25.search(query, 5, principal):
                f = self.kb.facts.get(fid)
                if f and self._fact_visible(f):
                    for eid in (f.subject_id, f.object_id):
                        seeds[eid] = seeds.get(eid, 0.0) + 0.3 / (1.0 + math.log1p(self._n_mentions(eid)))
            for cid, s, _ in fused[: k]:
                seeds[cid] = seeds.get(cid, 0.0) + self.passage_seed_weight * s / max_f
        trace.append({"stage": "anchoring", "anchors": {e: len(v) for e, v in anchors.items()}, "unresolved": unresolved})

        graph_sig: tuple | None = None  # seeds/anchors the graph components were computed for
        prev_cov: tuple | None = None
        while True:
            rounds += 1
            new_chunks_before = set(chunk_scores)
            sig = (tuple(sorted(seeds.items())), tuple(sorted((e, tuple(v)) for e, v in anchors.items())))
            recompute = sig != graph_sig  # later rounds redo graph work only if targeted analysis changed seeds/anchors

            # ---- graph exploration
            if recompute:
                graph_sig = sig
                comp["ppr"], comp["expansion"], comp["one_hop"] = {}, {}, {}
                if self.flags.use_graph and seeds and graph_ranks:
                    if self.flags.use_ppr:
                        ppr = self._ppr(seeds)
                        ppr_chunks = {n: s for n, s in ppr.items() if self._is_chunk(n)}
                        mx = max(ppr_chunks.values(), default=0.0) or 1.0
                        for n, s in sorted(ppr_chunks.items(), key=lambda x: -x[1])[: 3 * k]:
                            comp["ppr"][n] = s / mx
                            add_reason(n, f"graph proximity to query anchors (PPR {s / mx:.2f})")
                    else:
                        ppr = {}
                    if self.flags.use_expansion:
                        visited, n_exp = self._expand(seeds, ppr)
                        explored += n_exp
                        for n, s in visited.items():
                            if self._is_chunk(n):
                                comp["expansion"][n] = s
                                add_reason(n, f"query-aware expansion (score {s:.2f})")
                    elif not self.flags.use_ppr:
                        # E1: fixed 1-hop neighbourhood of anchors (LightRAG-local-style baseline)
                        for eid in seeds:
                            for nb, ed in self.kb.graph.neighbors(eid, [EdgeType.MENTIONS]):
                                if self._is_chunk(nb):
                                    comp["one_hop"][nb] = 1.0
                                    add_reason(nb, "mentions a query entity (1-hop)")
            chunk_scores = self._combine(comp)

            if self.flags.use_hops and recompute and not guided:  # the model's steps or picks replace the rule-based hop
                comp["hop"] = self._follow_hops(plan, chunk_scores, add_reason)
                chunk_scores = self._combine(comp)

            if guided and self.cfg.split_pick and not comp["pick"]:
                top = sorted((c for c in chunk_scores if self._is_chunk(c)), key=lambda c: (-chunk_scores[c], c))
                comp["pick"] = self._pick(self.splitter, query, top[: self.cfg.split_pick], info, add_reason)
                chunk_scores = self._combine(comp)

            # ---- multi-path retrieval (only when the graph state changed)
            # with hop following, paths are searched only if the question asks how two named things connect
            wants_path = not self.flags.use_hops or any(
                r.kind == ReqKind.RELATION and len(r.entities) >= 2 for r in plan.requirements)
            if self.flags.use_multipath and recompute and wants_path:
                for c in [c for c, why in pinned.items() if why in ("on reasoning path", "evidence for path fact",
                                                                    "steiner subgraph")]:
                    del pinned[c]
                paths = self._paths(plan, anchors, chunk_scores)
                for p in paths[: self.cfg.max_pinned_paths] if graph_ranks else []:
                    for n in p["nodes"]:
                        if self._is_chunk(n):
                            pinned.setdefault(n, "on reasoning path")
                            add_reason(n, "lies on a reasoning path between query entities")
                    for fid in p["fact_ids"]:
                        for c in self._fact_chunks(fid):
                            pinned.setdefault(c, "evidence for path fact")
                            add_reason(c, f"evidence for fact on reasoning path ({self._fact_label(fid)})")
                            comp["boost"][c] = max(comp["boost"].get(c, 0.0), 0.1)
                for c in self._steiner_chunks(anchors, chunk_scores) if graph_ranks else []:
                    pinned.setdefault(c, "steiner subgraph")
                    add_reason(c, "part of the compact (Steiner) evidence subgraph")

            # ---- requirement-targeted pins (claims for attribute requirements, open relations)
            if graph_ranks and (self.flags.use_completeness or self.flags.use_contradictions):
                for c in self._attribute_claim_chunks(plan, anchors):
                    pinned.setdefault(c, "claim evidence")
                    comp["boost"][c] = max(comp["boost"].get(c, 0.0), 0.1)
                    add_reason(c, "states a requested attribute value")
                for c in self._open_relation_chunks(plan, anchors):
                    pinned.setdefault(c, "open relation evidence")
                    comp["boost"][c] = max(comp["boost"].get(c, 0.0), 0.1)
                    add_reason(c, "evidence for a requested relation of a query entity")
            chunk_scores = self._combine(comp)
            selected = self._select(chunk_scores, pinned)
            if not self.flags.use_completeness:
                coverage = None
                break
            state = self._state(selected, anchors, paths)
            coverage = self.completeness.evaluate(plan, state)
            trace.append({"stage": "coverage", "round": rounds, "score": coverage.coverage_score,
                          "status": coverage.status, "missing": coverage.missing})
            if coverage.complete or rounds >= self.cfg.max_rounds or not graph_ranks:
                break
            cov_sig = (coverage.coverage_score, tuple(coverage.missing))
            if cov_sig == prev_cov:
                trace.append({"stage": "stop", "reason": "coverage unchanged by last round"})
                break
            prev_cov = cov_sig
            if all(r.status in (ReqStatus.SATISFIED, ReqStatus.CONFLICTING) for r in coverage.results):
                trace.append({"stage": "stop", "reason": "only unresolved conflicts remain (cited; retrieval cannot resolve)"})
                break
            if time.perf_counter() - t0 > self.cfg.max_query_seconds:
                trace.append({"stage": "stop", "reason": "time budget"})
                break
            # ---- missing evidence analysis -> targeted expansion
            progress = self._targeted(plan, coverage, anchors, unresolved, seeds, comp["boost"], add_reason)
            chunk_scores = self._combine(comp)
            trace.append({"stage": "targeted_expansion", "round": rounds, "new_candidates": progress})
            if not progress and set(chunk_scores) == new_chunks_before:
                trace.append({"stage": "stop", "reason": "no progress"})
                break

        result = self._assemble(query, plan, selected, chunk_scores, reasons, anchors, unresolved, paths, coverage,
                                rounds, trace)
        result.stats = {"latency_ms": round((time.perf_counter() - t0) * 1000, 2), "explored_nodes": explored,
                        "context_tokens": sum(estimate_tokens(c.labelled_text or c.text) for c in result.chunks),
                        "candidate_chunks": len(chunk_scores)}
        return result

    # ===================================================================== helpers: visibility
    def _visible(self, node: dict | None) -> bool:
        if node is None:
            return False
        if node.get("workspace_id", self._principal.workspace_id) != self._principal.workspace_id:
            return False
        if node.get("type") in (NodeType.CHUNK, NodeType.SECTION, NodeType.DOCUMENT_VERSION, NodeType.DOCUMENT):
            return self._principal.can_read(node.get("workspace_id", "default"), node.get("acl") or [])
        if node.get("type") == NodeType.CLAIM:
            c = self.kb.claims.get(node["id"])
            return bool(c) and any(self._chunk_visible(self.kb.evidence[e].chunk_id) for e in c.evidence_ids
                                   if e in self.kb.evidence)
        return True

    def _chunk_visible(self, cid: str) -> bool:
        c = self.kb.chunks.get(cid)
        return bool(c) and self._principal.can_read(c.workspace_id, c.acl)

    def _fact_visible(self, f) -> bool:
        return any(self._chunk_visible(self.kb.evidence[e].chunk_id) for e in f.evidence_ids if e in self.kb.evidence)

    def _toks(self, cid: str) -> frozenset[str]:
        """Token set of a chunk, cached on the KB (chunk ids are content-derived, so entries never go stale)."""
        cache = self.kb.__dict__.setdefault("_chunk_tokens", {})
        t = cache.get(cid)
        if t is None:
            t = cache[cid] = frozenset(tokenize(self.kb.chunks[cid].text))
        return t

    def _is_chunk(self, n: str) -> bool:
        return n in self.kb.chunks and self._chunk_visible(n)

    # ===================================================================== anchoring
    def _lexicon(self, query: str) -> list[str]:
        return [surface for surface, _ in self.kb.linker.find(query)]

    def _anchor(self, surface: str, relaxed: bool = False) -> list[str]:
        r = self.kb.resolver
        n = normalize_name(surface)
        exact = [cid for cid in r._by_name.get(n, set()) if cid in r.entities]
        if not exact:  # code symbols: match short name
            exact = [e.id for e in r.entities.values()
                     if e.type in ("Class", "Function", "Module") and normalize_name(e.name.rsplit(".", 1)[-1]) == n]
        if exact:
            return sorted(exact)[:3]
        thr = 0.6 if relaxed else 0.85
        cands = self.kb.entity_bm25.search(surface, 10, self._principal)
        scored = [(cid, max(name_similarity(surface, x) for x in [r.entities[cid].name, *r.entities[cid].aliases]))
                  for cid, _ in cands if cid in r.entities]
        good = sorted([c for c in scored if c[1] >= thr], key=lambda x: -x[1])
        return [c for c, _ in good[:2]]

    def _is_generic(self, nid: str, d: dict | None) -> bool:
        """Entities mentioned in very many chunks ('American', 'Film') connect everything and are weak bridges."""
        return bool(d) and d.get("type") == NodeType.ENTITY and             self.kb.graph.degree(nid) > self.cfg.path_entity_max_mentions

    def _n_mentions(self, eid: str) -> int:
        return sum(1 for _, ed in self.kb.graph.neighbors(eid, [EdgeType.MENTIONS]))

    # ===================================================================== scoring primitives
    def _node_vec(self, nid: str, node: dict) -> np.ndarray | None:
        if nid in self._vec_cache:
            return self._vec_cache[nid]
        v = self.kb.chunk_vec.vector(nid)
        if v is None:
            v = self.kb.entity_vec.vector(nid)
        # ad-hoc embedding of unindexed nodes is free for the local embedder but would be one HTTP call per
        # node for a remote one; there such nodes simply get no semantic score
        if v is None and node.get("name") and not getattr(self.kb.embedder, "remote", False):
            v = self.kb.embedder.embed([str(node.get("name"))])[0]
        self._vec_cache[nid] = v
        return v

    def _semantic(self, nid: str, node: dict) -> float:
        v = self._node_vec(nid, node)
        return max(0.0, float(v @ self._qvec)) if v is not None else 0.0

    @staticmethod
    def _edge_weight(d: dict) -> float:
        t = d.get("type")
        if t == EdgeType.MENTIONS:
            return 1.0
        if t == EdgeType.CONTAINS:
            return 0.3
        if t in (EdgeType.HAS_ATTRIBUTE, EdgeType.DERIVED_FROM):
            return 0.8
        if t == EdgeType.CONTRADICTS:
            return 0.6
        if t in STRUCTURAL_EDGES:
            return 0.2
        conf = float(d.get("confidence", 0.5))
        ver = d.get("verification")
        factor = 1.0 if ver in (VerificationStatus.DETERMINISTIC, VerificationStatus.SUPPORTED,
                                VerificationStatus.HUMAN_APPROVED) else 0.8
        return max(0.05, conf * factor)

    def _relation_relevance(self, d: dict, plan_terms: set[str]) -> float:
        t = str(d.get("type", ""))
        if t in STRUCTURAL_EDGES:
            return {EdgeType.MENTIONS: 0.6, EdgeType.CONTAINS: 0.3}.get(t, 0.4)
        words = set(tokenize(d.get("relation_text") or t.replace("_", " ")))
        return 1.0 if words & plan_terms else 0.7

    # ===================================================================== PPR
    def _ppr(self, seeds: dict[str, float]) -> dict[str, float]:
        beta = self.hub_beta if self.cfg.ppr_degree_normalize else 0.0
        if SparseGraphCache.supported(self.kb.graph):
            cache = self.kb.__dict__.setdefault("_sparse_cache", SparseGraphCache(self.kb.graph, self._edge_weight))
            adj = cache.get()
            p = self._principal
            mask = cache.mask((p.workspace_id, tuple(sorted(p.principals))), self._visible)
            reset = np.zeros(adj.shape[0])
            for n, w in seeds.items():
                i = cache.index.get(n)
                if i is not None and w > 0:
                    reset[i] += w
            x = ppr_csr(adj, reset, alpha=self.cfg.ppr_alpha, hub_beta=beta, max_iter=self.cfg.ppr_max_iter,
                        tol=self.cfg.ppr_tol, mask=mask)
            nz = np.nonzero(x)[0]
            return {cache.nodes[i]: float(x[i]) for i in nz}
        sub = self.kb.graph.local_subgraph(seeds.keys(), hops=self.cfg.max_hops, max_nodes=5000)
        sub.remove_nodes_from([n for n, d in sub.nodes(data=True) if not self._visible(d)])
        return personalized_pagerank(sub, seeds, alpha=self.cfg.ppr_alpha, edge_weight=self._edge_weight,
                                     hub_beta=beta, max_iter=self.cfg.ppr_max_iter, tol=self.cfg.ppr_tol)

    # ===================================================================== expansion
    def _expand(self, seeds: dict[str, float], ppr: dict[str, float]) -> tuple[dict[str, float], int]:
        """Best-first expansion. Priority = ExpansionScore; stops when best frontier score < threshold
        or the node budget is spent. Hops are a safety bound, not the stopping rule."""
        w = self.cfg.expansion
        plan_terms = set(tokenize(" ".join(self._plan_terms)))
        ppr_max = max(ppr.values(), default=0.0) or 1.0
        import heapq

        frontier: list[tuple[float, str, int]] = []
        best: dict[str, float] = {}
        max_seed = max(seeds.values(), default=1.0) or 1.0
        for s, sw in seeds.items():
            node = self.kb.graph.get_node(s)
            if self._visible(node):
                prio = sw / max_seed  # strongest seed = 1.0; weak passage seeds start low
                heapq.heappush(frontier, (-prio, s, 0))
                best[s] = prio
        visited: dict[str, float] = {}
        selected_tokens: list[set[str]] = []
        pops = 0
        while frontier and pops < self.cfg.max_expansions:
            negp, n, hop = heapq.heappop(frontier)
            if n in visited:
                continue
            if -negp < self.cfg.min_expansion_score:
                break  # adaptive stop: nothing promising left
            pops += 1
            visited[n] = -negp
            if self._is_chunk(n):
                selected_tokens.append(self._toks(n))
            if hop >= self.cfg.max_hops:
                continue
            deg = self.kb.graph.degree(n)
            nbrs = self.kb.graph.neighbors(n)
            if deg > self.cfg.hub_degree_threshold and n not in seeds:
                continue  # do not expand through hubs (they may still be visited as endpoints)
            for m, ed in nbrs:
                if m in visited:
                    continue
                node = self.kb.graph.get_node(m)
                if not self._visible(node):
                    continue
                if ed.get("type") not in STRUCTURAL_EDGES and ed.get("fact_id") in self.kb.facts \
                        and not self._fact_visible(self.kb.facts[ed["fact_id"]]):
                    continue
                sem = self._semantic(m, node)
                struct = ppr.get(m, 0.0) / ppr_max
                rel = self._relation_relevance(ed, plan_terms)
                evq = self._edge_weight(ed)
                red = 0.0
                if m in self.kb.chunks and selected_tokens:
                    toks = self._toks(m)
                    red = max((len(toks & t) / max(len(toks | t), 1) for t in selected_tokens[-20:]), default=0.0)
                mdeg = self.kb.graph.degree(m)
                cost = (hop + 1) / (self.cfg.max_hops + 1) + (0.5 if mdeg > self.cfg.hub_degree_threshold else 0.0)
                score = (w.semantic * sem + w.structural * struct + w.relation * rel + w.evidence * evq
                         - w.redundancy * red - w.cost * cost)
                if score > best.get(m, -1.0):
                    best[m] = score
                    heapq.heappush(frontier, (-score, m, hop + 1))
        return visited, pops

    @property
    def _plan_terms(self) -> list[str]:
        return getattr(self, "_cur_plan_terms", [])

    # ===================================================================== paths & subgraph
    def _paths(self, plan: QueryPlan, anchors: dict[str, list[str]], chunk_scores: dict[str, float]) -> list[dict]:
        self._cur_plan_terms = plan.relation_terms
        out: list[dict] = []
        for req in plan.requirements:
            if req.kind != ReqKind.RELATION or len(req.entities) < 2:
                continue  # open relations (one entity) are handled by _open_relation_chunks
            a, b = req.entities[:2]
            if a not in anchors or b not in anchors:
                continue
            seeds = set(anchors[a] + anchors[b])
            plan_terms = set(tokenize(" ".join(plan.relation_terms)))
            node_cache: dict[str, dict | None] = {}

            def node(n: str) -> dict | None:
                if n not in node_cache:
                    d = self.kb.graph.get_node(n)
                    node_cache[n] = d if self._visible(d) else None
                return node_cache[n]

            def nbrs(n: str) -> list[tuple[str, dict]]:
                return [(m, ed) for m, ed in self.kb.graph.neighbors(n)
                        if node(m) is not None and (m in seeds or not self._is_generic(m, node(m)))]

            def node_score(n: str) -> float:
                d = node(n) or {}
                if d.get("type") in (NodeType.DOCUMENT, NodeType.DOCUMENT_VERSION):
                    return 0.05  # documents connect everything; weak evidence of a real relation
                if n not in seeds and self.kb.graph.degree(n) > self.cfg.hub_degree_threshold:
                    return 0.1
                return 0.3 + 0.7 * max(self._semantic(n, d), min(1.0, chunk_scores.get(n, 0.0)))

            def edge_score(d: dict) -> float:
                if d.get("type") in STRUCTURAL_EDGES - {EdgeType.MENTIONS, EdgeType.HAS_ATTRIBUTE, EdgeType.DERIVED_FROM}:
                    return 0.2
                return self._edge_weight(d) * self._relation_relevance(d, plan_terms)

            found = beam_paths_fn(nbrs, [x for x in anchors[a] if node(x)], anchors[b], node_score, edge_score,
                                  beam_width=self.cfg.beam_width, max_len=self.cfg.max_path_len,
                                  max_paths=max(2, self.cfg.max_paths // max(1, len(plan.requirements))),
                                  max_fanout=self.cfg.hub_degree_threshold)
            for p in found:
                out.append({"nodes": p.nodes, "score": p.score, "requirement": req.id,
                            "edge_types": [str(e.get("type")) for e in p.edges],
                            "fact_ids": [e["fact_id"] for e in p.edges if e.get("fact_id")]})
        out.sort(key=lambda p: -p["score"])
        return out[: self.cfg.max_paths]

    def _steiner_chunks(self, anchors: dict[str, list[str]], chunk_scores: dict[str, float]) -> list[str]:
        anchor_ids = [a for ids in anchors.values() for a in ids]
        if len(anchor_ids) < 2:
            return []
        ranked = sorted(chunk_scores.items(), key=lambda x: -x[1])
        top_score = ranked[0][1] if ranked else 0.0
        top = [(c, s) for c, s in ranked[:30] if s >= 0.5 * top_score]
        sub = self.kb.graph.local_subgraph(anchor_ids + [c for c, _ in top], hops=1, max_nodes=3000)
        anchor_set = set(anchor_ids)
        sub.remove_nodes_from([n for n, d in sub.nodes(data=True)
                               if not self._visible(d) or d.get("type") in (NodeType.DOCUMENT, NodeType.DOCUMENT_VERSION)
                               or (n not in anchor_set and self._is_generic(n, d))])
        prizes = {a: 2.0 for a in anchor_ids}
        for c, s in top:
            prizes[c] = prizes.get(c, 0.0) + s

        def cost(d: dict) -> float:
            return 0.5 if d.get("type") in (EdgeType.MENTIONS, EdgeType.HAS_ATTRIBUTE, EdgeType.DERIVED_FROM) \
                else (0.3 if d.get("fact_id") else 0.8)

        tree = prize_collecting_steiner_tree(sub, prizes, cost, max_nodes=40)
        return [n for n in tree.nodes() if self._is_chunk(n)]

    def _fact_chunks(self, fid: str) -> list[str]:
        f = self.kb.facts.get(fid)
        if not f:
            return []
        out = []
        for e in f.evidence_ids:
            ev = self.kb.evidence.get(e)
            if ev and self._chunk_visible(ev.chunk_id) and ev.chunk_id not in out:
                out.append(ev.chunk_id)
        return out

    def _fact_label(self, fid: str) -> str:
        f = self.kb.facts[fid]
        return f"{self.kb._name(f.subject_id)} {f.predicate} {self.kb._name(f.object_id)}"

    def _open_relation_chunks(self, plan: QueryPlan, anchors: dict[str, list[str]]) -> list[str]:
        out: list[str] = []
        for req in plan.requirements:
            if req.kind != ReqKind.RELATION or len(req.entities) != 1 or req.entities[0] not in anchors:
                continue
            want = {w[:5] for t in req.terms for w in tokenize(t) if len(w) >= 3}
            for eid in anchors[req.entities[0]]:
                for nb, ed in self.kb.graph.neighbors(eid):
                    fid = ed.get("fact_id")
                    pred = {w[:5] for w in tokenize(ed.get("relation_text") or str(ed.get("type", "")).replace("_", " ").lower())
                            if len(w) >= 3}
                    if fid and want & pred:
                        out.extend(self._fact_chunks(fid))
        return list(dict.fromkeys(out))

    def _attribute_claim_chunks(self, plan: QueryPlan, anchors: dict[str, list[str]]) -> list[str]:
        out: list[str] = []
        for req in plan.requirements:
            if req.kind != ReqKind.ATTRIBUTE or not req.entities or req.entities[0] not in anchors:
                continue
            want = set(tokenize(req.attribute or ""))
            for eid in anchors[req.entities[0]]:
                for nb, ed in self.kb.graph.neighbors(eid, [EdgeType.HAS_ATTRIBUTE]):
                    c = self.kb.claims.get(nb)
                    if c and want and want <= set(tokenize(c.attribute or "")):
                        for e in c.evidence_ids:
                            ev = self.kb.evidence.get(e)
                            if ev and self._chunk_visible(ev.chunk_id):
                                out.append(ev.chunk_id)
        return list(dict.fromkeys(out))

    # ===================================================================== question splitting (LLM)
    def _guided_steps(self, query: str, add_reason) -> tuple[dict[str, float], dict]:
        """Answer the question step by step: search for a step, let the model read a short answer from the
        passages found, put that answer into the next step. Returns passage scores and a trace entry.

        Answers only steer the search. They are never stored or asserted, and the model sees nothing the
        principal cannot read. Any model failure leaves the normal pipeline to work alone."""
        from eagle.llm.base import BudgetExceeded, LLMError

        out: dict[str, float] = {}
        info: dict = {"steps": []}
        answers: list[str] = []
        n = self.cfg.split_read_passages
        try:
            steps = self.splitter.split(query, self.cfg.split_max_steps)
            for i, step in enumerate(steps, 1):
                q = self.splitter.fill(step, answers)
                if q is None:  # needs an answer that was not found
                    info["stopped"] = f"step {i} depends on an unanswered step"
                    break
                cids = self._search_step(q, n * self.cfg.split_read_batches)
                answer, used = "", []
                for b in range(0, len(cids), n):
                    answer, used = self.splitter.read(q, [self.kb.chunks[c].reading_text() for c in cids[b:b + n]])
                    if answer:
                        used = [b + u for u in used]
                        break
                answers.append(answer)
                info["steps"].append({"question": q, "answer": answer, "passages": [cids[u] for u in used]})
                for rank, c in enumerate(cids):
                    out[c] = max(out.get(c, 0.0), 0.3 / (rank + 1))
                    add_reason(c, f"found for step {i}: {q}")
                for c in (cids[u] for u in used):
                    out[c] = 1.0
                    add_reason(c, f"supports step {i}: {q}")
        except BudgetExceeded as e:
            info["fallback"] = f"budget: {e}"
        except LLMError as e:
            info["fallback"] = f"model error: {str(e)[:200]}"
        return out, info

    def _pick(self, model, query: str, top: list[str], info: dict, add_reason) -> dict[str, float]:
        """Let the model choose and order the passages needed for the whole question, in one call. It only raises
        passages: what it does not pick keeps its score, so a wrong pick cannot remove evidence from the ranking."""
        from eagle.llm.base import BudgetExceeded, LLMError

        if not top:
            return {}
        try:
            picked = model.pick(query, [self.kb.chunks[c].reading_text() for c in top])
        except BudgetExceeded as e:
            info["fallback"] = f"budget: {e}"
            return {}
        except LLMError as e:
            info["pick_error"] = str(e)[:200]
            return {}
        info["picked"] = [top[i] for i in picked]
        for rank, i in enumerate(picked):
            add_reason(top[i], f"chosen by the model as evidence for the whole question (#{rank + 1})")
        return {top[i]: 1.0 - 0.1 * rank for rank, i in enumerate(picked)}

    def _search_step(self, q: str, n: int) -> list[str]:
        k, p = self.cfg.candidates_per_retriever, self._principal
        fused = reciprocal_rank_fusion({"dense": self.kb.chunk_vec.search(q, k, p),
                                        "lexical": self.kb.chunk_bm25.search(q, k, p)},
                                       self.cfg.rrf_k, self.cfg.retriever_weights)
        return [c for c, _, _ in fused if self._is_chunk(c)][:n]

    # ===================================================================== hop following
    def _aboutness(self, cid: str, name: str) -> float:
        """1.2 if ``name`` is the passage's first line (ignoring a "(...)" suffix), 1.0 if the passage opens with
        it, 0.6 if it appears early, else 0."""
        text = self.kb.chunks[cid].text
        n = normalize_name(name)
        if n and normalize_name(re.sub(r"\s*\([^()]*\)\s*$", "", text.split("\n", 1)[0])) == n:
            return 1.2
        head = normalize_name(text[:160])
        i = f" {head} ".find(f" {n} ") if n else -1
        return 0.0 if i < 0 else (1.0 if i <= 4 else 0.6)

    def _follow_hops(self, plan: QueryPlan, chunk_scores: dict[str, float], add_reason) -> dict[str, float]:
        """For "where was the director of X born?": X's passage -> who directed X -> that person's passage.

        The role holder is read from the passage itself (the mentioned entity closest to the role wording) or
        from a fact with that relation. It is a retrieval hint only: it scores passages and is never asserted."""
        out: dict[str, float] = {}
        ranked = sorted((c for c in chunk_scores if self._is_chunk(c)), key=lambda c: -chunk_scores[c])[:40]
        for req in plan.requirements:
            if req.kind != ReqKind.RELATION or len(req.entities) != 1 or not req.follow:
                continue
            start = req.entities[0]
            first = sorted((c for c in ranked if self._aboutness(c, start) > 0),
                           key=lambda c: (-self._aboutness(c, start), ranked.index(c)))[: self.cfg.hop_start_passages]
            for c in first:
                out[c] = 1.0
                add_reason(c, f"describes '{start}', where the requested relation starts")
                for eid, conf in self._role_holders(c, start, req.terms):
                    target = self._passage_about(eid, exclude=c)
                    if target and conf > out.get(target, 0.0):
                        out[target] = conf
                        add_reason(target, f"next hop: '{self.kb._name(eid)}' is linked to '{start}' "
                                           f"({req.terms[0]}) in another passage")
        return out

    def _role_holders(self, cid: str, start: str, terms: list[str]) -> list[tuple[str, float]]:
        text = self.kb.chunks[cid].text
        low = text.lower()
        spots = [m.span() for t in terms for m in re.finditer(rf"\b{re.escape(t[:6].lower())}\w*", low)]
        stems = {t[:5] for t in terms}
        start_n = normalize_name(start)
        found: dict[str, float] = {}
        for eid, _ in self.kb.graph.neighbors(cid, [EdgeType.MENTIONS]):
            ent = self.kb.resolver.entities.get(eid)
            if ent is None or self._is_generic(eid, self.kb.graph.get_node(eid)):
                continue
            n = normalize_name(ent.name)
            if not n or n in start_n or start_n in n or is_question_wording(ent.name.lower()):
                continue
            for _, ed in self.kb.graph.neighbors(eid):  # an extracted fact with this relation, evidenced here
                fid = ed.get("fact_id")
                if fid and cid in self._fact_chunks(fid) and \
                        stems & {w[:5] for w in tokenize(ed.get("relation_text") or "")}:
                    found[eid] = 1.0
            gaps = [(a - e) if a >= e else (s - b) + 15  # after the wording ("directed by X") beats before it
                    for m in re.finditer(re.escape(ent.name.lower()), low) for a, b in [m.span()]
                    for s, e in spots if a >= e or b <= s]
            if gaps and min(gaps) <= self.cfg.hop_max_gap:
                found[eid] = max(found.get(eid, 0.0), 1.0 - 0.5 * min(gaps) / self.cfg.hop_max_gap)
        return sorted(found.items(), key=lambda x: (-x[1], x[0]))[: self.cfg.hop_fanout]

    def _passage_about(self, eid: str, exclude: str) -> str | None:
        name = self.kb._name(eid)
        cands = {n for n, _ in self.kb.graph.neighbors(eid, [EdgeType.MENTIONS]) if self._is_chunk(n)}
        cands |= {c for c, _ in self.kb.chunk_bm25.search(name, 5, self._principal)}
        best, best_s = None, 0.0
        for c in sorted(cands):
            if c == exclude or not self._chunk_visible(c):
                continue
            about = self._aboutness(c, name)
            if about <= 0:
                continue
            v = self.kb.chunk_vec.vector(c)
            s = about + (0.3 * float(v @ self._qvec) if v is not None else 0.0)
            if s > best_s:
                best, best_s = c, s
        return best

    # ===================================================================== selection
    def _combine(self, comp: dict[str, dict[str, float]]) -> dict[str, float]:
        """Weighted sum of score components (weights in AERConfig.score_weights; tuned on dev only)."""
        w = self.cfg.score_weights
        out: dict[str, float] = {}
        for name, scores in comp.items():
            wt = w.get(name, 1.0)
            for c, v in scores.items():
                out[c] = out.get(c, 0.0) + wt * v
        return out

    def _select(self, scores: dict[str, float], pinned: dict[str, str]) -> list[str]:
        """Pinned (requirement/path) evidence first, then MMR by score, under token + count budgets."""
        budget, max_n = self.cfg.context_token_budget, self.cfg.max_chunks
        chosen: list[str] = []
        toks_used = 0
        chosen_tokens: list[set[str]] = []

        def take(c: str) -> bool:
            nonlocal toks_used
            t = estimate_tokens(self.kb.chunks[c].labelled_text())
            if toks_used + t > budget or len(chosen) >= max_n:
                return False
            chosen.append(c)
            chosen_tokens.append(self._toks(c))
            toks_used += t
            return True

        top = max((scores.get(c, 0.0) for c in scores if self._is_chunk(c)), default=0.0)
        # Pinned evidence goes first, but is capped and must still be minimally relevant, so structural
        # evidence (paths, Steiner) cannot crowd out relevance. Requirement evidence (claims, open relations)
        # outranks path evidence, which outranks Steiner connectors.
        prio = {"claim evidence": 0, "open relation evidence": 0, "evidence for path fact": 1,
                "on reasoning path": 2, "steiner subgraph": 3}
        pin_floor = self.cfg.pinned_min_relative_score * top
        n_pinned = 0
        for c in sorted(pinned, key=lambda c: (prio.get(pinned[c], 4), -scores.get(c, 0.0), c)):
            if n_pinned >= self.cfg.max_pinned_chunks:
                break
            if self._is_chunk(c) and c not in chosen and scores.get(c, 0.0) >= pin_floor and take(c):
                n_pinned += 1
        floor = self.cfg.min_relative_score * top  # relevance floor: never pad context with weak candidates
        rest = [c for c in scores if c not in chosen and self._is_chunk(c) and scores[c] >= floor]
        while rest and len(chosen) < max_n:
            def mmr(c: str) -> float:
                t = self._toks(c)
                red = max((len(t & u) / max(len(t | u), 1) for u in chosen_tokens), default=0.0)
                return 0.8 * scores[c] - 0.2 * red
            best = max(rest, key=lambda c: (mmr(c), c))
            rest.remove(best)
            if scores[best] <= 0:
                break
            take(best)
        return chosen

    # ===================================================================== coverage state
    def _state(self, selected: list[str], anchors: dict[str, list[str]], paths: list[dict]) -> EvidenceState:
        st = EvidenceState(anchors=anchors, chunk_ids=selected, paths=paths)
        for c in selected:
            ch = self.kb.chunks[c]
            st.chunk_text[c] = ch.text
            st.chunk_source[c] = ch.source_id
            st.chunk_mentions[c] = {nb for nb, _ in self.kb.graph.neighbors(c, [EdgeType.MENTIONS])}
        for p in paths:
            for fid in p["fact_ids"]:
                st.fact_evidence_chunks[fid] = set(self._fact_chunks(fid))
        ids = {i for v in anchors.values() for i in v}
        for eid in ids:
            e = self.kb.resolver.entities.get(eid)
            if e:
                st.entity_names[eid] = [e.name, *e.aliases] + ([e.name.rsplit(".", 1)[-1]] if "." in e.name else [])
            for nb, ed in self.kb.graph.neighbors(eid):
                fid = ed.get("fact_id")
                if fid and fid in self.kb.facts:
                    f = self.kb.facts[fid]
                    st.anchor_facts.append({"id": fid, "subject_id": f.subject_id, "object_id": f.object_id,
                                            "predicate": f.predicate, "relation_text": f.relation_text,
                                            "chunk_ids": self._fact_chunks(fid)})
            for nb, _ in self.kb.graph.neighbors(eid, [EdgeType.HAS_ATTRIBUTE]):
                c = self.kb.claims.get(nb)
                if c:
                    st.claims.append({"id": c.id, "subject_id": eid, "attribute": c.attribute, "value": c.value,
                                      "source_id": c.source_id,
                                      "chunk_ids": [self.kb.evidence[e].chunk_id for e in c.evidence_ids if e in self.kb.evidence]})
        if self.flags.use_contradictions:
            st.contradicting_pairs = {c.claim_ids for c in self.kb.contradictions.values() if c.kind == "conflict"}
        return st

    # ===================================================================== targeted expansion
    def _targeted(self, plan: QueryPlan, cov: RetrievalCoverage, anchors, unresolved, seeds, chunk_scores,
                  add_reason) -> int:
        """Missing-evidence analysis. Returns number of new candidates/seeds introduced."""
        new = 0
        by_id = {r.id: r for r in plan.requirements}
        for res in cov.results:
            if res.status == ReqStatus.SATISFIED:
                continue
            req = by_id[res.requirement_id]
            if res.status == ReqStatus.MISSING:
                for e in req.entities:
                    if e in unresolved:
                        ids = self._anchor(e, relaxed=True)
                        if ids:
                            anchors[e] = ids
                            unresolved.remove(e)
                            for i in ids:
                                seeds[i] = seeds.get(i, 0.0) + 0.5  # low-confidence anchor: lower weight
                            new += len(ids)
            if req.kind == ReqKind.RELATION and len(req.entities) >= 2 and all(e in anchors for e in req.entities[:2]):
                new += self._bridge_search(req.entities[0], req.entities[1], anchors, seeds, chunk_scores, add_reason)
            q = " ".join(req.entities + ([req.attribute] if req.attribute else []) + req.terms[:5])
            for cid, s in self.kb.chunk_bm25.search(q, 5, self._principal):
                if cid not in chunk_scores:
                    new += 1
                chunk_scores[cid] = max(chunk_scores.get(cid, 0.0), 0.3)
                add_reason(cid, f"targeted search for unmet requirement: {req.description}")
        return new

    def _bridge_search(self, a: str, b: str, anchors, seeds, chunk_scores, add_reason) -> int:
        """Look for intermediate entities mentioned near both endpoints; never invent an edge."""
        new = 0

        def neigh_entities(ids: list[str]) -> set[str]:
            out: set[str] = set()
            for eid in ids:
                for ch, _ in self.kb.graph.neighbors(eid, [EdgeType.MENTIONS]):
                    if self._is_chunk(ch):
                        out |= {e for e, _ in self.kb.graph.neighbors(ch, [EdgeType.MENTIONS])}
                for nb, ed in self.kb.graph.neighbors(eid):
                    if ed.get("fact_id"):
                        out.add(nb)
            return out - set(ids)

        na, nb_ = neigh_entities(anchors[a]), neigh_entities(anchors[b])
        bridges = sorted(na & nb_, key=lambda e: self._n_mentions(e))[:5]
        for e in bridges:
            if e not in seeds:
                seeds[e] = 0.5
                new += 1
            for ch, _ in self.kb.graph.neighbors(e, [EdgeType.MENTIONS]):
                if self._is_chunk(ch):
                    chunk_scores[ch] = max(chunk_scores.get(ch, 0.0), 0.35)
                    add_reason(ch, f"mentions bridge entity '{self.kb._name(e)}' between '{a}' and '{b}'")
        return new

    # ===================================================================== assembly
    def _assemble(self, query, plan, selected, scores, reasons, anchors, unresolved, paths, coverage, rounds,
                  trace) -> RetrievalResult:
        chunks = []
        for c in selected:
            ch = self.kb.chunks[c]
            chunks.append(SelectedChunk(chunk_id=c, text=ch.text, citation=f"{ch.metadata.get('uri')} — {ch.location.cite()}",
                                        uri=str(ch.metadata.get("uri")), source_id=ch.source_id,
                                        source_version=ch.source_version, score=round(scores.get(c, 0.0), 4),
                                        reasons=reasons.get(c, []), labelled_text=ch.metadata.get("labelled")))
        sel_set = set(selected)
        fact_ids = list(dict.fromkeys(f for p in paths for f in p["fact_ids"]))
        # plus facts touching anchors whose evidence was selected
        for e in sorted({i for v in anchors.values() for i in v}):
            for _, ed in self.kb.graph.neighbors(e):
                fid = ed.get("fact_id")
                if fid and fid not in fact_ids and set(self._fact_chunks(fid)) & sel_set:
                    fact_ids.append(fid)
        facts = []
        for fid in fact_ids[:30]:
            f = self.kb.facts.get(fid)
            if not f or not self._fact_visible(f):
                continue
            evs = [self.kb.evidence[e] for e in f.evidence_ids if e in self.kb.evidence and self._chunk_visible(self.kb.evidence[e].chunk_id)]
            facts.append(SelectedFact(
                fact_id=fid, subject=self.kb._name(f.subject_id), predicate=f.predicate, object=self.kb._name(f.object_id),
                confidence=f.extraction_confidence, verification=f.verification_status.value,
                evidence=[{"quote": ev.quote[:300], "citation": ev.location.cite(), "source_id": ev.source_id} for ev in evs],
                valid_from=f.valid_from.isoformat() if f.valid_from else None,
                valid_until=f.valid_until.isoformat() if f.valid_until else None))
        sel_paths = [SelectedPath(nodes=p["nodes"], labels=[self.kb._name(n)[:60] for n in p["nodes"]],
                                  edge_types=p["edge_types"], fact_ids=p["fact_ids"], score=round(p["score"], 4))
                     for p in paths]
        contras = []
        if self.flags.use_contradictions:
            anchor_ids = {i for v in anchors.values() for i in v}
            for c in self.kb.contradictions.values():
                if c.subject_id in anchor_ids:
                    cits = []
                    for cid in c.claim_ids:
                        cl = self.kb.claims.get(cid)
                        if cl:
                            for e in cl.evidence_ids:
                                ev = self.kb.evidence.get(e)
                                if ev and self._chunk_visible(ev.chunk_id):
                                    cits.append(f"{self.kb.chunks[ev.chunk_id].metadata.get('uri')} — {ev.location.cite()}")
                    if cits:
                        contras.append(ContradictionReport(subject=self.kb._name(c.subject_id), attribute=c.attribute,
                                                           values=list(c.values), kind=c.kind, citations=cits,
                                                           explanation=c.explanation))
        if coverage is None:
            status = "answerable" if chunks else "insufficient_evidence"
        elif coverage.complete:
            status = "answerable"
        elif coverage.status == "insufficient" or not chunks:
            status = "insufficient_evidence"
        else:
            status = "partial"
        anchor_out = {e: [{"id": i, "name": self.kb._name(i),
                           "type": (self.kb.resolver.entities.get(i).type if self.kb.resolver.entities.get(i) else None)}
                          for i in ids] for e, ids in anchors.items()}
        rest = sorted((c for c in scores if c not in sel_set and self._is_chunk(c)), key=lambda c: (-scores[c], c))
        return RetrievalResult(query=query, plan=plan, status=status, anchors=anchor_out, unresolved_entities=unresolved,
                               chunks=chunks, facts=facts, paths=sel_paths, contradictions=contras, coverage=coverage,
                               rounds=rounds, ranked_candidates=list(selected) + rest[:100], trace=trace)
