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
