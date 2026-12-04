# Post-hoc test comparison

**v1.1, configuration selected on dev after v1.0 results. Automated evaluation; no independent human validation.**

The unchanged balanced MiniLM retriever was selected on dev. This replication does not test a new retrieval configuration. Percent metrics use percentage units; currency, tokens, calls and seconds retain their named units. Cells show estimates [95% question-bootstrap CI].

**Scoring exception:** 1 of 120 answers has no valid judge score. The owner-approved 4 extra formatting attempts also failed the unchanged citation validator. No score was imputed. Correctness and faithfulness use available scores; paired comparisons use matching eligible questions. Every metric cell reports its n. Citation overlap, abstention, trajectory, cost and latency retain all generated answers. Missingness may be systematic; confidence intervals do not account for it. This explicitly approved reporting exception and the extra attempts deviate from the original complete-scoring protocol. See the saved recovery outcome and reporting authorization. Residual review also encountered a local request-size guard; lossless JSON whitespace compaction fixed it without clipping evidence or changing the rubric. Completed reviews were retained. Allowing any score from zero to one for the missing item(s), S4's mean over all 60 questions lies between 48.3% and 50.0%. These are identification bounds, not imputed scores or confidence intervals.

Single-shot RAG costs about 1/6.9 of the API agent per generated answer. Paired agent-minus-RAG correctness (percentage points) is 2.5 [-6.0, 10.2]; n=59. Its interval includes zero, so these matched scored questions do not establish an overall agent advantage. The original retriever was retained, so these differences provide no evidence that a retrieval fix improved performance.

A billing-stage metadata bug was corrected before judging began. The 4 completed generation pairs were retained; no completed answer was rerun. Scientific settings and the original registration stayed unchanged. The correction enforces the already approved stage cost limits and is documented in the decision log and `configs/v1_1/test_accounting_correction.json`.

| Metric | S2 v1.0 | S2 v1.1 | S4 v1.0 | S4 v1.1 |
|---|---|---|---|---|
| answer_correctness | 45.8 [32.5, 58.3]; n=60 | 45.8 [33.3, 57.5]; n=60 | 51.7 [39.2, 64.2]; n=60 | 49.2 [36.4, 61.0]; n=59 |
| faithfulness | 76.0 [60.0, 90.0]; n=25 | 79.2 [62.5, 91.7]; n=24 | 83.0 [71.0, 94.0]; n=25 | 79.9 [65.6, 92.7]; n=24 |
| mean_steps | 1.00 [1.00, 1.00]; n=60 | 1.00 [1.00, 1.00]; n=60 | 5.18 [4.75, 5.60]; n=60 | 5.05 [4.67, 5.47]; n=60 |
| repeated_calls | 0.00 [0.00, 0.00]; n=60 | 0.00 [0.00, 0.00]; n=60 | 0.02 [0.00, 0.05]; n=60 | 0.00 [0.00, 0.00]; n=60 |
| budget_exhausted_rate | 0.0 [0.0, 0.0]; n=60 | 0.0 [0.0, 0.0]; n=60 | 15.0 [6.7, 25.0]; n=60 | 10.0 [3.3, 18.3]; n=60 |
| cost_usd_per_task | 0.001575 [0.001521, 0.001638]; n=60 | 0.001578 [0.001525, 0.001636]; n=60 | 0.011536 [0.010008, 0.013034]; n=60 | 0.010839 [0.009581, 0.012214]; n=60 |
| tokens_in_per_task | 1339.42 [1324.07, 1356.25]; n=60 | 1339.42 [1322.62, 1356.42]; n=60 | 12788.38 [10986.23, 14545.95]; n=60 | 11919.13 [10427.08, 13544.29]; n=60 |
| tokens_out_per_task | 125.85 [112.93, 141.23]; n=60 | 126.60 [112.85, 140.22]; n=60 | 326.20 [297.16, 355.39]; n=60 | 325.90 [291.44, 359.48]; n=60 |
| answer_correctness_answerable | 27.8 [15.6, 41.1]; n=45 | 27.8 [16.6, 40.0]; n=45 | 35.6 [23.3, 48.9]; n=45 | 34.1 [21.6, 46.6]; n=44 |
| citation_precision | 24.4 [12.2, 36.7]; n=45 | 24.4 [13.3, 37.8]; n=45 | 29.3 [17.0, 41.9]; n=45 | 28.1 [16.3, 41.1]; n=45 |
| citation_recall | 19.6 [10.0, 30.0]; n=45 | 19.6 [10.0, 30.4]; n=45 | 25.2 [14.8, 36.7]; n=45 | 25.2 [15.2, 36.3]; n=45 |
| document_citation_precision | 32.2 [18.9, 45.6]; n=45 | 32.2 [20.0, 45.6]; n=45 | 38.9 [24.4, 53.3]; n=45 | 36.7 [23.3, 51.1]; n=45 |
| document_citation_recall | 25.6 [14.4, 37.8]; n=45 | 25.6 [14.4, 37.8]; n=45 | 32.2 [20.0, 44.4]; n=45 | 31.1 [18.9, 44.4]; n=45 |
| correct_abstention_rate | 100.0 [100.0, 100.0]; n=15 | 100.0 [100.0, 100.0]; n=15 | 86.7 [66.7, 100.0]; n=15 | 93.3 [80.0, 100.0]; n=15 |
| false_abstention_rate | 55.6 [42.2, 68.9]; n=45 | 55.6 [40.0, 68.9]; n=45 | 53.3 [37.8, 68.9]; n=45 | 51.1 [35.6, 64.4]; n=45 |
| tool_call_validity | 100.0 [100.0, 100.0]; n=60 | 98.3 [95.0, 100.0]; n=60 | 95.8 [93.3, 97.9]; n=60 | 95.7 [93.1, 98.0]; n=60 |
| latency_p50_seconds | 0.72 [0.64, 0.81]; n=60 | 0.89 [0.68, 1.34]; n=60 | 55.21 [29.65, 69.97]; n=60 | 114.66 [62.88, 125.65]; n=60 |
| latency_p95_seconds | 61.00 [1.47, 121.36]; n=60 | 120.79 [60.92, 131.92]; n=60 | 294.21 [163.55, 353.72]; n=60 | 551.80 [305.78, 813.02]; n=60 |

