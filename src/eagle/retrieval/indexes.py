"""Candidate-generation indexes: BM25 lexical index, embedding providers, vector index, RRF fusion.

All indexes store an ACL-relevant ``workspace_id``/``acl`` per item and filter at query time,
so unauthorized items never enter the candidate set (retrieval-time authorization).
"""

from __future__ import annotations

import hashlib
import math
import re
import threading
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Protocol

import numpy as np

_TOKEN = re.compile(r"[A-Za-z0-9_]+")
_STOP = frozenset(
    "a an and are as at be by for from has have in is it its of on or that the this to was were will with what "
    "which who whom how does do did why when where than then there these those into about".split()
)


def _split_identifier(tok: str) -> list[str]:
    """snake_case and CamelCase -> parts (helps match code symbols from prose)."""
    parts = [p for p in tok.split("_") if p]
    out: list[str] = []
    for p in parts:
        out.extend(re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+", p) or [p])
    return out


def tokenize(text: str) -> list[str]:
    toks: list[str] = []
    for t in _TOKEN.findall(text):
        low = t.lower()
        if low not in _STOP:
            toks.append(low)
        parts = _split_identifier(t)
        if len(parts) > 1:
            toks.extend(p.lower() for p in parts if p.lower() not in _STOP)
    return toks


@dataclass
class Principal:
    """Who is asking. ``None`` principals list means 'workspace-wide documents only'."""

    workspace_id: str = "default"
    principals: frozenset[str] = field(default_factory=frozenset)

    def can_read(self, workspace_id: str, acl: Iterable[str]) -> bool:
        if workspace_id != self.workspace_id:
            return False
        acl = list(acl)
        return not acl or bool(self.principals.intersection(acl))


@dataclass
class _Item:
    workspace_id: str
    acl: tuple[str, ...]


class BM25Index:
    def __init__(self, k1: float = 1.2, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.tf: dict[str, Counter] = {}
        self.len: dict[str, int] = {}
        self.df: Counter = Counter()
        self.postings: dict[str, set[str]] = defaultdict(set)
        self.meta: dict[str, _Item] = {}

    def add(self, item_id: str, text: str, workspace_id: str = "default", acl: Iterable[str] = ()) -> None:
        if item_id in self.tf:
            self.remove(item_id)
        toks = tokenize(text)
        tf = Counter(toks)
        self.tf[item_id] = tf
        self.len[item_id] = len(toks)
        self.meta[item_id] = _Item(workspace_id, tuple(acl))
        for t in tf:
            self.df[t] += 1
            self.postings[t].add(item_id)

    def remove(self, item_id: str) -> None:
        tf = self.tf.pop(item_id, None)
        if tf is None:
            return
        for t in tf:
            self.df[t] -= 1
            self.postings[t].discard(item_id)
        self.len.pop(item_id, None)
        self.meta.pop(item_id, None)

    def search(self, query: str, k: int, principal: Principal) -> list[tuple[str, float]]:
        n = len(self.tf)
        if n == 0:
            return []
        avgdl = sum(self.len.values()) / n
        scores: dict[str, float] = defaultdict(float)
        for t in set(tokenize(query)):
            df = self.df.get(t, 0)
            if df == 0:
                continue
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            for d in self.postings[t]:
                f = self.tf[d][t]
                scores[d] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[d] / avgdl))
        ranked = sorted(((d, s) for d, s in scores.items()
                         if principal.can_read(self.meta[d].workspace_id, self.meta[d].acl)),
                        key=lambda x: (-x[1], x[0]))
        return ranked[:k]


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: list[str]) -> np.ndarray: ...


