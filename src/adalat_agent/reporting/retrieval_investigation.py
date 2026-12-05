"""Generate the dev investigation from saved rankings, answers and judge decisions."""

import json
import shutil

from adalat_agent.artifacts import historical_name
from adalat_agent.data.io import sha256_file, write_json
from adalat_agent.eval.ledger import ledger_state, read_jsonl
from adalat_agent.eval.metrics import aggregate, citation_overlap, interval
from adalat_agent.retrieval.dev_evaluation import (
    DEV_DIRECTORY,
    dev_items,
    predictions,
    retryable_quota_failure,
)
from adalat_agent.retrieval.investigation import DIRECTORY, jaccard
from adalat_agent.retrieval.study import query_metrics, select_top_two, summarize

REPORT = "results/v1_1/retrieval_investigation.md"
METRICS = "results/v1_1/retrieval_investigation.json"


def paired_metric(a, b, items, metric):
    eligible = [
        q
        for q in sorted(items)
        if (metric == "answer_correctness" or items[q].answerable)
        and a[q][metric] is not None
        and b[q][metric] is not None
    ]
    return interval([a[q][metric] - b[q][metric] for q in eligible])


def development_metrics(root, selected):
    directory = root / DEV_DIRECTORY
    status_path = directory / "judge_status.json"
    if not status_path.exists() or json.loads(status_path.read_text())["status"] != "complete":
        generated = len(read_jsonl(directory / "predictions.jsonl"))
        scored = len(read_jsonl(directory / "scores.jsonl"))
        return {
            "status": "in progress" if generated else "not run",
            "generated_episodes": generated,
            "scored_answers": scored,
        }
    items = {q.id: q for q in dev_items(root)}
    predicted = {(n, p.system_id, p.task_id): p for n, p in predictions(root)}
    scored = {
        (r["configuration"], r["system_id"], r["task_id"]): r
        for r in read_jsonl(directory / "scores.jsonl")
    }
    expected = {(n, s, q) for n in selected for s in ("S2", "S4") for q in items}
    if set(predicted) != expected or set(scored) != expected:
        raise ValueError("Complete paired development answers and scores are required")
    rows, visibility = [], []
    history = {}
    queued_seconds = {}
    for record in read_jsonl(directory / "predictions.jsonl"):
        p = record["prediction"]
        key = (record["configuration"], p["system_id"], p["task_id"])
        history.setdefault(key, []).append(p)
        queued_seconds[key] = queued_seconds.get(key, 0) + sum(
            event.get("seconds", 0)
            for trace in read_jsonl(root / p["trace_path"])
            if trace["kind"] == "model_response"
            for event in trace["data"].get("transport_events", [])
            if event.get("event") == "external_quota_wait"
        )
    cost_snapshot = root / "results/v1_1/retrieval_cost_ledger.jsonl"
    requests = {}
    for event in read_jsonl(
        cost_snapshot if cost_snapshot.exists() else root / "results/v1_1/cost_ledger.jsonl"
    ):
        identifier = event["reservation_id"]
        if event["event"] == "reserve":
            requests[identifier] = {**event, "outcome": "pending", "actual": 0}
        else:
            requests[identifier].update(outcome=event["event"], actual=event.get("actual", 0))
    for key, p in predicted.items():
        name, system, task = key
        q, score = items[task], scored[key]
        charges = [
            r
            for r in requests.values()
            if r.get("context", {}).get("purpose") == "dev_generation"
            and r["context"].get("execution") == str(DEV_DIRECTORY)
            and r["context"].get("configuration") == name
            and r["context"].get("system_id") == system
            and r["context"].get("task_id") == task
        ]
        overlap = citation_overlap(p.final.citations, q.gold_support)
        doc = citation_overlap(
            [x.split("#p")[0] for x in p.final.citations],
            [x.split("#p")[0] for x in q.gold_support],
        )
        rows.append(
            {
                "configuration": name,
                "system": system,
                "task_id": task,
                "answerable": q.answerable,
                "answer_correctness": score["correctness"],
                "answer_correctness_answerable": score["correctness"],
                "faithfulness": score["faithfulness"],
                "factual_claims": len(score["factual_support"]),
                "citation_precision": overlap["precision"],
                "citation_recall": overlap["recall"],
                "document_citation_precision": doc["precision"],
                "document_citation_recall": doc["recall"],
                "abstain": p.final.abstain,
                "mean_steps": p.model_calls,
                "tool_calls": p.tool_calls,
                "valid_tool_calls": p.valid_tool_calls,
                "repeated_calls": p.repeated_tool_calls,
                "budget_exhausted_rate": int(p.status == "budget_exhausted"),
                "cost_usd_per_task": sum(r["actual"] for r in charges if r["outcome"] == "settle"),
                "uncertain_cost_usd": sum(
                    r["amount"] for r in charges if r["outcome"] in ("uncertain", "pending")
                ),
                "status": p.status,
                "nominal_latest_trajectory_usd": p.nominal_cost_usd,
                "tokens_in_per_task": p.input_tokens,
                "tokens_out_per_task": p.output_tokens,
                "cache_hits": p.cache_hits,
                "active_seconds": max(
                    0, sum(r["latency_seconds"] for r in history[key]) - queued_seconds[key]
                ),
                "external_quota_queue_seconds": queued_seconds[key],
                "attempts": len(history[key]),
            }
        )
        if q.answerable and p.final.abstain:
            gold = set(q.gold_support)
            visibility.append(
                {
                    "configuration": name,
                    "system": system,
                    "task_id": task,
                    "gold_retrieved": bool(gold & set(p.retrieved_para_ids)),
                    "gold_read": bool(gold & set(p.read_para_ids)),
                    "gold_exposed": bool(gold & set(p.exposed_para_ids)),
                }
            )
    aggregates = {
        name: {
            s: aggregate([r for r in rows if r["configuration"] == name and r["system"] == s])
            for s in ("S2", "S4")
        }
        for name in selected
    }
    for name, systems in aggregates.items():
        for system, r in systems.items():
            sample = [q for q in rows if q["configuration"] == name and q["system"] == system]
            r["nominal_usd_per_task"] = interval(
                [q["nominal_latest_trajectory_usd"] for q in sample]
            )
            r["cache_hits_total"] = sum(q["cache_hits"] for q in sample)
    paired = {}
    for system in ("S2", "S4"):
        samples = {
            name: {
                r["task_id"]: r
                for r in rows
                if r["configuration"] == name and r["system"] == system
            }
            for name in selected
        }
        a, b = [samples[name] for name in selected]
        paired[system] = {
            metric: paired_metric(a, b, items, metric)
            for metric in (
                "answer_correctness",
                "answer_correctness_answerable",
                "citation_precision",
                "citation_recall",
            )
        }
    # Development recommendation only; Phase C still requires owner approval and pre-registration.
    recommended = sorted(
        selected,
        key=lambda n: (
            -sum(
                aggregates[n][s]["answer_correctness_answerable"]["estimate"] for s in ("S2", "S4")
            ),
            selected.index(n),
        ),
    )[0]
    return {
        "status": "complete",
        "systems": aggregates,
        "paired_first_minus_second": paired,
        "false_abstention_visibility": visibility,
        "recommended_configuration": recommended,
        "recommendation_rule": "Mean S2/S4 answerable correctness, then retrieval shortlist order",
        "rows": rows,
        "quota_blocked_attempts": sum(
            retryable_quota_failure(root, r) for values in history.values() for r in values
        ),
    }


