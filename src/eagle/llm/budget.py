"""Hard spending cap for LLM calls, kept on disk so it holds across runs, threads and processes.

``MeteredProvider`` sits between the response cache and the real provider, so cached answers are free and
every network call is charged. Before a call it reserves the most that call could cost; if that would pass
the limit the call is refused. Afterwards the reservation is replaced by the cost of the tokens the provider
reported. If the outcome is unknown (timeout, dropped connection) the whole reservation stays charged.

The amounts are computed from prices you supply, not read from a bill: they are an estimate, and they are
only as right as those prices and the exchange rate.
"""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

from eagle.llm.base import BudgetExceeded


class CostCapReached(BudgetExceeded):
    pass


@dataclass(frozen=True)
class Prices:
    input_usd_per_m: float
    output_usd_per_m: float
    inr_per_usd: float = 88.0

    def inr(self, prompt_tokens: int, completion_tokens: int) -> float:
        return (prompt_tokens * self.input_usd_per_m + completion_tokens * self.output_usd_per_m) / 1e6 * self.inr_per_usd


class SpendLedger:
    def __init__(self, path: str | Path, name: str, limit_inr: float) -> None:
        if limit_inr <= 0:
            raise ValueError("limit_inr must be positive")
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.name, self.limit = name, float(limit_inr)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None, timeout=30)
        self._db.execute("CREATE TABLE IF NOT EXISTS spend (id INTEGER PRIMARY KEY, name TEXT, inr REAL, "
                         "prompt_tokens INTEGER, completion_tokens INTEGER, state TEXT)")

    def spent(self) -> float:
        with self._lock:
            return self._spent()

    def _spent(self) -> float:
        return float(self._db.execute("SELECT COALESCE(SUM(inr), 0) FROM spend WHERE name = ?", (self.name,)).fetchone()[0])

    def reserve(self, inr: float) -> int:
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")  # check and insert as one step, also across processes
            try:
                spent = self._spent()
                if spent + inr > self.limit:
                    raise CostCapReached(f"spending cap for '{self.name}': ₹{spent:.2f} used of ₹{self.limit:.2f}; "
                                         f"the next call could cost ₹{inr:.2f}")
                rid = self._db.execute("INSERT INTO spend (name, inr, prompt_tokens, completion_tokens, state) "
                                       "VALUES (?, ?, 0, 0, 'reserved')", (self.name, inr)).lastrowid
                self._db.execute("COMMIT")
                return int(rid)
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

    def settle(self, rid: int, inr: float, prompt_tokens: int = 0, completion_tokens: int = 0) -> None:
        with self._lock:
            self._db.execute("UPDATE spend SET inr = ?, prompt_tokens = ?, completion_tokens = ?, state = 'settled' "
                             "WHERE id = ?", (inr, prompt_tokens, completion_tokens, rid))


class MeteredProvider:
    def __init__(self, inner, ledger: SpendLedger, prices: Prices) -> None:
        self.inner, self.ledger, self.prices = inner, ledger, prices
        self.name = inner.name
        if not hasattr(inner, "last_usage"):
            raise ValueError(f"provider {inner.name} does not report token usage, so its cost cannot be capped")

    @property
    def usage(self) -> dict:
        return getattr(self.inner, "usage", {})

    def complete(self, system: str, user: str, *, max_tokens: int = 2000) -> str:
        from eagle.llm.providers import ProviderConfigError, ProviderRequestError

        # a token is at least one byte, so the byte count can never be below the real prompt size
        worst = self.prices.inr(len((system + user).encode("utf-8")) + 100, max_tokens)
        rid = self.ledger.reserve(worst)
        self.inner.last_usage.value = None
        try:
            return self.inner.complete(system, user, max_tokens=max_tokens)
        except (ProviderConfigError, ProviderRequestError):
            self.ledger.settle(rid, 0.0)  # rejected before any tokens were generated
            raise
        finally:
            used = self.inner.last_usage.value  # also set when the call was billed but its answer was unusable
            if used and sum(used) > 0:
                self.ledger.settle(rid, self.prices.inr(*used), *used)
