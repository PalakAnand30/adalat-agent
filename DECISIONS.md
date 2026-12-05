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

## v1.1 pre-registration

Register `hybrid_minilm_balanced` for S2 and S4 on the frozen test split, once. The completed dev investigation recommends retaining the original balanced MiniLM hybrid. Both alternatives' answerable correctness and paired intervals are recorded in `results/v1_1/retrieval_investigation.json`; no test answer, retrieval outcome or gold text was inspected for this choice.

Retain the pinned MiniLM revision, normalized inner-product FAISS search, overlapping paragraph windows, BM25 parameters, balanced reciprocal-rank fusion and candidate depth from the original retrieval settings. Keep the model, prompt, seed, temperature, tool set, abstention instruction and all agent budgets unchanged. The fixed v1.0 correctness/faithfulness evaluator and judge settings are reused. The full exact configuration is in `configs/v1_1/test_preregistration.json` (SHA-256 `3465d8c8fbdd48ffc6ff3bb2443f387ead962904d3f7091f7d2df81859425a58`).

No retrieval change was selected, so this is a post-hoc replication rather than evidence that a retrieval fix caused improvement. Report it as "v1.1, configuration selected on dev after v1.0 results" alongside every unchanged v1.0 result. Provider aliases are unversioned; differences can reflect backend variation despite fixed seeds. Omit optional S5 because its full conservative generation bound exceeds the extra-dollar condition. No additional candidate or test split is allowed.

Use a new test-only response cache and separate output/counter paths. Retain shared prompt accounting across keys and quota-aware resumption. Resume operational quota interruptions without retrying a normally completed answer. Active latency excludes separately logged external quota queues. Failure labels retain the original automatic precedence and use a fixed AI review for residual cases; they remain diagnostic hypotheses.

Commit this registration before inference. Phase approval does not authorize API spending: print a separate full generation/judging/analysis estimate and wait for the owner's explicit Run it. Enforce the shared sprint ceiling and the approved stage call, token and USD limits. Stop after Phase C; do not perform human-spot-check work or push remotely.

## v1.1 operational correction — stage-cost metadata

Before judging began, static inspection found that the grader substage (coverage/faithfulness) could overwrite the cost-ledger stage. Reverse the metadata merge priority so the registered judge/failure-review role always wins, retaining the substage separately. This corrects enforcement of existing stage caps; it changes no model request, prompt, evaluator, retrieval setting, scientific limit or gold label. No judged output required replacement.

Safely pause with no active billing reservation, retain every completed generation pair, and resume the same registered evaluation. An unfinished episode may resume from cached requests. Preserve its partial trace. Add a regression test for the actual adapter context and per-session runtime provenance. The original registration and preflight remain immutable. A committed exception allows only the two disclosed bookkeeping-source revisions; all original model, prompt, evaluator and retrieval hashes remain enforced.

Correction record: `configs/v1_1/test_accounting_correction.json`, SHA-256 `4891743b8cef4ca8fd12002c917dca8b21c7e07ccccb566867926215c471a829`. This is the Section 0 bug-correction exception, not a second configuration or test evaluation. Disclose it in the comparison report.

## v1.1 authorized judge-format recovery

Generation finished for every registered pair. The unchanged judge exhausted its
formatting allowance on one faithfulness packet because its evidence mappings did
not respect inline citations. Preserve the failed replies and every completed
score. The owner explicitly approved the saved recovery proposal with “ok”: one
additional cycle of at most four requests for that packet, with the same model,
seed, prompts, output allowance and validators, within the existing spending caps.
The original pre-registration remains unchanged; this is an explicitly authorized
exception to its formatting-attempt limit, not a second test generation.

Archive the rejected cache records with their checksums before replacing only
those cache entries. The approved recovery also exhausted its allowance without
a valid support response. Record the outcome, usage and charges in
`results/v1_1/test_evaluation/judge_recovery_outcome.json`; retain both cycles in
the append-only judge history. Do not retry this item again or invent a score.

Continue only the untouched judging jobs through the original scorer, under the
original role and sprint caps. Record exhausted items separately and skip them on
resume. This changes scheduling only; incomplete judging still blocks the final
comparison, failure analysis and completion checks. A separate proposal to report
missing judged metrics is awaiting the owner's decision. Do not silently exclude
the item, alter the judge rubric, claim completion, start Phase D or push.

## v1.1 authorized missing-score reporting exception

