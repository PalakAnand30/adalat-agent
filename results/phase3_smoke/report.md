# Phase 3 provisional dev smoke check

| System | Fixture episodes | Live episodes | Abstentions | Warnings | Live statuses |
| --- | ---: | ---: | ---: | ---: | --- |
| S1 | 3 | 3 | 1 | 1 | finished: 3 |
| S2 | 3 | 3 | 1 | 1 | finished: 2, model_error: 1 |
| S3 | 3 | 3 | 2 | 2 | budget_exhausted: 1, finished: 1, validation_error: 1 |
| S4 | 3 | 3 | 2 | 1 | finished: 1, model_error: 2 |
| S5 | 3 | 3 | 3 | 0 | model_error: 3 |

| System | Input tokens | Output tokens | Estimated new-call USD | Mean seconds |
| --- | ---: | ---: | ---: | ---: |
| S1 | 2419 | 564 | $0.000701 | 0.900 |
| S2 | 5075 (incomplete) | 554 (incomplete) | $0.001094 (incomplete) | 8.490 |
| S3 | 68378 | 1332 | $0.000000 | 0.033 |
| S4 | 9392 (incomplete) | 550 (incomplete) | $0.001332 (incomplete) | 35.514 |
| S5 | 5882 (incomplete) | 247 (incomplete) | $0.001030 (incomplete) | 31.882 |

Scripted fixtures execute contracts without model inference. Live episodes use unverified provisional dev questions. Finished means a valid terminal answer or abstention, not a correct legal answer. No answer-quality metrics or confidence intervals are inferred from these checks. Warnings count inline/reference-list differences while preserving original answers. Provider token counts determine published-rate cost estimates, excluding local hardware costs and account discounts. Cache hits incur no new-call charge. Standard input rates are applied to all input tokens; provider prefix-cache discounts are not included in these list-price estimates. Mean episode latency includes retrieval, cache access and rate-limit waits. Retrieval-index/embedding-model setup is recorded separately; local LLM loading, when required, remains inside request latency.

Plumbing contracts: False. Each requested episode must have measured usage within configured caps, with at least one normal model finish per system. Recorded budget and validation guard exits are supported outcomes, not successful answers. Provider/tool failures do not pass this check.

Live run: `20261113T200201281557Z`.

Unknown-billing reservation liability: $0.013082.
