# Phase 3 provisional dev smoke check

| System | Fixture episodes | Live episodes | Abstentions | Warnings | Live statuses |
| --- | ---: | ---: | ---: | ---: | --- |
| S1 | 3 | 3 | 3 | 0 | finished: 3 |
| S2 | 3 | 3 | 3 | 0 | finished: 3 |
| S3 | 3 | 3 | 3 | 0 | budget_exhausted: 2, finished: 1 |
| S4 | 3 | 3 | 2 | 0 | budget_exhausted: 2, finished: 1 |
| S5 | 3 | 3 | 3 | 0 | budget_exhausted: 3 |

| System | Input tokens | Output tokens | Estimated new-call USD | Mean seconds |
| --- | ---: | ---: | ---: | ---: |
| S1 | 1586 | 194 | $0.002045 | 60.627 |
| S2 | 4220 | 367 | $0.004844 | 1.028 |
| S3 | 68643 | 1447 | $0.000000 | 18.128 |
| S4 | 30703 | 936 | $0.010767 | 10.443 |
| S5 | 31537 | 729 | $0.028146 | 90.309 |

Scripted fixtures execute contracts without model inference. Live episodes use unverified provisional dev questions. Finished means a valid terminal answer or abstention, not a correct legal answer. No answer-quality metrics or confidence intervals are inferred from these checks. Warnings count inline/reference-list differences while preserving original answers. Provider token counts determine published-rate cost estimates, excluding local hardware costs and account discounts. Cache hits incur no new-call charge. Standard input rates are applied to all input tokens; provider prefix-cache discounts are not included in these list-price estimates. Mean episode latency includes retrieval, cache access and rate-limit waits. Retrieval-index/embedding-model setup is recorded separately; local LLM loading, when required, remains inside request latency.

Plumbing contracts: False. Each requested episode must have measured usage within configured caps, with at least one normal model finish per system. Recorded budget and validation guard exits are supported outcomes, not successful answers. Provider/tool failures do not pass this check.

Live run: `20261113T204317441539Z`.

Unknown-billing reservation liability: $0.000000.
