"""Stage 1 — Query understanding.

Produces a ``QueryPlan`` whose ``requirements`` are explicit, checkable evidence obligations.
The Evidence Completeness Engine later evaluates each requirement against retrieved evidence,
so 'is the context sufficient?' becomes a structured check, not an LLM opinion.

``RuleBasedPlanner`` is deterministic (testable, zero cost). ``LLMPlanner`` can refine the plan
(sub-questions, relation types) but its output is schema-validated and merged, never trusted blindly.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Callable

from pydantic import BaseModel, Field

from eagle.ids import normalize_name, stable_id
from eagle.retrieval.indexes import tokenize


class Intent(StrEnum):
    LOOKUP = "lookup"
    MULTI_HOP = "multi_hop"
    COMPARISON = "comparison"
    CAUSAL = "causal"
    TEMPORAL = "temporal"
    GLOBAL = "global"


class ReqKind(StrEnum):
    ENTITY = "entity"  # evidence about an entity must be present
    RELATION = "relation"  # an evidenced connection between two entities
    ATTRIBUTE = "attribute"  # a value of an attribute of an entity
    TOPIC = "topic"  # fallback: passage(s) covering the query terms


class Requirement(BaseModel):
    id: str
    kind: ReqKind
    description: str
    entities: list[str] = Field(default_factory=list)  # surface forms from the query
    attribute: str | None = None
    terms: list[str] = Field(default_factory=list)
    weight: float = 1.0
    min_sources: int = 1
    follow: bool = False  # the question also asks about the entity at the other end of this relation


class QueryPlan(BaseModel):
    query: str
    intent: Intent
    entities: list[str]
    relation_terms: list[str] = Field(default_factory=list)
    temporal: dict[str, str] = Field(default_factory=dict)
    comparison_dimensions: list[str] = Field(default_factory=list)
    answer_type: str = "text"
    complexity: str = "simple"  # simple | multi_step
    requirements: list[Requirement] = Field(default_factory=list)
    planner: str = "rules@2"


# an apostrophe only opens/closes a quotation at a word boundary ("Wallop's" and "God'S" are not quotes)
_QUOTED = re.compile(r"[\"`“‘]([^\"`“”‘’]{2,80})[\"`”’]|(?<!\w)'([^']{2,80})'(?!\w)")
_UP = "A-ZÀ-ÖØ-ÞĀĂĄĆČĎĐĒĘĚĞĢĪĮİĶĹĽŁŃŅŇŌŐŒŘŚŞŠŢŤŪŮŰŲŹŻŽ"
# word characters, inner dots/hyphens and apostrophes (O'Brien), but not the possessive 's
_WORD = rf"[{_UP}](?:\w|[.\-]+(?=\w)|['’](?!s\b)(?=\w))+"
_HONORIFIC = r"(?:Prince(?:ss)?|King|Queen|Emperor|Empress|Duke|Duchess|Count(?:ess)?|Earl|Baron(?:ess)?|Lord|Lady|Sultan|Margrave|\d+(?:st|nd|rd|th)\s+[A-Z])"
_NEXT = (rf"(?:\s+(?:(?:of|the|for|de|von|van|del|della)\s+)*(?:{_WORD}|[{_UP}]\.?(?!\w)|\d+(?:th|st|nd|rd)?(?![\w.]))"
         rf"|:\s+(?=[{_UP}])(?:{_WORD}|[{_UP}]\b)|,\s+(?=(?i:{_HONORIFIC}))[\w\-]+)")
_CAPSEQ = re.compile(rf"(?<!\w)((?:{_WORD}|[{_UP}](?=\s+[{_UP}]))(?:{_NEXT})*)")
# "(2017 Film)", "(Song)", "(1620–1659)" tell namesakes apart; they are not entities themselves
_DISAMBIG = re.compile(r"\s*\((?:[^()]*\b(?:film|movie|song|album|novel|book|play|series|band|singer|actor|actress|"
                       r"director|politician|criminal|footballer|musician|writer)\b[^()]*|[^()]*\d{4}[^()]*)\)", re.I)
# "which film came out first, A or B?" / "who was born first out of A and B?"
_ALTERNATIVES = re.compile(r"^(?:[Ww]hich|[Ww]ho|[Ww]hat)\b[^,?]*?\b[a-z]+(?:,\s+|\s+(?:out of|between)\s+)(?P<tail>.+?)\s*\?*$")
_CONTRAST = re.compile(r"\b(first|earlier|earliest|later|latest|last|older|younger|longer|shorter|larger|smaller|"
                       r"more|less|same|both)\b", re.I)
_IDENT = re.compile(r"\b([A-Za-z]+(?:[A-Z][a-z0-9]+)+|[a-z]+(?:_[a-z0-9]+)+)\b")  # CamelCase / snake_case
_YEAR = re.compile(r"\b(1[89]\d{2}|20\d{2})\b")
_LEADING_STOP = {"What", "Which", "Who", "Whom", "How", "Why", "When", "Where", "Does", "Do", "Did", "Is", "Are",
                 "Was", "Were", "The", "A", "An", "In", "Of", "Compare", "List", "Explain", "Describe", "Can",
                 "Should", "Give", "Show", "Tell", "Summarize", "And", "Or", "Between", "Both"}
_ATTR = re.compile(r"\bwhat (?:is|was|are|were) the ([\w\s\-]{2,40}?) of ([\w\s\-\.`]+?)\??$", re.I)
_COMPARE = re.compile(r"\b(compare|comparison|versus|vs\.?|difference between|differ|better than|worse than)\b", re.I)
_CAUSAL = re.compile(r"\b(why|cause[sd]?|because|reason|lead[s]? to|result(?:s|ed)? in|impact)\b", re.I)
_TEMPORAL = re.compile(r"\b(when|before|after|during|since|until|history|historical|changed|version|previously|latest)\b", re.I)
_GLOBAL = re.compile(r"\b(overall|main themes?|summari[sz]e|overview|across all|in general|key topics)\b", re.I)
_RELATION_WORDS = re.compile(r"\b(depends? on|uses?|calls?|implements?|imports?|connects?|relat(?:es|ed|ionship)|"
                             r"stores?|owns?|maintains?|inherits?|part of|replaces?|supersedes?)\b", re.I)

# Roles link the named entity to ANOTHER entity (one hop); properties describe the entity itself.
# surface form -> wordings under which the relation appears in facts and in text
_ROLES: dict[str, list[str]] = {
    "director": ["director", "directed"], "performer": ["performer", "performed", "recorded", "singer", "sung"],
    "singer": ["singer", "performed", "recorded", "sung"], "composer": ["composer", "composed"],
    "author": ["author", "wrote", "written"], "writer": ["writer", "wrote", "written"],
    "screenwriter": ["screenwriter", "wrote", "written"], "producer": ["producer", "produced"],
    "founder": ["founder", "founded"], "creator": ["creator", "created"], "inventor": ["inventor", "invented"],
    "editor": ["editor", "edited"], "publisher": ["publisher", "published"], "owner": ["owner", "owned"],
    "father": ["father", "parent", "son", "daughter"], "mother": ["mother", "parent", "son", "daughter"],
    "parent": ["parent", "father", "mother", "son", "daughter"],
    "child": ["child", "children", "son", "daughter", "parent"], "son": ["son", "parent"],
    "daughter": ["daughter", "parent"], "husband": ["husband", "spouse", "married", "wife"],
    "wife": ["wife", "spouse", "married", "husband"], "spouse": ["spouse", "married", "wife", "husband"],
    "sibling": ["sibling", "brother", "sister"], "brother": ["brother", "sibling"], "sister": ["sister", "sibling"],
    # two hops: the direct relation if stated, otherwise the first hop towards it
    "grandfather": ["grandfather", "father", "parent", "son", "daughter"],
    "grandmother": ["grandmother", "mother", "parent", "son", "daughter"],
    "father-in-law": ["father-in-law", "spouse", "married", "wife", "husband"],
    "mother-in-law": ["mother-in-law", "spouse", "married", "wife", "husband"],
}
_PROPERTIES: list[tuple[re.Pattern, list[str]]] = [
    (re.compile(r"\b(?:born|birth|birthplace|birthday|older|younger|oldest|youngest)\b", re.I), ["born", "birth"]),
    (re.compile(r"\b(?:die[ds]?|death|deceased)\b", re.I), ["died", "death"]),
    (re.compile(r"\blived? (?:longer|shorter)\b", re.I), ["born", "died"]),
    (re.compile(r"\b(?:country|nationality|nation)\b", re.I), ["country", "nationality"]),
    (re.compile(r"\b(?:released?|came out|come out)\b", re.I), ["released", "release"]),
    (re.compile(r"\b(?:founded|established|formed)\b", re.I), ["founded", "established", "formed"]),
    (re.compile(r"\b(?:located|location)\b", re.I), ["located", "location"]),
    (re.compile(r"\b(?:award|awards|prize)\b", re.I), ["award", "won", "prize"]),
    (re.compile(r"\b(?:stud(?:y|ied)|educated|graduated?)\b", re.I), ["studied", "educated", "graduated"]),
]
_TWO_HOP_ROLES = {"grandfather", "grandmother", "father-in-law", "mother-in-law"}
_WHO_IS = re.compile(r"^\s*who(?:\s+(?:is|was|are|were)|'s)\b", re.I)
_ROLE_RE = re.compile(r"\b(" + "|".join(sorted(map(re.escape, _ROLES), key=len, reverse=True)) + r")s?\b(?!-)", re.I)


_QUESTION_WORDS = {
    "film", "films", "movie", "movies", "song", "songs", "album", "book", "novel", "person", "people", "place", "date",
    "year", "time", "name", "first", "last", "same", "both", "earlier", "later", "does", "did", "is", "are", "was",
    "were", "has", "have", "who", "what", "which", "where", "when", "why", "how", "the", "a", "an", "of", "and", "or",
    "in", "from", "to", "by", "for", "with"}


def is_question_wording(surface: str) -> bool:
    """A corpus can contain entities named "Film" or "Place of birth"; in "the place of birth of the director of
    film X" those words are the question, not entities. Capitalized mid-question uses are left alone."""
    if surface != surface.lower():
        toks = surface.split()
        return all(t.lower() in _QUESTION_WORDS for t in toks) and any(t.islower() for t in toks)
    return all(t in _QUESTION_WORDS or _ROLE_RE.fullmatch(t) or any(p.fullmatch(t) for p, _ in _PROPERTIES)
               for t in surface.split())