def derive(root):
    directory = root / DIRECTORY
    comparison = json.loads((directory / "retrieval_comparison.json").read_text())
    queries = read_jsonl(directory / "queries.jsonl")
    policy = json.loads((directory / "policy.json").read_text())
    screened = json.loads((directory / "screened_status.json").read_text())
    frozen = json.loads((directory / "queries_manifest.json").read_text())
    if sha256_file(directory / "queries.jsonl") != frozen["sha256"]:
        raise ValueError("Frozen retrieval-development questions changed")
    plan = {r["id"]: r for r in read_jsonl(directory / "candidate_plan.jsonl")}
    for q in queries:
        if q["cohort"] not in ("dev", "synthetic"):
            raise ValueError("No held-out questions permitted")
        if q["cohort"] == "synthetic":
            source = plan[q["id"]]
            if source["doc_id"] in policy["blocked_document_ids"]:
                raise ValueError("Held-out gold document entered synthetic sample")
            if (
                q["evidence_quote"] not in source["text"]
                or jaccard(q["question"], source["text"]) > policy["jaccard_threshold"]
            ):
                raise ValueError("Synthetic screening did not reproduce")
    queries += [
        {"id": q["id"], "cohort": "lexical_lookup", "gold_support": [q["gold_para_id"]]}
        for q in read_jsonl(root / "results/retrieval_sanity/queries.jsonl")
    ]
    gold = {(q["cohort"], q["id"]): q["gold_support"] for q in queries}
    rows = read_jsonl(directory / "retrieval_comparison.jsonl")
    names = set(comparison["cohorts"]["dev"])
    expected = {(cohort, identifier, name) for cohort, identifier in gold for name in names}
    if (
        len(rows) != len(expected)
        or {(r["cohort"], r["id"], r["configuration"]) for r in rows} != expected
    ):
        raise ValueError("Every query/configuration pair must have exactly one saved ranking")
    for r in rows:
        if query_metrics(r["para_ids"], gold[r["cohort"], r["id"]]) != r["metrics"]:
            raise ValueError("Retrieval query metrics did not reproduce")
    cohorts = summarize(rows)
    if cohorts != comparison["cohorts"]:
        raise ValueError("Retrieval bootstrap summaries did not reproduce")
    selected = select_top_two(comparison)
    recall_by_name = {
        name: {
            r["id"]: r["metrics"]["recall_at_8"]
            for r in rows
            if r["cohort"] == "dev" and r["configuration"] == name and r["metrics"] is not None
        }
        for name in selected
    }
    a, b = [recall_by_name[name] for name in selected]
    paired_recall = interval([a[q] - b[q] for q in sorted(a)])
    cost_snapshot = root / "results/v1_1/retrieval_cost_ledger.jsonl"
    known, uncertain, active = ledger_state(
        cost_snapshot if cost_snapshot.exists() else root / "results/v1_1/cost_ledger.jsonl"
    )
    source_paths = [
        directory / name
        for name in (
            "candidate_plan.jsonl",
            "queries.jsonl",
            "queries_manifest.json",
            "generation_attempts.jsonl",
            "retrieval_comparison.jsonl",
            "retrieval_comparison.json",
            "dense_audit.json",
            "bge_dense_audit.json",
            "bge_index_manifest.json",
        )
    ]
    source_paths += [
        root / "configs/v1_1/retrieval_study.yaml",
        cost_snapshot if cost_snapshot.exists() else root / "results/v1_1/cost_ledger.jsonl",
    ]
    invalid_path = root / "results/v1_1/dev_evaluation/validity.json"
    invalid = json.loads(invalid_path.read_text()) if invalid_path.exists() else None
    if invalid:
        source_paths.append(invalid_path)
    invalid_overhead = 0
    scope = {}
    for event in read_jsonl(
        cost_snapshot if cost_snapshot.exists() else root / "results/v1_1/cost_ledger.jsonl"
    ):
        if event["event"] == "reserve":
            scope[event["reservation_id"]] = event.get("context", {})
        elif event["event"] == "settle":
            context = scope[event["reservation_id"]]
            if (
                context.get("purpose") in ("dev_generation", "dev_judge")
                and "execution" not in context
            ):
                invalid_overhead += event["actual"]
    source_paths += [
        root / DEV_DIRECTORY / name
        for name in ("predictions.jsonl", "scores.jsonl")
        if (root / DEV_DIRECTORY / name).exists()
    ]
    protocol_path = root / DEV_DIRECTORY / "manifest.json"
    judge_path = root / DEV_DIRECTORY / "judge_preflight.json"
    generation_protocol = json.loads(protocol_path.read_text()) if protocol_path.exists() else None
    judge_protocol = json.loads(judge_path.read_text()) if judge_path.exists() else None
    source_paths += [p for p in (protocol_path, judge_path) if p.exists()]
    source_paths += sorted((root / DEV_DIRECTORY / "traces").glob("*.jsonl"))
    live_repairs = sum(
        r.get("evidence_whitespace_restored", False)
        for r in read_jsonl(directory / "generation_attempts.jsonl")
        if r["candidate_id"] in {q["id"] for q in queries}
    )
    return {
        "scope": "development only; no new test evaluation",
        "cohorts": cohorts,
        "shortlist": selected,
        "paired_shortlist_retrieval_recall_at_8": paired_recall,
        "screening": screened,
        "additional_live_quote_restorations": live_repairs,
        "invalidated_initial_execution": invalid,
        "invalidated_setup_cost_usd": invalid_overhead,
        "sources_sha256": {
            historical_name(p.relative_to(root)): sha256_file(p) for p in source_paths
        },
        "dense_audit": json.loads((directory / "dense_audit.json").read_text()),
        "bge_audit": json.loads((directory / "bge_dense_audit.json").read_text()),
        "original_dev_abstention": json.loads(
            (directory / "original_dev_abstention.json").read_text()
        ),
        "end_to_end": development_metrics(root, selected),
        "generation_protocol": generation_protocol,
        "judge_protocol": judge_protocol,
        "sprint_cost": {
            "known_usd": known,
            "uncertain_usd": uncertain + sum(active.values()),
            "ceiling_usd": 5,
        },
        "bootstrap": {"resamples": 1000, "seed": 42, "confidence": 0.95},
    }


