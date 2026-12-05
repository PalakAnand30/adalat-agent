"""Reproducible question-level metrics; AI-only calibration stays provisional."""

import json
from collections import defaultdict
from datetime import UTC, datetime

import numpy as np

from adalat_agent.data.io import sha256_file, write_json, write_jsonl

from .ledger import ledger_state, read_jsonl
from .runner import checked_run
from .test_evaluation import DIRECTORY, LEDGER, MANIFEST, inputs, prepare, scores


def interval(values, *, statistic="mean", seed=42, resamples=1000):
    a = np.array([v for v in values if v is not None], dtype=float)
    if not len(a):
        return {"estimate": None, "ci_low": None, "ci_high": None, "n": 0}
    if not np.isfinite(a).all():
        raise ValueError("Metric samples must be finite")
    fn = {
        "mean": np.mean,
        "p50": lambda x, axis=None: np.quantile(x, 0.5, axis=axis),
        "p95": lambda x, axis=None: np.quantile(x, 0.95, axis=axis),
    }[statistic]
    rng = np.random.default_rng(seed)
    draw = a[rng.integers(0, len(a), (resamples, len(a)))]
    low, high = np.quantile(fn(draw, axis=1), [0.025, 0.975])
    return {"estimate": float(fn(a)), "ci_low": float(low), "ci_high": float(high), "n": len(a)}


def ratio_interval(numerator, denominator):
    a, b = np.asarray(numerator, dtype=float), np.asarray(denominator, dtype=float)
    if len(a) != len(b):
        raise ValueError("Ratio samples must align by question")
    if not len(a) or b.sum() == 0:
        return {"estimate": None, "ci_low": None, "ci_high": None, "n": len(a)}
    rng = np.random.default_rng(42)
    indices = rng.integers(0, len(a), (1000, len(a)))
    den = b[indices].sum(axis=1)
    ratios = a[indices].sum(axis=1)[den > 0] / den[den > 0]
    low, high = np.quantile(ratios, [0.025, 0.975])
    return {
        "estimate": float(a.sum() / b.sum()),
        "ci_low": float(low),
        "ci_high": float(high),
        "n": len(a),
    }


def citation_overlap(citations, gold):
    cited, expected = set(citations), set(gold)
    return {
        "precision": len(cited & expected) / len(cited) if cited else 0.0,
        "recall": len(cited & expected) / len(expected) if expected else None,
    }


def aggregate(rows):
    answerable = [r for r in rows if r["answerable"]]
    unanswerable = [r for r in rows if not r["answerable"]]
    result = {"n_questions": len(rows)}
    for name in (
        "answer_correctness",
        "faithfulness",
        "mean_steps",
        "repeated_calls",
        "budget_exhausted_rate",
        "cost_usd_per_task",
        "tokens_in_per_task",
        "tokens_out_per_task",
    ):
        result[name] = interval([r[name] for r in rows])
    result["answer_correctness_answerable"] = interval(
        [r["answer_correctness"] for r in answerable]
    )
    for name in (
        "citation_precision",
        "citation_recall",
        "document_citation_precision",
        "document_citation_recall",
    ):
        result[name] = interval([r[name] for r in answerable])
    result["correct_abstention_rate"] = interval([int(r["abstain"]) for r in unanswerable])
    result["false_abstention_rate"] = interval([int(r["abstain"]) for r in answerable])
    result["tool_call_validity"] = ratio_interval(
        [r["valid_tool_calls"] for r in rows], [r["tool_calls"] for r in rows]
    )
    for quantile in ("p50", "p95"):
        result[f"latency_{quantile}_seconds"] = interval(
            [r["active_seconds"] for r in rows], statistic=quantile
        )
    result.update(
        claims_evaluated=sum(r["factual_claims"] for r in rows),
        answers_without_factual_claims=sum(r["factual_claims"] == 0 for r in rows),
        known_cost_usd_total=sum(r["cost_usd_per_task"] for r in rows),
        uncertain_cost_usd_total=sum(r["uncertain_cost_usd"] for r in rows),
        nominal_latest_trajectory_usd_total=sum(r["nominal_latest_trajectory_usd"] for r in rows),
    )
    return result


