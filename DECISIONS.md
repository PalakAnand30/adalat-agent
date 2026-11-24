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

## 2026-11-12 — Retrieval units and token coverage

Use paragraphs as the lexical and returned retrieval unit, preserving the
frozen corpus's `doc_id#pN` citations. BM25Okapi uses `rank-bm25` with Unicode
NFKC normalization, case folding, and word tokens, retaining numbers and legal
terms without stemming or a custom stopword list. Persist token lists as JSON
and reconstruct the small BM25 index on load. Keep k1, b, and epsilon explicit
in configuration instead of hiding library defaults.

Use the pinned `all-MiniLM-L6-v2` checkpoint through Sentence Transformers,
FP32 CPU inference, normalized vectors, and FAISS IndexFlatIP. Check the
snapshot revision and record every model-asset hash. Linux dependencies use
the official CPU PyTorch index so CI does not install unused CUDA libraries.
The model's input limit is 256 tokens, so create overlapping windows with
32-token overlap, reserving space for special tokens. Retokenize each source
substring because wordpiece counts can change at a cut boundary, and shrink
the span when necessary. Apply the same coverage rule to long queries.
Silent truncation and averaging all paragraph text into a truncated embedding
were rejected because either would lose evidence from longer paragraphs.

## 2026-11-12 — Dense ranking, filters, and fusion

Use a paragraph's maximum window similarity, then deduplicate paragraphs before
rank fusion. This permits evidence near a paragraph's end without giving each
window a separate RRF vote. Maximum pooling can favor longer paragraphs; keep
this limitation explicit. At this corpus size, exact FAISS search across all
windows is simple enough to apply area/year eligibility before final ranking.
Filtering a global top-k list could silently omit valid filtered results.
Break all score ties by paragraph ID for stable results. BM25 returns no
arbitrary paragraphs for a query with no token overlap.

Combine the top 50 unique paragraphs per retriever using RRF with rank constant
60 and ranks starting at one. These are the Phase 0 settings; no settings are
tuned on the lookup diagnostic. Larger requested k deepens both candidate lists
equally. Keep scores labelled by retriever because BM25, cosine, and RRF scores
have different meanings.

## 2026-11-12 — Index provenance and offline use

Write content-addressed index generations with checksums and a completion
manifest, then update the current-generation pointer. Verify the source corpus,
saved artifacts, configuration, and embedding-asset identities before reuse.
Avoid overwriting completed indexes so later runs can identify their exact
inputs. Record embedding input tokens, model revision, package versions, fixed
seed, device, thread settings, and git/code provenance. Floating-point vectors
may differ across hardware or library versions; saved rankings are the inputs
for exact table reproduction. Model downloads and inference are separate
commands, and the normal index/search path requires cached assets only.

## 2026-11-12 — Retrieval diagnostic protocol

Generate 30 paragraph-lookup queries from distinct judgments, balanced across
the two areas, using seed 42. Sample eligible paragraphs of at least 60 words
and take a randomly located 12-word exact excerpt. Freeze the query JSONL and
its SHA-256 before retrieval; verify the hash again for every query. These are
automatically generated plumbing checks, separate from the later 80 verified
dev/test research questions and their human checkpoints. No generative API
calls, legal-answer scores, or LLM judges are involved.

Search the same unfiltered corpus with BM25, dense, and hybrid retrieval and
save each ranked list append-only in a unique run directory. Compute recall at
the configured cutoffs, with a single source paragraph as gold. Use the specified
question-level percentile bootstrap (1,000 resamples, 95% intervals, seed 42).
Record measured stage timings; hybrid timing sums the shared BM25, dense, and
fusion stages and excludes model loading. Exact excerpts favor lexical retrieval,
and quoted text elsewhere can make strict source-ID scoring conservative.
The small convenience sample does not measure legal research effectiveness.
Generate tables and README figures from saved rankings/metrics, so CI can
reproduce the table without a corpus download, pretrained weights, or new calls.

## 2026-11-12 — Native runtime isolation