The owner explicitly selected “Report the missing score and finish Phase C”. All untouched judging jobs have finished. Retain the one exhausted judge item as missing, without inventing a score or making more grading attempts. This is a disclosed exception to complete scoring in the original pre-registration; the original scoring rubric, validator, prompts and every completed score remain unchanged.

Use all generated answers for citations, abstention, trajectory, generation cost and latency. Use available scores for correctness and faithfulness and matching eligible questions for paired differences. Show every metric denominator. Do not describe missing judging as an agent success, failure or no-claim answer. Exclude it from score-dependent failure attribution and show it separately as unclassified. Failure rates use the scored agent cohort. Original v1.0 results remain complete and unchanged; bootstrap intervals do not capture potentially systematic scoring missingness.

A separately committed adapter handles reporting eligibility and residual failure review with the exact original residual-review prompt and validators; the original registered scientific sources remain hash-protected. The adapter and continuation sources are pinned in the authorization. The original API role/call/token/spending caps still apply. No new test generation, model selection, judge tuning, manual validation claim, Phase D work or remote push is authorized.

Authorization: `results/v1_1/test_evaluation/missing_score_reporting_authorization.json`, SHA-256 `367a1dae36e9567865cf2e04488e935ae1b1c379131a990115a0f5cd51e9e827`.

## v1.1 residual-review payload packing correction

The residual diagnostic stage locally rejected an over-limit serialized JSON request before inference. Remove JSON syntax whitespace only when the original conservative input bound exceeds the existing limit. Preserve every field and text value, the fixed instruction, model, seed, limits and original validators. A round-trip regression test checks exact data preservation. Retain the completed review and resume only unfinished analysis; do not increase any call/token/cost allowance. This is an operational packing correction under the specification’s bug-fix rule, not test-driven judge tuning. The unchanged original scientific sources remain protected, and the revised adapter hash and prior authorization hash are recorded in the reporting authorization. Disclose the correction in the generated comparison.

Updated authorization SHA-256: `85c6187cd0cc6c04fb9c880ab70f18fc8f8186c656c17687698c9d4e99a60b69`.

## v1.1 post-hoc test comparison — completed

The single pre-registered S2/S4 evaluation is complete. All results and paired confidence intervals are generated from saved predictions and the unchanged evaluator. The original test set, v1.0 predictions, scores and metrics remain sealed. No retrieval configuration change was selected, so this is a clearly labelled post-hoc replication. Failure taxonomy is recomputed with original automatic precedence and saved residual AI review; labels remain diagnostic. No human validation is claimed. The separately authorized missing-score exception, if present, is disclosed with per-metric denominators; no missing score was imputed. Stop after local checks and commit; wait for the next phase and do not push.

## v1.1 optional author spot-check tooling — Phase D

Prepare an offline HTML worksheet, without API work or automatic annotation. Use
the completed v1.1 answers and valid point decisions, the frozen test questions
and saved paragraph evidence; do not tune any scientific setting. Keep a
deterministic source-hash-bound sample with seed 42. Sample 25 gold questions
across four types (six per type, with the extra assigned by seeded type order).
Then sample five different questions per type shared across S2/S4, one uniformly
chosen gold point per system/question: 40 answer-point pairs over 20 questions.
Exclude gold-review questions and the recorded missing judge score from judge
sampling. No answer-quality signal or judge Boolean affects selection.

Keep system identities, source joins and automated point decisions out of the
review page. Rebuild the scorer's hidden join from sealed inputs rather than
embedding an answer key. Display the complete selected support paragraphs; an
empty support set does not prove unanswerability. Use a clear ambiguity option.
Handle all question/answer text as untrusted text and escape embedded JSON.
The page makes no network requests, saves local drafts, imports downloaded JSON
and exports complete labels only after a personal human-review attestation.

The scorer requires every sampled point exactly once, the worksheet identity,
human provenance and the author's attestation. It never infers human review from
the existence of a file or an earlier delegation to AI. Keep submitted labels
separate and do not silently overwrite completed annotations. Never create the
human-results JSON from an incomplete worksheet or a scripted example. Synthetic
test annotations live only in temporary test directories.

Compute confirmed gold points over all sampled points, counting ambiguous as
unconfirmed. Bootstrap questions for both gold confirmation and judge agreement
with 1,000 resamples, seed 42; keep both sampled systems together. Report κ as
undefined for constant labels, not perfect agreement. Flagged items remain
diagnostic and never change frozen gold, predictions or evaluator scores.

