# Post-hoc S4 failure examples

Diagnostic labels, not verified causes.

## retrieval_miss

### seed-048-single_document_fact-1

In Vikas Kumar Roorkeewal v. State of Uttarakhand, which agency made the arrests, and what was the exception regarding the Uttarakhand police?

No gold paragraph ID appeared in visible search results or read results.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Vikas Kumar Roorkeewal v. State of Uttarakhand"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Vikas Kumar Roorkeewal State of Uttarakhand arrests agency exception Uttarakhand police",
      "k": 10
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-cad08539bac4accc#p122",
      "sc-fe4b16968b0c01be#p128",
      "sc-1e96912e7a91730c#p20",
      "sc-fe4b16968b0c01be#p78"
    ],
    "truncated": true
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Vikas Kumar Roorkeewal",
      "k": 10
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-b0539442700c1e77#p35",
      "sc-b0539442700c1e77#p17",
      "sc-dccec73ff117766f#p50",
      "sc-b0539442700c1e77#p23"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "",
      "citations": [],
      "abstain": true,
      "abstain_reason": "The case 'Vikas Kumar Roorkeewal v. State of Uttarakhand' is not present in the corpus, and no evidence regarding the arresting agency or the exception for Uttarakhand police was found."
    }
  }
]
```

### seed-056-single_document_fact-1

In Achpal v. State of Rajasthan, what is the ideal time for completing investigation under Section 167 and the consequence of expiry of the detention period?

No gold paragraph ID appeared in visible search results or read results.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Achpal v. State of Rajasthan"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Achpal State Rajasthan Section 167 investigation detention period expiry",
      "k": 10
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-2383746205b6cb44#p19",
      "sc-54bf27fa39eb50c2#p32",
      "sc-1521e21ca6774874#p25"
    ],
    "truncated": true
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Achpal Alias Ramswaroop State of Rajasthan 2019 14 SCC 599",
      "k": 10
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-54bf27fa39eb50c2#p32",
      "sc-2383746205b6cb44#p19",
      "sc-28bc74008c534d8b#p22"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-2383746205b6cb44",
      "start_para": 19,
      "end_para": 21
    }
  },
  {
    "sequence": 16,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-2383746205b6cb44#p19"
    ],
    "truncated": true
  },
  {
    "sequence": 19,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "The corpus does not contain the full text of Achpal Alias Ramswaroop and Another v. State of Rajasthan (2019) 14 SCC 599. The available excerpts only state that the Code does not empower any court to extend the period within which investigation must be completed under Section 167 Cr.P.C. [sc-2383746205b6cb44#p19]. The specific ideal time for completing investigation and the precise consequence of expiry of the detention period are not established in the evidence reviewed.",
      "citations": [
        "sc-2383746205b6cb44#p19"
      ],
      "abstain": false,
      "abstain_reason": null
    }
  }
]
```

### seed-060-single_document_fact-1

In Rani v. National Insurance, what was the evidentiary basis for the Tribunal's assessment of Anand's notional income at Rs.3,000 per month?

