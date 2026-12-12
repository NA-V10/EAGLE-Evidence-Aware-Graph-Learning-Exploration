"""Contradiction detection over claims.

Claims are grouped by (canonical subject, normalized attribute). Within a group, value
disagreements are classified rather than resolved:

- ``superseded``   : same source, different versions -> historical change, not a contradiction.
- ``qualified``    : claims carry different qualifiers (environment, version, unit, ...) -> both may hold.
- ``multi_valued`` : the attribute can hold several values at once (titles, occupations) -> both may hold.
- ``namesake``     : birth/death/release years far apart across sources -> probably two different things that
                     share a name and were merged; reported so the merge can be reviewed, not as a disagreement.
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


_MULTI = frozenset({"title", "titles", "occupation", "occupations", "profession", "position", "role", "genre",
                    "language", "nationality", "award", "instrument"})
_IDENTITY = re.compile(r"\b(birth|born|death|died|release|released|lifespan)\b")
_YEAR = re.compile(r"\b(1\d{3}|20\d{2})\b")
NAMESAKE_YEARS = 10  # genuine disagreements about a date are usually close; namesakes are usually not


def _is_namesake(attr: str, a: str, b: str) -> bool:
    ya, yb = _YEAR.search(a), _YEAR.search(b)
    return bool(_IDENTITY.search(attr) and ya and yb and abs(int(ya[0]) - int(yb[0])) >= NAMESAKE_YEARS)


class Contradiction(BaseModel):
    id: str
    subject_id: str
    attribute: str
    claim_ids: tuple[str, str]
    values: tuple[str, str]
    source_ids: tuple[str, str]
    kind: str  # conflict | qualified | superseded | multi_valued | namesake
    explanation: str


def detect_contradictions(claims: list[Claim], canonical=lambda x: x) -> list[Contradiction]:
    groups: dict[tuple[str, str], list[Claim]] = {}
    for c in claims:
        if c.subject_id and c.attribute and c.value is not None and c.valid_until is None \
                and not c.multi_valued:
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
            elif attr.split()[-1] in _MULTI:
                kind, why = "multi_valued", f"'{attr}' can hold several values at once"
            elif a.source_id != b.source_id and _is_namesake(attr, a.value or "", b.value or ""):
                kind, why = "namesake", (f"'{a.value}' vs '{b.value}': probably two different entities that share "
                                         "a name and were merged")
            else:
                kind, why = "conflict", f"'{a.value}' vs '{b.value}' with no distinguishing qualifiers"
            out.append(Contradiction(
                id=stable_id("contra", a.id, b.id), subject_id=subj, attribute=attr, claim_ids=(a.id, b.id),
                values=(a.value or "", b.value or ""), source_ids=(a.source_id, b.source_id), kind=kind,
                explanation=why))
    return out
