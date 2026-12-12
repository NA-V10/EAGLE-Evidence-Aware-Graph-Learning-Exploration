"""Concrete providers over plain HTTP (httpx), so no vendor SDK is a hard dependency.

- OpenAICompatibleProvider: any /v1/chat/completions endpoint (OpenAI, vLLM, Ollama, LM Studio, ...).
- AnthropicProvider: Anthropic Messages API.
- CachedProvider: persistent response cache around any provider (reruns cost nothing).

Error policy: auth/config problems (401/403/404, unknown model) raise ``ProviderConfigError``, which is NOT
an ``LLMError``, so extraction does not swallow it chunk by chunk; the run stops with a clear message.
Per-call problems (bad output, exhausted retries on 429/5xx) raise ``LLMError`` and are recorded as warnings.
Error messages include the response body (truncated) but never request headers, so keys are not leaked.
"""

from __future__ import annotations

import hashlib
import threading
import time
from pathlib import Path

from eagle.llm.base import LLMError


class ProviderConfigError(RuntimeError):
    """Credentials, model name or endpoint are wrong. Not retried; not swallowed."""


class ProviderRequestError(LLMError):
    """The provider rejected this request (HTTP 400). Carries the body so callers can adapt parameters."""

    def __init__(self, status: int, body: str) -> None:
        super().__init__(f"HTTP {status}: {body[:500]}")
        self.status, self.body = status, body


_RETRY_STATUS = (408, 409, 429, 500, 502, 503, 504, 529)


def post_json(url: str, headers: dict, payload: dict, timeout: float, retries: int = 3) -> dict:
    import httpx

    delay = 1.0
    for attempt in range(retries):
        try:
            r = httpx.post(url, headers=headers, json=payload, timeout=timeout)
        except httpx.TransportError as e:
            if attempt == retries - 1:
                raise LLMError(f"transport error calling {url}: {e}") from e
            time.sleep(delay)
            delay *= 2
            continue
        if r.status_code in _RETRY_STATUS and attempt < retries - 1:
            ra = r.headers.get("retry-after")
            time.sleep(min(60.0, float(ra)) if ra and ra.replace(".", "", 1).isdigit() else delay)
            delay *= 2
            continue
        if r.status_code in (401, 403):
            raise ProviderConfigError(f"{url}: HTTP {r.status_code} (check the API key in .env): {r.text[:300]}")
        if r.status_code == 404:
            raise ProviderConfigError(f"{url}: HTTP 404 (check base URL / model name): {r.text[:300]}")
        if r.status_code == 400:
            raise ProviderRequestError(400, r.text)
        if r.status_code >= 400:
            raise LLMError(f"{url}: HTTP {r.status_code}: {r.text[:300]}")
        return r.json()
    raise LLMError("unreachable")


def _error_fields(body: str) -> tuple[str | None, str | None]:
    """(param, code) from an OpenAI-style error body, if present."""
    import json

    try:
        err = json.loads(body).get("error") or {}
        return (err.get("param") if isinstance(err, dict) else None), (err.get("code") if isinstance(err, dict) else None)
    except (ValueError, AttributeError):
        return None, None


# backwards-compatible alias
_post = post_json


