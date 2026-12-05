"""Offline presentation facts and dev-only latency evidence for the v1.1 review.

No question, gold point, answer or retrieval content is exported by the timing
projection. Frozen test artifacts are hashed for protection, never investigated.
"""

import hashlib
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from adalat_agent.artifacts import artifact_path, historical_name
from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.eval.ledger import read_jsonl

DIRECTORY = Path("results/v1_1/documentation_audit")
ABOUT_DESCRIPTION = (
    "Tool-using legal research agent vs single-shot RAG on Indian Supreme Court judgments, "
    "with a paired, cost-aware evaluation"
)
ABOUT_TOPICS = [
    "rag",
    "llm-agents",
    "legal-nlp",
    "retrieval",
    "evaluation",
    "faiss",
    "bm25",
    "tool-calling",
]


def protect_baseline(root):
    """Tie measured v1.0 files to the tag without displaying their contents."""
    path = root / DIRECTORY / "baseline.json"
    if path.exists():
        snapshot = json.loads(path.read_text())
        for name, digest in snapshot["sha256"].items():
            if sha256_file(artifact_path(root, name)) != digest:
                raise ValueError(f"Protected v1.0 artifact changed: {name}")
        metrics = json.loads((root / "results/metrics.json").read_text())
        optional = {
            "data/testset/test.jsonl": snapshot["sha256"]["results/release/inputs/test.jsonl"],
            "results/judging/scores.jsonl": snapshot["sha256"][
                "results/release/inputs/scores.jsonl"
            ],
        }
        for split, entry in metrics["sources"]["generation_runs"].items():
            optional[f"results/evaluation/live/{entry['run_id']}/predictions.jsonl"] = snapshot[
                "sha256"
            ][f"results/release/inputs/{split}_predictions.jsonl"]
        for name, digest in optional.items():
            if (
                artifact_path(root, name).exists()
                and sha256_file(artifact_path(root, name)) != digest
            ):
                raise ValueError(f"Protected local archive changed: {name}")
        return snapshot
    tagged = subprocess.run(
        ["git", "rev-parse", "v1.0^{commit}"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.strip()
    prefixes = [
        "results/release/inputs",
        "results/metrics.json",
        "results/tables",
        "results/analysis/analysis.json",
        "results/analysis/failure_tags.jsonl",
        "results/analysis/issue_review.json",
        "results/retrieval_sanity",
        "configs",
    ]
    tree = subprocess.run(
        ["git", "ls-tree", "-r", "-z", "v1.0", "--", *map(historical_name, prefixes)],
        cwd=root,
        capture_output=True,
        check=True,
    ).stdout
    hashes = {}
    for row in tree.split(b"\0"):
        if not row:
            continue
        meta, raw_name = row.split(b"\t", 1)
        name = raw_name.decode()
        # Presentation Markdown can change; numerical CSV and all saved inputs cannot.
        if name.startswith("results/tables/") and not name.endswith(".csv"):
            continue
        if name.startswith("results/retrieval_sanity/") and name.endswith(".md"):
            continue
        content = artifact_path(root, name).read_bytes()
        git_digest = hashlib.sha1(
            b"blob " + str(len(content)).encode() + b"\0" + content
        ).hexdigest()
        if git_digest != meta.split()[2].decode():
            raise ValueError(f"Artifact differs from the v1.0 tag: {name}")
        hashes[name] = hashlib.sha256(content).hexdigest()
    snapshot = {
        "tag": "v1.0",
        "commit": tagged,
        "sha256": hashes,
        "policy": "Opaque integrity checks only; no test-level inspection for decisions",
    }
    write_json(path, snapshot)
    return snapshot


def dev_timing_projection(root, metrics):
    """Read dev-only attempts and whitelist timing/transport fields from dev traces."""
    run = metrics["sources"]["generation_runs"]["dev"]["run_id"]
    directory = root / "results/evaluation/live" / run
    result = []
    for record in read_jsonl(directory / "predictions.jsonl"):
        if record["split"] != "dev":
            raise ValueError("Latency investigation accepts dev records only")
        prediction = record["prediction"]
        trace = root / prediction["trace_path"]
        if not trace.resolve().is_relative_to((directory / "traces").resolve()):
            raise ValueError("Dev trace lies outside the dev directory")
        calls = []
        for event in read_jsonl(trace):
            if event["kind"] not in ("model_response", "model_error"):
                continue
            data = event["data"]
            calls.append(
                {
                    "kind": event["kind"],
                    "elapsed_seconds": data["latency_seconds"],
                    "cache_hit": data.get("cache_hit", False),
                    "transport": [
                        {
                            k: t[k]
                            for k in ("attempt", "http_status", "retry_wait_seconds")
                            if k in t
                        }
                        for t in data.get("transport_events", [])
                    ],
                }
            )
        result.append(
            {
                "split": "dev",
                "system": prediction["system_id"],
                "task_id": prediction["task_id"],
                "attempt": record["attempt"],
                "active_seconds": prediction["latency_seconds"],
                "calls": calls,
                "source_trace_sha256": sha256_file(trace),
            }
        )
    return result


def timing_summary(rows):
    if any(r["split"] != "dev" for r in rows):
        raise ValueError("Only dev timing may be investigated")
    result = {}
    for system in ("S1", "S2", "S4"):
        sample = [r for r in rows if r["system"] == system]
        grouped = defaultdict(float)
        for row in sample:
            grouped[row["task_id"]] += row["active_seconds"]
        calls = [c for row in sample for c in row["calls"]]
        transport = [t for c in calls for t in c["transport"]]
        response = sum(c["elapsed_seconds"] for c in calls if c["kind"] == "model_response")
        error = sum(c["elapsed_seconds"] for c in calls if c["kind"] == "model_error")
        waits = sum(t.get("retry_wait_seconds", 0) for t in transport)
        active = sum(r["active_seconds"] for r in sample)
        if waits > response + error + 1e-6 or response + error > active + 1e-6:
            raise ValueError("Timing components do not fit within measured active time")
        result[system] = {
            "questions": len(grouped),
            "attempts": len(sample),
            "active_seconds": active,
            "p50_active_seconds": float(np.quantile(list(grouped.values()), 0.5)),
            "p95_active_seconds": float(np.quantile(list(grouped.values()), 0.95)),
            "response_client_elapsed_seconds": response,
            "error_client_elapsed_seconds": error,
            "recorded_retry_wait_seconds": waits,
            "client_elapsed_excluding_recorded_waits_seconds": response + error - waits,
            "outside_client_elapsed_seconds": active - response - error,
            "cache_response_elapsed_seconds": sum(
                c["elapsed_seconds"] for c in calls if c["cache_hit"]
            ),
            "http_status_counts": dict(Counter(str(t["http_status"]) for t in transport)),
            "observed_retry_wait_values_seconds": sorted(
                {t["retry_wait_seconds"] for t in transport if "retry_wait_seconds" in t}
            ),
            "pure_model_time_seconds": None,
            "timeout_wait_seconds": None,
        }
    return {
        "scope": "dev only; explanatory evidence, not a causal decomposition of test p95",
        "systems": result,
        "limitations": [
            "Client elapsed includes network, provider compute, decoding and explicit retries.",
            "Saved transport events record retry sleep but not separate network/model timings.",
            "Timeout duration cannot be isolated from the saved error timing.",
            "No individual test predictions, retrieval results or gold paragraphs were inspected.",
        ],
    }


def presentation_facts(metrics):
    s4, s2 = (metrics["systems"][s] for s in ("S4", "S2"))
    return {
        "source_metrics_sha256_required": True,
        "rag_correctness_fraction_of_agent": (
            s2["answer_correctness"]["estimate"] / s4["answer_correctness"]["estimate"]
        ),
        "agent_minus_rag_correctness": metrics["paired_differences"]["S4_minus_S2"][
            "answer_correctness"
        ],
        "agent_to_rag_api_cost_ratio": (
            s4["cost_usd_per_task"]["estimate"] / s2["cost_usd_per_task"]["estimate"]
        ),
        "unanswerable_questions": s4["correct_abstention_rate"]["n"],
        "answerable_questions": s4["answer_correctness_answerable"]["n"],
        "systems": {
            s: {
                k: row[k]
                for k in (
                    "answer_correctness",
                    "answer_correctness_answerable",
                    "false_abstention_rate",
                )
            }
            for s, row in metrics["systems"].items()
        },
        "about": {"description": ABOUT_DESCRIPTION, "topics": ABOUT_TOPICS},
        "new_model_calls": 0,
        "new_api_cost_usd": 0,
        "sprint_api_ceiling_usd": 5,
    }


def prepare(root):
    protect_baseline(root)
    metrics = json.loads((root / "results/metrics.json").read_text())
    rows = dev_timing_projection(root, metrics)
    write_jsonl(root / DIRECTORY / "dev_timing.jsonl", rows)
    write_json(root / DIRECTORY / "latency.json", timing_summary(rows))
    facts = presentation_facts(metrics)
    facts["source_metrics_sha256"] = sha256_file(root / "results/metrics.json")
    write_json(root / DIRECTORY / "facts.json", facts)
    return facts


def check(root):
    protect_baseline(root)
    metrics = json.loads((root / "results/metrics.json").read_text())
    facts = json.loads((root / DIRECTORY / "facts.json").read_text())
    expected = presentation_facts(metrics)
    expected["source_metrics_sha256"] = sha256_file(root / "results/metrics.json")
    if facts != expected:
        raise ValueError("Saved presentation facts disagree with v1.0 metrics")
    latency = timing_summary(read_jsonl(root / DIRECTORY / "dev_timing.jsonl"))
    if latency != json.loads((root / DIRECTORY / "latency.json").read_text()):
        raise ValueError("Dev timing summary does not reproduce")
    return facts, latency


def takeaway(facts):
    delta = facts["agent_minus_rag_correctness"]
    if delta["ci_low"] <= 0 <= delta["ci_high"]:
        conclusion = "the paired correctness interval does not establish an overall agent advantage"
    elif delta["ci_low"] > 0:
        conclusion = "the paired correctness interval favors the agent"
    else:
        conclusion = "the paired correctness interval favors RAG"
    return (
        "On this corpus, single-shot RAG achieved "
        f"{facts['rag_correctness_fraction_of_agent'] * 100:.1f}% of the API agent's overall "
        f"correctness at about 1/{facts['agent_to_rag_api_cost_ratio']:.1f} of its API cost; "
        f"{conclusion}."
    )


def latency_footnote(metrics):
    values = []
    for system in ("S1", "S2", "S4"):
        row = metrics["systems"][system]
        values.append(
            f"{system}: p50 {row['latency_p50_seconds']['estimate']:.2f}s, "
            f"p95 {row['latency_p95_seconds']['estimate']:.2f}s"
        )
    return (
        "**Latency note.** " + "; ".join(values) + ". A logical model call can contain "
        "multiple HTTP attempts and rate-limit sleeps. Quota waits and retries dominate "
        "the long-tail latency observed in saved dev traces. Reported active p95 includes "
        "in-call retry waits and earlier failed attempts, while excluding idle gaps and "
        "separately logged external quota queues. It is not pure model compute time. "
        "Saved records cannot fully separate network, model compute and timeout durations "
        "or decompose individual test p95 values. "
        "See the [latency review](results/v1_1/documentation_audit/latency_review.md)."
    )


def render_review(root, metrics, facts, latency):
    """Readable outputs use only saved aggregate facts and dev timing metadata."""
    from .evaluation_report import markdown

    rows = []
    for system, value in latency["systems"].items():
        rows.append(
            [
                system,
                value["questions"],
                value["attempts"],
                f"{value['active_seconds']:.3f}",
                f"{value['response_client_elapsed_seconds']:.3f}",
                f"{value['error_client_elapsed_seconds']:.3f}",
                f"{value['recorded_retry_wait_seconds']:.3f}",
                f"{value['client_elapsed_excluding_recorded_waits_seconds']:.3f}",
                f"{value['outside_client_elapsed_seconds']:.3f}",
            ]
        )
    review = (
        "# Latency review: saved dev timing only\n\n"
        "The published p95 is active time accumulated across all saved attempts for each "
        "question. A single logical API call is not necessarily a single HTTP request: "
        "the client can retry rejected requests and sleep between them.\n\n"
        + latency_footnote(metrics).replace(
            "(results/v1_1/documentation_audit/latency_review.md)", "(latency.json)"
        )
        + "\n\n## Recorded dev timing components\n\n"
        + markdown(
            [
                "System",
                "Dev questions",
                "Attempts",
                "Active total (s)",
                "Response client time (s)",
                "Error client time (s)",
                "Recorded 429 sleep (s)",
                "Client time excluding sleep (s)",
                "Time outside client (s)",
            ],
            rows,
        )
        + "\nResponse and error client times sum to total measured client time. "
        "Recorded sleep is already included in those times, so it must not be added again. "
        "Client time excluding recorded sleep bundles network, provider/model compute, "
        "decoding and cache access; it is **not pure model time**. Time outside the client "
        "includes retrieval, validation, tools and controller overhead.\n\n"
        "## What cannot be concluded\n\n"
        + "\n".join("- " + note for note in latency["limitations"])
        + "\n\nThe original test aggregate is reproduced without changing the measurement. "
        "This review uses dev transport metadata to establish the retry mechanism; it "
        "does not inspect test answers, test retrieval or test gold, and does not establish "
        "a causal decomposition for test-tail latency.\n"
    )
    (root / DIRECTORY / "latency_review.md").write_text(review, encoding="utf-8")
    report = (
        "# Documentation review: no new experiments\n\n" + takeaway(facts) + "\n\n"
        "The published evaluation is preserved under the local `v1.0` tag. Numerical "
        "inputs, scores, configurations and existing numerical CSV tables retain their "
        "recorded hashes. New explanatory facts and dev-only latency evidence are stored "
        "separately. No new inference, retrieval tuning or test evaluation was performed.\n\n"
        "The concise README shows both overall and answerable-only correctness, names "
        "over-abstention, and links detailed tables and latency limitations in the report. "
        "The frozen test set remains protected.\n\n"
        "## GitHub About text (prepared only)\n\n"
        "Description:\n\n> "
        + facts["about"]["description"]
        + "\n\nTopics:\n\n"
        + ", ".join(f"`{x}`" for x in facts["about"]["topics"])
        + "\n\nNo remote metadata was changed and no commit or tag was pushed. "
        "Editing the About box requires separate authorization.\n\n"
        "## Verification and next action\n\n"
        "The required lint, full test suite and publication reproducibility checks must "
        "pass before the local conventional commit. See the completion record for their "
        "saved results. Stop here; retrieval investigation requires an explicit request "
        "to continue to Phase B. "
        f"The sprint API ceiling is USD {facts['sprint_api_ceiling_usd']:g}; "
        "no API funds were used.\n"
    )
    (root / DIRECTORY / "report.md").write_text(report, encoding="utf-8")
