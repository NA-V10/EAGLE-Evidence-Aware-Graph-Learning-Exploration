"""Extraction from prose chunks.

- ``LLMExtractor``: schema-validated JSON extraction. Each relation/claim must cite a verbatim
  quote from the chunk; quotes are checked by string matching (whitespace/case-insensitive).
  Relations whose quote is not found are discarded and reported (never silently accepted).
- ``PatternExtractor``: deterministic, offline, low-recall relation patterns
  ("X depends on Y", "X uses Y", ...). Exists so the full pipeline runs without an LLM and for tests.
- ``GazetteerLinker``: links chunks to already-known entities by name/alias matching (MENTIONS),
  which is the main cross-format bridge (e.g., a design doc mentioning a code class).
"""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from eagle.ids import normalize_name, stable_id
from eagle.knowledge.extraction.structural import entity_id
from eagle.knowledge.models import (
    Chunk,
    Claim,
    Entity,
    Evidence,
    ExtractionResult,
    Fact,
    VerificationStatus,
)
from eagle.knowledge.predicates import SYMMETRIC, clean_predicate, is_literal, normalize_predicate
from eagle.llm.base import LLMError, StructuredLLM, wrap_data


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().casefold()


def find_quote(quote: str, text: str) -> tuple[int, int] | None:
    """Locate quote in text ignoring whitespace/case differences. Returns char span in original text."""
    q = _norm_ws(quote)
    if not q:
        return None
    # build normalized text with index map back to original
    idx_map: list[int] = []
    out: list[str] = []
    prev_space = False
    for i, ch in enumerate(text):
        if ch.isspace():
            if prev_space or not out:
                continue
            out.append(" ")
            idx_map.append(i)
            prev_space = True
        else:
            out.append(ch.casefold())
            idx_map.append(i)
            prev_space = False
    norm = "".join(out)
    pos = norm.find(q)
    if pos < 0:
        return None
    return idx_map[pos], idx_map[pos + len(q) - 1] + 1


def _make_evidence(chunk: Chunk, quote: str, span: tuple[int, int] | None, quality: float) -> Evidence:
    loc = chunk.location.model_copy()
    if span:
        loc = loc.model_copy(update={"char_start": span[0], "char_end": span[1]})
    return Evidence(id=stable_id("ev", chunk.id, quote[:300]), chunk_id=chunk.id, doc_id=chunk.doc_id,
                    source_id=chunk.source_id, source_version=chunk.source_version, quote=quote,
                    location=loc, quality=quality)


# --------------------------------------------------------------------------- LLM extractor
class _XEntity(BaseModel):
    name: str
    type: str = "Concept"
    description: str = Field(default="", description="at most 8 words, only if the text states it; else empty")


class _XRelation(BaseModel):
    subject: str
    predicate: str = Field(description="UPPER_SNAKE_CASE relation, e.g. DEPENDS_ON, IMPLEMENTS, PART_OF")
    object: str
    quote: str = Field(description="shortest verbatim span (ideally under 20 words) copied exactly from the text "
                                   "that states this relation")
    confidence: float = Field(ge=0, le=1, default=0.7)


class _XClaim(BaseModel):
    subject: str
    attribute: str
    value: str
    quote: str = Field(description="shortest verbatim span copied exactly from the text that states this claim")
    qualifiers: dict[str, str] = Field(default_factory=dict)


class _XResult(BaseModel):
    entities: list[_XEntity] = Field(default_factory=list)
    relations: list[_XRelation] = Field(default_factory=list)
    claims: list[_XClaim] = Field(default_factory=list)


EXTRACT_SYSTEM = (
    "You extract a knowledge graph from text (technical documents, encyclopedic articles, reports). Extract "
    "named entities (people, organizations, places, works, systems, components, datasets, concepts), explicit "
    "relations between them, and factual claims (subject, attribute, value, e.g. a date, a number, a version, "
    "a nationality). Only extract what the text explicitly states; do not infer. Every relation and claim MUST "
    "include a verbatim quote copied exactly from the text; use the shortest span that states it. Be concise: "
    "no commentary, short descriptions, no duplicate relations."
)


