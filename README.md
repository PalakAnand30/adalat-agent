# Adalat Agent

[![CI](https://github.com/PalakAnand30/adalat-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/PalakAnand30/adalat-agent/actions/workflows/ci.yml)

**When does a tool-using legal research agent improve on single-shot RAG—and what does it cost?**

Adalat Agent searches Indian Supreme Court judgments, reads paragraphs and follows case
citations, then answers with paragraph-level evidence or abstains.

Built by **Palak Anand with AI-assisted coding using OpenAI Codex** for implementation,
debugging, tests and documentation. [Design decisions](DECISIONS.md) explain the tradeoffs.
**Research prototype, not legal advice.**

## Findings at a glance

Retrieval is the main observed bottleneck: BM25/hybrid Recall@8 falls from 100.0/80.0% on lexical lookup to 26.7/43.3% on answerable dev; gold was never retrieved in 9/9 S2 and 4/5 S4 dev false abstentions ([audit](#v11-retrieval-audit-and-replication)).

### Main results (v1.0)

| System | Overall correctness (%) [95% CI] | Answerable-only (%) [95% CI] | API USD/task | Mean steps | Input tokens/task |
| --- | --- | --- | --- | --- | --- |
| S1 | 33.3 [21.7, 44.2] | 13.3 [5.6, 21.1] | $0.000870 | 1.00 | 492 |
| S2 | 45.8 [32.5, 58.3] | 27.8 [15.6, 41.1] | $0.001575 | 1.00 | 1,339 |
| S3 | 17.5 [8.3, 27.5] | 5.6 [1.1, 12.2] | $0.000000 | 6.92 | 16,721 |
| S4 | 51.7 [39.2, 64.2] | 35.6 [23.3, 48.9] | $0.011536 | 5.18 | 12,788 |
| S5 | 46.7 [33.3, 59.2] | 28.9 [16.7, 42.2] | $0.010631 | 5.05 | 11,658 |

The 15 unanswerable questions lift overall correctness; answerable-only scores
show performance on the substantive research questions. Costs include recorded retry charges;
local API dollars exclude hardware and electricity. Full confidence intervals, latency
and citation/faithfulness metrics are in the
[report](results/report.md).

- **Over-abstention:** on answerable questions, S2 falsely abstained on
  **55.6 [42.2, 68.9]%**, versus
  **53.3 [37.8, 68.9]%** for S4.
- **Uncertain agent advantage:** S4–S2 correctness differs by **+5.8 [-1.7, +14.2] percentage points**;
  the interval includes zero.
- **Citation-following caveat:** S4 successfully used the citation tool for only
  **1 of 60** test questions, limiting what its ablation can establish.

## v1.1: retrieval audit and replication

- **Retrieval:** BM25/hybrid Recall@8 is 100.0/80.0% on lexical lookup (n=30), versus 26.7/43.3% on answerable dev (n=15).
- **False abstentions:** selected-hybrid dev gold was never retrieved in 9/9 S2 and 4/5 S4 false abstentions.
- **Replication:** paired S4 v1.1−v1.0 -3.4 [-9.3, +0.8] pp (n=59); v1.1 S4−S2 gap +2.5 [-6.0, +10.2] pp (n=59). Both intervals include zero.

**v1.1, configuration selected on dev after v1.0 results.** Original hybrid retained.

Test correctness: RAG 45.8% (n=60); agent 49.2% (n=59).[^unscored] [Full comparison](results/v1_1/test_evaluation/report.md).

[^unscored]: 1 of 120 answers unscored, not imputed; S4 mean over 60 questions bounded 48.3–50.0% (not a CI). [Details](results/v1_1/test_evaluation/report.md).

## Try it without API keys

Python 3.11 and [uv](https://docs.astral.sh/uv/) are required:

```sh
git clone https://github.com/PalakAnand30/adalat-agent.git
cd adalat-agent
uv sync --locked
uv run --locked adalat-agent demo --replay
```

Open the localhost URL printed by Gradio. Select a saved **dev** question and system,
then click **Replay saved answer** to view its answer, citations and tool actions.
Replay makes no new model calls. [Screenshots](docs/images/) show an answer and an abstention.
For live research, follow the [developer guide](BUILD_GUIDE.md).

## What is implemented

- A custom agent loop with five tools: search, bounded reading, citation following, case
  lookup and structured finish; Pydantic validation, bounded repair and step/token budgets.
- BM25 and sentence-transformer/FAISS retrieval combined with reciprocal rank fusion.
- Shared API and local Ollama model interfaces, response caching, cost admission checks,
  saved answers and public action traces; no LangChain/LangGraph agent abstractions.
- Automated scoring, paired bootstrap comparisons, failure analysis, reproducible pandas
  tables/matplotlib figures, a Gradio demo and CI checks.

## Methodology

The corpus contains **420 English judgments**, **11,267
paragraphs** and **431** paragraph-to-case citation links, focused on
bail/personal liberty and motor accident compensation. Source attribution and transformations
are recorded in [DATA_SOURCES.md](DATA_SOURCES.md).

The benchmark has **20 dev / 60 frozen test questions** covering facts, comparisons,
citation tracing and unanswerable controls. Settings were chosen on dev. The five systems are
**S1:** closed-book API, **S2:** hybrid RAG, **S3:** local `llama3.1:8b` agent,
**S4:** API `qwen/qwen3.8-27b` agent, and **S5:** S4 without citation following.

Correctness measures gold-point coverage; citations measure exact gold paragraph/document
overlap. Faithfulness excludes answers without factual claims. Intervals use
**1,000** question bootstrap resamples, seed
**42**, at **95%**
confidence; system differences are paired. Type comparisons are exploratory.
[All results and definitions](results/report.md) include costs, abstention and failure taxonomy.

## Evaluation provenance

Gold labels, calibration references and semantic failure review were produced using AI. No independent human validation was performed. Results describe an automated evaluation.

## Top limitations and future work

- Shared label/judge errors and a small focused benchmark limit generalization; confidence
  intervals do not capture systematic annotation error.
- Exact gold citations penalize valid alternatives; evidence exposure and diagnostic failure
  labels do not establish understanding or causation.
- The local/API comparison changes model family, backend and hardware together. Provider
  aliases and retry conditions limit timing comparisons.
- Dev retrieval audit found no setup fault; original hybrid retained.
  [Study](results/v1_1/retrieval_investigation.md).
  Next: independent annotations, better evidence visibility and repeated seeds.

## Reproduce

```sh
uv run --locked adalat-agent reproduce-publication
uv run --locked adalat-agent reproduce-publication --check
uv run --locked ruff check .
uv run --locked pytest
```

Saved prediction histories, judge decisions, frozen questions and evidence excerpts reproduce
all numerical tables without credentials, model weights or new inference. Initial dependency
installation needs package access; report reproduction disables HTTP. `--check` verifies text
and tables without rerendering platform-dependent figures. Reproduction checks arithmetic,
not independent label validity. [Frozen inputs](results/release/inputs/manifest.json) and
[machine-readable metrics](results/metrics.json) retain the original evaluation.

## Repository map

```text
configs/                 Corpus, retrieval, model and evaluation settings
src/adalat_agent/        Data pipeline, retrieval, tools, agent, baselines and model clients
  eval/                 Scoring, calibration, cost ledger and failure analysis
  reporting/            Reproducible tables, figures and documentation
  demo/                 Live research and saved dev replay
results/                Metrics, full report, charts and checksummed evidence
results/v1_1/           Development diagnostics, post-hoc comparison and optional review
scripts/                Data diagnostics and release/reproduction checks
tests/                  Unit/integration tests and small regression fixtures
```

Credentials, full PDFs, model weights and response caches stay local.
[Full report](results/report.md) · [Charts](results/charts/) ·
[Failure examples](results/error_examples.md) · [CV bullets](cv_bullets.md)
