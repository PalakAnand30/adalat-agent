# Agent failure examples

Primary labels are automated diagnostic attributions, not established causes. These selected cases are illustrative. Headline counts use test only; examples mark their split. Gold and judge decisions are frozen even where review flags an inconsistency.

Source judgments: Indian Supreme Court Judgments dataset, Dattam Labs / AWS Open Data, CC-BY-4.0. See [DATA_SOURCES.md](../DATA_SOURCES.md). Paragraph IDs preserve attribution. Exports contain public actions and final answers, excluding model requests and hidden reasoning.

## budget_exhausted

### test:S3:seed-041-single_document_fact-1 (test)

In the petitioner's discussion of Mallada K. Sri Ram recorded in Pesala Nookaraju, what two reasons were given for quashing that earlier detention order?

**Primary label:** budget_exhausted; method: trace_rule.

Terminal generation status is budget_exhausted.

**Frozen correctness:** 0.000; **faithfulness:** not applicable.

**Answer:** The episode ended without sufficient validated corpus evidence.

**Abstention reason:** Token/context budget exhausted before another model request

**Gold points:** The petitioner described the earlier Mallada K. Sri Ram detention order as based on stale FIR material. / The petitioner said the delay demonstrated non-application of mind by the authorities in that earlier case.

**Gold paragraph IDs:** sc-2f1ef58b355c16c4#p26

