"""Lossless review export and offline import with explicit review provenance."""

import csv
import json
import random
from collections import Counter
from datetime import UTC, datetime

from adalat_agent.data.io import json_text, sha256_file, write_json, write_jsonl
from adalat_agent.schemas import TestItem

EDITABLE = (
    "question",
    "gold_answer_points",
    "gold_support",
    "decision",
    "support_confirmed",
    "unanswerable_confirmed",
    "reviewer",
    "review_method",
    "review_notes",
)
FIELDS = (
    "id",
    "type",
    "proposed_split",
    "question",
    "gold_answer_points",
    "gold_support",
    "answerable",
    "auto_status",
    "auto_flags",
    "source_doc_ids",
    "decision",
    "support_confirmed",
    "unanswerable_confirmed",
    "reviewer",
    "review_method",
    "review_notes",
)


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def export_review(root, run, corpus):
    private = root / run["private_dir"]
    candidates = [
        json.loads(line) for line in (private / "candidates.jsonl").read_text().splitlines()
    ]
    checks_path = private / "checks.jsonl"
    checks = (
        {r["id"]: r for r in map(json.loads, checks_path.read_text().splitlines())}
        if checks_path.exists()
        else {}
    )
    plan = {r["id"]: r for r in map(json.loads, (private / "plan.jsonl").read_text().splitlines())}
    directory = root / "review"
    directory.mkdir(exist_ok=True)
    completed = directory / "testset_review_done.csv"
    if completed.exists():
        raise ValueError("Completed review exists; refusing to overwrite the checkpoint")
    path = directory / "testset_review.csv"
    metadata = directory / "testset_review_manifest.json"
    old = {}
    if path.exists():
        if not metadata.exists() or json.loads(metadata.read_text())["run_id"] != run["run_id"]:
            raise ValueError("Existing review belongs to a different generation run")
        old_rows = read_rows(path)
        old = {r["id"]: r for r in old_rows}
        if len(old) != len(old_rows):
            raise ValueError("Duplicate IDs in existing review")
    rows, markdown = (
        [],
        [
            "# Candidate review — research prototype, not legal advice\n",
            "Every item is UNVERIFIED. Automatic checks can be wrong.\n",
            f"Generation status: **{run['status']}**.\n",
            "Read each question and full support paragraphs. "
            "Set decision to accept, edit or reject. "
            "Confirm support or corpus unanswerability, add your name, and save the completed CSV "
            "as testset_review_done.csv. Do not run evaluation yet.\n",
        ],
    )
    for candidate in candidates:
        check = checks.get(candidate["id"], {})
        seed = plan[candidate["seed_id"]]
        flags = candidate["deterministic_flags"] + check.get("flags", ["support_check_pending"])
        row = {
            "id": candidate["id"],
            "type": seed["type"],
            "proposed_split": seed["split"],
            "question": candidate["question"],
            "gold_answer_points": json_text(candidate["gold_answer_points"]),
            "gold_support": json_text(candidate["gold_support"]),
            "answerable": str(seed["type"] != "unanswerable").lower(),
            "auto_status": "pass" if not flags else "flagged",
            "auto_flags": json_text(flags),
            "source_doc_ids": json_text(seed["source_doc_ids"]),
            **{k: "" for k in EDITABLE[3:]},
        }
        if row["id"] in old:
            row.update({k: old[row["id"]].get(k, "") for k in EDITABLE})
        rows.append(row)
        markdown.extend(
            [
                f"\n## {row['id']} — {row['type']} ({row['proposed_split']})\n",
                row["question"] + "\n",
                f"Automatic screen: {row['auto_status']} {row['auto_flags']}\n",
                "Gold points: " + row["gold_answer_points"] + "\n",
            ]
        )
        for para_id in json.loads(row["gold_support"]):
            if para_id not in corpus.paragraphs:
                markdown.append(f"\n**MISSING SUPPORT: {para_id}**\n")
                continue
            p = corpus.paragraphs[para_id]
            meta = corpus.documents[p.doc_id].metadata
            markdown.append(
                f"\n### {para_id} — {meta.case_name}, {meta.year}; "
                f"PDF pages {p.page_start}–{p.page_end}\n\n{p.text}\n"
            )
        if seed["type"] == "unanswerable":
            markdown.append(
                "\nNo gold support. Absence is NOT established by retrieval alone. "
                "Check the full named case and corpus.\n"
            )
            for source in seed["context"]:
                p = corpus.paragraphs[source["para_id"]]
                markdown.append(f"\nContext (not gold support): {p.para_id}\n\n{p.text}\n")
            for hit in check.get("retrieval", []):
                p = corpus.paragraphs[hit["para_id"]]
                markdown.append(
                    f"\nRetrieved counter-evidence candidate: {p.para_id}\n\n{p.text}\n"
                )
        markdown.append("\nChecker reason: " + check.get("reason", "not checked") + "\n")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    (directory / "testset_review.md").write_text("\n".join(markdown), encoding="utf-8")
    write_json(
        metadata,
        {
            "run_id": run["run_id"],
            "generation_manifest": run["manifest_path"],
            "candidate_ids": [r["id"] for r in rows],
            "export_csv_sha256": sha256_file(path),
        },
    )
    return rows


