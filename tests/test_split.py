"""Question splitting (E8) and the rupee cap. No network: models are scripted."""

from __future__ import annotations

import json
import threading

import pytest

from eagle.config import AERConfig
from eagle.knowledge_base import KnowledgeBase
from eagle.llm.base import LLMError, ScriptedLLM, StructuredLLM
from eagle.llm.budget import CostCapReached, MeteredProvider, Prices, SpendLedger
from eagle.llm.providers import CachedProvider, ProviderRequestError
from eagle.retrieval.aer import AdaptiveEvidenceRetriever
from eagle.retrieval.indexes import Principal
from eagle.retrieval.split import QuestionSplitter

PRICES = Prices(0.10, 0.50, 88.0)


class FakeProvider:
    name = "fake"

    def __init__(self, tokens=(1000, 200), error=None, report=True):
        self.last_usage = threading.local()
        self.tokens, self.error, self.report, self.calls = tokens, error, report, 0

    def complete(self, system, user, *, max_tokens=2000):
        self.calls += 1
        if self.report:
            self.last_usage.value = self.tokens
        if self.error:
            raise self.error
        return "{}"


# ------------------------------------------------------------------ cap
def test_prices():
    assert PRICES.inr(1_000_000, 0) == pytest.approx(8.8)
    assert PRICES.inr(0, 1_000_000) == pytest.approx(44.0)


def test_cap_refuses_the_call_that_could_pass_it_and_survives_restart(tmp_path):
    inner = FakeProvider()
    m = MeteredProvider(inner, SpendLedger(tmp_path / "s.sqlite", "t", 0.2), PRICES)
    with pytest.raises(CostCapReached):
        for _ in range(1000):
            m.complete("s", "u", max_tokens=1500)
    done = inner.calls
    assert 0 < done < 1000
    assert m.ledger.spent() <= 0.2
    m2 = MeteredProvider(inner, SpendLedger(tmp_path / "s.sqlite", "t", 0.2), PRICES)  # a new process
    with pytest.raises(CostCapReached):
        m2.complete("s", "u", max_tokens=1500)
    assert inner.calls == done  # refused before the network


