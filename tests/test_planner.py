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


def _films() -> KnowledgeBase:
    kb = KnowledgeBase()
    docs = ["Red Harbour\nRed Harbour is a 1982 drama film directed by Mira Holt and starring Otto Lind.",
            "Mira Holt\nMira Holt (born 3 May 1950 in Veldt) is a filmmaker.",
            "Otto Lind\nOtto Lind (born 1940 in Brack) was an actor.",
            "Place of birth\nThe place of birth is the place where a person was born. Film and Song are art forms."]
    docs += [f"Director {i}\nThe place of birth of film director number {i} was never recorded." for i in range(12)]
    for i, d in enumerate(docs):
        kb.ingest_bytes(d.encode(), f"{i}.txt", finalize=False)
    kb.finalize()
    return kb


def test_hop_following_fetches_the_role_holders_passage():
    kb = _films()
    r = AdaptiveEvidenceRetriever(kb).retrieve("What is the place of birth of the director of film Red Harbour?")
    top = [c.text.split("\n")[0] for c in r.chunks[:2]]
    assert top == ["Red Harbour", "Mira Holt"]
    assert any("next hop" in x for x in r.chunks[1].reasons)


def test_follow_only_when_the_question_goes_on():
    def follows(q):
        return any(r.follow for r in plan(q).requirements)
    assert follows("Where was the director of film Red Harbour born?")
    assert follows("Who is Ann Veldt's mother-in-law?")
    assert not follows("Who is the director of film Red Harbour?")
    assert not follows("Where was Ann Veldt born?")


def test_question_wording_is_not_an_entity_even_if_the_corpus_has_it():
    p = RuleBasedPlanner(lexicon=lambda q: ["film", "place of birth", "director", "redis"]).plan(
        "What is the place of birth of the director of film Red Harbour?")
    assert p.entities == ["Red Harbour", "redis"]


def test_hop_following_respects_acl():
    from eagle.retrieval.indexes import Principal

    kb = KnowledgeBase()
    kb.ingest_bytes(b"Red Harbour\nRed Harbour is a film directed by Mira Holt.", "a.txt", finalize=False)
    kb.ingest_bytes(b"Mira Holt\nMira Holt was born in Veldt.", "secret.txt", acl=["hr"], finalize=False)
    kb.finalize()
    q = "Where was the director of film Red Harbour born?"
    assert not any("Veldt" in c.text for c in AdaptiveEvidenceRetriever(kb).retrieve(q, Principal()).chunks)
    allowed = AdaptiveEvidenceRetriever(kb).retrieve(q, Principal(principals={"hr"}))
    assert any("Veldt" in c.text for c in allowed.chunks)
