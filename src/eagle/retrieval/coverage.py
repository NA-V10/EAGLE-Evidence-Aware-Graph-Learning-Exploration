"""Stage 8 — Evidence Completeness Engine.

Evaluates each QueryPlan requirement against the retrieved evidence with *structured* checks:

  ENTITY     satisfied  : query entity anchored to a graph entity AND >=1 selected chunk mentions it
             partial    : anchored, but no selected evidence mentions it
             missing    : not anchored (unknown to the knowledge base)
  RELATION   satisfied  : a selected path connects both anchors and every fact edge on it has
                          evidence in the selected chunks; or one selected chunk mentions both
                          (co-mention: weaker, scored 0.7)
             partial    : both anchored, evidence for each, but no evidenced connection (missing bridge)
             missing    : at least one endpoint unanchored
  ATTRIBUTE  satisfied  : a claim (subject=anchor, attribute ~ requested) with selected evidence,
                          or a selected chunk mentioning the entity and containing the attribute terms
             conflicting: two or more such claims disagree (unresolved contradiction)
  TOPIC      satisfied  : a selected chunk covers >= 60% of query terms; partial >= 30%

Independent-source counting: evidence from the same source_id counts once, so repeated
passages from one document are never treated as independent confirmation.
An LLM is NOT used to declare completeness. (An optional LLM judge may later add a
semantic 'answerable' signal, recorded separately.)
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from eagle.ids import normalize_name
from eagle.retrieval.indexes import tokenize
from eagle.retrieval.query import QueryPlan, ReqKind, Requirement


class ReqStatus(StrEnum):
    SATISFIED = "satisfied"
    PARTIAL = "partial"
    MISSING = "missing"
    CONFLICTING = "conflicting"


STATUS_SCORE = {ReqStatus.SATISFIED: 1.0, ReqStatus.PARTIAL: 0.4, ReqStatus.MISSING: 0.0, ReqStatus.CONFLICTING: 0.5}


class RequirementResult(BaseModel):
    requirement_id: str
    kind: ReqKind
    description: str
    status: ReqStatus
    score: float
    supporting_chunk_ids: list[str] = Field(default_factory=list)
    supporting_fact_ids: list[str] = Field(default_factory=list)
    supporting_claim_ids: list[str] = Field(default_factory=list)
    independent_sources: int = 0
    reason: str = ""
    missing: list[str] = Field(default_factory=list)  # what would satisfy it (e.g. 'bridge between A and B')


class RetrievalCoverage(BaseModel):
    results: list[RequirementResult]
    coverage_score: float
    status: str  # complete | partial | insufficient
    missing: list[str]
    conflicts: list[str]

    @property
    def complete(self) -> bool:
        return self.status == "complete"


class EvidenceState(BaseModel):
    """What the retriever currently holds — the completeness engine's only input."""

    anchors: dict[str, list[str]] = Field(default_factory=dict)  # query surface form -> entity ids
    chunk_ids: list[str] = Field(default_factory=list)
    chunk_mentions: dict[str, set[str]] = Field(default_factory=dict)  # chunk id -> entity ids
    chunk_text: dict[str, str] = Field(default_factory=dict)
    chunk_source: dict[str, str] = Field(default_factory=dict)
    paths: list[dict] = Field(default_factory=list)  # {"nodes": [...], "fact_ids": [...]}
    fact_evidence_chunks: dict[str, set[str]] = Field(default_factory=dict)  # fact id -> chunk ids
    claims: list[dict] = Field(default_factory=list)  # {"id","subject_id","attribute","value","chunk_ids","source_id"}
    contradicting_pairs: set[tuple[str, str]] = Field(default_factory=set)
    entity_names: dict[str, list[str]] = Field(default_factory=dict)  # entity id -> names/aliases
    anchor_facts: list[dict] = Field(default_factory=list)  # {"id","subject_id","object_id","predicate","chunk_ids"}