## Correctness by question type

| Type | S2 v1.0 | S2 v1.1 | S4 v1.0 | S4 v1.1 |
|---|---|---|---|---|
| citation_tracing | 36.7 [16.7, 56.7]; n=15 | 36.7 [16.7, 60.0]; n=15 | 40.0 [16.7, 63.3]; n=15 | 39.3 [14.3, 64.3]; n=14 |
| multi_document_comparison | 3.3 [0.0, 10.0]; n=15 | 3.3 [0.0, 10.0]; n=15 | 16.7 [6.7, 30.0]; n=15 | 13.3 [3.3, 23.3]; n=15 |
| single_document_fact | 43.3 [20.0, 66.7]; n=15 | 43.3 [20.0, 66.7]; n=15 | 50.0 [26.7, 73.3]; n=15 | 50.0 [26.7, 73.3]; n=15 |
| unanswerable | 100.0 [100.0, 100.0]; n=15 | 100.0 [100.0, 100.0]; n=15 | 100.0 [100.0, 100.0]; n=15 | 93.3 [80.0, 100.0]; n=15 |

## Paired differences

Citation and answerable-correctness differences use answerable questions; abstention uses its corresponding split. Faithfulness uses the intersection of answers with factual claims. When scored cohorts differ, paired differences need not equal differences between headline means. Latency quantiles and tool-validity ratios are recomputed inside each paired bootstrap draw.

