# Retrieval sanity diagnostic

Measured on 30 automatically generated paragraph lookups. Each query is a short exact excerpt, with a single source paragraph as gold. Sampling balances legal areas and uses distinct source documents.

| Retriever | Recall@1 (95% CI) | Recall@5 (95% CI) | Recall@8 (95% CI) | Recall@10 (95% CI) |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 0.767 [0.600, 0.900] | 0.967 [0.900, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |
| Dense | 0.067 [0.000, 0.167] | 0.233 [0.100, 0.400] | 0.233 [0.100, 0.400] | 0.300 [0.133, 0.467] |
| Hybrid (RRF) | 0.333 [0.167, 0.501] | 0.700 [0.533, 0.867] | 0.800 [0.633, 0.933] | 0.833 [0.700, 0.933] |

Intervals use 1,000 question-level percentile bootstrap resamples, confidence 95%, seed 42. Recall is the proportion of queries whose source paragraph appears in the first k unique paragraphs. With a single gold paragraph per query, this is also hit rate.

Dense retrieval scores a paragraph by its highest-scoring token window. Hybrid fusion combines the top 50 unique paragraphs from each retriever with reciprocal rank fusion. All retrievers search the same corpus without gold metadata filters.

These are lexical-overlap-heavy plumbing checks. Their confidence intervals describe this small convenience sample; they do not establish performance on verified legal research questions. Other paragraphs may contain equally relevant quoted text, but this strict lookup metric credits only the sampled source ID. No prompts or retrieval settings were tuned on these results. Answer-quality evaluation is reported separately in [the research report](../report.md).

Run: `20261112T235119460827Z`. Query SHA-256: `a84121284c9820363015ab20f46e50a02b784cc41fd23a014ec959e6a9e63101`. Index generation: `60679f325febc0eb81435c7e49972c60c45e733599b3ebb346971570da9cdb0c`. The run manifest records corpus/model identities, code, dependencies, timings, and ranking hashes.

Alignment audit: passed on 5 re-encoded source windows. Whole-paragraph lookup smoke check: 5/5 source paragraphs ranked first. These checks support index integrity; they do not explain all excerpt-query errors. The saved rankings and retrieval settings remain unchanged.