class LLMExtractor:
    """Quote-verified LLM extraction. ``deferred = True``: the KnowledgeBase queues chunks and runs this
    extractor concurrently in ``finalize()`` instead of once per chunk during ingestion."""

    deferred = True

    def __init__(self, llm: StructuredLLM, name: str = "llm@2") -> None:
        self.llm = llm
        self.name = name

    def extract_chunk(self, chunk: Chunk) -> ExtractionResult:
        res = ExtractionResult()
        try:
            out = self.llm.generate(_XResult, EXTRACT_SYSTEM,
                                    f"Section: {' > '.join(chunk.section_path)}\n{wrap_data(chunk.text)}")
        except LLMError as e:
            res.warnings.append(f"{chunk.id}: extraction failed: {e}")
            return res
        ws = chunk.workspace_id
        ents: dict[str, Entity] = {}

        def ent(name: str, etype: str = "Concept", desc: str = "") -> Entity:
            key = normalize_name(name)
            if key not in ents:
                ents[key] = Entity(id=entity_id(ws, "Entity", name), name=name.strip(), type=etype,
                                   description=desc, workspace_id=ws)
            return ents[key]

        for e in out.entities:
            if is_literal(e.name):
                continue  # a date, quantity or description is a value, not a node
            if find_quote(e.name, chunk.text) is None:
                res.warnings.append(f"{chunk.id}: entity '{e.name}' not found verbatim in text (kept, unverified)")
            ent(e.name, e.type, e.description)
        for r in out.relations:
            span = find_quote(r.quote, chunk.text)
            if span is None:
                res.warnings.append(f"{chunk.id}: dropped relation {r.subject}-{r.predicate}-{r.object}: quote not in source")
                continue
            raw = clean_predicate(r.predicate)
            ev = _make_evidence(chunk, chunk.text[span[0]:span[1]], span, quality=0.8)
            res.evidence.append(ev)
            if is_literal(r.object):  # keep the statement, as a claim: "directed 46 films" has no object entity
                s = ent(r.subject)
                res.claims.append(Claim(
                    id=stable_id("clm", chunk.source_id, s.id, "rel", raw, normalize_name(r.object)),
                    text=ev.quote, subject_id=s.id, attribute=normalize_name(raw.replace("_", " ")),
                    value=r.object.strip(), entity_ids=[s.id], evidence_ids=[ev.id], source_id=chunk.source_id,
                    source_version=chunk.source_version, extractor=self.name, extraction_confidence=r.confidence,
                    multi_valued=True, workspace_id=ws))
                continue
            pred, swap = normalize_predicate(raw)
            s, o = (ent(r.object), ent(r.subject)) if swap else (ent(r.subject), ent(r.object))
            if pred in SYMMETRIC and normalize_name(o.name) < normalize_name(s.name):
                s, o = o, s
            res.facts.append(Fact(
                id=stable_id("fact", s.id, pred, o.id), subject_id=s.id, predicate=pred, object_id=o.id,
                description=ev.quote, evidence_ids=[ev.id], source_ids=[chunk.source_id],
                source_versions={chunk.source_id: chunk.source_version}, extractor=self.name,
                extraction_confidence=r.confidence,
                # quote found => the span exists; entailment of the relation is NOT verified here
                verification_status=VerificationStatus.UNVERIFIED, workspace_id=ws,
                attributes={"raw_predicates": [raw]}))
        for c in out.claims:
            span = find_quote(c.quote, chunk.text)
            if span is None:
                res.warnings.append(f"{chunk.id}: dropped claim on '{c.subject}': quote not in source")
                continue
            s = ent(c.subject)
            ev = _make_evidence(chunk, chunk.text[span[0]:span[1]], span, quality=0.8)
            res.evidence.append(ev)
            res.claims.append(Claim(
                id=stable_id("clm", chunk.source_id, s.id, normalize_name(c.attribute), str(sorted(c.qualifiers.items()))),
                text=ev.quote, subject_id=s.id, attribute=normalize_name(c.attribute), value=c.value.strip(),
                entity_ids=[s.id], evidence_ids=[ev.id], source_id=chunk.source_id,
                source_version=chunk.source_version, extractor=self.name, qualifiers=c.qualifiers, workspace_id=ws))
        for e in ents.values():
            res.entities.append(e)
            res.mentions.append((chunk.id, e.id))
        return res