No gold paragraph ID appeared in visible search results or read results.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Rani v. National Insurance"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Anand notional income Rs.3,000 per month Tribunal assessment",
      "k": 8
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-20e9c85603a6f545#p9",
      "sc-8cc8a27830da65a8#p4",
      "sc-910663bc9ffc7869#p3"
    ],
    "truncated": true
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Rani National Insurance Anand notional income 3000",
      "k": 8
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-05782bf66158121c#p13",
      "sc-832069d744dc212c#p6",
      "sc-aa2da8ddd808522a#p10",
      "sc-916e043d03c582cc#p13"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "",
      "citations": [],
      "abstain": true,
      "abstain_reason": "The corpus search did not return any paragraph from Rani v. National Insurance (sc-04d278103c69d4f6) discussing Anand's notional income of Rs.3,000 per month or the Tribunal's evidentiary basis for that assessment. The available snippets relate to other cases and do not establish the specific factual or evidentiary basis sought."
    }
  }
]
```

## reading_miss

### seed-086-multi_document_comparison-1

Contrast the basis for selecting the compensation multiplier in Kishan Gopal v. Lala with the principle stated in Amrit Bhanu Shali v. National Insurance Co. Ltd.

At least one visible gold search result was never exposed by read_document. Search snippets may still contain evidence; this is a diagnostic rule.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Kishan Gopal v. Lala"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Amrit Bhanu Shali v. National Insurance Co. Ltd."
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "compensation multiplier basis selection future prospects age",
      "k": 8
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-56c8d98ac66c6aae#p23",
      "sc-df41d7d250e32da6#p22",
      "sc-d8fa77025211d304#p18",
      "sc-678a9e239171e10d#p13"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-4ccb74461ba6aa12",
      "start_para": 1,
      "end_para": 3
    }
  },
  {
    "sequence": 16,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-4ccb74461ba6aa12#p1",
      "sc-4ccb74461ba6aa12#p2"
    ],
    "truncated": true
  },
  {
    "sequence": 19,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "In Amrit Bhanu Shali v. National Insurance Co. Ltd., the Supreme Court held that the selection of the compensation multiplier is based on the age of the deceased and not on the age of the dependents, as the ages of dependents may differ and have no nexus with the computation of compensation [sc-56c8d98ac66c6aae#p23]. In Kishan Gopal v. Lala, the deceased Tikaram died at the age of 10 years in a road accident, and the claimants (his parents) sought compensation under the Motor Vehicles Act, 1988 [sc-4ccb74461ba6aa12#p2]. The contrast lies in the basis for multiplier selection: Amrit Bhanu Shali establishes that the multiplier is determined by the deceased's age, whereas Kishan Gopal involves a very young deceased (age 10), which would typically warrant a higher multiplier to account for future prospects, but the specific multiplier applied in Kishan Gopal is not detailed in the available excerpts. The principle from Amrit Bhanu Shali clarifies that dependent age is irrelevant to multiplier selection, focusing instead on the deceased's age as the determining factor.",
      "citations": [
        "sc-56c8d98ac66c6aae#p23",
        "sc-4ccb74461ba6aa12#p2"
      ],
      "abstain": false,
      "abstain_reason": null
    }
  }
]
```

## reasoning_error

### seed-046-single_document_fact-1

In Abdul Nasar Adam Ismail, on what dates did the jail receive and the detaining authority receive the representation, and what consequence followed the unexplained delay?