| Metric | S4_v1_1_minus_S4_v1_0 | S2_v1_1_minus_S2_v1_0 | S4_v1_1_minus_S2_v1_1 |
|---|---|---|---|
| answer_correctness | -3.4 [-9.3, 0.8]; n=59 | 0.0 [0.0, 0.0]; n=60 | 2.5 [-6.0, 10.2]; n=59 |
| faithfulness | -0.4 [-8.0, 8.0]; n=22 | 0.0 [0.0, 0.0]; n=24 | -5.2 [-21.9, 9.4]; n=16 |
| mean_steps | -0.13 [-0.35, 0.03]; n=60 | 0.00 [0.00, 0.00]; n=60 | 4.05 [3.67, 4.47]; n=60 |
| repeated_calls | -0.02 [-0.07, 0.00]; n=60 | 0.00 [0.00, 0.00]; n=60 | 0.00 [0.00, 0.00]; n=60 |
| budget_exhausted_rate | -5.0 [-11.7, 0.0]; n=60 | 0.0 [0.0, 0.0]; n=60 | 10.0 [3.3, 18.3]; n=60 |
| cost_usd_per_task | -0.000697 [-0.001501, -0.000055]; n=60 | 0.000003 [-0.000007, 0.000013]; n=60 | 0.009261 [0.007981, 0.010648]; n=60 |
| tokens_in_per_task | -869.25 [-1888.39, -104.17]; n=60 | 0.00 [0.00, 0.00]; n=60 | 10579.72 [9082.80, 12191.04]; n=60 |
| tokens_out_per_task | -0.30 [-22.39, 23.17]; n=60 | 0.75 [-1.82, 3.28]; n=60 | 199.30 [166.24, 232.96]; n=60 |
| answer_correctness_answerable | -2.3 [-6.8, 2.3]; n=44 | 0.0 [0.0, 0.0]; n=45 | 5.7 [-3.4, 15.9]; n=44 |
| citation_precision | -1.1 [-5.6, 3.0]; n=45 | 0.0 [0.0, 0.0]; n=45 | 3.7 [-6.7, 13.3]; n=45 |
| citation_recall | 0.0 [-3.3, 3.3]; n=45 | 0.0 [0.0, 0.0]; n=45 | 5.6 [-3.3, 14.4]; n=45 |
| document_citation_precision | -2.2 [-8.9, 4.4]; n=45 | 0.0 [0.0, 0.0]; n=45 | 4.4 [-7.8, 16.7]; n=45 |
| document_citation_recall | -1.1 [-8.9, 6.7]; n=45 | 0.0 [0.0, 0.0]; n=45 | 5.6 [-4.4, 16.7]; n=45 |
| correct_abstention_rate | 6.7 [0.0, 20.0]; n=15 | 0.0 [0.0, 0.0]; n=15 | -6.7 [-20.0, 0.0]; n=15 |
| false_abstention_rate | -2.2 [-11.1, 6.7]; n=45 | 0.0 [0.0, 0.0]; n=45 | -4.4 [-17.8, 8.9]; n=45 |
| tool_call_validity | -0.2 [-2.9, 2.6]; n=60 | -1.7 [-5.0, 0.0]; n=60 | -2.7 [-6.5, 2.3]; n=60 |
| latency_p50_seconds | 59.46 [-0.38, 82.79]; n=60 | 0.17 [-0.05, 0.64]; n=60 | 113.78 [61.92, 124.82]; n=60 |
| latency_p95_seconds | 257.59 [-29.30, 624.78]; n=60 | 59.80 [-55.68, 119.94]; n=60 | 431.01 [181.36, 726.80]; n=60 |

## S4 failure taxonomy

| Primary category | v1.0 count | v1.1 count | v1.0 rate (%) [CI] | v1.1 rate (%) [CI] |
|---|---|---|---|---|
| retrieval_miss | 21 | 16 | 35.0 [23.3, 46.7]; n=60 | 27.1 [16.9, 39.0]; n=59 |
| reading_miss | 1 | 1 | 1.7 [0.0, 5.0]; n=60 | 1.7 [0.0, 5.1]; n=59 |
| reasoning_error | 0 | 5 | 0.0 [0.0, 0.0]; n=60 | 8.5 [1.7, 15.3]; n=59 |
| citation_error | 1 | 1 | 1.7 [0.0, 5.0]; n=60 | 1.7 [0.0, 5.1]; n=59 |
| unsupported_claim | 1 | 1 | 1.7 [0.0, 5.0]; n=60 | 1.7 [0.0, 5.1]; n=59 |
| wrong_abstention | 2 | 1 | 3.3 [0.0, 8.3]; n=60 | 1.7 [0.0, 5.1]; n=59 |
| budget_exhausted | 9 | 6 | 15.0 [6.7, 25.0]; n=60 | 10.2 [3.4, 18.6]; n=59 |
| tool_error | 2 | 5 | 3.3 [0.0, 8.3]; n=60 | 8.5 [1.7, 16.9]; n=59 |

Original automatic precedence is retained. Residual AI review uses saved judge decisions and answer/gold-point text; it does not independently validate gold or judges. Cause labels are diagnostic hypotheses. [Saved examples](error_examples.md) retain public tool actions.

Taxonomy rates use 59 scored agent answers. A further 1 answer is unclassified because judging failed; it is not counted as an agent success or failure.

## Cost, latency and limitations

Sprint known configured-price charges: $1.547369; uncertain liability: $0.052184; ceiling: $5.00. CPU hardware costs are excluded. Per-system known cost includes recorded generation attempts, not judging. Reported tokens and steps describe latest terminal trajectories, including cache hits. Active latency includes HTTP attempts and retries, excluding explicit external quota queues and idle gaps. Full queue times remain in saved question metrics. Cache reuse and provider limits prevent treating latency as pure compute time.

Selection on a small dev set and use of the already published frozen test set make this a post-hoc replication, not a new unbiased confirmation. Shared model/label errors, exact gold citation overlap and unversioned provider aliases limit conclusions. Confidence intervals do not capture systematic annotation error. Gold, v1.0 predictions and v1.0 scores remain unchanged. No extra test candidate was evaluated.

## Comparison charts

![Correctness by type and version](charts/correctness_by_type.png)

![Correctness versus cost by version](charts/correctness_vs_cost.png)

![Agent diagnostic counts and scoring missingness](charts/failure_comparison.png)

Each figure has an SVG export and saved numerical chart inputs. Scored denominators are shown; the unclassified judge item is not an agent failure.