def test_cap_holds_with_concurrent_callers(tmp_path):
    inner = FakeProvider(tokens=(50, 1500))
    ledger = SpendLedger(tmp_path / "s.sqlite", "t", 0.5)
    m = MeteredProvider(inner, ledger, PRICES)

    def work():
        for _ in range(20):
            try:
                m.complete("s", "u", max_tokens=1500)
            except CostCapReached:
                return
    ts = [threading.Thread(target=work) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert 0 < ledger.spent() <= 0.5


def test_failed_calls_are_charged_correctly(tmp_path):
    def spent(provider):
        ledger = SpendLedger(tmp_path / f"{id(provider)}.sqlite", "t", 5)
        with pytest.raises(LLMError):
            MeteredProvider(provider, ledger, PRICES).complete("s", "u", max_tokens=1000)
        return ledger.spent()
    assert spent(FakeProvider(error=LLMError("empty completion"))) == pytest.approx(PRICES.inr(1000, 200))  # billed
    assert spent(FakeProvider(error=LLMError("timeout"), report=False)) >= PRICES.inr(0, 1000)  # unknown: worst case
    assert spent(FakeProvider(error=ProviderRequestError(400, "bad"), report=False)) == 0  # rejected: free


def test_cached_replies_are_free(tmp_path):
    inner = FakeProvider()
    ledger = SpendLedger(tmp_path / "s.sqlite", "t", 5)
    c = CachedProvider(MeteredProvider(inner, ledger, PRICES), tmp_path / "llm.sqlite")
    c.complete("s", "u")
    once = ledger.spent()
    c.complete("s", "u")
    assert inner.calls == 1 and ledger.spent() == once > 0


# ------------------------------------------------------------------ splitting
def test_fill():
    f = QuestionSplitter.fill
    assert f("Where was #1 born?", ["Ada $1 \\1"]) == "Where was Ada $1 \\1 born?"
    assert f("Where was #1 born?", [""]) is None  # unanswered
    assert f("Where was #2 born?", ["Ada"]) is None  # not an earlier step


def test_read_ignores_bad_passage_numbers_and_flattens_the_answer():
    llm = ScriptedLLM([json.dumps({"answer": "x\n" * 500, "passages": [9, 2, 2, -1]})])
    answer, used = QuestionSplitter(StructuredLLM(llm)).read("q", ["a", "b"])
    assert used == [1] and "\n" not in answer and len(answer) <= 120


DOCS = {
    "opus.txt": "Silent Harbor\nSilent Harbor is a chamber opera written by Tilda Vance.",
    "vance.txt": "Tilda Vance\nTilda Vance grew up in Kestrel Bay before moving abroad.",
    "noise1.txt": "Harbor towns\nMany people who wrote operas grew up in quiet harbor towns.",
    "noise2.txt": "Grew\nWhere composers grew up is often debated.",
}


def _model(system, user):
    if "Passages:" not in user:
        return json.dumps({"steps": ["Who wrote Silent Harbor?", "Where did #1 grow up?"]})
    step = user.split("\n", 1)[0]
    want, answer = ("written by Tilda", "Tilda Vance") if "wrote" in step else ("grew up in Kestrel", "Kestrel Bay")
    for block in user.split("\n\n["):
        if want in block:
            return json.dumps({"answer": answer, "passages": [int(block.lstrip("[").split("]")[0].split("[")[-1])]})
    return json.dumps({"answer": "", "passages": []})


def _kb(acl=None):
    kb = KnowledgeBase()
    for name, text in DOCS.items():
        kb.ingest_bytes(text.encode(), name, finalize=False, **({"acl": acl[name]} if acl and name in acl else {}))
    kb.finalize()
    return kb


def _retrieve(fn, kb=None, principal=None):
    aer = AdaptiveEvidenceRetriever(kb or _kb(), config=AERConfig(split_pick=0), splitter=QuestionSplitter(StructuredLLM(ScriptedLLM(fn=fn))))
    r = aer.retrieve("Where did the writer of Silent Harbor grow up?", principal)
    return r, next(t for t in r.trace if t["stage"] == "question_splitting")


def test_steps_are_chained_and_supporting_passages_rank_first():
    r, info = _retrieve(_model)
    assert [s["question"] for s in info["steps"]] == ["Who wrote Silent Harbor?", "Where did Tilda Vance grow up?"]
    assert {c.uri for c in r.chunks[:2]} == {"opus.txt", "vance.txt"}
    assert any("supports step 2" in x for c in r.chunks for x in c.reasons)


def test_model_never_sees_passages_the_user_cannot_read():
    seen = []

    def spy(system, user):
        seen.append(user)
        return _model(system, user)
    r, info = _retrieve(spy, _kb({"vance.txt": ["admins"]}), Principal())
    assert not any("Kestrel" in u for u in seen)
    assert all(c.uri != "vance.txt" for c in r.chunks)
    assert info["steps"][1]["answer"] == ""


def test_unanswered_step_stops_the_chain():
    def blank(system, user):
        return _model(system, user) if "Passages:" not in user else '{"answer": "", "passages": []}'
    r, info = _retrieve(blank)
    assert len(info["steps"]) == 1 and "unanswered" in info["stopped"] and r.chunks


@pytest.mark.parametrize("error", [LLMError("down"), CostCapReached("cap")])
def test_model_failure_gives_the_normal_result(error):
    def fail(system, user):
        raise error
    kb = _kb()
    r, info = _retrieve(fail, kb)
    plain = AdaptiveEvidenceRetriever(kb).retrieve("Where did the writer of Silent Harbor grow up?")
    assert info["fallback"]
    assert [c.chunk_id for c in r.chunks] == [c.chunk_id for c in plain.chunks]


# ------------------------------------------------------------------ final pick
def _with_pick(fn, kb=None, principal=None):
    aer = AdaptiveEvidenceRetriever(kb or _kb(), config=AERConfig(split_pick=12),
                                    splitter=QuestionSplitter(StructuredLLM(ScriptedLLM(fn=fn))))
    r = aer.retrieve("Where did the writer of Silent Harbor grow up?", principal)
    return r, next(t for t in r.trace if t["stage"] == "question_splitting")


def _is_pick(system):
    return system.startswith("Choose the numbered passages")


def test_final_pick_orders_the_top_without_losing_step_evidence():
    def model(system, user):
        if not _is_pick(system):
            return _model(system, user)
        blocks = user.split("<data>")[1].split("\n\n[")
        n = next(b.split("]")[0] for b in blocks if "often debated" in b)
        return json.dumps({"passages": [int(n)]})  # a wrong choice on purpose
    r, info = _with_pick(model)
    assert r.chunks[0].uri == "noise2.txt" and info["picked"] == [r.chunks[0].chunk_id]
    assert {"opus.txt", "vance.txt"} <= {k.uri for k in r.chunks}


def test_final_pick_failure_keeps_the_step_result():
    def model(system, user):
        if _is_pick(system):
            raise LLMError("down")
        return _model(system, user)
    r, info = _with_pick(model)
    plain, _ = _retrieve(_model)
    assert info["pick_error"] and [c.chunk_id for c in r.chunks] == [c.chunk_id for c in plain.chunks]


def test_final_pick_respects_acl():
    seen = []

    def model(system, user):
        seen.append(user)
        return '{"passages": []}' if _is_pick(system) else _model(system, user)
    _with_pick(model, _kb({"vance.txt": ["admins"]}), Principal())
    assert not any("Kestrel" in u for u in seen)


# ------------------------------------------------------------------ graph off while splitting
def test_graph_does_not_rank_once_steps_are_found_but_still_reports(monkeypatch):
    from eagle.evaluation.runner import NO_GRAPH

    q = "Where did the writer of Silent Harbor grow up?"
    kb = _kb()

    def run(**kw):
        return AdaptiveEvidenceRetriever(kb, splitter=QuestionSplitter(StructuredLLM(ScriptedLLM(fn=_model))),
                                         **kw).retrieve(q)
    no_graph = run(flags=NO_GRAPH)
    for name in ("_ppr", "_expand", "_steiner_chunks", "_follow_hops"):
        monkeypatch.setattr(AdaptiveEvidenceRetriever, name, lambda *a, **k: pytest.fail("graph ranking used"))
    r = run()
    assert r.ranked_candidates == no_graph.ranked_candidates  # the measured graph-off ranking (E9g)
    assert [c.chunk_id for c in r.chunks] == [c.chunk_id for c in no_graph.chunks]
    assert r.coverage is not None and r.anchors  # reports survive


# ------------------------------------------------------------------ API
def _client(monkeypatch, tmp_path, model=_model, **over):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from eagle.api.app import create_app
    from eagle.config import Settings

    class P(FakeProvider):
        def complete(self, system, user, *, max_tokens=2000):
            super().complete(system, user)
            return model(system, user)
    monkeypatch.delenv("EAGLE_API_KEYS", raising=False)
    monkeypatch.setenv("EAGLE_LLM_PROVIDER", "openai_compatible")
    monkeypatch.setattr("eagle.llm.providers.OpenAICompatibleProvider", lambda *a, **k: P())
    cfg = dict(env="dev", data_dir=str(tmp_path), llm_provider="openai_compatible", llm_model="m", llm_api_key="k1",
               question_splitting=True, model_pick=True, api_llm_budget_inr=5.0, llm_input_usd_per_m=0.1,
               llm_output_usd_per_m=0.5)
    c = TestClient(create_app(Settings(**{**cfg, **over})))
    for name, text in DOCS.items():
        assert c.post(f"/v1/workspaces/w/documents?filename={name}", content=text.encode()).status_code == 200
    return c


def _ask(c, **kw):
    return c.post("/v1/workspaces/w/retrieve",
                  json={"query": "Where did the writer of Silent Harbor grow up?", **kw})


def _info(r):
    return next((t for t in r.json()["trace"] if t["stage"] == "question_splitting"), None)


def test_api_splits_only_when_asked(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    assert _info(_ask(c)) is None
    assert _info(_ask(c, split_questions=True))["steps"][1]["answer"] == "Kestrel Bay"


def test_api_refuses_when_not_enabled(monkeypatch, tmp_path):
    assert _ask(_client(monkeypatch, tmp_path, question_splitting=False), split_questions=True).status_code == 400


def test_api_answers_normally_after_the_cap(monkeypatch, tmp_path):
    r = _ask(_client(monkeypatch, tmp_path, api_llm_budget_inr=0.001), split_questions=True)
    assert r.status_code == 200 and _info(r)["fallback"].startswith("budget") and r.json()["chunks"]


def test_api_hides_provider_configuration_errors(monkeypatch, tmp_path):
    from eagle.llm.providers import ProviderConfigError

    def bad(system, user):
        raise ProviderConfigError("HTTP 401: key sk-secret rejected")
    r = _ask(_client(monkeypatch, tmp_path, model=bad), split_questions=True)
    assert r.status_code == 502 and "sk-secret" not in r.text


@pytest.mark.parametrize("missing", ["api_llm_budget_inr", "llm_input_usd_per_m"])
@pytest.mark.parametrize("off", ["model_pick", "question_splitting"])
def test_server_does_not_start_without_cap_or_prices(monkeypatch, tmp_path, missing, off):
    with pytest.raises(ValueError):
        _client(monkeypatch, tmp_path, **{missing: None, off: False})


# ------------------------------------------------------------------ one model pick (no splitting)
Q = "Where did the writer of Silent Harbor grow up?"


def _picks(*wanted):
    """A model that picks the passages containing the given words, in that order."""
    def model(system, user):
        assert _is_pick(system), "only the one pick call is allowed"
        blocks = user.split("<data>")[1].split("\n\n[")
        return json.dumps({"passages": [int(b.strip().lstrip("[").split("]")[0]) for w in wanted for b in blocks if w in b]})
    return model


def _one_pick(fn, kb=None, principal=None):
    llm = ScriptedLLM(fn=fn)
    r = AdaptiveEvidenceRetriever(kb or _kb(), picker=QuestionSplitter(StructuredLLM(llm))).retrieve(Q, principal)
    return r, next(t for t in r.trace if t["stage"] == "model_pick")


@pytest.mark.parametrize("order", [("grew up in Kestrel", "written by Tilda"), ("written by Tilda", "grew up in Kestrel")])
def test_pick_returns_the_chosen_passages_in_the_models_order(order):
    r, info = _one_pick(_picks(*order))
    uris = {"grew up in Kestrel": "vance.txt", "written by Tilda": "opus.txt"}
    assert [c.uri for c in r.chunks] == [uris[o] for o in order]  # only what the model chose
    assert info["picked"] == [c.chunk_id for c in r.chunks] == r.ranked_candidates[:2]
    assert len(r.ranked_candidates) > 2 and r.coverage is not None  # the rest stays ranked; reports survive


@pytest.mark.parametrize("error", [LLMError("down"), CostCapReached("cap"), None])
def test_pick_failure_or_empty_pick_gives_the_normal_result(error):
    def model(system, user):
        if error:
            raise error
        return '{"passages": []}'
    kb = _kb()
    r, info = _one_pick(model, kb)
    plain = AdaptiveEvidenceRetriever(kb).retrieve(Q)
    assert [(c.chunk_id, c.score) for c in r.chunks] == [(c.chunk_id, c.score) for c in plain.chunks]
    assert ("pick_error" in info, "fallback" in info) == (type(error) is LLMError, type(error) is CostCapReached)


def test_pick_never_shows_the_model_what_the_user_cannot_read():
    seen = []

    def model(system, user):
        seen.append(user)
        return '{"passages": [1]}'
    r, _ = _one_pick(model, _kb({"vance.txt": ["admins"]}), Principal())
    assert seen and not any("Kestrel" in u for u in seen)
    assert all(c.uri != "vance.txt" for c in r.chunks)


def _pick_info(r):
    return next((t for t in r.json()["trace"] if t["stage"] == "model_pick"), None)


def test_api_pick(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path, model=_picks("grew up in Kestrel"), question_splitting=False)
    assert _pick_info(_ask(c)) is None
    r = _ask(c, pick_passages=True)
    assert [k["uri"] for k in r.json()["chunks"]] == ["vance.txt"] and _info(r) is None
    assert _ask(c, split_questions=True).status_code == 400  # each option is enabled on its own


def test_api_pick_refused_when_off_and_normal_after_the_cap(monkeypatch, tmp_path):
    assert _ask(_client(monkeypatch, tmp_path, model_pick=False), pick_passages=True).status_code == 400
    r = _ask(_client(monkeypatch, tmp_path, api_llm_budget_inr=0.001), pick_passages=True)
    assert r.status_code == 200 and _pick_info(r)["fallback"].startswith("budget") and r.json()["chunks"]


def test_api_splitting_wins_when_both_are_asked(monkeypatch, tmp_path):
    r = _ask(_client(monkeypatch, tmp_path), pick_passages=True, split_questions=True)
    assert _info(r)["steps"] and _pick_info(r) is None


def test_pick_sees_the_same_passages_as_the_measured_control():
    from eagle.evaluation.runner import PICK, Experiment

    kb = KnowledgeBase()
    for i in range(60):  # enough near-matches that a shallow search would give another top 20
        words = " ".join(w for j, w in enumerate(("writer", "silent", "harbor", "grow", "town", "novel")) if (i + 1) >> j & 1)
        kb.ingest_bytes(f"Note {i} {words} {'filler ' * (i % 7)}".encode(), f"n{i}.txt", finalize=False)
    kb.finalize()
    shown = []

    class Picker:
        def pick(self, question, passages):
            shown.append(passages)
            return [3, 0]
    context, _, _ = Experiment(kb, {}, Picker()).systems()[PICK](Q)
    r = AdaptiveEvidenceRetriever(kb, picker=Picker()).retrieve(Q)
    assert shown[0] == shown[1] and len(shown[0]) == 20
    assert [k for k, _ in context] == [c.uri for c in r.chunks]
