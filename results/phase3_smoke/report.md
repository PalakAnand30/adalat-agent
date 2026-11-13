# Phase 3 provisional dev smoke check

| System | Scripted fixture episodes | Live episodes | Live statuses |
| --- | ---: | ---: | --- |
| S1 | 3 | 3 | finished: 3 |
| S2 | 3 | 3 | finished: 3 |
| S3 | 3 | 3 | validation_error: 3 |
| S4 | 3 | 3 | budget_exhausted: 1, model_error: 1, validation_error: 1 |
| S5 | 3 | 3 | budget_exhausted: 1, model_error: 2 |

| System | Input tokens | Output tokens | Estimated new-call USD | Mean seconds |
| --- | ---: | ---: | ---: | ---: |
| S1 | 1784 | 344 | $0.002803 | 0.738 |
| S2 | 7301 | 936 | $0.009585 | 10.529 |
| S3 | 8401 | 881 | $0.000000 | 18.086 |
| S4 | 35089 (incomplete) | 710 (incomplete) | $0.030911 (incomplete) | 85.471 |
| S5 | 21704 (incomplete) | 465 (incomplete) | $0.019223 (incomplete) | 75.579 |

Scripted fixtures execute contracts without model inference. Live episodes use unverified provisional dev questions. Finished means a valid terminal answer or abstention, not a correct legal answer. No answer-quality metrics or confidence intervals are inferred from these checks. Provider token counts determine published-rate cost estimates, excluding local hardware costs and account discounts. Cache hits incur no new-call charge. Mean episode latency includes retrieval and cache access; index/model startup is recorded separately in each manifest.

Live run: `20261113T113333388468Z`.

Unknown-billing reservation liability: $0.041210.
