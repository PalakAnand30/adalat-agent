"""Agreement against a blind, explicitly AI-authored dev reference.

AI–AI agreement does not establish accuracy against independent human labels.
No human score is synthesized or relabelled as an owner's attestation.
"""

import csv
import json
from datetime import UTC, datetime

import numpy as np

from adalat_agent.data.io import sha256_file, write_json

from .test_evaluation import DIRECTORY, MANIFEST, prepare, scores


def agreement(reference, predicted):
    a, b = np.asarray(reference, dtype=int), np.asarray(predicted, dtype=int)
    if a.shape != b.shape or a.ndim != 1 or not len(a):
        return {"accuracy": None, "kappa": None, "n": 0}
    if not np.isin(a, [0, 1]).all() or not np.isin(b, [0, 1]).all():
        raise ValueError("Agreement requires paired binary labels")
    accuracy = float(np.mean(a == b))
    expected = float(a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean()))
    kappa = (accuracy - expected) / (1 - expected) if expected < 1 else None
    return {"accuracy": accuracy, "kappa": kappa, "n": len(a)}


def agreement_ci(groups, *, seed=42, resamples=1000):
    if not groups:
        return agreement([], [])
    a = [v for x, _ in groups.values() for v in x]
    b = [v for _, y in groups.values() for v in y]
    result = agreement(a, b)
    rng = np.random.default_rng(seed)
    keys = list(groups)
    estimates = {"accuracy": [], "kappa": []}
    for _ in range(resamples):
        draw = rng.integers(0, len(keys), len(keys))
        x = [v for i in draw for v in groups[keys[i]][0]]
        y = [v for i in draw for v in groups[keys[i]][1]]
        values = agreement(x, y)
        for field in estimates:
            if values[field] is not None:
                estimates[field].append(values[field])
    for field, values in estimates.items():
        result[field + "_ci95"] = np.quantile(values, [0.025, 0.975]).tolist() if values else None
        result[field + "_valid_resamples"] = len(values)
    result["bootstrap_unit"] = "dev question; all sampled system answers retained together"
    return result


def binary_list(value, length):
    labels = json.loads(value)
    if not isinstance(labels, list) or len(labels) != length:
        raise ValueError("Reference label length differs from gold/claim count")
    if any(type(v) is not int or v not in (0, 1) for v in labels):
        raise ValueError("Reference scores must be JSON arrays containing only 0 or 1")
    return labels


def calibrate(root, config, *, review_method="human"):
    if review_method != "ai":
        raise ValueError("Owner-authorized substitute needs explicit --review-method ai")
    manifest = prepare(root, config, review_method="ai")
    done = scores(root, manifest)
    export = root / "review/judge_calibration.csv"
    reference = root / config.eval.checkpoints.judge_calibration
    if not reference.exists():
        raise ValueError("AI reference labels have not been supplied")
    if sha256_file(export) != manifest.get("review_export_sha256"):
        raise ValueError("Original blind calibration export changed")
    if manifest.get("reference_sha256") and sha256_file(reference) != manifest["reference_sha256"]:
        raise ValueError("Frozen calibration reference changed")
    with export.open(newline="", encoding="utf-8") as handle:
        original = {r["sample_id"]: r for r in csv.DictReader(handle)}
    with reference.open(newline="", encoding="utf-8") as handle:
        reviewed = list(csv.DictReader(handle))
    if len(reviewed) != len(original) or {r["sample_id"] for r in reviewed} != set(original):
        raise ValueError("Reference must contain every sampled dev answer exactly once")
    mutable = {
        "covered_points",
        "supported_claims",
        "review_method",
        "reviewer",
        "review_notes",
        "claim_extraction_acceptable",
    }
    point_groups, llm_groups, claim_groups = {}, {}, {}
    extraction_ok = True
    imported = []
    for row in reviewed:
        identifier = row["sample_id"]
        if (
            not identifier.startswith("dev:")
            or row["review_method"] != "ai"
            or not row["reviewer"].strip()
        ):
            raise ValueError("Calibration must be dev-only and explicitly AI-attributed")
        if any(row[k] != original[identifier][k] for k in original[identifier] if k not in mutable):
            raise ValueError("Reference context was edited")
        score = done[identifier]
        points = binary_list(row["covered_points"], len(score["points"]))
        claims = binary_list(row["supported_claims"], len(score["factual_support"]))
        okay = json.loads(row["claim_extraction_acceptable"])
        if type(okay) is not bool:
            raise ValueError("Claim extraction check must be JSON true/false")
        extraction_ok &= okay
        task = row["task_id"]
        for groups, a, b in (
            (point_groups, points, score["points"]),
            (claim_groups, claims, [c["supported"] for c in score["factual_support"]]),
        ):
            groups.setdefault(task, ([], []))[0].extend(a)
            groups[task][1].extend(map(int, b))
        if score["coverage_method"] == "llm":
            llm_groups.setdefault(task, ([], []))[0].extend(points)
            llm_groups[task][1].extend(map(int, score["points"]))
        imported.append(
            {
                "key": identifier,
                "points": points,
                "claims": claims,
                "review_method": "ai",
                "reviewer": row["reviewer"],
                "claim_extraction_acceptable": okay,
                "notes": row["review_notes"],
            }
        )
    points = agreement_ci(point_groups)
    llm = agreement_ci(llm_groups)
    claims = agreement_ci({k: v for k, v in claim_groups.items() if v[0]})
    threshold = config.eval.calibration.minimum_kappa
    passed = extraction_ok and llm["kappa"] is not None and llm["kappa"] >= threshold
    if claims["kappa"] is not None:
        passed &= claims["kappa"] >= threshold
    report = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "reference_method": "ai",
        "human_verified": False,
        "sample_answers": len(reviewed),
        "split": "dev",
        "point_agreement_all": points,
        "point_agreement_llm_only": llm,
        "faithfulness_claim_agreement": claims,
        "claim_extraction_check_passed": extraction_ok,
        "minimum_kappa": threshold,
        "automation_gate_passed": bool(passed),
        "reference_sha256": sha256_file(reference),
        "human_agreement": {"status": "not performed; owner delegated review to AI"},
        "limitation": (
            "AI-reference agreement is not independent human validation. Shared model errors "
            "and AI-reviewed gold may inflate agreement. Faithfulness uses exhaustive "
            "overlapping source windows."
        ),
    }
    write_json(root / DIRECTORY / "calibration_reference.json", imported)
    write_json(root / DIRECTORY / "calibration_agreement.json", report)
    manifest.update(
        reference_sha256=report["reference_sha256"],
        calibration_passed=bool(passed),
        calibration_agreement_sha256=sha256_file(root / DIRECTORY / "calibration_agreement.json"),
    )
    write_json(root / MANIFEST, manifest)
    if not passed:
        raise ValueError(
            "AI-reference calibration failed; revise on dev only and use a fresh sample"
        )
    return report