The answer correctly identifies the dates and the illegality of detention but omits the specific consequence directed by the Court: 'directed release unless the detenu was required in another case.' The judge marked the second gold point as false (point_decisions: [true, false]), indicating the answer failed to capture the full consequence (release order) despite the evidence being available in the retrieved context (p30/p33). This is an omission of a key factual component of the court's holding.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Abdul Nasar Adam Ismail"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "jail received representation detaining authority unexplained delay Abdul Nasar",
      "k": 8
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-5cf32e5d9afa35d9#p29",
      "sc-5cf32e5d9afa35d9#p4",
      "sc-5cf32e5d9afa35d9#p30"
    ],
    "truncated": true
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-5cf32e5d9afa35d9",
      "start_para": 29,
      "end_para": 31
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-5cf32e5d9afa35d9#p29",
      "sc-5cf32e5d9afa35d9#p30",
      "sc-5cf32e5d9afa35d9#p31"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "In Abdul Nasar Adam Ismail v. State of Maharashtra, the jail (Superintendent of Jail, Nashik Road Central Prison) received the detenu's representation on 23/6/2012, while the detaining authority received it on 6/7/2012 [sc-5cf32e5d9afa35d9#p29]. The Court held the unexplained time lag between those dates\u2014despite only 23/6/2012 and 1/7/2012 being public holidays\u2014was not explained by any affidavit from the Superintendent [sc-5cf32e5d9afa35d9#p29]. Relying on Mikoi Devi and Aslam Ahmed Zahire Ahmed Shaik, the Court held that such unexplained delay in forwarding the representation rendered the continued detention of the detenu illegal [sc-5cf32e5d9afa35d9#p30].",
      "citations": [
        "sc-5cf32e5d9afa35d9#p29",
        "sc-5cf32e5d9afa35d9#p30"
      ],
      "abstain": false,
      "abstain_reason": null
    }
  }
]
```

### seed-071-multi_document_comparison-1

Compare the bail approach in Rakesh Singh and Satender Kumar Antil regarding conditions and the status of appeals.

The answer failed to address the second gold point regarding 'Satender Kumar Antil: Appeal/revision is a facet of trial for bail.' Instead, it focused on the categorization of offences (Types A-D), which, while factually supported by the cited evidence, does not satisfy the specific requirement of the gold point concerning the status of appeals. The judge decision marked the second point as false, and the answer's omission of the specific legal principle regarding appeals constitutes a reasoning error in addressing the prompt's comparison of 'status of appeals'.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Rakesh Singh"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Satender Kumar Antil"
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "bail conditions appeal pending Rakesh Singh",
      "k": 8
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-577860853ffce467#p17",
      "sc-9356f98e8ef069fb#p5",
      "sc-80f9abee5b8f35f4#p44"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-4c6138356af0f739",
      "start_para": 1,
      "end_para": 3
    }
  },
  {
    "sequence": 16,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-4c6138356af0f739#p1",
      "sc-4c6138356af0f739#p2",
      "sc-4c6138356af0f739#p3"
    ],
    "truncated": false
  },
  {
    "sequence": 19,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-6b6b65d761bc2c9c",
      "start_para": 1,
      "end_para": 3
    }
  },
  {
    "sequence": 20,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-6b6b65d761bc2c9c#p1"
    ],
    "truncated": true
  },
  {
    "sequence": 23,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-4c6138356af0f739",
      "start_para": 68,
      "end_para": 72
    }
  },
  {
    "sequence": 24,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-4c6138356af0f739#p68"
    ],
    "truncated": true
  },
  {
    "sequence": 27,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-4c6138356af0f739",
      "start_para": 70,
      "end_para": 72
    }
  },
  {
    "sequence": 28,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-4c6138356af0f739#p70",
      "sc-4c6138356af0f739#p71"
    ],
    "truncated": true
  },
  {
    "sequence": 31,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "In Rakesh Singh, the Supreme Court declined to interfere with the High Court's order granting bail to a respondent accused under the NDPS Act, noting the bail was granted with specific conditions [sc-4c6138356af0f739#p70]. The Court emphasized that its observations were only of a prima facie nature and would not bear on the final view of the Trial Court after trial [sc-4c6138356af0f739#p71]. In Satender Kumar Antil, the Court laid down comprehensive guidelines for granting bail, categorizing offences into types (A, B, C, D) based on punishment severity and the nature of the Act, to provide a structured framework for bail decisions without fettering judicial discretion [sc-6b6b65d761bc2c9c#p1]. While Rakesh Singh applied bail conditions in a specific NDPS case, Satender Kumar Antil established a broader, systematic approach to bail conditions across different offence categories.",
      "citations": [
        "sc-4c6138356af0f739#p70",
        "sc-4c6138356af0f739#p71",
        "sc-6b6b65d761bc2c9c#p1"
      ],
      "abstain": false,
      "abstain_reason": null
    }
  }
]
```

### seed-081-multi_document_comparison-1

Contrast the High Court reasoning recounted in Ethiraj with the bail-related submission recorded in Kumar Singh.

