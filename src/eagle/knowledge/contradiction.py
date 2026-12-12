"""Contradiction detection over claims.

Claims are grouped by (canonical subject, normalized attribute). Within a group, value
disagreements are classified rather than resolved:

- ``superseded``   : same source, different versions -> historical change, not a contradiction.
- ``qualified``    : claims carry different qualifiers (environment, version, unit, ...) -> both may hold.
- ``conflict``     : otherwise -> exposed to the user as an unresolved contradiction.

No source is silently preferred. Source authority is reported, not used to drop claims.
"""

from __future__ import annotations

import re
from itertools import combinations

from pydantic import BaseModel

from eagle.ids import stable_id
from eagle.knowledge.models import Claim

_NUM = re.compile(r"^\s*([-+]?\d[\d,]*\.?\d*)\s*([a-zA-Z%/]*)\s*$")
_UNIT = {"ms": ("s", 1e-3), "s": ("s", 1.0), "sec": ("s", 1.0), "seconds": ("s", 1.0), "us": ("s", 1e-6),
         "kb": ("b", 1e3), "mb": ("b", 1e6), "gb": ("b", 1e9), "b": ("b", 1.0), "%": ("%", 1.0)}


def normalize_value(v: str) -> tuple[str, float | str]:
    """Return (unit_class, value). Numbers are unit-normalized; text is case/space-normalized."""
    m = _NUM.match(v)
    if m:
        num = float(m.group(1).replace(",", ""))
        unit = m.group(2).lower()
        if unit in _UNIT:
            cls, f = _UNIT[unit]
            return cls, num * f
        return unit, num
    return "text", re.sub(r"\s+", " ", v.strip().casefold()).rstrip(".")


def values_agree(a: str, b: str, rel_tol: float = 1e-6) -> bool:
    ua, va = normalize_value(a)
    ub, vb = normalize_value(b)
    if isinstance(va, float) and isinstance(vb, float):
        if ua != ub and ua and ub:
            return False
        return abs(va - vb) <= rel_tol * max(abs(va), abs(vb), 1.0)
    return va == vb


class Contradiction(BaseModel):
    id: str
    subject_id: str
    attribute: str
    claim_ids: tuple[str, str]
    values: tuple[str, str]
    source_ids: tuple[str, str]
    kind: str  # conflict | qualified | superseded
    explanation: str


def detect_contradictions(claims: list[Claim], canonical=lambda x: x) -> list[Contradiction]:
    groups: dict[tuple[str, str], list[Claim]] = {}
    for c in claims:
        if c.subject_id and c.attribute and c.value is not None and c.valid_until is None:
            groups.setdefault((canonical(c.subject_id), c.attribute), []).append(c)
    out: list[Contradiction] = []
    for (subj, attr), cs in sorted(groups.items()):
        for a, b in combinations(sorted(cs, key=lambda c: c.id), 2):
            if values_agree(a.value or "", b.value or ""):
                continue
            if a.source_id == b.source_id and a.source_version != b.source_version:
                kind, why = "superseded", f"value changed between versions {a.source_version} and {b.source_version}"
            elif a.qualifiers != b.qualifiers:
                kind, why = "qualified", f"different qualifiers {a.qualifiers} vs {b.qualifiers}"
            else:
                kind, why = "conflict", f"'{a.value}' vs '{b.value}' with no distinguishing qualifiers"
            out.append(Contradiction(
                id=stable_id("contra", a.id, b.id), subject_id=subj, attribute=attr, claim_ids=(a.id, b.id),
                values=(a.value or "", b.value or ""), source_ids=(a.source_id, b.source_id), kind=kind,
                explanation=why))
    return out
