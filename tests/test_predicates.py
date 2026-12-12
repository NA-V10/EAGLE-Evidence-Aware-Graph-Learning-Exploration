from __future__ import annotations

import json

import pytest

from eagle.knowledge.contradiction import detect_contradictions
from eagle.knowledge.extraction.text import LLMExtractor
from eagle.knowledge.models import Claim
from eagle.knowledge.predicates import is_literal, normalize_predicate
from eagle.knowledge_base import KnowledgeBase
from eagle.llm.base import ScriptedLLM, StructuredLLM


@pytest.mark.parametrize("raw,expected", [
    ("DIRECTED_BY", ("DIRECTED", True)), ("directed by", ("DIRECTED", True)), ("DIRECTED", ("DIRECTED", False)),
    ("CO_PRODUCED_BY", ("CO_PRODUCED", True)), ("WRITTEN_BY", ("WROTE", True)), ("DAUGHTER_OF", ("PARENT_OF", True)),
    ("MOTHER_OF", ("PARENT_OF", False)), ("SUCCEEDED_BY", ("SUCCEEDED", True)),
    # look-alikes that must NOT be merged
    ("DIRECTOR_OF", ("DIRECTOR_OF", False)), ("MOTHER_IN_LAW_OF", ("MOTHER_IN_LAW_OF", False)),
    ("GRANDFATHER_OF", ("GRANDFATHER_OF", False)), ("HALF_BROTHER_OF", ("HALF_BROTHER_OF", False)),
    ("SETS_DESIGNED_BY", ("SETS_DESIGNED_BY", False)), ("!!", ("RELATED_TO", False)),
])
def test_normalize_predicate(raw, expected):
    assert normalize_predicate(raw) == expected


def test_is_literal_is_conservative():
    for v in ["1989", "11 July 1955", "November 24, 1998", "46 films", "three albums", "up to eighty songs",
              "a working-class family", "the band", "many of these movies"]:
        assert is_literal(v), v
    for v in ["The Beatles", "the Beatles", "yoga", "1996 Olympic Games", "16th district", "A Star Is Born", "redis",
              "the novel Dracula", "Two Lovers", "May", "7 Up", "The hKippers", "The Private Life of Helen of Troy"]:
        assert not is_literal(v), v


def _kb(answers: dict[str, list[dict]]) -> KnowledgeBase:
    def fn(_system: str, user: str) -> str:
        rels = next(v for k, v in answers.items() if k in user)
        return json.dumps({"entities": [], "relations": rels, "claims": []})

    kb = KnowledgeBase(text_extractors=[LLMExtractor(StructuredLLM(ScriptedLLM(fn=fn)))])
    for i, text in enumerate(answers):
        kb.ingest_bytes(text.encode(), f"d{i}.txt", finalize=False)
    kb.finalize()
    return kb


def _rel(s, p, o, q):
    return {"subject": s, "predicate": p, "object": o, "quote": q}


def test_inverse_relations_become_one_fact_and_keep_wording_and_evidence():
    kb = _kb({"Jane Doe directed Red Sky.": [_rel("Jane Doe", "DIRECTED", "Red Sky", "Jane Doe directed Red Sky")],
              "Red Sky was directed by Jane Doe.": [_rel("Red Sky", "DIRECTED_BY", "Jane Doe", "directed by Jane Doe")]})
    (f,) = kb.facts.values()
    assert (kb._name(f.subject_id), f.predicate, kb._name(f.object_id)) == ("Jane Doe", "DIRECTED", "Red Sky")
    assert len(f.evidence_ids) == 2 and len(f.source_ids) == 2
    assert set(f.attributes["raw_predicates"]) == {"DIRECTED", "DIRECTED_BY"}


def test_kinship_keeps_gendered_wording_and_symmetric_relations_merge():
    kb = _kb({"Ann is a daughter of Bob.": [_rel("Ann", "DAUGHTER_OF", "Bob", "daughter of Bob")],
              "Zed married Cat.": [_rel("Zed", "MARRIED", "Cat", "Zed married Cat")],
              "Cat is the wife of Zed.": [_rel("Cat", "WIFE_OF", "Zed", "the wife of Zed")]})
    by = {f.predicate: f for f in kb.facts.values()}
    assert len(kb.facts) == 2
    assert kb._name(by["PARENT_OF"].subject_id) == "Bob" and "daughter" in by["PARENT_OF"].relation_text
    assert len(by["SPOUSE_OF"].evidence_ids) == 2


def test_literal_objects_become_claims_not_entities_or_conflicts():
    kb = _kb({"Stemmle directed 46 films and a short play.": [
        _rel("Stemmle", "DIRECTED", "46 films", "directed 46 films"),
        _rel("Stemmle", "DIRECTED", "a short play", "a short play")]})
    assert not kb.facts and [e.name for e in kb.resolver.entities.values()] == ["Stemmle"]
    assert {c.value for c in kb.claims.values()} == {"46 films", "a short play"}
    assert not kb.contradictions


def _claim(i: int, attr: str, value: str) -> Claim:
    return Claim(id=f"c{i}", text=value, subject_id="e", attribute=attr, value=value, source_id=f"s{i}")


@pytest.mark.parametrize("attr,a,b,kind", [
    ("birth date", "11 July 1955", "August 1820", "namesake"),
    ("birth date", "11 July 1955", "12 July 1956", "conflict"),  # close dates stay a real disagreement
    ("title", "Holy Roman Empress", "Countess of Burgundy", "multi_valued"),
    ("latency", "10 ms", "20 ms", "conflict"),
])
def test_contradiction_kinds(attr, a, b, kind):
    (c,) = detect_contradictions([_claim(1, attr, a), _claim(2, attr, b)])
    assert c.kind == kind