def _mask(query: str, entities: list[str]) -> str:
    """Blank out entity names (same length), so words inside titles ("When The Stars Go Blue") are not read
    as question words."""
    for e in sorted(entities, key=len, reverse=True):
        query = re.sub(re.escape(e), lambda m: "\x00" * len(m[0]), query)
    return query


def role_of(query: str, masked: str, entity: str) -> str | None:
    """The role adjacent to ``entity``: 'X's father' -> father; 'the father of the director of film X' -> director."""
    i = query.find(entity)
    roles = [(m.start(), m.group(1).lower()) for m in _ROLE_RE.finditer(masked)]
    if i < 0 or not roles:
        return roles[-1][1] if roles else None
    end = i + len(entity)
    if re.match(r"(?:\s*\([^()]*\))?['’]s?\b", query[end:]):
        after = [r for pos, r in roles if pos >= end]
        if after:
            return after[0]
    before = [r for pos, r in roles if pos < i]
    return (before or [roles[0][1]])[-1]


def _alternatives(query: str) -> list[str]:
    """Options of a choice question. Split structurally, so commas, digits and 'And' inside titles survive."""
    m = _ALTERNATIVES.match(query.strip())
    if not m:
        return []
    parts = re.split(r",?\s+or\s+", m["tail"]) if re.search(r"\sor\s", m["tail"]) else re.split(r"\s+and\s+", m["tail"])
    parts = [x.strip(" ,;") for x in parts]
    return parts if len(parts) >= 2 and all(p and len(p.split()) <= 20 for p in parts) else []


