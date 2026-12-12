"""Canonical Document Representation (CDR).

Every parser/adapter maps its native output into this model. Nothing downstream
(chunking, extraction, graph construction, retrieval) depends on a specific parser.

Design rules:
- Structure is preserved as a tree of ``Element`` objects (never flattened to plain text).
- Every element carries a ``SourceLocation`` precise enough to cite: page / line range /
  sheet+cell range / code span / char span, whichever the format supports.
- IDs are deterministic (derived from document id + structural path) so re-ingesting
  identical content yields identical IDs (idempotency).
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Iterator

from pydantic import BaseModel, Field

from eagle.ids import stable_id


class SourceType(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    XLSX = "xlsx"
    CSV = "csv"
    MARKDOWN = "markdown"
    TEXT = "text"
    HTML = "html"
    CODE = "code"
    JSON = "json"
    PPTX = "pptx"
    REPOSITORY = "repository"


class ElementKind(StrEnum):
    DOCUMENT = "document"
    SECTION = "section"
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    TABLE = "table"
    ROW = "row"
    CELL = "cell"
    SHEET = "sheet"
    PAGE = "page"
    CODE_BLOCK = "code_block"
    MODULE = "module"
    CLASS = "class"
    FUNCTION = "function"
    IMPORT = "import"
    LINK = "link"
    FILE = "file"


class SourceLocation(BaseModel):
    """Where content came from. All fields optional; adapters fill what they can."""

    uri: str | None = None
    page: int | None = None  # 1-based
    line_start: int | None = None  # 1-based, inclusive
    line_end: int | None = None
    char_start: int | None = None
    char_end: int | None = None
    sheet: str | None = None
    cell_range: str | None = None  # e.g. "A1:D1"
    row_index: int | None = None  # 1-based spreadsheet/CSV row
    bbox: tuple[float, float, float, float] | None = None
    path: str | None = None  # file path inside a repository
    symbol: str | None = None  # qualified code symbol
    commit: str | None = None

    def cite(self) -> str:
        """Human-readable citation fragment."""
        parts: list[str] = []
        if self.path:
            parts.append(self.path)
        if self.page is not None:
            parts.append(f"p.{self.page}")
        if self.sheet:
            parts.append(f"sheet '{self.sheet}'")
        if self.cell_range:
            parts.append(self.cell_range)
        elif self.row_index is not None:
            parts.append(f"row {self.row_index}")
        if self.line_start is not None:
            end = self.line_end if self.line_end is not None else self.line_start
            parts.append(f"L{self.line_start}-{end}" if end != self.line_start else f"L{self.line_start}")
        if self.symbol:
            parts.append(self.symbol)
        if self.commit:
            parts.append(f"@{self.commit[:10]}")
        return ", ".join(parts) if parts else (self.uri or "unknown")


class Element(BaseModel):
    """A structural node of a document."""

    id: str
    kind: ElementKind
    text: str = ""
    title: str | None = None  # heading text, sheet name, symbol name
    location: SourceLocation = Field(default_factory=SourceLocation)
    attributes: dict[str, Any] = Field(default_factory=dict)
    children: list[Element] = Field(default_factory=list)

    def walk(self, depth: int = 0) -> Iterator[tuple[Element, int]]:
        yield self, depth
        for child in self.children:
            yield from child.walk(depth + 1)


class DocumentMetadata(BaseModel):
    source_id: str  # stable logical identity (e.g. normalized URI)
    uri: str
    source_type: SourceType
    content_hash: str  # sha256 of raw bytes
    version: int = 1
    title: str | None = None
    mime_type: str | None = None
    size_bytes: int | None = None
    parser: str  # e.g. "eagle.markdown@1", "docling@2.x"
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    workspace_id: str = "default"
    acl: list[str] = Field(default_factory=list)  # principals allowed to read; empty = workspace-wide
    extra: dict[str, Any] = Field(default_factory=dict)


class CanonicalDocument(BaseModel):
    id: str  # document *version* id: stable_id(source_id, content_hash)
    metadata: DocumentMetadata
    root: Element
    warnings: list[str] = Field(default_factory=list)  # parsing issues — never silently dropped

    def elements(self) -> Iterator[tuple[Element, int]]:
        yield from self.root.walk()

    def find(self, kind: ElementKind) -> list[Element]:
        return [e for e, _ in self.elements() if e.kind == kind]


class ElementBuilder:
    """Helper that assigns deterministic ids based on structural position."""

    def __init__(self, doc_id: str, uri: str) -> None:
        self.doc_id = doc_id
        self.uri = uri
        self._counter = 0

    def make(
        self,
        kind: ElementKind,
        text: str = "",
        *,
        title: str | None = None,
        location: SourceLocation | None = None,
        attributes: dict[str, Any] | None = None,
    ) -> Element:
        self._counter += 1
        loc = location or SourceLocation()
        if loc.uri is None:
            loc = loc.model_copy(update={"uri": self.uri})
        return Element(
            id=stable_id("el", self.doc_id, str(self._counter), kind.value),
            kind=kind,
            text=text,
            title=title,
            location=loc,
            attributes=attributes or {},
        )
