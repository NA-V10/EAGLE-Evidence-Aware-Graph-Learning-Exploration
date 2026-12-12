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
    planner: str = "rules@1"


_QUOTED = re.compile(r"[\"'`“”‘’]([^\"'`“”‘’]{2,80})[\"'`“”‘’]")
_CAPSEQ = re.compile(r"\b([A-Z][\w\-\.]*[A-Za-z0-9](?:\s+(?:of|the|for|de|von)?\s*[A-Z][\w\-\.]*[A-Za-z0-9])*)")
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


def extract_query_entities(query: str, lexicon: Callable[[str], list[str]] | None = None) -> list[str]:
    found: list[str] = []

    def add(s: str) -> None:
        s = s.strip(" ?.,;:")
        words = s.split()
        while words and words[0] in _LEADING_STOP:
            words = words[1:]
        s = " ".join(words)
        if len(s) >= 2 and normalize_name(s) not in {normalize_name(f) for f in found}:
            found.append(s)

    for m in _QUOTED.finditer(query):
        add(m.group(1))
    for m in _IDENT.finditer(query):
        add(m.group(1))
    for m in _CAPSEQ.finditer(query):
        add(m.group(1))
    if lexicon is not None:
        for name in lexicon(query):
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
        intent = Intent.LOOKUP
        if _GLOBAL.search(q):
            intent = Intent.GLOBAL
        elif _COMPARE.search(q):
            intent = Intent.COMPARISON
        elif _CAUSAL.search(q):
            intent = Intent.CAUSAL
        elif _TEMPORAL.search(q) or _YEAR.search(q):
            intent = Intent.TEMPORAL
        elif len(ents) >= 2 or _RELATION_WORDS.search(q):
            intent = Intent.MULTI_HOP
        rel_terms = [m.group(1).lower() for m in _RELATION_WORDS.finditer(q)]
        temporal = {"years": ",".join(_YEAR.findall(q))} if _YEAR.search(q) else {}
        reqs: list[Requirement] = []

        def req(kind: ReqKind, desc: str, **kw) -> None:
            reqs.append(Requirement(id=stable_id("req", q, kind.value, desc, length=10), kind=kind,
                                    description=desc, **kw))

        attr_m = _ATTR.search(q)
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
            dim_m = re.search(r"\b(?:in terms of|by|on|regarding)\s+([\w\s\-]{2,40})\??$", q, re.I)
            if dim_m:
                dims = [dim_m.group(1).strip()]
            for e in ents:
                if dims:
                    req(ReqKind.ATTRIBUTE, f"'{dims[0]}' of {e}", entities=[e], attribute=dims[0], terms=tokenize(dims[0]))
                else:
                    req(ReqKind.ENTITY, f"evidence describing {e}", entities=[e])
        else:
            for e in ents:
                if not any(r.kind == ReqKind.ATTRIBUTE and e in r.entities for r in reqs):
                    req(ReqKind.ENTITY, f"evidence describing {e}", entities=[e])
            if len(ents) == 1 and rel_terms and intent != Intent.GLOBAL:
                # open relation: "what does X depend on?" -> X must have an evidenced relation of that kind
                req(ReqKind.RELATION, f"evidenced '{rel_terms[0]}' relation of {ents[0]}", entities=[ents[0]],
                    terms=rel_terms, weight=1.5)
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
