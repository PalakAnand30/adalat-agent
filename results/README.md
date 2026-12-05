# Current research artifacts

The public tree contains the current reproducible evaluation and supporting evidence.
[Evaluation provenance](../README.md#evaluation-provenance)
describes the automated labels and grading limitations.

| Path | Contents |
| --- | --- |
| `metrics.json` | Headline aggregates, confidence intervals, model identities and cost definitions |
| `analysis/analysis.json` | Failure analysis and corrected answerable-only paired citation comparisons |
| `analysis/failure_tags.jsonl`, `analysis/issue_review.json` | Diagnostic labels and recorded benchmark/judge inconsistencies |
| `report.md`, `tables/`, `charts/` | Generated findings, numerical tables and PNG/SVG figures |
| `error_examples.md`, `error_traces/` | Illustrative failures with public tool actions and explicit split labels |
| `release/inputs/` | Checksummed prediction histories, frozen questions, judge/reference decisions, cost events and selected evidence |
| `release/validation.json` | Fresh clean-clone validation record |
| `release/publication_audit.json` | Public-file and credential scan summary |
| `retrieval_sanity/` | Saved lexical paragraph-lookup queries, rankings and report |
| Corpus manifests and statistics | Final source objects, selected judgments, processing/citation diagnostics and counts |
| `v1_1/documentation_audit/` | Separate presentation facts, dev-only latency review and protected baseline hashes |

From the repository root, run `uv run --locked adalat-agent reproduce-publication`
to recalculate numerical results and render publication outputs. Add `--check` to
verify deterministic text/tables without rerendering figures. No API keys, full
corpus, model weights or new inference are needed.

Original public tool actions omit model requests/responses and private reasoning.
The evidence bundle contains gold/cited excerpts, not the full searchable corpus.
See `../DATA_SOURCES.md` for attribution and transformations. Private historical
artifacts remain local; the saved-results workflow does not require their raw
caches, operational manifests or archived source duplicates.