def report(root, result):
    """Every printed number comes from the generated metrics artifact."""
    calibration = result["judge_ai_reference_agreement"]
    points = calibration["point_agreement_llm_only"]
    text = (
        "# Phase 6 — AI-only calibration substitute\n\n"
        "The owner delegated review to AI. No independent human validation was performed. "
        "These scores remain provisional and can share errors with the AI-reviewed gold.\n\n"
        f"Calibration: {calibration['sample_answers']} dev answers; "
        f"point accuracy {points['accuracy']:.4f}, Cohen's kappa {points['kappa']:.4f}. "
        "Confidence intervals and claim-level agreement are saved in metrics.json.\n\n"
        "| System | Correctness (95% CI) | Citation precision (95% CI) | "
        "Citation recall (95% CI) | Faithfulness (95% CI) |\n"
        "|---|---|---|---|---|\n"
    )

    def cell(metric):
        if metric["estimate"] is None:
            return "not applicable"
        return f"{metric['estimate']:.3f} [{metric['ci_low']:.3f}, {metric['ci_high']:.3f}]"

    for system, row in result["systems"].items():
        text += (
            "| "
            + " | ".join(
                [system]
                + [
                    cell(row[m])
                    for m in (
                        "answer_correctness",
                        "citation_precision",
                        "citation_recall",
                        "faithfulness",
                    )
                ]
            )
            + " |\n"
        )
    text += "\n## Interpretation limits\n\n"
    text += "\n".join("- " + x for x in result["limitations"])
    text += (
        "\n\nAbstentions without factual claims are excluded from faithfulness, "
        "not assigned perfect scores. Latency is recorded active execution time, "
        "including retries, excluding idle waits between attempts.\n"
    )
    path = root / DIRECTORY / "report.md"
    path.write_text(text, encoding="utf-8")


