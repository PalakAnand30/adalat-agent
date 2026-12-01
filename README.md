# Adalat Agent

[![CI](https://github.com/PalakAnand30/adalat-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/PalakAnand30/adalat-agent/actions/workflows/ci.yml)

**When does a tool-using legal research agent improve on plain RAG—and what does it cost?**

Adalat Agent researches Indian Supreme Court judgments by searching paragraphs, reading
cases and following citations. It returns paragraph-level evidence or abstains when the
corpus cannot support an answer. The main deliverable is a reproducible evaluation of
closed-book generation, single-shot RAG and agents using local and API models.

**Built by Palak Anand with AI-assisted coding using OpenAI Codex.** AI assistance was used
for implementation, debugging, tests and documentation. The design rationale is recorded
in [DECISIONS.md](DECISIONS.md); evaluation provenance is disclosed below.

**Research prototype, not legal advice.**

## Findings at a glance

- The API agent (S4) achieved **51.7 [39.2, 64.2]% gold-point correctness**.
- Compared with single-shot RAG, its paired difference was **+5.8 [-1.7, +14.2] percentage points**.
  The interval includes zero: this experiment does **not** establish an overall advantage
  for the agent over RAG.
- Compared with closed-book generation, the paired difference was
  **+18.3 [+6.7, +30.8] percentage points**.
  The local agent performed worse than the API agent.
- Mean known API generation cost was **$0.011536/task**
  for S4 versus **$0.001575/task** for RAG,
  including recorded retries.
- Citation following was successfully used in only **1 of 60** S4 test episodes.
  The ablation does not isolate the benefit of actually following citation links.

Brackets show bootstrap confidence intervals. See the [full report](results/report.md),
[failure examples](results/error_examples.md) and [machine-readable metrics](results/metrics.json).

## Try it without API keys

Python 3.11 and [uv](https://docs.astral.sh/uv/) are required:

```sh
git clone https://github.com/PalakAnand30/adalat-agent.git
cd adalat-agent
uv sync --locked
uv run --locked adalat-agent demo --replay
```

Open the localhost URL printed by Gradio. Select a saved **dev** question and system,
then click **Replay saved answer** to inspect its answer, citations and public tool actions.
Replay shows recorded behavior and historical usage; it makes no new model calls.

![Saved answer, cited paragraph and tool actions](docs/images/demo_answer.png)

<details>
<summary>See an abstention example</summary>

![Saved abstention](docs/images/demo_abstention.png)

</details>

To ask new questions, rebuild the full corpus/index and configure the model backends
using [BUILD_GUIDE.md](BUILD_GUIDE.md). Live inference has separate API and hardware costs.

## What is implemented

- A custom agent loop with structured tool calls, Pydantic validation, bounded steps/tokens,
  one validation-repair attempt, forced termination and evidence-based abstention.
- Hybrid retrieval using BM25, sentence-transformer embeddings, FAISS and reciprocal rank fusion.
- A shared model interface for a Groq-compatible API and a local Ollama model,
  with response caching.
- Append-only prediction histories, public action traces, fixed settings, frozen test hashes,
  cost admission checks and resumable evaluation.
- Automated scoring, question-level bootstrap intervals, paired comparisons and diagnostic
  failure attribution; pandas tables and matplotlib charts reproduce from saved files.
- A Gradio demo and GitHub Actions for lint, tests and report reproducibility.

The agent loop is implemented directly, without LangChain or LangGraph agent abstractions.

```mermaid
flowchart LR
    Q[Research question] --> S[Shared system interface]
    S --> CB[Closed-book model]
    S --> RAG[Single-shot RAG]
    S --> A[Agent loop]
    A --> T[Search / read / citations / lookup]
    RAG --> C[Hybrid paragraph index]
    T --> C
    C --> J[Supreme Court corpus]
    CB --> F[Structured answer or abstention]
    RAG --> F
    A --> F
    F --> E[Saved predictions and evaluation]
```

The five tools are `search_judgments`, `read_document`, `get_citations`, `lookup_case` and `finish`.

## Evaluation methodology

**Corpus.** 420 English judgments dated
2010–2024,
focused on bail/personal liberty and motor accident compensation. Processing produced
11,267 stable paragraphs and
431 paragraph-to-case citation links.
Judgments come from Dattam Labs' AWS Open Data dataset under CC BY 4.0;
[DATA_SOURCES.md](DATA_SOURCES.md) records attribution, source keys and transformations.

**Questions.** 20 dev and 60 frozen test questions cover single-document facts,
multi-document comparisons, citation tracing and unanswerable controls. Prompt/settings
decisions used dev only. The frozen test SHA-256 is recorded in the
[input manifest](results/release/inputs/manifest.json) and checked during reproduction.
All 5 systems use the same corpus, answer format and scoring definitions.

| System | Condition |
| --- | --- |
| S1 | Closed-book API model; no retrieval |
| S2 | Single-shot hybrid RAG with the API model |
| S3 | Agent with local `llama3.1:8b` |
| S4 | Agent with API `qwen/qwen3.8-27b` |
| S5 | S4 with `get_citations` disabled |

**Scoring.** Correctness measures the fraction of gold answer points covered. Citation metrics
measure exact gold paragraph/document overlap on answerable questions. Faithfulness measures
supported factual claims, excluding answers without factual claims. Separate abstention metrics
distinguish correct refusals from false abstention. Trajectory metrics measure valid calls,
repetition and exhausted budgets. Cost comes from the recorded ledger; latency sums active
attempt execution and excludes idle waits.

Intervals use **1,000 question bootstrap resamples**, seed
**42**, at
**95%** confidence.
System differences use paired questions. Type comparisons are exploratory and unadjusted for
multiple comparisons. Generation model identities and revisions are recorded in the report.

## Results

| System | Correctness (%) [95% CI] | Citation precision (%) [95% CI] | Faithfulness (%) [95% CI] | API USD/task | p50 active seconds |
| --- | --- | --- | --- | --- | --- |
| S1 | 33.3 [21.7, 44.2] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | $0.000870 | 0.64 |
| S2 | 45.8 [32.5, 58.3] | 24.4 [12.2, 36.7] | 76.0 [60.0, 90.0] | $0.001575 | 0.72 |
| S3 | 17.5 [8.3, 27.5] | 4.4 [0.0, 11.1] | 55.6 [27.8, 83.3] | $0.000000 | 26.38 |
| S4 | 51.7 [39.2, 64.2] | 29.3 [17.0, 41.9] | 83.0 [71.0, 94.0] | $0.011536 | 55.21 |
| S5 | 46.7 [33.3, 59.2] | 26.3 [15.2, 38.9] | 76.5 [60.5, 90.7] | $0.010631 | 53.49 |

Faithfulness is conditional on answers containing factual claims, so its denominators differ
across systems. API dollars for the local model exclude hardware/electricity. All headline
metrics, denominators, confidence intervals and costs are in the extended tables below.

![Correctness by question type](results/charts/correctness_by_question_type.png)

## Evaluation provenance

Gold labels, calibration references and semantic failure review were produced using AI under the owner's authorization. No independent human validation was performed. Results describe an automated evaluation.

## Limitations

- The small focused benchmark, question ambiguities and shared generator/judge biases limit
  generalization. Bootstrap intervals condition on the saved labels; they do not measure
  systematic annotation or judge error.
- Exact gold citations can penalize alternative supporting paragraphs. Search/read exposure
  does not prove that decisive evidence survived truncation or was understood.
- The local/API comparison changes model family, backend, quantization and hardware together;
  it does not isolate parameter count. Provider aliases may change over time.
- Failure categories are diagnostic hypotheses with precedence rules, not established causes.
  Recorded issue flags preserve possible gold/judge inconsistencies without editing frozen scores.
- This prototype is neither a legal authority nor a production service. No hosted live demo
  or legal-advice capability is claimed.

## Future work

- Obtain independent subject-matter annotations and audit ambiguous questions before freezing
  a new benchmark.
- Improve case-name lookup and evidence visibility; compare retrieval configurations on dev.
- Evaluate deliberate citation-following strategies and broader claim-support windows.
- Repeat with multiple seeds and matched budgets, extending legal coverage and model families.

## Reproduce the report

```sh
uv run --locked adalat-agent reproduce-publication
uv run --locked adalat-agent reproduce-publication --check
uv run --locked ruff check .
uv run --locked pytest
```

The included bundle contains original append-only prediction histories, frozen questions,
normalized judge decisions, calibration references, public traces and selected gold/cited
paragraphs. Reproduction verifies their checksums, recalculates numerical results, and regenerates
the report, tables, charts, README and [CV bullets](cv_bullets.md). It needs no credentials,
full corpus, model weights or new model calls. Initial dependency installation requires package
access; report reproduction disables HTTP. `--check` checks text/tables and skips rendering charts
whose pixels may vary across platforms.

The historical aggregate and analysis remain unchanged. Paired citation precision uses the
documented answerable-only correction in the analysis; headline correctness is unchanged.
Reproducing saved judge decisions verifies arithmetic and provenance,
not independent label validity.
[Clean-clone validation](results/release/validation.json) records the checks performed.

## Repository map

```text
configs/                 Data selection, retrieval, model and evaluation settings
src/adalat_agent/        Data pipeline, retrieval, tools, agent, baselines and model clients
  eval/                 Scoring, calibration, cost ledger, bootstrap and failure analysis
  reporting/            Reproducible tables, plots and publication generation
  demo/                 Live research and saved dev replay UI
tests/                  Unit/integration tests and small regression fixtures
results/                Current metrics, report, charts and checksummed reproduction inputs
docs/images/            Actual demo screenshots
scripts/                Data diagnostics, evaluation recovery and release checks
```

Operational worker logs, superseded run snapshots, response caches, credentials, full PDFs,
model weights and local indexes are excluded from the published tree. Historical/private run
material is retained locally. See [BUILD_GUIDE.md](BUILD_GUIDE.md) for current developer commands
and [DECISIONS.md](DECISIONS.md) for design tradeoffs.

## Extended results

<details>
<summary>Full metrics, paired comparisons, costs, failure taxonomy and judge agreement</summary>

<!-- BEGIN GENERATED PUBLICATION -->
**Research prototype, not legal advice. Provisional automated evaluation.**

Headline results use 60 frozen test questions per system. Intervals use 1000 question bootstrap resamples, seed 42, 95% confidence. Paired differences share the same question IDs.

## Findings

On the frozen test set, S4 correctness is 51.7 [39.2, 64.2]% and S2 is 45.8 [32.5, 58.3]%. The paired S4–S2 difference is +5.8 [-1.7, +14.2] percentage points. Its interval includes zero, so this set does not establish a clear overall advantage.

The S4–closed-book S1 correctness difference is +18.3 [+6.7, +30.8] pp. The closed-book condition has no paragraph evidence; its citation scores therefore reflect that evidence-access restriction.

The local agent S3 scores 17.5 [8.3, 27.5]%. The paired S3–S4 difference is -34.2 [-46.7, -23.3] pp. False abstention on answerable questions is 84.4 [73.3, 93.3]% for S3 and 53.3 [37.8, 68.9]% for S4. This comparison changes model family, quantization, backend and hardware as well as size; it does not isolate parameter count.

S4–S5 correctness differs by +5.0 [+0.8, +10.0] pp. S4 successfully used get_citations in 1 of 60 test episodes (1 valid tool result(s)). The ablation changes tool availability and the prompt; sparse realized citation following prevents attributing the full difference to following citation links.

S4 known API cost is $0.011536 [0.010008, 0.013034] per question, versus $0.001575 [0.001521, 0.001638] for RAG. Local API charges exclude hardware/electricity, so zero API dollars do not mean zero total cost. Latency is recorded active execution time, including in-call retries and cache reuse, excluding idle waits between attempts; it is not end-to-end wall-clock availability.

- **citation tracing:** S4 40.0%, RAG 36.7%; paired difference +3.3 [-10.0, +20.0] pp.
- **multi document comparison:** S4 16.7%, RAG 3.3%; paired difference +13.3 [-0.1, +26.7] pp.
- **single document fact:** S4 50.0%, RAG 43.3%; paired difference +6.7 [-13.3, +26.8] pp.
- **unanswerable:** S4 100.0%, RAG 100.0%; paired difference +0.0 [+0.0, +0.0] pp.

Type comparisons are exploratory; intervals are unadjusted for multiple comparisons. Comparison questions remain difficult even where point estimates improve. Correctness on unanswerable controls also grades the explanation; the separate abstention flag can disagree.

S3: 51 of 60 test answers meet the failure definition. The largest primary category is budget_exhausted (24). S4: 37 of 60 test answers meet the failure definition. The largest primary category is retrieval_miss (21). S5: 38 of 60 test answers meet the failure definition. The largest primary category is retrieval_miss (28). These categories are trace-based diagnostic proxies, not verified causes.

Residual semantic review covered 18 dev/test cases and flagged 8 possible benchmark/judge inconsistencies. They remain visible in failure_tags.jsonl and the adjudication file. [Issue contexts and evidence](results/phase7/issue_review.json) are also exported. Original gold, scores and settings remain unchanged. Examples include conflicting bail-order dates and a supported claim marked unsupported. Reported errors can therefore include benchmark or judge errors.

On the separate lexical paragraph-lookup diagnostic, BM25 recall@8 is 100.0%, hybrid is 80.0%, and dense is 23.3%. This diagnostic favors exact lexical overlap and does not establish legal research recall. It also provides no basis for claiming hybrid retrieval dominates BM25.

## Systems and recorded identities

| System | Kind | Model | Revision | Disabled tools |
| --- | --- | --- | --- | --- |
| S1 | closed_book | qwen/qwen3.8-27b | unversioned provider alias | none |
| S2 | single_shot_rag | qwen/qwen3.8-27b | unversioned provider alias | none |
| S3 | agent | llama3.1:8b | 46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e | none |
| S4 | agent | qwen/qwen3.8-27b | unversioned provider alias | none |
| S5 | agent | qwen/qwen3.8-27b | unversioned provider alias | get_citations |
## Main results

| Metric (estimate [95% CI]) | S1 | S2 | S3 | S4 | S5 |
| --- | --- | --- | --- | --- | --- |
| answer correctness (%) | 33.3 [21.7, 44.2] | 45.8 [32.5, 58.3] | 17.5 [8.3, 27.5] | 51.7 [39.2, 64.2] | 46.7 [33.3, 59.2] |
| answer correctness answerable (%) | 13.3 [5.6, 21.1] | 27.8 [15.6, 41.1] | 5.6 [1.1, 12.2] | 35.6 [23.3, 48.9] | 28.9 [16.7, 42.2] |
| budget exhausted rate (%) | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 40.0 [28.3, 51.7] | 15.0 [6.7, 25.0] | 6.7 [1.7, 13.3] |
| citation precision (%) | 0.0 [0.0, 0.0] | 24.4 [12.2, 36.7] | 4.4 [0.0, 11.1] | 29.3 [17.0, 41.9] | 26.3 [15.2, 38.9] |
| citation recall (%) | 0.0 [0.0, 0.0] | 19.6 [10.0, 30.0] | 3.3 [0.0, 8.9] | 25.2 [14.8, 36.7] | 24.1 [13.7, 35.6] |
| correct abstention rate (%) | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 93.3 [80.0, 100.0] | 86.7 [66.7, 100.0] | 80.0 [60.0, 100.0] |
| cost usd per task | 0.000870 [0.000831, 0.000913] | 0.001575 [0.001521, 0.001638] | 0.000000 [0.000000, 0.000000] | 0.011536 [0.010008, 0.013034] | 0.010631 [0.009387, 0.012017] |
| document citation precision (%) | 0.0 [0.0, 0.0] | 32.2 [18.9, 45.6] | 12.2 [3.3, 22.2] | 38.9 [24.4, 53.3] | 38.9 [24.4, 53.3] |
| document citation recall (%) | 0.0 [0.0, 0.0] | 25.6 [14.4, 37.8] | 8.9 [2.2, 16.7] | 32.2 [20.0, 44.4] | 31.1 [18.9, 43.3] |
| faithfulness (%) | 0.0 [0.0, 0.0] | 76.0 [60.0, 90.0] | 55.6 [27.8, 83.3] | 83.0 [71.0, 94.0] | 76.5 [60.5, 90.7] |
| false abstention rate (%) | 37.8 [24.4, 53.3] | 55.6 [42.2, 68.9] | 84.4 [73.3, 93.3] | 53.3 [37.8, 68.9] | 57.8 [42.2, 73.3] |
| latency p50 seconds | 0.64 [0.50, 0.79] | 0.72 [0.64, 0.81] | 26.38 [23.31, 29.03] | 55.21 [29.65, 69.97] | 53.49 [38.79, 63.27] |
| latency p95 seconds | 61.12 [1.63, 120.80] | 61.00 [1.47, 121.36] | 59.15 [52.83, 66.21] | 294.21 [163.55, 353.72] | 281.85 [168.82, 324.42] |
| mean steps | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 6.92 [6.25, 7.57] | 5.18 [4.75, 5.60] | 5.05 [4.68, 5.45] |
| repeated calls | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 2.85 [2.07, 3.63] | 0.02 [0.00, 0.05] | 0.00 [0.00, 0.00] |
| tokens in per task | 492.23 [490.93, 493.60] | 1339.42 [1324.07, 1356.25] | 16720.90 [14679.62, 18808.57] | 12788.38 [10986.23, 14545.95] | 11657.95 [10190.80, 13269.64] |
| tokens out per task | 118.98 [109.48, 129.81] | 125.85 [112.93, 141.23] | 283.07 [260.59, 305.87] | 326.20 [297.16, 355.39] | 326.22 [295.75, 359.54] |
| tool call validity (%) | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 99.0 [98.0, 99.8] | 95.8 [93.3, 97.9] | 96.4 [94.5, 98.1] |

Faithfulness is conditional on answers containing factual claims. Denominators differ:

| System | All questions | Answerable | Unanswerable | Faithfulness answers | No-claim answers | Factual claims |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | 60 | 45 | 15 | 43 | 17 | 76 |
| S2 | 60 | 45 | 15 | 25 | 35 | 48 |
| S3 | 60 | 45 | 15 | 9 | 51 | 14 |
| S4 | 60 | 45 | 15 | 25 | 35 | 47 |
| S5 | 60 | 45 | 15 | 27 | 33 | 57 |

## Correctness by question type

| Type / correctness (%) | S1 | S2 | S3 | S4 | S5 |
| --- | --- | --- | --- | --- | --- |
| citation tracing | 13.3 [3.3, 23.4] | 36.7 [16.7, 56.7] | 6.7 [0.0, 16.7] | 40.0 [16.7, 63.3] | 26.7 [6.7, 53.3] |
| multi document comparison | 6.7 [0.0, 16.7] | 3.3 [0.0, 10.0] | 3.3 [0.0, 10.0] | 16.7 [6.7, 30.0] | 10.0 [0.0, 20.0] |
| single document fact | 20.0 [3.3, 36.7] | 43.3 [20.0, 66.7] | 6.7 [0.0, 20.0] | 50.0 [26.7, 73.3] | 50.0 [26.7, 73.3] |
| unanswerable | 93.3 [80.0, 100.0] | 100.0 [100.0, 100.0] | 53.3 [26.7, 73.5] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |

## Paired comparisons

| Pair | Metric | Difference (pp) [95% CI] | Paired questions |
| --- | --- | --- | --- |
| S3_minus_S4 | answer_correctness | -34.2 [-46.7, -23.3] | 60 |
| S3_minus_S4 | citation_precision | -24.8 [-38.5, -12.6] | 45 |
| S3_minus_S4 | citation_recall | -21.9 [-33.0, -11.9] | 45 |
| S3_minus_S4 | faithfulness | -20.0 [-60.0, +0.0] | 5 |
| S4_minus_S1 | answer_correctness | +18.3 [+6.7, +30.8] | 60 |
| S4_minus_S1 | citation_precision | +29.3 [+17.4, +42.2] | 45 |
| S4_minus_S1 | citation_recall | +25.2 [+14.4, +36.3] | 45 |
| S4_minus_S1 | faithfulness | +83.0 [+69.3, +95.5] | 22 |
| S4_minus_S2 | answer_correctness | +5.8 [-1.7, +14.2] | 60 |
| S4_minus_S2 | citation_precision | +4.8 [-6.3, +16.7] | 45 |
| S4_minus_S2 | citation_recall | +5.6 [-3.3, +15.6] | 45 |
| S4_minus_S2 | faithfulness | -6.2 [-15.6, +0.0] | 16 |
| S4_minus_S5 | answer_correctness | +5.0 [+0.8, +10.0] | 60 |
| S4_minus_S5 | citation_precision | +3.0 [-4.8, +11.1] | 45 |
| S4_minus_S5 | citation_recall | +1.1 [-2.2, +4.4] | 45 |
| S4_minus_S5 | faithfulness | -6.4 [-13.3, -0.8] | 22 |

- Phase 6 metrics are preserved byte for byte. Phase 7 recomputes paired citation precision on answerable questions only, matching headline citation precision; the historical Phase 6 paired precision included zero-valued unanswerable rows. Correctness comparisons are unchanged.
- Automated semantic failure adjudication uses saved contexts and verbatim evidence. Cause labels and issue flags are diagnostic hypotheses.

## Cost, tokens and latency

| System | Known USD / task [CI] | Input tokens [CI] | Output tokens [CI] | Active p50 seconds [CI] | Active p95 seconds [CI] | Uncertain USD total |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | 0.000870 [0.000831, 0.000913] | 492.2 [490.9, 493.6] | 119.0 [109.5, 129.8] | 0.6 [0.5, 0.8] | 61.1 [1.6, 120.8] | 0.000000 |
| S2 | 0.001575 [0.001521, 0.001638] | 1339.4 [1324.1, 1356.3] | 125.8 [112.9, 141.2] | 0.7 [0.6, 0.8] | 61.0 [1.5, 121.4] | 0.000000 |
| S3 | 0.000000 [0.000000, 0.000000] | 16720.9 [14679.6, 18808.6] | 283.1 [260.6, 305.9] | 26.4 [23.3, 29.0] | 59.2 [52.8, 66.2] | 0.000000 |
| S4 | 0.011536 [0.010008, 0.013034] | 12788.4 [10986.2, 14545.9] | 326.2 [297.2, 355.4] | 55.2 [29.7, 70.0] | 294.2 [163.6, 353.7] | 0.000000 |
| S5 | 0.010631 [0.009387, 0.012017] | 11658.0 [10190.8, 13269.6] | 326.2 [295.7, 359.5] | 53.5 [38.8, 63.3] | 281.9 [168.8, 324.4] | 0.039622 |

Known charges include all recorded generation attempts. Uncertain liabilities are separate. Tokens describe latest terminal trajectories, including cache hits. Prices are configured list prices, not invoice reconciliation; judge costs are excluded from per-system generation costs.

## Failure taxonomy

| Primary category / count · rate (%) [CI] | S3 | S4 | S5 |
| --- | --- | --- | --- |
| retrieval_miss | 23 · 38.3 [26.7, 51.7] | 21 · 35.0 [23.3, 46.7] | 28 · 46.7 [33.3, 58.4] |
| reading_miss | 0 · 0.0 [0.0, 0.0] | 1 · 1.7 [0.0, 5.0] | 0 · 0.0 [0.0, 0.0] |
| reasoning_error | 2 · 3.3 [0.0, 8.3] | 0 · 0.0 [0.0, 0.0] | 0 · 0.0 [0.0, 0.0] |
| citation_error | 0 · 0.0 [0.0, 0.0] | 1 · 1.7 [0.0, 5.0] | 0 · 0.0 [0.0, 0.0] |
| unsupported_claim | 0 · 0.0 [0.0, 0.0] | 1 · 1.7 [0.0, 5.0] | 2 · 3.3 [0.0, 8.3] |
| wrong_abstention | 2 · 3.3 [0.0, 8.3] | 2 · 3.3 [0.0, 8.3] | 4 · 6.7 [1.7, 13.3] |
| budget_exhausted | 24 · 40.0 [28.3, 53.3] | 9 · 15.0 [6.7, 25.0] | 4 · 6.7 [1.7, 13.3] |
| tool_error | 0 · 0.0 [0.0, 0.0] | 2 · 3.3 [0.0, 8.3] | 0 · 0.0 [0.0, 0.0] |

- A failure is incomplete gold-point coverage, unsupported factual claims, wrong abstention flag, or a non-finished terminal status; partial credit counts as failure.
- Precedence: terminal budget, terminal execution/validation error, failure to abstain on unanswerable, right-answer/wrong-citation signal, no gold discovered, visible gold not expanded by reading, then abstention despite gold read. AI adjudicates rest.
- Retrieval/reading labels use visible paragraph IDs from the latest terminal trace, including direct reads. Raw truncated-away results are not counted as seen.
- Gold overlap is strict; alternate supporting evidence, adequate search snippets and partially truncated reads can make these rules imperfect causal proxies.
- Recovered malformed calls alone do not establish tool_error; terminal failures do.
- An incomplete unanswerable explanation can fail point coverage despite a correct abstention flag. Automated primary-cause labels are diagnostic hypotheses.

[Example traces](results/error_examples.md) include explicit split labels; dev examples do not enter headline counts.

## Judge agreement

| Measure | Binary labels | Agreement (%) [CI] | Cohen's κ [CI] |
| --- | --- | --- | --- |
| point_agreement_all | 80 | 91.250 [83.333, 96.946] | 0.821 [0.639, 0.936] |
| point_agreement_llm_only | 58 | 87.931 [78.565, 95.312] | 0.753 [0.535, 0.901] |
| faithfulness_claim_agreement | 39 | 84.615 [71.051, 96.774] | 0.698 [0.454, 0.920] |
| Judge–human agreement | not performed | not measured | not measured |

Agreement with an automated reference measures consistency. The LLM-only row avoids inflation from deterministic empty/controller answers. Agreement intervals resample dev questions with all sampled systems grouped together.

## Retrieval diagnostic

| Retriever | Recall@1 (%) [CI] | Recall@5 (%) [CI] | Recall@8 (%) [CI] | Recall@10 (%) [CI] |
| --- | --- | --- | --- | --- |
| bm25 | 76.7 [60.0, 90.0] | 96.7 [90.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| dense | 6.7 [0.0, 16.7] | 23.3 [10.0, 40.0] | 23.3 [10.0, 40.0] | 30.0 [13.3, 46.7] |
| hybrid | 33.3 [16.7, 50.1] | 70.0 [53.3, 86.7] | 80.0 [63.3, 93.3] | 83.3 [70.0, 93.3] |

## Charts

![Correctness by type](results/charts/correctness_by_question_type.png)

![Correctness versus API cost](results/charts/accuracy_vs_cost.png)

![Primary failure categories](results/charts/failure_taxonomy.png)

Each chart also has an SVG export.

## Limitations and next experiments

- Automated labels and calibration references may share systematic errors.
- Unanswerable dev controls concern dates beyond supplied corpus coverage; abstention generalization is limited.
- Question/gold ambiguities and alternative supporting paragraphs remain in the frozen set.
- Provider alias revisions, rate limiting, cache reuse and hardware influence measured cost/latency.
- The API judge also generated the larger-model systems; shared-model bias is possible.
- Faithfulness excludes no-claim answers and separate abstention reasons. It checks source packets individually; jointly supported claims spanning packets can be undercredited.
- Exact gold citation overlap penalizes alternative valid paragraphs. A retrieved/read ID does not prove the decisive text survived truncation or that the model understood it.
- Primary failure precedence hides overlapping problems; recovered tool errors are not automatically the cause of a bad answer. Automated cause labels and benchmark issue flags are diagnostic hypotheses.
- These are one seeded run per system on a small focused corpus, not population-wide or multi-seed evidence.
- Bootstrap intervals condition on the frozen labels; they do not include systematic judge or annotation error.

Future dev-only experiments should audit ambiguous gold and judge attribution, improve case-name lookup and evidence visibility, and test retrieval choices and deliberate citation-following before freezing a new test protocol. No test-driven prompt or generation-setting changes were made here.

<!-- END GENERATED PUBLICATION -->

</details>

<details>
<summary>Corpus statistics and retrieval sanity diagnostic</summary>

<!-- BEGIN GENERATED CORPUS -->
| Corpus measure | Observed |
| --- | ---: |
| Requested document target | 500 |
| Documents | 420 |
| Paragraphs | 11,267 |
| Tokens (Unicode word/punctuation units) | 2,034,250 |
| Citation links (source paragraph → target case) | 431 |
| Distinct citing-case → cited-case edges | 376 |
| Metadata candidates | 505 |
| Candidates passing text/topic checks | 420 |
| Excluded candidates (logged) | 85 |

| Area | Documents |
| --- | ---: |
| bail personal liberty | 248 |
| motor accident compensation | 172 |

| Decision year | Documents |
| --- | ---: |
| 2010 | 22 |
| 2011 | 36 |
| 2012 | 36 |
| 2013 | 39 |
| 2014 | 25 |
| 2015 | 16 |
| 2016 | 5 |
| 2017 | 19 |
| 2018 | 43 |
| 2019 | 20 |
| 2020 | 27 |
| 2021 | 38 |
| 2022 | 53 |
| 2023 | 39 |
| 2024 | 2 |
<!-- END GENERATED CORPUS -->

<!-- BEGIN GENERATED RETRIEVAL -->
| Retriever | Recall@1 (95% CI) | Recall@5 (95% CI) | Recall@8 (95% CI) | Recall@10 (95% CI) |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 0.767 [0.600, 0.900] | 0.967 [0.900, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |
| Dense | 0.067 [0.000, 0.167] | 0.233 [0.100, 0.400] | 0.233 [0.100, 0.400] | 0.300 [0.133, 0.467] |
| Hybrid (RRF) | 0.333 [0.167, 0.501] | 0.700 [0.533, 0.867] | 0.800 [0.633, 0.933] | 0.833 [0.700, 0.933] |
<!-- END GENERATED RETRIEVAL -->

</details>
