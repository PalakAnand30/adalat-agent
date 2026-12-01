"""Tables, findings and sanitized case studies generated from saved results."""

import json

import pandas as pd

from adalat_agent.data.io import write_json
from adalat_agent.eval.failures import CAUSES, public_steps

from .language import PROVENANCE_NOTE, presentation_language


def cell(metric, *, factor=1, digits=3, signed=False):
    if metric["estimate"] is None:
        return "not applicable"
    spec = ("+" if signed else "") + f".{digits}f"
    return (
        f"{metric['estimate'] * factor:{spec}} "
        f"[{metric['ci_low'] * factor:{spec}}, {metric['ci_high'] * factor:{spec}}]"
    )


def percent(metric):
    return cell(metric, factor=100, digits=1)


def pp(metric):
    return cell(metric, factor=100, digits=1, signed=True)


def markdown(headers, rows):
    return (
        "\n".join(
            [
                "| " + " | ".join(headers) + " |",
                "| " + " | ".join("---" for _ in headers) + " |",
                *[
                    "| " + " | ".join(str(x).replace("|", "\\|") for x in row) + " |"
                    for row in rows
                ],
            ]
        )
        + "\n"
    )


def save_table(root, name, headers, rows, records):
    directory = root / "results/tables"
    directory.mkdir(parents=True, exist_ok=True)
    text = markdown(headers, rows)
    (directory / f"{name}.md").write_text(text, encoding="utf-8")
    pd.DataFrame.from_records(records).to_csv(
        directory / f"{name}.csv", index=False, float_format="%.12g"
    )
    return text