The answer failed to capture the second gold point regarding the specific bail-related submission in Kumar Singh (counsel seeking dismissal because other accused were on bail). Instead, it described the High Court's interim order making adverse remarks and directing CBI investigation, which is not the specific submission requested. The judge marked the second point as false, indicating the answer missed the required contrast element.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Ethiraj"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Kumar Singh"
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "High Court reasoning Ethiraj",
      "k": 8
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-a9daed48ee323aed#p6",
      "sc-08173d1069bb9a98#p6",
      "sc-825e6a1334944d43#p16",
      "sc-a379227d6076bf27#p26"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-a9daed48ee323aed",
      "start_para": 5,
      "end_para": 8
    }
  },
  {
    "sequence": 16,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-a9daed48ee323aed#p5",
      "sc-a9daed48ee323aed#p6",
      "sc-a9daed48ee323aed#p7",
      "sc-a9daed48ee323aed#p8"
    ],
    "truncated": true
  },
  {
    "sequence": 19,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-1a3c7fed0f4e27c7",
      "start_para": 1,
      "end_para": 3
    }
  },
  {
    "sequence": 20,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-1a3c7fed0f4e27c7#p1",
      "sc-1a3c7fed0f4e27c7#p2",
      "sc-1a3c7fed0f4e27c7#p3"
    ],
    "truncated": false
  },
  {
    "sequence": 23,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "In Ethiraj, the High Court reasoned that because the petitioner was on bail when the remission notifications were issued, his case for remission could not be considered [sc-a9daed48ee323aed#p5]. The Supreme Court rejected this reasoning [sc-a9daed48ee323aed#p6]. In Kumar Singh, the High Court's interim order made adverse remarks against the appellants and directed the CBI to investigate the past records of one appellant [sc-1a3c7fed0f4e27c7#p2]. The contrast is that Ethiraj involved a High Court denial of remission based on bail status, while Kumar Singh involved a High Court order making adverse remarks and directing investigation in a bail-related matter.",
      "citations": [
        "sc-a9daed48ee323aed#p5",
        "sc-a9daed48ee323aed#p6",
        "sc-1a3c7fed0f4e27c7#p2"
      ],
      "abstain": false,
      "abstain_reason": null
    }
  }
]
```

## citation_error

### seed-105-citation_tracing-1

In the appellant's submissions in Sarabjeet Singh Mokha, which 2010 decision was cited on delay in forwarding a detenu's representation, and what delay issue was raised in that case?

All gold points covered, but the judge found unsupported claims and the citation list differs from gold. Alternate evidence remains a caveat.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Sarabjeet Singh Mokha"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "delay forwarding representation detenu Sarabjeet Singh Mokha",
      "k": 10
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-678191f0ef6814b2#p21",
      "sc-545fca3f9de48f54#p57",
      "sc-678191f0ef6814b2#p22"
    ],
    "truncated": true
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-545fca3f9de48f54",
      "start_para": 55,
      "end_para": 58
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-545fca3f9de48f54#p55",
      "sc-545fca3f9de48f54#p56",
      "sc-545fca3f9de48f54#p57"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "In Sarabjeet Singh Mokha, the appellant\u2019s submissions cited the 2010 decision Smt. Pebam Ningol Miko Devi v. State of Manipur & Ors. [sc-678191f0ef6814b2#p21]. That case raised the issue of unexplained delay by the State Government in forwarding the detenu\u2019s representation under the National Security Act to the Central Government, which resulted in the representation not being considered for over two months [sc-678191f0ef6814b2#p21].",
      "citations": [
        "sc-678191f0ef6814b2#p21"
      ],
      "abstain": false,
      "abstain_reason": null
    }
  }
]
```

## unsupported_claim

### seed-150-unanswerable-1

What was the specific monetary value of the surety bond in Ash Mohammad v. Shiv Raj Singh?

The answer asserts specific details about the corpus content (e.g., 'paragraphs 1–4', 'truncated before any bond amount is recorded') that are not supported by the provided evidence, which is empty. While the final conclusion of non-existence aligns with the gold points, the specific factual claims regarding the structure and truncation of the text are unsupported by the cited evidence.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Ash Mohammad v. Shiv Raj Singh"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "surety bond amount Ash Mohammad Shiv Raj Singh",
      "k": 8
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-f241fe1c61c6a4c7#p10",
      "sc-b0539442700c1e77#p8",
      "sc-b0539442700c1e77#p3",
      "sc-cfded1e020ca7f5c#p3"
    ],
    "truncated": true
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-f2b88e92cd7261a1",
      "start_para": 1,
      "end_para": 15
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-f2b88e92cd7261a1#p1",
      "sc-f2b88e92cd7261a1#p2",
      "sc-f2b88e92cd7261a1#p3",
      "sc-f2b88e92cd7261a1#p4"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "The corpus evidence does not state the specific monetary value of the surety bond in Ash Mohammad v. Shiv Raj Singh. The available excerpt of the judgment (paragraphs 1\u20134) describes the facts and the bail application but is truncated before any bond amount is recorded, and no other paragraph in the corpus supplies that figure.",
      "citations": [],
      "abstain": true,
      "abstain_reason": "The judgment text available in the corpus is truncated before the bond amount is stated, and no other source in the corpus provides the specific surety bond value for this case."
    }
  }
]
```

## wrong_abstention

### seed-133-unanswerable-1

Can it be established from the corpus that United India Insurance v. Laxmamma involved a 2025 policy renewal dispute?

Unanswerable item did not set abstain=true.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "United India Insurance v. Laxmamma"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "United India Insurance Laxmamma policy renewal",
      "k": 8
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-ab832761ae2ab00c#p64",
      "sc-681ee2c2386a7a9f#p2",
      "sc-aa2da8ddd808522a#p11"
    ],
    "truncated": true
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-681ee2c2386a7a9f",
      "start_para": 1,
      "end_para": 5
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-681ee2c2386a7a9f#p1",
      "sc-681ee2c2386a7a9f#p2",
      "sc-681ee2c2386a7a9f#p3",
      "sc-681ee2c2386a7a9f#p4"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "No. The corpus shows United India Insurance Co. Ltd. v. Laxmamma & Ors. (2012) concerned a motor-accident claim arising from an accident on May 11, 2004, and the insurer's plea that the policy dated April 14, 2004 (covering April 16, 2004 to April 15, 2005) was invalid because the premium cheque was dishonoured and the policy was cancelled after the accident [sc-681ee2c2386a7a9f#p2, sc-681ee2c2386a7a9f#p3]. There is no evidence of a 2025 policy renewal dispute.",
      "citations": [
        "sc-681ee2c2386a7a9f#p2",
        "sc-681ee2c2386a7a9f#p3"
      ],
      "abstain": false,
      "abstain_reason": null
    }
  }
]
```

