# Legal research evaluation report

**Research prototype, not legal advice. Provisional automated evaluation.**

Gold labels, calibration references and semantic failure review were produced using AI. No independent human validation was performed. Results describe an automated evaluation.

Headline results use 60 frozen test questions per system. Intervals use 1000 question bootstrap resamples, seed 42, 95% confidence. Paired differences share the same question IDs.

## Findings

Retrieval is the main observed bottleneck on real dev questions. RAG saw gold in 0 of 9 false abstentions; the agent saw gold in 2 of 5 ([audit](#v11-retrieval-audit-and-replication)).

On the frozen test set, S4 correctness is 51.7 [39.2, 64.2]% and S2 is 45.8 [32.5, 58.3]%. The paired S4–S2 difference is +5.8 [-1.7, +14.2] percentage points. Its interval includes zero, so this set does not establish a clear overall advantage.

On answerable questions, S4 correctness is 35.6 [23.3, 48.9]% and S2 is 27.8 [15.6, 41.1]%. The 15 unanswerable controls lift overall scores, so answerable-only performance is reported separately.

**Over-abstention:** S2 falsely abstained on 55.6 [42.2, 68.9]% of answerable questions, versus 53.3 [37.8, 68.9]% for S4.

The S4–closed-book S1 correctness difference is +18.3 [+6.7, +30.8] pp. The closed-book condition has no paragraph evidence; its citation scores therefore reflect that evidence-access restriction.

The local agent S3 scores 17.5 [8.3, 27.5]%. The paired S3–S4 difference is -34.2 [-46.7, -23.3] pp. False abstention on answerable questions is 84.4 [73.3, 93.3]% for S3 and 53.3 [37.8, 68.9]% for S4. This comparison changes model family, quantization, backend and hardware as well as size; it does not isolate parameter count.

S4–S5 correctness differs by +5.0 [+0.8, +10.0] pp. S4 successfully used get_citations in 1 of 60 test answers (1 valid tool result(s)). The ablation changes tool availability and the prompt; sparse realized citation following prevents attributing the full difference to following citation links.

S4 known API cost is $0.011536 [0.010008, 0.013034] per question, versus $0.001575 [0.001521, 0.001638] for RAG. Local API charges exclude hardware/electricity, so zero API dollars do not mean zero total cost. Latency is recorded active execution time, including in-call retries and cache reuse, excluding idle waits between attempts; it is not end-to-end wall-clock availability.

- **citation tracing:** S4 40.0%, RAG 36.7%; paired difference +3.3 [-10.0, +20.0] pp.
- **multi document comparison:** S4 16.7%, RAG 3.3%; paired difference +13.3 [-0.1, +26.7] pp.
- **single document fact:** S4 50.0%, RAG 43.3%; paired difference +6.7 [-13.3, +26.8] pp.
- **unanswerable:** S4 100.0%, RAG 100.0%; paired difference +0.0 [+0.0, +0.0] pp.

Type comparisons are exploratory; intervals are unadjusted for multiple comparisons. Comparison questions remain difficult even where point estimates improve. Correctness on unanswerable controls also grades the explanation; the separate abstention flag can disagree.

S3: 51 of 60 test answers meet the failure definition. The largest primary category is budget_exhausted (24). S4: 37 of 60 test answers meet the failure definition. The largest primary category is retrieval_miss (21). S5: 38 of 60 test answers meet the failure definition. The largest primary category is retrieval_miss (28). These categories are trace-based diagnostic proxies, not verified causes.

Residual semantic review covered 18 dev/test cases and flagged 8 possible benchmark/judge inconsistencies. They remain visible in failure_tags.jsonl and the adjudication file. [Issue contexts and evidence](analysis/issue_review.json) are also exported. Original gold, scores and settings remain unchanged. Examples include conflicting bail-order dates and a supported claim marked unsupported. Reported errors can therefore include benchmark or judge errors.

On the separate lexical paragraph-lookup diagnostic, BM25 recall@8 is 100.0%, hybrid is 80.0%, and dense is 23.3%. This diagnostic favors exact lexical overlap and does not establish legal research recall. It also provides no basis for claiming hybrid retrieval dominates BM25.

## Systems and recorded identities

| System | Kind | Model | Revision | Disabled tools |
| --- | --- | --- | --- | --- |
| S1 | closed_book | qwen/qwen3.8-27b | unversioned provider alias | none |
| S2 | single_shot_rag | qwen/qwen3.8-27b | unversioned provider alias | none |
| S3 | agent | llama3.1:8b | 46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e | none |
| S4 | agent | qwen/qwen3.8-27b | unversioned provider alias | none |
| S5 | agent | qwen/qwen3.8-27b | unversioned provider alias | get_citations |
## Main results

| Metric (estimate [95% CI]) | S1 | S2 | S3 | S4 | S5 |
| --- | --- | --- | --- | --- | --- |
| answer correctness (%) | 33.3 [21.7, 44.2] | 45.8 [32.5, 58.3] | 17.5 [8.3, 27.5] | 51.7 [39.2, 64.2] | 46.7 [33.3, 59.2] |
| answer correctness answerable (%) | 13.3 [5.6, 21.1] | 27.8 [15.6, 41.1] | 5.6 [1.1, 12.2] | 35.6 [23.3, 48.9] | 28.9 [16.7, 42.2] |
| budget exhausted rate (%) | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 40.0 [28.3, 51.7] | 15.0 [6.7, 25.0] | 6.7 [1.7, 13.3] |
| citation precision (%) | 0.0 [0.0, 0.0] | 24.4 [12.2, 36.7] | 4.4 [0.0, 11.1] | 29.3 [17.0, 41.9] | 26.3 [15.2, 38.9] |
| citation recall (%) | 0.0 [0.0, 0.0] | 19.6 [10.0, 30.0] | 3.3 [0.0, 8.9] | 25.2 [14.8, 36.7] | 24.1 [13.7, 35.6] |
| correct abstention rate (%) | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 93.3 [80.0, 100.0] | 86.7 [66.7, 100.0] | 80.0 [60.0, 100.0] |
| cost usd per task | 0.000870 [0.000831, 0.000913] | 0.001575 [0.001521, 0.001638] | 0.000000 [0.000000, 0.000000] | 0.011536 [0.010008, 0.013034] | 0.010631 [0.009387, 0.012017] |
| document citation precision (%) | 0.0 [0.0, 0.0] | 32.2 [18.9, 45.6] | 12.2 [3.3, 22.2] | 38.9 [24.4, 53.3] | 38.9 [24.4, 53.3] |
| document citation recall (%) | 0.0 [0.0, 0.0] | 25.6 [14.4, 37.8] | 8.9 [2.2, 16.7] | 32.2 [20.0, 44.4] | 31.1 [18.9, 43.3] |
| faithfulness (%) | 0.0 [0.0, 0.0] | 76.0 [60.0, 90.0] | 55.6 [27.8, 83.3] | 83.0 [71.0, 94.0] | 76.5 [60.5, 90.7] |
| false abstention rate (%) | 37.8 [24.4, 53.3] | 55.6 [42.2, 68.9] | 84.4 [73.3, 93.3] | 53.3 [37.8, 68.9] | 57.8 [42.2, 73.3] |
| latency p50 seconds | 0.64 [0.50, 0.79] | 0.72 [0.64, 0.81] | 26.38 [23.31, 29.03] | 55.21 [29.65, 69.97] | 53.49 [38.79, 63.27] |
| latency p95 seconds | 61.12 [1.63, 120.80] | 61.00 [1.47, 121.36] | 59.15 [52.83, 66.21] | 294.21 [163.55, 353.72] | 281.85 [168.82, 324.42] |
| mean steps | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 6.92 [6.25, 7.57] | 5.18 [4.75, 5.60] | 5.05 [4.68, 5.45] |
| repeated calls | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 2.85 [2.07, 3.63] | 0.02 [0.00, 0.05] | 0.00 [0.00, 0.00] |
| tokens in per task | 492.23 [490.93, 493.60] | 1339.42 [1324.07, 1356.25] | 16720.90 [14679.62, 18808.57] | 12788.38 [10986.23, 14545.95] | 11657.95 [10190.80, 13269.64] |
| tokens out per task | 118.98 [109.48, 129.81] | 125.85 [112.93, 141.23] | 283.07 [260.59, 305.87] | 326.20 [297.16, 355.39] | 326.22 [295.75, 359.54] |
| tool call validity (%) | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 99.0 [98.0, 99.8] | 95.8 [93.3, 97.9] | 96.4 [94.5, 98.1] |

Faithfulness is conditional on answers containing factual claims. Denominators differ:

| System | All questions | Answerable | Unanswerable | Faithfulness answers | No-claim answers | Factual claims |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | 60 | 45 | 15 | 43 | 17 | 76 |
| S2 | 60 | 45 | 15 | 25 | 35 | 48 |
| S3 | 60 | 45 | 15 | 9 | 51 | 14 |
| S4 | 60 | 45 | 15 | 25 | 35 | 47 |
| S5 | 60 | 45 | 15 | 27 | 33 | 57 |

## Correctness by question type

| Type / correctness (%) | S1 | S2 | S3 | S4 | S5 |
| --- | --- | --- | --- | --- | --- |
| citation tracing | 13.3 [3.3, 23.4] | 36.7 [16.7, 56.7] | 6.7 [0.0, 16.7] | 40.0 [16.7, 63.3] | 26.7 [6.7, 53.3] |
| multi document comparison | 6.7 [0.0, 16.7] | 3.3 [0.0, 10.0] | 3.3 [0.0, 10.0] | 16.7 [6.7, 30.0] | 10.0 [0.0, 20.0] |
| single document fact | 20.0 [3.3, 36.7] | 43.3 [20.0, 66.7] | 6.7 [0.0, 20.0] | 50.0 [26.7, 73.3] | 50.0 [26.7, 73.3] |
| unanswerable | 93.3 [80.0, 100.0] | 100.0 [100.0, 100.0] | 53.3 [26.7, 73.5] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |

## Paired comparisons

| Pair | Metric | Difference (pp) [95% CI] | Paired questions |
| --- | --- | --- | --- |
| S3_minus_S4 | answer_correctness | -34.2 [-46.7, -23.3] | 60 |
| S3_minus_S4 | citation_precision | -24.8 [-38.5, -12.6] | 45 |
| S3_minus_S4 | citation_recall | -21.9 [-33.0, -11.9] | 45 |
| S3_minus_S4 | faithfulness | -20.0 [-60.0, +0.0] | 5 |
| S4_minus_S1 | answer_correctness | +18.3 [+6.7, +30.8] | 60 |
| S4_minus_S1 | citation_precision | +29.3 [+17.4, +42.2] | 45 |
| S4_minus_S1 | citation_recall | +25.2 [+14.4, +36.3] | 45 |
| S4_minus_S1 | faithfulness | +83.0 [+69.3, +95.5] | 22 |
| S4_minus_S2 | answer_correctness | +5.8 [-1.7, +14.2] | 60 |
| S4_minus_S2 | citation_precision | +4.8 [-6.3, +16.7] | 45 |
| S4_minus_S2 | citation_recall | +5.6 [-3.3, +15.6] | 45 |
| S4_minus_S2 | faithfulness | -6.2 [-15.6, +0.0] | 16 |
| S4_minus_S5 | answer_correctness | +5.0 [+0.8, +10.0] | 60 |
| S4_minus_S5 | citation_precision | +3.0 [-4.8, +11.1] | 45 |
| S4_minus_S5 | citation_recall | +1.1 [-2.2, +4.4] | 45 |
| S4_minus_S5 | faithfulness | -6.4 [-13.3, -0.8] | 22 |

- Paired citation precision is computed on answerable questions only, matching the headline metric; this corrects an earlier version that included unanswerable questions. Correctness comparisons are unchanged.
- Automated semantic failure adjudication uses saved contexts and verbatim evidence. Cause labels and issue flags are diagnostic hypotheses.

## Cost, tokens and latency

| System | Known USD / task [CI] | Input tokens [CI] | Output tokens [CI] | Active p50 seconds [CI] | Active p95 seconds [CI] | Uncertain USD total |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | 0.000870 [0.000831, 0.000913] | 492.2 [490.9, 493.6] | 119.0 [109.5, 129.8] | 0.6 [0.5, 0.8] | 61.1 [1.6, 120.8] | 0.000000 |
| S2 | 0.001575 [0.001521, 0.001638] | 1339.4 [1324.1, 1356.3] | 125.8 [112.9, 141.2] | 0.7 [0.6, 0.8] | 61.0 [1.5, 121.4] | 0.000000 |
| S3 | 0.000000 [0.000000, 0.000000] | 16720.9 [14679.6, 18808.6] | 283.1 [260.6, 305.9] | 26.4 [23.3, 29.0] | 59.2 [52.8, 66.2] | 0.000000 |
| S4 | 0.011536 [0.010008, 0.013034] | 12788.4 [10986.2, 14545.9] | 326.2 [297.2, 355.4] | 55.2 [29.7, 70.0] | 294.2 [163.6, 353.7] | 0.000000 |
| S5 | 0.010631 [0.009387, 0.012017] | 11658.0 [10190.8, 13269.6] | 326.2 [295.7, 359.5] | 53.5 [38.8, 63.3] | 281.9 [168.8, 324.4] | 0.039622 |

Known charges include all recorded generation attempts. Uncertain liabilities are separate. Tokens describe latest terminal trajectories, including cache hits. Prices are configured list prices, not invoice reconciliation; judge costs are excluded from per-system generation costs.


**Latency note.** S1: p50 0.64s, p95 61.12s; S2: p50 0.72s, p95 61.00s; S4: p50 55.21s, p95 294.21s. A logical model call can contain multiple HTTP attempts and rate-limit sleeps. Quota waits and retries dominate the long-tail latency observed in saved dev traces. Reported active p95 includes in-call retry waits and earlier failed attempts, while excluding idle gaps and separately logged external quota queues. It is not pure model compute time. Saved records cannot fully separate network, model compute and timeout durations or decompose individual test p95 values. See the [latency review](v1_1/documentation_audit/latency_review.md).

## Failure taxonomy

| Primary category / count · rate (%) [CI] | S3 | S4 | S5 |
| --- | --- | --- | --- |
| retrieval_miss | 23 · 38.3 [26.7, 51.7] | 21 · 35.0 [23.3, 46.7] | 28 · 46.7 [33.3, 58.4] |
| reading_miss | 0 · 0.0 [0.0, 0.0] | 1 · 1.7 [0.0, 5.0] | 0 · 0.0 [0.0, 0.0] |
| reasoning_error | 2 · 3.3 [0.0, 8.3] | 0 · 0.0 [0.0, 0.0] | 0 · 0.0 [0.0, 0.0] |
| citation_error | 0 · 0.0 [0.0, 0.0] | 1 · 1.7 [0.0, 5.0] | 0 · 0.0 [0.0, 0.0] |
| unsupported_claim | 0 · 0.0 [0.0, 0.0] | 1 · 1.7 [0.0, 5.0] | 2 · 3.3 [0.0, 8.3] |
| wrong_abstention | 2 · 3.3 [0.0, 8.3] | 2 · 3.3 [0.0, 8.3] | 4 · 6.7 [1.7, 13.3] |
| budget_exhausted | 24 · 40.0 [28.3, 53.3] | 9 · 15.0 [6.7, 25.0] | 4 · 6.7 [1.7, 13.3] |
| tool_error | 0 · 0.0 [0.0, 0.0] | 2 · 3.3 [0.0, 8.3] | 0 · 0.0 [0.0, 0.0] |

- A failure is incomplete gold-point coverage, unsupported factual claims, wrong abstention flag, or a non-finished terminal status; partial credit counts as failure.
- Precedence: terminal budget, terminal execution/validation error, failure to abstain on unanswerable, right-answer/wrong-citation signal, no gold discovered, visible gold not expanded by reading, then abstention despite gold read. AI adjudicates rest.
- Retrieval/reading labels use visible paragraph IDs from the saved action trace, including direct reads. Raw truncated-away results are not counted as seen.
- Gold overlap is strict; alternate supporting evidence, adequate search snippets and partially truncated reads can make these rules imperfect causal proxies.
- A repaired malformed call is not necessarily the primary cause of failure. Unresolved execution errors are counted as tool errors.
- An incomplete unanswerable explanation can fail point coverage despite a correct abstention flag. Automated primary-cause labels are diagnostic hypotheses.

[Example traces](error_examples.md) include explicit split labels; dev examples do not enter headline counts.

## Judge agreement

| Measure | Binary labels | Agreement (%) [CI] | Cohen's κ [CI] |
| --- | --- | --- | --- |
| point_agreement_all | 80 | 91.250 [83.333, 96.946] | 0.821 [0.639, 0.936] |
| point_agreement_llm_only | 58 | 87.931 [78.565, 95.312] | 0.753 [0.535, 0.901] |
| faithfulness_claim_agreement | 39 | 84.615 [71.051, 96.774] | 0.698 [0.454, 0.920] |
| Judge–human agreement | not performed | not measured | not measured |

Agreement with an automated reference measures consistency. The LLM-only row avoids inflation from deterministic empty/controller answers. Agreement intervals resample dev questions with all sampled systems grouped together.

## Retrieval diagnostic

| Retriever | Recall@1 (%) [CI] | Recall@5 (%) [CI] | Recall@8 (%) [CI] | Recall@10 (%) [CI] |
| --- | --- | --- | --- | --- |
| bm25 | 76.7 [60.0, 90.0] | 96.7 [90.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |
| dense | 6.7 [0.0, 16.7] | 23.3 [10.0, 40.0] | 23.3 [10.0, 40.0] | 30.0 [13.3, 46.7] |
| hybrid | 33.3 [16.7, 50.1] | 70.0 [53.3, 86.7] | 80.0 [63.3, 93.3] | 83.3 [70.0, 93.3] |

## Charts

![Correctness by type](charts/correctness_by_question_type.png)

![Correctness versus API cost](charts/accuracy_vs_cost.png)

![Primary failure categories](charts/failure_taxonomy.png)

Each chart also has an SVG export.

## Limitations and next experiments

- Automated labels and calibration references may share systematic errors.
- Unanswerable dev controls concern dates beyond supplied corpus coverage; abstention generalization is limited.
- Question/gold ambiguities and alternative supporting paragraphs remain in the frozen set.
- Provider alias revisions, rate limiting, cache reuse and hardware influence measured cost/latency.
- The API judge also generated the larger-model systems; shared-model bias is possible.
- Faithfulness excludes no-claim answers and separate abstention reasons. It checks source packets individually; jointly supported claims spanning packets can be undercredited.
- Exact gold citation overlap penalizes alternative valid paragraphs. A retrieved/read ID does not prove the decisive text survived truncation or that the model understood it.
- Primary failure precedence hides overlapping problems; recovered tool errors are not automatically the cause of a bad answer. Automated cause labels and benchmark issue flags are diagnostic hypotheses.
- These are one seeded run per system on a small focused corpus, not population-wide or multi-seed evidence.
- Bootstrap intervals condition on the frozen labels; they do not include systematic judge or annotation error.

Future dev-only experiments should audit ambiguous gold and judge attribution, improve case-name lookup and evidence visibility, and test retrieval choices and deliberate citation-following before freezing a new test protocol. No test-driven prompt or generation-setting changes were made here.

## v1.1: retrieval audit and replication

- **Retrieval:** BM25/hybrid Recall@8 is 100.0/80.0% on lexical lookup (n=30), versus 26.7/43.3% on answerable dev (n=15).
- **False abstentions:** on selected-hybrid dev, RAG saw gold in 0 of 9; the agent saw gold (retrieved or read) in 2 of 5 and read gold in 2. RAG abstains when retrieval fails; the agent sometimes abstains after reading evidence.
- **Replication:** paired agent v1.1−v1.0 -3.4 [-9.3, +0.8] pp (n=59); v1.1 agent−RAG gap +2.5 [-6.0, +10.2] pp (n=59). Both intervals include zero.

**v1.1, configuration selected on dev after v1.0 results.** Original hybrid retained.

| System | Version | Overall correctness (%) [CI] | Answerable-only (%) [CI] | Known USD/task [CI] |
|---|---|---|---|---|
| S2 | v1.0 | 45.8 [32.5, 58.3]; n=60 | 27.8 [15.6, 41.1]; n=45 | 0.001575 [0.001521, 0.001638]; n=60 |
| S2 | v1.1 | 45.8 [33.3, 57.5]; n=60 | 27.8 [16.6, 40.0]; n=45 | 0.001578 [0.001525, 0.001636]; n=60 |
| S4 | v1.0 | 51.7 [39.2, 64.2]; n=60 | 35.6 [23.3, 48.9]; n=45 | 0.011536 [0.010008, 0.013034]; n=60 |
| S4 | v1.1 | 49.2 [36.4, 61.0]; n=59 | 34.1 [21.6, 46.6]; n=44 | 0.010839 [0.009581, 0.012214]; n=60 |

Intervals condition on automated labels; gold overlap is a diagnostic proxy.[^unscored] [Full comparison](v1_1/test_evaluation/report.md).

[^unscored]: 1 of 120 answers unscored, not imputed; S4 mean over 60 questions bounded 48.3–50.0% (not a CI). [Details](v1_1/test_evaluation/report.md).