class HashingEmbedder:
    """Deterministic, offline feature-hashing embedder (uni+bigram tokens, signed hashing, L2-normalized).

    This is a LEXICAL proxy for dense retrieval, used for tests and offline runs. It is NOT a semantic
    model; benchmark numbers must use a real embedding model (see docs/DECISIONS.md).
    """

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim
        self.name = f"hashing-{dim}"

    def _vec(self, text: str) -> np.ndarray:
        v = np.zeros(self.dim, dtype=np.float32)
        toks = tokenize(text)
        feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
        for f in feats:
            h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "little")
            v[h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
        n = np.linalg.norm(v)
        return v / n if n > 0 else v

    def embed(self, texts: list[str]) -> np.ndarray:
        return np.stack([self._vec(t) for t in texts]) if texts else np.zeros((0, self.dim), dtype=np.float32)


class OpenAICompatibleEmbedder:
    """Any OpenAI-compatible ``/embeddings`` endpoint. Vectors are L2-normalized.

    ``remote = True`` tells query-time code not to embed ad-hoc strings per node (one HTTP call each).
    """

    remote = True

    def __init__(self, model: str, dim: int, api_key: str | None, base_url: str = "https://api.openai.com/v1",
                 batch_size: int = 256, max_batch_chars: int = 400_000, timeout: float = 60.0) -> None:
        self.model, self.dim, self.api_key, self.base_url = model, dim, api_key, base_url.rstrip("/")
        self.batch_size, self.max_batch_chars, self.timeout = batch_size, max_batch_chars, timeout
        self.name = f"openai_compatible:{model}-{dim}"
        self.requests = 0
        # text-embedding-3-* can shorten vectors server-side; other models must already match ``dim``
        self._send_dimensions = model.startswith("text-embedding-3")

    def _batches(self, texts: list[str]):
        start, chars = 0, 0
        for i, t in enumerate(texts):
            if i > start and (i - start >= self.batch_size or chars + len(t) > self.max_batch_chars):
                yield start, i
                start, chars = i, 0
            chars += len(t)
        if start < len(texts):
            yield start, len(texts)

    def embed(self, texts: list[str]) -> np.ndarray:
        from eagle.llm.providers import post_json

        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        out: list[list[float]] = []
        for i, j in self._batches(texts):
            payload: dict = {"model": self.model, "input": [t[:30_000] or " " for t in texts[i:j]]}
            if self._send_dimensions:
                payload["dimensions"] = self.dim
            data = post_json(f"{self.base_url}/embeddings", headers, payload, self.timeout, retries=5)
            self.requests += 1
            out.extend(d["embedding"] for d in sorted(data["data"], key=lambda d: d["index"]))
        arr = np.asarray(out, dtype=np.float32)
        if arr.shape[1] != self.dim:
            raise ValueError(f"embedding model {self.model} returned dim {arr.shape[1]}, "
                             f"but EAGLE_EMBEDDING_DIM={self.dim}; set it to {arr.shape[1]}")
        return arr / np.maximum(np.linalg.norm(arr, axis=1, keepdims=True), 1e-12)


class CachedEmbedder:
    """Persistent embedding cache (SQLite, keyed by model name + sha256(text)).

    Re-indexing the same corpus (reruns, tuning grids) costs nothing after the first pass. Only vectors
    and text hashes are stored, never the text itself.
    """

    def __init__(self, inner, path: str | Path) -> None:
        import sqlite3

        self.inner, self.dim = inner, inner.dim
        self.name = inner.name
        self.remote = getattr(inner, "remote", False)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS emb (model TEXT, h TEXT, v BLOB, PRIMARY KEY (model, h))")
        self._lock = threading.Lock()
        self.hits = self.misses = 0

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        keys = [hashlib.sha256(t.encode("utf-8")).hexdigest() for t in texts]
        found: dict[str, np.ndarray] = {}
        uniq = list(dict.fromkeys(keys))
        for i in range(0, len(uniq), 500):
            part = uniq[i:i + 500]
            with self._lock:
                rows = self._db.execute(f"SELECT h, v FROM emb WHERE model = ? AND h IN ({','.join('?' * len(part))})",
                                        [self.name, *part]).fetchall()
            found.update((h, np.frombuffer(v, dtype=np.float32)) for h, v in rows)
        missing = [(k, t) for k, t in dict(zip(keys, texts)).items() if k not in found]
        self.hits += len(texts) - sum(1 for k in keys if k not in found)
        self.misses += len(missing)
        if missing:
            vecs = self.inner.embed([t for _, t in missing])
            with self._lock, self._db:
                self._db.executemany("INSERT OR REPLACE INTO emb VALUES (?, ?, ?)",
                                     [(self.name, k, v.astype(np.float32).tobytes()) for (k, _), v in zip(missing, vecs)])
            found.update((k, v) for (k, _), v in zip(missing, vecs))
        return np.stack([found[k] for k in keys]).astype(np.float32)


class VectorIndex:
    """Exact cosine search in numpy (in-memory backend). Qdrant backend: see storage/qdrant_store.py."""

    def __init__(self, embedder: Embedder) -> None:
        self.embedder = embedder
        self.ids: list[str] = []
        self.pos: dict[str, int] = {}
        self.meta: list[_Item] = []
        self._buf = np.zeros((1024, embedder.dim), dtype=np.float32)  # capacity-doubling buffer
        self.alive: list[bool] = []
        self._pending: dict[str, tuple[str, str, tuple[str, ...]]] = {}
        self.flush_at = 4096

    @property
    def mat(self) -> np.ndarray:
        self.flush()
        return self._buf[: len(self.ids)]

    def add_many(self, items: list[tuple[str, str, str, Iterable[str]]]) -> None:
        """items: (id, text, workspace_id, acl). Embedding is deferred and batched: items are queued and
        embedded together on the next read (or when the queue is large), so a remote embedder sees a few
        large requests instead of one request per entity/chunk."""
        for iid, text, ws, acl in items:
            if not text.strip():
                continue
            if iid in self.pos:
                self._drop(iid)
            self._pending[iid] = (text, ws, tuple(acl))
        if len(self._pending) >= self.flush_at:
            self.flush()

    def flush(self) -> None:
        if not self._pending:
            return
        pending, self._pending = self._pending, {}
        ids = list(pending)
        vecs = self.embedder.embed([pending[i][0] for i in ids])
        n0 = len(self.ids)
        need = n0 + len(ids)
        if need > len(self._buf):
            cap = max(need, 2 * len(self._buf))
            grown = np.zeros((cap, self._buf.shape[1]), dtype=np.float32)
            grown[:n0] = self._buf[:n0]
            self._buf = grown
        self._buf[n0:need] = vecs
        for iid in ids:
            _, ws, acl = pending[iid]
            self.pos[iid] = len(self.ids)
            self.ids.append(iid)
            self.meta.append(_Item(ws, acl))
            self.alive.append(True)

    def _drop(self, item_id: str) -> None:
        p = self.pos.pop(item_id, None)
        if p is not None:
            self.alive[p] = False

    def remove(self, item_id: str) -> None:
        self._pending.pop(item_id, None)
        self._drop(item_id)

    def vector(self, item_id: str) -> np.ndarray | None:
        self.flush()
        p = self.pos.get(item_id)
        return self.mat[p] if p is not None and self.alive[p] else None

    def search_vector(self, q: np.ndarray, k: int, principal: Principal) -> list[tuple[str, float]]:
        self.flush()
        if not self.ids:
            return []
        sims = self.mat @ q
        order = np.argsort(-sims)
        out: list[tuple[str, float]] = []
        for i in order:
            if not self.alive[i] or not principal.can_read(self.meta[i].workspace_id, self.meta[i].acl):
                continue
            out.append((self.ids[i], float(sims[i])))
            if len(out) >= k:
                break
        return out

    def search(self, query: str, k: int, principal: Principal) -> list[tuple[str, float]]:
        return self.search_vector(self.embedder.embed([query])[0], k, principal)


def reciprocal_rank_fusion(rankings: dict[str, list[tuple[str, float]]], k: int = 60,
                           weights: dict[str, float] | None = None) -> list[tuple[str, float, dict[str, int]]]:
    """Weighted RRF. Returns (id, fused_score, {retriever: rank}) — provenance of every candidate is kept."""
    fused: dict[str, float] = defaultdict(float)
    prov: dict[str, dict[str, int]] = defaultdict(dict)
    for name, ranking in rankings.items():
        w = (weights or {}).get(name, 1.0)
        for rank, (iid, _) in enumerate(ranking, start=1):
            fused[iid] += w / (k + rank)
            prov[iid][name] = rank
    return sorted(((i, s, prov[i]) for i, s in fused.items()), key=lambda x: (-x[1], x[0]))