def cell(value, scale=100, digits=1):
    if value["estimate"] is None:
        return "not applicable"
    values = [f"{value[k] * scale:.{digits}f}" for k in ("estimate", "ci_low", "ci_high")]
    return f"{values[0]} [{values[1]}, {values[2]}]"


def render(metrics):
    a, b = metrics["dense_audit"], metrics["bge_audit"]
    screen = metrics["screening"]
    real_dense_recall = metrics["cohorts"]["dev"]["dense_minilm_v1_0"]["metrics"]["recall_at_8"]
    lines = [
        "# Retrieval investigation (development only)",
        "",
        "Research prototype, not legal advice. Automated labels and scoring; "
        "no independent human validation.",
        "",
        f"The dataset contains {metrics['cohorts']['dev']['bm25']['queries']} real dev questions "
        f"and {screen['accepted_queries']} model-drafted paraphrased queries. The original "
        f"lexical diagnostic has {metrics['cohorts']['lexical_lookup']['bm25']['queries']} "
        "queries. These cohorts are reported separately. "
        "No test answers or test retrieval outcomes informed selection.",
        "",
        "On answerable real dev questions, BM25 and MiniLM dense Recall@8 are "
        f"{metrics['cohorts']['dev']['bm25']['metrics']['recall_at_8']['estimate'] * 100:.1f}% "
        f"and {real_dense_recall['estimate'] * 100:.1f}%. "
        "The low dense score on lexical lookup therefore does not by itself establish "
        "a setup fault. Stronger embeddings help the synthetic diagnostic without leading "
        "the real-dev comparison. See the separate end-to-end results before choosing a "
        "configuration for a later held-out evaluation.",
        "",
        "## Sampling and screening",
        "",
        "Synthetic source selection excludes entire test-gold documents through an ID-only "
        "projection, and excludes dev-gold documents too. Source sampling uses distinct "
        "documents and a fixed seed. "
        f"Word-set Jaccard must be at most {screen['max_jaccard']:.2f}. "
        f"Offline restoration recovered {len(screen['format_repairs'])} cached quotes; "
        f"{metrics['additional_live_quote_restorations']} more were restored during generation. "
        "question text and substantive source characters were unchanged. Raw drafts remain saved. "
        "Lexical diversity and an exact quote are automatic screens, not independent verification "
        "of question specificity or answer completeness.",
        "",
        "## Dense setup audit",
        "",
        f"MiniLM: `{a['model_id']}` at `{a['revision']}`. No query or passage prefix is required "
        "or applied, per the "
        "[official model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). "
        f"The sequence limit is {a['model_max_sequence_tokens']} tokens. "
        f"Paragraph token lengths: median {a['paragraph_token_quantiles']['p50']:.0f}, "
        f"p95 {a['paragraph_token_quantiles']['p95']:.1f}, "
        f"maximum {a['paragraph_token_quantiles']['p100']:.0f}. "
        "Whole-paragraph encoding would exceed the limit for "
        f"{100 * a['whole_paragraph_over_limit_fraction']:.1f}%; "
        f"the actual index uses {a['dense_windows']} overlapping windows. "
        f"Oversized stored windows: {a['stored_windows_over_limit']}; "
        f"uncovered non-whitespace spans: {a['uncovered_non_whitespace_spans']}. "
        "No truncation was detected in the indexed passages.",
        "",
        f"MiniLM vector norms range from {a['norms']['min']:.8f} to {a['norms']['max']:.8f}. "
        f"FAISS uses `{a['faiss_class']}` with inner product on normalized vectors. "
        f"Fusion takes {a['candidate_k_per_retriever']} paragraph candidates per retriever, "
        f"with RRF constant {a['rrf_constant']}. "
        "The weighted candidate gives BM25 twice the dense weight. "
        "The audit found no simple setup bug in these checks; no MiniLM fix was applied.",
        "",
        f"Stronger encoder: `{b['model_id']}` at `{b['revision']}` (MIT). "
        f"Query instruction: `{b['query_prefix']}`; passages have no prefix, following the "
        "[official model card](https://huggingface.co/BAAI/bge-base-en-v1.5). "
        f"Its {b['model_max_sequence_tokens']}-token passages use "
        f"{b['windows']} overlapping windows "
        f"in a separate index; {b['query_prefix_tokens_reserved']} tokens are reserved for "
        "the query instruction. "
        f"Oversized windows: {b['stored_windows_over_limit']}; "
        f"uncovered spans: {b['uncovered_non_whitespace_spans']}. "
        "Stored vectors pass unit-norm and inner-product checks. Both encoders reduce window "
        "scores "
        "to the maximum per paragraph before fusion. No reranker was tested.",
        "",
        "## Retrieval comparisons",
        "",
        "![Recall at eight across the three diagnostics](retrieval_dev/recall_at_8.png)",
        "",
        "Values are percentages [95% question-bootstrap CI]. Recall averages the fraction of gold "
        "paragraphs recovered per question. MRR uses the first gold hit at the indicated cutoff. "
        "Unanswerable questions have no retrieval gold and are excluded from these metrics. "
        "Latency is mean CPU query time in milliseconds [CI], including embedding inference but "
        "excluding loading and construction; constituent results are shared when timing fusion.",
        "",
    ]
    for cohort, systems in metrics["cohorts"].items():
        lines += [
            f"### {cohort}",
            "",
            "| Configuration | Recall@1 | Recall@5 | Recall@8 | Recall@10 | "
            "MRR@10 | MRR@50 | CPU ms |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for name, r in systems.items():
            lines.append(
                "| "
                + " | ".join(
                    [name]
                    + [
                        cell(r["metrics"][m])
                        for m in (
                            "recall_at_1",
                            "recall_at_5",
                            "recall_at_8",
                            "recall_at_10",
                            "mrr_at_10",
                            "mrr_at_50",
                        )
                    ]
                    + [cell(r["latency_seconds"], 1000)]
                )
                + " |"
            )
        lines += [""]
    lines += [
        "## Development shortlist and over-abstention",
        "",
        "Selection uses real-dev Recall@8, then real-dev MRR@10. The shortlist is "
        + ", ".join(f"`{n}`" for n in metrics["shortlist"])
        + ". "
        "Synthetic and lexical results do not determine this shortlist; the stronger encoder's "
        "synthetic performance does not establish superiority on real research questions.",
        "",
    ]
    lines += [
        "First minus second shortlist candidate, paired real-dev Recall@8: "
        + cell(metrics["paired_shortlist_retrieval_recall_at_8"])
        + " percentage points. "
        "This is a dev selection comparison, not held-out confirmation.",
        "",
    ]
    for system, r in metrics["original_dev_abstention"]["summary"].items():
        lines.append(
            f"Original dev {system}: {r['false_abstentions']} false abstentions among "
            f"{r['answerable']} answerable questions; gold evidence was seen in "
            f"{r['false_abstentions_with_gold_seen']} of those abstentions."
        )
        lines.append("")
    dev = metrics["end_to_end"]
    if dev["status"] != "complete":
        lines += [
            f"S2/S4 end-to-end comparison: **{dev['status']}**. "
            f"Saved episodes: {dev['generated_episodes']}; "
            f"scored answers: {dev['scored_answers']}. "
            "A final recommendation awaits the complete paired comparison.",
            "",
        ]
    else:
        protocol = metrics["generation_protocol"]
        judge = metrics["judge_protocol"]
        agent = protocol["agent_settings"]
        limits = agent["budgets"]
        lines += [
            f"Both candidates use `{protocol['model_settings']['model_id']}` "
            f"with prompt `{agent['prompt_version']}`, seed {agent['seed']}, "
            f"temperature {agent['temperature']}, at most {limits['max_steps']} agent "
            f"steps and {limits['max_total_tokens']} tokens per episode. "
            f"The unchanged judge uses `{judge['rubric_version']}`, "
            f"{judge['max_output_tokens']} output tokens and up to "
            f"{judge['max_format_attempts']} formatting attempts per stage. "
            "Provider aliases are unversioned; returned identities and fingerprints "
            "are saved. Scores are automated, not independently human validated.",
            "",
        ]
        lines += [
            "| Configuration | System | Overall correctness | Answerable correctness | "
            "Citation precision | Citation recall | Faithfulness | False abstention | "
            "Known USD/task | Usage-priced USD/task |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for name, systems in dev["systems"].items():
            for system, r in systems.items():
                lines.append(
                    "| "
                    + " | ".join(
                        [name, system]
                        + [
                            cell(r[m])
                            for m in (
                                "answer_correctness",
                                "answer_correctness_answerable",
                                "citation_precision",
                                "citation_recall",
                                "faithfulness",
                                "false_abstention_rate",
                            )
                        ]
                        + [
                            cell(r["cost_usd_per_task"], 1, 6),
                            cell(r["nominal_usd_per_task"], 1, 6),
                        ]
                    )
                    + " |"
                )
        lines += [
            "",
            "Correctness includes unanswerable controls; answerable-only correctness is "
            "reported beside it. Faithfulness is conditional on factual claims; no-claim "
            "answers are excluded. Confidence intervals resample questions, not claims.",
            "",
            f"Development recommendation: `{dev['recommended_configuration']}`. "
            + dev["recommendation_rule"]
            + ". This is a dev-selected candidate, not a test result.",
            "",
        ]
        lines += [
            "### Paired end-to-end differences",
            "",
            "First shortlist candidate minus second, in percentage points [95% CI]. "
            "Overall correctness includes all questions; answerable correctness and "
            "citation comparisons exclude unanswerable controls.",
            "",
            "| System | Overall correctness | Answerable correctness | "
            "Citation precision | Citation recall |",
            "|---|---|---|---|---|",
        ]
        for system, r in dev["paired_first_minus_second"].items():
            lines.append(
                "| "
                + " | ".join(
                    [system]
                    + [
                        cell(r[m])
                        for m in (
                            "answer_correctness",
                            "answer_correctness_answerable",
                            "citation_precision",
                            "citation_recall",
                        )
                    ]
                )
                + " |"
            )
        lines += [
            "",
            "### Evidence visibility during false abstention",
            "",
            "| Configuration | System | False abstentions | Gold retrieved | "
            "Gold read | Gold exposed |",
            "|---|---|---|---|---|---|",
        ]
        for name in metrics["shortlist"]:
            for system in ("S2", "S4"):
                sample = [
                    r
                    for r in dev["false_abstention_visibility"]
                    if r["configuration"] == name and r["system"] == system
                ]
                lines.append(
                    "| "
                    + " | ".join(
                        [name, system, str(len(sample))]
                        + [
                            str(sum(r[key] for r in sample))
                            for key in ("gold_retrieved", "gold_read", "gold_exposed")
                        ]
                    )
                    + " |"
                )
        lines += [
            "",
            "### Active latency and terminal outcomes",
            "",
            "| Configuration | System | p50 seconds | p95 seconds | Finished | "
            "Budget exhausted | Model error |",
            "|---|---|---|---|---|---|---|",
        ]
        for name, systems in dev["systems"].items():
            for system, r in systems.items():
                sample = [
                    q for q in dev["rows"] if q["configuration"] == name and q["system"] == system
                ]
                lines.append(
                    "| "
                    + " | ".join(
                        [
                            name,
                            system,
                            cell(r["latency_p50_seconds"], 1),
                            cell(r["latency_p95_seconds"], 1),
                        ]
                        + [
                            str(sum(q["status"] == s for q in sample))
                            for s in ("finished", "budget_exhausted", "model_error")
                        ]
                    )
                    + " |"
                )
        lines += [
            "",
            "Active latency includes HTTP attempts and in-call HTTP retries. It excludes "
            "setup, idle gaps and explicitly logged external credential-quota queues. "
            "Scores and trajectory metrics use the latest completed "
            "answer; known charges and active latency include its earlier quota-blocked attempts. "
            f"There were {dev['quota_blocked_attempts']} quota-blocked episode attempts. "
            "No normally completed answer was retried.",
            "",
        ]
        lines += [
            "Known charges and observed latency depend on shared cache reuse and the "
            "randomized execution order. Usage-priced cost includes replayed responses at "
            "configured token prices; it is reported separately for comparison. Uncertain "
            "liabilities remain separate from known charges.",
            "",
        ]
    lines += [
        "No revised abstention instruction was tested; prompts and evaluator remain unchanged "
        "to isolate the retrieval comparison. Seen paragraph IDs are visibility proxies and "
        "do not establish that decisive text survived truncation or was understood.",
        "",
        "## Costs, provenance and limitations",
        "",
        f"Sprint ledger: ${metrics['sprint_cost']['known_usd']:.6f} known charges, "
        f"${metrics['sprint_cost']['uncertain_usd']:.6f} uncertain, under a "
        f"${metrics['sprint_cost']['ceiling_usd']:.2f} ceiling. CPU hardware costs are excluded. "
        "Configured API list prices are not invoice reconciliation.",
        "",
        "The real dev set is small and used for selection, so its best score is optimistic. "
        "The synthetic questions share a drafting model and automatic quality filters; they "
        "may be ambiguous and are not a substitute for independently labelled legal research. "
        "Exact paragraph gold can penalize alternative valid evidence. The lexical lookup task "
        "favors word overlap. Encoder identity and window length vary together, so their "
        "effects are not isolated. Intervals condition on fixed labels and one seed and omit "
        "systematic annotation error. No test-based performance claim is made here.",
        "",
        "Rankings, screening records, index manifests and cost preflights are saved under "
        "`retrieval_dev/`; separate dev answers and scoring go under `dev_evaluation/`. "
        "The original publication remains unchanged. A later test run requires owner approval "
        "and a committed configuration pre-registration.",
        "",
    ]
    if metrics["invalidated_initial_execution"]:
        lines += [
            "An initial dev evaluation had inconsistent prompt-size accounting while "
            "switching credentials. It is retained for audit and excluded from reported "
            "scores. The corrected evaluation shares that accounting across keys, matching "
            "one original model client's behavior; prompts, scientific limits and evaluator "
            "are unchanged. The original total approval ceilings cover both attempts. "
            f"Invalidated setup charges were ${metrics['invalidated_setup_cost_usd']:.6f}; "
            "they remain in sprint spending and are excluded from comparative system costs. "
            "See `dev_evaluation/validity.json` and `development_repair_preflight.json`.",
            "",
        ]
    return "\n".join(lines)


def generate(root, *, check=False):
    from .retrieval_chart import chart

    metrics = derive(root)
    cost_snapshot = root / "results/v1_1/retrieval_cost_ledger.jsonl"
    if not check and metrics["end_to_end"]["status"] == "complete" and not cost_snapshot.exists():
        shutil.copyfile(root / "results/v1_1/cost_ledger.jsonl", cost_snapshot)
        metrics = derive(root)
    text = render(metrics)
    chart(root, metrics, check=check)
    if check:
        if (
            json.loads((root / METRICS).read_text()) != metrics
            or (root / REPORT).read_text() != text
        ):
            raise ValueError("Development investigation did not reproduce from saved files")
    else:
        write_json(root / METRICS, metrics)
        (root / REPORT).write_text(text)
    return {
        "status": "reproduced" if check else "generated",
        "report": REPORT,
        "end_to_end_status": metrics["end_to_end"]["status"],
    }
