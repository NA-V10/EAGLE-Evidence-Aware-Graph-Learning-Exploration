"""Adapter protocol and registry.

An adapter turns raw bytes (+ a URI) into a ``CanonicalDocument``. Adapters must:
- never execute content (no macros, no code evaluation),
- preserve structure and source locations,
- report recoverable problems in ``CanonicalDocument.warnings`` rather than dropping data silently.
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Protocol

from eagle.canonical.models import (
    CanonicalDocument,
    DocumentMetadata,
    ElementBuilder,
    ElementKind,
    SourceType,
)
from eagle.ids import sha256_bytes, stable_id


class Adapter(Protocol):
    name: str
    source_type: SourceType
    extensions: tuple[str, ...]

    def parse(self, data: bytes, uri: str, *, workspace_id: str = "default") -> CanonicalDocument: ...


class AdapterRegistry:
    def __init__(self) -> None:
        self._by_ext: dict[str, Adapter] = {}

    def register(self, adapter: Adapter) -> None:
        for ext in adapter.extensions:
            self._by_ext[ext.lower()] = adapter

    def for_uri(self, uri: str) -> Adapter | None:
        suffix = PurePosixPath(uri.replace("\\", "/")).suffix.lower()
        return self._by_ext.get(suffix)

    @property
    def extensions(self) -> list[str]:
        return sorted(self._by_ext)


def new_document(
    data: bytes,
    uri: str,
    source_type: SourceType,
    parser: str,
    *,
    title: str | None = None,
    workspace_id: str = "default",
    source_id: str | None = None,
) -> tuple[CanonicalDocument, ElementBuilder]:
    """Create an empty canonical document with deterministic ids and its element builder."""
    content_hash = sha256_bytes(data)
    sid = source_id or stable_id("src", workspace_id, uri)
    doc_id = stable_id("doc", sid, content_hash)
    builder = ElementBuilder(doc_id, uri)
    root = builder.make(ElementKind.DOCUMENT, title=title or PurePosixPath(uri.replace("\\", "/")).name)
    meta = DocumentMetadata(
        source_id=sid,
        uri=uri,
        source_type=source_type,
        content_hash=content_hash,
        title=root.title,
        size_bytes=len(data),
        parser=parser,
        workspace_id=workspace_id,
    )
    return CanonicalDocument(id=doc_id, metadata=meta, root=root), builder


def decode_text(data: bytes) -> tuple[str, list[str]]:
    """Decode bytes as UTF-8 (with BOM handling); fall back to latin-1 with a warning."""
    warnings: list[str] = []
    try:
        return data.decode("utf-8-sig"), warnings
    except UnicodeDecodeError:
        warnings.append("content is not valid UTF-8; decoded as latin-1")
        return data.decode("latin-1"), warnings