class OpenAICompatibleProvider:
    """Chat Completions. Adapts to newer OpenAI models: if the server rejects ``max_tokens`` it switches to
    ``max_completion_tokens``; if it rejects a custom ``temperature`` it drops it (model default).
    The adaptation is remembered for the rest of the process."""

    def __init__(self, model: str, api_key: str | None, base_url: str = "https://api.openai.com/v1",
                 timeout: float = 120.0, reasoning_effort: str | None = None) -> None:
        self.name = f"openai_compatible:{model}"
        self.reasoning_effort = reasoning_effort or None  # dropped automatically if the model rejects it
        self.model, self.api_key, self.base_url, self.timeout = model, api_key, base_url.rstrip("/"), timeout
        official = "api.openai.com" in self.base_url
        self._token_param = "max_completion_tokens" if official else "max_tokens"
        self._send_temperature = True
        self.usage = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
        self._usage_lock = threading.Lock()
        self.last_usage = threading.local()  # .value = (prompt, completion) tokens of this thread's last call

    def complete(self, system: str, user: str, *, max_tokens: int = 2000) -> str:
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        for _ in range(3):
            payload: dict = {"model": self.model, self._token_param: max_tokens,
                             "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            if self._send_temperature:
                payload["temperature"] = 0
            if self.reasoning_effort:
                payload["reasoning_effort"] = self.reasoning_effort
            try:
                data = post_json(f"{self.base_url}/chat/completions", headers, payload, self.timeout)
            except ProviderRequestError as e:
                # Decide from what THIS request sent: with concurrent callers another thread may already have
                # adapted the shared settings while this request was in flight.
                param, code = _error_fields(e.body)
                if param == "temperature" or (param is None and "temperature" in e.body.lower()):
                    if "temperature" in payload:
                        self._send_temperature = False
                        continue
                tp = "max_tokens" if "max_tokens" in payload else "max_completion_tokens"
                if param == tp or (param is None and f"'{tp}'" in e.body):
                    self._token_param = "max_completion_tokens" if tp == "max_tokens" else "max_tokens"
                    continue
                if param == "reasoning_effort" and "reasoning_effort" in payload:
                    self.reasoning_effort = None
                    continue
                if param == "model" or code == "model_not_found":
                    raise ProviderConfigError(f"model '{self.model}' rejected: {e.body[:300]}") from e
                raise
            u = data.get("usage") or {}
            with self._usage_lock:
                self.usage["calls"] += 1
                self.usage["prompt_tokens"] += int(u.get("prompt_tokens", 0))
                self.usage["completion_tokens"] += int(u.get("completion_tokens", 0))
            self.last_usage.value = (int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0)))
            choice = data["choices"][0]
            content = choice["message"].get("content") or ""
            if not content.strip():
                # typically finish_reason=length: the output cap was spent on hidden reasoning. Raising (not
                # returning "") lets the caller retry and keeps the empty answer out of the cache.
                raise LLMError(f"empty completion (finish_reason={choice.get('finish_reason')})")
            return content
        raise LLMError("could not find accepted request parameters for this model")


class AnthropicProvider:
    def __init__(self, model: str, api_key: str, base_url: str = "https://api.anthropic.com",
                 timeout: float = 120.0) -> None:
        self.name = f"anthropic:{model}"
        self.model, self.api_key, self.base_url, self.timeout = model, api_key, base_url.rstrip("/"), timeout
        self.usage = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
        self.last_usage = threading.local()

    def complete(self, system: str, user: str, *, max_tokens: int = 2000) -> str:
        data = post_json(f"{self.base_url}/v1/messages",
                         {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
                         {"model": self.model, "max_tokens": max_tokens, "system": system,
                          "messages": [{"role": "user", "content": user}]}, self.timeout)
        u = data.get("usage") or {}
        self.usage["calls"] += 1
        self.usage["prompt_tokens"] += int(u.get("input_tokens", 0))
        self.usage["completion_tokens"] += int(u.get("output_tokens", 0))
        self.last_usage.value = (int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0)))
        return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")


class CachedProvider:
    """Persistent completion cache keyed by sha256(model, system, user, max_tokens). Stores only the hash
    of the prompt and the response text."""

    def __init__(self, inner, path: str | Path) -> None:
        import sqlite3

        self.inner = inner
        self.name = inner.name
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS llm (h TEXT PRIMARY KEY, out TEXT)")
        self._lock = threading.Lock()  # one sqlite connection shared by extraction threads
        self.hits = self.misses = 0

    @property
    def usage(self) -> dict:
        return getattr(self.inner, "usage", {})

    def complete(self, system: str, user: str, *, max_tokens: int = 2000) -> str:
        h = hashlib.sha256("\x1f".join([self.name, system, user, str(max_tokens)]).encode("utf-8")).hexdigest()
        with self._lock:
            row = self._db.execute("SELECT out FROM llm WHERE h = ?", (h,)).fetchone()
            if row is not None:
                self.hits += 1
                return row[0]
            self.misses += 1
        out = self.inner.complete(system, user, max_tokens=max_tokens)  # network call outside the lock
        with self._lock, self._db:
            self._db.execute("INSERT OR REPLACE INTO llm VALUES (?, ?)", (h, out))
        return out
