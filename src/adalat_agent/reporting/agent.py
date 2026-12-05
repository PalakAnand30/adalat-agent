"""Reproduce plumbing-check tables without models, credentials, or the corpus."""

import json
from collections import Counter
from pathlib import Path

from adalat_agent.artifacts import artifact_path
from adalat_agent.data.io import sha256_file, write_json
from adalat_agent.schemas import Prediction

BEGIN = "<!-- BEGIN GENERATED AGENT SMOKE -->"
END = "<!-- END GENERATED AGENT SMOKE -->"
DIRECTORY = Path("results/agent_smoke")


def load_run(root: Path, mode: str):
    pointer = root / DIRECTORY / f"latest_{mode}.json"
    if not pointer.exists():
        return None, []
    saved = json.loads(pointer.read_text())
    manifest = json.loads(artifact_path(root, saved["manifest_path"]).read_text())
    predictions = artifact_path(root, saved["predictions_path"])
    if manifest["mode"] != mode or manifest["status"] not in ("complete", "partial"):
        raise ValueError("Unfinished or mismatched smoke manifest")
    if (
        sha256_file(predictions) != manifest["predictions_sha256"]
        or sha256_file(root / DIRECTORY / "questions.jsonl") != manifest["questions_sha256"]
    ):
        raise ValueError("Smoke predictions or provisional questions changed")
    rows = [Prediction.model_validate_json(line) for line in predictions.read_text().splitlines()]
    if len(rows) != manifest["prediction_count"] or len(
        {(r.task_id, r.system_id) for r in rows}
    ) != len(rows):
        raise ValueError("Smoke prediction count or identities differ")
    for path, digest in manifest["traces_sha256"].items():
        if sha256_file(artifact_path(root, path)) != digest:
            raise ValueError("Smoke trace changed")
    if {r.trace_path for r in rows} != set(manifest["traces_sha256"]):
        raise ValueError("Smoke predictions and traces differ")
    return manifest, rows


def report_agent(root: Path) -> str:
    fixture, fixture_rows = load_run(root, "fixture")
    live, live_rows = load_run(root, "live")
    if fixture is None and live is None:
        raise ValueError("No saved agent smoke runs")
    table = [
        "| System | Fixture episodes | Live episodes | Abstentions | Warnings | Live statuses |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    usage = [
        "| System | Input tokens | Output tokens | Estimated new-call USD | Mean seconds |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    summary = {
        "purpose": "provisional dev plumbing check; no answer-quality scoring",
        "systems": {},
    }
    for system in ("S1", "S2", "S3", "S4", "S5"):
        scripted = [r for r in fixture_rows if r.system_id == system]
        real = [r for r in live_rows if r.system_id == system]
        statuses = dict(sorted(Counter(r.status for r in real).items()))
        status_text = ", ".join(f"{name}: {count}" for name, count in statuses.items()) or "not run"
        warning_count = (
            sum(bool(r.citation_format_warnings) for r in real)
            if real and all("citation_format_warnings" in r.model_fields_set for r in real)
            else None
        )
        table.append(
            f"| {system} | {len(scripted) if scripted else 'not run'} | "
            f"{len(real) if real else 'not run'} | "
            f"{sum(r.final.abstain for r in real) if real else 'not run'} | "
            f"{warning_count if warning_count is not None else 'not run'} | "
            f"{status_text} |"
        )
        record = {
            "fixture_episodes": len(scripted),
            "live_episodes": len(real),
            "live_statuses": statuses,
        }
        if real:
            record.update(
                input_tokens=sum(r.input_tokens for r in real),
                output_tokens=sum(r.output_tokens for r in real),
                estimated_new_call_usd=sum(r.charged_cost_usd for r in real),
                mean_latency_seconds=sum(r.latency_seconds for r in real) / len(real),
                cache_hits=sum(r.cache_hits for r in real),
                abstentions=sum(r.final.abstain for r in real),
                usage_complete=all(r.usage_complete for r in real),
                citation_format_warning_episodes=warning_count,
            )
            suffix = "" if record["usage_complete"] else " (incomplete)"
            usage.append(
                f"| {system} | {record['input_tokens']}{suffix} | "
                f"{record['output_tokens']}{suffix} | "
                f"${record['estimated_new_call_usd']:.6f}{suffix} | "
                f"{record['mean_latency_seconds']:.3f} |"
            )
        else:
            usage.append(f"| {system} | not run | not run | not run | not run |")
        summary["systems"][system] = record
    summary["live_skipped_systems"] = live.get("skipped_systems", {}) if live else {}
    summary["live_contracts_passed"] = live.get("contracts_passed") if live else None
    summary["live_all_episodes_finished"] = live.get("checks_passed") if live else None
    history = []
    for path in sorted((root / DIRECTORY).glob("*/*/manifest.json")):
        run = json.loads(path.read_text())
        history.append(
            {
                "manifest_path": str(path.relative_to(root)),
                "run_id": run["run_id"],
                "mode": run["mode"],
                "status": run["status"],
                "known_charges_usd": run.get("known_charges_usd"),
                "uncertain_cost_liability_usd": run.get("uncertain_cost_liability_usd"),
            }
        )
    write_json(root / DIRECTORY / "history.json", {"runs": history})
    table_text = "\n".join(table) + "\n"
    report = (
        "# Phase 3 provisional dev smoke check\n\n"
        + table_text
        + "\n"
        + "\n".join(usage)
        + "\n\nScripted fixtures execute contracts without model inference. "
        "Live episodes use unverified provisional dev questions. Finished means a valid "
        "terminal answer or abstention, not a correct legal answer. No answer-quality "
        "metrics or confidence intervals are inferred from these checks. "
        "Warnings count inline/reference-list differences while preserving original answers. "
        "Provider token counts determine published-rate cost estimates, excluding local "
        "hardware costs and account discounts. Cache hits incur no new-call charge. "
        "Standard input rates are applied to all input tokens; provider prefix-cache "
        "discounts are not included in these list-price estimates. "
        "Mean episode latency includes retrieval, cache access and rate-limit waits. "
        "Retrieval-index/embedding-model setup is recorded separately; local LLM "
        "loading, when required, remains inside request latency.\n"
    )
    if live:
        report += (
            "\nPlumbing contracts: "
            + (str(live["contracts_passed"]) if "contracts_passed" in live else "not assessed")
            + ". Each requested episode must have measured usage within configured caps, "
            "with at least one normal model finish per system. Recorded budget and "
            "validation guard exits are supported outcomes, not successful answers. "
            "Provider/tool failures do not pass this check.\n"
        )
        report += "\nLive run: `" + live["run_id"] + "`.\n"
        for system, reason in summary["live_skipped_systems"].items():
            report += f"\n{system}: not run — {reason}.\n"
        liability = live["uncertain_cost_liability_usd"]
        report += f"\nUnknown-billing reservation liability: ${liability:.6f}.\n"
    write_json(root / DIRECTORY / "summary.json", summary)
    (root / DIRECTORY / "table.md").write_text(table_text)
    (root / DIRECTORY / "report.md").write_text(report)
    readme = root / "README.md"
    original = readme.read_text()
    if original.count(BEGIN) != 1 or original.count(END) != 1:
        raise ValueError("README needs one pair of agent smoke markers")
    prefix, rest = original.split(BEGIN)
    _, suffix = rest.split(END)
    readme.write_text(prefix + BEGIN + "\n" + table_text + END + suffix)
    return table_text