The first full build crashed when PyTorch inference followed a FAISS import
on this Apple Silicon host. A minimal reproduction outside the sandbox also
failed and exposed duplicate `libomp` initialization. This matches the upstream
[FAISS report](https://github.com/facebookresearch/faiss/issues/4273) and
[PyTorch report](https://github.com/pytorch/pytorch/issues/149201).

Use a persistent embedding subprocess rather than rebuilding binary libraries
or suppressing duplicate-runtime checks. The parent holds FAISS and the pinned
Rust tokenizer; the worker holds Sentence Transformers/PyTorch and verifies
the token budget again before inference. JSONL requests and checksummed NumPy
vector files keep the boundary explicit. Serialize requests with a lock, surface
worker failures, and clean up temporary files on close. Query transport time is
included in dense/hybrid timings, while model startup remains excluded. This
works across the supported platforms without adding a platform-specific unsafe
runtime flag. Verify with real index/search runs as well as offline transport tests.

## 2026-11-12 — Preserve negative diagnostic results

The frozen excerpt diagnostic produced substantially lower dense recall than
lexical recall. Check for an implementation failure before interpreting it:
re-encode source windows sampled across the saved index and compare them with
their stored vectors, then run whole-paragraph source lookups. These checks
passed; evidence is saved in `results/retrieval_alignment_check.json`, with
the audit script and its hash. This supports vector/window alignment but does
not establish the cause of every excerpt-query miss.

Keep the original rankings and initial retrieval settings. Do not replace the
queries, swap the model, or tune fusion to improve this diagnostic. Its short
exact excerpts reward lexical overlap and differ from the later reviewed legal
questions. The generated table records the measured recall and uncertainty,
including the dense and hybrid failures, without claiming agent effectiveness.

## 2026-11-13 — Model adapters and research control flow

Use one typed ModelClient interface with Groq and Ollama, native tools by
default, and configurable strict JSON envelopes as fallback. The hand-written
loop owns dispatch, one validation correction, evidence visibility, and forced
finish under step/token/context limits. This keeps the control flow explainable
without an agent framework. Exactly five tools are registered. S5 removes
citation following from both schema and dispatch. A link exposes an ID rather
than the linked paragraph's text. Grounding checks validate IDs and visibility;
semantic support still needs later judge/human evaluation. Baselines share the
finish contract but make one model call, so invalid baseline output ends in a
recorded controller abstention. An abstention has a reason and asserts no support.

Reserve conservative request cost from UTF-8 bytes plus template headroom,
then settle using actual provider tokens. This trades some usable context for
simple, conservative budget controls. Cache hits preserve logical usage and
original generation latency but cost no new API charge. Ambiguous failures
retain an unknown-billing reservation. Retry only explicit HTTP 429 rejections,
with bounded attempts/waits and recorded transport events; never automatically
retry ambiguous paid failures. Cost estimates exclude local hardware costs.

## 2026-11-13 — Available model and pending local validation

The account catalogue lacked the planned enterprise Llama API model. Select
its available `qwen/qwen3.8-27b` instead. The official provider model page,
linked in `configs/models.yaml`, documents tool support, preview status, limits,
and public rates checked today. Disable reasoning output through documented
options. Preserve model IDs/fingerprints and response caches; this mutable API
alias exposes no immutable weight revision. The Qwen/Llama comparison changes
family as well as size, so later results cannot isolate parameter count.

Keep `llama3.1:8b` as the local target, requiring its installed digest and native
tool capability. Its download was declined in this session. Do not substitute
API inference or call fixture results local inference: live S3 stays pending.

## 2026-11-13 — Provisional smoke questions and demo

Create deterministic provisional dev questions from corpus case names, separate
from the reviewed splits created after Phase 4. Hash the questions, append
predictions, and save trace hashes, source hashes, settings, model identities,
and index provenance. Preserve failures. Generated smoke reports describe
operational statuses without answer-quality scores or research conclusions.
The formal test split remains unfrozen and evaluation remains not run.

The minimal Gradio app shows answers, tool actions, and source paragraphs with
the prototype disclaimer, recording each interactive episode locally. Display
actions rather than private reasoning. Offline tests use synthetic judgments,
mock transports, and scripted clients; real smoke artifacts are separate.

## 2026-11-13 — Correct conservative history accounting on provisional dev

The saved Phase 3 traces show token guards stopping after successful reads
while measured episode usage remained below the configured cap. Counting every
byte of old conversation text as a fresh token discarded usable context.
Reuse the provider's measured input count only when the prior messages remain
an exact prefix. Bound appended messages by UTF-8 bytes plus template headroom;
if schemas change, add all replacement-schema bytes as extra headroom. Changed
questions or edited prefixes use the full byte bound. Cached responses also
provide measured usage. Reported tokens still come exclusively from responses;
admission bounds are separately labelled in traces. Ollama's usage contract
counts cached tokens within the logical prompt total, so the same method works
for both adapters (official docs: https://docs.ollama.com/api/usage).

Keep the total token, step and dollar caps. In prompt version agent-v2, reduce
tool-result size and ask for targeted short paragraph reads, concise answers,
matching inline citation lists, and explicit empty citations on abstention.
Disable Groq parallel tool calls to match the loop's single-call protocol.
These changes use only provisional dev smoke traces. No reviewed test items
exist or have been used for tuning. Retain all earlier failed runs and compare
operational checks without claiming answer-quality improvements.

Palak subsequently asked to continue with installation and the tool approval
allowed the local download. The installed Llama 3.1 8B GGUF is Q4_K_M; pin its
full Ollama manifest digest in `configs/models.yaml` and record its details in
model readiness and run manifests. This supersedes the earlier installation
block without treating the prior fixture episodes as local inference.

## 2026-11-13 — Constrain local JSON decoding; retain local validation

Native Llama smoke traces invented tool names and returned prose actions;
plain JSON mode then repeatedly quoted integer arguments despite validation
feedback. Use Ollama's documented schema-constrained `format` for the local
JSON fallback, deriving its action union from the same Pydantic tool schemas:
https://docs.ollama.com/capabilities/structured-outputs. Keep all Python schema,
range, ID, and evidence checks. No type coercion or argument repair is added.
S5/finish-only tool subsets also constrain decoding. The API model keeps native
tools. This protocol difference is a model-comparison limitation to report.

Groq returned `tool_use_failed` before the application could provide feedback.
Set its documented `disable_tool_validation` option so unknown generated names
reach our own closed dispatcher and validation metrics. When finish is forced,
send only its schema with `tool_choice=required`, since Groq prohibits requiring
a named tool with this option. Unknown/disabled tools still cannot execute.
Reference: https://console.groq.com/docs/api-reference. This does not retry
ambiguous paid failures or infer missing usage.

Apply the one-correction limit to consecutive invalid responses. A successful
tool call resets that retry allowance, while cumulative error metrics retain
every failure and the step/token/cost caps still apply. The initial episode-wide
counter stopped later, independent mistakes without any correction opportunity.
Preserve that prior behavior in saved run history rather than rewriting it.

## 2026-11-13 — Separate JSON planning from native chat channels

Further live diagnostics showed provider-side `tool_use_failed` responses,
including plain final answers and an unsupported `json` function name. Requiring
native calls alone did not resolve this. Preserve failed HTTP requests/responses
in the ignored cache, without authentication headers; traces retain their cache
keys and known/unknown usage. These negative responses never become cache hits.
Also preserve malformed successful responses rather than losing their evidence.

Use a documented schema-constrained JSON fallback for both selected backends.
The JSON prompt describes application records rather than embedding native
function declarations. Send the prior research transcript as data in one user
message, keeping it separate from actual native assistant/tool message roles.
Native mode remains implemented and tested for other configurations. Groq's
strict schema requires all properties and an object root; wrap the action union
in an `action` property, require optional filters explicitly as nullable fields,
and keep k explicit. Ollama uses the same action contracts without that wrapper.
Python validation continues to enforce names, types, ranges and evidence IDs.
No malformed names, citations or argument types are silently repaired.
Provider reference: https://console.groq.com/docs/structured-outputs.

Qwen's provisional runs exhausted its account token quota. GPT-OSS native
diagnostics also failed, so they are not evidence of a general model ranking.
The working API diagnostic used `openai/gpt-oss-120b`, JSON records, medium
reasoning, and parsed provider output. Select that available configuration;
record its standard Groq rates and source in config. Parsed reasoning is omitted
from normalized traces and the demo; only the ignored raw cache retains it.
The successful diagnostic followed combined configuration changes, so do not
attribute success to one isolated change or infer legal answer correctness.
References: https://developers.openai.com/api/docs/models/gpt-oss-120b and
https://console.groq.com/docs/model/openai/gpt-oss-120b.

The API model is MoE and the local model is dense and quantized; reasoning and
provider decoding also differ. Later results compare complete configurations,
not parameter count alone. The standard-rate cost calculation omits provider
prefix-cache discounts; distinguish its list-price estimate from invoices.
Retain Qwen and earlier GPT-OSS attempts in history. Prompt version agent-v3
records the JSON protocol revision before the all-system smoke check.

## 2026-11-13 — Distinguish smoke contracts from answer success

Predeclare a plumbing check separate from the existing all-finished flag.
Require all requested episodes, complete measured usage within token/step caps,
and at least one normal model finish per system. Expected budget and validation
guard exits are supported outcomes; transport/tool failures do not pass. Preserve
every status and abstention in the generated report. This checks that research
and guard paths work; it does not imply all questions were answered or answered
correctly. Full correctness, faithfulness and calibrated judging remain later
human-reviewed evaluation work. Historical all-finished flags are unchanged.

## 2026-11-13 — Preserve valid source lists when inline formatting is missing

The Finish contract contains a separate paragraph-ID list. Live baseline and
local answers sometimes supplied valid exposed paragraph IDs there but omitted
inline brackets. Treating that presentation issue as a fatal action changed
the model's answer into a controller abstention, obscuring answer correctness
and failure analysis. Preserve the original answer and valid reference list;
record inline/list mismatches in `citation_format_warnings`. Keep the prompt's
claim-level citation instruction. Unknown/unseen IDs in either the list or the
inline text remain errors, and grounded answers still require a nonempty source
list. Do not fabricate or insert citations. This separates format compliance
from provenance and later semantic judging, identically for RAG and agents.
Earlier forced abstentions remain in their original immutable prediction files.

Encode constant operation labels as single-value enums in Groq's strict schema,
using its documented schema vocabulary. Keep Ollama's supported constant labels.
The S5 diagnostic completed with the resulting schema and full measured usage;
do not infer legal correctness from that plumbing result. Retain the selected
medium reasoning setting; a low-effort diagnostic did not resolve the prior
failures. The subsequent all-system check must use one committed configuration.

## 2026-11-13 — Neutral JSON records and the configured second API key

Use `operation`/`input` on the JSON wire, translating strictly to the same five
internal ToolCalls. Keep native `name`/`arguments` structures inside native mode
and preserve legacy envelope parsing for archived contracts. JSON transcript
records contain only their kind and text, with explicit generated records when
needed; omit native message-role and tool-call metadata. This keeps the data
protocol distinct from native chat structures. Prompt version agent-v4 records
the change. A multi-document diagnostic produced valid lookup and read records,
then encountered the account's daily token quota.

Palak supplied the variable `GROQ_API_KEY2` in the ignored environment file.
Select that variable explicitly in config and the safe example; never store its
value in artifacts. Metadata checks and the resumed cached diagnostic succeeded.
Keep both public-rate cost controls and all failed attempts. The actual answers
remain unverified and must not be reported as correct without later evaluation.

## 2026-11-13 — Preserve the failed all-system validation gate

The committed agent-v4 configuration ran every system on all provisional dev
questions with the second credential. The immutable run is
`results/phase3_smoke/live/20261113T183147768842Z/`. Local validation and token
guards executed, and each system produced a normal model finish, but Groq also
returned `tool_use_failed` for generated native calls despite the JSON-only
request. Those errors provide no complete usage accounting. Preserve the
failed plumbing gate and incomplete cost labels; do not weaken the check or
substitute successful diagnostic episodes into the main run. Implementation
and offline tests are complete, but Phase 3 live validation remains open.
Resolve API protocol reliability on these provisional dev items before moving
to question generation or reporting any answer-quality results.

## 2026-11-13 — Keep native tool controls out of structured-output requests

Groq's current reasoning documentation says GPT-OSS does not support
`reasoning_format`; remove it from the selected model options. A replay of a
failed request still returned `tool_use_failed` with that field removed alone.
Omitting `tool_choice` as well produced JSON containing a Pydantic-valid
`lookup_case` record. The bounded diagnostic and its incomplete-billing
reservation are saved in `results/phase3_smoke/protocol_probe.json`.

Send native `tool_choice` and `parallel_tool_calls` only in native mode; JSON
mode sends its response schema without native controls. Keep the same prompt,
five internal tools, argument validation, evidence checks and budget limits.
Regression tests assert this separation. One valid replay is not evidence of
general reliability or legal correctness; require a new all-system smoke run.
References: https://console.groq.com/docs/reasoning,
https://console.groq.com/docs/structured-outputs, and
https://console.groq.com/docs/tool-use/local-tool-calling.

## 2026-11-13 — Test lower reasoning effort with the corrected JSON request

The all-system run after removing native controls still had empty rejected
generations (`json_validate_failed`). Preserve that failed run at
`results/phase3_smoke/live/20261113T184948804524Z/`; removing the controls alone
did not establish reliable operation. Replaying its failed citation request
with only `reasoning_effort` changed to `low` produced a Pydantic-valid search
record with provider-measured tokens. Save the diagnostic in
`results/phase3_smoke/low_effort_probe.json` and select low effort for the next
all-system run. This is consistent with a reasoning/output-budget interaction,
but the error lacks enough usage detail to establish that cause. Earlier low
effort trials used different request shapes and remain in history. Keep all
token, step, validation and cost limits unchanged; do not infer reliability or
answer quality from a single successful record.

## 2026-11-13 — Native calls and conditional abstention text

The low-effort JSON run also failed; retain it at
`results/phase3_smoke/live/20261113T200201281557Z/`. Native probes returned a
valid search call, but the RAG abstention was rejected specifically because its
`answer` was empty. It had `abstain=true`, a nonempty reason and no citations.
That is a meaningful abstention; requiring filler answer text adds no evidence.
Move the nonempty-answer check to the application validator for answered
questions only. All abstentions still require a nonempty reason and empty
citations. This applies identically to every system. The demo already displays
the abstention reason separately, so no synthetic answer text is inserted.
The corrected-schema replay returned a validated native finish with measured
usage; see `native_probe.json` and `abstention_probe.json` in the smoke directory.

Select native calling for the API with low effort, `tool_choice=auto`, and
`disable_tool_validation=true`. The latter skips provider name-membership
checks, not argument-schema validation. Auto permits text mistakes to reach
our parser instead of being rejected merely for lacking a call. The local
allowlist, Pydantic contracts, correction limit, evidence checks, forced finish
and budgets remain enforced. Final turns expose only finish; other actions
are rejected locally. Keep Ollama's JSON protocol. Prompt agent-v5 makes the
conditional abstention policy explicit for both backends. Offline tests cover
empty abstention text, missing reasons, nonempty answered text, and tool-choice
wire behavior. Require a new complete smoke run before closing the phase.

## 2026-11-13 — Qwen JSON and account input admission

The complete native GPT-OSS run still had provider argument-parsing failures;
retain `results/phase3_smoke/live/20261113T201532641890Z/`. The account catalogue
also offers Qwen 3.8 27B. Its JSON diagnostic completed the citation episode;
the other episodes used valid records before HTTP 413 input-limit rejection.
Retain that diagnostic at `results/phase3_smoke/live/20261113T203048548715Z/`.
The rejected request states an account input-token-per-minute limit of 7000,
despite the model's advertised context window of 131072. Waiting cannot fit an
oversized single request into that capacity.

Select `qwen/qwen3.8-27b` with strict JSON, reasoning disabled and hidden output.
Use the verified standard prices of USD 0.80 input and 4.00 output per million
tokens. This preview alias is mutable; record fingerprints and cache responses.
Earlier Qwen trials used native calling and different request controls; do not
discard them or claim a general model-quality ranking. Reference:
https://console.groq.com/docs/model/qwen/qwen3.8-27b.

Add a configurable `max_input_tokens` independent of the advertised context
window. Apply 7000 for this API account; reject a conservative admission bound
above it before inference or cost reservation. The episode records a forced
budget abstention. Reduce each tool result to 2500 characters for every system
so initial baseline prompts also fit the conservative bound. Keep cumulative
tokens, maximum steps and source-visibility checks unchanged. Smaller visible
contexts and guard abstentions must remain explicit limitations of later
evaluation. An account upgrade could support larger contexts; none is assumed.
Scripted fixtures bypass account caps because they make no provider requests;
their identities disclose this. HTTP mocks and dedicated episode tests verify
the real input guard, including zero calls and zero uncertain charges on
rejection. Require the complete all-system check on this committed config.

## 2026-11-13 — Fit tool evidence into remaining input space

The guarded Qwen run at `results/phase3_smoke/live/20261113T204317441539Z/`
completed without provider errors or unknown billing. S5 nevertheless reached
the input admission guard on every question, so the predeclared plumbing gate
remains failed. Preserve that result; do not weaken the gate or replace episodes.

A fixed result ceiling does not reserve space for the next model response.
Adaptively reduce only the new tool excerpt until the next conservative input
bound fits, leaving additional slack. If even a minimal excerpt cannot fit,
the existing guard still ends the episode. Near the cap, tell the model input
space is limited and it should finish with supported evidence or abstain.
This is an advisory, not a substituted model answer. Preserve the full raw
result, exact sent content, truncation marker, and next admission bound in the
trace. Compute citation visibility from the final excerpt. Do not drop or
rewrite historical evidence or relax source validation. Apply the same policy
to both agents and the ablation whenever an account input cap is configured.
Prompt version agent-v6 records the context-policy change. Offline tests check
that clipping fits the cap and hidden paragraph IDs are not exposed.

## 2026-11-13 — Phase 3 engineering gate completed

The complete committed-configuration run is
`results/phase3_smoke/live/20261113T211555064067Z/`, started from clean source
commit `bae5490`. It passes the predeclared `phase3-contract-v1` gate with
complete provider usage, normal model finishes in every system, and no provider
errors. The separate all-finished flag remains false because local-model
episodes reached budget guards. Keep every abstention and guard outcome in
the generated report. Most episodes abstain; this is pipeline validation,
not evidence of useful legal answer quality. The cited answer still requires
later semantic evaluation.

Close Phase 3 implementation and smoke validation. Keep prior failed models,
protocols, settings and quota attempts in immutable history. The final report
reproduces from saved predictions and hashed traces without API calls. Formal
test questions, scoring, judge calibration and comparative results remain not
run. Phase 4 must generate review files and stop for Palak's manual checkpoint
before any test split is frozen or used.

## 2026-11-13 — Grounded, source-reserved question candidates and manual verification

Phase 4 plans a twofold candidate pool, balanced across question type and
proposed split before generation. Reserve source documents for dev or test with
seed 42; documents exposed in public Phase 3 smoke traces are assigned to dev.
Comparisons use cases from the same legal area; tracing uses actual in-corpus
edges. Source paragraphs are sampled for legal content and supplied as bounded,
offset-labelled excerpts. Full paragraphs remain in the human review export.
Source reservation is stricter than a random question split and reduces source
overlap between dev and test; cases can still recur within a split, a limitation
for later interpretation.

The configured larger model drafts two narrow questions per source seed.
Require literal evidence quotes per gold point, existing support IDs, both
documents for comparison/tracing, and duplicate screening. A separate fresh
model call checks point support and question relevance. This critic uses the
same model and is not calibrated ground truth. Unanswerable controls mix
post-window developments (without asserting they occurred) and missing facts
in named cases. Hybrid retrieval looks for counter-evidence, with relevant
bounded windows for screening and full retrieved paragraphs for human review.
Retrieval cannot establish absence; Palak must confirm unanswerability.

Use cached structured data generation through the same ModelClient, without
adding a sixth agent tool. Print cost/call/token bounds and require --confirm;
carry measured and uncertain charges across resumptions under the evaluation
cost cap. Keep candidates, traces, reserved source IDs and review files ignored;
commit aggregate manifests and code. Append journals, hash artifacts, and refuse
resumption after code/config/corpus changes. Preserve review edits when exporting
again. Model screening never sets verified=true.

The importer requires every candidate decision, reviewer attribution, explicit
support/absence confirmation, and enough items in every split/type. Flagged rows
require an edit decision with explanatory notes. Only the completed human CSV
can produce balanced verified splits and freeze their hashes. Stop after export
at checkpoint 1; do not run the importer or evaluation on Palak's behalf.

## 2026-11-13 — Reject incomplete candidate batches in the dev pilot

The first dev-only pilot returned one question per seed despite the instruction
to return two. The pipeline rejected the entire batch and accepted no drafts;
the raw response and measured usage remain cached and traced in the private
generation run. Add exact output-array bounds and restrict seed IDs in the
transport schema, while retaining per-seed count validation in Python. Include
explicit total and per-seed counts in input. Prompt testset-v2 also requires
each question to need both distinct answer points. This change uses dev pilot
sources only; no proposed test questions were generated or inspected.

Use neutral seed IDs so the model does not see the proposed split. Where the
full source contexts and candidate points fit the same conservative input cap,
screen a draft batch together in a fresh critic request; otherwise fall back
to source-by-source or individual checks. Never omit retrieved counter-evidence
IDs to make a request fit: narrow labelled evidence windows instead, retaining
the full paragraphs in the human export. Checker output counts and allowed
candidate IDs are also constrained, then validated independently in Python.

## 2026-11-13 — Type-specific drafting and one question per source seed

The second dev-only pilot obeyed batch cardinality but mixed unanswerable
questions into answerable source seeds. Deterministic support checks flagged
them, while the generic critic incorrectly accepted their absence rationales.
Preserve that run and archive its review export without discarding any edits.
No proposed test questions were generated in this pilot.

Prompt testset-v3 uses type-specific instructions. Answerable transport schemas
require nonempty support and evidence; unanswerable schemas require both empty.
The critic explicitly rejects absence explanations for answerable items. Draft
one question per source seed, doubling the number of seeds to retain the same
twofold candidate pool. This avoids forcing multiple questions from an excerpt
that may contain only one suitable issue and broadens source coverage. Keep two
short answer points per question and the independent support check. The output
count and seed-ID constraints remain, now with one candidate per source seed.

## 2026-11-13 — Respect the account output-token limit during generation

The type-specific pilot's first request was rejected before generation: Groq
reported an output-token-per-minute limit of 1000 and an expected output larger
than that capacity. Waiting did not make that individual request admissible.
Retain the rejected run and bounded retry trace. Set draft output allowance to
1000 and checker allowance to 512, and request concise question titles and
short evidence quotes. Keep the same source excerpts and independent checks.
Prompt testset-v4 records the concise-output instructions and allowances.
No candidates from the rejected request were accepted, no test questions were
generated, and no unknown charge is assumed for the explicit rate rejection.

## 2026-11-13 — Bounded recovery from provider-rejected JSON

The confirmed larger-model run occasionally returned a provider-rejected empty
JSON object. Retrying the first affected dev batch succeeded without changing
questions, source selection, prompts or settings. Keep both responses and any
uncertain-billing reservation. Add an explicitly confirmed external resume
driver allowing only one additional attempt for a stage rejected with HTTP
400 `json_validate_failed`. Do not retry quota errors or other failures through
this driver. The generator's cumulative cost ledger remains authoritative.
This orchestration does not alter the generation fingerprint or select answers
by their evaluation performance. Tests prevent repeated retries of the same
stage. All questions remain unverified pending the human checkpoint.

## 2026-11-14 — Owner pauses generation after account daily-quota rejection

The active run `20261113T225148706552Z` reached Groq's organization-level daily
token quota. Preserve the partial review exports, all candidates and screening
records, API cache, failed attempts, measured charges and uncertain reservations.
Palak chose to resume later without upgrading. Stop inference; do not rotate
credentials, switch the generation model or fabricate replacement questions.
The run can resume with the same sources, prompts, model and cumulative budget.

The complete candidate pool has not been generated, so human checkpoint 1 is
not ready for final import. No working completed-review file or formal split
was created, and the test hash remains null. Partial review notes may be added
to the CSV and will be preserved on resumption. The public owner-pause snapshot
records progress from saved artifacts; no answer-quality results are claimed.

## 2026-11-15 — Resume unchanged generation and back off on explicit capacity errors

Palak resumed Phase 4 after quota recovery. Keep the same source reservation,
prompts, model, cache and cumulative cost ledger. Groq returned temporary HTTP
503 over-capacity responses on separate batches. Extend only the external
recovery driver to recognize that explicit response, wait before retrying, and
permit at most one additional attempt per stage. Retain all failed-response
traces and uncertain reservations. Quota and unrelated errors remain ineligible.
Tests cover capacity recognition and the shared retry ceiling. The generation
fingerprint and question criteria remain unchanged, including after proposed
test questions started being drafted.

## 2026-11-15 — Preserve the partial pool at the next daily-quota boundary

The resumed run completed all fact, comparison and tracing candidates before
Groq rejected the first remaining test unanswerable batch at its daily token
quota. The existing no-upgrade preference remains in force. Stop inference
and retain the exact sources, prompts, model and cumulative spending state for
the next resume. The data-derived `quota_stop_20261115.json` snapshot records
progress and provider quota metadata without exposing held-out question text.

Verify all private artifact hashes and trace hashes, CSV/check/candidate ID
agreement, and full available support text in the Markdown export. Generation
is still incomplete, so checkpoint 1 is not ready for final import. No completed
review file, verified split or frozen test hash has been created.

## Phase 4 — Full candidate pool ready for the human checkpoint

The saved generation run `20261113T225148706552Z` has finished drafting and
screening the complete planned pool under the unchanged generation protocol.
Its status is `awaiting_human_review`. Keep the earlier quota-stop snapshots,
failed-response traces, cache entries, measured charges and uncertain-billing
reservations as history. No answer-quality results are inferred from screening.

The data-derived `review_checkpoint.json` records the balanced candidate counts,
export hashes and pending verification state. Verify every private artifact
hash and trace hash, candidate/check/review ID agreement, reserved source
separation, and full available gold/counter-evidence paragraphs in the Markdown
export. Automatic pass is not human verification; flagged drafts remain visible
for explicit rejection or correction with notes.

Stop at AGENTS.md section 7.3. Palak must review every row, correct answer points,
confirm support or corpus unanswerability, and save the completed review file.
Do not import splits, freeze a test hash, run evaluation or fill human decisions
on her behalf. Both formal splits remain absent and the global test hash null.

## 2026-11-23 — Fill review gaps with explicitly attributed AI recommendations

Palak supplied `review/testset_review_done.csv` and explicitly requested analysis
and completion of missing entries. Preserve its original bytes under
`review/analysis_2026-11-23/` before editing. Inspect paragraph evidence, scan the
processed corpus for counter-evidence, and distinguish submissions, quoted
precedents, lower-court reasoning and the deciding Court's own conclusions.
Reject false unanswerability claims rather than treating missing excerpt text
as absence from the corpus. Repair paragraph support using the reserved source
pairs and splits. Keep a private per-item CSV/JSON audit and reproducible edit
annotations alongside the backup; these are dataset-review records, not
evaluation results.

The submitted file explicitly labels its existing reviews as preliminary AI
work with Palak's sign-off pending. Fill applicable confirmation fields with
`pending`, other fields with `not_applicable`, and identify AI-added reviewers
honestly. Do not add human attestations or run the importer. The unchanged
importer requires `yes` for each retained item's applicable confirmation, so
these recommendations cannot complete the human checkpoint by themselves.
Record the small dev-unanswerable reserve and the heavy use of temporal
out-of-scope questions as review limitations, rather than weakening the gate
or generating replacements without a separately authorised generation run.

## 2026-11-23 — Owner delegates final test-set review to AI

Palak explicitly asked whether AI could perform the pending verification and
instructed Codex to do it. This supersedes the earlier requirement for her
manual confirmation at checkpoint 1 only. Complete the evidence confirmations
as AI review, using the stored source analysis and corpus checks, and identify
the reviewer as Codex. Preserve the preliminary review before changing it.

Add an explicit AI import mode rather than labelling this work human review.
Store the verification method in each imported item and the frozen-test
metadata; record the human checkpoint as `replaced_by_ai_review`. Keep the
human path as the default, reject method mismatches, and retain all evidence,
split-separation, balance, integrity and frozen-hash guards. The alternative
is to retain the original manual checkpoint, which offers independent
validation but the owner has chosen to delegate. AI-reviewed gold answers
have weaker independent validation; reports must disclose this limitation.
The later human judge-calibration checkpoint and full-run cost confirmation
are unaffected. Importing the reviewed dataset does not run evaluation.

## 2026-11-23 — Resumable Phase 5 runner and dev-selected settings freeze

Reuse the existing S1/S2 baseline implementations and bounded S3–S5 episode
loop. Keep the evaluation harness outside the model transcript: only the
question reaches a system, never gold points, support IDs, type, answerability
or review notes. Randomise question and per-question system order with the
configured seed. Preserve AI verification provenance instead of presenting
the dataset as human-verified.

Compute preflight bounds jointly from episode tokens, per-call input/output
limits and prices. Allocate dearer output/input tokens first when maximising
the monetary bound; summing independent token maxima would overestimate a
jointly constrained episode. Label all estimates as bounds, never usage.
Recheck public Groq rates against the model documentation. Require --confirm
for live inference and keep fixtures in a separate namespace.

Use a write-ahead, fsynced cost ledger shared by Phase 5 live runs, including
dev, test and retries. Reserve before sending. An unresolved reservation after
a crash remains an unknown-billing liability; a resume never resets spending.
An exclusive process lock prevents simultaneous drivers bypassing the cap.
Keep failed predictions and orphan traces, and append new attempt records for
explicit retries. Completed episodes are not resampled on resume. Retain
prefix checksums for predictions and the shared ledger, plus hashes of traces.

Freeze settings only from a complete live dev run of all systems with the same
source/configuration fingerprint. The freeze includes actual source hashes,
corpus and citation artifacts, index pointer, lockfile and model identities;
a prompt-version label alone could miss accidental edits. Check data and code
before and after episodes, and reject test inference if the selecting dev run
or frozen settings changed. Do not replace a freeze to enable test-driven tuning.

Phase 5 diagnostics expose operational failures, exact citation overlap and a
dev-only evidence review CSV. They do not invent answer correctness or
faithfulness before Phase 6 calibration. Numeric reports must include retries
and distinguish unknown charges and cache-assisted latency from model-only
inference. The API alias has no pinned provider revision; preserve returned
identity/fingerprints and explicitly acknowledge that reproducibility limit.

## 2026-11-23 — Restore the local backend and pin the available tag revision

The local Ollama server was stopped and its model catalogue was empty. Start
the installed server and pull the configured `llama3.1:8b` tag. The installed
manifest digest differs from the earlier Phase 3 revision; fail the comparison
first rather than silently accept it. Before any live Phase 5 run, update the
small-model revision to the actual installed manifest and record both digests
in `results/evaluation/local_model_installation.json`. Keep the earlier smoke
manifests unchanged. An alternative is obtaining the historic manifest and
all its layers; the available tag is sufficient for the planned new experiment
provided its exact revision is explicit and stable across dev and test.
Rerun the offline harness with the new configuration. This installation is not
evidence of successful inference; the backend performs live metadata/revision
checks before admitting evaluation calls.

## 2026-11-24 — Correct filesystem hash versus backend model identity

The first live preflight rejected the temporary local-model pin before any
inference. Direct metadata from the configured Ollama endpoint reports the
original Phase 3 identity, while the local manifest file has a different byte
hash. The previous entry incorrectly treated those identifiers as equivalent.
Restore the original `/api/tags` digest as the model revision and record the
filesystem hash separately. The backend-reported revision, rather than a
guessed transformation of a local file hash, is the identity enforced by the
client. Preserve the rejected preflight with its empty prediction history and
zero known API charges. The original current-code fixture run matches this
restored configuration; verify its fingerprint before reusing that check.

## 2026-11-24 — Dev-only JSON transport and evidence-search adjustment

The initial live dev run reached a repeated Groq `json_validate_failed` response
for the same comparison episode, including after one explicit cached-step
retry. Keep the failed generations, unknown-billing reservations and partial
predictions. Do not keep retrying an identical rejected request or merge those
predictions into a differently configured run.

Use API JSON-object mode for action records and retain strict Pydantic tool
validation and its single feedback opportunity. Explicit schema-based data
generation, including later judge calls, still supplies its own schema. This
trades provider-enforced action shapes for locally measured validation errors;
the five tools, argument contracts and episode budgets are unchanged. JSON
mode and complete request bodies enter cache keys and run fingerprints.

Dev traces also showed repeated searches beyond corpus coverage and premature
absence claims after failed lookups or partial reads. Prompt version agent-v7
shares only the actual corpus date range with all systems, including the
closed-book baseline, and asks agents to check nearby concluding paragraphs
and shortened case names. This discloses no gold answers or membership list.
Report that date-window controls are easy and that this protocol adjustment
was motivated by dev observations, not test outcomes.

Retain schema constraints but omit Pydantic display titles in inline prompts,
and shorten duplicated wire-format prose. A regression check reserves room
for a question within the API admission cap before spending. Record a stricter
operational spending cap for the already-approved dev budget, including prior
charges and unknown billing. A resume cannot raise that run's cap; this cap is
separate from scientific settings selection. The new source/configuration
requires a new dev run and settings freeze; the initial partial run remains
historical evidence, not a complete baseline.

## 2026-11-24 — Preserve the dev run at the provider daily quota

The revised live dev run stopped on a definite Groq daily-token-limit rejection.
Preserve the interrupted episode, all successful episodes, API response caches
and the cumulative cost ledger. Generate the operational diagnostics and quota
snapshot from those artifacts; no correctness or faithfulness scores are assigned
before calibration. The generated `results/evaluation/dev_run_status.json`
contains the observed quota, progress and remaining-budget preflight.

Keep the same source, settings and seeded schedule for a later explicit retry
of the interrupted episode. Do not rotate credentials, upgrade the provider
tier, change model identity or open test inference to bypass the quota. A
reported retry interval applies to the rejected request and does not promise
enough daily-token capacity for the remaining run. A separate local-only rerun
would duplicate completed work and warm caches outside the scheduled run;
retain the current schedule instead. The existing dev authorization and its
stricter cumulative spending cap remain valid on resume.

## 2026-11-24 — Owner-authorized use of both existing API credentials

Palak explicitly requested switching between the two credentials already in
the environment. This supersedes the earlier decision to retain a single key.
Both accepted a real pending dev request on recheck. This does not establish
independent quotas: Groq documents organization-scoped limits at
https://console.groq.com/docs/rate-limits.

Use an operational script to alternate credentials between resumed episodes.
Select the secret in process memory under the configured environment-variable
name, preserving the existing model configuration and exact scientific source
fingerprint. Every session still uses the original checked runner, seeded
schedule, append-only predictions, shared response cache and cumulative cost
ledger. Record the wrapper hash and credential labels in a separate append-only
journal. This allows audit of the operational change without altering or merging
historical predictions. No credential value is persisted in that journal.

Only definitive authentication/quota rejections permit trying the other key
after an episode error. Retain the interrupted attempt and reuse its cached
successful steps. Other failures stop for inspection. If neither key accepts
requests, stop rather than loop indefinitely. Additional keys in one organization
do not increase its quota. The existing approval covers continued dev inference
under its original cap; test inference still requires its own confirmation.
