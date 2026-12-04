"""Build blinded, offline worksheets and score only explicitly human-authored labels.

The sampler uses question types and availability, never answer quality. Its hidden
join is rebuilt from sealed inputs by the scorer; no automatic decisions or model
identities are included in the HTML. Nothing here alters benchmark inputs/scores.
"""

import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import Field, model_validator

from adalat_agent.data.io import json_text, sha256_file, write_json
from adalat_agent.eval.calibration import agreement_ci
from adalat_agent.eval.ledger import read_jsonl
from adalat_agent.schemas import Contract, Prediction, TestItem

DIRECTORY = Path("results/v1_1/spot_check")
SUMMARY = Path("results/v1_1/human_spot_check.json")
SOURCES = (
    "configs/v1_1/test_preregistration.json",
    "results/release/inputs/test.jsonl",
    "results/v1_1/test_evaluation/predictions.jsonl",
    "results/v1_1/test_evaluation/scores.jsonl",
    "results/v1_1/test_evaluation/paragraphs.json",
    "results/v1_1/test_evaluation/metrics.json",
)
SEED = 42
GOLD_QUESTIONS = 25
JUDGE_PAIRS = 40


class GoldLabel(Contract):
    id: str
    label: Literal["correct_supported", "incorrect", "ambiguous"]
    notes: str = Field(default="", max_length=2000)


class JudgeLabel(Contract):
    id: str
    label: Literal["covered", "not_covered"]
    notes: str = Field(default="", max_length=2000)


class Submission(Contract):
    schema_version: Literal["spot-check-response-v1"]
    review_id: str
    reviewer: str = Field(min_length=1, max_length=120)
    reviewer_role: Literal["author"]
    review_method: Literal["human"]
    human_review_attested: bool
    gold: list[GoldLabel]
    judge: list[JudgeLabel]

    @model_validator(mode="after")
    def require_personal_labels(self):
        if not self.human_review_attested or not self.reviewer.strip():
            raise ValueError("Completed personal human review must be explicitly attested")
        return self


def digest(value):
    return hashlib.sha256(json_text(value).encode()).hexdigest()


