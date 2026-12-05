## Findings

Retrieval is the main observed bottleneck: BM25/hybrid Recall@8 falls from 100.0/80.0% on lexical lookup to 26.7/43.3% on answerable dev; gold was never retrieved in 9/9 S2 and 4/5 S4 dev false abstentions ([audit](../v1_1/retrieval_investigation.md)).

On the frozen test set, S4 correctness is 51.7 [39.2, 64.2]% and S2 is 45.8 [32.5, 58.3]%. The paired S4–S2 difference is +5.8 [-1.7, +14.2] percentage points. Its interval includes zero, so this set does not establish a clear overall advantage.

On answerable questions, S4 correctness is 35.6 [23.3, 48.9]% and S2 is 27.8 [15.6, 41.1]%. The 15 unanswerable controls lift overall scores, so answerable-only performance is reported separately.

**Over-abstention:** S2 falsely abstained on 55.6 [42.2, 68.9]% of answerable questions, versus 53.3 [37.8, 68.9]% for S4.

The S4–closed-book S1 correctness difference is +18.3 [+6.7, +30.8] pp. The closed-book condition has no paragraph evidence; its citation scores therefore reflect that evidence-access restriction.

The local agent S3 scores 17.5 [8.3, 27.5]%. The paired S3–S4 difference is -34.2 [-46.7, -23.3] pp. False abstention on answerable questions is 84.4 [73.3, 93.3]% for S3 and 53.3 [37.8, 68.9]% for S4. This comparison changes model family, quantization, backend and hardware as well as size; it does not isolate parameter count.

S4–S5 correctness differs by +5.0 [+0.8, +10.0] pp. S4 successfully used get_citations in 1 of 60 test answers (1 valid tool result(s)). The ablation changes tool availability and the prompt; sparse realized citation following prevents attributing the full difference to following citation links.

S4 known API cost is $0.011536 [0.010008, 0.013034] per question, versus $0.001575 [0.001521, 0.001638] for RAG. Local API charges exclude hardware/electricity, so zero API dollars do not mean zero total cost. Latency is recorded active execution time, including in-call retries and cache reuse, excluding idle waits between attempts; it is not end-to-end wall-clock availability.

- **citation tracing:** S4 40.0%, RAG 36.7%; paired difference +3.3 [-10.0, +20.0] pp.
- **multi document comparison:** S4 16.7%, RAG 3.3%; paired difference +13.3 [-0.1, +26.7] pp.
- **single document fact:** S4 50.0%, RAG 43.3%; paired difference +6.7 [-13.3, +26.8] pp.
- **unanswerable:** S4 100.0%, RAG 100.0%; paired difference +0.0 [+0.0, +0.0] pp.

Type comparisons are exploratory; intervals are unadjusted for multiple comparisons. Comparison questions remain difficult even where point estimates improve. Correctness on unanswerable controls also grades the explanation; the separate abstention flag can disagree.

S3: 51 of 60 test answers meet the failure definition. The largest primary category is budget_exhausted (24). S4: 37 of 60 test answers meet the failure definition. The largest primary category is retrieval_miss (21). S5: 38 of 60 test answers meet the failure definition. The largest primary category is retrieval_miss (28). These categories are trace-based diagnostic proxies, not verified causes.

Residual semantic review covered 18 dev/test cases and flagged 8 possible benchmark/judge inconsistencies. They remain visible in failure_tags.jsonl and the adjudication file. [Issue contexts and evidence](issue_review.json) are also exported. Original gold, scores and settings remain unchanged. Examples include conflicting bail-order dates and a supported claim marked unsupported. Reported errors can therefore include benchmark or judge errors.

On the separate lexical paragraph-lookup diagnostic, BM25 recall@8 is 100.0%, hybrid is 80.0%, and dense is 23.3%. This diagnostic favors exact lexical overlap and does not establish legal research recall. It also provides no basis for claiming hybrid retrieval dominates BM25.

## Limitations and next experiments

- Automated labels and calibration references may share systematic errors.
- Unanswerable dev controls concern dates beyond supplied corpus coverage; abstention generalization is limited.
- Question/gold ambiguities and alternative supporting paragraphs remain in the frozen set.
- Provider alias revisions, rate limiting, cache reuse and hardware influence measured cost/latency.
- The API judge also generated the larger-model systems; shared-model bias is possible.
- Faithfulness excludes no-claim answers and separate abstention reasons. It checks source packets individually; jointly supported claims spanning packets can be undercredited.
- Exact gold citation overlap penalizes alternative valid paragraphs. A retrieved/read ID does not prove the decisive text survived truncation or that the model understood it.
- Primary failure precedence hides overlapping problems; recovered tool errors are not automatically the cause of a bad answer. Automated cause labels and benchmark issue flags are diagnostic hypotheses.
- These are one seeded run per system on a small focused corpus, not population-wide or multi-seed evidence.
- Bootstrap intervals condition on the frozen labels; they do not include systematic judge or annotation error.

Future dev-only experiments should audit ambiguous gold and judge attribution, improve case-name lookup and evidence visibility, and test retrieval choices and deliberate citation-following before freezing a new test protocol. No test-driven prompt or generation-setting changes were made here.