def compute(root, config):
    manifest = prepare(root, config, review_method="ai")
    if not manifest["calibration_passed"]:
        raise ValueError("AI-reference calibration gate has not passed")
    agreement_path = root / DIRECTORY / "calibration_agreement.json"
    if sha256_file(agreement_path) != manifest["calibration_agreement_sha256"]:
        raise ValueError("Calibration report changed")
    reference = root / config.eval.checkpoints.judge_calibration
    if sha256_file(reference) != manifest["reference_sha256"]:
        raise ValueError("Calibration labels changed after judging")
    rows, _, hashes, generation, _ = inputs(root, config)
    judged = scores(root, manifest)
    if set(rows) != set(judged):
        raise ValueError("Score every dev/test answer before computing final metrics")
    histories = {}
    for split, entry in generation.items():
        _, history = checked_run(root, "live", entry["run_id"])
        groups = defaultdict(list)
        for row in history:
            groups[(row.prediction.system_id, row.prediction.task_id)].append(row.prediction)
        histories[split] = groups
    requests = {}
    for event in read_jsonl(root / LEDGER):
        rid = event["reservation_id"]
        if event["event"] == "reserve":
            requests[rid] = {**event, "outcome": "pending", "actual": 0.0}
        else:
            requests[rid].update(outcome=event["event"], actual=event.get("actual", 0.0))
    metrics_rows = []
    for identifier, (item, p) in rows.items():
        score = judged[identifier]
        overlap = citation_overlap(p.final.citations, item.gold_support)
        doc = citation_overlap(
            [x.split("#p")[0] for x in p.final.citations],
            [x.split("#p")[0] for x in item.gold_support],
        )
        requests_for_task = [
            r
            for r in requests.values()
            if r.get("context", {}).get("run_id") == generation[item.split]["run_id"]
            and r["context"].get("system_id") == p.system_id
            and r["context"].get("task_id") == item.id
        ]
        attempts = histories[item.split][p.system_id, item.id]
        metrics_rows.append(
            {
                "key": identifier,
                "task_id": item.id,
                "split": item.split,
                "system": p.system_id,
                "type": item.type,
                "answerable": item.answerable,
                "answer_correctness": score["correctness"],
                "faithfulness": score["faithfulness"],
                "factual_claims": len(score["factual_support"]),
                "citation_precision": overlap["precision"],
                "citation_recall": overlap["recall"],
                "document_citation_precision": doc["precision"],
                "document_citation_recall": doc["recall"],
                "abstain": p.final.abstain,
                "status": p.status,
                "mean_steps": p.model_calls,
                "tool_calls": p.tool_calls,
                "valid_tool_calls": p.valid_tool_calls,
                "repeated_calls": p.repeated_tool_calls,
                "budget_exhausted_rate": int(p.status == "budget_exhausted"),
                "tokens_in_per_task": p.input_tokens,
                "tokens_out_per_task": p.output_tokens,
                "cost_usd_per_task": sum(
                    r["actual"] for r in requests_for_task if r["outcome"] == "settle"
                ),
                "uncertain_cost_usd": sum(
                    r["amount"]
                    for r in requests_for_task
                    if r["outcome"] in ("pending", "uncertain")
                ),
                "nominal_latest_trajectory_usd": p.nominal_cost_usd,
                "active_seconds": sum(a.latency_seconds for a in attempts),
                "attempts": len(attempts),
                "historical_usage_complete": all(a.usage_complete for a in attempts),
                "trace_path": p.trace_path,
            }
        )
    test = [r for r in metrics_rows if r["split"] == "test"]
    systems = sorted(config.eval.systems)
    paired = {}
    for a, b in (("S4", "S2"), ("S3", "S4"), ("S4", "S5")):
        x = {r["task_id"]: r for r in test if r["system"] == a}
        y = {r["task_id"]: r for r in test if r["system"] == b}
        paired[a + "_minus_" + b] = {
            metric: interval(
                [
                    x[k][metric] - y[k][metric]
                    for k in sorted(x)
                    if x[k][metric] is not None and y[k][metric] is not None
                ]
            )
            for metric in (
                "answer_correctness",
                "citation_precision",
                "citation_recall",
                "faithfulness",
            )
        }
    known, uncertain, active = ledger_state(root / LEDGER)
    result = {
        "schema_version": "phase6-v1",
        "recorded_at": datetime.now(UTC).isoformat(),
        "status": "complete; provisional AI-only calibration",
        "human_verified": False,
        "dataset_review_method": "ai",
        "calibration_reference_method": "ai",
        "dataset_hashes": hashes,
        "judge_protocol_sha256": manifest["protocol_sha256"],
        "rubric_version": manifest["protocol"]["rubric_version"],
        "sources": {
            "generation_runs": generation,
            "judge_scores_sha256": sha256_file(root / DIRECTORY / "scores.jsonl"),
            "reference_sha256": manifest["reference_sha256"],
            "calibration_report_sha256": manifest["calibration_agreement_sha256"],
        },
        "bootstrap": {
            "resamples": 1000,
            "seed": 42,
            "confidence_level": 0.95,
            "unit": "question; paired differences share the same question draw",
        },
        "systems": {s: aggregate([r for r in test if r["system"] == s]) for s in systems},
        "by_question_type": {
            t: {
                s: aggregate([r for r in test if r["type"] == t and r["system"] == s])
                for s in systems
            }
            for t in config.eval.testset.question_types
        },
        "paired_differences": paired,
        "judge_ai_reference_agreement": json.loads(agreement_path.read_text()),
        "judge_human_agreement": {"status": "not performed; owner authorized AI-only review"},
        "cumulative_cost": {
            "known_list_price_usd": known,
            "uncertain_usd": uncertain + sum(active.values()),
            "hard_cap_usd": manifest["spending_cap_usd"],
        },
        "definitions": {
            "citation_metrics": (
                "Exact gold paragraph/document overlap on answerable questions; no citations "
                "gives precision 0. Alternate supporting paragraphs can be penalized."
            ),
            "faithfulness": (
                "Macro supported factual-claim fraction among answers with factual claims; "
                "no-claim answers are excluded, never assigned 1. Exhaustive overlapping "
                "cited-source windows with checked verbatim proof quotes."
            ),
            "latency": (
                "Sum of recorded active attempt execution times per question, including "
                "in-call retries and caches; excludes idle waits between attempts. "
                "Missing orphan latency is not imputed."
            ),
            "tokens": (
                "Latest terminal trajectory logical tokens, including cache hits. "
                "Historical unknown provider usage is not imputed."
            ),
            "cost": (
                "Known list-price charges from all generation attempts, with uncertain "
                "reservations separate. Judge cost is in the cumulative budget only, "
                "not in system generation costs."
            ),
        },
        "limitations": [
            "No independent human calibration or human-verified benchmark labels; "
            "AI–AI agreement can share systematic errors.",
            "Unanswerable dev controls concern dates beyond supplied corpus coverage; "
            "abstention generalization is limited.",
            "Question/gold ambiguities and alternative supporting paragraphs "
            "remain in the frozen set.",
            "Provider alias revisions, rate limiting, cache reuse and hardware "
            "influence measured cost/latency.",
        ],
    }
    write_jsonl(root / DIRECTORY / "question_metrics.jsonl", metrics_rows)
    write_json(root / "results/metrics.json", result)
    manifest.update(
        status="complete_ai_review_substitute",
        metrics_sha256=sha256_file(root / "results/metrics.json"),
    )
    write_json(root / MANIFEST, manifest)
    return result