## budget_exhausted

### seed-058-single_document_fact-1

In Nikesh Tarachand Shah v. Union of India, what is the stated object of bail and what is it not to be used for?

Terminal generation status is budget_exhausted.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Nikesh Tarachand Shah v. Union of India"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "object of bail not to be used as a weapon in the hands of the accused",
      "k": 8
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-5335267df7bd1c02#p17",
      "sc-818cdfc22034a18b#p23",
      "sc-f17dbc368850d39e#p20",
      "sc-fe4b16968b0c01be#p75"
    ],
    "truncated": true
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Nikesh Tarachand Shah object of bail not to be used as a weapon in the hands of the accused",
      "k": 8
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-f328ad10f2330373#p28",
      "sc-f328ad10f2330373#p12",
      "sc-f328ad10f2330373#p9"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-73683967f2bf0e26",
      "start_para": 1,
      "end_para": 3
    }
  },
  {
    "sequence": 16,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-73683967f2bf0e26#p1",
      "sc-73683967f2bf0e26#p2",
      "sc-73683967f2bf0e26#p3"
    ],
    "truncated": true
  },
  {
    "sequence": 19,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Nikesh Tarachand Shah object of bail is to secure the presence of the accused not to be used as a weapon",
      "k": 5
    }
  },
  {
    "sequence": 20,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-f328ad10f2330373#p28",
      "sc-00ede6f1b0ab7963#p14"
    ],
    "truncated": true
  },
  {
    "sequence": 23,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-73683967f2bf0e26",
      "start_para": 10,
      "end_para": 12
    }
  },
  {
    "sequence": 24,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-73683967f2bf0e26#p10"
    ],
    "truncated": true
  },
  {
    "sequence": 27,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-73683967f2bf0e26",
      "start_para": 11,
      "end_para": 13
    }
  },
  {
    "sequence": 28,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-73683967f2bf0e26#p11"
    ],
    "truncated": true
  },
  {
    "sequence": 31,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-73683967f2bf0e26",
      "start_para": 12,
      "end_para": 14
    }
  },
  {
    "sequence": 32,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [],
    "truncated": true
  },
  {
    "sequence": 33,
    "kind": "budget",
    "details": {
      "reason": "Token/context budget exhausted before another model request",
      "forced_finish": true
    }
  },
  {
    "sequence": 34,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "The episode ended without sufficient validated corpus evidence.",
      "citations": [],
      "abstain": true,
      "abstain_reason": "Token/context budget exhausted before another model request"
    }
  }
]
```

### seed-064-single_document_fact-1

In Ranjit Singh v. State of M.P., what custody direction and opportunity to seek regular bail followed the setting aside of the bail order?

Terminal generation status is budget_exhausted.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Ranjit Singh v. State of M.P."
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Ranjit Singh State of M.P. custody direction regular bail setting aside bail order",
      "k": 8
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-0a48d9bb5c5602a4#p9",
      "sc-f4156977a24c2cc9#p44",
      "sc-114f99ad3b3cb5df#p15",
      "sc-577860853ffce467#p17"
    ],
    "truncated": true
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-316082022e824dc5",
      "start_para": 1,
      "end_para": 15
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-316082022e824dc5#p1",
      "sc-316082022e824dc5#p2",
      "sc-316082022e824dc5#p3"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-316082022e824dc5",
      "start_para": 10,
      "end_para": 15
    }
  },
  {
    "sequence": 16,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-316082022e824dc5#p10",
      "sc-316082022e824dc5#p11"
    ],
    "truncated": true
  },
  {
    "sequence": 19,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-316082022e824dc5",
      "start_para": 12,
      "end_para": 15
    }
  },
  {
    "sequence": 20,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-316082022e824dc5#p12"
    ],
    "truncated": true
  },
  {
    "sequence": 23,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-316082022e824dc5",
      "start_para": 13,
      "end_para": 15
    }
  },
  {
    "sequence": 24,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-316082022e824dc5#p13"
    ],
    "truncated": true
  },
  {
    "sequence": 27,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-316082022e824dc5",
      "start_para": 14,
      "end_para": 15
    }
  },
  {
    "sequence": 28,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [],
    "truncated": true
  },
  {
    "sequence": 31,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-316082022e824dc5",
      "start_para": 15,
      "end_para": 15
    }
  },
  {
    "sequence": 32,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [],
    "truncated": true
  },
  {
    "sequence": 33,
    "kind": "budget",
    "details": {
      "reason": "Token/context budget exhausted before another model request",
      "forced_finish": true
    }
  },
  {
    "sequence": 34,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "The episode ended without sufficient validated corpus evidence.",
      "citations": [],
      "abstain": true,
      "abstain_reason": "Token/context budget exhausted before another model request"
    }
  }
]
```

