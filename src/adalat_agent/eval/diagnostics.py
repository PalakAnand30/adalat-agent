"""Offline operational diagnostics and a dev-only evidence review export.

Exact citation overlap is a debugging signal, not semantic correctness or
faithfulness. No judge scores or research conclusions are produced in Phase 5.
"""

import csv
import json
from collections import Counter

import numpy as np

from adalat_agent.data.io import write_json

from .ledger import read_jsonl
from .protocol import DIRECTORY, frozen_datasets
from .runner import checked_run, effective_records


def report_evaluation(root, config, run_id, *, fixture=False):
    mode = "fixture" if fixture else "live"
    run, history = checked_run(root, mode, run_id)
    datasets, hashes, _ = frozen_datasets(root, config)
    if hashes != run["dataset_hashes"]:
        raise ValueError("Report datasets differ from the run")
    current = effective_records(history)
    items = {r.id: r for r in datasets[run["split"]]}
    directory = root / DIRECTORY / mode / run_id
    recorded_attempts = {(r.prediction.system_id, r.prediction.task_id, r.attempt) for r in history}
    orphaned = [
        r
        for r in read_jsonl(directory / "episodes.jsonl")
        if (r["system"], r["task_id"], r["attempt"]) not in recorded_attempts
    ]
    requests = {}
    for event in read_jsonl(root / DIRECTORY / mode / "cost_ledger.jsonl"):
        identifier = event["reservation_id"]
        if event["event"] == "reserve":
            requests[identifier] = {**event, "outcome": "pending", "actual": 0.0}
        else:
            requests[identifier].update(outcome=event["event"], actual=event.get("actual", 0.0))
    systems = {}
    for system in run["systems"]:
        predictions = [r.prediction for (s, _), r in current.items() if s == system]
        attempts = [r.prediction for r in history if r.prediction.system_id == system]
        precision, recall = [], []
        for p in predictions:
            gold = set(items[p.task_id].gold_support)
            if gold:
                cited = set(p.final.citations)
                precision.append(len(cited & gold) / len(cited) if cited else 0.0)
                recall.append(len(cited & gold) / len(gold))
        latencies = [p.latency_seconds for p in predictions]
        charges = [
            r
            for r in requests.values()
            if r.get("context", {}).get("run_id") == run_id
            and r.get("context", {}).get("system_id") == system
        ]
        orphans = sum(r["system"] == system for r in orphaned)
        systems[system] = {
            "episodes": len(predictions),
            "attempts": len(attempts),
            "by_question_type": dict(Counter(items[p.task_id].type for p in predictions)),
            "statuses": dict(Counter(p.status for p in predictions)),
            "abstentions": sum(p.final.abstain for p in predictions),
            "answerable_abstentions": sum(
                p.final.abstain and items[p.task_id].answerable for p in predictions
            ),
            "unanswerable_abstentions": sum(
                p.final.abstain and not items[p.task_id].answerable for p in predictions
            ),
            "input_tokens_all_attempts": sum(p.input_tokens for p in attempts),
            "output_tokens_all_attempts": sum(p.output_tokens for p in attempts),
            "known_new_call_usd_all_attempts": sum(p.charged_cost_usd for p in attempts),
            "nominal_usd_all_attempts": sum(p.nominal_cost_usd for p in attempts),
            "known_usd_including_orphan_requests": sum(
                r["actual"] for r in charges if r["outcome"] == "settle"
            ),
            "uncertain_usd_including_orphan_requests": sum(
                r["amount"] for r in charges if r["outcome"] in ("uncertain", "pending")
            ),
            "orphan_attempts_without_prediction": orphans,
            "model_calls_all_attempts": sum(p.model_calls for p in attempts),
            "cache_hits_all_attempts": sum(p.cache_hits for p in attempts),
            "usage_complete": not orphans and all(p.usage_complete for p in attempts),
            "p50_seconds_latest_attempt": float(np.median(latencies)) if latencies else None,
            "p95_seconds_latest_attempt": float(np.quantile(latencies, 0.95))
            if latencies
            else None,
            "seconds_all_attempts": sum(p.latency_seconds for p in attempts),
            "exact_paragraph_precision_answerable": float(np.mean(precision))
            if precision
            else None,
            "exact_paragraph_recall_answerable": float(np.mean(recall)) if recall else None,
            "correctness": "not scored; Phase 6 judge calibration pending",
            "faithfulness": "not scored; Phase 6 judge calibration pending",
        }
    result = {
        "run_id": run_id,
        "mode": mode,
        "split": run["split"],
        "status": run["status"],
        "purpose": "dev debugging; no headline answer-quality claims",
        "note": "Citation overlap is exact gold-set overlap, not semantic citation accuracy. "
        "Latencies include caches/retries where recorded; token/cost sums include all "
        "recorded attempts. Orphan-request charges come from the durable ledger; "
        "unobserved orphan token usage/latency is not imputed. "
        "Unknown billing is separate from known provider charges.",
        "cumulative_phase5_uncertain_liability_usd": run[
            "cumulative_phase5_uncertain_liability_usd"
        ],
        "systems": systems,
    }
    write_json(directory / "diagnostics.json", result)
    if run["split"] == "dev":
        paragraphs = {
            p["para_id"]: p["text"]
            for p in map(
                json.loads,
                (root / config.data.paths.processed / "paragraphs.jsonl").read_text().splitlines(),
            )
        }
        fields = [
            "task_id",
            "type",
            "system",
            "question",
            "gold_answer_points",
            "gold_support",
            "answer",
            "abstain",
            "abstain_reason",
            "citations",
            "status",
            "trace_path",
            "gold_paragraphs",
            "cited_paragraphs",
            "review_notes",
        ]
        with (directory / "dev_review.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for (system, task_id), row in sorted(current.items()):
                p, item = row.prediction, items[task_id]
                writer.writerow(
                    {
                        "task_id": task_id,
                        "type": item.type,
                        "system": system,
                        "question": item.question,
                        "gold_answer_points": json.dumps(item.gold_answer_points),
                        "gold_support": json.dumps(item.gold_support),
                        "answer": p.final.answer,
                        "abstain": p.final.abstain,
                        "abstain_reason": p.final.abstain_reason,
                        "citations": json.dumps(p.final.citations),
                        "status": p.status,
                        "trace_path": p.trace_path,
                        "review_notes": "",
                        "gold_paragraphs": json.dumps(
                            {k: paragraphs[k] for k in item.gold_support}
                        ),
                        "cited_paragraphs": json.dumps(
                            {k: paragraphs.get(k, "UNKNOWN ID") for k in p.final.citations}
                        ),
                    }
                )
    return result