def extract_query_entities(query: str, lexicon: Callable[[str], list[str]] | None = None) -> list[str]:
    found: list[str] = []

    def add(s: str, stop: set[str] = _LEADING_STOP) -> None:
        s = s.strip(" ?.,;:")
        words = s.split()
        while words and words[0] in stop:
            words = words[1:]
        s = s[s.find(words[0]):] if words else ""
        if len(s) >= 2 and normalize_name(s) not in {normalize_name(f) for f in found}:
            found.append(s)

    query = _DISAMBIG.sub("", query)
    options = _alternatives(query)
    if options:
        for o in options:
            add(o)
        return found
    for m in _QUOTED.finditer(query):
        add(m.group(1) or m.group(2))
    for m in _IDENT.finditer(query):
        add(m.group(1))
    for m in _CAPSEQ.finditer(query):
        # question words are only noise at the start; later they belong to a name ("song When The Stars Go Blue")
        single = " " not in m.group(1)
        add(m.group(1), _LEADING_STOP if m.start() == 0 or single else {"The", "A", "An"})
    if lexicon is not None:
        for name in lexicon(query):
            if not is_question_wording(name):
                add(name)
    # drop entities fully contained in a longer one
    norm = [(f, normalize_name(f)) for f in found]
    return [f for f, n in norm if not any(n != o and re.search(rf"\b{re.escape(n)}\b", o) for _, o in norm)]


