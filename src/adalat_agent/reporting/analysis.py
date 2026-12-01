"""Phase 7 reads sealed predictions/scores; it never reruns or retunes a system."""

import json
import platform
import subprocess
from collections import Counter
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.eval.failures import (
    CAUSES,
    POLICY,
    automatic_label,
    export_review,
    import_review,
    review_context,
)
from adalat_agent.eval.metrics import interval
from adalat_agent.eval.phase6 import inputs, scores

DIRECTORY = Path("results/phase7")
AGENTS = ("S3", "S4", "S5")
PAIRS = (("S4", "S2"), ("S3", "S4"), ("S4", "S5"), ("S4", "S1"))
MEASURES = ("answer_correctness", "citation_precision", "citation_recall", "faithfulness")


def provenance(root):
    def git(*args):
        result = subprocess.run(["git", *args], cwd=root, text=True, capture_output=True)
        return result.stdout.strip() if result.returncode == 0 else None

    status = git("status", "--porcelain")
    return {
        "git_commit": git("rev-parse", "HEAD"),
        "git_dirty": bool(status) if status is not None else None,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "dependencies": {
            name: version(name) for name in ("numpy", "pandas", "matplotlib", "pydantic")
        },
    }


def load_inputs(root, config):
    """Verify the preceding checkpoint, not equality with later analysis source."""
    complete = json.loads((root / "results/phase6/completion.json").read_text())
    if complete["status"] != "complete_under_owner_authorized_ai_review":
        raise ValueError("Phase 6 is not complete")
    for name, digest in complete["artifacts"].items():
        if sha256_file(root / name) != digest:
            raise ValueError(f"Sealed Phase 6 artifact changed: {name}")
    manifest = json.loads((root / "results/phase6/manifest.json").read_text())
    for name, digest in manifest["protocol"]["source_sha256"].items():
        if sha256_file(root / "results/phase6/source_archive" / name) != digest:
            raise ValueError("Historical judge source archive changed")
    rows, paragraphs, hashes, _, _ = inputs(root, config)
    judged = scores(root, manifest)
    metrics = json.loads((root / "results/metrics.json").read_text())
    question_rows = [
        json.loads(line)
        for line in (root / "results/phase6/question_metrics.jsonl").read_text().splitlines()
    ]
    if len(question_rows) != len(rows) or {r["key"] for r in question_rows} != set(rows):
        raise ValueError("Question metrics do not cover the saved evaluation exactly")
    if set(rows) != set(judged) or len(rows) != complete["scored_answers"]:
        raise ValueError("Saved scores are incomplete")
    if hashes != complete["dataset_hashes"] or hashes != metrics["dataset_hashes"]:
        raise ValueError("Frozen dataset hashes differ")
    for row in question_rows:
        if (
            row["answer_correctness"] != judged[row["key"]]["correctness"]
            or row["faithfulness"] != judged[row["key"]]["faithfulness"]
        ):
            raise ValueError("Question metrics disagree with sealed judge decisions")
    return rows, paragraphs, judged, metrics, question_rows


def diagnostics(prediction, events):
    calls = Counter(
        e["data"]["name"]
        for e in events
        if e["kind"] == "tool_call" and e["data"].get("source") != "controller"
    )
    results = Counter(e["data"]["name"] for e in events if e["kind"] == "tool_result")
    return {
        "model_tool_calls": dict(calls),
        "successful_tool_results": dict(results),
        "citation_tool_used": results["get_citations"] > 0,
        "citation_tool_results": results["get_citations"],
        "truncated_results": sum(
            bool(e["data"].get("truncated"))
            for e in events
            if e["kind"] in ("tool_result", "retrieval_context")
        ),
        "malformed_tool_calls": prediction.malformed_tool_calls,
    }


def prepare(root, config):
    rows, paragraphs, judged, metrics, question_rows = load_inputs(root, config)
    labels, contexts, traces, trajectory = {}, {}, {}, {}
    for identifier, (item, prediction) in sorted(rows.items()):
        if prediction.system_id not in AGENTS:
            continue
        events = [
            json.loads(line) for line in (root / prediction.trace_path).read_text().splitlines()
        ]
        traces[identifier] = events
        trajectory[identifier] = diagnostics(prediction, events)
        decision = automatic_label(item, prediction, judged[identifier])
        labels[identifier] = {
            "key": identifier,
            "split": item.split,
            "system": prediction.system_id,
            "type": item.type,
            **decision,
        }
        if decision["method"] == "ai_review_required":
            contexts[identifier] = review_context(
                identifier, item, prediction, judged[identifier], paragraphs, events
            )
    export_review(root / "review/failure_review.csv", contexts)
    summary = {
        "schema_version": "phase7-preparation-v1",
        "policy": POLICY,
        "agent_answers": len(labels),
        "failed_answers": sum(r["failed"] for r in labels.values()),
        "automatic_labels": sum(r["method"] == "trace_rule" for r in labels.values()),
        "ai_adjudications_required": len(contexts),
        "review_export_sha256": sha256_file(root / "review/failure_review.csv"),
        "new_api_calls": 0,
    }
    write_json(root / DIRECTORY / "preparation.json", summary)
    return rows, judged, metrics, question_rows, labels, contexts, traces, trajectory