def render(root, metrics, analysis, retrieval):
    systems = list(metrics["systems"])
    names = [
        k
        for k, v in metrics["systems"][systems[0]].items()
        if isinstance(v, dict) and "estimate" in v
    ]
    probabilities = {
        "answer_correctness",
        "answer_correctness_answerable",
        "faithfulness",
        "tool_call_validity",
    }
    probabilities |= {k for k in names if "citation_" in k or k.endswith("_rate")}
    rows, records = [], []
    for metric in names:
        scale = 100 if metric in probabilities else 1
        label = metric.replace("_", " ") + (" (%)" if scale == 100 else "")
        digits = 6 if "usd" in metric else (1 if scale == 100 else 2)
        rows.append(
            [label]
            + [cell(metrics["systems"][s][metric], factor=scale, digits=digits) for s in systems]
        )
        records += [
            {"system": s, "metric": metric, **metrics["systems"][s][metric]} for s in systems
        ]
    main = save_table(root, "main_results", ["Metric (estimate [95% CI])", *systems], rows, records)
    denominator_rows = []
    denominator_records = []
    for system, data in metrics["systems"].items():
        values = {
            "system": system,
            "all_questions": data["n_questions"],
            "answerable_questions": data["citation_precision"]["n"],
            "unanswerable_questions": data["correct_abstention_rate"]["n"],
            "faithfulness_answers": data["faithfulness"]["n"],
            "answers_without_factual_claims": data["answers_without_factual_claims"],
            "factual_claims": data["claims_evaluated"],
        }
        denominator_records.append(values)
        denominator_rows.append(list(values.values()))
    denominators = save_table(
        root,
        "metric_denominators",
        [
            "System",
            "All questions",
            "Answerable",
            "Unanswerable",
            "Faithfulness answers",
            "No-claim answers",
            "Factual claims",
        ],
        denominator_rows,
        denominator_records,
    )

    rows, records = [], []
    for kind, data in metrics["by_question_type"].items():
        rows.append(
            [kind.replace("_", " ")] + [percent(data[s]["answer_correctness"]) for s in systems]
        )
        records += [{"type": kind, "system": s, **data[s]["answer_correctness"]} for s in systems]
    types = save_table(
        root, "correctness_by_question_type", ["Type / correctness (%)", *systems], rows, records
    )

    rows, records = [], []
    for pair, values in analysis["paired_differences"].items():
        for metric, value in values.items():
            rows.append([pair, metric, pp(value), value["n"]])
            records.append({"pair": pair, "metric": metric, **value})
    paired = save_table(
        root,
        "paired_differences",
        ["Pair", "Metric", "Difference (pp) [95% CI]", "Paired questions"],
        rows,
        records,
    )
    records = [
        {"type": kind, "pair": pair, "metric": metric, **value}
        for kind, pairs in analysis["paired_by_question_type"].items()
        for pair, measures in pairs.items()
        for metric, value in measures.items()
    ]
    save_table(
        root,
        "paired_by_question_type",
        ["Type", "Pair", "Metric", "Difference (pp) [95% CI]"],
        [[r["type"], r["pair"], r["metric"], pp(r)] for r in records],
        records,
    )

    rows, records = [], []
    for system, data in metrics["systems"].items():
        rows.append(
            [
                system,
                cell(data["cost_usd_per_task"], digits=6),
                cell(data["tokens_in_per_task"], digits=1),
                cell(data["tokens_out_per_task"], digits=1),
                cell(data["latency_p50_seconds"], digits=1),
                cell(data["latency_p95_seconds"], digits=1),
                f"{data['uncertain_cost_usd_total']:.6f}",
            ]
        )
        records.append(
            {
                "system": system,
                **{k: v for k, v in data.items() if not isinstance(v, dict)},
                **{
                    f"{k}_{part}": v[part]
                    for k, v in data.items()
                    if isinstance(v, dict)
                    for part in ("estimate", "ci_low", "ci_high", "n")
                },
            }
        )
    cost = save_table(
        root,
        "cost_latency",
        [
            "System",
            "Known USD / task [CI]",
            "Input tokens [CI]",
            "Output tokens [CI]",
            "Active p50 seconds [CI]",
            "Active p95 seconds [CI]",
            "Uncertain USD total",
        ],
        rows,
        records,
    )

    agents = list(analysis["failure_counts"]["test"])
    rows, records = [], []
    for cause in CAUSES:
        row = [cause]
        for system in agents:
            data = analysis["failure_counts"]["test"][system]["categories"][cause]
            row.append(f"{data['count']} · {percent(data['rate'])}")
            records.append(
                {"system": system, "cause": cause, "count": data["count"], **data["rate"]}
            )
        rows.append(row)
    failures = save_table(
        root,
        "failure_taxonomy",
        ["Primary category / count · rate (%) [CI]", *agents],
        rows,
        records,
    )

    calibration = metrics["judge_ai_reference_agreement"]
    rows, records = [], []
    for name in ("point_agreement_all", "point_agreement_llm_only", "faithfulness_claim_agreement"):
        data = calibration[name]

        def agreement_cell(field, scale, data=data):
            bounds = data.get(field + "_ci95")
            if data[field] is None:
                return "undefined"
            return f"{data[field] * scale:.3f} [{bounds[0] * scale:.3f}, {bounds[1] * scale:.3f}]"

        rows.append([name, data["n"], agreement_cell("accuracy", 100), agreement_cell("kappa", 1)])
        records.append(
            {
                "measure": name,
                **{k: data.get(k) for k in ("n", "accuracy", "kappa")},
                "accuracy_ci_low": (data.get("accuracy_ci95") or [None, None])[0],
                "accuracy_ci_high": (data.get("accuracy_ci95") or [None, None])[1],
                "kappa_ci_low": (data.get("kappa_ci95") or [None, None])[0],
                "kappa_ci_high": (data.get("kappa_ci95") or [None, None])[1],
                "reference_method": "ai",
            }
        )
    rows.append(["Judge–human agreement", "not performed", "not measured", "not measured"])
    records.append(
        {
            "measure": "judge_human_agreement",
            "n": None,
            "accuracy": None,
            "kappa": None,
            "reference_method": "human",
            "status": "not_performed_owner_authorized_ai_review",
        }
    )
    agreement = save_table(
        root,
        "judge_agreement",
        ["Measure", "Binary labels", "Agreement (%) [CI]", "Cohen's κ [CI]"],
        rows,
        records,
    )

    rows, records = [], []
    for mode, values in retrieval["metrics"].items():
        row = [mode]
        for cutoff in retrieval["cutoffs"]:
            data = values[str(cutoff)]
            row.append(cell({**data, "estimate": data["mean"]}, factor=100, digits=1))
            records.append({"retriever": mode, "k": cutoff, **data})
        rows.append(row)
    sanity = save_table(
        root,
        "retrieval_sanity",
        ["Retriever", *[f"Recall@{k} (%) [CI]" for k in retrieval["cutoffs"]]],
        rows,
        records,
    )

    larger, rag, small = [metrics["systems"][s] for s in ("S4", "S2", "S3")]
    delta = analysis["paired_differences"]["S4_minus_S2"]["answer_correctness"]
    statement = (
        "includes zero, so this set does not establish a clear overall advantage"
        if delta["ci_low"] <= 0 <= delta["ci_high"]
        else "does not include zero"
    )
    ablation = analysis["paired_differences"]["S4_minus_S5"]["answer_correctness"]
    tool = analysis["trajectory_diagnostics"]["test"]["S4"]
    counts = analysis["failure_counts"]["test"]
    biggest = {
        s: max(counts[s]["categories"], key=lambda k: counts[s]["categories"][k]["count"])
        for s in agents
    }
    local_difference = analysis["paired_differences"]["S3_minus_S4"]["answer_correctness"]
    closed_book_difference = analysis["paired_differences"]["S4_minus_S1"]["answer_correctness"]
    n = larger["n_questions"]
    confidence = metrics["bootstrap"]["confidence_level"] * 100
    findings = (
        "## Findings\n\n"
        f"On the frozen test set, S4 correctness is {percent(larger['answer_correctness'])}% "
        f"and S2 is {percent(rag['answer_correctness'])}%. "
        f"The paired S4–S2 difference is {pp(delta)} percentage points. "
        f"Its interval {statement}.\n\n"
        f"The S4–closed-book S1 correctness difference is {pp(closed_book_difference)} pp. "
        "The closed-book condition has no paragraph evidence; its citation scores therefore "
        "reflect that evidence-access restriction.\n\n"
        f"The local agent S3 scores {percent(small['answer_correctness'])}%. "
        f"The paired S3–S4 difference is {pp(local_difference)} pp. "
        f"False abstention on answerable questions is "
        f"{percent(small['false_abstention_rate'])}% for S3 "
        f"and {percent(larger['false_abstention_rate'])}% for S4. "
        "This comparison changes model family, quantization, backend and hardware as well as size; "
        "it does not isolate parameter count.\n\n"
        f"S4–S5 correctness differs by {pp(ablation)} pp. "
        f"S4 successfully used get_citations in {tool['citation_tool_episode_count']} of {n} "
        f"test episodes "
        f"({tool['citation_tool_results']} valid tool result(s)). "
        "The ablation changes tool availability and the prompt; sparse realized citation following "
        "prevents attributing the full difference to following citation links.\n\n"
        f"S4 known API cost is ${cell(larger['cost_usd_per_task'], digits=6)} per question, versus "
        f"${cell(rag['cost_usd_per_task'], digits=6)} for RAG. "
        "Local API charges exclude hardware/electricity, so zero API dollars do not mean zero "
        "total cost. "
        "Latency is recorded active execution time, including in-call retries and cache reuse, "
        "excluding idle waits between attempts; it is not end-to-end wall-clock availability.\n\n"
    )
    for kind, data in metrics["by_question_type"].items():
        difference = analysis["paired_by_question_type"][kind]["S4_minus_S2"]["answer_correctness"]
        findings += (
            f"- **{kind.replace('_', ' ')}:** S4 "
            f"{data['S4']['answer_correctness']['estimate'] * 100:.1f}%, "
            f"RAG {data['S2']['answer_correctness']['estimate'] * 100:.1f}%; paired difference "
            f"{pp(difference)} pp.\n"
        )
    findings += (
        "\nType comparisons are exploratory; intervals are unadjusted for multiple comparisons. "
        "Comparison questions remain difficult even where point estimates improve. Correctness on "
        "unanswerable controls also grades the explanation; the separate abstention flag can "
        "disagree.\n\n"
    )
    for system in agents:
        cause = biggest[system]
        findings += (
            f"{system}: {counts[system]['n_failed']} of {counts[system]['n_questions']} test "
            f"answers meet the "
            f"failure definition. The largest primary category is {cause} "
            f"({counts[system]['categories'][cause]['count']}). "
        )
    findings += (
        "These categories are trace-based diagnostic proxies, not verified causes.\n\n"
        f"Residual semantic review covered {analysis['ai_failure_adjudications']} dev/test "
        f"cases and flagged "
        f"{analysis['benchmark_or_judge_issue_flags']} possible benchmark/judge inconsistencies. "
        "They remain visible in failure_tags.jsonl and the adjudication file. "
        "[Issue contexts and evidence](phase7/issue_review.json) are also exported. "
        "Original gold, "
        "scores and "
        "settings remain unchanged. Examples include conflicting bail-order dates and a supported "
        "claim marked unsupported. Reported errors can therefore include benchmark or judge "
        "errors.\n\n"
        f"On the separate lexical paragraph-lookup diagnostic, BM25 recall@8 is "
        f"{retrieval['metrics']['bm25']['8']['mean'] * 100:.1f}%, hybrid is "
        f"{retrieval['metrics']['hybrid']['8']['mean'] * 100:.1f}%, and dense is "
        f"{retrieval['metrics']['dense']['8']['mean'] * 100:.1f}%. "
        "This diagnostic favors exact lexical overlap and does not establish legal research "
        "recall. "
        "It also provides no basis for claiming hybrid retrieval dominates BM25.\n\n"
    )
    limitations = (
        "## Limitations and next experiments\n\n"
        + "\n".join("- " + presentation_language(value) for value in metrics["limitations"])
        + "\n- The API judge also generated the larger-model systems; shared-model bias is "
        "possible."
        "\n- Faithfulness excludes no-claim answers and separate abstention reasons. It checks "
        "source packets "
        "individually; jointly supported claims spanning packets can be undercredited."
        "\n- Exact gold citation overlap penalizes alternative valid paragraphs. A "
        "retrieved/read ID does "
        "not prove the decisive text survived truncation or that the model understood it."
        "\n- Primary failure precedence hides overlapping problems; recovered tool errors are "
        "not automatically "
        "the cause of a bad answer. Automated cause labels and benchmark issue flags are "
        "diagnostic hypotheses."
        "\n- These are one seeded run per system on a small focused corpus, not population-wide "
        "or multi-seed evidence."
        "\n- Bootstrap intervals condition on the frozen labels; they do not include systematic "
        "judge or annotation error."
        "\n\nFuture dev-only experiments should audit ambiguous gold and judge attribution, "
        "improve case-name "
        "lookup and evidence visibility, and test retrieval choices and deliberate "
        "citation-following before "
        "freezing a new test protocol. No test-driven prompt or generation-setting changes were "
        "made here.\n"
    )
    report = (
        "# Phase 7 research report\n\n"
        "**Research prototype, not legal advice. Provisional automated evaluation.**\n\n"
        + PROVENANCE_NOTE
        + "\n\n"
        f"Headline results use {n} frozen test questions per system. Intervals use "
        f"{metrics['bootstrap']['resamples']} question bootstrap resamples, seed "
        f"{metrics['bootstrap']['seed']}, "
        f"{confidence:g}% confidence. Paired differences share the same question IDs.\n\n"
        + findings
        + "## Systems and recorded identities\n\n"
        + markdown(
            ["System", "Kind", "Model", "Revision", "Disabled tools"],
            [
                [
                    s,
                    value["kind"],
                    value["model_id"],
                    value["revision"] or "unversioned provider alias",
                    ", ".join(value["disabled_tools"]) or "none",
                ]
                for s, value in analysis["system_models"].items()
            ],
        )
        + "## Main results\n\n"
        + main
        + "\nFaithfulness is conditional on answers containing factual claims. "
        "Denominators differ:\n\n"
        + denominators
        + "\n## Correctness by question type\n\n"
        + types
        + "\n## Paired comparisons\n\n"
        + paired
        + "\n"
        + "\n".join("- " + presentation_language(note) for note in analysis["analysis_notes"])
        + "\n"
        + "\n## Cost, tokens and latency\n\n"
        + cost
        + "\nKnown charges include all recorded generation attempts. Uncertain liabilities are "
        "separate. "
        "Tokens describe latest terminal trajectories, including cache hits. Prices are "
        "configured list prices, "
        "not invoice reconciliation; judge costs are excluded from per-system generation costs.\n"
        + "\n## Failure taxonomy\n\n"
        + failures
        + "\n"
        + "\n".join("- " + presentation_language(x) for x in analysis["failure_policy_notes"])
        + "\n\n[Example traces](error_examples.md) include explicit split labels; dev examples "
        "do not enter headline counts.\n"
        + "\n## Judge agreement\n\n"
        + agreement
        + "\nAgreement with an automated reference measures consistency. The LLM-only row "
        "avoids "
        "inflation from deterministic empty/controller answers. Agreement intervals resample "
        "dev questions "
        "with all sampled systems grouped together.\n"
        + "\n## Retrieval diagnostic\n\n"
        + sanity
        + "\n## Charts\n\n"
        "![Correctness by type](charts/correctness_by_question_type.png)\n\n"
        "![Correctness versus API cost](charts/accuracy_vs_cost.png)\n\n"
        "![Primary failure categories](charts/failure_taxonomy.png)\n\n"
        "Each chart also has an SVG export.\n\n" + limitations
    )
    (root / "results/report.md").write_text(report, encoding="utf-8")
    (root / "results/phase7/findings.md").write_text(
        findings.replace("(phase7/issue_review.json)", "(issue_review.json)") + limitations,
        encoding="utf-8",
    )
    summary = (
        "[Research report](results/report.md) · [Failure examples](results/error_examples.md) · "
        "[Tables](results/tables/) · [Charts](results/charts/)\n\n"
        f"Phase 7 is complete using saved scores and traces, with {analysis['new_api_calls']} "
        f"new model API calls. S4–RAG correctness: {pp(delta)} pp; its interval {statement}. "
        f"Only {tool['citation_tool_episode_count']} S4 test episode(s) used get_citations. "
        "Automated evaluation and cause-label limitations apply.\n\n"
        "Regenerate the report, tables and charts locally without API access:\n\n"
        "```sh\nuv run --locked adalat-agent phase7-report\n```\n\n"
        "This reads the sealed Phase 6 artifacts. Historical Phase 6 regeneration commands "
        "require their archived source/environment; later reporting modules intentionally "
        "do not replace that scientific snapshot. Private prediction, score and review "
        "artifacts are needed; a clean-clone publication bundle remains Phase 8 work.\n"
    )
    path = root / "README.md"
    original = path.read_text() if path.exists() else ""
    begin, end = "<!-- BEGIN GENERATED PHASE7 -->", "<!-- END GENERATED PHASE7 -->"
    if original.count(begin) != original.count(end) or original.count(begin) > 1:
        raise ValueError("Phase 7 README markers are unbalanced")
    if begin in original:
        prefix, rest = original.split(begin)
        _, suffix = rest.split(end)
        updated = prefix + begin + "\n" + summary + end + suffix
    else:
        updated = (
            original.rstrip() + "\n\n## Phase 7 analysis\n\n" + begin + "\n" + summary + end + "\n"
        )
    updated = updated.replace(
        "Failure taxonomy, charts, written findings and publication remain "
        "for the subsequent phases.",
        "Phase 7 analysis is available below. Publication remains subsequent work.",
    )
    path.write_text(updated, encoding="utf-8")


