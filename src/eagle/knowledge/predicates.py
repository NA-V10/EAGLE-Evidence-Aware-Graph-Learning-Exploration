"""Deterministic normalization of LLM-extracted relations (no model calls, so cached extractions are reusable).

Free-text predicates fragment the graph: DIRECTED(person, film) and DIRECTED_BY(film, person) are one relation.
Policy, conservative by design:
- only an explicit table plus one regular rule (single passive participle + _BY) rewrite a predicate;
- look-alikes with a different meaning stay separate (DIRECTOR_OF a museum is not DIRECTED a film);
- the original wording is always kept (``Fact.attributes["raw_predicates"]``) because the canonical form can
  lose detail a question asks about (DAUGHTER_OF -> PARENT_OF loses gender).
"""

from __future__ import annotations

import re

# predicate -> (canonical, swap subject/object)
_TABLE: dict[str, tuple[str, bool]] = {
    # kinship: PARENT_OF(parent, child)
    "FATHER_OF": ("PARENT_OF", False), "MOTHER_OF": ("PARENT_OF", False),
    "SON_OF": ("PARENT_OF", True), "DAUGHTER_OF": ("PARENT_OF", True), "CHILD_OF": ("PARENT_OF", True),
    "BROTHER_OF": ("SIBLING_OF", False), "SISTER_OF": ("SIBLING_OF", False),
    "WIFE_OF": ("SPOUSE_OF", False), "HUSBAND_OF": ("SPOUSE_OF", False),
    "MARRIED": ("SPOUSE_OF", False), "MARRIED_TO": ("SPOUSE_OF", False),
    # irregular passives
    "WRITTEN_BY": ("WROTE", True), "AUTHORED_BY": ("WROTE", True), "AUTHORED": ("WROTE", False),
    "MUSIC_COMPOSED_BY": ("COMPOSED", True), "SUNG_BY": ("SANG", True),
    # tense / wording variants
    "DIRECTS": ("DIRECTED", False), "PLAYS_FOR": ("PLAYED_FOR", False), "APPEARS_IN": ("APPEARED_IN", False),
    "STARRED_IN": ("STARS", True), "KNOWN_AS": ("ALSO_KNOWN_AS", False), "FOUNDER_OF": ("FOUNDED", False),
}
SYMMETRIC = frozenset({"SPOUSE_OF", "SIBLING_OF"})
_PASSIVE = re.compile(r"^((?:CO_)?[A-Z]+ED)_BY$")  # DIRECTED_BY, CO_PRODUCED_BY; not SETS_DESIGNED_BY


def clean_predicate(p: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^A-Z0-9]", "_", p.strip().upper())).strip("_") or "RELATED_TO"


def normalize_predicate(p: str) -> tuple[str, bool]:
    """Return (canonical predicate, whether subject and object must be swapped)."""
    p = clean_predicate(p)
    if p in _TABLE:
        return _TABLE[p]
    m = _PASSIVE.match(p)
    return (m.group(1), True) if m else (p, False)


_MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|"
          r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_DATE = re.compile(rf"^(?:\d{{1,2}}\s+{_MONTH}\.?,?\s+\d{{3,4}}|{_MONTH}\.?\s+(?:\d{{1,2}},?\s+)?\d{{3,4}}|"
                   r"\d[\d,.]*\s*%?|\d{3,4}\s*[-–]\s*\d{2,4})$", re.I)
_QUANTITY = re.compile(r"^(?:\d[\d,.]*|up to|about|over|many|several|some|other|various|two|three|four|five|six|"
                       r"seven|eight|nine|ten)\s+[a-z]")
_DESCRIPTION = re.compile(r"^(?:[Aa]n?|[Tt]he|his|her|their|its)\s+[a-z]")


def is_literal(name: str) -> bool:
    """True for values and descriptions that are not entities: dates, numbers, quantities ('46 films') and
    determiner + common-noun phrases ('a working-class family'). Anything doubtful counts as an entity:
    'The Beatles', 'yoga', '1996 Olympic Games' and '16th district' all do."""
    n = name.strip()
    if _DATE.match(n) or _QUANTITY.match(n):
        return True
    # 'the lighthouse keeper' is a description; 'the novel Dracula' names something
    return bool(_DESCRIPTION.match(n)) and not any(ch.isupper() for w in n.split()[1:] for ch in w)
