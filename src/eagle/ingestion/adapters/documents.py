"""Plain text, PDF (pypdf, lightweight) and HTML (stdlib) adapters.

The pypdf adapter is the dependency-light MVP path: it preserves page numbers and paragraph
order but not layout, reading order of multi-column pages, or table structure. The layout-aware
path is Docling (see ``docling_adapter.py``), selected when installed.
"""

from __future__ import annotations

import io
import re
from html.parser import HTMLParser

from eagle.canonical.models import CanonicalDocument, Element, ElementKind, SourceLocation, SourceType
from eagle.ingestion.base import attach_headers, decode_text, new_document

_PARA_SPLIT = re.compile(r"\n\s*\n")


def _paragraphs_with_lines(text: str) -> list[tuple[str, int, int]]:
    """Split on blank lines; return (paragraph, line_start, line_end) 1-based."""
    out: list[tuple[str, int, int]] = []
    pos = 0
    for m in list(_PARA_SPLIT.finditer(text)) + [None]:
        end = m.start() if m else len(text)
        chunk = text[pos:end]
        if chunk.strip():
            lead = len(chunk) - len(chunk.lstrip("\n"))
            start_line = text.count("\n", 0, pos + lead) + 1
            body = chunk.strip()
            out.append((body, start_line, start_line + body.count("\n")))
        if m:
            pos = m.end()
    return out


class TextAdapter:
    name = "eagle.text@1"
    source_type = SourceType.TEXT
    extensions = (".txt", ".rst", ".log")

    def parse(self, data: bytes, uri: str, *, workspace_id: str = "default") -> CanonicalDocument:
        text, warnings = decode_text(data)
        doc, b = new_document(data, uri, self.source_type, self.name, workspace_id=workspace_id)
        doc.warnings.extend(warnings)
        for para, ls, le in _paragraphs_with_lines(text):
            doc.root.children.append(b.make(ElementKind.PARAGRAPH, para,
                                            location=SourceLocation(line_start=ls, line_end=le)))
        return doc


class PypdfAdapter:
    name = "eagle.pypdf@1"
    source_type = SourceType.PDF
    extensions = (".pdf",)

    def parse(self, data: bytes, uri: str, *, workspace_id: str = "default") -> CanonicalDocument:
        from pypdf import PdfReader  # optional dependency (extra: parsers)

        doc, b = new_document(data, uri, self.source_type, self.name, workspace_id=workspace_id)
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            doc.warnings.append("encrypted PDF; content not extracted")
            return doc
        meta_title = (reader.metadata or {}).get("/Title") if reader.metadata else None
        if meta_title:
            doc.metadata.title = str(meta_title)
        for pno, page in enumerate(reader.pages, start=1):
            page_el = b.make(ElementKind.PAGE, title=f"Page {pno}", location=SourceLocation(page=pno))
            try:
                text = page.extract_text() or ""
            except Exception as e:  # malformed page: keep going, but record it
                doc.warnings.append(f"page {pno}: text extraction failed: {type(e).__name__}")
                text = ""
            if not text.strip():
                doc.warnings.append(f"page {pno}: no extractable text (scanned? OCR not enabled)")
            for para, ls, le in _paragraphs_with_lines(text):
                page_el.children.append(b.make(ElementKind.PARAGRAPH, para, location=SourceLocation(
                    page=pno, line_start=ls, line_end=le)))
            doc.root.children.append(page_el)
        return doc


