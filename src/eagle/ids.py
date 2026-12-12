"""Deterministic identifiers. Same inputs -> same id, which makes ingestion idempotent."""

from __future__ import annotations

import hashlib
import re
import unicodedata


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stable_id(prefix: str, *parts: str, length: int = 20) -> str:
    h = hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:length]
    return f"{prefix}_{h}"


_WS = re.compile(r"\s+")
_NON_WORD = re.compile(r"[^\w\s\-\.]")


def normalize_name(name: str) -> str:
    """Normalization used for exact/alias entity matching (NOT for display)."""
    s = unicodedata.normalize("NFKC", name).casefold().strip()
    s = _NON_WORD.sub(" ", s)
    return _WS.sub(" ", s).strip()
