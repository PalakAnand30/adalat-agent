# Adalat Agent v1.1: retrieval, validation and write-up fixes
## Specification for Codex

Read this whole file, plus `README.md`, `DECISIONS.md`, `BUILD_GUIDE.md` and `results/report.md`, before doing anything.

---

## 0. Working rules

**Phased work.** Do one phase at a time. At the end of each phase: run `ruff check .`, `pytest` and `adalat-agent reproduce-publication --check`; update `DECISIONS.md` with any design decision; commit locally with a conventional commit message; then stop and report (what you did, test results, numbered user actions, open questions). Wait for "continue to Phase X". Push only when the user asks.

**Test-set protection (most important).**
- The 60-question test set stays frozen. Never edit its questions, gold labels or saved v1.0 predictions/scores.
- All tuning and investigation use the dev set and the new retrieval-dev set (Phase B) only. Never inspect test predictions, test retrieval results or test gold paragraphs to make a decision.
- Exactly **one** new test run is allowed in this sprint (Phase C), with a configuration chosen on dev and **recorded and committed in `DECISIONS.md` before the run** (pre-registration). It is reported as a clearly labelled post-hoc run ("v1.1, configuration selected on dev after v1.0 results"), always alongside the unchanged v1.0 results.
- If a bug is found after the test run, fix it, re-run only what the bug affected, and disclose it in the report.

**Versioning.** Tag the current commit `v1.0` before any change. v1.1 outputs go to new paths (`results/v1_1/…`, new index directories). `reproduce-publication` must keep reproducing v1.0 exactly and additionally reproduce v1.1 from saved files.

**Costs.** Before any API run, print an estimate (requests, tokens, USD from the configured prices) and wait for my "run it". Cache all responses. Budget ceiling for the whole sprint: USD 5, unless I approve more.

**Honesty.** Every number in the README, report and `cv_bullets.md` must be generated from saved result files. Report null and negative results as plainly as positive ones.

---

## Phase A: README and repository clean-up (no new experiments)

1. `git tag v1.0`.
2. **Remove internal process language** from all generated public docs (README, report, cards, CV bullets): no "Phase 6", "Phase 7", "byte for byte" or worker/run jargon. Rewrite those notes in plain terms (e.g. "Paired citation precision is computed on answerable questions only, matching the headline metric; this corrects an earlier version that included unanswerable questions."). Make the change in the report/README generators, not by hand.
3. **Headline.** Replace the opening of "Findings at a glance" with a one-sentence takeaway generated from metrics, in plain English, e.g. "On this corpus, single-shot RAG achieved most of the agent's correctness at roughly 1/7 of the API cost; retrieval, not reasoning, was the main bottleneck." Only keep each clause if the metrics support it; compute the cost ratio rather than hard-coding it.
4. **Answerable-only correctness.** In the headline findings and main results table, show answerable-only correctness next to overall correctness for every system, and add one line explaining that the 15 unanswerable questions lift the overall score.
5. **Over-abstention as a named finding.** Add a short bullet in the findings stating false-abstention rates on answerable questions (S2, S4) with CIs.
6. **Latency explanation.** Investigate why S1 (a single API call) has p95 ≈ 61s while p50 ≈ 0.6s. Break latency into model time, in-call retries and rate-limit or timeout waits using the saved attempt records. Add a footnote explaining what drives the p95 values for S1, S2 and S4. If the saved records cannot separate these, say so.
7. **Shorten the README.** Keep: title, research question, AI-assistance disclosure, findings at a glance, try-it-without-keys, what is implemented, a short methodology, main results table, provenance, top limitations, reproduce, repository map. Move all extended tables into `results/report.md` and link to it. Target: the README reads in under 5 minutes.
8. **About box.** Prepare the exact description and topics in your report. If the GitHub CLI (`gh`) is installed and authenticated, ask me before running `gh repo edit` with:
   - description: "Tool-using legal research agent vs single-shot RAG on Indian Supreme Court judgments, with a paired, cost-aware evaluation"
   - topics: `rag`, `llm-agents`, `legal-nlp`, `retrieval`, `evaluation`, `faiss`, `bm25`, `tool-calling`
9. Regenerate docs, run checks, commit, stop and report.

## Phase B: retrieval investigation (dev only)

Goal: explain why dense retrieval scores so low, fix it if it is a setup problem, and choose the best retrieval configuration on dev.

