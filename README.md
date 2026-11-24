# Adalat Agent

An agentic legal research assistant over Indian Supreme Court judgments, with
an evaluation comparing closed-book answers, retrieval-augmented generation,
and agents using local and API models. The evaluation is the main deliverable.

**This is a research prototype, not legal advice.** Generated answers require
verification against the original judgments.

Corpus processing, hybrid retrieval, both model adapters, the bounded agent,
baselines, and a minimal Gradio demo are implemented. The smoke checks below
track backend validation separately from the planned answer evaluation.
At the owner's request, the test-set review uses AI verification instead of
the original human checkpoint. The dataset is explicitly labelled AI-reviewed,
not human-verified. Human calibration of the scoring judge remains required.

Phase 3's live smoke check passes its plumbing gate with complete usage
accounting and no provider errors. Many episodes abstain, and local-model
budget exits remain in the saved results. Answer quality has not been evaluated.
Phase 4 provides candidate generation, recorded review and frozen splits.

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

The locked environment includes corpus and retrieval dependencies, with CPU
PyTorch wheels on Linux. Tests use synthetic vectors and need no pretrained
weights. Embedding and local language model downloads are separate actions.
The agent loop uses no agent framework.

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

The API model is Groq's
[`qwen/qwen3.8-27b`](https://console.groq.com/docs/model/qwen/qwen3.8-27b),
available in the configured account. Rates and context limits are recorded in
`configs/models.yaml`. The local model is Ollama's
[`llama3.1:8b`](https://ollama.com/library/llama3.1:8b), with its installed
digest pinned in config. New machines need a separate installation.
This comparison changes model family, architecture, quantization and reasoning
settings as well as total model size. Qwen is a preview model. Groq's
alias has no immutable weight revision; runs retain identity metadata,
fingerprints when supplied, and cached responses. Local runs pin an Ollama digest.
Copy `.env.example` to the ignored `.env` and populate the configured
`api_key_env` variable (currently `GROQ_API_KEY2`) there.
Only commands with `--env-file .env` load it; exported shell variables take precedence.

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
requirements for evaluation and judge calibration; configuration alone does not
implement those later phases. The test-set review importer already enforces
the completed-review checkpoint. Owner-authorised AI review uses the explicit
`--review-method ai` alternative described below and does not complete a human
checkpoint.

## Candidate generation and review

Generation and automatic screening are complete. The current review was
completed by AI at the owner's request. The imported splits record
`verification_method: ai`; the manifest records that human test-set review was
replaced, rather than completed. This reduces independent validation of the
benchmark's gold answers and unanswerability labels. Report that limitation
with any eventual evaluation results.

```sh
uv run --locked adalat-agent draft-testset
uv run --locked adalat-agent draft-testset --env-file .env --confirm
# After an interruption, use the saved run ID:
uv run --locked adalat-agent draft-testset --resume RUN_ID --env-file .env --confirm
```

The first command prints a conservative call/token/cost preflight without
inference. The confirmed command drafts a balanced pool, checks literal evidence
quotes, runs independent support screening, and searches for counter-evidence
to unanswerable questions. All candidates remain unverified. Source documents
are reserved for dev or test before generation; smoke-test sources stay on the
dev side. Full support paragraphs appear in `review/testset_review.md`.

The default workflow stops for human checkpoint 1: follow
[the review procedure](review/README.md), review every CSV row, and save
`review/testset_review_done.csv`. The default importer requires human review.
For the owner-authorised AI alternative, record `review_method=ai` in the CSV
and run `adalat-agent import-testset-review --review-method ai`. This freezes
the splits with explicit AI provenance and leaves human verification unclaimed.
Neither import path runs evaluation automatically. Generation manifests in
`results/testset_generation/` contain aggregate counts and provenance; draft
questions, reserved sources, traces and review edits remain ignored locally.

## Phase 5 evaluation

The live dev evaluation is currently incomplete because Groq's daily token
quota stopped inference. Saved predictions, traces and response caches remain
available locally. The generated [dev run status](results/evaluation/dev_run_status.json)
records progress, cumulative spending, the quota response and the exact resume
command. Settings have not been frozen and test inference has not started.

The runner checks both frozen dataset hashes before preflight and before and
after each episode. Model requests receive only the question and system-visible
corpus evidence, never the gold answers or support labels. Every live run
retains the AI/human review provenance of its input dataset.

Print a conservative call/token/cost bound without loading models or making
API calls. Live inference needs an explicit cost confirmation:

```sh
uv run --locked adalat-agent evaluate --split dev
uv run --locked adalat-agent evaluate --split dev --env-file .env --confirm
```

An optional `--spending-cap-usd` sets a stricter cumulative Phase 5 cap for a
particular approval. It includes prior live charges and uncertain reservations,
cannot exceed the configured cap, and is retained on resume.

The current dev protocol uses JSON-object output for API tool actions after
repeated provider schema-decoder failures on dev. Tool names, arguments and
answers still undergo strict Pydantic checks with the existing validation
feedback limit. Explicit structured-data/judge calls continue to send their
own schemas. Every system receives the corpus's date range as public metadata;
this does not provide case membership or gold answers. Temporal out-of-scope
controls are consequently an easier abstention task than missing-fact questions.

For an offline contract exercise, `evaluate --split dev --fixture` uses scripted
actions with the cached corpus/index and embedding assets. Its outputs are
labelled fixtures, stored separately, and cannot unlock formal test inference.

The runner randomises question and system order with the configured seed.
Predictions and traces are append-only. It stops on provider/tool errors or
cost exhaustion, preserving failed attempts. Resume without duplicating
successful episodes; retry recorded errors only when explicitly selected:

```sh
uv run --locked adalat-agent evaluate --split dev --resume RUN_ID --env-file .env --confirm
uv run --locked adalat-agent evaluate --split dev --resume RUN_ID --retry-errors --env-file .env --confirm
uv run --locked adalat-agent report-evaluation RUN_ID
```

The report reproduces operational diagnostics from saved predictions and
exports a private `dev_review.csv` with answers and full evidence for dev-only
inspection. Exact citation overlap is a debugging signal; correctness and
faithfulness remain unscored until the later judge calibration. Error retries
retain their original costs and traces. The shared Phase 5 ledger reserves
request costs before sending and keeps unresolved reservations as potential
charges after a crash. Local hardware/electricity and provider cache discounts
are excluded from configured list-price estimates.

Tune settings on dev only and rerun dev after any change. A complete live run
of all systems using the selected settings is required before freezing:

```sh
uv run --locked adalat-agent freeze-eval-settings --dev-run RUN_ID --rationale "Retain settings after inspecting dev answers and failure traces."
uv run --locked adalat-agent evaluate --split test
uv run --locked adalat-agent evaluate --split test --env-file .env --confirm
```

Test inference checks the frozen code, configurations, corpus/index, model
identities and lockfile against that dev run. Changed settings cannot resume an
old run. Settings cannot be replaced after freezing; fixtures cannot select
them. A cost bound above the remaining spending cap does not authorise a cap
increase: the run stops before a request would exceed the shared cap. The
following phase still requires human calibration of the scoring judge.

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

## Retrieval

After restoring/building the corpus, download the pinned embedding model once,
build the local indexes, freeze the lookup diagnostic, and run it:

```sh
uv run --locked adalat-agent fetch-embedding-model
uv run --locked adalat-agent build-index
uv run --locked adalat-agent freeze-lookup-queries
uv run --locked adalat-agent retrieval-sanity
uv run --locked adalat-agent report-retrieval
uv run --locked adalat-agent search "delay in trial and bail" --retriever hybrid
```

Index construction and search use local CPU inference after the model download.
The model snapshot stays in ignored `data/models/`. `build-index` reads only
cached model assets, verifies corpus hashes, and creates an immutable generation
under `data/indexes/`. Its manifest records model-file hashes, dependencies,
configuration, input hashes, and code provenance in `results/retrieval_index.json`.
BM25 tokens are stored as JSON; the dense vectors are stored in FAISS.
The encoder runs in a persistent local subprocess, keeping PyTorch and FAISS
OpenMP runtimes separate. Model startup is excluded from diagnostic query timings;
the per-query encoder transport is included.

Long paragraphs and queries are split into overlapping token windows that fit
the model input limit, including special tokens. Dense search takes each
paragraph's best window score. RRF merges unique paragraph ranks, keeping the
original citation IDs. Search supports `--area`, `--year-from`, `--year-to`, and
`--k`; eligibility filters apply before paragraph ranking. Scores are specific
to each retriever and are not calibrated probabilities.

<!-- BEGIN GENERATED RETRIEVAL -->
| Retriever | Recall@1 (95% CI) | Recall@5 (95% CI) | Recall@8 (95% CI) | Recall@10 (95% CI) |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 0.767 [0.600, 0.900] | 0.967 [0.900, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |
| Dense | 0.067 [0.000, 0.167] | 0.233 [0.100, 0.400] | 0.233 [0.100, 0.400] | 0.300 [0.133, 0.467] |
| Hybrid (RRF) | 0.333 [0.167, 0.501] | 0.700 [0.533, 0.867] | 0.800 [0.633, 0.933] | 0.833 [0.700, 0.933] |
<!-- END GENERATED RETRIEVAL -->

This sanity check uses frozen exact excerpts as queries and their source
paragraph IDs as gold, balanced across areas with distinct source judgments.
It checks retrieval plumbing and has substantial lexical overlap. It does not
establish performance on human-reviewed legal questions. Longer paragraphs
offer more windows for dense matching, and another case may quote the same
text; the strict lookup metric still credits only the sampled source ID.
Retrieval settings remain at their initial values, without tuning on this check.
The [vector alignment audit](results/retrieval_alignment_check.json) passed;
the measured dense and hybrid results are retained. The audit is reproducible
with `uv run --locked python scripts/check_retrieval_alignment.py` when the
local corpus, model, and index are available.

The query freeze has its own hash in `results/retrieval_sanity/queries_manifest.json`.
The retrieval query freeze is separate from the frozen answer-evaluation split.
Diagnostic runs save
append-only ranking files and manifests under `results/retrieval_sanity/runs/`.
See the [saved diagnostic report](results/retrieval_sanity/report.md) for the
protocol and limitations. From a clean clone, `report-retrieval` regenerates the
tables from saved rankings and checks their hashes, with no corpus, embedding
weights, or model calls. Indexes can be rebuilt separately when search is needed.

## Agent and demo

Restore the corpus and index first. Inspect model access without inference,
then run the provisional dev smoke check explicitly:

```sh
uv run --locked adalat-agent model-status --env-file .env
uv run --locked adalat-agent agent-smoke --fixture
uv run --locked adalat-agent agent-smoke --env-file .env --confirm
uv run --locked adalat-agent report-agent
uv run --locked adalat-agent research "What does this corpus say about delay and bail?" --env-file .env
uv run --locked adalat-agent demo --env-file .env
```

The demo serves on localhost and shows the answer, tool actions, and cited
paragraphs with original PDF page ranges. It uses real backends and writes
interactive predictions and traces. Each question has the configured cost cap;
the smoke command shares one cap across its entire run. It prints conservative
call, token, and cost bounds before inference and requires `--confirm`.
Cached responses preserve logical tokens and original generation latency while
recording no new API charge. Failed requests with unknown billing retain their
cost reservation, and incomplete provider usage is flagged.

The local backend expects an Ollama server and the configured model. Installing
it is separate from running these commands. For a project-local model store:

```sh
OLLAMA_MODELS=data/models/ollama ollama serve
# In another terminal, after choosing to download the model:
ollama pull llama3.1:8b
```

Exactly five tools are exposed. S5 removes citation following from both the
schema and dispatch. Tool results are size limited with an explicit truncation
marker; linking a paragraph ID alone does not count as reading its text.
Grounded answers must list paragraph references exposed during the episode.
Inline-reference formatting issues are recorded as warnings; the original
answer and valid source list remain available for scoring and display.
Unknown or unseen IDs remain validation errors. This checks provenance;
claim support still needs semantic evaluation.
Each streak of malformed actions receives one correction opportunity. Step, token, context,
and spend guards end episodes with a recorded finish, including abstention
when needed. Native tool calling is the default; strict JSON envelopes are an
explicit configurable fallback. Both selected backends use schema-constrained
JSON. The native adapter also supports automatic tool choice with local
allowlist checks; Groq still validates argument schemas.
JSON uses `operation`/`input` records and
a minimal data transcript; the API adds an `action` wrapper for its schema requirements.
Python validators enforce the same tool contracts and paragraph visibility.
An abstention may have empty answer text, but must give a reason and no citations.
An answered question requires nonempty text. Provider reasoning, when returned,
stays in the ignored raw cache and is excluded from
normalized traces and the UI. Baselines make one model call, with one hybrid
retrieval supplying S2's full paragraph context.

The API's configured input cap reflects the account's request limit separately
from the model's advertised context window. The agent checks its conservative
prompt bound before requesting inference, recording a budget exit if it is too
large. Tool results can be clipped further to fit remaining input space, with
an application budget notice encouraging a supported finish or abstention.
The full result and exact visible excerpt stay in the trace; only visible
paragraph IDs become eligible citations.
Scripted fixtures make no provider requests and bypass account caps;
offline HTTP and episode tests exercise the actual admission guard.

<!-- BEGIN GENERATED AGENT SMOKE -->
| System | Fixture episodes | Live episodes | Abstentions | Warnings | Live statuses |
| --- | ---: | ---: | ---: | ---: | --- |
| S1 | 3 | 3 | 3 | 0 | finished: 3 |
| S2 | 3 | 3 | 3 | 0 | finished: 3 |
| S3 | 3 | 3 | 3 | 0 | budget_exhausted: 2, finished: 1 |
| S4 | 3 | 3 | 2 | 0 | finished: 3 |
| S5 | 3 | 3 | 3 | 0 | finished: 3 |
<!-- END GENERATED AGENT SMOKE -->

The [saved smoke report](results/phase3_smoke/report.md) records statuses,
usage, latency, and skipped backends. These are unverified dev plumbing checks,
not correctness or citation-accuracy measurements. Fixture episodes make no
model calls. Recreate their tables from a clean clone with `report-agent`,
without credentials, corpus files, or new API calls. Live checks include the
installed local model; terminal abstention does not imply a correct answer.
Formal test evaluation requires the reviewed dataset and a settings freeze
selected on a complete live dev run.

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
| Retrieval sanity comparison | See the separate retrieval diagnostic above |
<!-- END GENERATED RESULTS -->

The answer-quality comparison has not run. Later reporting code must generate
its numbers from saved files in `results/`, including uncertainty and limitations.
Saved predictions must reproduce final tables without new API calls. See
[artifact policy](results/README.md). CV claims and charts will be generated
after answer evaluation and calibration; no agent performance claims are made yet.
