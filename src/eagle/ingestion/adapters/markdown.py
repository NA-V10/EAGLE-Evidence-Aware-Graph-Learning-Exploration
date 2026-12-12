"""Markdown adapter: headings -> nested sections; paragraphs, list items, fenced code, tables, links.

Uses markdown-it-py's token ``map`` (0-based [start, end) line ranges) for exact line citations.
"""

from __future__ import annotations

from markdown_it import MarkdownIt

from eagle.canonical.models import CanonicalDocument, Element, ElementKind, SourceLocation, SourceType
from eagle.ingestion.base import decode_text, new_document


def _loc(tok_map: list[int] | None) -> SourceLocation:
    if not tok_map:
        return SourceLocation()
    return SourceLocation(line_start=tok_map[0] + 1, line_end=max(tok_map[0] + 1, tok_map[1]))


def _links(inline_tok) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    children = inline_tok.children or []
    for i, ch in enumerate(children):
        if ch.type == "link_open":
            href = ch.attrGet("href") or ""
            text = children[i + 1].content if i + 1 < len(children) and children[i + 1].type == "text" else ""
            out.append({"href": str(href), "text": text})
    return out


class MarkdownAdapter:
    name = "eagle.markdown@1"
    source_type = SourceType.MARKDOWN
    extensions = (".md", ".markdown")

    def __init__(self) -> None:
        self._md = MarkdownIt("commonmark").enable("table")

    def parse(self, data: bytes, uri: str, *, workspace_id: str = "default") -> CanonicalDocument:
        text, warnings = decode_text(data)
        doc, b = new_document(data, uri, self.source_type, self.name, workspace_id=workspace_id)
        doc.warnings.extend(warnings)
        tokens = self._md.parse(text)

        # stack of (level, element); level 0 = document root
        stack: list[tuple[int, Element]] = [(0, doc.root)]
        first_h1: str | None = None
        list_depth = 0
        table: Element | None = None
        row: Element | None = None
        cell_is_header = False
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            t = tok.type
            if t == "heading_open":
                level = int(tok.tag[1])
                inline = tokens[i + 1]
                title = inline.content.strip()
                first_h1 = first_h1 or (title if level == 1 else None)
                while stack and stack[-1][0] >= level:
                    stack.pop()
                section = b.make(ElementKind.SECTION, title=title, location=_loc(tok.map),
                                 attributes={"level": level})
                stack[-1][1].children.append(section)
                stack.append((level, section))
                i += 3
                continue
            parent = stack[-1][1]
            if t in ("bullet_list_open", "ordered_list_open"):
                list_depth += 1
            elif t in ("bullet_list_close", "ordered_list_close"):
                list_depth -= 1
            elif t == "paragraph_open":
                inline = tokens[i + 1]
                kind = ElementKind.LIST_ITEM if list_depth > 0 else ElementKind.PARAGRAPH
                attrs = {"links": links} if (links := _links(inline)) else {}
                parent.children.append(b.make(kind, inline.content, location=_loc(tok.map), attributes=attrs))
                i += 3
                continue
            elif t in ("fence", "code_block"):
                lang = (tok.info or "").strip().split(" ")[0] or None
                parent.children.append(b.make(ElementKind.CODE_BLOCK, tok.content, location=_loc(tok.map),
                                              attributes={"language": lang} if lang else {}))
            elif t == "table_open":
                table = b.make(ElementKind.TABLE, location=_loc(tok.map))
                parent.children.append(table)
            elif t == "table_close":
                table = None
            elif t == "tr_open" and table is not None:
                row = b.make(ElementKind.ROW, location=_loc(tok.map),
                             attributes={"row_index": len(table.children)})
                table.children.append(row)
            elif t in ("th_open", "td_open"):
                cell_is_header = t == "th_open"
            elif t == "inline" and row is not None and table is not None:
                cell = b.make(ElementKind.CELL, tok.content.strip(), location=row.location,
                              attributes={"header": cell_is_header, "col": len(row.children)})
                row.children.append(cell)
            elif t == "tr_close":
                if row is not None:
                    row.text = " | ".join(c.text for c in row.children)
                row = None
            i += 1

        self._attach_headers(doc.root)
        if first_h1:
            doc.metadata.title = first_h1
            doc.root.title = first_h1
        return doc

    @staticmethod
    def _attach_headers(root: Element) -> None:
        """Give each data row a header map so a row is self-describing when chunked alone."""
        for el, _ in root.walk():
            if el.kind != ElementKind.TABLE or not el.children:
                continue
            header = [c.text for c in el.children[0].children if c.attributes.get("header")]
            if not header:
                continue
            el.attributes["columns"] = header
            for r in el.children[1:]:
                r.attributes["values"] = {h: c.text for h, c in zip(header, r.children)}
