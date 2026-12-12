"""Benchmark loaders.

HippoRAG 2 processed data (HF dataset ``osunlp/HippoRAG_2``):
  <name>_corpus.json : list of {"title", "text"}
  <name>.json        : queries in the native format of each dataset
     2Wiki / HotpotQA: "question", "supporting_facts" [[title, sent_id], ...] (or dict form)
     MuSiQue         : "question", "paragraphs" [{"title", "paragraph_text", "is_supporting"}, ...]
Gold passages are identified by title (HippoRAG builds gold docs as title + "\\n" + text).

Custom benchmark format (JSON list): {"id", "question", "gold_uris": [...], "answerable": bool,
  "type": "...", "reviewed": bool, "notes": "..."} — see research/evaluation_methodology.md §5.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field


class BenchQuery(BaseModel):
    id: str
    question: str
    gold: set[str]  # gold passage keys (titles for HippoRAG data, uris for custom)
    answerable: bool = True
    qtype: str = ""
    answer: str | None = None
    meta: dict = Field(default_factory=dict)


class Passage(BaseModel):
    key: str
    text: str


def load_hipporag_corpus(path: str | Path) -> list[Passage]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out: list[Passage] = []
    seen: dict[str, int] = {}
    for d in data:
        title = d["title"]
        if title in seen:  # duplicate titles: keep distinct keys, gold matching uses the base title
            seen[title] += 1
            key = f"{title}#{seen[title]}"
        else:
            seen[title] = 0
            key = title
        out.append(Passage(key=key, text=f"{title}\n{d['text']}"))
    return out


def load_hipporag_queries(path: str | Path, limit: int | None = None) -> list[BenchQuery]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out: list[BenchQuery] = []
    for i, d in enumerate(data):
        if "paragraphs" in d:  # MuSiQue
            gold = {p["title"] for p in d["paragraphs"] if p.get("is_supporting")}
            answerable = d.get("answerable", True)
        else:
            sf = d.get("supporting_facts", [])
            if isinstance(sf, dict):
                gold = set(sf.get("title", []))
            else:
                gold = {x[0] for x in sf}
            answerable = True
        out.append(BenchQuery(id=str(d.get("id", d.get("_id", i))), question=d["question"], gold=gold,
                              answerable=answerable, qtype=str(d.get("type", "")), answer=d.get("answer")))
        if limit and len(out) >= limit:
            break
    return out


def load_custom(path: str | Path) -> list[BenchQuery]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [BenchQuery(id=d["id"], question=d["question"], gold=set(d.get("gold_uris", [])),
                       answerable=d.get("answerable", True), qtype=d.get("type", ""),
                       meta={"reviewed": d.get("reviewed", False)}) for d in data]
