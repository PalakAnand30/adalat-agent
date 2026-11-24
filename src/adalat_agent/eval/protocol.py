"""Frozen datasets, cost preflight and a dev-only settings-selection gate."""

import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from adalat_agent.data.io import sha256_file, write_json
from adalat_agent.retrieval.provenance import content_hash
from adalat_agent.schemas import TestItem

DIRECTORY = Path("results/evaluation")
FREEZE = DIRECTORY / "settings_freeze.json"


def frozen_datasets(root, config):
    manifest = json.loads((root / config.eval.manifest_path).read_text())
    result, hashes = {}, {}
    review_method = manifest.get("testset_review", {}).get("review_method")
    if review_method not in ("human", "ai"):
        raise ValueError("Dataset review provenance is missing")
    for split, key, size in (
        ("dev", "dev_set", config.eval.testset.dev_size),
        ("test", "test_set", config.eval.testset.test_size),
    ):
        path = root / getattr(config.eval.testset, f"{split}_path")
        entry = manifest.get(key, {})
        if entry.get("path") != str(path.relative_to(root)) or not entry.get("sha256"):
            raise ValueError(f"A frozen {split} split with its SHA-256 is required")
        hashes[split] = sha256_file(path)
        if hashes[split] != entry["sha256"]:
            raise ValueError(f"Frozen {split} hash mismatch")
        items = [TestItem.model_validate_json(line) for line in path.read_text().splitlines()]
        if len(items) != size or len({r.id for r in items}) != size:
            raise ValueError(f"Invalid {split} size or duplicate question IDs")
        if any(
            not r.verified or r.split != split or not re.fullmatch(r"[\w.-]+", r.id) for r in items
        ):
            raise ValueError("Every evaluation item must be verified with a safe, unique ID")
        if any(r.verification_method != review_method for r in items):
            raise ValueError("Question verification method differs from dataset review provenance")
        if Counter(r.type for r in items) != {
            kind: size // 4 for kind in config.eval.testset.question_types
        }:
            raise ValueError(f"Unbalanced {split} question types")
        result[split] = items
    if {r.id for r in result["dev"]} & {r.id for r in result["test"]}:
        raise ValueError("Dev/test question IDs overlap")
    if {r.question.casefold().strip() for r in result["dev"]} & {
        r.question.casefold().strip() for r in result["test"]
    }:
        raise ValueError("Dev/test questions overlap")
    return result, hashes, manifest


def protocol_snapshot(root, config, hashes):
    """Include exact code and lockfile, not just a manually incremented prompt label."""
    paths = sorted((root / "src/adalat_agent").rglob("*.py"))
    return {
        "config": config.model_dump(),
        "datasets": hashes,
        "source_sha256": {str(p.relative_to(root)): sha256_file(p) for p in paths},
        "lock_sha256": sha256_file(root / "uv.lock"),
        "corpus_artifacts": {
            str(p.relative_to(root)): sha256_file(p)
            for p in (
                root / config.data.paths.processed / "documents.jsonl",
                root / config.data.paths.processed / "paragraphs.jsonl",
                root / config.data.paths.processed / "citation_links.jsonl",
                root / "results/citation_aliases.jsonl",
                root / "results/corpus_manifest.json",
            )
        },
        "index_pointer": json.loads(
            (root / config.retrieval.index_dir / "current.json").read_text()
        ),
    }