def sample(root):
    """Deterministic selection; do not print or inspect test contents for tuning."""
    registration = json.loads((root / SOURCES[0]).read_text())
    hashes = {name: sha256_file(root / name) for name in SOURCES}
    if hashes[SOURCES[1]] != registration["test_sha256"]:
        raise ValueError("Frozen test hash changed")
    metrics = json.loads((root / SOURCES[5]).read_text())
    if metrics["status"] != "complete" or metrics["test_sha256"] != registration["test_sha256"]:
        raise ValueError("Prepare review only after the frozen comparison is complete")
    items = {r["id"]: TestItem.model_validate(r) for r in read_jsonl(root / SOURCES[1])}
    if len(items) != 60 or any(i.split != "test" for i in items.values()):
        raise ValueError("Spot-check requires the sixty frozen test questions")
    predicted = {}
    for row in read_jsonl(root / SOURCES[2]):
        p = Prediction.model_validate(row["prediction"])
        predicted[p.system_id, p.task_id] = p
    expected = {(s, q) for s in ("S2", "S4") for q in items}
    if set(predicted) != expected or any(
        p.question != items[q].question for (_, q), p in predicted.items()
    ):
        raise ValueError("Saved answers do not match the frozen S2/S4 questions")
    scores = {r["key"]: r for r in read_jsonl(root / SOURCES[3])}
    if set(scores) != {f"test:{s}:{q}" for s, q in expected} - set(metrics["missing_judge_scores"]):
        raise ValueError("Only recorded missing judge scores may be absent")
    for s, q in expected:
        key = f"test:{s}:{q}"
        if key in scores and (
            len(scores[key]["points"]) != len(items[q].gold_answer_points)
            or any(type(v) is not bool for v in scores[key]["points"])
        ):
            raise ValueError("Invalid saved point decisions")
    paragraphs = json.loads((root / SOURCES[4]).read_text())
    rng = random.Random(SEED)
    types = sorted({i.type for i in items.values()})
    if len(types) != 4:
        raise ValueError("Expected four question types")
    rng.shuffle(types)
    selected_gold, selected_judge = [], []
    for index, kind in enumerate(types):
        candidates = sorted(q for q, item in items.items() if item.type == kind)
        count = GOLD_QUESTIONS // len(types) + int(index < GOLD_QUESTIONS % len(types))
        chosen = rng.sample(candidates, count)
        selected_gold.extend(chosen)
        # Same five questions per type across systems, at most one point per
        # system/question. Gold-review questions are excluded to reduce priming.
        eligible = [
            q
            for q in candidates
            if q not in chosen and all(f"test:{s}:{q}" in scores for s in ("S2", "S4"))
        ]
        for q in rng.sample(eligible, JUDGE_PAIRS // (2 * len(types))):
            for system in ("S2", "S4"):
                selected_judge.append((system, q, rng.randrange(len(items[q].gold_answer_points))))
    rng.shuffle(selected_gold)
    rng.shuffle(selected_judge)
    public = {"schema_version": "spot-check-worksheet-v1", "gold": [], "judge": []}
    key = {"gold": {}, "judge": {}}
    for index, q in enumerate(selected_gold, 1):
        item = items[q]
        points = []
        for point, text in enumerate(item.gold_answer_points):
            identifier = f"G{index:02d}-P{point + 1:02d}"
            points.append({"id": identifier, "text": text})
            key["gold"][identifier] = {"task_id": q, "type": item.type, "point_index": point}
        public["gold"].append(
            {
                "id": f"G{index:02d}",
                "question": item.question,
                "points": points,
                "support": [{"para_id": pid, "text": paragraphs[pid]} for pid in item.gold_support],
            }
        )
    for index, (system, q, point) in enumerate(selected_judge, 1):
        identifier = f"J{index:02d}"
        p = predicted[system, q]
        public["judge"].append(
            {
                "id": identifier,
                "question": items[q].question,
                "gold_point": items[q].gold_answer_points[point],
                "answer": p.final.answer,
                "explanation": p.final.abstain_reason,
            }
        )
        key["judge"][identifier] = {
            "task_id": q,
            "system": system,
            "type": items[q].type,
            "point_index": point,
            "covered": scores[f"test:{system}:{q}"]["points"][point],
        }
    policy = {
        "cohort": "v1.1",
        "seed": SEED,
        "gold_questions": GOLD_QUESTIONS,
        "judge_pairs": JUDGE_PAIRS,
        "judge_questions": len({q for _, q, _ in selected_judge}),
        "gold_type_counts": dict(sorted(Counter(items[q].type for q in selected_gold).items())),
        "judge_system_type_counts": dict(
            sorted(Counter(f"{s}:{items[q].type}" for s, q, _ in selected_judge).items())
        ),
        "gold_and_judge_questions_disjoint": True,
        "missing_judge_scores_excluded": len(metrics["missing_judge_scores"]),
        "selection": "Types and score availability only; no quality-based filtering",
    }
    join_sha256 = digest(key)
    public["review_id"] = digest(
        {"sources": hashes, "policy": policy, "worksheet": public, "join_sha256": join_sha256}
    )
    manifest = {
        "schema_version": "spot-check-sample-v1",
        "review_id": public["review_id"],
        "sources_sha256": hashes,
        "policy": policy,
        "worksheet_sha256": digest(public),
        "join_sha256": join_sha256,
        "human_review_completed": False,
    }
    return public, key, manifest


def template_submission(public):
    return {
        "schema_version": "spot-check-response-v1",
        "review_id": public["review_id"],
        "reviewer": "",
        "reviewer_role": "author",
        "review_method": "human",
        "human_review_attested": False,
        "gold": [
            {"id": p["id"], "label": None, "notes": ""} for q in public["gold"] for p in q["points"]
        ],
        "judge": [{"id": p["id"], "label": None, "notes": ""} for p in public["judge"]],
    }


def render_html(public):
    # Court/answer text is untrusted data, including literal </script> strings.
    payload = json.dumps(public, ensure_ascii=True).replace("<", "\\u003c")
    return (
        Path(__file__)
        .with_name("spot_check.html")
        .read_text()
        .replace("__WORKSHEET_DATA__", payload)
    )


def prepare(root, *, check=False):
    public, _, manifest = sample(root)
    directory = root / DIRECTORY
    path = directory / "manifest.json"
    if path.exists() and json.loads(path.read_text()) != manifest:
        raise ValueError("The frozen review sample changed; do not overwrite an existing review")
    html = render_html(public)
    blank = template_submission(public)
    if check:
        if (
            not path.exists()
            or (directory / "review.html").read_text() != html
            or json.loads((directory / "responses_template.json").read_text()) != blank
        ):
            raise ValueError("Blinded review artifacts did not reproduce")
    else:
        write_json(path, manifest)
        write_json(directory / "responses_template.json", blank)
        (directory / "review.html").write_text(html)
    return manifest


def checked_submission(public, raw):
    submission = Submission.model_validate(raw)
    if submission.review_id != public["review_id"]:
        raise ValueError("These annotations belong to a different frozen worksheet")
    expected = template_submission(public)
    for kind in ("gold", "judge"):
        rows = getattr(submission, kind)
        ids = [r.id for r in rows]
        if len(ids) != len(set(ids)) or set(ids) != {r["id"] for r in expected[kind]}:
            raise ValueError("Annotate every sampled item exactly once; no extra or duplicate IDs")
    return submission


def confirmed_ci(groups):
    keys = sorted(groups)
    numerators = np.array([sum(groups[k]) for k in keys])
    denominators = np.array([len(groups[k]) for k in keys])
    draws = np.random.default_rng(SEED).integers(0, len(keys), (1000, len(keys)))
    values = numerators[draws].sum(axis=1) / denominators[draws].sum(axis=1)
    low, high = np.quantile(values, [0.025, 0.975])
    return {
        "estimate": float(numerators.sum() / denominators.sum()),
        "ci_low": float(low),
        "ci_high": float(high),
        "n": int(denominators.sum()),
        "questions": len(keys),
    }


def score_values(public, key, manifest, raw):
    labels = checked_submission(public, raw)
    gold_groups, judge_groups = defaultdict(list), {}
    gold_flags, disagreements = [], []
    counts = Counter()
    for row in labels.gold:
        context = key["gold"][row.id]
        counts[row.label] += 1
        gold_groups[context["task_id"]].append(int(row.label == "correct_supported"))
        if row.label != "correct_supported" or row.notes:
            gold_flags.append({**context, **row.model_dump()})
    for row in labels.judge:
        context = key["judge"][row.id]
        human, automatic = int(row.label == "covered"), int(context["covered"])
        group = judge_groups.setdefault(context["task_id"], ([], []))
        group[0].append(human)
        group[1].append(automatic)
        if human != automatic or row.notes:
            disagreements.append({**context, **row.model_dump(), "disagrees": human != automatic})
    agreement = agreement_ci(dict(sorted(judge_groups.items())), seed=SEED, resamples=1000)
    agreement["bootstrap_unit"] = "test question; both sampled systems retained together"
    return {
        "schema_version": "human-spot-check-v1",
        "review_id": public["review_id"],
        "review_method": "human",
        "reviewer_role": "author",
        "reviewer": labels.reviewer,
        "human_review_attested": True,
        "cohort": "v1.1",
        "review_items": len(public["gold"]) + len(public["judge"]),
        "gold_questions": len(public["gold"]),
        "gold_points": len(labels.gold),
        "judge_pairs": len(labels.judge),
        "judge_questions": len(judge_groups),
        "gold_validity": {
            "confirmed_share": confirmed_ci(gold_groups),
            "counts": {k: counts[k] for k in ("correct_supported", "incorrect", "ambiguous")},
        },
        "judge_agreement": agreement,
        "gold_flags": sorted(gold_flags, key=lambda r: r["id"]),
        "judge_flags": sorted(disagreements, key=lambda r: r["id"]),
        "bootstrap": {
            "resamples": 1000,
            "seed": SEED,
            "confidence_level": 0.95,
            "unit": "question clusters",
            "ambiguous_gold": "not confirmed",
        },
        "sources_sha256": manifest["sources_sha256"],
        "labels_sha256": digest(labels.model_dump()),
        "limitation": "Author-attested sample, not independent expert validation of the benchmark. "
        "Unanswerability cannot be proved from an empty support excerpt. "
        "Flags do not change frozen gold, predictions or scores.",
    }


def score(root, raw=None, *, check=False):
    prepare(root, check=True)
    public, key, manifest = sample(root)
    path = root / DIRECTORY / "human_labels.json"
    if check:
        raw = json.loads(path.read_text())
    if raw is None:
        raise ValueError("Supply completed, personally human-authored annotations")
    result = score_values(public, key, manifest, raw)
    if check:
        if json.loads((root / SUMMARY).read_text()) != result:
            raise ValueError("Human spot-check metrics do not match saved labels")
    else:
        normalized = checked_submission(public, raw).model_dump()
        if path.exists() and json.loads(path.read_text()) != normalized:
            raise ValueError("Existing completed human labels are frozen; do not overwrite them")
        write_json(path, normalized)
        write_json(root / SUMMARY, result)
    return result