def paired(rows, a, b, metric):
    # No gold citation denominator exists for unanswerable questions. Keep the
    # paired precision cohort aligned with the answerable-only headline table.
    if metric in ("citation_precision", "citation_recall"):
        rows = [r for r in rows if r["answerable"]]
    left = {r["task_id"]: r[metric] for r in rows if r["system"] == a}
    right = {r["task_id"]: r[metric] for r in rows if r["system"] == b}
    if set(left) != set(right):
        raise ValueError("Paired comparisons require the same question IDs")
    return interval(
        [left[k] - right[k] for k in sorted(left) if left[k] is not None and right[k] is not None]
    )


def select_examples(labels, limit=3):
    """Prefer test examples and varied systems; use labelled dev examples if scarce."""
    selected = {}
    for cause in CAUSES:
        candidates = sorted(
            [r for r in labels.values() if r["primary_cause"] == cause],
            key=lambda r: (r["split"] != "test", r["system"], r["key"]),
        )
        chosen = []
        # First show different systems, then different questions where possible.
        for row in candidates:
            if row["system"] not in {r["system"] for r in chosen}:
                chosen.append(row)
                if len(chosen) == limit:
                    break
        for row in candidates:
            if len(chosen) == limit:
                break
            if row not in chosen and row["key"].split(":", 2)[2] not in {
                r["key"].split(":", 2)[2] for r in chosen
            }:
                chosen.append(row)
        for row in candidates:
            if len(chosen) == limit:
                break
            if row not in chosen:
                chosen.append(row)
        selected[cause] = [r["key"] for r in chosen]
    return selected


