# Phase 3 provisional dev smoke check

| System | Fixture episodes | Live episodes | Abstentions | Warnings | Live statuses |
| --- | ---: | ---: | ---: | ---: | --- |
| S1 | 3 | 3 | 3 | 0 | finished: 3 |
| S2 | 3 | 3 | 2 | 0 | finished: 3 |
| S3 | 3 | 3 | 2 | 2 | budget_exhausted: 1, finished: 1, validation_error: 1 |
| S4 | 3 | 3 | 2 | 0 | budget_exhausted: 1, finished: 1, model_error: 1 |
| S5 | 3 | 3 | 2 | 0 | finished: 1, model_error: 2 |

| System | Input tokens | Output tokens | Estimated new-call USD | Mean seconds |
| --- | ---: | ---: | ---: | ---: |
| S1 | 2563 | 982 | $0.000974 | 0.977 |
| S2 | 7674 | 1770 | $0.002213 | 9.157 |
| S3 | 68378 | 1332 | $0.000000 | 0.033 |
| S4 | 32425 (incomplete) | 2561 (incomplete) | $0.005911 (incomplete) | 51.371 |
| S5 | 17125 (incomplete) | 2019 (incomplete) | $0.003780 (incomplete) | 53.691 |

Scripted fixtures execute contracts without model inference. Live episodes use unverified provisional dev questions. Finished means a valid terminal answer or abstention, not a correct legal answer. No answer-quality metrics or confidence intervals are inferred from these checks. Warnings count inline/reference-list differences while preserving original answers. Provider token counts determine published-rate cost estimates, excluding local hardware costs and account discounts. Cache hits incur no new-call charge. Standard input rates are applied to all input tokens; provider prefix-cache discounts are not included in these list-price estimates. Mean episode latency includes retrieval, cache access and rate-limit waits. Retrieval-index/embedding-model setup is recorded separately; local LLM loading, when required, remains inside request latency.

Plumbing contracts: False. Each requested episode must have measured usage within configured caps, with at least one normal model finish per system. Recorded budget and validation guard exits are supported outcomes, not successful answers. Provider/tool failures do not pass this check.

Live run: `20261113T184948804524Z`.

Unknown-billing reservation liability: $0.007155.
