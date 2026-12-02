# Design decisions

Adalat Agent was built by Palak Anand with AI-assisted coding using OpenAI Codex.
This log records the choices needed to understand the current implementation.
Run identities, frozen datasets and measurements are recorded in the saved
artifacts; [README.md](README.md#evaluation-provenance) explains evaluation provenance.

## Focused judgment corpus

Choose bail/personal liberty and motor accident compensation rather than the full
Supreme Court collection. A focused corpus makes source inspection and citation
linking feasible while retaining connected cases. The selection window, keywords
and quality filters are explicit in `configs/data.yaml`. The resulting findings
are about this corpus, not Indian law as a whole.

## Paragraph evidence and stable identifiers

Use judgment-body paragraphs as retrieval and citation units. Stable `doc_id#pN`
identifiers connect retrieval, tool exposure, final answers and gold support.
This is more auditable than citations to opaque fixed-length chunks, although PDF
extraction/numbering errors and long paragraphs remain limitations. Editorial
headnotes are not treated as judgment-body evidence.

## Hybrid retrieval

Combine BM25 and sentence-transformer/FAISS rankings with reciprocal rank fusion.
RRF avoids assuming that sparse and dense scores share a scale. Dense retrieval
uses token windows to avoid silently discarding long paragraphs. The saved lexical
lookup diagnostic does not establish hybrid superiority; its rankings and report
are retained so that this design choice can be challenged with evidence.

## Custom agent loop and bounded tools

Implement planning/tool execution directly instead of using an agent framework.
The five tools expose search, bounded reading, citation links, case lookup and a
structured finish. Pydantic validation, bounded repair, explicit truncation and
step/token budgets make malformed calls and budget exits observable. Tool result
visibility is tracked separately from unexposed raw retrieval hits.

## Shared model interface and fair comparisons

Use one model interface for API and local backends. Baselines and agents share the
corpus, output contract and scoring definitions. The closed-book condition has no
retrieval; the citation-tool ablation changes only the configured tool availability
within its intended comparison. The local/API experiment changes several model and
backend properties together, so it does not isolate model size.

## Frozen questions and traceable attempts

Use dev for prompt/settings decisions and freeze test bytes before evaluation.
Keep append-only prediction histories rather than replacing failed attempts with
successes. Exact model IDs, prompt versions, seeds, dataset hashes and original
trace hashes remain available in the publication inputs and recorded metadata.
Alternative gold and benchmark ambiguities are flagged without rewriting scores.

## Cost reservations and response caching

Reserve a conservative request cost before sending it, then settle known usage or
retain uncertain liability when billing is unresolved. Include retry charges in
measured generation cost. Cache responses for resumption; keep raw provider caches
and credentials local. Local API cost excludes hardware/electricity, and measured
active latency excludes idle waits between attempts.

## Automated grading and statistical reporting

Use a fixed point-coverage rubric and factual-claim support decisions. Compare the
judge with a separately authored automated reference on dev; retain provenance
instead of describing it as independent human validation. Bootstrap questions,
not individual claims, and use paired draws for system comparisons. Faithfulness
excludes answers without factual claims; exact gold-overlap citation metrics can
penalize valid alternatives. Type-level comparisons remain exploratory.

## Diagnostic failure labels

Apply explicit trace rules first, then semantic adjudication for residual cases.
Use one primary label with documented precedence to support counts and examples.
These are diagnostic hypotheses, not established causes. Expose benchmark/judge
issue flags and verbatim evidence while preserving the original measurement.

## Saved-results release

Ship the current source, tests, settings, report, figures and the minimal
checksummed reproduction inputs. Keep operational logs, rejected settings,
old worker snapshots, duplicate source archives and model caches local. A scripted
regression fixture remains under `tests/fixtures/`, separate from measured results.

The public replay demo uses saved dev answers and makes no model calls. Actual
browser screenshots show an answer and abstention. A separate clean-clone check
validates the locked environment and report arithmetic without new inference.
Human review and broader experiments remain future work, not completed claims.

## v1.1 documentation review — Phase A only

Follow `ADALAT_V1_1_SPEC.md` Section 0. Tag the published baseline as `v1.0`
before any change. Keep the evaluated questions, gold, saved predictions,
scores, original settings and numerical CSV tables unchanged. An opaque hash
snapshot under `results/v1_1/phase_a/` records the protected baseline; local
copies are checked when present. No prompts, retrieval configuration or index
are changed in this phase.

Presentation uses the already-published aggregate metrics. Show overall and
answerable-only correctness together because unanswerable controls raise the
overall average. Compute the agent/RAG API-cost ratio from saved means; do not
claim retrieval is the causal bottleneck from diagnostic labels alone. Keep
over-abstention and the inconclusive paired interval visible. Move extended
tables to the research report so the README stays concise.

Latency investigation reads only dev prediction metadata and whitelisted dev
transport timings. It exports no question, answer, gold or retrieval text.
Explicit HTTP 429 sleep can be separated from client elapsed time; pure model,
network and timeout durations cannot be reliably separated. Dev timing supports
the retry mechanism, not an attribution for individual test-tail latencies.
Never inspect test answers, test retrieval or test gold to choose changes.
The existing reproduction check mechanically consumes sealed test inputs to
verify arithmetic; it is not a new evaluation or an investigation for tuning.

New explanatory facts and the dev-only timing projection live under
`results/v1_1/phase_a/`. Public documentation is regenerated from those facts and
the unchanged measured results. The original documentation and scientific files
remain available at the `v1.0` tag; current numerical output stays identical.
CI uses the full publication check rather than injecting extended corpus or
retrieval tables into the concise README. Future versioned experiment outputs
must use separate paths and reproduce alongside the original results.

No API inference is authorized or performed in Phase A. The sprint ceiling is
USD 5; any API work requires a printed request/token/cost estimate and the
owner's explicit “run it”. A later single test evaluation requires a dev-chosen
configuration committed here before that evaluation and a post-hoc label. That
work is outside Phase A.

Prepare the exact GitHub About description/topics without editing the remote.
The GitHub CLI is absent in this workspace. Finish lint, the full test suite and
publication reproduction, commit locally with a conventional message, then stop.
Neither the tag nor the commit is pushed without a new explicit request.

## v1.1 retrieval investigation — development only (in progress)

Keep the original corpus, index, test questions, predictions, scores and scientific
settings read-only. New experiments use `configs/v1_1/`,
`data/indexes_v1_1/` and `results/v1_1/`. Verify the baseline hashes before
work and each development episode. The only permitted test-label access is
an automatic projection of paragraph IDs to exclude entire test-gold documents
from synthetic source sampling; no test question, answer or gold text informs
selection. Also exclude dev-gold documents from synthetic sampling to keep the
two cohorts distinct.

Sample one paragraph per document, with fixed seed and interleaved legal areas.
Require a natural paraphrased question and an exact supporting quote. Record
word-set Jaccard at most 0.15 and question lengths in the saved policy. Preserve
the API drafts. Restore only whitespace differences when every non-whitespace
character matches a contiguous source span; never repair substantive content
or question wording. The first approved physical-POST limit was reached before
the target count. The owner subsequently approved the saved bounded extension;
both authorizations and all charges remain recorded. Generation and the later
development evaluation have distinct approval scopes.

Audit prefixes, token-window coverage, vector norms and index similarity before
attributing poor retrieval to a setup error. Compare the original MiniLM with
one stronger CPU encoder, BGE base English v1.5, pinned to the revision in the
new configuration and data notice. Follow its official query-only instruction,
reserve instruction tokens in query windows, and retain overlapping passage
windows mapped to the original paragraph IDs. Use exact inner-product search
over normalized embeddings. Keep optional E5 and cross-encoder experiments
deferred to limit candidate search, CPU time and added complexity.

Compare lexical, dense and hybrid rankings with equal candidate depths; test
balanced RRF and a single BM25-weighted alternative. Preserve the dense window
offsets when constructing hybrid snippets, matching the original behavior.
Report Recall@1/5/8/10 and reciprocal ranks at common depths 10 and 50, with
question-bootstrap intervals. Exclude unanswerable questions from retrieval
gold metrics. Report real dev, synthetic and the old lexical diagnostic as
separate cohorts. Choose the two end-to-end candidates by real-dev Recall@8,
then real-dev MRR@10, with a stable name tie-break; neither synthetic nor lexical
diagnostic scores decide this shortlist.

The pending end-to-end development plan uses the unchanged S2/S4 prompts,
generation limits and evaluator. Alternate the two existing credential
environment variables, share response caching, and enforce the shared USD 5
sprint ledger. A separate printed preflight and owner approval are required
before this API work. Include judging explicitly in that approval, with a
bounded call allowance and additional spending caps, rather than assuming
the earlier synthetic-generation approval covers it. No test evaluation or
Phase C pre-registration is authorized by Phase B.

The development driver initially paused on any model error. A locally rejected
over-limit request exposed that unnecessary pause. Retain that terminal answer
as a measured failure and continue the remaining approved episodes, without
retrying it or changing the agent, prompts, limits or evaluator. Record the
driver resume and per-session source hashes; this changes scheduling, not
scientific settings. Cost exhaustion still pauses the run.

Further diagnosis superseded the initial interpretation of those errors. The
new two-client credential wrapper delegated admission bounds to the first
client while completing some calls through the second. Independent adaptive
prefix observations could disagree, including during evidence clipping. This
was an implementation error in the new wrapper, not a retrieval result. Mark
the initial end-to-end execution invalid; preserve its answers, scores, source
hashes and costs for audit. It does not enter configuration selection or the
reported semantic comparisons.

Both credentials now share the same `PromptBudget` object, reproducing one
original ModelClient's behavior across key changes. A regression test observes
a prefix through either client and verifies that both admission bounds agree.
Repeat the same approved development pairs in a new output directory, using
cached identical requests where applicable. No agent prompt, model setting,
scientific limit, gold label or evaluator is changed. Durable counters include
the invalid attempt and cap the corrective continuation at the original total
generation calls and token allowance, total judge calls, role spending limits
and sprint ceiling. The printed repair preflight records remaining allowances;
this is a bounded repair of the approved comparison, not another candidate
experiment. Comparative costs use the corrected execution, and the report
separately discloses invalidated setup charges and total sprint spending.

Provider quota rejections are operational interruptions, not completed semantic
answers. Preserve them in append-only history and resume only HTTP-429 episodes;
never retry a normally completed answer. Directly try the other available key
on rejection, and do not advance credential rotation for a cache hit. Saved
provider messages subsequently confirmed daily token limits on both distinct
credential organizations. Respect each reported refill time, waiting in bounded
intervals without new model calls or increased spending limits. Keep the pending
request in memory while waiting so its completed trajectory does not need to
restart repeatedly. Record routing attempts and external quota queue durations.
Shared counters count backend attempts across fallback, corrections and scoring;
definitively rejected requests consume a call slot but generate no tokens.

Reported active latency excludes explicitly recorded external quota queues,
matching the exclusion of idle gaps in the original evaluation, and retains
HTTP retry waits and earlier recorded attempt time. Full raw timing and queue
durations remain available separately. A single local continuation script owns
the remaining sequential API work, generates the report from saved inputs,
checks unchanged sources and frozen artifacts, runs lint/tests/offline
reproduction, and commits only Phase B paths. It stops if guards fail and never
starts Phase C or pushes remotely. Its live status and quota cooldowns are local
operational files under the ignored response-cache directory.

## v1.1 retrieval investigation — completed

Recommend `hybrid_minilm_balanced` from the saved development comparison. The rule uses mean S2/S4 answerable correctness, then the predeclared real-dev retrieval shortlist order. Full estimates and paired intervals are in `results/v1_1/retrieval_investigation.md`; selection is provisional and does not establish a held-out improvement. No abstention-instruction candidate was tested. The initial wrapper error is disclosed and its invalidated answers excluded. Quota failures are retained as append-only attempts and resumed with direct key fallback and shared prompt accounting. External quota queueing is separately logged and excluded from active latency, while HTTP retries and earlier recorded attempt time remain included. Normally completed answers are never retried. No test evaluation occurred.

Finish local lint, tests and offline reproduction before the local commit. Stop here; Phase C requires the owner's next instruction, a committed pre-registration and separate API cost approval. Do not push.