# --------------------------------------------------------------------------- pattern extractor
_DET = r"(?:(?:[Tt]he|[Aa]n?)\s+)?"
_NAME = _DET + r"((?:`[^`]+`)|(?:[A-Z][\w\-]*(?:\s+[A-Z][\w\-]*){0,3}))"
_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(_NAME + r"\s+(?:depends on|requires|relies on)\s+" + _NAME), "DEPENDS_ON"),
    (re.compile(_NAME + r"\s+(?:uses|calls|invokes|queries)\s+" + _NAME), "USES"),
    (re.compile(_NAME + r"\s+implements\s+" + _NAME), "IMPLEMENTS"),
    (re.compile(_NAME + r"\s+(?:is part of|belongs to)\s+" + _NAME), "PART_OF"),
    (re.compile(_NAME + r"\s+(?:stores (?:data |its data )?in|writes to|persists to)\s+" + _NAME), "STORES_IN"),
    (re.compile(_NAME + r"\s+(?:replaces|supersedes)\s+" + _NAME), "SUPERSEDES"),
    (re.compile(_NAME + r"\s+(?:is maintained by|is owned by|was written by|is authored by)\s+" + _NAME), "AUTHORED_BY"),
]
_CLAIM = re.compile(r"(?:[Tt]he\s+)?(\w[\w\s\-]{1,39}?)\s+of\s+" + _NAME + r"\s+(?:is|was|=)\s+([\w\.\-%/ ]{1,30}?)(?:[\.,;]|$)", re.M)
_SENT = re.compile(r"[^.!?\n]+[.!?]?")
_STOP_ENTS = {"The", "This", "That", "It", "We", "A", "An", "In", "If", "When", "For", "Each", "All"}


def _clean(name: str) -> str:
    n = name.strip().strip("`").strip()
    for det in ("The ", "A ", "An "):
        if n.startswith(det):
            n = n[len(det):]
    return n


class PatternExtractor:
    name = "pattern@1"

    def extract_chunk(self, chunk: Chunk) -> ExtractionResult:
        res = ExtractionResult()
        ws = chunk.workspace_id
        seen: dict[str, Entity] = {}

        def ent(name: str) -> Entity | None:
            n = _clean(name)
            if not n or n in _STOP_ENTS or len(n) < 2:
                return None
            e = seen.get(normalize_name(n))
            if e is None:
                e = Entity(id=entity_id(ws, "Entity", n), name=n, type="Concept", workspace_id=ws)
                seen[normalize_name(n)] = e
            return e

        for sm in _SENT.finditer(chunk.text):
            sent = sm.group(0)
            for pat, pred in _PATTERNS:
                for m in pat.finditer(sent):
                    s, o = ent(m.group(1)), ent(m.group(2))
                    if not s or not o or s.id == o.id:
                        continue
                    span = (sm.start(), sm.end())
                    ev = _make_evidence(chunk, sent.strip(), span, quality=0.7)
                    res.evidence.append(ev)
                    res.facts.append(Fact(
                        id=stable_id("fact", s.id, pred, o.id), subject_id=s.id, predicate=pred, object_id=o.id,
                        description=sent.strip(), evidence_ids=[ev.id], source_ids=[chunk.source_id],
                        source_versions={chunk.source_id: chunk.source_version}, extractor=self.name,
                        extraction_confidence=0.6, verification_status=VerificationStatus.SUPPORTED, workspace_id=ws))
            for m in _CLAIM.finditer(sent):
                attr, subj, val = m.group(1).strip(), m.group(2), m.group(3).strip()
                s = ent(subj)
                if not s:
                    continue
                ev = _make_evidence(chunk, sent.strip(), (sm.start(), sm.end()), quality=0.7)
                res.evidence.append(ev)
                res.claims.append(Claim(
                    id=stable_id("clm", chunk.source_id, s.id, normalize_name(attr)), text=sent.strip(),
                    subject_id=s.id, attribute=normalize_name(attr), value=val, entity_ids=[s.id],
                    evidence_ids=[ev.id], source_id=chunk.source_id, source_version=chunk.source_version,
                    extractor=self.name, extraction_confidence=0.6,
                    verification_status=VerificationStatus.SUPPORTED, workspace_id=ws))
        for e in seen.values():
            res.entities.append(e)
            res.mentions.append((chunk.id, e.id))
        return res