### seed-112-citation_tracing-1

In Sidram, which linked case was relied on for the multiplier, and what specific factor determined the multiplier of 18?

Terminal generation status is budget_exhausted.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Sidram"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Sidram multiplier 18 linked case",
      "k": 10
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-d8fa77025211d304#p19",
      "sc-56c8d98ac66c6aae#p24",
      "sc-2e713c7ae080b151#p11"
    ],
    "truncated": true
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Sidram multiplier 18 Sarla Verma age",
      "k": 10
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-c36155e62188af0c#p5",
      "sc-7c22b49158bf997c#p23",
      "sc-a387b640e594e0c4#p31"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-9ebc230f5b01d1d1",
      "start_para": 1,
      "end_para": 15
    }
  },
  {
    "sequence": 16,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-9ebc230f5b01d1d1#p1",
      "sc-9ebc230f5b01d1d1#p2",
      "sc-9ebc230f5b01d1d1#p3"
    ],
    "truncated": true
  },
  {
    "sequence": 19,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-9ebc230f5b01d1d1",
      "start_para": 16,
      "end_para": 30
    }
  },
  {
    "sequence": 20,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-9ebc230f5b01d1d1#p16",
      "sc-9ebc230f5b01d1d1#p17",
      "sc-9ebc230f5b01d1d1#p18"
    ],
    "truncated": true
  },
  {
    "sequence": 23,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-9ebc230f5b01d1d1",
      "start_para": 20,
      "end_para": 30
    }
  },
  {
    "sequence": 24,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-9ebc230f5b01d1d1#p20"
    ],
    "truncated": true
  },
  {
    "sequence": 27,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-9ebc230f5b01d1d1",
      "start_para": 22,
      "end_para": 30
    }
  },
  {
    "sequence": 28,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [],
    "truncated": true
  },
  {
    "sequence": 31,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-9ebc230f5b01d1d1",
      "start_para": 22,
      "end_para": 28
    }
  },
  {
    "sequence": 32,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [],
    "truncated": true
  },
  {
    "sequence": 33,
    "kind": "budget",
    "details": {
      "reason": "Token/context budget exhausted before another model request",
      "forced_finish": true
    }
  },
  {
    "sequence": 34,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "The episode ended without sufficient validated corpus evidence.",
      "citations": [],
      "abstain": true,
      "abstain_reason": "Token/context budget exhausted before another model request"
    }
  }
]
```

## tool_error

### seed-075-multi_document_comparison-1

Compare the timing of statutory bail in Bikramjit Singh with the release conditions for default bail in Ravindran.

Terminal execution/validation error prevented completion.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Bikramjit Singh"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Ravindran"
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Bikramjit Singh statutory bail Section 437 CrPC timing",
      "k": 8
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-26d983744fb146b3#p14",
      "sc-f4b4663456896385#p26",
      "sc-35589b8bff374b00#p8"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-80f9abee5b8f35f4",
      "start_para": 1,
      "end_para": 3
    }
  },
  {
    "sequence": 16,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-80f9abee5b8f35f4#p1",
      "sc-80f9abee5b8f35f4#p2"
    ],
    "truncated": true
  },
  {
    "sequence": 19,
    "kind": "validation_error",
    "details": {
      "error": "Malformed model action: Return a single JSON record with operation and input"
    }
  },
  {
    "sequence": 22,
    "kind": "validation_error",
    "details": {
      "error": "Malformed model action: Return a single JSON record with operation and input"
    }
  },
  {
    "sequence": 23,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "The episode ended without sufficient validated corpus evidence.",
      "citations": [],
      "abstain": true,
      "abstain_reason": "Tool/finish validation failed after the allowed feedback"
    }
  }
]
```

