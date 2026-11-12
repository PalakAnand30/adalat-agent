# Adalat Agent

An agentic legal research assistant over Indian Supreme Court judgments, with
an evaluation comparing closed-book answers, retrieval-augmented generation,
and agents using local and API models. The evaluation is the main deliverable.

**This is a research prototype, not legal advice.** Generated answers require
verification against the original judgments.

Phase 0 provides packaging, validated configuration, the repository layout,
data-source records, and CI. Corpus processing, retrieval, model backends,
the agent, evaluation, and the Gradio demo remain to be built. No research
evaluation has run, and no human checkpoint has been completed.

## Development setup

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), clone
this repository, and run these commands from its root. The project uses
Python 3.11; uv can install the interpreter if needed.

```sh
uv python install
uv sync --locked
uv run --locked adalat-agent check-config
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

The lockfile pins the dependencies used by these checks. Initial setup needs
network access for packages; the checks themselves need no corpus, model
downloads, API credentials, or paid calls. The GitHub Actions workflow runs
the same commands on pushes and pull requests.

Only setup dependencies are installed in this phase. Corpus processing,
retrieval, analysis, and demo dependencies will be added and locked when
their implementations arrive. No agent framework will be used.

## Configuration and layout

| Path | Purpose |
| --- | --- |
| `configs/data.yaml` | Source, focused corpus selection, and extraction quality thresholds |
| `configs/retrieval.yaml` | BM25, pinned dense embedding model, and reciprocal rank fusion |
| `configs/agent.yaml` | Tools, prompt version, budgets, and demo disclaimer |
| `configs/models.yaml` | Groq and Ollama model identities, endpoints, and pricing fields |
| `configs/eval.yaml` | Compared systems, cost cap, splits, bootstrap, and checkpoint paths |
| `src/adalat_agent/` | Pipeline packages and the offline setup command |
| `tests/` | Offline tests; future small synthetic documents live in `fixtures/` |
| `scripts/` | Future thin pipeline wrappers |
| `data/` | Ignored local corpus, indexes, and test sets |
| `review/` | Ignored human review files and checkpoint instructions |
| `results/` | Research manifests and future generated research artifacts |

Use `adalat-agent check-config --config-dir PATH` to validate alternate
configurations. Data paths in the configs are relative to the repository root.
The setup command validates configuration structure and constraints; it does
not check model access, enforce a runtime spend cap, or freeze a test set.
Those behaviors belong to the corresponding implementation phases.

The planned larger model is Groq's `llama-3.3-70b-versatile`; its current
[provider listing](https://console.groq.com/docs/models) requires enterprise
access and a price quotation. Account access and input/output rates must be
verified before paid calls. The local model is Ollama's
[`llama3.1:8b`](https://ollama.com/library/llama3.1:8b). Neither backend has
been smoke-tested. Copy variable names from `.env.example` and export secrets
in your shell when model access is implemented; setup does not load `.env`.

## Research safeguards

Follow [AGENTS.md](AGENTS.md) phase by phase. The chosen corpus policy and
engineering tradeoffs are recorded in [DECISIONS.md](DECISIONS.md); licences
and attribution are recorded in [DATA_SOURCES.md](DATA_SOURCES.md).

Before evaluation, the runner must require a verified, frozen test split and
check its SHA-256 against `results/manifest.json` on every run. Tune only on
dev items. Every full run must print estimated calls and tokens, require
`--confirm`, and enforce the configured dollar cap. Unset prices must block
paid calls. Runs must preserve model identities, prompts, seeds, the git
commit, cached responses, append-only predictions, and per-task traces.

Stop after exporting test-set review until Palak's completed
`review/testset_review_done.csv` exists and validates. Stop again for
`review/judge_calibration_done.csv` before trusting judge scores. See
[review instructions](review/README.md). These are future runtime
requirements; configuration alone does not implement them.

## Results

<!-- BEGIN GENERATED RESULTS: replace from saved results in the publishing phase. -->
| System | Correctness | Citation precision / recall | Faithfulness | Abstention | Trajectory | Tokens / USD / latency |
| --- | --- | --- | --- | --- | --- | --- |
| S1: closed-book, larger model | not run | not run | not run | not run | not run | not run |
| S2: single-shot hybrid RAG, larger model | not run | not run | not run | not run | not run | not run |
| S3: agent, small local model | not run | not run | not run | not run | not run | not run |
| S4: agent, larger API model | not run | not run | not run | not run | not run | not run |
| S5: larger agent without citation following | not run | not run | not run | not run | not run | not run |

| Additional analysis | Status |
| --- | --- |
| Correctness by question type | not run |
| Paired system differences | not run |
| Failure taxonomy and example traces | not run |
| Judge–human agreement | not run |
| Retrieval sanity comparison | not run |
<!-- END GENERATED RESULTS -->

There are no measured findings yet. Later reporting code must generate research
numbers from saved files in `results/`, including uncertainty and limitations.
Saved predictions must reproduce final tables without new API calls. See
[artifact policy](results/README.md). CV claims and charts will be generated
after evaluation and calibration; no performance claims are made at setup.