class RuleBasedPlanner:
    def __init__(self, lexicon: Callable[[str], list[str]] | None = None) -> None:
        self.lexicon = lexicon  # optional: known entity names found in the query

    def plan(self, query: str) -> QueryPlan:
        ents = extract_query_entities(query, self.lexicon)
        q = query.strip()
        text = _mask(q, ents)  # the question without the entity names
        words = [m.group(1).lower() for m in _RELATION_WORDS.finditer(text)]
        props = [t for pat, terms in _PROPERTIES if pat.search(text) for t in terms]
        has_role = bool(_ROLE_RE.search(text))
        # A and B are options or peers: each needs its own evidence; a connection between them is not expected
        contrast = len(ents) >= 2 and not words and bool(_alternatives(_DISAMBIG.sub("", q)) or _CONTRAST.search(text))
        intent = Intent.LOOKUP
        if _GLOBAL.search(text):
            intent = Intent.GLOBAL
        elif _COMPARE.search(text) or contrast:
            intent = Intent.COMPARISON
        elif _CAUSAL.search(text):
            intent = Intent.CAUSAL
        elif _TEMPORAL.search(text) or _YEAR.search(text):
            intent = Intent.TEMPORAL
        elif len(ents) >= 2 or words or has_role:
            intent = Intent.MULTI_HOP

        def terms_for(e: str) -> list[str]:
            return words or _ROLES.get(role_of(q, text, e) or "", []) or props

        def follow(e: str) -> bool:
            """"Who is X's father?" ends at the father; "Where was X's father born?" goes on to his page."""
            role = None if words else role_of(q, text, e)
            n_roles = len(_ROLE_RE.findall(text))
            return bool(role) and (role in _TWO_HOP_ROLES or n_roles > 1 or not _WHO_IS.match(text))

        rel_terms = list(dict.fromkeys([*words, *(t for e in ents for t in terms_for(e)), *props]))
        temporal = {"years": ",".join(_YEAR.findall(q))} if _YEAR.search(q) else {}
        reqs: list[Requirement] = []

        def req(kind: ReqKind, desc: str, **kw) -> None:
            reqs.append(Requirement(id=stable_id("req", q, kind.value, desc, length=10), kind=kind,
                                    description=desc, **kw))

        # "place of birth of the director of X" is not an attribute of X: the role is the first hop
        attr_m = None if has_role else _ATTR.search(q)
        dims: list[str] = []
        if attr_m:
            attr, subj = attr_m.group(1).strip(), attr_m.group(2).strip(" `?")
            subj_ents = [e for e in ents if normalize_name(e) in normalize_name(subj)] or [subj]
            for e in subj_ents[:1]:
                req(ReqKind.ATTRIBUTE, f"value of '{attr}' for {e}", entities=[e], attribute=attr,
                    terms=tokenize(attr))
            if subj_ents[0] not in ents:
                ents.append(subj_ents[0])
        if intent == Intent.COMPARISON:
            dim_m = re.search(r"\b(?:in terms of|by|on|regarding)\s+([\w\s\-]{2,40})\??$", text, re.I)
            if dim_m:
                dims = [dim_m.group(1).strip()]
            for e in ents:
                if dims:
                    req(ReqKind.ATTRIBUTE, f"'{dims[0]}' of {e}", entities=[e], attribute=dims[0], terms=tokenize(dims[0]))
                else:
                    req(ReqKind.ENTITY, f"evidence describing {e}", entities=[e])
                    if terms_for(e):
                        req(ReqKind.RELATION, f"evidenced '{terms_for(e)[0]}' relation of {e}", entities=[e],
                            terms=terms_for(e), weight=1.5, follow=follow(e))
        else:
            for e in ents:
                if not any(r.kind == ReqKind.ATTRIBUTE and e in r.entities for r in reqs):
                    req(ReqKind.ENTITY, f"evidence describing {e}", entities=[e])
            if len(ents) == 1 and terms_for(ents[0]) and not attr_m and intent != Intent.GLOBAL:
                # open relation: "what does X depend on?" -> X must have an evidenced relation of that kind
                req(ReqKind.RELATION, f"evidenced '{terms_for(ents[0])[0]}' relation of {ents[0]}", entities=[ents[0]],
                    terms=terms_for(ents[0]), weight=1.5, follow=follow(ents[0]))
            if len(ents) >= 2 and intent != Intent.GLOBAL:
                for a, b in zip(ents, ents[1:]):
                    req(ReqKind.RELATION, f"evidenced connection between {a} and {b}", entities=[a, b],
                        terms=rel_terms, weight=1.5)
        if not reqs:
            req(ReqKind.TOPIC, "passages covering the query terms", terms=tokenize(q))
        complexity = "multi_step" if len(reqs) > 1 else "simple"
        answer_type = {"comparison": "comparison", "temporal": "date_or_timeline", "global": "summary"}.get(intent.value, "text")
        return QueryPlan(query=q, intent=intent, entities=ents, relation_terms=rel_terms, temporal=temporal,
                         comparison_dimensions=dims, answer_type=answer_type, complexity=complexity,
                         requirements=reqs)