# --------------------------------------------------------------------------- gazetteer
class GazetteerLinker:
    """Find mentions of known entity names/aliases in text (word-boundary, case-insensitive).

    Implementation: dictionary of casefolded word n-grams (n <= max_ngram), probed at every token
    position. Cost is O(tokens x max_ngram) per text, independent of the number of entities
    (an earlier single-regex alternation was O(chars x entities) and did not scale).
    Short names (< min_len chars) are skipped; surface forms shared by several entities are not linked.
    """

    _WORD = re.compile(r"\w+(?:[\-\.']\w+)*")

    def __init__(self, min_len: int = 4, max_ngram: int = 6) -> None:
        self.min_len = min_len
        self.max_ngram = max_ngram
        self._lookup: dict[str, set[str]] = {}

    @classmethod
    def _key(cls, text: str) -> str:
        return " ".join(m.group(0).casefold() for m in cls._WORD.finditer(text))

    def build(self, entities: list[Entity]) -> None:
        self._lookup.clear()
        for e in entities:
            if e.attributes.get("external"):
                continue
            names = {e.name, *e.aliases}
            if e.type in ("Function", "Class", "Module"):
                names.add(e.name.rsplit(".", 1)[-1])
            for n in names:
                k = self._key(n)
                if len(n) >= self.min_len and k and len(k.split()) <= self.max_ngram:
                    self._lookup.setdefault(k, set()).add(e.id)

    @property
    def empty(self) -> bool:
        return not self._lookup

    def find(self, text: str) -> list[tuple[str, str]]:
        """Return (surface form, entity id) for unambiguous mentions; longest match wins at each position."""
        if not self._lookup:
            return []
        words = [(m.group(0), m.group(0).casefold()) for m in self._WORD.finditer(text)]
        out: list[tuple[str, str]] = []
        i = 0
        while i < len(words):
            hit = None
            for n in range(min(self.max_ngram, len(words) - i), 0, -1):
                ids = self._lookup.get(" ".join(w[1] for w in words[i:i + n]))
                if ids:
                    hit = (n, ids)
                    break
            if hit:
                n, ids = hit
                if len(ids) == 1:
                    out.append((" ".join(w[0] for w in words[i:i + n]), next(iter(ids))))
                i += n
            else:
                i += 1
        return out

    def link(self, chunk: Chunk) -> list[tuple[str, str]]:
        return sorted({(chunk.id, eid) for _, eid in self.find(chunk.text)})


# --------------------------------------------------------------------------- mention extractor
class MentionExtractor:
    """Offline proper-noun mention extraction (capitalized sequences, quoted terms, code identifiers).

    Produces entities + chunk MENTIONS links only (no relations), i.e. a passage–phrase bipartite graph
    in the spirit of HippoRAG's passage/phrase nodes, without an LLM. Precision is modest; entities are
    typed ``Mention`` (generic, so resolution can merge them with typed entities by exact name).
    """

    name = "mention@1"
    _SKIP = {"I", "He", "She", "They", "We", "It", "His", "Her", "Their", "Its", "This", "That", "These", "Those",
             "There", "Here", "However", "In", "On", "At", "By", "For", "From", "With", "After", "Before", "During",
             "As", "But", "And", "Or", "If", "When", "While", "Although", "Since", "Also", "Then", "Thus"}

    def __init__(self, max_per_chunk: int = 25) -> None:
        self.max_per_chunk = max_per_chunk

    def extract_chunk(self, chunk: Chunk) -> ExtractionResult:
        from eagle.retrieval.query import extract_query_entities  # shared surface-form heuristics

        res = ExtractionResult()
        names = [n for n in extract_query_entities(chunk.text) if n not in self._SKIP and len(n) >= 3
                 and not n.isdigit()][: self.max_per_chunk]
        for n in names:
            e = Entity(id=entity_id(chunk.workspace_id, "Entity", n), name=n, type="Concept",
                       workspace_id=chunk.workspace_id, attributes={"extractor": self.name})
            res.entities.append(e)
            res.mentions.append((chunk.id, e.id))
        return res
