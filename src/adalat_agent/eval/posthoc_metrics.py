"""Question-level post-hoc metrics with the same denominators as the original study."""

from collections import defaultdict

import numpy as np

from adalat_agent.eval.judging import (
    source_pieces,
    validate_coverage,
    validate_support,
)
from adalat_agent.eval.metrics import aggregate, citation_overlap


def verify_score(item, p, score, paragraphs):
    coverage = validate_coverage({"points": score["points"], "claims": score["claims"]}, item, p)
    factual = [c for c in coverage.claims if c.factual]
    validate_support({"support": score["factual_support"]}, factual, source_pieces(p, paragraphs))
    expected = sum(coverage.points) / len(coverage.points)
    faith = (
        sum(d["supported"] for d in score["factual_support"]) / len(factual) if factual else None
    )
    if score["correctness"] != expected or score["faithfulness"] != faith:
        raise ValueError("Saved scalar scores disagree with their fixed judge decisions")


def question_rows(items, predicted, scores, history, events, ledger):
    attempts = defaultdict(list)
    for row in history:
        p = row["prediction"]
        attempts[p["system_id"], p["task_id"]].append(p)
    requests = {}
    for event in ledger:
        key = event["reservation_id"]
        if event["event"] == "reserve":
            requests[key] = {**event, "outcome": "pending", "actual": 0}
        else:
            requests[key].update(outcome=event["event"], actual=event.get("actual", 0))
    result = []
    for (system, task), p in sorted(predicted.items()):
        item, score = items[task], scores[f"test:{system}:{task}"]
        para = citation_overlap(p.final.citations, item.gold_support)
        doc = citation_overlap(
            [x.split("#p")[0] for x in p.final.citations],
            [x.split("#p")[0] for x in item.gold_support],
        )
        charges = [
            r
            for r in requests.values()
            if r.get("context", {}).get("phase") == "C"
            and r["context"].get("stage") == "generation"
            and r["context"].get("system_id") == system
            and r["context"].get("task_id") == task
        ]
        recorded = attempts[system, task]
        external_wait = sum(
            t.get("seconds", 0)
            for a in recorded
            for e in events[a["trace_path"]]
            if e["kind"] == "model_response"
            for t in e["data"].get("transport_events", [])
            if t.get("event") == "external_quota_wait"
        )
        result.append(
            {
                "key": f"test:{system}:{task}",
                "task_id": task,
                "split": "test",
                "system": system,
                "type": item.type,
                "answerable": item.answerable,
                "answer_correctness": score["correctness"],
                "faithfulness": score["faithfulness"],
                "factual_claims": len(score["factual_support"]),
                "citation_precision": para["precision"],
                "citation_recall": para["recall"],
                "document_citation_precision": doc["precision"],
                "document_citation_recall": doc["recall"],
                "abstain": p.final.abstain,
                "status": p.status,
                "mean_steps": p.model_calls,
                "tool_calls": p.tool_calls,
                "valid_tool_calls": p.valid_tool_calls,
                "repeated_calls": p.repeated_tool_calls,
                "budget_exhausted_rate": int(p.status == "budget_exhausted"),
                "cost_usd_per_task": sum(r["actual"] for r in charges if r["outcome"] == "settle"),
                "uncertain_cost_usd": sum(
                    r["amount"] for r in charges if r["outcome"] in ("pending", "uncertain")
                ),
                "nominal_latest_trajectory_usd": p.nominal_cost_usd,
                "tokens_in_per_task": p.input_tokens,
                "tokens_out_per_task": p.output_tokens,
                "active_seconds": max(
                    0, sum(a["latency_seconds"] for a in recorded) - external_wait
                ),
                "external_quota_queue_seconds": external_wait,
                "attempts": len(recorded),
                "historical_usage_complete": all(a["usage_complete"] for a in recorded),
                "trace_path": p.trace_path,
            }
        )
    return result


def headline(rows):
    return {
        s: aggregate([r for r in rows if r["system"] == s])
        for s in sorted({r["system"] for r in rows})
    }


def paired_delta(left, right, metric, *, seed=42, resamples=1000):
    """Resample shared question IDs; quantiles and validity ratios stay paired too."""
    a, b = ({r["task_id"]: r for r in rows} for rows in (left, right))
    if set(a) != set(b):
        raise ValueError("Paired versions require identical question IDs")
    ids = sorted(a)
    field = metric
    statistic = "mean"
    if metric == "answer_correctness_answerable":
        field = "answer_correctness"
    if metric in (
        "answer_correctness_answerable",
        "false_abstention_rate",
        "citation_precision",
        "citation_recall",
        "document_citation_precision",
        "document_citation_recall",
    ):
        ids = [q for q in ids if a[q]["answerable"] and b[q]["answerable"]]
    if metric == "correct_abstention_rate":
        ids = [q for q in ids if not a[q]["answerable"] and not b[q]["answerable"]]
    if metric in ("false_abstention_rate", "correct_abstention_rate"):
        field = "abstain"
    if metric.startswith("latency_"):
        field, statistic = "active_seconds", metric.split("_")[1]
    if metric == "tool_call_validity":
        statistic = "ratio"
    else:
        ids = [q for q in ids if a[q][field] is not None and b[q][field] is not None]
    empty = {"estimate": None, "ci_low": None, "ci_high": None, "n": len(ids)}
    if not ids:
        return empty
    indices = np.random.default_rng(seed).integers(0, len(ids), (resamples, len(ids)))

    def values(rows):
        if statistic == "ratio":
            numerator = np.array([rows[q]["valid_tool_calls"] for q in ids], dtype=float)
            denominator = np.array([rows[q]["tool_calls"] for q in ids], dtype=float)
            if denominator.sum() == 0:
                return None, None
            den = denominator[indices].sum(axis=1)
            samples = np.divide(
                numerator[indices].sum(axis=1), den, out=np.full(resamples, np.nan), where=den > 0
            )
            return numerator.sum() / denominator.sum(), samples
        array = np.array([rows[q][field] for q in ids], dtype=float)
        if statistic == "mean":
            return array.mean(), array[indices].mean(axis=1)
        quantile = 0.5 if statistic == "p50" else 0.95
        return np.quantile(array, quantile), np.quantile(array[indices], quantile, axis=1)

    estimate_a, sample_a = values(a)
    estimate_b, sample_b = values(b)
    if estimate_a is None or estimate_b is None:
        return empty
    differences = sample_a - sample_b
    differences = differences[np.isfinite(differences)]
    low, high = np.quantile(differences, [0.025, 0.975])
    return {
        "estimate": float(estimate_a - estimate_b),
        "ci_low": float(low),
        "ci_high": float(high),
        "n": len(ids),
    }
