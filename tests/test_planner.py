"""Planner behaviour on general question shapes (invented names, not benchmark questions)."""
from __future__ import annotations

import pytest

from eagle.retrieval.aer import AdaptiveEvidenceRetriever
from eagle.knowledge_base import KnowledgeBase
from eagle.retrieval.query import Intent, ReqKind, RuleBasedPlanner


def plan(q):
    return RuleBasedPlanner().plan(q)


@pytest.mark.parametrize("q,ents", [
    ("Who is the director of film The Baker'S Ox?", ["Baker'S Ox"]),
    ("Where was Séamus Ó Briaí born?", ["Séamus Ó Briaí"]),
    ("Who directed Red Harbour (1982 Film)?", ["Red Harbour"]),
    ("What nationality is the performer of song When Rivers Sleep?", ["When Rivers Sleep"]),
    ("Who is Albert II, Count Of Veldt's wife?", ["Albert II, Count Of Veldt"]),
    ("Which film came out first, 7 Lamps or Salt, Iron And Glass?", ["7 Lamps", "Salt, Iron And Glass"]),
    ("Which service is older, redis or memcached?", ["redis", "memcached"]),
    ("Compare Orion and Vega in terms of latency", ["Orion", "Vega"]),
])
def test_names_are_extracted_whole(q, ents):
    assert plan(q).entities == ents


def test_role_next_to_the_entity_is_the_first_hop():
    def first_term(q):
        (r,) = [r for r in plan(q).requirements if r.kind == ReqKind.RELATION]
        return r.terms[0]

    assert first_term("Who is the father of the director of film Red Harbour?") == "director"
    assert first_term("Where was Ann Veldt's mother born?") == "mother"
    assert first_term("Where was Ann Veldt born?") == "born"
    assert first_term("Who is Ann Veldt's father-in-law?") == "father-in-law"


def test_choice_question_does_not_demand_a_connection_between_options():
    p = plan("Which film has the director who was born first, Red Harbour or Salt Road?")
    rel = [r for r in p.requirements if r.kind == ReqKind.RELATION]
    assert p.intent == Intent.COMPARISON
    assert [r.entities for r in rel] == [["Red Harbour"], ["Salt Road"]]
    # a real connection question still does
    p = plan("How is the Ingest Service related to the Platform Cluster?")
    assert any(r.entities == ["Ingest Service", "Platform Cluster"] for r in p.requirements)


def test_words_inside_titles_are_not_question_words():
    p = plan("Who is the composer of film The Father Who Uses Maps?")
    assert p.relation_terms[0] == "composer" and "uses" not in p.relation_terms


def test_relation_evidence_is_found_end_to_end():
    kb = KnowledgeBase()
    kb.ingest_bytes(b"Red Harbour is a 1982 drama directed by Mira Holt.", "a.txt", finalize=False)
    kb.ingest_bytes(b"Salt Road is a poem about trade.", "b.txt", finalize=False)
    kb.finalize()
    r = AdaptiveEvidenceRetriever(kb).retrieve("Who is the director of film Red Harbour?")
    assert r.coverage.complete and "Mira Holt" in r.chunks[0].text
