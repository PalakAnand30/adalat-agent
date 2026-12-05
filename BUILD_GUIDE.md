# Developer guide

Start with the [README](README.md) for results, methodology, limitations and the
saved-answer demo. This guide covers rebuilding local assets and running new
experiments. Code was developed with AI-assisted coding using OpenAI Codex.

## Environment

Use Python 3.11 and uv:

```sh
uv sync --locked
uv run --locked adalat-agent check-config
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

The replay demo and publication reproduction need only the committed inputs.
They require no API key, model download, raw corpus or retrieval index. A fresh
machine needs package access to install the locked dependencies.

## Saved-results reproduction

```sh
uv run --locked adalat-agent reproduce-publication
uv run --locked adalat-agent reproduce-publication --check
uv run --locked adalat-agent demo --replay
```

The first command recomputes metrics from prediction histories, judge decisions,
cost events and frozen questions, then renders tables, figures and documentation.
The second verifies deterministic text/table output without rerendering figures.
See `results/release/inputs/manifest.json` for file hashes and dataset attribution.

This reproduces the published arithmetic from saved decisions. It does not rerun
inference or independently establish the validity of gold or judge labels.

## Rebuild the research corpus and index

The full corpus, PDFs, model weights and index are deliberately local-only.
Selection rules are in `configs/data.yaml`; attribution is in `DATA_SOURCES.md`.
The final source-object and selected-document manifests are retained in `results/`.

```sh
uv run --locked adalat-agent restore-sources
uv run --locked adalat-agent build-corpus --offline
uv run --locked adalat-agent verify-corpus --check-sources
uv run --locked adalat-agent fetch-embedding-model
uv run --locked adalat-agent build-index
uv run --locked adalat-agent search "delay in trial and bail"
```

`restore-sources` downloads the exact checksummed source objects listed in the
manifest. `build-corpus --offline` uses those local bytes and validates processing
settings. Network access and local disk space are required for restoration and
embedding-model download. Model/index provenance is checked by the retrieval code.
Use a separate workspace or preserve existing assets before experimenting with
alternative corpus selection or parsing settings.

## Live research demo

Copy `.env.example` to `.env`, configure `GROQ_API_KEY`, and install the Ollama
model named in `configs/models.yaml` if using the local agent. Do not place keys
in configuration YAML, commands or committed files.

```sh
uv run --locked adalat-agent model-status --env-file .env
uv run --locked adalat-agent research "What does this corpus say about delay and bail?" --env-file .env
uv run --locked adalat-agent demo --env-file .env
```

The live UI requires the rebuilt corpus/index and configured model backends.
Individual research calls can incur API charges. `model-status` checks readiness
without inference. The live UI serves on localhost and is a research prototype,
not legal advice.

### Two API credentials

The evaluated API client used `GROQ_API_KEY` and `GROQ_API_KEY2` for the same
provider, model and inference settings. Keep their values in the local `.env`.
Provider responses identified separate organizations and quota counters. The
client chose an available credential, advanced its order after an uncached
response, and could try the other after a quota rejection; cache hits did not
advance the order. When both were unavailable it waited for quota recovery.
Provider limits and the shared experiment call/token/cost caps remained in force.

Both clients shared prompt-size accounting and response caching. The earlier
accounting error and invalidated dev attempt remain documented in `DECISIONS.md`
and the saved investigation. Secret values and raw provider caches stay local;
audit records retain environment-variable names, usage and timing. External quota
queues are recorded separately from active latency, while in-call retries remain
included. These details explain execution conditions rather than model speed.

## New evaluations

For the v1.1 sprint, [ADALAT_V1_1_SPEC.md](ADALAT_V1_1_SPEC.md) Section 0 takes
precedence. Documentation and development investigation are complete. Keep the
existing test questions, gold and v1.0 predictions/scores frozen. Investigations
use dev only; a later test evaluation needs explicit phase approval and a
configuration committed before evaluation. Every API task requires an estimate
and the owner's “run it”; the whole sprint ceiling is USD 5. Do not push until asked.

The evaluated questions are released only after the recorded test run was
finished. Development changes must use a dev split; freeze a new test protocol
before drawing new conclusions. Do not tune prompts or gold labels against the
published test answers.

The CLI supports candidate drafting, review import, guarded evaluation, calibration
and failure analysis. Use each command's `--help` to inspect its inputs and budgets:

```sh
uv run --locked adalat-agent evaluate --help
uv run --locked adalat-agent phase6-score --help
uv run --locked adalat-agent phase7-prepare --help
```

Full inference runs print admission bounds and require `--confirm`; spending is
tracked in an append-only ledger with reservations. Preserve prior attempts,
model identities, prompt versions, hashes and cost liabilities. A provider quota
rejection is not evidence of a scientifically completed episode.

Historical run-control records, private response caches and raw traces are not
part of this public checkout. Commands that resume those historical workers or
rejudge the historical run require the original private archive and matching
scientific source snapshot. They are not needed to reproduce the current report.

## Screenshots and release checks

Optional browser tooling is separate from runtime dependencies:

```sh
uv sync --locked --group screenshots
uv run --locked --group screenshots playwright install chromium
uv run --locked adalat-agent demo --replay --port 7861
```

With that demo running, `uv run --locked --group screenshots python
scripts/capture_demo.py` captures actual browser screenshots. Source episode IDs
and image hashes are recorded in `docs/images/screenshots.json`.

`uv run --locked python scripts/validate_release.py` checks separate clean clones
of the historical `v1.0` tag and the current release candidate. Each gets a fresh
locked environment, lint, formatting, configuration, full tests and offline
publication reproduction. Dependencies install from the local uv cache; warm it
with the README's `uv sync --locked` first. Its temporary fixture commit never
changes the working repository's HEAD/index or historical release records.

Validation records and the checked source snapshot go to
`results/v1_1/publication/`; detailed logs stay in the ignored cache. The versioned
source archive and checksum go to ignored `dist/adalat-agent-v1.1-source.tar.gz`.
Validation-control records are excluded from their own source snapshot to avoid
circular hashes. The final archive additionally includes those records. The
script scans the candidate for configured credential values and performs no
inference or remote publication.

## Offline documentation review

`uv run --locked python scripts/prepare_phase_a.py` prepares the separately saved
presentation facts and dev-only timing metadata. It requires the local original
dev archive and never sends model requests. The checked-in timing projection is
enough for publication reproduction, so a clean clone does not need private traces.
`results/v1_1/phase_a/baseline.json` ties protected scientific files to `v1.0`.
The archived `v1.0` checkout still reproduces its original documentation; the
current checkout preserves its numerical results and renders the revised text.

## Retrieval investigation on development data

The separate investigation and its confidence intervals are generated from saved
rankings, development answers and scoring records. These commands make no API
calls and do not require model weights or retrieval indexes:

```sh
uv run --locked python scripts/retrieval_study.py check-report
uv run --locked adalat-agent reproduce-publication --check
```

To regenerate its Markdown, JSON and diagnostic chart, use `scripts/retrieval_study.py
report` with the same Python environment. The investigation records its input
checksums and pinned embedding model metadata. Its cost snapshot is separate
from the continuing sprint ledger. An initial credential-accounting error and
its invalidated records are disclosed alongside the corrected evaluation.
All development work uses new paths; the original test set and publication
remain protected. New inference requires a separate saved preflight and explicit
approval; these offline commands never authorize another test evaluation.

The authorized continuation uses `scripts/continue_phase_b.py --confirm --env-file
.env`. It retains the original approved request, token and spending ceilings;
it does not authorize a fresh experiment. During quota waits, local progress is
in `results/v1_1/cache/phase_b_worker.json` and `phase_b_worker.log`. It finishes
only Phase B, verifies results, commits locally, and stops before the next phase.

## Pre-registered post-hoc test comparison

The selected configuration is registered in `configs/v1_1/test_preregistration.json`
and committed with the corresponding decision-log section before test inference.
The study retains balanced MiniLM retrieval, so this is a post-hoc replication;
it cannot attribute score changes to a new retrieval configuration.

```sh
uv run --locked python scripts/phase_c.py preflight
# Only after explicit approval of the printed estimate:
uv run --locked python scripts/phase_c.py run --confirm --env-file .env
```

The single fixed S2/S4 evaluation has separate output, cache and counter paths.
It resumes quota interruptions and never retries a normally completed answer.
Local status is in `results/v1_1/cache/phase_c_worker.json`. The continuation
generates the comparison, verifies it, commits locally and stops before Phase D.
After completion, `scripts/phase_c.py check-report` reproduces all new metrics
without credentials or model assets. The ordinary publication check verifies
both original and post-hoc results and the generated README/report sections.

If judging exhausts its formatting allowance, completed answers and scores are
retained. `scripts/continue_phase_c_scoring.py --confirm --env-file .env` scores
only untouched items after a recorded exhausted recovery; it cannot publish an
incomplete comparison. A missing-score reporting exception requires a separately
saved owner authorization, committed before residual API analysis. The approved
exception preserves all generation metrics, reports judged-metric denominators,
and leaves the affected answer unclassified in failure analysis. It never
substitutes a score or authorizes another grading attempt. The ordinary
`scripts/phase_c.py run` then verifies that authorization and finishes only the
already approved comparison, checks and local commit.

## Optional author spot-check

The review tools work offline from the saved v1.1 evaluation. They make no API
calls and do not modify frozen questions, gold, predictions, scores or metrics.
Preparing the worksheet does not count as human validation and does not block
later publication work.

```sh
uv run --locked python scripts/build_spot_check.py --open
uv run --locked python scripts/build_spot_check.py --check
```

The local page is `results/v1_1/spot_check/review.html`. Complete **Answer coverage**
first, then **Gold validity**. It samples 40 answer-point pairs, balanced across
S2/S4 and question type, and 25 different gold questions. System identities and
automated decisions are omitted from the page. Source paragraphs are shown in
full. For unanswerable questions, an empty excerpt does not establish absence
from the corpus; mark a point ambiguous if you cannot verify it.

Drafts save in browser storage when available. **Download draft** also saves a
portable JSON file; **Load saved JSON** restores it. The completed export requires
every decision, your name and an attestation that you personally reviewed the
items without AI assistance or viewing the automated decisions. Do not have an
AI complete this file and describe it as a human review. Review remains optional.

After completing the review, download `spot_check_responses.json`, then run:

```sh
uv run --locked python scripts/score_spot_check.py --responses ~/Downloads/spot_check_responses.json
uv run --locked python scripts/score_spot_check.py --check
uv run --locked adalat-agent reproduce-publication
uv run --locked adalat-agent reproduce-publication --check
```

The scorer saves the submitted labels separately in
`results/v1_1/spot_check/human_labels.json` and writes
`results/v1_1/human_spot_check.json`. It rejects drafts, missing/duplicate IDs,
different worksheets and nonhuman submissions. Completed labels are preserved;
different later submissions cannot silently overwrite them. Keep a copy of your
download. No completed human-results file is created by the worksheet builder.

Gold confirmation uses all sampled points, including ambiguous points as
unconfirmed. Agreement and Cohen's κ use paired human/automated point decisions;
confidence intervals resample questions, retaining both systems together. Constant
labels can make κ undefined. The report lists flags without changing frozen gold
or historical scores. Once actual author labels exist, the provenance section
adds the limited author spot-check and its intervals; otherwise it retains the
automated-evaluation wording. This is not independent expert validation of the
whole benchmark.

## Final publication

`adalat-agent reproduce-publication` regenerates original figures alongside the
versioned comparison's PNG/SVG charts. Saved chart-input JSON retains the plotted
values and scored denominators; `--check` validates these inputs and numerical
outputs without comparing platform-dependent image bytes. The unscored judge
item remains separate from agent failures.

`results/v1_1/publication/metrics.json` derives the final CV facts from the original
metrics, corpus statistics, retrieval investigation and post-hoc comparison.
The three generated bullets link every numerical claim to those fields. The
retrieval bullet reports the retained configuration and the observed paired
change; it makes no claim that an encoder fix improved performance. Existing
test inputs, judge scores and historical evaluation metrics remain sealed.
