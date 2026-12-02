# Retrieval investigation (development only)

Research prototype, not legal advice. Automated labels and scoring; no independent human validation.

The dataset contains 20 real dev questions and 100 model-drafted paraphrased queries. The original lexical diagnostic has 30 queries. These cohorts are reported separately. No test answers or test retrieval outcomes informed selection.

On answerable real dev questions, BM25 and MiniLM dense Recall@8 are 26.7% and 26.7%. The low dense score on lexical lookup therefore does not by itself establish a setup fault. Stronger embeddings help the synthetic diagnostic without leading the real-dev comparison. See the separate end-to-end results before choosing a configuration for a later held-out evaluation.

## Sampling and screening

Synthetic source selection excludes entire test-gold documents through an ID-only projection, and excludes dev-gold documents too. Source sampling uses distinct documents and a fixed seed. Word-set Jaccard must be at most 0.15. Offline restoration recovered 20 cached quotes; 1 more were restored during generation. question text and substantive source characters were unchanged. Raw drafts remain saved. Lexical diversity and an exact quote are automatic screens, not independent verification of question specificity or answer completeness.

## Dense setup audit

MiniLM: `sentence-transformers/all-MiniLM-L6-v2` at `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. No query or passage prefix is required or applied, per the [official model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). The sequence limit is 256 tokens. Paragraph token lengths: median 142, p95 572.7, maximum 5412. Whole-paragraph encoding would exceed the limit for 25.2%; the actual index uses 15633 overlapping windows. Oversized stored windows: 0; uncovered non-whitespace spans: 0. No truncation was detected in the indexed passages.

MiniLM vector norms range from 0.99999988 to 1.00000012. FAISS uses `IndexFlatIP` with inner product on normalized vectors. Fusion takes 50 paragraph candidates per retriever, with RRF constant 60. The weighted candidate gives BM25 twice the dense weight. The audit found no simple setup bug in these checks; no MiniLM fix was applied.

Stronger encoder: `BAAI/bge-base-en-v1.5` at `a5beb1e3e68b9ab74eb54cfd186867f64f240e1a` (MIT). Query instruction: `Represent this sentence for searching relevant passages: `; passages have no prefix, following the [official model card](https://huggingface.co/BAAI/bge-base-en-v1.5). Its 512-token passages use 12203 overlapping windows in a separate index; 8 tokens are reserved for the query instruction. Oversized windows: 0; uncovered spans: 0. Stored vectors pass unit-norm and inner-product checks. Both encoders reduce window scores to the maximum per paragraph before fusion. No reranker was tested.

## Retrieval comparisons

![Recall at eight across the three diagnostics](retrieval_dev/recall_at_8.png)

Values are percentages [95% question-bootstrap CI]. Recall averages the fraction of gold paragraphs recovered per question. MRR uses the first gold hit at the indicated cutoff. Unanswerable questions have no retrieval gold and are excluded from these metrics. Latency is mean CPU query time in milliseconds [CI], including embedding inference but excluding loading and construction; constituent results are shared when timing fusion.

### dev

| Configuration | Recall@1 | Recall@5 | Recall@8 | Recall@10 | MRR@10 | MRR@50 | CPU ms |
|---|---|---|---|---|---|---|---|
| bm25 | 10.0 [0.0, 26.7] | 23.3 [6.7, 43.3] | 26.7 [10.0, 46.7] | 30.0 [10.0, 53.3] | 22.8 [7.2, 41.7] | 23.9 [8.8, 42.4] | 55.1 [51.8, 59.1] |
| dense_bge_base_v1_5 | 6.7 [0.0, 20.0] | 23.3 [10.0, 43.3] | 23.3 [10.0, 43.3] | 26.7 [10.0, 46.7] | 16.0 [5.2, 30.8] | 16.5 [6.0, 31.1] | 41.3 [38.6, 45.7] |
| dense_minilm_v1_0 | 6.7 [0.0, 20.0] | 16.7 [3.3, 36.7] | 26.7 [10.0, 46.7] | 30.0 [13.3, 53.3] | 13.1 [3.4, 29.6] | 14.8 [5.9, 30.7] | 17.7 [15.7, 21.8] |
| hybrid_bge_balanced | 6.7 [0.0, 20.0] | 16.7 [3.3, 33.3] | 36.7 [16.7, 60.0] | 36.7 [16.7, 60.0] | 18.5 [6.7, 35.4] | 19.5 [7.9, 36.1] | 96.5 [90.7, 104.5] |
| hybrid_bge_bm25_weighted | 6.7 [0.0, 20.0] | 16.7 [3.3, 33.3] | 30.0 [10.0, 53.3] | 30.0 [10.0, 53.3] | 17.8 [5.6, 34.4] | 19.4 [7.7, 35.9] | 96.4 [90.6, 104.4] |
| hybrid_minilm_balanced | 6.7 [0.0, 20.0] | 36.7 [16.7, 56.7] | 43.3 [23.3, 66.7] | 43.3 [23.3, 66.7] | 24.2 [11.7, 40.0] | 24.6 [12.4, 40.0] | 72.9 [67.6, 80.9] |
| hybrid_minilm_bm25_weighted | 16.7 [0.0, 40.0] | 36.7 [16.7, 56.7] | 46.7 [26.7, 70.0] | 46.7 [26.7, 70.0] | 30.3 [13.1, 50.0] | 30.4 [13.4, 50.2] | 72.9 [67.5, 80.8] |

### lexical_lookup

| Configuration | Recall@1 | Recall@5 | Recall@8 | Recall@10 | MRR@10 | MRR@50 | CPU ms |
|---|---|---|---|---|---|---|---|
| bm25 | 76.7 [60.0, 90.0] | 96.7 [90.0, 100.0] | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 85.5 [75.6, 95.0] | 85.5 [75.6, 95.0] | 37.1 [35.2, 40.2] |
| dense_bge_base_v1_5 | 10.0 [0.0, 23.3] | 20.0 [6.7, 36.7] | 23.3 [10.0, 40.0] | 30.0 [13.3, 46.7] | 16.2 [5.7, 28.7] | 17.4 [7.2, 29.7] | 35.3 [33.3, 38.1] |
| dense_minilm_v1_0 | 6.7 [0.0, 16.7] | 23.3 [10.0, 40.0] | 23.3 [10.0, 40.0] | 30.0 [13.3, 46.7] | 14.9 [5.7, 25.4] | 16.0 [7.1, 26.5] | 15.5 [15.1, 16.1] |
| hybrid_bge_balanced | 26.7 [13.3, 43.3] | 60.0 [43.3, 80.0] | 70.0 [53.3, 86.7] | 76.7 [60.0, 90.0] | 41.3 [27.6, 55.9] | 42.9 [30.0, 56.7] | 72.5 [68.9, 78.1] |
| hybrid_bge_bm25_weighted | 26.7 [13.3, 43.3] | 70.0 [53.3, 86.7] | 80.0 [66.6, 93.3] | 83.3 [70.0, 96.7] | 44.9 [31.4, 59.1] | 46.1 [33.3, 59.7] | 72.4 [68.8, 78.1] |
| hybrid_minilm_balanced | 33.3 [16.7, 50.1] | 70.0 [53.3, 86.7] | 80.0 [63.3, 93.3] | 83.3 [70.0, 93.3] | 48.9 [34.5, 63.0] | 49.9 [36.0, 63.9] | 52.8 [50.6, 56.1] |
| hybrid_minilm_bm25_weighted | 43.3 [26.7, 60.0] | 76.7 [60.0, 90.0] | 83.3 [70.0, 93.3] | 83.3 [70.0, 93.3] | 56.7 [41.4, 71.3] | 57.9 [43.2, 72.0] | 52.7 [50.6, 56.0] |

### synthetic

| Configuration | Recall@1 | Recall@5 | Recall@8 | Recall@10 | MRR@10 | MRR@50 | CPU ms |
|---|---|---|---|---|---|---|---|
| bm25 | 16.0 [9.0, 23.0] | 29.0 [20.0, 38.0] | 35.0 [25.0, 45.0] | 39.0 [29.0, 49.0] | 22.3 [15.2, 29.7] | 22.8 [15.9, 30.2] | 55.8 [54.6, 57.1] |
| dense_bge_base_v1_5 | 18.0 [11.0, 26.0] | 32.0 [23.0, 41.0] | 38.0 [29.0, 48.0] | 42.0 [32.0, 51.0] | 24.4 [17.5, 32.1] | 25.4 [18.6, 32.9] | 38.9 [38.2, 39.7] |
| dense_minilm_v1_0 | 11.0 [6.0, 18.0] | 26.0 [18.0, 35.0] | 30.0 [21.0, 40.0] | 32.0 [23.0, 41.0] | 16.4 [10.6, 23.2] | 17.4 [11.8, 24.1] | 15.6 [15.5, 15.7] |
| hybrid_bge_balanced | 21.0 [13.0, 29.0] | 38.0 [28.0, 48.0] | 46.0 [37.0, 56.0] | 50.0 [41.0, 60.0] | 28.1 [20.9, 36.0] | 29.1 [21.8, 36.9] | 94.9 [93.2, 96.6] |
| hybrid_bge_bm25_weighted | 21.0 [13.0, 29.0] | 36.0 [27.0, 46.0] | 40.0 [31.0, 50.0] | 43.0 [34.0, 52.0] | 26.7 [19.0, 35.1] | 27.2 [19.4, 35.4] | 94.8 [93.1, 96.5] |
| hybrid_minilm_balanced | 17.0 [10.0, 25.0] | 30.0 [21.0, 40.0] | 39.0 [30.0, 49.0] | 44.0 [35.0, 54.0] | 23.3 [16.3, 30.8] | 24.1 [17.1, 31.5] | 71.5 [70.2, 72.8] |
| hybrid_minilm_bm25_weighted | 16.0 [9.0, 23.0] | 31.0 [22.0, 40.0] | 39.0 [30.0, 49.0] | 42.0 [33.0, 52.0] | 22.5 [15.7, 29.8] | 23.0 [16.2, 30.2] | 71.4 [70.2, 72.8] |

## Development shortlist and over-abstention

Selection uses real-dev Recall@8, then real-dev MRR@10. The shortlist is `hybrid_minilm_bm25_weighted`, `hybrid_minilm_balanced`. Synthetic and lexical results do not determine this shortlist; the stronger encoder's synthetic performance does not establish superiority on real research questions.

First minus second shortlist candidate, paired real-dev Recall@8: 3.3 [0.0, 10.0] percentage points. This is a dev selection comparison, not held-out confirmation.

Original dev S2: 9 false abstentions among 15 answerable questions; gold evidence was seen in 0 of those abstentions.

Original dev S4: 6 false abstentions among 15 answerable questions; gold evidence was seen in 3 of those abstentions.

Both candidates use `qwen/qwen3.8-27b` with prompt `agent-v7`, seed 42, temperature 0.0, at most 12 agent steps and 32000 tokens per episode. The unchanged judge uses `judge-v2-ai-reference`, 900 output tokens and up to 4 formatting attempts per stage. Provider aliases are unversioned; returned identities and fingerprints are saved. Scores are automated, not independently human validated.

| Configuration | System | Overall correctness | Answerable correctness | Citation precision | Citation recall | Faithfulness | False abstention | Known USD/task | Usage-priced USD/task |
|---|---|---|---|---|---|---|---|---|---|
| hybrid_minilm_bm25_weighted | S2 | 45.0 [25.0, 62.5] | 26.7 [10.0, 43.4] | 20.0 [0.0, 40.0] | 16.7 [0.0, 33.3] | 68.8 [37.5, 100.0] | 60.0 [33.3, 86.7] | 0.000000 [0.000000, 0.000000] | 0.001497 [0.001418, 0.001591] |
| hybrid_minilm_bm25_weighted | S4 | 52.5 [32.5, 72.5] | 36.7 [16.7, 60.0] | 22.2 [6.7, 42.2] | 20.0 [6.7, 36.7] | 96.3 [88.9, 100.0] | 40.0 [19.8, 66.7] | 0.008429 [0.006377, 0.010509] | 0.011259 [0.009045, 0.013522] |
| hybrid_minilm_balanced | S2 | 47.5 [27.5, 65.0] | 30.0 [10.0, 50.0] | 16.7 [0.0, 36.7] | 16.7 [0.0, 36.7] | 75.0 [37.5, 100.0] | 60.0 [39.8, 86.7] | 0.000000 [0.000000, 0.000000] | 0.001498 [0.001414, 0.001586] |
| hybrid_minilm_balanced | S4 | 55.0 [32.5, 75.0] | 40.0 [16.7, 63.3] | 22.2 [5.6, 42.2] | 20.0 [6.7, 36.7] | 79.2 [54.2, 95.8] | 33.3 [13.3, 60.0] | 0.009449 [0.006868, 0.011940] | 0.012007 [0.009512, 0.014450] |

Correctness includes unanswerable controls; answerable-only correctness is reported beside it. Faithfulness is conditional on factual claims; no-claim answers are excluded. Confidence intervals resample questions, not claims.

Development recommendation: `hybrid_minilm_balanced`. Mean S2/S4 answerable correctness, then retrieval shortlist order. This is a dev-selected candidate, not a test result.

### Paired end-to-end differences

First shortlist candidate minus second, in percentage points [95% CI]. Overall correctness includes all questions; answerable correctness and citation comparisons exclude unanswerable controls.

| System | Overall correctness | Answerable correctness | Citation precision | Citation recall |
|---|---|---|---|---|
| S2 | -2.5 [-7.5, 0.0] | -3.3 [-10.0, 0.0] | 3.3 [0.0, 10.0] | 0.0 [0.0, 0.0] |
| S4 | -2.5 [-10.1, 5.0] | -3.3 [-16.7, 6.7] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |

### Evidence visibility during false abstention

| Configuration | System | False abstentions | Gold retrieved | Gold read | Gold exposed |
|---|---|---|---|---|---|
| hybrid_minilm_bm25_weighted | S2 | 9 | 0 | 0 | 0 |
| hybrid_minilm_bm25_weighted | S4 | 6 | 0 | 1 | 1 |
| hybrid_minilm_balanced | S2 | 9 | 0 | 0 | 0 |
| hybrid_minilm_balanced | S4 | 5 | 1 | 2 | 2 |

### Active latency and terminal outcomes

| Configuration | System | p50 seconds | p95 seconds | Finished | Budget exhausted | Model error |
|---|---|---|---|---|---|---|
| hybrid_minilm_bm25_weighted | S2 | 0.1 [0.1, 0.1] | 0.1 [0.1, 0.1] | 20 | 0 | 0 |
| hybrid_minilm_bm25_weighted | S4 | 25.2 [13.5, 48.4] | 108.9 [62.9, 604.2] | 18 | 2 | 0 |
| hybrid_minilm_balanced | S2 | 0.1 [0.1, 0.1] | 0.1 [0.1, 0.1] | 20 | 0 | 0 |
| hybrid_minilm_balanced | S4 | 28.1 [11.0, 46.4] | 126.2 [49.6, 135.1] | 18 | 2 | 0 |

Active latency includes HTTP attempts and in-call HTTP retries. It excludes setup, idle gaps and explicitly logged external credential-quota queues. Scores and trajectory metrics use the latest completed answer; known charges and active latency include its earlier quota-blocked attempts. There were 10 quota-blocked episode attempts. No normally completed answer was retried.

Known charges and observed latency depend on shared cache reuse and the randomized execution order. Usage-priced cost includes replayed responses at configured token prices; it is reported separately for comparison. Uncertain liabilities remain separate from known charges.

No revised abstention instruction was tested; prompts and evaluator remain unchanged to isolate the retrieval comparison. Seen paragraph IDs are visibility proxies and do not establish that decisive text survived truncation or was understood.

## Costs, provenance and limitations

Sprint ledger: $0.624463 known charges, $0.000000 uncertain, under a $5.00 ceiling. CPU hardware costs are excluded. Configured API list prices are not invoice reconciliation.

The real dev set is small and used for selection, so its best score is optimistic. The synthetic questions share a drafting model and automatic quality filters; they may be ambiguous and are not a substitute for independently labelled legal research. Exact paragraph gold can penalize alternative valid evidence. The lexical lookup task favors word overlap. Encoder identity and window length vary together, so their effects are not isolated. Intervals condition on fixed labels and one seed and omit systematic annotation error. No test-based performance claim is made here.

Rankings, screening records, index manifests and cost preflights are saved under `retrieval_dev/`; separate dev answers and scoring go under `dev_evaluation/`. The original publication remains unchanged. A later test run requires owner approval and a committed configuration pre-registration.

An initial dev evaluation had inconsistent prompt-size accounting while switching credentials. It is retained for audit and excluded from reported scores. The corrected evaluation shares that accounting across keys, matching one original model client's behavior; prompts, scientific limits and evaluator are unchanged. The original total approval ceilings cover both attempts. Invalidated setup charges were $0.121613; they remain in sprint spending and are excluded from comparative system costs. See `dev_evaluation/validity.json` and `development_repair_preflight.json`.
