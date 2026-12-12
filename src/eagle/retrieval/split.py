"""LLM question splitting for AER: turn a nested question into ordered search steps, and read a short
answer for each step from the passages found.

The model only steers the search. Its answers become search text for the next step, capped in length and
flattened to one line, and are never stored as facts. Passages are passed as untrusted data.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from eagle.llm.base import StructuredLLM, wrap_data

_REF = re.compile(r"#(\d+)")
MAX_ANSWER_CHARS = 120
MAX_PASSAGE_CHARS = 1500

_SPLIT = """Split a question into the fewest simple lookups needed to answer it, in the order they must be done.
Each step asks for ONE fact about ONE thing, as a short self-contained question. When a step needs the answer of
an earlier step, write #1, #2, ... in its place. Keep names exactly as written. Do not answer anything and do not
use your own knowledge to replace a description with a name. If one lookup is enough, return one step.
Example: "Where was the wife of the director of Film X born?" ->
["Who directed Film X?", "Who is the wife of #1?", "Where was #2 born?"]
Example: "Are A and B from the same country?" -> ["What country is A from?", "What country is B from?"]"""

_READ = """Answer the question using only the numbered passages. Give the shortest exact answer (a name, place, date or
number), copied from the passages. List the numbers of the passages that support it: normally one, never more than
two. If the passages do not contain the answer, return an empty answer and an empty list."""


_PICK = """Choose the numbered passages needed to answer the question. It may need several facts from different
passages, so include every passage that supplies a needed fact, most useful first, at most five. Do not use your
own knowledge. If none helps, return an empty list."""


class _Steps(BaseModel):
    steps: list[str] = Field(min_length=1)


class _Answer(BaseModel):
    answer: str = ""
    passages: list[int] = Field(default_factory=list)


class _Picked(BaseModel):
    passages: list[int] = Field(default_factory=list)


class QuestionSplitter:
    def __init__(self, llm: StructuredLLM) -> None:
        self.llm = llm

    def split(self, question: str, max_steps: int) -> list[str]:
        r = self.llm.generate(_Steps, f"{_SPLIT}\nUse at most {max_steps} steps.", f"Question: {question}")
        return [s.strip() for s in r.steps if s.strip()][:max_steps]

    @staticmethod
    def fill(step: str, answers: list[str]) -> str | None:
        """Replace #n with the n-th answer; None if that answer is missing (or is not an earlier step)."""
        refs = [int(m) for m in _REF.findall(step)]
        if any(not 1 <= r <= len(answers) or not answers[r - 1] for r in refs):
            return None
        return _REF.sub(lambda m: answers[int(m.group(1)) - 1], step)

    def read(self, question: str, passages: list[str]) -> tuple[str, list[int]]:
        """(answer, 0-based indices of supporting passages); ("", []) when the passages do not say."""
        if not passages:
            return "", []
        body = "\n\n".join(f"[{i}] {p[:MAX_PASSAGE_CHARS]}" for i, p in enumerate(passages, 1))
        r = self.llm.generate(_Answer, _READ, f"Question: {question}\n\nPassages:\n{wrap_data(body)}")
        answer = " ".join(r.answer.split())[:MAX_ANSWER_CHARS]
        if not answer:
            return "", []
        return answer, [i - 1 for i in dict.fromkeys(r.passages) if 1 <= i <= len(passages)][:2]

    def pick(self, question: str, passages: list[str]) -> list[int]:
        """Evaluation control: the same model chooses passages in one call, without splitting the question."""
        body = "\n\n".join(f"[{i}] {p[:MAX_PASSAGE_CHARS]}" for i, p in enumerate(passages, 1))
        r = self.llm.generate(_Picked, _PICK, f"Question: {question}\n\nPassages:\n{wrap_data(body)}")
        return [i - 1 for i in dict.fromkeys(r.passages) if 1 <= i <= len(passages)][:5]