def estimate(config, counts, *, fixture=False):
    """Joint token/cost bound respects both episode and per-call limits.

    Input and output maxima cannot generally occur together. Maximise cost
    under the joint episode-token cap by allocating the dearer tokens first.
    This estimates no cache savings and never reports bounds as measured usage.
    """
    rows = {}
    budget = config.agent.budgets
    for system, count in counts.items():
        spec = config.eval.systems[system]
        model = getattr(config.models, spec.model)
        rates = (model.input_usd_per_million_tokens, model.output_usd_per_million_tokens)
        if None in rates:
            raise ValueError("Verified input/output prices required before evaluation")
        calls = budget.max_steps if spec.kind == "agent" else 1
        inp = min(
            budget.max_total_tokens,
            calls * (model.max_input_tokens or model.context_window),
        )
        out = min(budget.max_total_tokens, calls * budget.max_output_tokens_per_call)
        joint = min(budget.max_total_tokens, inp + out)
        expensive, cheap = sorted(zip(rates, (inp, out), strict=True), reverse=True)
        expensive_tokens = min(joint, expensive[1])
        cost = expensive_tokens * expensive[0] + (joint - expensive_tokens) * cheap[0]
        rows[system] = {
            "episodes": count,
            "max_model_calls": count * calls,
            "max_combined_tokens": count * joint,
            "cost_upper_bound_usd": 0.0 if fixture else count * cost / 1_000_000,
            "model_id": f"fixture-{spec.model}" if fixture else model.model_id,
            "input_usd_per_million_tokens": rates[0],
            "output_usd_per_million_tokens": rates[1],
        }
    return {
        "label": "Conservative bounds, not measured usage; local hardware costs excluded",
        "systems": rows,
        "episodes": sum(r["episodes"] for r in rows.values()),
        "max_model_calls": sum(r["max_model_calls"] for r in rows.values()),
        "max_combined_tokens": sum(r["max_combined_tokens"] for r in rows.values()),
        "cost_upper_bound_usd": sum(r["cost_upper_bound_usd"] for r in rows.values()),
        "phase5_spending_cap_usd": config.eval.max_cost_usd,
    }


def require_settings_freeze(root, snapshot):
    from adalat_agent.eval.runner import checked_run

    path = root / FREEZE
    if not path.exists():
        raise ValueError(
            "Test inference requires freeze-eval-settings after a complete live dev run"
        )
    freeze = json.loads(path.read_text())
    if freeze["protocol_sha256"] != content_hash(snapshot):
        raise ValueError(
            "Code, configuration, corpus or frozen datasets changed after settings freeze"
        )
    dev_path = root / DIRECTORY / "live" / freeze["dev_run"] / "manifest.json"
    if sha256_file(dev_path) != freeze["dev_manifest_sha256"]:
        raise ValueError("The dev run used for settings selection changed after freeze")
    checked_run(root, "live", freeze["dev_run"])
    return freeze


def freeze_settings(root, config, dev_run, rationale):
    from adalat_agent.eval.runner import checked_run

    if not rationale.strip():
        raise ValueError("Document the dev-only settings-selection rationale")
    if Path(dev_run).name != dev_run:
        raise ValueError("Expected a dev run ID")
    path = root / FREEZE
    if path.exists():
        raise ValueError("Evaluation settings are already frozen; refusing to replace them")
    _, hashes, _ = frozen_datasets(root, config)
    snapshot = protocol_snapshot(root, config, hashes)
    if not (root / DIRECTORY / "live" / dev_run / "manifest.json").exists():
        raise ValueError("A live dev run is required; fixtures cannot select evaluation settings")
    run, records = checked_run(root, "live", dev_run)
    if (
        run["split"] != "dev"
        or run["status"] != "complete"
        or set(run["systems"]) != set(config.eval.systems)
        or run["protocol_sha256"] != content_hash(snapshot)
    ):
        raise ValueError(
            "Settings selection requires a complete live S1–S5 dev run with these settings"
        )
    if len(records) < config.eval.testset.dev_size * len(config.eval.systems):
        raise ValueError("Incomplete dev predictions")
    freeze = {
        "frozen_at": datetime.now(UTC).isoformat(),
        "dev_run": dev_run,
        "dev_manifest_sha256": sha256_file(root / DIRECTORY / "live" / dev_run / "manifest.json"),
        "protocol_sha256": content_hash(snapshot),
        "protocol": snapshot,
        "model_readiness": run["model_readiness"],
        "selection_rationale": rationale,
        "selection_data": "dev only; no test answers used",
        "judge_scores": "not trusted until Phase 6 human calibration",
    }
    write_json(path, freeze)
    return freeze
