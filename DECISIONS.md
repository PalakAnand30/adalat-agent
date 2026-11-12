# Decision log

Each entry records the choice, alternatives, and rationale. Setup choices are
initial hypotheses; only dev evidence may justify later tuning. Record the
change and its prompt/config version before freezing evaluation settings.

## 2026-11-12 — Scope and packaging

Implement only Phase 0 now: a Python 3.11 `src` package, `uv.lock`, Ruff,
pytest, a configuration-check command, and GitHub Actions. Use Hatchling as
the small build backend rather than adding a framework or a custom packaging
script. Install Pydantic and PyYAML at setup; add heavy corpus, retrieval,
analysis, and demo dependencies in their implementation phases. This keeps
setup and CI offline after installation and avoids downloading model stacks
that cannot yet be exercised.

## 2026-11-12 — Explicit configuration contracts

Use Pydantic v2 with unknown-key rejection and strict types for all five YAML
files, rather than unvalidated dictionaries. Validate positive budgets,
separate dev/test paths, the required tools, and the fixed experiment design.
These checks prevent configuration drift; they do not pretend to implement
runtime cost enforcement or checkpoint gates before their phases exist.
Document pending behavior in the README and command output.

## 2026-11-12 — Focused corpus selection

Initially select English judgments from 2010–2024 in bail/personal liberty and
motor accident compensation, aiming for 500 documents. Two areas keep manual
review manageable; adding service law now would broaden scope before checking
coverage. Use deterministic keyword eligibility and seeded area-balanced
sampling as described in `configs/data.yaml`; prefer in-pool citation links.
Log shortages rather than silently widening eligibility. Phase 1 must inspect
the metadata schema, measure link density, and record any selection revision.
The corpus is not yet downloaded and its size/link count is unknown.

## 2026-11-12 — Paragraph provenance and hybrid retrieval

Plan stable `doc_id#pN` identifiers so citations map directly to full extracted
paragraphs; arbitrary overlapping chunks would complicate gold labels. Plan
`rank_bm25`, Sentence Transformers' `all-MiniLM-L6-v2`, FAISS `IndexFlatIP`,
and reciprocal rank fusion. RRF combines ranks without pretending lexical and
dense scores share a scale. Pin the embedding repository revision instead of
mutable `main`. The encoder truncates long text, so deterministic embedding
windows must map back to the original paragraph. Retrieval settings are dev
starting points, not measured optima.

## 2026-11-12 — Model selection and unresolved identity