def error_examples(root, rows, judged, labels, traces, analysis):
    lines = [
        "# Agent failure examples",
        "",
        "Primary labels are automated diagnostic attributions, not established causes. "
        "These selected cases are illustrative. Headline counts use test only; examples mark "
        "their split. "
        "Gold and judge decisions are frozen even where review flags an inconsistency.",
        "",
        "Source judgments: Indian Supreme Court Judgments dataset, Dattam Labs / AWS Open Data, "
        "CC-BY-4.0. See [DATA_SOURCES.md](../DATA_SOURCES.md). Paragraph IDs preserve attribution. "
        "Exports contain public actions and final answers, excluding model requests and hidden "
        "reasoning.",
        "",
    ]
    for cause, identifiers in analysis["examples"].items():
        lines += [f"## {cause}", ""]
        if not identifiers:
            lines += [
                "No observed cases in the saved dev/test agent outcomes; no example is fabricated.",
                "",
            ]
            continue
        for identifier in identifiers:
            item, prediction = rows[identifier]
            label, score = labels[identifier], judged[identifier]
            target = (
                root / "results/error_traces" / cause / (identifier.replace(":", "-") + ".json")
            )
            payload = {
                "key": identifier,
                "split": item.split,
                "type": item.type,
                "system": prediction.system_id,
                "question": item.question,
                "gold_points": item.gold_answer_points,
                "gold_support": item.gold_support,
                "final_answer": prediction.final.model_dump(),
                "label": label,
                "correctness": score["correctness"],
                "faithfulness": score["faithfulness"],
                "public_steps": public_steps(traces[identifier]),
                "source_trace": prediction.trace_path,
            }
            write_json(target, payload)
            relative = str(target.relative_to(root / "results"))
            faithfulness = score["faithfulness"]
            faithfulness_text = str(faithfulness) if faithfulness is not None else "not applicable"
            lines += [
                f"### {identifier} ({item.split})",
                "",
                item.question,
                "",
                f"**Primary label:** {cause}; method: {label['method']}.",
                "",
                label["rationale"],
                "",
                f"**Frozen correctness:** {score['correctness']:.3f}; "
                f"**faithfulness:** {faithfulness_text}.",
                "",
                "**Answer:** " + (prediction.final.answer or "[empty]"),
                "",
            ]
            if prediction.final.abstain_reason:
                lines += ["**Abstention reason:** " + prediction.final.abstain_reason, ""]
            lines += [
                "**Gold points:** " + " / ".join(item.gold_answer_points),
                "",
                "**Gold paragraph IDs:** " + (", ".join(item.gold_support) or "none"),
                "",
                "**Gold exposure:** " + json.dumps(label["signals"], sort_keys=True),
                "",
            ]
            if label.get("benchmark_or_judge_issue"):
                lines += [
                    "**Review flag:** possible benchmark/judge inconsistency; original scores "
                    "preserved.",
                    "",
                ]
            steps = []
            for event in payload["public_steps"]:
                detail = event.get("arguments", event.get("details", {}))
                if event.get("name") == "finish":
                    detail = {
                        "abstain": prediction.final.abstain,
                        "citations": prediction.final.citations,
                    }
                if event["kind"] in ("tool_result", "retrieval_context"):
                    detail = {
                        "visible_ids": event["visible_para_ids"],
                        "truncated": event["truncated"],
                    }
                steps.append(
                    [
                        event["sequence"],
                        event["kind"],
                        event.get("name", ""),
                        json.dumps(detail, ensure_ascii=False),
                    ]
                )
            lines += [
                markdown(["Step", "Event", "Tool", "Arguments / visible results"], steps),
                "",
                f"[Sanitized full action trace]({relative}). "
                f"Original local trace: `{prediction.trace_path}` (private artifact).",
                "",
            ]
        if len(identifiers) < 2:
            lines += [
                "Only this many cases were observed for this category; additional examples are "
                "not invented.",
                "",
            ]
    (root / "results/error_examples.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
