# Phase 3 provisional dev smoke check

| System | Scripted fixture episodes | Live episodes | Live statuses |
| --- | ---: | ---: | --- |
| S1 | 3 | 3 | finished: 3 |
| S2 | 3 | 3 | finished: 1, validation_error: 2 |
| S3 | 3 | not run | not run |
| S4 | 3 | 3 | budget_exhausted: 2, model_error: 1 |
| S5 | 3 | 3 | budget_exhausted: 3 |

| System | Input tokens | Output tokens | Estimated new-call USD | Mean seconds |
| --- | ---: | ---: | ---: | ---: |
| S1 | 1610 | 431 | $0.002022 | 0.526 |
| S2 | 12305 | 980 | $0.008612 | 5.828 |
| S3 | not run | not run | not run | not run |
| S4 | 22521 (incomplete) | 461 (incomplete) | $0.019861 (incomplete) | 67.421 |
| S5 | 35520 | 724 | $0.031312 | 101.643 |

Scripted fixtures execute contracts without model inference. Live episodes use unverified provisional dev questions. Finished means a valid terminal answer or abstention, not a correct legal answer. No answer-quality metrics or confidence intervals are inferred from these checks. Provider token counts determine published-rate cost estimates, excluding local hardware costs and account discounts. Cache hits incur no new-call charge. Mean episode latency includes retrieval and cache access; index/model startup is recorded separately in each manifest.

Live run: `20261113T111446717661Z`.

S3: not run — Local model is not installed: llama3.1:8b.

Unknown-billing reservation liability: $0.012455.