def build(root, config):
    from .phase7_charts import charts
    from .phase7_report import error_examples, render

    rows, judged, metrics, question_rows, labels, contexts, traces, trajectory = prepare(
        root, config
    )
    adjudicated = import_review(root / "review/failure_review_done.csv", contexts)
    for identifier, review in adjudicated.items():
        labels[identifier].update(
            primary_cause=review["primary_cause"],
            method="ai_judge",
            rationale=review["review_notes"],
            reviewer=review["reviewer"],
            evidence_quotes=review["evidence_quotes"],
            benchmark_or_judge_issue=review["benchmark_or_judge_issue"],
        )
    if any(r["failed"] != (r["primary_cause"] in CAUSES) for r in labels.values()):
        raise ValueError("Each failed agent answer must have exactly one primary cause")
    test = [r for r in question_rows if r["split"] == "test"]
    counts, exposure = {}, {}
    for split in ("dev", "test"):
        counts[split], exposure[split] = {}, {}
        for system in AGENTS:
            sample = [r for r in labels.values() if r["split"] == split and r["system"] == system]
            counts[split][system] = {
                "n_questions": len(sample),
                "n_failed": sum(r["failed"] for r in sample),
                "categories": {
                    cause: {
                        "count": sum(r["primary_cause"] == cause for r in sample),
                        "rate": interval([int(r["primary_cause"] == cause) for r in sample]),
                    }
                    for cause in CAUSES
                },
            }
            t = [trajectory[r["key"]] for r in sample]
            exposure[split][system] = {
                "citation_tool_episode_count": sum(r["citation_tool_used"] for r in t),
                "citation_tool_results": sum(r["citation_tool_results"] for r in t),
                "citation_tool_episode_rate": interval([int(r["citation_tool_used"]) for r in t]),
                "truncated_results": sum(r["truncated_results"] for r in t),
                "malformed_tool_calls": sum(r["malformed_tool_calls"] for r in t),
                "primary_label_methods": dict(Counter(r["method"] for r in sample)),
            }
    comparisons = {
        a + "_minus_" + b: {metric: paired(test, a, b, metric) for metric in MEASURES}
        for a, b in PAIRS
    }
    by_type = {
        t: {
            a + "_minus_" + b: {
                metric: paired([r for r in test if r["type"] == t], a, b, metric)
                for metric in MEASURES
            }
            for a, b in PAIRS
        }
        for t in metrics["by_question_type"]
    }
    retrieval_path = root / "results/retrieval_sanity/metrics.json"
    retrieval = json.loads(retrieval_path.read_text())
    for name in ("predictions", "queries"):
        if sha256_file(root / retrieval[name + "_path"]) != retrieval[name + "_sha256"]:
            raise ValueError("Retrieval diagnostic source changed")
    examples = select_examples(labels)
    system_models = {}
    for system in metrics["systems"]:
        identities = {
            (p.model_id, p.revision, p.prompt_version)
            for _, p in rows.values()
            if p.system_id == system
        }
        if len(identities) != 1:
            raise ValueError("System model identities differ across saved predictions")
        model, revision, prompt = identities.pop()
        system_models[system] = {
            "model_id": model,
            "revision": revision,
            "prompt_version": prompt,
            "kind": config.eval.systems[system].kind,
            "disabled_tools": config.eval.systems[system].disabled_tools,
        }
    result = {
        "schema_version": "phase7-v1",
        "status": "complete_ai_review_analysis",
        "phase6_metrics_sha256": sha256_file(root / "results/metrics.json"),
        "human_verified": False,
        "new_api_calls": 0,
        "failure_policy": POLICY,
        "bootstrap": metrics["bootstrap"],
        "dataset_hashes": metrics["dataset_hashes"],
        "failure_counts": counts,
        "system_models": system_models,
        "trajectory_diagnostics": exposure,
        "paired_differences": comparisons,
        "paired_by_question_type": by_type,
        "examples": examples,
        "ai_failure_adjudications": len(adjudicated),
        "benchmark_or_judge_issue_flags": sum(
            r.get("benchmark_or_judge_issue", False) for r in labels.values()
        ),
        "benchmark_or_judge_issue_flags_by_split": {
            split: sum(
                r.get("benchmark_or_judge_issue", False)
                for r in labels.values()
                if r["split"] == split
            )
            for split in ("dev", "test")
        },
        "analysis_notes": [
            "Phase 6 metrics are preserved byte for byte. Phase 7 recomputes paired "
            "citation precision on answerable questions only, matching headline citation "
            "precision; the historical Phase 6 paired precision included zero-valued "
            "unanswerable rows. Correctness comparisons are unchanged.",
            "Semantic failure adjudication is by Codex AI with saved contexts and verbatim "
            "evidence, not new Groq calls. Cause labels and issue flags are not human-validated.",
        ],
        "review_sha256": sha256_file(root / "review/failure_review_done.csv") if contexts else None,
        "retrieval_diagnostic_sha256": sha256_file(retrieval_path),
        "failure_policy_notes": [
            "A failure is incomplete gold-point coverage, unsupported factual claims, wrong "
            "abstention flag, or a non-finished terminal status; partial credit counts as failure.",
            "Precedence: terminal budget, terminal execution/validation error, failure to abstain "
            "on unanswerable, right-answer/wrong-citation signal, no gold discovered, visible "
            "gold not expanded by reading, then abstention despite gold read. AI adjudicates rest.",
            "Retrieval/reading labels use visible paragraph IDs from the latest terminal trace, "
            "including direct reads. Raw truncated-away results are not counted as seen.",
            "Gold overlap is strict; alternate supporting evidence, adequate search snippets "
            "and partially truncated reads can make these rules imperfect causal proxies.",
            "Recovered malformed calls alone do not establish tool_error; terminal failures do.",
            "An incomplete unanswerable explanation can fail point coverage despite a correct "
            "abstention flag. AI primary-cause labels are not human-validated causal truth.",
        ],
    }
    write_jsonl(root / DIRECTORY / "failure_tags.jsonl", list(labels.values()))
    write_json(
        root / DIRECTORY / "issue_review.json",
        [
            {"context": contexts[k], "adjudication": adjudicated[k]}
            for k in sorted(contexts)
            if adjudicated[k]["benchmark_or_judge_issue"]
        ],
    )
    write_json(root / DIRECTORY / "analysis.json", result)
    # Render from saved numerical artifacts, never hand-enter findings numbers.
    saved = json.loads((root / DIRECTORY / "analysis.json").read_text())
    render(root, metrics, saved, retrieval)
    error_examples(root, rows, judged, labels, traces, saved)
    charts(root, metrics, saved)
    output_paths = [
        root / "results/report.md",
        root / "results/error_examples.md",
        root / "README.md",
    ]
    output_paths += sorted((root / "results/tables").glob("*"))
    output_paths += sorted((root / "results/charts").glob("*"))
    output_paths += sorted((root / "results/error_traces").rglob("*.json"))
    output_paths += [root / DIRECTORY / "analysis.json", root / DIRECTORY / "failure_tags.jsonl"]
    output_paths += [root / DIRECTORY / "findings.md"]
    output_paths += [root / DIRECTORY / "issue_review.json"]
    source_paths = sorted((root / "src/adalat_agent").rglob("*.py"))
    source_paths += [root / "uv.lock", root / "pyproject.toml"]
    manifest = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "phase": 7,
        "status": "complete_ai_review_analysis",
        "new_api_calls": 0,
        "human_verified": False,
        "dataset_hashes": metrics["dataset_hashes"],
        "base_completion_sha256": sha256_file(root / "results/phase6/completion.json"),
        "source_sha256": {str(p.relative_to(root)): sha256_file(p) for p in source_paths},
        "runtime": provenance(root),
        "outputs": {str(p.relative_to(root)): sha256_file(p) for p in output_paths},
    }
    manifest_path = root / DIRECTORY / "manifest.json"
    if manifest_path.exists():
        previous = json.loads(manifest_path.read_text())
        # A deterministic rebuild is the same reporting run. Preserve its
        # timestamp so completion hashes remain valid after offline replay.
        if {k: v for k, v in previous.items() if k != "recorded_at"} == {
            k: v for k, v in manifest.items() if k != "recorded_at"
        }:
            manifest["recorded_at"] = previous["recorded_at"]
    write_json(manifest_path, manifest)
    return result