class _HtmlToElements(HTMLParser):
    _SKIP = {"script", "style", "noscript", "template", "svg", "iframe"}
    _BLOCK = {"p": ElementKind.PARAGRAPH, "li": ElementKind.LIST_ITEM, "pre": ElementKind.CODE_BLOCK,
              "blockquote": ElementKind.PARAGRAPH, "dd": ElementKind.PARAGRAPH, "dt": ElementKind.PARAGRAPH}

    def __init__(self, doc: CanonicalDocument, builder) -> None:
        super().__init__(convert_charrefs=True)
        self.doc, self.b = doc, builder
        self.stack: list[tuple[int, Element]] = [(0, doc.root)]
        self.skip_depth = 0
        self.buf: list[str] = []
        self.block: tuple[str, int] | None = None  # (tag, line)
        self.links: list[dict[str, str]] = []
        self.table: Element | None = None
        self.row: Element | None = None
        self.spans = False  # the current table has merged cells
        self.title: str | None = None
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self.skip_depth += 1
            return
        line = self.getpos()[0]
        if tag in self._BLOCK and self.block and self.block[0] in ("td", "th") and self._has_header():
            self.buf.append("\n")  # <td><p>..</p></td>: still the cell's own text
            return
        if tag == "title":
            self._in_title = True
        elif re.fullmatch(r"h[1-6]", tag) or tag in self._BLOCK or tag in ("td", "th"):
            self._flush()
            self.block = (tag, line)
            if tag in ("td", "th") and any(k in ("colspan", "rowspan") and v != "1" for k, v in attrs):
                self.spans = True
        elif tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append({"href": href, "text": ""})
        elif tag == "table":
            self._flush()
            self.table = self.b.make(ElementKind.TABLE, location=SourceLocation(line_start=line))
            self.stack[-1][1].children.append(self.table)
            self.spans = False
        elif tag == "tr" and self.table is not None:
            self.row = self.b.make(ElementKind.ROW, location=SourceLocation(line_start=line))
            self.table.children.append(self.row)
        elif tag in ("br",):
            self.buf.append("\n")

    def handle_endtag(self, tag):
        if tag in self._SKIP:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if tag == "title":
            self._in_title = False
        elif self.block and tag == self.block[0]:
            self._flush()
        elif tag == "tr" and self.row is not None:
            if self.block and self.block[0] in ("td", "th"):  # </td> may be left out in HTML
                self._flush()
            self.row.text = " | ".join(c.text for c in self.row.children)
            self.row = None
        elif tag == "table":
            # merged cells, or a first row that is not all headers (<th>Name</th><td>..</td>), give no reliable
            # column names: such tables stay as they are rather than getting wrong ones
            if self.table is not None and self.table.children and not self.spans and all(
                    c.attributes.get("header") for c in self.table.children[0].children):
                attach_headers(self.table)
            self.table = None

    def _has_header(self) -> bool:
        return (self.block is not None and self.block[0] == "th") or (self.table is not None and any(
            c.attributes.get("header") for r in self.table.children for c in r.children))

    def handle_data(self, data):
        if self.skip_depth:
            return
        if self._in_title:
            self.title = (self.title or "") + data.strip()
            return
        self.buf.append(data)
        if self.links and not self.links[-1]["text"]:
            self.links[-1]["text"] = data.strip()

    def _flush(self):
        text = re.sub(r"[ \t]+", " ", "".join(self.buf)).strip()
        self.buf = []
        if not self.block:
            self.links = []
            return
        tag, line = self.block
        self.block = None
        loc = SourceLocation(line_start=line, line_end=self.getpos()[0])
        attrs = {"links": self.links} if self.links else {}
        self.links = []
        is_cell = tag in ("td", "th") and self.row is not None
        if not text and not (is_cell and (tag == "th" or self._has_header())):  # an empty data cell keeps its column
            return
        if is_cell:
            self.row.children.append(self.b.make(ElementKind.CELL, text, location=loc,
                                                 attributes={"header": tag == "th"}))
        elif tag.startswith("h") and len(tag) == 2:
            level = int(tag[1])
            while self.stack and self.stack[-1][0] >= level:
                self.stack.pop()
            sec = self.b.make(ElementKind.SECTION, title=text, location=loc, attributes={"level": level})
            self.stack[-1][1].children.append(sec)
            self.stack.append((level, sec))
        else:
            self.stack[-1][1].children.append(self.b.make(self._BLOCK.get(tag, ElementKind.PARAGRAPH), text,
                                                          location=loc, attributes=attrs))


class HtmlAdapter:
    """Static HTML only. Scripts are skipped, never executed. Remote resources are never fetched."""

    name = "eagle.html@2"
    source_type = SourceType.HTML
    extensions = (".html", ".htm")

    def parse(self, data: bytes, uri: str, *, workspace_id: str = "default") -> CanonicalDocument:
        text, warnings = decode_text(data)
        doc, b = new_document(data, uri, self.source_type, self.name, workspace_id=workspace_id)
        doc.warnings.extend(warnings)
        p = _HtmlToElements(doc, b)
        p.feed(text)
        p.close()
        p._flush()
        if p.title:
            doc.metadata.title = p.title
            doc.root.title = p.title
        return doc
