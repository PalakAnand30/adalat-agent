# Adalat Agent

An agentic legal research assistant over Indian Supreme Court judgments, with
an evaluation comparing closed-book answers, retrieval-augmented generation,
and agents using local and API models. The evaluation is the main deliverable.

**This is a research prototype, not legal advice.** Generated answers require
verification against the original judgments.

Phases 0 and 1 provide packaging, validated configuration, CI, a checksummed
focused corpus, PDF processing, paragraph provenance, and a citation graph.
Retrieval, model backends, the agent, evaluation, and the Gradio demo remain
to be built. No research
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

The locked environment includes corpus dependencies (HTTPX, PyArrow, pypdf,
and fontTools). Retrieval, analysis, and demo dependencies will be added when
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

## Corpus

Build the focused English corpus with unsigned downloads from the public AWS
dataset. This needs network access and disk space, with no model inference or
AWS account. Run from the repository root:

```sh
uv run --locked adalat-agent build-corpus
uv run --locked adalat-agent verify-corpus --check-sources
uv run --locked adalat-agent report-corpus
```

To restore the exact recorded source bytes in a fresh clone, run
`uv run --locked adalat-agent restore-sources` before
`uv run --locked adalat-agent build-corpus --offline`. Downloads are checked
against `results/source_objects.jsonl`; changed upstream bytes cause a failure.
Metadata and PDFs stay in ignored `data/`. A cached file with a missing or
incorrect checksum is rejected. If a required source is no longer available,
restoration fails explicitly; no replacement is silently selected.

The selection rule uses metadata subject summaries and confirms keywords in
the judgment body. It favors citation-connected cases within each area.
Editorial headnotes are excluded from answerable paragraphs when a body marker
is found; files without a marker are rejected. Generated paragraph IDs are
extraction ordinals, with original PDF page ranges and printed labels retained.
Quoted numbered passages can therefore have their own extracted ordinal.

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

These figures come from [corpus_stats.json](results/corpus_stats.json).
Corpus tokens are deterministic word/punctuation units, not model billing
tokens. The [corpus manifest](results/corpus_manifest.json) records code,
dependencies, configuration, and artifact hashes. Exclusions are in
[corpus_failures.jsonl](results/corpus_failures.jsonl); the saved selection and
source-object lists establish provenance. Reporter aliases learned from
explicit parallel citations are retained with their evidence.

This is a keyword-selected subset. There is no OCR pass, the extraction checks
cannot detect every layout error, and exact citation matching misses some
references. “Unresolved” means the resolver could not identify a unique
in-corpus target; it does not prove that a case is absent. The graph establishes
references, not how an earlier case was treated or whether it remains good law.
Requiring an explicit body marker also excludes some newer report layouts;
inspect the per-year distribution and exclusion log when assessing coverage.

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