def import_review(root, config, corpus, *, review_method="human"):
    if review_method not in ("human", "ai"):
        raise ValueError("review_method must be human or ai")
    done = root / config.eval.checkpoints.testset_review
    if not done.is_file():
        raise ValueError(f"STOP: human checkpoint pending. Complete {done} first.")
    manifest_path = root / config.eval.manifest_path
    manifest = json.loads(manifest_path.read_text())
    if manifest["test_set"]["sha256"] is not None:
        raise ValueError("Test split is already frozen; refusing to replace it")
    export = json.loads((root / "review/testset_review_manifest.json").read_text())
    run = json.loads((root / export["generation_manifest"]).read_text())
    if run["status"] != "awaiting_human_review":
        raise ValueError("Generation/checking is incomplete; resume it before importing review")
    private = root / run["private_dir"]
    for name, digest in run["artifacts"].items():
        if sha256_file(private / name) != digest:
            raise ValueError(f"Generation artifact changed: {name}")
    corpus_hash = sha256_file(root / config.data.paths.processed / "documents.jsonl")
    if corpus_hash != run["fingerprint"]["corpus"]:
        raise ValueError("Corpus changed since review generation")
    if sha256_file(private / "candidates.jsonl") != run["candidates_sha256"]:
        raise ValueError("Candidate artifact changed after export")
    partitions = json.loads((private / "partitions.json").read_text())
    originals = {
        r["id"]: r for r in map(json.loads, (private / "candidates.jsonl").read_text().splitlines())
    }
    plan = {r["id"]: r for r in map(json.loads, (private / "plan.jsonl").read_text().splitlines())}
    checks = {
        r["id"]: r for r in map(json.loads, (private / "checks.jsonl").read_text().splitlines())
    }
    rows = read_rows(done)
    if len(rows) != len({r["id"] for r in rows}) or {r["id"] for r in rows} != set(originals):
        raise ValueError("Review must contain every candidate exactly once")
    accepted = []
    seen = set()
    for row in rows:
        decision = row["decision"].strip().lower()
        if decision not in ("accept", "edit", "reject"):
            raise ValueError(f"Missing or invalid review decision: {row['id']}")
        if decision == "reject":
            continue
        # Old review exports predate the method column and default to human.
        # An AI-labelled CSV requires explicit opt-in and can never silently
        # satisfy the human checkpoint through the default import command.
        row_method = (row.get("review_method") or "human").strip().lower()
        if row_method != review_method:
            raise ValueError(
                f"Review method mismatch for {row['id']}: CSV={row_method}, "
                f"import={review_method}; use the matching --review-method"
            )
        if not row["reviewer"].strip():
            raise ValueError(f"Reviewer name required: {row['id']}")
        original = originals[row["id"]]
        seed = plan[original["seed_id"]]
        flagged = original["deterministic_flags"] or checks[original["id"]]["flags"]
        if flagged and decision != "edit":
            raise ValueError("Flagged drafts require decision=edit and notes addressing the flags")
        if row["type"] != seed["type"] or row["proposed_split"] != seed["split"]:
            raise ValueError("Question type and reserved split cannot be edited")
        points, support = json.loads(row["gold_answer_points"]), json.loads(row["gold_support"])
        edited = (
            row["question"] != original["question"]
            or points != original["gold_answer_points"]
            or support != original["gold_support"]
        )
        if edited and decision != "edit":
            raise ValueError("Changed questions/points/support require decision=edit")
        if decision == "edit" and not row["review_notes"].strip():
            raise ValueError("Explain edits in review_notes")
        answerable = seed["type"] != "unanswerable"
        confirmation = "support_confirmed" if answerable else "unanswerable_confirmed"
        if row[confirmation].strip().lower() != "yes":
            raise ValueError(f"{review_method} review {confirmation}=yes required: {row['id']}")
        for para_id in support:
            if (
                para_id not in corpus.paragraphs
                or partitions[corpus.paragraphs[para_id].doc_id] != seed["split"]
            ):
                raise ValueError("Support is missing or crosses the reserved source split")
        docs = {corpus.paragraphs[p].doc_id for p in support}
        if (
            seed["type"] in ("citation_tracing", "multi_document_comparison")
            and not set(seed["source_doc_ids"]) <= docs
        ):
            raise ValueError("Comparison/tracing support must cover both source cases")
        key = " ".join(row["question"].casefold().split())
        if key in seen:
            raise ValueError("Duplicate accepted question")
        seen.add(key)
        accepted.append(
            TestItem(
                id=row["id"],
                type=seed["type"],
                question=row["question"],
                gold_answer_points=points,
                gold_support=support,
                answerable=answerable,
                split=seed["split"],
                verified=True,
                verification_method=review_method,
                notes=(f"{review_method} review by {row['reviewer']}: {row['review_notes']}"),
            )
        )
    chosen = []
    rng = random.Random(config.eval.seed)
    for split, size in (
        ("dev", config.eval.testset.dev_size),
        ("test", config.eval.testset.test_size),
    ):
        for kind in config.eval.testset.question_types:
            pool = sorted(
                [r for r in accepted if r.split == split and r.type == kind], key=lambda r: r.id
            )
            needed = size // 4
            if len(pool) < needed:
                raise ValueError(
                    f"Need {needed} verified {split}/{kind}; found {len(pool)}. No files frozen."
                )
            rng.shuffle(pool)
            chosen.extend(pool[:needed])
    paths = {
        "dev": root / config.eval.testset.dev_path,
        "test": root / config.eval.testset.test_path,
    }
    if any(p.exists() for p in paths.values()):
        raise ValueError("Split files already exist; refusing to overwrite")
    for split, path in paths.items():
        write_jsonl(path, [r.model_dump() for r in chosen if r.split == split])
    manifest["test_set"].update(
        sha256=sha256_file(paths["test"]),
        frozen_at=datetime.now(UTC).isoformat(),
        verification_method=review_method,
    )
    review_record = {
        "status": "completed",
        "review_method": review_method,
        "human_verified": review_method == "human",
        "review_sha256": sha256_file(done),
        "generation_run": run["run_id"],
        "verified_counts": dict(Counter(r.split for r in chosen)),
    }
    manifest["testset_review"] = review_record
    manifest["human_checkpoints"]["testset_review"] = {
        **review_record,
        "status": "completed" if review_method == "human" else "replaced_by_ai_review",
    }
    manifest["dev_set"] = {
        "path": config.eval.testset.dev_path,
        "sha256": sha256_file(paths["dev"]),
    }
    write_json(manifest_path, manifest)
    return manifest
