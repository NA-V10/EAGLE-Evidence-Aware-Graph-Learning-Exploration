"""FastAPI service (MVP).

Endpoints
  GET  /health
  POST /v1/workspaces/{ws}/documents?filename=...   raw bytes body -> IngestReport
  POST /v1/workspaces/{ws}/retrieve                  {"query": "...", "pick_passages": false, "split_questions": false}
                                                     -> RetrievalResult
       pick_passages=true: the LLM chooses the passages to return, in one call. The main option for better results.
         Needs EAGLE_MODEL_PICK=true on the server.
       split_questions=true: the LLM searches step by step, then picks. Slower and several times the cost; for
         questions that chain several facts. Needs EAGLE_QUESTION_SPLITTING=true. Wins if both are set.
       Both cost money under one cap (EAGLE_API_LLM_BUDGET_INR); once it is reached, normal retrieval answers.
       For table rows, give a model chunks[].labelled_text (with column names); chunks[].text is the exact source.
  GET  /v1/workspaces/{ws}/stats
  GET  /v1/workspaces/{ws}/contradictions
  GET  /v1/workspaces/{ws}/merge-proposals
  POST /v1/workspaces/{ws}/merge-proposals/approve   {"keep_id","merge_id"}  (admin principal required)

Auth: ``X-API-Key``. Keys are configured via EAGLE_API_KEYS as JSON
  {"<key>": {"workspaces": ["ws1"], "principals": ["alice", "admins"], "admin": false}}
With no keys configured and EAGLE_ENV=dev, requests run as an anonymous principal (local testing only).
The principal's ``principals`` drive document-level ACL filtering inside retrieval.

STATUS: in-memory knowledge bases per workspace (lost on restart). Persistence is on the roadmap.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections import defaultdict
from threading import Lock

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

from eagle import __version__
from eagle.config import Settings
from eagle.factory import build_kb, build_splitter, check_settings
from eagle.knowledge_base import IngestReport, KnowledgeBase
from eagle.llm.providers import ProviderConfigError
from eagle.retrieval.aer import AdaptiveEvidenceRetriever, RetrievalResult
from eagle.retrieval.indexes import Principal

_WS = re.compile(r"^[a-zA-Z0-9_\-]{1,64}$")
_FILENAME = re.compile(r"^[\w\-. /]{1,255}$")


class Caller(BaseModel):
    key_id: str
    workspaces: list[str]
    principals: list[str]
    admin: bool = False


class RetrieveRequest(BaseModel):
    query: str
    max_chunks: int | None = None
    pick_passages: bool = False
    split_questions: bool = False


class ApproveRequest(BaseModel):
    keep_id: str
    merge_id: str


class _RateLimiter:
    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: dict[str, list[float]] = defaultdict(list)
        self.lock = Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self.lock:
            window = [t for t in self.hits[key] if now - t < 60]
            if len(window) >= self.per_minute:
                raise HTTPException(429, "rate limit exceeded")
            window.append(now)
            self.hits[key] = window


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    check_settings(settings)  # fail at startup, not on the first request, if a key is missing
    app = FastAPI(title="EAGLE", version=__version__)
    llm = (build_splitter(settings, budget_inr=settings.api_llm_budget_inr, budget_name="api")
           if settings.model_pick or settings.question_splitting else None)
    kbs: dict[str, KnowledgeBase] = {}
    kb_lock = Lock()
    keys: dict[str, dict] = json.loads(os.environ.get("EAGLE_API_KEYS", "{}") or "{}")
    limiter = _RateLimiter(int(os.environ.get("EAGLE_RATE_LIMIT_PER_MIN", "120")))

    def caller(x_api_key: str | None = Header(default=None)) -> Caller:
        if not keys:
            if settings.env != "dev":
                raise HTTPException(503, "no API keys configured")
            return Caller(key_id="anonymous-dev", workspaces=["*"], principals=[], admin=True)
        if not x_api_key or x_api_key not in keys:
            raise HTTPException(401, "invalid API key")
        cfg = keys[x_api_key]
        c = Caller(key_id=x_api_key[:6] + "…", workspaces=cfg.get("workspaces", []),
                   principals=cfg.get("principals", []), admin=bool(cfg.get("admin", False)))
        limiter.check(x_api_key)
        return c

    def authorize(ws: str, c: Caller) -> KnowledgeBase:
        if not _WS.match(ws):
            raise HTTPException(400, "invalid workspace id")
        if "*" not in c.workspaces and ws not in c.workspaces:
            raise HTTPException(403, "no access to workspace")
        with kb_lock:
            if ws not in kbs:
                kbs[ws] = build_kb(settings)
            return kbs[ws]

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__, "workspaces": len(kbs)}

    @app.post("/v1/workspaces/{ws}/documents", response_model=IngestReport)
    async def upload(ws: str, filename: str, request: Request, acl: str | None = None,
                     c: Caller = Depends(caller)) -> IngestReport:
        kb = authorize(ws, c)
        if not _FILENAME.match(filename) or ".." in filename:
            raise HTTPException(400, "invalid filename")
        declared = int(request.headers.get("content-length") or 0)
        if declared > settings.max_upload_bytes:
            raise HTTPException(413, "payload too large")
        body = bytearray()
        async for part in request.stream():
            body += part
            if len(body) > settings.max_upload_bytes:
                raise HTTPException(413, "payload too large")
        acl_list = [a for a in (acl or "").split(",") if a]
        rep = kb.ingest_bytes(bytes(body), filename, workspace_id=ws, acl=acl_list)
        if rep.status in ("rejected", "unsupported"):
            raise HTTPException(422, rep.model_dump())
        return rep

    @app.post("/v1/workspaces/{ws}/retrieve", response_model=RetrievalResult)
    def retrieve(ws: str, req: RetrieveRequest, c: Caller = Depends(caller)) -> RetrievalResult:
        kb = authorize(ws, c)
        if not req.query.strip() or len(req.query) > 2000:
            raise HTTPException(400, "query must be 1..2000 characters")
        cfg = kb.config.model_copy(update={"max_chunks": min(req.max_chunks or kb.config.max_chunks, 50)})
        if req.split_questions and not settings.question_splitting:
            raise HTTPException(400, "question splitting is not enabled on this server")
        if req.pick_passages and not settings.model_pick:
            raise HTTPException(400, "passage picking is not enabled on this server")
        aer = AdaptiveEvidenceRetriever(kb, config=cfg, splitter=llm if req.split_questions else None,
                                        picker=llm if req.pick_passages else None)
        try:
            return aer.retrieve(req.query, Principal(ws, frozenset(c.principals)))
        except ProviderConfigError:  # details (provider's message) stay on the server
            raise HTTPException(502, "a model provider rejected the server's configuration") from None

    @app.get("/v1/workspaces/{ws}/stats")
    def stats(ws: str, c: Caller = Depends(caller)) -> dict:
        return authorize(ws, c).stats()

    @app.get("/v1/workspaces/{ws}/contradictions")
    def contradictions(ws: str, c: Caller = Depends(caller)) -> list[dict]:
        kb = authorize(ws, c)
        p = Principal(ws, frozenset(c.principals))
        out = []
        for con in kb.contradictions.values():
            visible = all(any(p.can_read(kb.chunks[kb.evidence[e].chunk_id].workspace_id, kb.chunks[kb.evidence[e].chunk_id].acl)
                              for e in kb.claims[cid].evidence_ids if e in kb.evidence and kb.evidence[e].chunk_id in kb.chunks)
                          for cid in con.claim_ids if cid in kb.claims)
            if visible:
                out.append(con.model_dump())
        return out

    @app.get("/v1/workspaces/{ws}/merge-proposals")
    def proposals(ws: str, c: Caller = Depends(caller)) -> list[dict]:
        if not c.admin:
            raise HTTPException(403, "admin only")
        return [p.model_dump() for p in authorize(ws, c).resolver.proposals.values()]

    @app.post("/v1/workspaces/{ws}/merge-proposals/approve")
    def approve(ws: str, req: ApproveRequest, c: Caller = Depends(caller)) -> dict:
        if not c.admin:
            raise HTTPException(403, "admin only")
        kb = authorize(ws, c)
        if (req.keep_id, req.merge_id) not in kb.resolver.proposals:
            raise HTTPException(404, "no such proposal")
        kb.resolver.approve(req.keep_id, req.merge_id)
        return {"status": "approved"}

    return app


app = create_app()