class CompletenessEngine:
    def __init__(self, threshold: float = 0.8) -> None:
        self.threshold = threshold

    def evaluate(self, plan: QueryPlan, st: EvidenceState) -> RetrievalCoverage:
        results = [self._eval(r, st) for r in plan.requirements]
        total_w = sum(r.weight for r in plan.requirements) or 1.0
        score = sum(res.score * req.weight for res, req in zip(results, plan.requirements)) / total_w
        all_ok = all(r.status == ReqStatus.SATISFIED for r in results)
        any_missing = any(r.status == ReqStatus.MISSING for r in results)
        if all_ok and score >= self.threshold:
            status = "complete"
        elif any_missing and score < 0.5:
            status = "insufficient"
        else:
            status = "partial"
        return RetrievalCoverage(
            results=results, coverage_score=round(score, 4), status=status,
            missing=[m for r in results for m in r.missing],
            conflicts=[r.description for r in results if r.status == ReqStatus.CONFLICTING])

    # ------------------------------------------------------------------
    def _mentions(self, st: EvidenceState, eid: str) -> list[str]:
        names = [normalize_name(n) for n in st.entity_names.get(eid, [])]
        out = []
        for c in st.chunk_ids:
            if eid in st.chunk_mentions.get(c, set()):
                out.append(c)
            elif names and any(n and n in normalize_name(st.chunk_text.get(c, "")) for n in names):
                out.append(c)
        return out

    def _n_sources(self, st: EvidenceState, chunks: list[str]) -> int:
        return len({st.chunk_source.get(c, c) for c in chunks})

    def _result(self, r: Requirement, status: ReqStatus, reason: str, st: EvidenceState, chunks=(), facts=(),
                claims=(), missing=(), score: float | None = None) -> RequirementResult:
        chunks = list(dict.fromkeys(chunks))
        n_src = self._n_sources(st, chunks)
        if status == ReqStatus.SATISFIED and n_src < r.min_sources:
            status = ReqStatus.PARTIAL
            reason += f"; only {n_src} independent source(s), {r.min_sources} required"
        return RequirementResult(requirement_id=r.id, kind=r.kind, description=r.description, status=status,
                                 score=STATUS_SCORE[status] if score is None or status != ReqStatus.SATISFIED else score,
                                 supporting_chunk_ids=chunks, supporting_fact_ids=list(facts),
                                 supporting_claim_ids=list(claims), independent_sources=n_src, reason=reason,
                                 missing=list(missing))

    def _eval(self, r: Requirement, st: EvidenceState) -> RequirementResult:
        if r.kind == ReqKind.ENTITY:
            e = r.entities[0]
            ids = st.anchors.get(e, [])
            if not ids:
                text_hits = self._text_chunks(st, e)
                if text_hits:
                    return self._result(r, ReqStatus.SATISFIED, f"'{e}' mentioned verbatim (no graph entity)", st,
                                        text_hits, score=0.8)
                return self._result(r, ReqStatus.MISSING, f"'{e}' not found in the knowledge base", st,
                                    missing=[f"entity '{e}' unknown"])
            chunks = [c for eid in ids for c in self._mentions(st, eid)] + self._text_chunks(st, e)
            if chunks:
                return self._result(r, ReqStatus.SATISFIED, f"{len(chunks)} selected passage(s) mention '{e}'", st, chunks)
            return self._result(r, ReqStatus.PARTIAL, f"'{e}' anchored but no selected passage mentions it", st,
                                missing=[f"passage describing '{e}'"])

        if r.kind == ReqKind.RELATION and len(r.entities) == 1:
            return self._eval_open_relation(r, st)
        if r.kind == ReqKind.RELATION:
            a, b = r.entities[:2]
            ia, ib = st.anchors.get(a, []), st.anchors.get(b, [])
            if not ia or not ib:
                ta, tb = self._text_chunks(st, a), self._text_chunks(st, b)
                both = [c for c in ta if c in tb]
                if both:
                    return self._result(r, ReqStatus.SATISFIED, "a selected passage mentions both (text match)", st,
                                        both, score=0.6)
                if (ia or ta) and (ib or tb):
                    return self._result(r, ReqStatus.PARTIAL, f"both mentioned, no evidenced connection between '{a}' and '{b}'",
                                        st, ta + tb, missing=[f"bridge between '{a}' and '{b}'"])
                unk = [x for x, ids, t in ((a, ia, ta), (b, ib, tb)) if not ids and not t]
                return self._result(r, ReqStatus.MISSING, f"unanchored: {unk}", st,
                                    missing=[f"entity '{x}' unknown" for x in unk])
            sa, sb = set(ia), set(ib)
            selected = set(st.chunk_ids)
            for p in st.paths:
                nodes = p["nodes"]
                if not (set(nodes) & sa and set(nodes) & sb):
                    continue
                facts = p.get("fact_ids", [])
                ev_chunks = [c for f in facts for c in st.fact_evidence_chunks.get(f, set()) if c in selected]
                facts_ok = all(st.fact_evidence_chunks.get(f, set()) & selected for f in facts)
                path_chunks = [n for n in nodes if n in selected]
                if facts_ok and (facts or path_chunks):
                    return self._result(r, ReqStatus.SATISFIED, f"evidenced path of length {len(nodes) - 1}", st,
                                        ev_chunks + path_chunks, facts)
            co = [c for c in st.chunk_ids if self._mentions_any(st, c, sa) and self._mentions_any(st, c, sb)]
            if co:
                return self._result(r, ReqStatus.SATISFIED, "a selected passage mentions both entities", st, co,
                                    score=0.7)
            return self._result(r, ReqStatus.PARTIAL, f"no evidenced connection between '{a}' and '{b}'", st,
                                [c for eid in sa | sb for c in self._mentions(st, eid)],
                                missing=[f"bridge between '{a}' and '{b}'"])

        if r.kind == ReqKind.ATTRIBUTE:
            e = r.entities[0]
            ids = set(st.anchors.get(e, []))
            want = set(tokenize(r.attribute or ""))
            if not ids:
                hits = [c for c in self._text_chunks(st, e) if want and want <= set(tokenize(st.chunk_text.get(c, "")))]
                if hits:
                    return self._result(r, ReqStatus.SATISFIED, f"passage mentions '{e}' and '{r.attribute}' (text match)",
                                        st, hits, score=0.7)
                return self._result(r, ReqStatus.MISSING, f"'{e}' not found", st, missing=[f"entity '{e}' unknown"])
            selected = set(st.chunk_ids)
            hits = [c for c in st.claims if c["subject_id"] in ids and want and want <= set(tokenize(c["attribute"] or ""))
                    and set(c["chunk_ids"]) & selected]
            if hits:
                values = {normalize_name(h["value"] or "") for h in hits}
                chunks = [ch for h in hits for ch in h["chunk_ids"] if ch in selected]
                claim_ids = [h["id"] for h in hits]
                pair_conflict = any((x, y) in st.contradicting_pairs or (y, x) in st.contradicting_pairs
                                    for x in claim_ids for y in claim_ids if x != y)
                if len(values) > 1 and pair_conflict:
                    return self._result(r, ReqStatus.CONFLICTING,
                                        f"conflicting values for {r.attribute}: {sorted(values)}", st, chunks,
                                        claims=claim_ids, missing=[f"resolution of conflicting '{r.attribute}' of '{e}'"])
                return self._result(r, ReqStatus.SATISFIED, f"claim(s) state {r.attribute}", st, chunks, claims=claim_ids)
            textual = [c for eid in ids for c in self._mentions(st, eid)
                       if want and want <= set(tokenize(st.chunk_text.get(c, "")))]
            if textual:
                return self._result(r, ReqStatus.SATISFIED, f"passage mentions '{e}' and '{r.attribute}'", st,
                                    textual, score=0.8)
            return self._result(r, ReqStatus.PARTIAL, f"no evidence for '{r.attribute}' of '{e}'", st,
                                missing=[f"'{r.attribute}' of '{e}'"])

        # TOPIC
        terms = set(r.terms)
        best, best_c = 0.0, None
        for c in st.chunk_ids:
            cov = len(terms & set(tokenize(st.chunk_text.get(c, "")))) / max(len(terms), 1)
            if cov > best:
                best, best_c = cov, c
        if best >= 0.6:
            return self._result(r, ReqStatus.SATISFIED, f"passage covers {best:.0%} of query terms", st, [best_c])
        if best >= 0.3:
            return self._result(r, ReqStatus.PARTIAL, f"best passage covers {best:.0%} of query terms", st,
                                [best_c] if best_c else [], missing=["passage covering remaining query terms"])
        return self._result(r, ReqStatus.MISSING, "no passage covers the query terms", st,
                            missing=["any relevant passage"])

    @staticmethod
    def _stems(words) -> set[str]:
        return {w[:5] for w in words if len(w) >= 3}

    def _eval_open_relation(self, r: Requirement, st: EvidenceState) -> RequirementResult:
        e = r.entities[0]
        ids = set(st.anchors.get(e, []))
        want = self._stems(t for term in r.terms for t in tokenize(term))
        selected = set(st.chunk_ids)
        for f in st.anchor_facts:
            if (f["subject_id"] in ids or f["object_id"] in ids) and                     want & self._stems(tokenize(f.get("relation_text") or f["predicate"].replace("_", " ").lower())):
                ev = [c for c in f["chunk_ids"] if c in selected]
                if ev:
                    return self._result(r, ReqStatus.SATISFIED, f"fact {f['predicate']} with selected evidence", st,
                                        ev, facts=[f["id"]])
        cands = [c for eid in ids for c in self._mentions(st, eid)] + self._text_chunks(st, e)
        textual = [c for c in dict.fromkeys(cands) if want & self._stems(tokenize(st.chunk_text.get(c, "")))]
        if textual:
            return self._result(r, ReqStatus.SATISFIED, "passage mentions the entity with the relation term", st,
                                textual, score=0.7)
        if not ids and not cands:
            return self._result(r, ReqStatus.MISSING, f"'{e}' not found", st, missing=[f"entity '{e}' unknown"])
        return self._result(r, ReqStatus.PARTIAL, f"no evidence of a '{' '.join(r.terms)}' relation for '{e}'", st,
                            cands, missing=[f"'{' '.join(r.terms)}' relation of '{e}'"])

    def _text_chunks(self, st: EvidenceState, surface: str) -> list[str]:
        """Selected chunks containing the surface form (normalized, word-boundary)."""
        import re

        n = normalize_name(surface)
        if len(n) < 3:
            return []
        pat = re.compile(rf"(?<!\w){re.escape(n)}(?!\w)")
        return [c for c in st.chunk_ids if pat.search(normalize_name(st.chunk_text.get(c, "")))]

    def _mentions_any(self, st: EvidenceState, chunk: str, ids: set[str]) -> bool:
        if st.chunk_mentions.get(chunk, set()) & ids:
            return True
        text = normalize_name(st.chunk_text.get(chunk, ""))
        return any(normalize_name(n) in text for i in ids for n in st.entity_names.get(i, []) if n)