1. **Build a retrieval-dev set** that does not favour exact word overlap:
   - the 20 dev questions with their gold paragraphs;
   - plus about 100 synthetic queries: sample corpus paragraphs (**excluding every paragraph cited in test gold labels, and every paragraph from test-gold documents**), and have the API model write a natural research question answered by that paragraph, phrased with low lexical overlap (reject queries whose word-level Jaccard overlap with the paragraph exceeds a threshold you choose and record). Store with the target paragraph ID.
   - Keep the existing lexical paragraph-lookup diagnostic too, and report both.
2. **Audit the dense setup** and report each finding:
   - embedding model name and whether it requires query/passage prefixes (e.g. "query: " / "passage: " for E5, an instruction for BGE queries), and whether they are applied;
   - paragraph token lengths versus the model's maximum sequence length (percentage truncated);
   - vector normalisation and FAISS index metric (inner product on unnormalised vectors is a common bug);
   - number of candidates per retriever before fusion, and the RRF constant.
3. **Compare configurations** on retrieval-dev (Recall@1/5/8/10, MRR, bootstrap CIs):
   - BM25 only;
   - dense as-is; dense with any setup fixes;
   - one or two stronger free embedding models that run on CPU (e.g. `BAAI/bge-base-en-v1.5`, `intfloat/e5-base-v2`), with correct prefixes and chunk handling (split paragraphs over the max length into overlapping windows that map back to the paragraph ID);
   - hybrid RRF with the best dense model, with and without weighting toward BM25;
   - optionally, BM25 or hybrid top-50 followed by a CPU cross-encoder reranker (e.g. `BAAI/bge-reranker-base`), with its latency.
   Write new indexes to new directories; do not overwrite the v1.0 index.
4. **End-to-end dev check.** For the top 2 retrieval configurations, run S2 (RAG) and S4 (agent) on the 20 dev questions (show cost estimate first). Also analyse dev over-abstention: for answerable questions where the system abstained, was a gold paragraph retrieved or read? If evidence was seen but the model still abstained, you may test one revised abstention instruction on dev; record it as a candidate change.
5. Write `results/v1_1/retrieval_investigation.md` with all findings, tables and a recommended configuration, then **stop and show me before Phase C**.

## Phase C: pre-registered single test run

1. After my approval, write the final v1.1 configuration (retrieval settings, embedding model, any abstention instruction change, everything else unchanged from v1.0) into `DECISIONS.md` under "v1.1 pre-registration", with the reason for each choice from dev evidence. Commit this **before** running anything on test.
2. Show the cost estimate, then run S2 and S4 with the v1.1 configuration on the 60 frozen test questions, once. (Run S5 too only if it costs under USD 1 extra.)
3. Score with the unchanged v1.0 evaluator and judge settings. Report v1.1 next to v1.0 for every metric, plus paired differences: S4-v1.1 vs S4-v1.0, S2-v1.1 vs S2-v1.0, and S4-v1.1 vs S2-v1.1. Recompute the failure taxonomy for v1.1.
4. Add a "v1.1: retrieval fixes (post-hoc)" section to the report and README, labelled as described in Section 0, including results that did not improve. Stop and report.

## Phase D: human spot-check tooling (optional user task, about 2 hours)

Prepare everything so the user can validate a sample of labels, but do not block the sprint on it.

1. `scripts/build_spot_check.py` creates a local HTML review page (`results/v1_1/spot_check/review.html`, opened in a browser, saving to a JSON file the user downloads or a local Gradio page that saves directly) with two short blinded tasks:
   - **Gold validity (25 test questions, stratified by type):** show the question, the gold answer points and the cited gold paragraphs' text. The user marks each gold point as correct and supported / incorrect / ambiguous, with an optional note.
   - **Judge validity (40 answer-point pairs, sampled across S2 and S4 test answers):** show the gold point and the system answer; the user marks covered / not covered. **Do not show the judge's decision.**
2. `scripts/score_spot_check.py` computes: share of gold points the user confirms, and user–judge agreement with Cohen's κ and bootstrap CIs. It writes `results/v1_1/human_spot_check.json`.
3. If the file exists, the report and README show these results in the provenance section ("human spot-check by the author on N items"); if not, they keep the current wording. Never change frozen gold or scores based on the spot-check; list flagged items in the report instead.
4. Stop and report with instructions for the user.

## Phase E: final regeneration

1. Regenerate README, report, charts and `cv_bullets.md` (3 bullets, every number traceable to metrics files; one bullet about the agent-vs-RAG cost finding, one about the retrieval diagnosis and its effect).
2. Run full checks and `reproduce-publication --check` for both v1.0 and v1.1 from a clean clone.
3. Commit, stop and give me a short summary of what changed and the final headline numbers. Push when I say so.
