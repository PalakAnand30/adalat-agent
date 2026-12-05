# Latency review: saved dev timing only

The published p95 is active time accumulated across all saved attempts for each question. A single logical API call is not necessarily a single HTTP request: the client can retry rejected requests and sleep between them.

**Latency note.** S1: p50 0.64s, p95 61.12s; S2: p50 0.72s, p95 61.00s; S4: p50 55.21s, p95 294.21s. A logical model call can contain multiple HTTP attempts and rate-limit sleeps. Quota waits and retries dominate the long-tail latency observed in saved dev traces. Reported active p95 includes in-call retry waits and earlier failed attempts, while excluding idle gaps and separately logged external quota queues. It is not pure model compute time. Saved records cannot fully separate network, model compute and timeout durations or decompose individual test p95 values. See the [latency review](latency.json).

## Recorded dev timing components

| System | Dev questions | Attempts | Active total (s) | Response client time (s) | Error client time (s) | Recorded 429 sleep (s) | Client time excluding sleep (s) | Time outside client (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | 20 | 20 | 138.651 | 138.558 | 0.000 | 125.000 | 13.558 | 0.093 |
| S2 | 20 | 20 | 53.704 | 51.602 | 0.000 | 37.000 | 14.602 | 2.102 |
| S4 | 20 | 24 | 1821.597 | 1607.038 | 211.653 | 1732.000 | 86.691 | 2.906 |

Response and error client times sum to total measured client time. Recorded sleep is already included in those times, so it must not be added again. Client time excluding recorded sleep bundles network, provider/model compute, decoding and cache access; it is **not pure model time**. Time outside the client includes retrieval, validation, tools and controller overhead.

## What cannot be concluded

- Client elapsed includes network, provider compute, decoding and explicit retries.
- Saved transport events record retry sleep but not separate network/model timings.
- Timeout duration cannot be isolated from the saved error timing.
- No individual test predictions, retrieval results or gold paragraphs were inspected.

The original test aggregate is reproduced without changing the measurement. This review uses dev transport metadata to establish the retry mechanism; it does not inspect test answers, test retrieval or test gold, and does not establish a causal decomposition for test-tail latency.
