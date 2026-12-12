"""Structure-aware chunking.

Rules:
- A chunk never crosses a section, table, page or code-symbol boundary.
- Consecutive prose elements in the same section are packed up to ``max_tokens``.
- Each table data row is its own chunk. Its text is the exact row; the same row with its column names is in
  metadata["labelled"] (see Chunk.labelled_text), so evidence can be cited at row/cell granularity.
- Each function / method is its own chunk; classes contribute a header chunk (signature + docstring);
  modules contribute a docstring+imports chunk.
"""

from __future__ import annotations

from eagle.canonical.models import CanonicalDocument, Element, ElementKind, SourceLocation
from eagle.ids import stable_id
from eagle.knowledge.models import Chunk

_PROSE = {ElementKind.PARAGRAPH, ElementKind.LIST_ITEM, ElementKind.CODE_BLOCK, ElementKind.HEADING}
_CONTAINERS = {ElementKind.DOCUMENT, ElementKind.SECTION, ElementKind.PAGE, ElementKind.SHEET, ElementKind.FILE}


def estimate_tokens(text: str) -> int:
    return int(len(text.split()) * 1.3) + 1


def _merge_locations(locs: list[SourceLocation]) -> SourceLocation:
    first = locs[0]
    ends = [l.line_end or l.line_start for l in locs if (l.line_end or l.line_start) is not None]
    return first.model_copy(update={"line_end": max(ends) if ends else first.line_end})


class StructuralChunker:
    def __init__(self, max_tokens: int = 350) -> None:
        self.max_tokens = max_tokens

    def chunk(self, doc: CanonicalDocument) -> list[Chunk]:
        out: list[Chunk] = []
        self._visit(doc, doc.root, [], out)
        return out

    def _emit(self, doc: CanonicalDocument, out: list[Chunk], els: list[Element], text: str,
              path: list[str], kind: str, extra: dict | None = None) -> None:
        if not text.strip():
            return
        m = doc.metadata
        out.append(Chunk(
            id=stable_id("chk", doc.id, *[e.id for e in els]),
            doc_id=doc.id, source_id=m.source_id, source_version=m.version, text=text,
            element_ids=[e.id for e in els], section_path=list(path),
            location=_merge_locations([e.location for e in els]), kind=kind,
            workspace_id=m.workspace_id, acl=list(m.acl),
            metadata={"title": m.title, "uri": m.uri, "source_type": m.source_type.value, **(extra or {})},
        ))

    def _visit(self, doc: CanonicalDocument, el: Element, path: list[str], out: list[Chunk]) -> None:
        if el.kind in _CONTAINERS:
            here = path + [el.title] if el.title and el.kind != ElementKind.DOCUMENT else path
            if el.kind == ElementKind.DOCUMENT and el.title:
                here = [el.title]
            buf: list[Element] = []
            for child in el.children:
                if child.kind in _PROSE:
                    if buf and estimate_tokens(" ".join(c.text for c in buf + [child])) > self.max_tokens:
                        self._flush_prose(doc, out, buf, here)
                        buf = []
                    buf.append(child)
                else:
                    self._flush_prose(doc, out, buf, here)
                    buf = []
                    self._visit(doc, child, here, out)
            self._flush_prose(doc, out, buf, here)
        elif el.kind == ElementKind.TABLE:
            cols = el.attributes.get("columns")
            for row in el.children:
                if row.attributes.get("is_header") or (cols and row is el.children[0] and not row.attributes.get("values")):
                    continue
                if row.children and not any(c.text.strip() for c in row.children):
                    continue
                self._emit(doc, out, [row], row.text, path + ([el.title] if el.title else []), "table_row",
                           {"values": row.attributes.get("values", {}), "columns": cols or [],
                            **({"labelled": row.attributes["labelled"]} if row.attributes.get("labelled") else {})})
        elif el.kind == ElementKind.MODULE:
            imports = [c for c in el.children if c.kind == ElementKind.IMPORT]
            text = "\n".join(filter(None, [f"module {el.title}", el.text, *[i.text for i in imports]]))
            self._emit(doc, out, [el, *imports], text, path + [el.title or ""], "code",
                       {"symbol": el.title, "symbol_kind": "module"})
            for c in el.children:
                if c.kind != ElementKind.IMPORT:
                    self._visit(doc, c, path + [el.title or ""], out)
        elif el.kind == ElementKind.CLASS:
            methods = [c for c in el.children if c.kind == ElementKind.FUNCTION]
            header = f"class {el.attributes.get('qualname')}({', '.join(el.attributes.get('bases', []))})"
            body = el.text if not methods else "\n".join(
                filter(None, [header, el.attributes.get("docstring", ""),
                              "methods: " + ", ".join(m.title or "" for m in methods)]))
            self._emit(doc, out, [el], body, path + [el.title or ""], "code",
                       {"symbol": el.attributes.get("qualname"), "symbol_kind": "class"})
            for m in el.children:
                self._visit(doc, m, path + [el.title or ""], out)
        elif el.kind == ElementKind.FUNCTION:
            self._emit(doc, out, [el], el.text, path, "code",
                       {"symbol": el.attributes.get("qualname"), "symbol_kind": "function"})
        elif el.kind in _PROSE:
            self._flush_prose(doc, out, [el], path)

    def _flush_prose(self, doc, out, buf: list[Element], path: list[str]) -> None:
        if buf:
            self._emit(doc, out, buf, "\n\n".join(e.text for e in buf), path,
                       "code" if all(e.kind == ElementKind.CODE_BLOCK for e in buf) else "text")