Plan Groq `llama-3.3-70b-versatile` for the larger brain and judge, and Ollama
`llama3.1:8b` for the local brain. Both provider pages advertise tool use; this
keeps the comparison within the Llama family while exercising API/local
backends. A different API model remains an option if account access is
unavailable; record that change before dev runs. The
[current Groq listing](https://console.groq.com/docs/models) requires enterprise
access with quoted rates, so API prices stay null rather than importing old
public prices. Phase 3 must verify account access and rates before paid calls.

Groq exposes a mutable model alias rather than a guaranteed weight revision;
record returned model IDs/fingerprints and acknowledge that limitation.
Ollama must record the full installed digest rather than a short web display
hash. Neither identity has been verified by inference in Phase 0. Reusing the
large model as judge reduces setup burden but risks model-family bias; human
calibration and a fixed rubric are required. Local zero API rates exclude
hardware and electricity and must be labelled accordingly in reporting.

## 2026-11-12 — Budgets and evaluation integrity

Initial agent limits are 12 steps, 32,000 total tokens, 2,048 output tokens per
call, 16,000 characters per tool result, and 15 paragraphs per read. These are
cost/context controls rather than performance claims. Use one malformed-call
retry and explicit truncation markers. Keep the five core tools; only S5
removes `get_citations`, with the same larger model as S4.

Configure a conservative $10 cap per full run, explicit `--confirm`, frozen
test-hash validation, and append-only predictions. Leave the manifest test hash
null until a genuinely verified test split exists. Checkpoint files remain
pending until Palak completes them. Keep dev/test sizes at 20/60, balanced by
type, and bootstrap defaults at 1,000 resamples, 95% confidence, seed 42, as
specified. Runtime enforcement is added with the evaluation runner.

## 2026-11-12 — Artifact handling and reporting

Ignore corpus files, credentials, caches, raw predictions/traces, and review
files by default. Keep aggregate results/manifests versioned; later phases
must provide a checksummed archive and restoration instructions for saved
predictions so a clean clone can regenerate tables. This avoids accidentally
publishing held-out questions and bulky responses. Use labelled synthetic
fixtures for CI. Leave all result cells as `not run`; generate numeric tables,
reports, and CV bullets only from actual results in later phases.

## 2026-11-12 — Source inspection and corpus implementation

The actual metadata has empty structured descriptions but useful subject
summaries in `raw_html`. Extend eligibility to visible HTML text after removing
the repeated translation disclaimer, then verify the same area's keywords in
the extracted judgment body. Require whole-phrase boundaries to avoid matching
names such as “Bailiff”. Use the actual decision date for eligibility and year
statistics: SCR reporting-year partitions sometimes differ. Keep source keys
unchanged. This corrects the initial metadata assumption without expanding the
legal areas or date window.

Download yearly parquet files and archive indexes, then only topic-eligible
individual English PDFs. Bulk yearly archives would download many irrelevant
judgments. The index establishes exact filenames (including `_EN.pdf`). Keep
concurrency modest, retry transient HTTP failures, stream with a size limit,
and append a checksummed provenance record only for completed downloads.
Reusing a cache requires its recorded checksum. Restoration uses the saved
source-object list and refuses changed bytes. The source is mutable; permanent
upstream deletion would still require an external archive in a later phase.

## 2026-11-12 — Extraction quality and paragraph meaning

Use pypdf with fontTools: the first real run exposed CFF Type1 fonts requiring
the latter. Include parser source, configuration, and dependency versions in
the cache fingerprint so an improved parser cannot reuse stale extractions.
No OCR is added now. Reject files without a recognizable judgment-body marker,
insufficient extracted text, low alphabetic content, or excessive page/stream
size, and retain source-specific exclusion reasons.

Remove SCR margin letters, page numbers at page edges, report headers, and
repeated/wrapped case-name headers. Exclude editorial headnotes before the
judgment delivery marker or heading. Keep those pages only for evidence of
parallel reporter identities. Split at printed top-level or decimal paragraph
labels; otherwise use blank-line boundaries. IDs use contiguous extraction
ordinals with PDF page ranges and original labels, rather than claiming the
ordinal is an official paragraph number. Quoted paragraphs and separate
opinions can repeat labels. Layout/OCR errors remain a limitation that the
later human support review must check.

## 2026-11-12 — Citation graph and final selection

Recognize SCC, SCR, AIR, INSC, SCC OnLine SC, and case-name strings. Normalize
formatting and common party suffixes conservatively. Resolve exact aliases to
a unique target; keep ambiguous, out-of-corpus, and self mentions explicitly.
Learn additional reporter aliases only from an explicit colon-separated
parallel citation anchored to a unique metadata reporter. Record where each
alias came from. Avoid fuzzy title matching, which can silently introduce
false graph edges. This prioritizes precision and limits recall; extraction
does not determine whether a case followed, distinguished, or overruled another.

Process the full eligible candidate pool before selecting the target corpus.
Rank by distinct in-pool neighbors, use seeded tie-breaking, and take balanced
turns across areas. If an area runs out, fill from the other area rather than
inventing cases or widening eligibility. Re-resolve citations against the
final selection to prevent dangling edges. Count distinct paragraph-to-case
links separately from distinct case-to-case edges. Corpus token counts use an
explicit Unicode word/punctuation regex; model billing tokens are measured
separately during inference.

## 2026-11-12 — Corpus artifacts and checks

Keep PDFs, extracted text, and parser caches ignored. Commit the selected
metadata, exact source-object list, alias evidence, exclusions, statistics,
and corpus manifest under the source's CC BY 4.0 attribution. Generate README
corpus tables from saved statistics. Validate schemas, hashes, graph endpoints,
and literal citation spans with `verify-corpus`; offline synthetic PDF and
HTTP-mock tests exercise parsing, quality rejection, citation resolution, and
download integrity without credentials or real legal text. Evaluation results
and the frozen test hash remain untouched until their authorized phases.

## 2026-11-12 — Findings from the corpus quality audit

A spot-check found that a generic “order passed by” phrase in an editorial
headnote could be mistaken for a judgment boundary. Require an explicit
delivery phrase or standalone judgment/order heading instead, and cover this
failure with a regression test. Prefer excluding an unclear boundary to
exposing editorial material as Court reasoning.

The source repeats an identical judgment PDF in different reporting-year
partitions. Deduplicate exact PDF SHA-256 values before graph construction,
keep the lexicographically first stable ID, and log the dropped record with
its retained ID. Broader case-name deduplication is avoided because separate
decisions can share parties.

“Motor Vehicles Act” also selected registration and tax disputes. Require a
compensation context phrase in both the metadata subject and judgment body,
as recorded in `configs/data.yaml`. This narrows the intended legal area
without introducing a new source or date window. Preserve the requested
target and explicitly report any shortfall; the required corpus-size range
remains 400–600. These revisions address source quality before any test set
or model evaluation exists.

Recognize an SCR margin letter immediately before a delivery marker, preserving
otherwise clear judgment boundaries in older report layouts. Pin the parser
source hash at import time so editing a source file during a long process
cannot label already-loaded code with the hash of newly written code. The final
recorded build must use a committed, stable implementation.