Publication reproduction verifies the worksheet and, only when actual labels
exist, recomputes the author spot-check. Generated provenance then describes this
limited author sample rather than independent expert validation. Without real
human labels, public provenance wording remains unchanged. Preparing the tooling
completes Phase D; doing the review is optional and does not block Phase E.
Finish lint, tests and offline reproduction, commit locally and stop. Do not
start Phase E or push without the owner's instruction.

## v1.1 optional author spot-check tooling — completed

The blinded worksheet, portable draft flow, strict label importer, question-cluster statistics and conditional publication hooks are implemented and checked. Browser navigation, local resume, download/import and rejection of a different worksheet passed without external network requests. The saved verification records lint, formatting, the full test suite and reproduction of both original and post-hoc results. Frozen inputs and existing publication numbers are unchanged. No API calls, completed human labels or human-results JSON were produced. Review remains optional; stop here and wait for the next phase.

## v1.1 final publication — Phase E

Regenerate all presentation from saved results without new inference. Preserve
the original evaluation, explicitly label its README table v1.0, and keep the
post-hoc comparison alongside it. Replace outdated future-work wording with a
link to the completed dev retrieval investigation. No original numerical metric,
question, gold point, score, model setting or retrieval index is changed.

Derive `results/v1_1/publication/metrics.json` from the sealed original metrics,
corpus statistics, dev investigation and versioned test comparison. Generate
exactly three CV bullets, with source-field comments: implementation/benchmark,
agent-versus-RAG cost and paired correctness, and retrieval diagnosis/selection
with its observed post-hoc effect. State null findings plainly; the unchanged
retriever cannot establish that a retrieval fix improved performance.

Add separate PNG/SVG comparison charts with saved numerical inputs, preserving
the original figures. Show the available-score denominators and display the
unclassified judge item separately from agent failure categories. Correctness
intervals do not account for potentially systematic scoring missingness. Existing
source hashes and the optional review sample remain intact. No completed human
labels are manufactured, and absent actual author labels provenance stays
automated.

Validate separate clean Git clones of the untouched v1.0 tag and a snapshot of
the final candidate, with fresh locked environments, full checks and offline
reproduction. Keep validation outputs under the new publication directory and
leave historical release metadata alone. Exclude validation-control files from
their own source manifest to avoid circular hashes; document the candidate
snapshot rather than implying that the pre-validation HEAD contains the changes.
Detailed local logs and the source archive stay ignored. Preserve the working
HEAD/index throughout validation, then make the final conventional local commit.
Stop and report; do not push or edit GitHub metadata without the owner's request.

## Publication wording and credential-routing clarification

This update changes presentation only: no experiment, model request, frozen input,
prediction, judge score or retrieval setting changes. Generate the retrieval
diagnosis from saved lexical and real-dev Recall@8 and from the selected balanced
hybrid's dev false-abstention records. Count absence of any gold paragraph in the
saved retrieved IDs; do not substitute "not exposed" or combine the other dev
configuration. These are strict gold-overlap diagnostics, not proof that every
alternative source was irrelevant. Compare the paired replication difference
with the paired agent-minus-RAG gap without treating either as a causal effect.

The API backend used two configured credentials, `GROQ_API_KEY` and
`GROQ_API_KEY2`, for the same provider, model and inference settings. Provider
responses identified distinct organizations with separate reported quotas. The
client selected an available credential, advanced its order after an uncached
response, and could try the other credential after a quota rejection. Cache hits
did not advance the order. If both were unavailable, it waited for the reported
quota recovery time. This did not change either credential's provider limit or
the shared experiment call, token and cost caps.

Both clients shared prompt-size accounting and response caching. The initial
wrapper-accounting error, invalidated dev execution, its charges and all retry
records remain in the history. Retain the earlier explanations rather than
rewriting historical records. External quota queues are separated from active
latency; in-call retry sleeps remain included. Saved dev timings support the
quota/retry explanation for long tails but cannot isolate pure model computation
or assign an exact decomposition to each test p95.

Keep operational review details in this log and the full versioned report.
Public summaries retain a single missing-score footnote with its bounds, and
state the automated provenance without administrative approval language. The CV
has three generated findings with metric-field references. Run lint, tests and
offline publication reproduction, commit locally, and do not push until asked.
