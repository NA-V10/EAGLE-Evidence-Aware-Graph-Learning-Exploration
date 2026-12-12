"""Deterministic extraction from document structure (no LLM).

- Code: module/class/function entities; DEFINES, IMPORTS, INHERITS, CALLS facts.
  Call targets are recorded as unresolved names and resolved repository-wide later
  (``resolve_code_references``) — a call to ``foo`` only becomes a fact if exactly one
  known symbol named ``foo`` exists; ambiguous calls are kept as warnings, never guessed.
- Tables: the first column is treated as the row key (an assumption recorded on the entity);
  every other non-empty cell becomes a Claim(subject=row key, attribute=column, value=cell),
  which is what the contradiction detector compares across sources.
- Markdown/HTML links: REFERENCES facts between the document and the link target.
"""

from __future__ import annotations

from eagle.canonical.models import CanonicalDocument, Element, ElementKind
from eagle.ids import normalize_name, stable_id
from eagle.knowledge.models import (
    Chunk,
    Claim,
    EdgeType,
    Entity,
    Evidence,
    ExtractionResult,
    Fact,
    VerificationStatus,
)

EXTRACTOR = "structural@1"


def _code_aliases(short: str | None, qualname: str) -> list[str]:
    """Short name plus its CamelCase/snake_case split ('QueryEngine' -> 'Query Engine')."""
    import re

    out: list[str] = []
    if short and short != qualname:
        out.append(short)
        split = " ".join(re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+", short))
        if split and split.lower() != short.lower() and len(split.split()) > 1:
            out.append(split)
    return out


def entity_id(workspace: str, etype: str, key: str) -> str:
    return stable_id("ent", workspace, etype, normalize_name(key))


class StructuralExtractor:
    name = EXTRACTOR

    def extract(self, doc: CanonicalDocument, chunks: list[Chunk]) -> ExtractionResult:
        res = ExtractionResult()
        el_to_chunk: dict[str, Chunk] = {}
        for c in chunks:
            for eid in c.element_ids:
                el_to_chunk[eid] = c
        ws = doc.metadata.workspace_id
        self._doc_entity(doc, res)
        for el, _ in doc.elements():
            chunk = el_to_chunk.get(el.id)
            if el.kind in (ElementKind.MODULE, ElementKind.CLASS, ElementKind.FUNCTION) and chunk:
                self._code(doc, el, chunk, res, ws)
            elif el.kind == ElementKind.ROW and chunk and el.attributes.get("values"):
                self._row(doc, el, chunk, res, ws)
            if chunk and el.attributes.get("links"):
                self._links(doc, el, chunk, res, ws)
        return res

    # ------------------------------------------------------------------ helpers
    def _evidence(self, doc: CanonicalDocument, el: Element, chunk: Chunk, quote: str | None = None) -> Evidence:
        q = quote if quote is not None else (el.text or el.title or "")
        ev = Evidence(
            id=stable_id("ev", chunk.id, el.id, q[:200]), chunk_id=chunk.id, doc_id=doc.id,
            source_id=doc.metadata.source_id, source_version=doc.metadata.version,
            quote=q[:2000], location=el.location, quality=1.0,
        )
        return ev

    def _fact(self, doc, s: str, p: str, o: str, ev: Evidence, desc: str, ws: str, conf: float = 1.0) -> Fact:
        return Fact(
            id=stable_id("fact", s, p, o), subject_id=s, predicate=p, object_id=o, description=desc,
            evidence_ids=[ev.id], source_ids=[doc.metadata.source_id],
            source_versions={doc.metadata.source_id: doc.metadata.version}, extractor=EXTRACTOR,
            extraction_confidence=conf, verification_status=VerificationStatus.DETERMINISTIC, workspace_id=ws,
        )

    def _doc_entity(self, doc: CanonicalDocument, res: ExtractionResult) -> None:
        if doc.metadata.title:
            pass  # documents are graph nodes already (Document/Chunk); no entity duplication

    def _code(self, doc, el: Element, chunk: Chunk, res: ExtractionResult, ws: str) -> None:
        qn = el.attributes.get("qualname") or el.title or ""
        etype = {"module": "Module", "class": "Class", "function": "Function"}[el.kind.value]
        ent = Entity(id=entity_id(ws, "CodeSymbol", qn), name=qn, type=etype,
                     aliases=_code_aliases(el.title, qn),
                     description=(el.attributes.get("docstring") or (el.text if el.kind == ElementKind.MODULE else ""))[:500],
                     external_ids={"python": qn}, workspace_id=ws,
                     attributes={"path": el.location.path, "kind": etype})
        ev = self._evidence(doc, el, chunk, quote=(el.text or "")[:400])
        ent.evidence_ids.append(ev.id)
        res.entities.append(ent)
        res.evidence.append(ev)
        res.mentions.append((chunk.id, ent.id))
        # parent DEFINES child
        if "." in qn and el.kind != ElementKind.MODULE:
            parent_qn = qn.rsplit(".", 1)[0]
            pid = entity_id(ws, "CodeSymbol", parent_qn)
            res.facts.append(self._fact(doc, pid, EdgeType.DEFINES, ent.id, ev, f"{parent_qn} defines {qn}", ws))
        if el.kind == ElementKind.MODULE:
            for imp in (c for c in el.children if c.kind == ElementKind.IMPORT):
                iev = self._evidence(doc, imp, chunk)
                res.evidence.append(iev)
                for target in imp.attributes.get("targets", []):
                    tid = entity_id(ws, "CodeSymbol", target)
                    res.entities.append(Entity(id=tid, name=target, type="Module", external_ids={"python": target},
                                               workspace_id=ws, attributes={"kind": "Module", "external": True}))
                    res.facts.append(self._fact(doc, ent.id, EdgeType.IMPORTS, tid, iev, f"{qn} imports {target}", ws))
        if el.kind == ElementKind.CLASS:
            for base in el.attributes.get("bases", []):
                res.facts.append(Fact(
                    **self._fact(doc, ent.id, EdgeType.INHERITS, entity_id(ws, "CodeSymbol", base), ev,
                                 f"{qn} inherits from {base}", ws).model_dump(exclude={"attributes"}),
                    attributes={"unresolved_object": base}))
        if el.kind == ElementKind.FUNCTION:
            for callee in el.attributes.get("calls", []):
                res.facts.append(Fact(
                    **self._fact(doc, ent.id, EdgeType.CALLS, f"unresolved:{callee}", ev,
                                 f"{qn} calls {callee}", ws).model_dump(exclude={"attributes"}),
                    attributes={"unresolved_object": callee}))

    def _row(self, doc, row: Element, chunk: Chunk, res: ExtractionResult, ws: str) -> None:
        values: dict[str, str] = row.attributes["values"]
        cells = {c.attributes.get("column"): c for c in row.children}
        key_col = next(iter(values))
        key = values[key_col].strip()
        if not key:
            return
        ent = Entity(id=entity_id(ws, "Entity", key), name=key, type=key_col, workspace_id=ws,
                     attributes={"key_column_inferred": True})
        key_ev = self._evidence(doc, cells.get(key_col, row), chunk, quote=row.text)
        ent.evidence_ids.append(key_ev.id)
        res.entities.append(ent)
        res.evidence.append(key_ev)
        res.mentions.append((chunk.id, ent.id))
        for col, val in values.items():
            if col == key_col or not str(val).strip():
                continue
            cell = cells.get(col, row)
            ev = self._evidence(doc, cell, chunk, quote=f"{key_col}={key}; {col}={val}")
            if "formula" in cell.attributes:
                ev.quote += f" (formula {cell.attributes['formula']})"
            res.evidence.append(ev)
            res.claims.append(Claim(
                id=stable_id("clm", doc.metadata.source_id, ent.id, normalize_name(col)),
                text=f"{key} {col}: {val}", subject_id=ent.id, attribute=normalize_name(col), value=str(val).strip(),
                entity_ids=[ent.id], evidence_ids=[ev.id], source_id=doc.metadata.source_id,
                source_version=doc.metadata.version, extractor=EXTRACTOR, extraction_confidence=1.0,
                verification_status=VerificationStatus.DETERMINISTIC, workspace_id=ws,
            ))

    def _links(self, doc, el: Element, chunk: Chunk, res: ExtractionResult, ws: str) -> None:
        for link in el.attributes["links"]:
            href = link.get("href", "")
            if not href or href.startswith("#"):
                continue
            target = Entity(id=entity_id(ws, "Resource", href), name=link.get("text") or href, type="Resource",
                            aliases=[href], external_ids={"uri": href}, workspace_id=ws)
            ev = self._evidence(doc, el, chunk)
            res.entities.append(target)
            res.evidence.append(ev)
            res.mentions.append((chunk.id, target.id))


def resolve_code_references(facts: list[Fact], entities: dict[str, Entity]) -> tuple[list[Fact], list[str]]:
    """Resolve ``unresolved:<name>`` call targets and base-class names against known code symbols.

    Only unambiguous matches (exactly one symbol with that short name or qualname suffix) become facts.
    """
    by_short: dict[str, list[str]] = {}
    for e in entities.values():
        if e.type in ("Function", "Class", "Module") and not e.attributes.get("external"):
            short = e.name.rsplit(".", 1)[-1]
            by_short.setdefault(short, []).append(e.id)
    resolved: list[Fact] = []
    warnings: list[str] = []
    for f in facts:
        name = f.attributes.get("unresolved_object")
        if name is None:
            resolved.append(f)
            continue
        if f.object_id in entities and not entities[f.object_id].attributes.get("external"):
            resolved.append(f)
            continue
        short = name.rsplit(".", 1)[-1]
        cands = [c for c in by_short.get(short, []) if c != f.subject_id]
        if len(cands) == 1:
            resolved.append(f.model_copy(update={"object_id": cands[0],
                                                 "id": stable_id("fact", f.subject_id, f.predicate, cands[0])}))
        elif len(cands) > 1:
            warnings.append(f"ambiguous reference '{name}' from {f.subject_id}: {len(cands)} candidates")
        # zero candidates: builtin/external call — dropped from graph (not a known entity)
    return resolved, warnings
