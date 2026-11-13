# Phase 3 provisional dev smoke check

| System | Fixture episodes | Live episodes | Abstentions | Warnings | Live statuses |
| --- | ---: | ---: | ---: | ---: | --- |
| S1 | 3 | 3 | 3 | not run | finished: 3 |
| S2 | 3 | 3 | 2 | not run | finished: 2, validation_error: 1 |
| S3 | 3 | 3 | 3 | not run | budget_exhausted: 1, validation_error: 2 |
| S4 | 3 | 3 | 1 | not run | finished: 2, model_error: 1 |
| S5 | 3 | 3 | 3 | not run | model_error: 3 |

| System | Input tokens | Output tokens | Estimated new-call USD | Mean seconds |
| --- | ---: | ---: | ---: | ---: |
| S1 | 2611 | 1306 | $0.001175 | 1.149 |
| S2 | 7770 | 1954 | $0.002338 | 14.519 |
| S3 | 75387 | 1611 | $0.000000 | 70.185 |
| S4 | 36482 (incomplete) | 4110 (incomplete) | $0.004607 (incomplete) | 36.115 |
| S5 | 0 (incomplete) | 0 (incomplete) | $0.000000 (incomplete) | 18.795 |

Scripted fixtures execute contracts without model inference. Live episodes use unverified provisional dev questions. Finished means a valid terminal answer or abstention, not a correct legal answer. No answer-quality metrics or confidence intervals are inferred from these checks. Warnings count inline/reference-list differences while preserving original answers. Provider token counts determine published-rate cost estimates, excluding local hardware costs and account discounts. Cache hits incur no new-call charge. Standard input rates are applied to all input tokens; provider prefix-cache discounts are not included in these list-price estimates. Mean episode latency includes retrieval, cache access and rate-limit waits. Retrieval-index/embedding-model setup is recorded separately; local LLM loading, when required, remains inside request latency.

Plumbing contracts: False. Each requested episode must have measured usage within configured caps, with at least one normal model finish per system. Recorded budget and validation guard exits are supported outcomes, not successful answers. Provider/tool failures do not pass this check.

Live run: `20261113T144353795286Z`.

Unknown-billing reservation liability: $0.008761.