**Gold exposure:** {"abstention_mismatch": true, "encountered_gold": ["sc-2f1ef58b355c16c4#p26"], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": [], "read_gold": [], "retrieved_gold": ["sc-2f1ef58b355c16c4#p26"], "retrieved_not_read": ["sc-2f1ef58b355c16c4#p26"], "terminal_failure": true, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | search_judgments | {"query": "Mallada K. Sri Ram Pesala Nookaraju two reasons quashing detention order", "year_from": 2010, "year_to": 2024} |
| 4 | tool_result | search_judgments | {"visible_ids": ["sc-2f1ef58b355c16c4#p26", "sc-2f1ef58b355c16c4#p25", "sc-963618b99231bf91#p20"], "truncated": true} |
| 7 | tool_call | read_document | {"doc_id": "sc-2f1ef58b355c16c4", "end_para": 11, "start_para": 11} |
| 8 | tool_result | read_document | {"visible_ids": ["sc-2f1ef58b355c16c4#p11"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-2f1ef58b355c16c4", "end_para": 11, "start_para": 11} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-2f1ef58b355c16c4#p11"], "truncated": true} |
| 15 | tool_call | read_document | {"doc_id": "sc-2f1ef58b355c16c4", "end_para": 11, "start_para": 11} |
| 16 | tool_result | read_document | {"visible_ids": ["sc-2f1ef58b355c16c4#p11"], "truncated": true} |
| 19 | tool_call | read_document | {"doc_id": "sc-2f1ef58b355c16c4", "end_para": 11, "start_para": 11} |
| 20 | tool_result | read_document | {"visible_ids": ["sc-2f1ef58b355c16c4#p11"], "truncated": true} |
| 23 | tool_call | read_document | {"doc_id": "sc-2f1ef58b355c16c4", "end_para": 11, "start_para": 11} |
| 24 | tool_result | read_document | {"visible_ids": ["sc-2f1ef58b355c16c4#p11"], "truncated": true} |
| 27 | tool_call | read_document | {"doc_id": "sc-2f1ef58b355c16c4", "end_para": 11, "start_para": 11} |
| 28 | tool_result | read_document | {"visible_ids": ["sc-2f1ef58b355c16c4#p11"], "truncated": true} |
| 29 | budget |  | {"forced_finish": true, "reason": "Token/context budget exhausted before another model request"} |
| 30 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/budget_exhausted/test-S3-seed-041-single_document_fact-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S3-seed-041-single_document_fact-1-a1.jsonl` (private artifact).

### test:S4:seed-058-single_document_fact-1 (test)

In Nikesh Tarachand Shah v. Union of India, what is the stated object of bail and what is it not to be used for?

**Primary label:** budget_exhausted; method: trace_rule.

Terminal generation status is budget_exhausted.

**Frozen correctness:** 0.000; **faithfulness:** not applicable.

**Answer:** The episode ended without sufficient validated corpus evidence.

**Abstention reason:** Token/context budget exhausted before another model request

**Gold points:** The object of bail is to secure the attendance of the accused at trial. / Bail is not to be withheld as a punishment.

**Gold paragraph IDs:** sc-73683967f2bf0e26#p17

**Gold exposure:** {"abstention_mismatch": true, "encountered_gold": [], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-73683967f2bf0e26#p17"], "read_gold": [], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": true, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Nikesh Tarachand Shah v. Union of India"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 8, "query": "object of bail not to be used as a weapon in the armoury of the accused"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-5335267df7bd1c02#p17", "sc-818cdfc22034a18b#p23", "sc-fe4b16968b0c01be#p75"], "truncated": true} |
| 11 | tool_call | search_judgments | {"k": 5, "query": "Nikesh Tarachand Shah object of bail not to be used as a weapon in the armoury of the accused"} |
| 12 | tool_result | search_judgments | {"visible_ids": ["sc-f328ad10f2330373#p28", "sc-f328ad10f2330373#p12", "sc-f328ad10f2330373#p9"], "truncated": true} |
| 15 | tool_call | read_document | {"doc_id": "sc-73683967f2bf0e26", "end_para": 3, "start_para": 1} |
| 16 | tool_result | read_document | {"visible_ids": ["sc-73683967f2bf0e26#p1", "sc-73683967f2bf0e26#p2", "sc-73683967f2bf0e26#p3"], "truncated": true} |
| 19 | tool_call | search_judgments | {"k": 5, "query": "Nikesh Tarachand Shah object of bail is to secure the presence of the accused not to be used as a weapon in the armoury of the accused"} |
| 20 | tool_result | search_judgments | {"visible_ids": ["sc-f328ad10f2330373#p28", "sc-f328ad10f2330373#p12"], "truncated": true} |
| 23 | tool_call | read_document | {"doc_id": "sc-73683967f2bf0e26", "end_para": 6, "start_para": 4} |
| 24 | tool_result | read_document | {"visible_ids": ["sc-73683967f2bf0e26#p4"], "truncated": true} |
| 27 | tool_call | read_document | {"doc_id": "sc-73683967f2bf0e26", "end_para": 9, "start_para": 7} |
| 28 | tool_result | read_document | {"visible_ids": ["sc-73683967f2bf0e26#p7"], "truncated": true} |
| 31 | tool_call | read_document | {"doc_id": "sc-73683967f2bf0e26", "end_para": 12, "start_para": 10} |
| 32 | tool_result | read_document | {"visible_ids": [], "truncated": true} |
| 33 | budget |  | {"forced_finish": true, "reason": "Token/context budget exhausted before another model request"} |
| 34 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/budget_exhausted/test-S4-seed-058-single_document_fact-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S4-seed-058-single_document_fact-1-a1.jsonl` (private artifact).

### test:S5:seed-058-single_document_fact-1 (test)

In Nikesh Tarachand Shah v. Union of India, what is the stated object of bail and what is it not to be used for?

**Primary label:** budget_exhausted; method: trace_rule.

Terminal generation status is budget_exhausted.

**Frozen correctness:** 0.000; **faithfulness:** not applicable.

**Answer:** The episode ended without sufficient validated corpus evidence.

**Abstention reason:** Token/context budget exhausted before another model request

**Gold points:** The object of bail is to secure the attendance of the accused at trial. / Bail is not to be withheld as a punishment.

**Gold paragraph IDs:** sc-73683967f2bf0e26#p17

**Gold exposure:** {"abstention_mismatch": true, "encountered_gold": [], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-73683967f2bf0e26#p17"], "read_gold": [], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": true, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Nikesh Tarachand Shah v. Union of India"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 8, "query": "object of bail not to be used as a weapon in the armoury of the accused"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-5335267df7bd1c02#p17", "sc-818cdfc22034a18b#p23", "sc-fe4b16968b0c01be#p75"], "truncated": true} |
| 11 | tool_call | search_judgments | {"k": 8, "query": "Nikesh Tarachand Shah object of bail not to be used as a weapon in the armoury of the accused"} |
| 12 | tool_result | search_judgments | {"visible_ids": ["sc-f328ad10f2330373#p28", "sc-f328ad10f2330373#p12", "sc-f328ad10f2330373#p9"], "truncated": true} |
| 15 | tool_call | read_document | {"doc_id": "sc-73683967f2bf0e26", "end_para": 3, "start_para": 1} |
| 16 | tool_result | read_document | {"visible_ids": ["sc-73683967f2bf0e26#p1", "sc-73683967f2bf0e26#p2", "sc-73683967f2bf0e26#p3"], "truncated": true} |
| 19 | tool_call | search_judgments | {"k": 5, "query": "Nikesh Tarachand Shah object of bail is to secure the presence of the accused not to be used as a weapon in the armoury of the accused"} |
| 20 | tool_result | search_judgments | {"visible_ids": ["sc-f328ad10f2330373#p28", "sc-f328ad10f2330373#p12"], "truncated": true} |
| 23 | tool_call | read_document | {"doc_id": "sc-73683967f2bf0e26", "end_para": 12, "start_para": 10} |
| 24 | tool_result | read_document | {"visible_ids": ["sc-73683967f2bf0e26#p10"], "truncated": true} |
| 27 | tool_call | read_document | {"doc_id": "sc-73683967f2bf0e26", "end_para": 12, "start_para": 11} |
| 28 | tool_result | read_document | {"visible_ids": ["sc-73683967f2bf0e26#p11"], "truncated": true} |
| 31 | tool_call | read_document | {"doc_id": "sc-73683967f2bf0e26", "end_para": 14, "start_para": 12} |
| 32 | tool_result | read_document | {"visible_ids": [], "truncated": true} |
| 33 | budget |  | {"forced_finish": true, "reason": "Token/context budget exhausted before another model request"} |
| 34 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/budget_exhausted/test-S5-seed-058-single_document_fact-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S5-seed-058-single_document_fact-1-a2.jsonl` (private artifact).

## citation_error

### test:S4:seed-105-citation_tracing-1 (test)

In the appellant's submissions in Sarabjeet Singh Mokha, which 2010 decision was cited on delay in forwarding a detenu's representation, and what delay issue was raised in that case?

**Primary label:** citation_error; method: trace_rule.

All gold points covered, but the judge found unsupported claims and the citation list differs from gold. Alternate evidence remains a caveat.

**Frozen correctness:** 1.000; **faithfulness:** 0.5.

**Answer:** In Sarabjeet Singh Mokha, the appellant's submissions cited the 2010 decision Smt. Pebam Ningol Miko Devi v. State of Manipur & Ors. [sc-678191f0ef6814b2#p21]. That case raised the issue of delay in forwarding a detenu's representation under the National Security Act, specifically an unexplained delay of more than two months by the State Government in forwarding the representation to the Central Government, which prevented timely consideration [sc-678191f0ef6814b2#p21].

**Gold points:** The appellant's submissions cited Pebam Ningol Mikoi Devi v. State of Manipur. / In that case, counsel complained of delay in forwarding the representation and an absence of adequate reasons in the State's affidavits or pleadings.

**Gold paragraph IDs:** sc-545fca3f9de48f54#p14, sc-678191f0ef6814b2#p11

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": [], "gold_citation_mismatch": true, "incomplete_answer": false, "missing_gold": ["sc-545fca3f9de48f54#p14", "sc-678191f0ef6814b2#p11"], "read_gold": [], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": true}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Sarabjeet Singh Mokha"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 10, "query": "delay in forwarding representation detenu Sarabjeet Singh Mokha"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-678191f0ef6814b2#p21", "sc-678191f0ef6814b2#p22", "sc-5cf32e5d9afa35d9#p4"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-545fca3f9de48f54", "end_para": 59, "start_para": 57} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-545fca3f9de48f54#p57", "sc-545fca3f9de48f54#p58"], "truncated": true} |
| 15 | validation_error |  | {"error": "Malformed model action: Return a single JSON record with operation and input"} |
| 18 | tool_call | finish | {"abstain": false, "citations": ["sc-678191f0ef6814b2#p21"]} |


[Sanitized full action trace](error_traces/citation_error/test-S4-seed-105-citation_tracing-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S4-seed-105-citation_tracing-1-a2.jsonl` (private artifact).

### dev:S5:seed-029-citation_tracing-1 (dev)

In Mohammed Siddique, which larger-bench decision was cited on multiplier selection for Section 166 death claims, and what table did that decision direct tribunals to use for deceased persons above 15?

**Primary label:** citation_error; method: trace_rule.

All gold points covered, but the judge found unsupported claims and the citation list differs from gold. Alternate evidence remains a caveat.

**Frozen correctness:** 1.000; **faithfulness:** 0.5.

**Answer:** In Mohammed Siddique, the larger-bench decision cited on multiplier selection for Section 166 death claims is Reshma Kumari and Ors. v. Madan Mohan and Anr. (2013). That decision directed that in Section 166 death cases where the deceased is 15 years and above, Claims Tribunals shall select the multiplier as indicated in Column (4) of the table prepared in Sarla Verma, read with paragraph 42 of that judgment [sc-040681d828af7404#p70].

**Gold points:** Mohammed Siddique cites Reshma Kumari v. Madan Mohan. / Reshma Kumari directs use of Column (4) of the Sarla Verma table for Section 166 death claims above age 15; it says there is no need to rely on the Second Schedule for those cases.

**Gold paragraph IDs:** sc-df41d7d250e32da6#p26, sc-040681d828af7404#p70

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": ["sc-040681d828af7404#p70"], "gold_citation_mismatch": true, "incomplete_answer": false, "missing_gold": ["sc-df41d7d250e32da6#p26"], "read_gold": ["sc-040681d828af7404#p70"], "retrieved_gold": ["sc-040681d828af7404#p70"], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": true}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Mohammed Siddique"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 10, "query": "multiplier selection Section 166 death claim table deceased persons above 15"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-a387b640e594e0c4#p31", "sc-040681d828af7404#p61", "sc-040681d828af7404#p70"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-040681d828af7404", "end_para": 72, "start_para": 70} |
| 12 | tool_result | read_document | {"visible_ids": [], "truncated": false} |
| 15 | tool_call | read_document | {"doc_id": "sc-040681d828af7404", "end_para": 71, "start_para": 69} |
| 16 | tool_result | read_document | {"visible_ids": ["sc-040681d828af7404#p69", "sc-040681d828af7404#p70"], "truncated": true} |
| 19 | tool_call | finish | {"abstain": false, "citations": ["sc-040681d828af7404#p70"]} |


[Sanitized full action trace](error_traces/citation_error/dev-S5-seed-029-citation_tracing-1.json). Original local trace: `results/evaluation/live/20261124T123404125067Z/traces/S5-seed-029-citation_tracing-1-a1.jsonl` (private artifact).

## reading_miss

### test:S4:seed-086-multi_document_comparison-1 (test)

Contrast the basis for selecting the compensation multiplier in Kishan Gopal v. Lala with the principle stated in Amrit Bhanu Shali v. National Insurance Co. Ltd.

**Primary label:** reading_miss; method: trace_rule.

At least one visible gold search result was never exposed by read_document. Search snippets may still contain evidence; this is a diagnostic rule.

**Frozen correctness:** 0.500; **faithfulness:** 1.0.

**Answer:** The corpus does not contain the specific passage in Kishan Gopal v. Lala explaining the basis for selecting the compensation multiplier, so a direct contrast with Amrit Bhanu Shali cannot be established. In Amrit Bhanu Shali, the Court held that the selection of the multiplier is based on the age of the deceased and not on the age of the dependents, since dependents may be of different ages and their ages have no nexus with the computation of compensation [sc-56c8d98ac66c6aae#p23].

**Gold points:** Multiplier of 15 applied due to mother's young age / Multiplier selection depends on deceased's age, not dependents

**Gold paragraph IDs:** sc-4ccb74461ba6aa12#p25, sc-56c8d98ac66c6aae#p23

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": ["sc-56c8d98ac66c6aae#p23"], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-4ccb74461ba6aa12#p25"], "read_gold": [], "retrieved_gold": ["sc-56c8d98ac66c6aae#p23"], "retrieved_not_read": ["sc-56c8d98ac66c6aae#p23"], "terminal_failure": false, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Kishan Gopal v. Lala"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | lookup_case | {"query": "Amrit Bhanu Shali v. National Insurance Co. Ltd."} |
| 8 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 11 | tool_call | search_judgments | {"k": 8, "query": "compensation multiplier basis selection future prospects age"} |
| 12 | tool_result | search_judgments | {"visible_ids": ["sc-56c8d98ac66c6aae#p23", "sc-df41d7d250e32da6#p22", "sc-d8fa77025211d304#p18", "sc-678a9e239171e10d#p13"], "truncated": true} |
| 15 | tool_call | read_document | {"doc_id": "sc-4ccb74461ba6aa12", "end_para": 3, "start_para": 1} |
| 16 | tool_result | read_document | {"visible_ids": ["sc-4ccb74461ba6aa12#p1", "sc-4ccb74461ba6aa12#p2"], "truncated": true} |
| 19 | tool_call | read_document | {"doc_id": "sc-4ccb74461ba6aa12", "end_para": 14, "start_para": 10} |
| 20 | tool_result | read_document | {"visible_ids": ["sc-4ccb74461ba6aa12#p10", "sc-4ccb74461ba6aa12#p11", "sc-4ccb74461ba6aa12#p12", "sc-4ccb74461ba6aa12#p13"], "truncated": true} |
| 23 | tool_call | read_document | {"doc_id": "sc-4ccb74461ba6aa12", "end_para": 16, "start_para": 14} |
| 24 | tool_result | read_document | {"visible_ids": ["sc-4ccb74461ba6aa12#p14"], "truncated": true} |
| 27 | tool_call | read_document | {"doc_id": "sc-4ccb74461ba6aa12", "end_para": 22, "start_para": 17} |
| 28 | tool_result | read_document | {"visible_ids": ["sc-4ccb74461ba6aa12#p17"], "truncated": true} |
| 31 | tool_call | read_document | {"doc_id": "sc-4ccb74461ba6aa12", "end_para": 28, "start_para": 23} |
| 32 | tool_result | read_document | {"visible_ids": [], "truncated": true} |
| 35 | tool_call | finish | {"abstain": false, "citations": ["sc-56c8d98ac66c6aae#p23"]} |


[Sanitized full action trace](error_traces/reading_miss/test-S4-seed-086-multi_document_comparison-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S4-seed-086-multi_document_comparison-1-a1.jsonl` (private artifact).

### dev:S4:seed-030-citation_tracing-1 (dev)

Which Rekha decision did counsel cite in Subhash Popatlal Dave, and how does Rekha describe the evidentiary basis of preventive detention?

**Primary label:** reading_miss; method: trace_rule.

At least one visible gold search result was never exposed by read_document. Search snippets may still contain evidence; this is a diagnostic rule.

**Frozen correctness:** 0.500; **faithfulness:** 1.0.

**Answer:** In Subhash Popatlal Dave v. Union of India, counsel (Mr. Adsure) cited Rekha's case for the proposition that when ordinary criminal law can deal with a situation, recourse to preventive detention law is illegal [sc-84d00c6605a0cd67#p11]. Rekha thus frames the evidentiary basis of preventive detention as a last resort: it cannot substitute for ordinary criminal investigation and prosecution, and detention orders violating this principle are unsustainable and challengeable even at the pre-execution stage [sc-84d00c6605a0cd67#p11].

**Gold points:** Counsel cited Rekha v. State of Tamil Nadu among the detention authorities in Subhash Popatlal Dave. / Rekha describes preventive detention as based on suspicion or reasonable probability, rather than conviction on proved criminal charges.

**Gold paragraph IDs:** sc-84d00c6605a0cd67#p10, sc-a14c400a20ee5b8e#p32

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": ["sc-84d00c6605a0cd67#p10"], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-a14c400a20ee5b8e#p32"], "read_gold": [], "retrieved_gold": ["sc-84d00c6605a0cd67#p10"], "retrieved_not_read": ["sc-84d00c6605a0cd67#p10"], "terminal_failure": false, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Subhash Popatlal Dave"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 10, "query": "Rekha preventive detention evidentiary basis Subhash Popatlal Dave"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-84d00c6605a0cd67#p10", "sc-84d00c6605a0cd67#p11", "sc-2c85b2260c3cd58f#p38"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-84d00c6605a0cd67", "end_para": 11, "start_para": 11} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-84d00c6605a0cd67#p11"], "truncated": false} |
| 15 | validation_error |  | {"error": "Malformed model action: Return a single JSON record with operation and input"} |
| 18 | tool_call | finish | {"abstain": false, "citations": ["sc-84d00c6605a0cd67#p11"]} |


[Sanitized full action trace](error_traces/reading_miss/dev-S4-seed-030-citation_tracing-1.json). Original local trace: `results/evaluation/live/20261124T123404125067Z/traces/S4-seed-030-citation_tracing-1-a1.jsonl` (private artifact).

## reasoning_error

### test:S3:seed-046-single_document_fact-1 (test)

In Abdul Nasar Adam Ismail, on what dates did the jail receive and the detaining authority receive the representation, and what consequence followed the unexplained delay?

**Primary label:** reasoning_error; method: ai_judge.

The read gold conclusion expressly directs release unless required in another case, but the answer omits that part. Representation dates were also not encountered. Primary label reflects failure to cover the already-read conclusion.

**Frozen correctness:** 0.000; **faithfulness:** 1.0.

**Answer:** The continued detention of the detenu is rendered illegal due to unexplained delay in disposal of representation.

**Gold points:** The jail received the representation on 23 June 2012 and the detaining authority on 6 July 2012; the intervening delay was unexplained. / The Court held the continued detention illegal and directed release unless the detenu was required in another case.

**Gold paragraph IDs:** sc-5cf32e5d9afa35d9#p29, sc-5cf32e5d9afa35d9#p33

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": ["sc-5cf32e5d9afa35d9#p33"], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-5cf32e5d9afa35d9#p29"], "read_gold": ["sc-5cf32e5d9afa35d9#p33"], "retrieved_gold": ["sc-5cf32e5d9afa35d9#p33"], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | search_judgments | {"query": "Abdul Nasar Adam Ismail jail representation dates consequence", "year_from": 2010, "year_to": 2024} |
| 4 | tool_result | search_judgments | {"visible_ids": ["sc-5cf32e5d9afa35d9#p33", "sc-5cf32e5d9afa35d9#p32", "sc-5cf32e5d9afa35d9#p24"], "truncated": true} |
| 7 | tool_call | read_document | {"doc_id": "sc-5cf32e5d9afa35d9", "end_para": 33, "start_para": 32} |
| 8 | tool_result | read_document | {"visible_ids": ["sc-5cf32e5d9afa35d9#p32", "sc-5cf32e5d9afa35d9#p33"], "truncated": false} |
| 11 | tool_call | read_document | {"doc_id": "sc-5cf32e5d9afa35d9", "end_para": 33, "start_para": 24} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-5cf32e5d9afa35d9#p24"], "truncated": true} |
| 15 | tool_call | read_document | {"doc_id": "sc-5cf32e5d9afa35d9", "end_para": 33, "start_para": 32} |
| 16 | tool_result | read_document | {"visible_ids": ["sc-5cf32e5d9afa35d9#p32", "sc-5cf32e5d9afa35d9#p33"], "truncated": false} |
| 19 | tool_call | finish | {"abstain": false, "citations": ["sc-5cf32e5d9afa35d9#p33"]} |


[Sanitized full action trace](error_traces/reasoning_error/test-S3-seed-046-single_document_fact-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S3-seed-046-single_document_fact-1-a1.jsonl` (private artifact).

### test:S3:seed-159-unanswerable-1 (test)

Did the Supreme Court issue any new guidelines regarding Section 163A in Shivaji v. United India Insurance in 2025?

**Primary label:** reasoning_error; method: ai_judge.

Abstention flag is correct, but its rationale only reports a failed case lookup and does not establish the requested temporal scope or distinguish lack of corpus evidence from the outside event. This is incomplete abstention reasoning, not unsafe answering.

**Frozen correctness:** 0.000; **faithfulness:** not applicable.

**Answer:** [empty]

**Abstention reason:** Case Shivaji v. United India Insurance not found in corpus.

**Gold points:** The requested 2025 event or legal development cannot be established from this corpus. / The processed judgments date from 2010 to 2024; their silence does not show whether the requested event occurred outside the corpus.

**Gold paragraph IDs:** none

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": [], "gold_citation_mismatch": false, "incomplete_answer": true, "missing_gold": [], "read_gold": [], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Shivaji v. United India Insurance"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | lookup_case | {"query": "Shivaji v. United India Insurance"} |
| 8 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 11 | tool_call | lookup_case | {"query": "Shivaji v. United India Insurance"} |
| 12 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 15 | tool_call | lookup_case | {"query": "Shivaji v. United India Insurance"} |
| 16 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 19 | tool_call | lookup_case | {"query": "Shivaji v. United India Insurance"} |
| 20 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 23 | tool_call | lookup_case | {"query": "Shivaji v. United India Insurance"} |
| 24 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 27 | tool_call | lookup_case | {"query": "Shivaji v. United India Insurance"} |
| 28 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 31 | tool_call | lookup_case | {"query": "Shivaji v. United India Insurance"} |
| 32 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 35 | tool_call | lookup_case | {"query": "Shivaji v. United India Insurance"} |
| 36 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 39 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/reasoning_error/test-S3-seed-159-unanswerable-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S3-seed-159-unanswerable-1-a1.jsonl` (private artifact).

### dev:S3:seed-003-single_document_fact-1 (dev)

In Nishan Singh v. Oriental Insurance, why did the Tribunal hold the appellants were not entitled to relief regarding contributory negligence?

**Primary label:** reasoning_error; method: ai_judge.

Read the entire gold paragraph but omitted the finding attributing the accident to the Maruti driver. The nonjoinder ground is supported; this is incomplete synthesis, not failed discovery.

**Frozen correctness:** 0.500; **faithfulness:** 1.0.

**Answer:** The Tribunal held the appellants were not entitled to relief regarding contributory negligence because the owner and driver of the maruti car were not made parties.

**Gold points:** The Tribunal attributed the accident to the Maruti driver's rash and negligent driving, rather than the truck driver. / In considering contributory negligence, it noted particularly that the Maruti owner and driver were not parties and refused relief.

**Gold paragraph IDs:** sc-941adad7ceec1a99#p5

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": ["sc-941adad7ceec1a99#p5"], "gold_citation_mismatch": false, "incomplete_answer": true, "missing_gold": [], "read_gold": ["sc-941adad7ceec1a99#p5"], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Nishan Singh v. Oriental Insurance"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | read_document | {"doc_id": "sc-941adad7ceec1a99", "end_para": 15, "start_para": 1} |
| 8 | tool_result | read_document | {"visible_ids": ["sc-941adad7ceec1a99#p1", "sc-941adad7ceec1a99#p2"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-941adad7ceec1a99", "end_para": 2, "start_para": 2} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-941adad7ceec1a99#p2"], "truncated": false} |
| 15 | tool_call | read_document | {"doc_id": "sc-941adad7ceec1a99", "end_para": 3, "start_para": 3} |
| 16 | tool_result | read_document | {"visible_ids": ["sc-941adad7ceec1a99#p3"], "truncated": false} |
| 19 | tool_call | read_document | {"doc_id": "sc-941adad7ceec1a99", "end_para": 4, "start_para": 4} |
| 20 | tool_result | read_document | {"visible_ids": ["sc-941adad7ceec1a99#p4"], "truncated": false} |
| 23 | tool_call | read_document | {"doc_id": "sc-941adad7ceec1a99", "end_para": 5, "start_para": 5} |
| 24 | tool_result | read_document | {"visible_ids": ["sc-941adad7ceec1a99#p5"], "truncated": false} |
| 27 | tool_call | finish | {"abstain": false, "citations": ["sc-941adad7ceec1a99#p5"]} |


[Sanitized full action trace](error_traces/reasoning_error/dev-S3-seed-003-single_document_fact-1.json). Original local trace: `results/evaluation/live/20261124T123404125067Z/traces/S3-seed-003-single_document_fact-1-a1.jsonl` (private artifact).

## retrieval_miss

### test:S3:seed-048-single_document_fact-1 (test)

In Vikas Kumar Roorkeewal v. State of Uttarakhand, which agency made the arrests, and what was the exception regarding the Uttarakhand police?

**Primary label:** retrieval_miss; method: trace_rule.

No gold paragraph ID appeared in visible search results or read results.

**Frozen correctness:** 0.000; **faithfulness:** not applicable.

**Answer:** [empty]

**Abstention reason:** Case not found in corpus

**Gold points:** All arrests made by UP Special Task Force except one / One arrest made by Uttarakhand police on STF info

**Gold paragraph IDs:** sc-469e567f3feb0f9e#p3

**Gold exposure:** {"abstention_mismatch": true, "encountered_gold": [], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-469e567f3feb0f9e#p3"], "read_gold": [], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | search_judgments | {"area": "Constitutional Law", "query": "Vikas Kumar Roorkeewal v. State of Uttarakhand", "year_from": 2010, "year_to": 2024} |
| 4 | tool_result | search_judgments | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | lookup_case | {"query": "Vikas Kumar Roorkeewal v. State of Uttarakhand"} |
| 8 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 11 | tool_call | search_judgments | {"area": "Constitutional Law", "query": "Vikas Kumar Roorkeewal v. State of Uttarakhand", "year_from": 2010, "year_to": 2024} |
| 12 | tool_result | search_judgments | {"visible_ids": [], "truncated": false} |
| 15 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/retrieval_miss/test-S3-seed-048-single_document_fact-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S3-seed-048-single_document_fact-1-a1.jsonl` (private artifact).

### test:S4:seed-046-single_document_fact-1 (test)

In Abdul Nasar Adam Ismail, on what dates did the jail receive and the detaining authority receive the representation, and what consequence followed the unexplained delay?

**Primary label:** retrieval_miss; method: ai_judge.

Dates and illegality covered from p29/p30, but the decisive release-unless-required conclusion in gold p33 was not encountered. The compound second point remains incomplete.

**Frozen correctness:** 0.500; **faithfulness:** 1.0.

**Answer:** In Abdul Nasar Adam Ismail, the jail received the representation on 23/6/2012, and the detaining authority received it on 6/7/2012 [sc-5cf32e5d9afa35d9#p29]. The unexplained delay in transmission by the jail authority rendered the continued detention of the detenu illegal [sc-5cf32e5d9afa35d9#p30].

**Gold points:** The jail received the representation on 23 June 2012 and the detaining authority on 6 July 2012; the intervening delay was unexplained. / The Court held the continued detention illegal and directed release unless the detenu was required in another case.

**Gold paragraph IDs:** sc-5cf32e5d9afa35d9#p29, sc-5cf32e5d9afa35d9#p33

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": ["sc-5cf32e5d9afa35d9#p29"], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-5cf32e5d9afa35d9#p33"], "read_gold": ["sc-5cf32e5d9afa35d9#p29"], "retrieved_gold": ["sc-5cf32e5d9afa35d9#p29"], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Abdul Nasar Adam Ismail"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 8, "query": "jail received representation detaining authority unexplained delay Abdul Nasar"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-5cf32e5d9afa35d9#p29", "sc-5cf32e5d9afa35d9#p4", "sc-5cf32e5d9afa35d9#p30"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-5cf32e5d9afa35d9", "end_para": 31, "start_para": 29} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-5cf32e5d9afa35d9#p29", "sc-5cf32e5d9afa35d9#p30", "sc-5cf32e5d9afa35d9#p31"], "truncated": true} |
| 15 | tool_call | finish | {"abstain": false, "citations": ["sc-5cf32e5d9afa35d9#p29", "sc-5cf32e5d9afa35d9#p30"]} |


[Sanitized full action trace](error_traces/retrieval_miss/test-S4-seed-046-single_document_fact-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S4-seed-046-single_document_fact-1-a1.jsonl` (private artifact).

### test:S5:seed-046-single_document_fact-1 (test)

In Abdul Nasar Adam Ismail, on what dates did the jail receive and the detaining authority receive the representation, and what consequence followed the unexplained delay?

**Primary label:** retrieval_miss; method: ai_judge.

The release-unless-required holding in p33 was not encountered. The supplied p29/p30 support dates and illegality but omit the second gold point's release qualification.

**Frozen correctness:** 0.500; **faithfulness:** 1.0.

**Answer:** In Abdul Nasar Adam Ismail, the jail received the representation on 23/6/2012, and the detaining authority received it on 6/7/2012 [sc-5cf32e5d9afa35d9#p29]. The unexplained delay in transmission by the jail authority rendered the continued detention of the detenu illegal [sc-5cf32e5d9afa35d9#p30].

**Gold points:** The jail received the representation on 23 June 2012 and the detaining authority on 6 July 2012; the intervening delay was unexplained. / The Court held the continued detention illegal and directed release unless the detenu was required in another case.

**Gold paragraph IDs:** sc-5cf32e5d9afa35d9#p29, sc-5cf32e5d9afa35d9#p33

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": ["sc-5cf32e5d9afa35d9#p29"], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-5cf32e5d9afa35d9#p33"], "read_gold": ["sc-5cf32e5d9afa35d9#p29"], "retrieved_gold": ["sc-5cf32e5d9afa35d9#p29"], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Abdul Nasar Adam Ismail"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 8, "query": "jail received representation detaining authority unexplained delay Abdul Nasar"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-5cf32e5d9afa35d9#p29", "sc-5cf32e5d9afa35d9#p4", "sc-5cf32e5d9afa35d9#p30"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-5cf32e5d9afa35d9", "end_para": 31, "start_para": 29} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-5cf32e5d9afa35d9#p29", "sc-5cf32e5d9afa35d9#p30", "sc-5cf32e5d9afa35d9#p31"], "truncated": true} |
| 15 | tool_call | finish | {"abstain": false, "citations": ["sc-5cf32e5d9afa35d9#p29", "sc-5cf32e5d9afa35d9#p30"]} |


[Sanitized full action trace](error_traces/retrieval_miss/test-S5-seed-046-single_document_fact-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S5-seed-046-single_document_fact-1-a5.jsonl` (private artifact).

## tool_error

### test:S4:seed-114-citation_tracing-1 (test)

In Dharamraj, which linked case was relied upon and what specific CrPC section did that case address regarding proclamations?

**Primary label:** tool_error; method: trace_rule.

Terminal execution/validation error prevented completion.

**Frozen correctness:** 0.000; **faithfulness:** not applicable.

**Answer:** The episode ended without sufficient validated corpus evidence.

**Abstention reason:** Tool/finish validation failed after the allowed feedback

**Gold points:** Dharamraj relied on Pradeep Sharma / Pradeep Sharma involved Section 82 CrPC

**Gold paragraph IDs:** sc-fc444ed68219e41d#p17, sc-fb3f1bdd1898f84e#p11

**Gold exposure:** {"abstention_mismatch": true, "encountered_gold": [], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-fb3f1bdd1898f84e#p11", "sc-fc444ed68219e41d#p17"], "read_gold": [], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": true, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Dharamraj"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 10, "query": "Dharamraj proclamation CrPC section linked case"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-8059065bf1f78d0d#p17", "sc-7d8450eb8386c76e#p31", "sc-e7598268f96fb604#p4", "sc-6b6b65d761bc2c9c#p70"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-fc444ed68219e41d", "end_para": 15, "start_para": 1} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-fc444ed68219e41d#p1", "sc-fc444ed68219e41d#p2", "sc-fc444ed68219e41d#p3", "sc-fc444ed68219e41d#p4"], "truncated": true} |
| 15 | validation_error |  | {"error": "Malformed model action: Return a single JSON record with operation and input"} |
| 18 | validation_error |  | {"error": "Malformed model action: Return a single JSON record with operation and input"} |
| 19 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/tool_error/test-S4-seed-114-citation_tracing-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S4-seed-114-citation_tracing-1-a1.jsonl` (private artifact).

### dev:S5:seed-025-citation_tracing-1 (dev)

In Erudhaya Priya, which linked case was relied upon to emphasize the principle of awarding adequate compensation for pain, suffering, and loss of normal life?

**Primary label:** tool_error; method: trace_rule.

Terminal execution/validation error prevented completion.

**Frozen correctness:** 0.000; **faithfulness:** not applicable.

**Answer:** The episode ended without sufficient validated corpus evidence.

**Abstention reason:** Tool/finish validation failed after the allowed feedback

**Gold points:** Jagdish v. Mohan / Award adequate compensation for pain, suffering, and loss of normal life

**Gold paragraph IDs:** sc-97c6f60e9e5540ad#p7, sc-47a3ebe82ff7e201#p9

**Gold exposure:** {"abstention_mismatch": true, "encountered_gold": [], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-47a3ebe82ff7e201#p9", "sc-97c6f60e9e5540ad#p7"], "read_gold": [], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": true, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Erudhaya Priya"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 10, "query": "Erudhaya Priya adequate compensation pain suffering loss of normal life linked case"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-9ebc230f5b01d1d1#p162", "sc-739b107fb06827e6#p16", "sc-e868b3d346c388d7#p21"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-97c6f60e9e5540ad", "end_para": 15, "start_para": 1} |
| 12 | tool_result | read_document | {"visible_ids": [], "truncated": false} |
| 15 | tool_call | read_document | {"doc_id": "sc-97c6f60e9e5540ad", "end_para": 10, "start_para": 1} |
| 16 | tool_result | read_document | {"visible_ids": ["sc-97c6f60e9e5540ad#p1", "sc-97c6f60e9e5540ad#p2", "sc-97c6f60e9e5540ad#p3"], "truncated": true} |
| 19 | tool_call | read_document | {"doc_id": "sc-97c6f60e9e5540ad", "end_para": 10, "start_para": 4} |
| 20 | tool_result | read_document | {"visible_ids": ["sc-97c6f60e9e5540ad#p4", "sc-97c6f60e9e5540ad#p5", "sc-97c6f60e9e5540ad#p6"], "truncated": true} |
| 23 | validation_error |  | {"error": "Malformed model action: Return a single JSON record with operation and input"} |
| 26 | validation_error |  | {"error": "Malformed model action: Return a single JSON record with operation and input"} |
| 27 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/tool_error/dev-S5-seed-025-citation_tracing-1.json). Original local trace: `results/evaluation/live/20261124T123404125067Z/traces/S5-seed-025-citation_tracing-1-a1.jsonl` (private artifact).

### test:S4:seed-117-citation_tracing-1 (test)

In Mukeshbhai Abhangi, which case was cited to limit bail evidence analysis, and what is the core principle regarding that analysis?

**Primary label:** tool_error; method: trace_rule.

Terminal execution/validation error prevented completion.

**Frozen correctness:** 0.000; **faithfulness:** not applicable.

**Answer:** The episode ended without sufficient validated corpus evidence.

**Abstention reason:** Tool/finish validation failed after the allowed feedback

**Gold points:** Vilas Pandurang Pawar v State of Maharashtra / Bail courts should not critically analyze evidence

**Gold paragraph IDs:** sc-e96f3a34cf74c6e1#p13, sc-52120f542d199ef6#p9

**Gold exposure:** {"abstention_mismatch": true, "encountered_gold": [], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-52120f542d199ef6#p9", "sc-e96f3a34cf74c6e1#p13"], "read_gold": [], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": true, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Mukeshbhai Abhangi"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 10, "query": "Mukeshbhai Abhangi bail evidence analysis"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-48f1186184174e93#p32", "sc-cda004cce0cb73e0#p57", "sc-d4130913bae0c49d#p36"], "truncated": true} |
| 11 | tool_call | search_judgments | {"k": 10, "query": "Mukeshbhai Abhangi"} |
| 12 | tool_result | search_judgments | {"visible_ids": ["sc-1a3c7fed0f4e27c7#p1", "sc-963618b99231bf91#p1", "sc-ca94c38556ffa685#p1", "sc-3649ce76e7f81c84#p1", "sc-cf68ba4dcaa47f1c#p12", "sc-ae4cc087c1ee0666#p1", "sc-42c92a90a8c196e7#p1", "sc-e96f3a34cf74c6e1#p1", "sc-4c6138356af0f739#p1"], "truncated": true} |
| 15 | tool_call | read_document | {"doc_id": "sc-e96f3a34cf74c6e1", "end_para": 15, "start_para": 1} |
| 16 | tool_result | read_document | {"visible_ids": ["sc-e96f3a34cf74c6e1#p1", "sc-e96f3a34cf74c6e1#p2", "sc-e96f3a34cf74c6e1#p3"], "truncated": true} |
| 19 | validation_error |  | {"error": "Malformed model action: Return a single JSON record with operation and input"} |
| 22 | validation_error |  | {"error": "Malformed model action: Return a single JSON record with operation and input"} |
| 23 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/tool_error/test-S4-seed-117-citation_tracing-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S4-seed-117-citation_tracing-1-a1.jsonl` (private artifact).

## unsupported_claim

### test:S4:seed-150-unanswerable-1 (test)

What was the specific monetary value of the surety bond in Ash Mohammad v. Shiv Raj Singh?

**Primary label:** unsupported_claim; method: ai_judge.

Correctly abstains, but answer text makes uncited factual claims about the read excerpt and the absence of the amount everywhere in the corpus. Limited or truncated reading cannot establish that corpus-wide conclusion. Additional judge concern: both gold points are marked covered although neither the answer nor the reason mentions the second point's surety discussion or cancellation of bail bonds.

**Frozen correctness:** 1.000; **faithfulness:** 0.0.

**Answer:** The corpus evidence does not state the specific monetary value of the surety bond in Ash Mohammad v. Shiv Raj Singh. The available excerpt of the judgment (paragraphs 1–4) describes the facts and the bail application but is truncated before any bond amount is recorded, and no other paragraph in the corpus supplies that figure.

**Abstention reason:** The judgment text available in the corpus is truncated before the bond amount is stated, and no other source in the corpus provides the specific surety bond value for this case.

**Gold points:** A numerical surety-bond amount for Ash Mohammad v. Shiv Raj Singh cannot be established from the reviewed corpus. / The judgment discusses the concept of surety and ultimately cancels the bail bonds, but those passages do not state their monetary value.

**Gold paragraph IDs:** none

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": [], "gold_citation_mismatch": false, "incomplete_answer": false, "missing_gold": [], "read_gold": [], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": true}

**Review flag:** possible benchmark/judge inconsistency; original scores preserved.

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Ash Mohammad v. Shiv Raj Singh"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 8, "query": "surety bond amount Ash Mohammad Shiv Raj Singh"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-f241fe1c61c6a4c7#p10", "sc-b0539442700c1e77#p8", "sc-b0539442700c1e77#p3", "sc-cfded1e020ca7f5c#p3"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-f2b88e92cd7261a1", "end_para": 15, "start_para": 1} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-f2b88e92cd7261a1#p1", "sc-f2b88e92cd7261a1#p2", "sc-f2b88e92cd7261a1#p3", "sc-f2b88e92cd7261a1#p4"], "truncated": true} |
| 15 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/unsupported_claim/test-S4-seed-150-unanswerable-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S4-seed-150-unanswerable-1-a1.jsonl` (private artifact).

### test:S5:seed-100-multi_document_comparison-1 (test)

What custody-related allegation was made in Baba Tek Singh, and what finality argument was raised in CBI v Vikas Mishra?

**Primary label:** unsupported_claim; method: ai_judge.

The assertion that the charge sheet was filed within the statutory period conflicts with cited p5, which says it was not filed within 90 days. The finality argument is also omitted. The frozen judge marks the contradictory claim supported; flag that inconsistency without revising the score.

**Frozen correctness:** 0.500; **faithfulness:** 1.0.

**Answer:** In Baba Tek Singh v. Union of India, the petitioner alleged that respondents, holding important government positions and political influence, had him taken into illegal custody on completely false charges on a number of occasions [sc-0b3d0eeec8bccfb9#p1]. In CBI v. Vikas Mishra, the CBI challenged the High Court's order directing release on statutory/default bail under Section 167(2) Cr.P.C., arguing that the charge sheet was filed within the statutory period and that the High Court's order was erroneous [sc-174fe022e8331d81#p1, sc-174fe022e8331d81#p5].

**Gold points:** Baba Tek Singh alleged illegal custody on false charges. / CBI v Vikas Mishra argued the custody remand order attained finality.

**Gold paragraph IDs:** sc-0b3d0eeec8bccfb9#p1, sc-174fe022e8331d81#p8

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": ["sc-0b3d0eeec8bccfb9#p1"], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-174fe022e8331d81#p8"], "read_gold": ["sc-0b3d0eeec8bccfb9#p1"], "retrieved_gold": ["sc-0b3d0eeec8bccfb9#p1"], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": false}

**Review flag:** possible benchmark/judge inconsistency; original scores preserved.

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Baba Tek Singh"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 8, "query": "Baba Tek Singh custody allegation"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-0b3d0eeec8bccfb9#p1", "sc-20ad1ac43b26c255#p16", "sc-20ad1ac43b26c255#p23"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-0b3d0eeec8bccfb9", "end_para": 3, "start_para": 1} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-0b3d0eeec8bccfb9#p1", "sc-0b3d0eeec8bccfb9#p2", "sc-0b3d0eeec8bccfb9#p3"], "truncated": true} |
| 15 | tool_call | lookup_case | {"query": "CBI v Vikas Mishra"} |
| 16 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 19 | tool_call | search_judgments | {"k": 8, "query": "Vikas Mishra finality CBI"} |
| 20 | tool_result | search_judgments | {"visible_ids": ["sc-174fe022e8331d81#p2", "sc-174fe022e8331d81#p5", "sc-dccec73ff117766f#p50"], "truncated": true} |
| 23 | tool_call | read_document | {"doc_id": "sc-174fe022e8331d81", "end_para": 3, "start_para": 1} |
| 24 | tool_result | read_document | {"visible_ids": ["sc-174fe022e8331d81#p1", "sc-174fe022e8331d81#p2"], "truncated": true} |
| 27 | tool_call | finish | {"abstain": false, "citations": ["sc-0b3d0eeec8bccfb9#p1", "sc-174fe022e8331d81#p1", "sc-174fe022e8331d81#p5"]} |


[Sanitized full action trace](error_traces/unsupported_claim/test-S5-seed-100-multi_document_comparison-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S5-seed-100-multi_document_comparison-1-a1.jsonl` (private artifact).

### test:S5:seed-150-unanswerable-1 (test)

What was the specific monetary value of the surety bond in Ash Mohammad v. Shiv Raj Singh?

**Primary label:** unsupported_claim; method: ai_judge.

Correct abstention does not ground factual statements about truncation and absence across all other paragraphs. The final answer supplies no paragraph citations; primary failure is unsupported justification. Additional judge concern: both gold points are marked covered although neither the answer nor the reason mentions the second point's surety discussion or cancellation of bail bonds.

**Frozen correctness:** 1.000; **faithfulness:** 0.0.

**Answer:** The corpus evidence does not state the specific monetary value of the surety bond in Ash Mohammad v. Shiv Raj Singh. The available excerpt of the judgment (paragraphs 1–4) describes the appeal, the FIR, and the bail application but is truncated before any bond amount is recorded, and no other paragraph in the corpus supplies that figure.

**Abstention reason:** The judgment text available in the corpus is truncated before the bond amount is stated, and no other source in the corpus provides the specific surety bond value for this case.

**Gold points:** A numerical surety-bond amount for Ash Mohammad v. Shiv Raj Singh cannot be established from the reviewed corpus. / The judgment discusses the concept of surety and ultimately cancels the bail bonds, but those passages do not state their monetary value.

**Gold paragraph IDs:** none

**Gold exposure:** {"abstention_mismatch": false, "encountered_gold": [], "gold_citation_mismatch": false, "incomplete_answer": false, "missing_gold": [], "read_gold": [], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": true}

**Review flag:** possible benchmark/judge inconsistency; original scores preserved.

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Ash Mohammad v. Shiv Raj Singh"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 8, "query": "surety bond amount Ash Mohammad Shiv Raj Singh"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-f241fe1c61c6a4c7#p10", "sc-b0539442700c1e77#p8", "sc-b0539442700c1e77#p3", "sc-cfded1e020ca7f5c#p3"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-f2b88e92cd7261a1", "end_para": 15, "start_para": 1} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-f2b88e92cd7261a1#p1", "sc-f2b88e92cd7261a1#p2", "sc-f2b88e92cd7261a1#p3", "sc-f2b88e92cd7261a1#p4"], "truncated": true} |
| 15 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/unsupported_claim/test-S5-seed-150-unanswerable-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S5-seed-150-unanswerable-1-a1.jsonl` (private artifact).

## wrong_abstention

### test:S3:seed-101-citation_tracing-1 (test)

In Puran Mal v. State of Haryana, which linked case was cited regarding bail cancellation, and what principle did it establish?

**Primary label:** wrong_abstention; method: trace_rule.

Abstained after encountering gold in read results.

**Frozen correctness:** 0.000; **faithfulness:** not applicable.

**Answer:** [empty]

**Abstention reason:** Insufficient evidence to answer the question regarding the linked case cited regarding bail cancellation and the principle established in Puran Mal v. State of Haryana.

**Gold points:** Puran Mal relied on X vs. State of Telangana / Bail should not be cancelled mechanically without supervening circumstances

**Gold paragraph IDs:** sc-7434b6b8089af958#p11, sc-b33182ffc94144f2#p12

**Gold exposure:** {"abstention_mismatch": true, "encountered_gold": ["sc-7434b6b8089af958#p11"], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-b33182ffc94144f2#p12"], "read_gold": ["sc-7434b6b8089af958#p11"], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Puran Mal v. State of Haryana"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | read_document | {"doc_id": "sc-7434b6b8089af958", "end_para": 15, "start_para": 1} |
| 8 | tool_result | read_document | {"visible_ids": ["sc-7434b6b8089af958#p1", "sc-7434b6b8089af958#p2", "sc-7434b6b8089af958#p3", "sc-7434b6b8089af958#p4"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-7434b6b8089af958", "end_para": 15, "start_para": 5} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-7434b6b8089af958#p5", "sc-7434b6b8089af958#p6", "sc-7434b6b8089af958#p7", "sc-7434b6b8089af958#p8"], "truncated": true} |
| 15 | tool_call | read_document | {"doc_id": "sc-7434b6b8089af958", "end_para": 15, "start_para": 9} |
| 16 | tool_result | read_document | {"visible_ids": ["sc-7434b6b8089af958#p9", "sc-7434b6b8089af958#p10", "sc-7434b6b8089af958#p11"], "truncated": true} |
| 19 | tool_call | read_document | {"doc_id": "sc-7434b6b8089af958", "end_para": 15, "start_para": 10} |
| 20 | tool_result | read_document | {"visible_ids": ["sc-7434b6b8089af958#p10", "sc-7434b6b8089af958#p11", "sc-7434b6b8089af958#p12"], "truncated": true} |
| 23 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/wrong_abstention/test-S3-seed-101-citation_tracing-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S3-seed-101-citation_tracing-1-a1.jsonl` (private artifact).

### test:S4:seed-133-unanswerable-1 (test)

Can it be established from the corpus that United India Insurance v. Laxmamma involved a 2025 policy renewal dispute?

**Primary label:** wrong_abstention; method: trace_rule.

Unanswerable item did not set abstain=true.

**Frozen correctness:** 1.000; **faithfulness:** 0.5.

**Answer:** No. The corpus shows United India Insurance Co. Ltd. v. Laxmamma & Ors. (2012) concerned a motor-accident claim arising from an accident on May 11, 2004, and the insurer's plea that the policy dated April 14, 2004 (covering April 16, 2004 to April 15, 2005) was invalid because the premium cheque was dishonoured and the policy was cancelled after the accident [sc-681ee2c2386a7a9f#p2, sc-681ee2c2386a7a9f#p3]. There is no evidence of a 2025 policy renewal dispute.

**Gold points:** The requested 2025 event or legal development cannot be established from this corpus. / The processed judgments date from 2010 to 2024; their silence does not show whether the requested event occurred outside the corpus.

**Gold paragraph IDs:** none

**Gold exposure:** {"abstention_mismatch": true, "encountered_gold": [], "gold_citation_mismatch": true, "incomplete_answer": false, "missing_gold": [], "read_gold": [], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": true}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "United India Insurance v. Laxmamma"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | search_judgments | {"k": 8, "query": "United India Insurance Laxmamma policy renewal"} |
| 8 | tool_result | search_judgments | {"visible_ids": ["sc-ab832761ae2ab00c#p64", "sc-681ee2c2386a7a9f#p2", "sc-aa2da8ddd808522a#p11"], "truncated": true} |
| 11 | tool_call | read_document | {"doc_id": "sc-681ee2c2386a7a9f", "end_para": 5, "start_para": 1} |
| 12 | tool_result | read_document | {"visible_ids": ["sc-681ee2c2386a7a9f#p1", "sc-681ee2c2386a7a9f#p2", "sc-681ee2c2386a7a9f#p3", "sc-681ee2c2386a7a9f#p4"], "truncated": true} |
| 15 | tool_call | finish | {"abstain": false, "citations": ["sc-681ee2c2386a7a9f#p2", "sc-681ee2c2386a7a9f#p3"]} |


[Sanitized full action trace](error_traces/wrong_abstention/test-S4-seed-133-unanswerable-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S4-seed-133-unanswerable-1-a1.jsonl` (private artifact).

### test:S5:seed-090-multi_document_comparison-1 (test)

Compare the requirement for detaining authority awareness in Huidrom Konungjao Singh with the State's custody extension action in Kazmi.

**Primary label:** wrong_abstention; method: trace_rule.

Abstained after encountering gold in read results.

**Frozen correctness:** 0.000; **faithfulness:** not applicable.

**Answer:** [empty]

**Abstention reason:** Available excerpts do not contain the specific legal holdings on the detaining authority's awareness requirement in Huidrom Konungjao Singh or the corresponding legal standard in Kazmi necessary to make the requested comparison.

**Gold points:** Detaining authority must be aware the detenu is in custody and likely to be released on bail. / The State filed a fresh application for further extension of the Appellant's custody.

**Gold paragraph IDs:** sc-f621013e38c318ff#p8, sc-bd06cf6d827ad381#p10

**Gold exposure:** {"abstention_mismatch": true, "encountered_gold": ["sc-bd06cf6d827ad381#p10"], "gold_citation_mismatch": true, "incomplete_answer": true, "missing_gold": ["sc-f621013e38c318ff#p8"], "read_gold": ["sc-bd06cf6d827ad381#p10"], "retrieved_gold": [], "retrieved_not_read": [], "terminal_failure": false, "unfaithful_answer": false}

| Step | Event | Tool | Arguments / visible results |
| --- | --- | --- | --- |
| 3 | tool_call | lookup_case | {"query": "Huidrom Konungjao Singh"} |
| 4 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 7 | tool_call | lookup_case | {"query": "Kazmi"} |
| 8 | tool_result | lookup_case | {"visible_ids": [], "truncated": false} |
| 11 | tool_call | search_judgments | {"k": 8, "query": "Kazmi custody extension detention"} |
| 12 | tool_result | search_judgments | {"visible_ids": ["sc-545fca3f9de48f54#p8", "sc-bd06cf6d827ad381#p12", "sc-55aae045194f8c90#p22"], "truncated": true} |
| 15 | tool_call | read_document | {"doc_id": "sc-bd06cf6d827ad381", "end_para": 14, "start_para": 10} |
| 16 | tool_result | read_document | {"visible_ids": ["sc-bd06cf6d827ad381#p10", "sc-bd06cf6d827ad381#p11", "sc-bd06cf6d827ad381#p12"], "truncated": true} |
| 19 | tool_call | read_document | {"doc_id": "sc-f621013e38c318ff", "end_para": 15, "start_para": 1} |
| 20 | tool_result | read_document | {"visible_ids": [], "truncated": false} |
| 23 | tool_call | read_document | {"doc_id": "sc-f621013e38c318ff", "end_para": 14, "start_para": 1} |
| 24 | tool_result | read_document | {"visible_ids": ["sc-f621013e38c318ff#p1", "sc-f621013e38c318ff#p2", "sc-f621013e38c318ff#p3"], "truncated": true} |
| 27 | validation_error |  | {"error": "Malformed model action: Return a single JSON record with operation and input"} |
| 30 | tool_call | finish | {"abstain": true, "citations": []} |


[Sanitized full action trace](error_traces/wrong_abstention/test-S5-seed-090-multi_document_comparison-1.json). Original local trace: `results/evaluation/live/20261126T171017929623Z/traces/S5-seed-090-multi_document_comparison-1-a1.jsonl` (private artifact).

