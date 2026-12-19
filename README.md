<div align="center">

# 🦅 EAGLE

### Evidence-Aware Graph Learning & Exploration

**Search that shows its proof, tells you what is missing, and refuses to hide contradictions.**

![Python](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)
![Tests](https://img.shields.io/badge/tests-158_passing-0aac23)
![Offline](https://img.shields.io/badge/runs-fully_offline-257de0)
![Status](https://img.shields.io/badge/status-research_MVP-f2a600)
[![License](https://img.shields.io/badge/license-PolyForm_Strict_1.0.0-6a4ce2)](LICENSE.md)

[See it work](#-see-it-work) · [Why it matters](#-why-it-matters) · [How it works](#-how-it-works) · [Benchmarks](#-benchmarks) · [Quick start](#-quick-start) · [API](#-api)

</div>

---

Ask most AI search tools a question and you get an answer that *sounds* right. You can't tell whether the evidence
was complete, whether two documents disagreed, or whether the tool found nothing and guessed.

**EAGLE turns your documents, spreadsheets and code into a knowledge graph where every fact points back to its exact
source.** Then it retrieves the evidence for your question and is honest about how good that evidence is.

## 👀 See it work

The sample project in this repo has a bug that real companies have every day: a document and a spreadsheet disagree.
Ask about it:

```bash
eagle ask --path tests/fixtures/corpus "What is the latency of the Query Engine?"
```

```text
STATUS: partial
  [conflicting] value of 'latency' for Query Engine — conflicting values for latency: ['120 ms', '95 ms']

EVIDENCE:
[1] (corpus/architecture.md — L12)   The latency of Query Engine is 120 ms.
[2] (corpus/metrics.csv — A2:C2)     Component: Query Engine; latency: 95 ms; owner: Team Atlas

CONTRADICTIONS (unresolved, do not pick one silently):
- Query Engine / latency: ['95 ms', '120 ms']   metrics.csv — B2  ·  architecture.md — L12
```

A typical tool would return one of those numbers with full confidence. EAGLE gives you both, down to the **line and the
spreadsheet cell**, and won't pretend the question is settled. It can also connect facts that no single document states:

```text
"How is the Ingest Service related to the Platform Cluster?"

Ingest Service ──depends on──▶ Message Queue ──part of──▶ Platform Cluster
     (architecture.md, L7-8)                  (deployment.md, L5-6)
```

<sub>Both examples are condensed from real output. They run on your machine with no API key and no network.</sub>

## 💡 Why it matters

| The question you should be asking | Typical document search | EAGLE |
|---|---|---|
| **Where did this come from?** | A file name, perhaps | Exact quote with page, line, cell or code symbol, and document version |
| **Why was this passage chosen?** | A similarity score | Written reasons for every passage |
| **Is anything missing?** | Silence | A checklist of what the question needs: satisfied, partial, missing or conflicting |
| **Do my sources disagree?** | One is picked silently | Both are shown, with citations |
| **Is there enough evidence?** | It answers anyway | `answerable`, `partial` or `insufficient_evidence` |
| **May this user see it?** | Often filtered afterwards | Permissions are applied inside search and graph traversal, before a model sees any text |

**Where it helps**

- 🏢 **Company knowledge** – answers spread over wikis, sheets and PDFs, with disagreements brought to light
- 🧑‍💻 **Codebases** – how classes, functions and docs connect, cited to the line
- 🔬 **Research and analysis** – questions that chain several facts, with a trail you can check
- ⚖️ **Audit and compliance** – places where "trust me" is not an answer
- 🤖 **AI assistants and agents** – clean, cited context, plus a signal for when *not* to answer

## ⚙️ How it works

```mermaid
flowchart LR
    A["📄 Documents<br/>MD · PDF · HTML · TXT"] --> C
    B["📊 Sheets and code<br/>CSV · XLSX · Python"] --> C
    C["Structure-aware<br/>parsing"] --> D["🕸️ Knowledge graph<br/>every fact has evidence"]
    C --> E["🔎 Keyword + vector<br/>index"]
    Q(["❓ Question"]) --> F
    D --> F["🦅 AER<br/>Adaptive Evidence Retrieval"]
    E --> F
    F --> G["✅ Evidence with citations<br/>🧩 What is missing<br/>⚡ What conflicts"]
```

**AER**, the retrieval engine, works out what a question needs, searches, follows connections, checks its own coverage
and reports the result. It has three modes:

| Mode | What happens | Model calls | Typical time | Best for |
|---|---|---|---|---|
| **Default** | Keyword + vector search, graph, and following one "hop" (*film → its director → birthplace*) | none | under 1 s | Everyday use, private or offline setups |
| **One-call pick** | A model chooses the useful passages from the top 20 | 1 | about 2 s | Cleaner context at very low cost |
| **Question splitting** | A model breaks the question into steps, searches each one, then picks | several | about 9 s | Hard questions that chain several facts |

The two model-assisted modes cost about **$0.0004** and **$0.0007** per question in our runs (estimated from token
counts), under a **hard spending cap**. When the cap is reached or the model fails, the default mode answers instead.

## 📊 Benchmarks

We tested EAGLE on three public multi-hop benchmarks, where an answer needs facts from two to four different passages.
Every run is logged, the negative results included, and the main comparisons have paired significance tests.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/retrieval-dark.svg">
  <img alt="Bar charts of evidence recall and irrelevant context on MuSiQue, HotpotQA and 2WikiMultiHopQA" src="docs/assets/retrieval-light.svg" width="100%">
</picture>

### Does it find the right evidence?

Share of the needed passages found in the top 5 results (recall@5), 100 questions per dataset:

| Dataset | Vector search | Hybrid search | EAGLE default | EAGLE one-call pick | **EAGLE question splitting** |
|---|---|---|---|---|---|
| **MuSiQue** (2–4 steps, hardest) | 0.518 | 0.478 | 0.515 | 0.632 | **0.784** |
| **HotpotQA** (2 steps) | 0.820 | 0.840 | 0.825 | 0.925 | **0.965** |
| **2WikiMultiHopQA** (2+ steps) | 0.695 | 0.710 | 0.865 | 0.770 | **0.950** |

On MuSiQue, splitting found **51% more of the needed evidence** than vector search (+0.266, 95% CI +0.213 to +0.321),
while the irrelevant share of the context fell from 89% to 25%.

### Does that lead to better answers?

The same model answered 300 questions using the passages each system chose:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/answers-dark.svg">
  <img alt="Bar chart of answer F1 by system over 300 questions" src="docs/assets/answers-light.svg" width="100%">
</picture>

| System | Exact match | F1 | Confidently wrong |
|---|---|---|---|
| Model alone, no documents | 0.42 | 0.529 | 32% |
| Hybrid search | 0.43 | 0.523 | 13% |
| EAGLE one-call pick | 0.45 | 0.530 | 12% |
| **EAGLE question splitting** | **0.57** | **0.669** | 12% |

### Does it work on documents the model has never seen?

Public benchmarks may be in a model's training data, so we also used 33 private documents and 50 questions:

| System | Exactly right (of 42 answerable) | Declined (of 8 unanswerable) |
|---|---|---|
| Model alone | 5 | 7 |
| Hybrid search | 33 | 8 |
| EAGLE one-call pick | 37 | 8 |
| **EAGLE question splitting** | **40** | 8 |

With any of the search systems, **nothing was made up** for the questions that had no answer.

### 🔍 The fine print

We would rather you trust these numbers than be dazzled by them.

- **The graph is not what makes splitting win.** With splitting on, our lightweight graph added no recall and slightly hurt
  the top ranking, so it no longer ranks passages there. It still supplies the coverage check, facts and contradictions.
- **The default mode is not a universal upgrade.** It is far better than vector search on 2WikiMultiHopQA, but only ties it
  on recall for MuSiQue and HotpotQA, where its top results are ordered worse than hybrid search.
- **Some of the answer gain comes from questions the model half-knew.** On the 114 questions it could not answer from
  memory, splitting scored 0.460 against 0.390 for hybrid, which is just short of statistical significance.
- **The private test is small.** An earlier run on it exposed a bug in how tables were read. These are the scores after the
  fix, on the same questions: 34 → 40 for splitting, 36 → 37 for the pick, 31 → 33 for hybrid.
- **Not compared yet** with GraphRAG, LightRAG or HippoRAG. The held-out 2WikiMultiHopQA questions (200–999) are unused.
- **Measured with the graph on.** The splitting scores for retrieval come from just before we switched graph ranking off. With it
  off, recall@5 was the same on HotpotQA (0.965) and slightly higher on 2WikiMultiHopQA (0.960).
- **One answer model**, 100 questions per dataset. Part of 2WikiMultiHopQA was also used while developing the default mode.

Every run, including the failures: **[experiment log](research/EXPERIMENT_LOG.md)** · raw per-question results:
**[evaluation/reports](evaluation/reports)**

<details>
<summary><b>Run the benchmarks yourself</b></summary>

Download the [HippoRAG 2 datasets](https://huggingface.co/datasets/osunlp/HippoRAG_2) into `data/hipporag2/`, then:

```bash
eagle eval --corpus data/hipporag2/2wikimultihopqa_corpus.json \
           --queries data/hipporag2/2wikimultihopqa.json --limit 200 --out evaluation/reports/my_run
```

This uses the offline defaults. The published numbers use `text-embedding-3-small` and `gpt-6-luna`: set both up in
`.env`, then add `--models env` and a cap such as `--split-budget-inr 25`. Those runs cost money. The charts above are
drawn from the saved results by `python evaluation/make_charts.py`.

</details>

## 🚀 Quick start

```bash
git clone https://github.com/NA-V10/EAGLE-Evidence-Aware-Graph-Learning-Exploration.git
cd EAGLE-Evidence-Aware-Graph-Learning-Exploration

python -m venv .venv
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -e ".[dev]"

pytest                            # no API keys or services needed
eagle ask --path path/to/your/docs "Your question here"
```

Everything works offline out of the box, with a simple word-based embedder. For the best quality, copy
[.env.example](.env.example) to `.env` and add an embedding model and an LLM. `.env` is git-ignored; keep your keys there.

## 🔌 API

```bash
uvicorn eagle.api.app:app
```

```bash
# add a document
curl -X POST "localhost:8000/v1/workspaces/demo/documents?filename=notes.md" --data-binary @notes.md

# ask
curl -X POST localhost:8000/v1/workspaces/demo/retrieve \
     -H "Content-Type: application/json" -d '{"query": "Who maintains the Platform Cluster?"}'
```

Add `"pick_passages": true` or `"split_questions": true` to use a model. Each has to be switched on in `.env`, with prices
and a spending cap, or the server refuses to start. API keys, separate workspaces, per-document permissions, rate limits and
upload limits are built in.

## 🛡️ Built to be trusted

- **Documents are data, never instructions.** Uploaded text goes to models marked as untrusted, and nothing in it is executed.
- **Quotes are verified.** A fact extracted by a model is dropped if its quote isn't in the source.
- **No silent merging.** Uncertain matches between names become proposals for a person to approve.
- **Spending can't run away.** The cap is kept on disk and checked before every model call.

## 🧭 Status and roadmap

EAGLE is a **research MVP**: tested and measured, but not production-ready.

| Ready | Not yet |
|---|---|
| Markdown, PDF text, HTML, TXT, CSV, XLSX, Python code | Word files, scanned PDFs, PDF tables |
| Evidence, coverage and contradiction reports | **Saved storage: the API forgets documents on restart** |
| CLI and HTTP API with permissions | Web interface |
| Reproducible evaluation with significance tests | Comparison with other graph-based systems |

Details: [implementation status](docs/IMPLEMENTATION_STATUS.md) · [roadmap](docs/ROADMAP.md)

## 📚 Learn more

| | |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | How the parts fit together |
| [Design decisions](docs/DECISIONS.md) | 24 records of what was chosen, why, and on what evidence |
| [Experiment log](research/EXPERIMENT_LOG.md) | Every run, including the ones that failed |
| [Literature review](research/literature_review.md) | The research behind EAGLE |

## License and citation

EAGLE is original research, shared so that people can use it, test it and learn from it. It is **source-available, not
open source**, under the [PolyForm Strict License 1.0.0](LICENSE.md). In short (the license text is what counts):

| You may | You need written permission to |
|---|---|
| ✅ Run it for research, study, teaching or personal projects | ❌ Use it commercially |
| ✅ Use it inside a school, non-profit, public research or government organization | ❌ Publish or share copies of it, in whole or in part |
| ✅ Cite it, and quote it as far as fair use allows | ❌ Change it or build new works on its code |

**Need something more?** [Open an issue](https://github.com/NA-V10/EAGLE-Evidence-Aware-Graph-Learning-Exploration/issues)
to ask about commercial use, collaboration or contributions.

If EAGLE helps your work, please cite it. GitHub's "Cite this repository" button uses [CITATION.cff](CITATION.cff).

<sub>Questions and answers from MuSiQue, HotpotQA and 2WikiMultiHopQA in the evaluation reports belong to their authors and
keep their original licenses. So do EAGLE's dependencies.</sub>
