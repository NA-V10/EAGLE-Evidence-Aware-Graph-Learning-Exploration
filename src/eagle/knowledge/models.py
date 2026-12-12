"""Knowledge-layer models: ontology, chunks, evidence, entities, facts and claims.

Key principle: an extracted relationship is a *proposal backed by evidence*, not a truth.
Extractor confidence, evidence quality, verification status, source authority and
temporal validity are tracked as separate dimensions.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from eagle.canonical.models import SourceLocation


class NodeType(StrEnum):
    DOCUMENT = "Document"
    DOCUMENT_VERSION = "DocumentVersion"
    SECTION = "Section"
    CHUNK = "Chunk"
    ENTITY = "Entity"
    CONCEPT = "Concept"
    CLAIM = "Claim"
    EVIDENCE = "Evidence"
    COMMUNITY = "Community"
    REPOSITORY = "Repository"
    CODE_SYMBOL = "CodeSymbol"
    TABLE = "Table"
    ROW = "Row"
    EVENT = "Event"


class EdgeType(StrEnum):
    # structural
    CONTAINS = "CONTAINS"
    PART_OF = "PART_OF"
    MENTIONS = "MENTIONS"
    HAS_EVIDENCE = "HAS_EVIDENCE"
    IN_COMMUNITY = "IN_COMMUNITY"
    DERIVED_FROM = "DERIVED_FROM"
    SUPERSEDES = "SUPERSEDES"
    ALIAS_OF = "ALIAS_OF"
    # semantic (fact edges)
    DEFINES = "DEFINES"
    SUPPORTS = "SUPPORTS"
    CONTRADICTS = "CONTRADICTS"
    REFERENCES = "REFERENCES"
    DEPENDS_ON = "DEPENDS_ON"
    IMPLEMENTS = "IMPLEMENTS"
    AUTHORED_BY = "AUTHORED_BY"
    RELATED_TO = "RELATED_TO"
    OCCURS_DURING = "OCCURS_DURING"
    IMPORTS = "IMPORTS"
    CALLS = "CALLS"
    INHERITS = "INHERITS"
    HAS_ATTRIBUTE = "HAS_ATTRIBUTE"


STRUCTURAL_EDGES = frozenset(
    {
        EdgeType.CONTAINS,
        EdgeType.PART_OF,
        EdgeType.MENTIONS,
        EdgeType.HAS_EVIDENCE,
        EdgeType.IN_COMMUNITY,
        EdgeType.DERIVED_FROM,
        EdgeType.SUPERSEDES,
        EdgeType.ALIAS_OF,
    }
)


class VerificationStatus(StrEnum):
    UNVERIFIED = "unverified"  # extracted, not checked
    SUPPORTED = "supported"  # evidence span checked to contain/entail the fact
    DETERMINISTIC = "deterministic"  # derived from structure (AST import, table cell) — no LLM
    DISPUTED = "disputed"  # conflicting evidence exists
    REJECTED = "rejected"  # verification failed / human rejected
    HUMAN_APPROVED = "human_approved"


class Chunk(BaseModel):
    """Retrieval unit. Structure-aware: never crosses a section/table/code-symbol boundary."""

    id: str
    doc_id: str  # document version id
    source_id: str
    source_version: int
    text: str
    element_ids: list[str]
    section_path: list[str] = Field(default_factory=list)  # heading breadcrumb
    location: SourceLocation
    kind: str = "text"  # text | table_row | code | table
    workspace_id: str = "default"
    acl: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def labelled_text(self) -> str:
        """The text, with column names if it is a table row; ``text`` stays the exact source for citations."""
        return self.metadata.get("labelled") or self.text

    def context_text(self) -> str:
        """Text with breadcrumb prefix — used for indexing."""
        prefix = " > ".join(self.section_path)
        return f"{prefix}\n{self.labelled_text()}" if prefix else self.labelled_text()

    def reading_text(self) -> str:
        """What a model should read: the text with its file and headings, without which "ADR-006" or the project a
        paragraph belongs to is unknown. Documents without headings (plain text) are passed as they are."""
        uri = str(self.metadata.get("uri", ""))
        has_headings = any(h != uri.rsplit("/", 1)[-1] for h in self.section_path)  # plain text is titled by file name
        return f"{uri}: {self.context_text()}" if has_headings else self.labelled_text()


class Evidence(BaseModel):
    """An exact, citable span supporting an entity/fact/claim."""

    id: str
    chunk_id: str
    doc_id: str
    source_id: str
    source_version: int
    quote: str  # exact text from the source
    location: SourceLocation
    quality: float = 1.0  # 0..1: span specificity/explicitness (not truth)
    source_authority: float = 0.5  # 0..1, configurable per source


class Entity(BaseModel):
    id: str
    name: str
    type: str = "Concept"
    aliases: list[str] = Field(default_factory=list)
    description: str = ""
    evidence_ids: list[str] = Field(default_factory=list)
    external_ids: dict[str, str] = Field(default_factory=dict)  # e.g. {"python": "pkg.mod.Class"}
    workspace_id: str = "default"
    attributes: dict[str, Any] = Field(default_factory=dict)


class Fact(BaseModel):
    """A (subject, predicate, object) relationship with full provenance."""

    id: str
    subject_id: str
    predicate: str  # EdgeType value or domain-specific predicate
    object_id: str
    description: str = ""  # natural-language rendering of the fact
    evidence_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    source_versions: dict[str, int] = Field(default_factory=dict)
    extractor: str
    extraction_confidence: float = 0.5
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    observed_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    superseded_by: str | None = None
    workspace_id: str = "default"
    attributes: dict[str, Any] = Field(default_factory=dict)

    @property
    def is_current(self) -> bool:
        return self.superseded_by is None and self.valid_until is None

    @property
    def relation_text(self) -> str:
        """Canonical predicate plus the original wordings, for matching against query terms."""
        names = dict.fromkeys([self.predicate, *self.attributes.get("raw_predicates", [])])
        return " ".join(names).replace("_", " ").lower()


class Claim(BaseModel):
    """A natural-language assertion attributed to a source (may be false)."""

    id: str
    text: str
    subject_id: str | None = None
    attribute: str | None = None  # e.g. "latency_p95"
    value: str | None = None  # normalized value for contradiction detection
    entity_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    source_id: str
    source_version: int = 1
    extractor: str = "unknown"
    extraction_confidence: float = 0.5
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    qualifiers: dict[str, str] = Field(default_factory=dict)  # environment, version, unit, ...
    multi_valued: bool = False  # several values can hold at once ("released X", "released Y"): never a conflict
    workspace_id: str = "default"


class ExtractionResult(BaseModel):
    """Output of an extractor for one chunk (or document)."""

    entities: list[Entity] = Field(default_factory=list)
    facts: list[Fact] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    mentions: list[tuple[str, str]] = Field(default_factory=list)  # (chunk_id, entity_id)
    warnings: list[str] = Field(default_factory=list)
