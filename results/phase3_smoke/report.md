# Phase 3 provisional dev smoke check

| System | Fixture episodes | Live episodes | Abstentions | Warnings | Live statuses |
| --- | ---: | ---: | ---: | ---: | --- |
| S1 | 3 | 3 | 3 | 0 | finished: 3 |
| S2 | 3 | 3 | 3 | 0 | finished: 3 |
| S3 | 3 | 3 | 3 | 0 | budget_exhausted: 2, finished: 1 |
| S4 | 3 | 3 | 2 | 0 | finished: 3 |
| S5 | 3 | 3 | 3 | 0 | finished: 3 |

| System | Input tokens | Output tokens | Estimated new-call USD | Mean seconds |
| --- | ---: | ---: | ---: | ---: |
| S1 | 1586 | 194 | $0.000000 | 0.001 |
| S2 | 4220 | 367 | $0.000000 | 0.041 |
| S3 | 68643 | 1447 | $0.000000 | 0.012 |
| S4 | 30970 | 1046 | $0.011421 | 11.366 |
| S5 | 44723 | 1163 | $0.028918 | 92.443 |

Scripted fixtures execute contracts without model inference. Live episodes use unverified provisional dev questions. Finished means a valid terminal answer or abstention, not a correct legal answer. No answer-quality metrics or confidence intervals are inferred from these checks. Warnings count inline/reference-list differences while preserving original answers. Provider token counts determine published-rate cost estimates, excluding local hardware costs and account discounts. Cache hits incur no new-call charge. Standard input rates are applied to all input tokens; provider prefix-cache discounts are not included in these list-price estimates. Mean episode latency includes retrieval, cache access and rate-limit waits. Retrieval-index/embedding-model setup is recorded separately; local LLM loading, when required, remains inside request latency.

Plumbing contracts: True. Each requested episode must have measured usage within configured caps, with at least one normal model finish per system. Recorded budget and validation guard exits are supported outcomes, not successful answers. Provider/tool failures do not pass this check.

Live run: `20261113T211555064067Z`.

Unknown-billing reservation liability: $0.000000.