### seed-089-multi_document_comparison-1

In Satpal Singh and Nabila, how do the rules for anticipatory bail termination and parole detention counting differ?

Terminal execution/validation error prevented completion.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Satpal Singh"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Nabila"
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "termination of anticipatory bail conditions",
      "k": 8
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-cad08539bac4accc#p104",
      "sc-7d8450eb8386c76e#p49",
      "sc-ce1dfcdb02ee9c84#p20"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-f241fe1c61c6a4c7",
      "start_para": 1,
      "end_para": 3
    }
  },
  {
    "sequence": 16,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-f241fe1c61c6a4c7#p1",
      "sc-f241fe1c61c6a4c7#p2",
      "sc-f241fe1c61c6a4c7#p3"
    ],
    "truncated": true
  },
  {
    "sequence": 19,
    "kind": "validation_error",
    "details": {
      "error": "Malformed model action: Return a single JSON record with operation and input"
    }
  },
  {
    "sequence": 22,
    "kind": "validation_error",
    "details": {
      "error": "Malformed model action: Return a single JSON record with operation and input"
    }
  },
  {
    "sequence": 23,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "The episode ended without sufficient validated corpus evidence.",
      "citations": [],
      "abstain": true,
      "abstain_reason": "Tool/finish validation failed after the allowed feedback"
    }
  }
]
```

### seed-091-multi_document_comparison-1

What did counsel submit about the expiry of temporary bail in Lokhandwala, and what bail principle did counsel invoke in Mahesh?

Terminal execution/validation error prevented completion.

```json
[
  {
    "sequence": 3,
    "kind": "tool_call",
    "name": "lookup_case",
    "arguments": {
      "query": "Lokhandwala"
    }
  },
  {
    "sequence": 4,
    "kind": "tool_result",
    "name": "lookup_case",
    "visible_para_ids": [],
    "truncated": false
  },
  {
    "sequence": 7,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Lokhandwala temporary bail expiry counsel submission",
      "k": 8
    }
  },
  {
    "sequence": 8,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-032773d8a88c6348#p24",
      "sc-032773d8a88c6348#p8",
      "sc-16dafed4f61e8270#p31"
    ],
    "truncated": true
  },
  {
    "sequence": 11,
    "kind": "tool_call",
    "name": "search_judgments",
    "arguments": {
      "query": "Lokhandwala temporary bail expiry counsel submission",
      "k": 8,
      "year_from": 2020,
      "year_to": 2024
    }
  },
  {
    "sequence": 12,
    "kind": "tool_result",
    "name": "search_judgments",
    "visible_para_ids": [
      "sc-032773d8a88c6348#p24",
      "sc-032773d8a88c6348#p8",
      "sc-6d196c092866de9d#p8"
    ],
    "truncated": true
  },
  {
    "sequence": 15,
    "kind": "tool_call",
    "name": "read_document",
    "arguments": {
      "doc_id": "sc-032773d8a88c6348",
      "start_para": 24,
      "end_para": 26
    }
  },
  {
    "sequence": 16,
    "kind": "tool_result",
    "name": "read_document",
    "visible_para_ids": [
      "sc-032773d8a88c6348#p24"
    ],
    "truncated": true
  },
  {
    "sequence": 19,
    "kind": "tool_call",
    "name": "finish",
    "arguments": {
      "answer": "The episode ended without sufficient validated corpus evidence.",
      "citations": [],
      "abstain": true,
      "abstain_reason": "Model backend failed; see trace"
    }
  }
]
```

