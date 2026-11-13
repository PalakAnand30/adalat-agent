# Research artifacts

No evaluation runs have happened. `manifest.json` is an explicit empty initial
state, not evidence of a frozen test set or a completed checkpoint. A null test
hash must block evaluation once the runner is implemented.

Corpus construction has separate records in `corpus_manifest.json`,
`corpus_stats.json`, `source_objects.jsonl`, `selected_documents.jsonl`,
`citation_aliases.jsonl`, and `corpus_failures.jsonl`. These are actual data
processing artifacts, not model evaluation results. `restore-sources` restores
recorded bytes and `build-corpus --offline` rebuilds from local inputs. See the
root README for usage and limitations.

Phase 2 adds `retrieval_index.json` and `retrieval_sanity/`: frozen diagnostic
queries, append-only ranking files per run, run manifests, bootstrap metrics,
and generated tables. These short derived excerpts retain corpus attribution.
The diagnostic query freeze is separate from the human-reviewed dev/test set;
`manifest.json` must still say the answer evaluation is `not run`.

Keep aggregate metrics, tables, charts, reports, and manifests under version
control. Prediction JSONL, task traces, and response caches are ignored by
default: later phases must document their archival location, checksums, and
restoration so saved predictions can reproduce reports without API calls.
Append new predictions and traces; never silently overwrite a run.

Each run must record model IDs and revisions (including local digests and API
fingerprints when available), prompt versions, fixed seeds, configuration and
corpus hashes, the frozen test hash, git commit, tokens, cost, and latency.
Do not substitute a mutable API alias for an unavailable provider revision;
record that reproducibility limitation explicitly.

Phase 3 adds `model_access.json` (non-inference readiness checks) and
`phase3_smoke/`. Smoke predictions, provisional dev questions, traces, manifests,
and their hashes are committed exceptions to the general prediction/trace
ignore policy. They contain derived judgment excerpts with the CC BY 4.0
attribution in `DATA_SOURCES.md`. Response caches remain ignored. Failed runs
are retained; `latest_live.json` and `latest_fixture.json` select the report's
inputs. `report-agent` reproduces the smoke tables without model calls, corpus
files, or secrets. Scripted fixture tokens are explicitly labelled fixture
usage, never measured model inference. Interactive demo artifacts remain local.

`metrics.json`, `report.md`, `error_examples.md`, and charts will be generated
after real runs and human calibration. Unexecuted table cells say `not run`.
