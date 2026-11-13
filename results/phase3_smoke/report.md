# Phase 3 provisional dev smoke check

| System | Fixture episodes | Live episodes | Abstentions | Warnings | Live statuses |
| --- | ---: | ---: | ---: | ---: | --- |
| S1 | 3 | not run | not run | not run | not run |
| S2 | 3 | not run | not run | not run | not run |
| S3 | 3 | not run | not run | not run | not run |
| S4 | 3 | 3 | 2 | 0 | finished: 1, model_error: 2 |
| S5 | 3 | not run | not run | not run | not run |

| System | Input tokens | Output tokens | Estimated new-call USD | Mean seconds |
| --- | ---: | ---: | ---: | ---: |
| S1 | not run | not run | not run | not run |
| S2 | not run | not run | not run | not run |
| S3 | not run | not run | not run | not run |
| S4 | 36244 (incomplete) | 941 (incomplete) | $0.032759 (incomplete) | 84.362 |
| S5 | not run | not run | not run | not run |

Scripted fixtures execute contracts without model inference. Live episodes use unverified provisional dev questions. Finished means a valid terminal answer or abstention, not a correct legal answer. No answer-quality metrics or confidence intervals are inferred from these checks. Warnings count inline/reference-list differences while preserving original answers. Provider token counts determine published-rate cost estimates, excluding local hardware costs and account discounts. Cache hits incur no new-call charge. Standard input rates are applied to all input tokens; provider prefix-cache discounts are not included in these list-price estimates. Mean episode latency includes retrieval, cache access and rate-limit waits. Retrieval-index/embedding-model setup is recorded separately; local LLM loading, when required, remains inside request latency.

Plumbing contracts: False. Each requested episode must have measured usage within configured caps, with at least one normal model finish per system. Recorded budget and validation guard exits are supported outcomes, not successful answers. Provider/tool failures do not pass this check.

Live run: `20261113T203048548715Z`.

Unknown-billing reservation liability: $0.037047.
