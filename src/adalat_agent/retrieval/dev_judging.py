"""The unchanged v1.0 scoring algorithm, with separate dev-only artifacts/budget."""

import json

from adalat_agent.config import load_configs
from adalat_agent.data.io import sha256_file, write_json
from adalat_agent.eval.judging import (
    MAX_FORMAT_ATTEMPTS,
    MAX_OUTPUT,
    RUBRIC_VERSION,
    automatic_coverage,
    source_pieces,
)
from adalat_agent.eval.ledger import PersistentCostLedger, append_jsonl, read_jsonl
from adalat_agent.eval.test_evaluation import score_one
from adalat_agent.retrieval.dev_evaluation import DEV_DIRECTORY, KeyPool, dev_items, predictions
from adalat_agent.retrieval.provenance import content_hash
from adalat_agent.retrieval.study import protect_index


def prepare_judge(root):
    protect_index(root)
    directory = root / DEV_DIRECTORY
    manifest = json.loads((directory / "manifest.json").read_text())
    if manifest["status"] != "complete":
        raise ValueError("Finish development generation before judge preflight")
    config = load_configs(root / "configs")
    rows = predictions(root)
    items = {q.id: q for q in dev_items(root)}
    already_scored = {r["key"] for r in read_jsonl(directory / "scores.jsonl")}
    needed = {pid for _, p in rows for pid in p.final.citations}
    paragraphs = {
        r["para_id"]: r["text"]
        for r in read_jsonl(root / config.data.paths.processed / "paragraphs.jsonl")
        if r["para_id"] in needed
    }
    if set(paragraphs) != needed:
        raise ValueError("A dev prediction cites an absent corpus paragraph")
    write_json(directory / "judge_paragraphs.json", paragraphs)
    stages = sum(
        int(automatic_coverage(items[p.task_id], p) is None) + len(source_pieces(p, paragraphs))
        for name, p in rows
        if f"{name}/{p.system_id}/{p.task_id}" not in already_scored
    )
    approval = json.loads((directory / "generation_preflight.json").read_text())
    if not approval["judge_calls_included"]:
        raise ValueError("Development approval must explicitly include judging")
    allowance = approval["judge_allowance"]["max_logical_calls_including_format_repairs"]
    counter_path = root / "results/v1_1/approved_judge_usage.json"
    used_calls = (
        json.loads(counter_path.read_text())["logical_calls"] if counter_path.exists() else 0
    )
    calls = min(stages * MAX_FORMAT_ATTEMPTS, allowance - used_calls)
    model = getattr(config.models, config.models.judge)
    ledger = PersistentCostLedger(root / "results/v1_1/cost_ledger.jsonl", 5)
    prior_judge_cost = 0
    purposes = {}
    for event in read_jsonl(root / "results/v1_1/cost_ledger.jsonl"):
        if event["event"] == "reserve":
            purposes[event["reservation_id"]] = event.get("context", {}).get("purpose")
        elif event["event"] == "settle" and purposes[event["reservation_id"]] == "dev_judge":
            prior_judge_cost += event["actual"]
    remaining_judge_cost = max(
        0, approval["judge_allowance"]["additional_hard_cap_usd"] - prior_judge_cost
    )
    result = {
        "purpose": "Unchanged v1.0 evaluator on this study's development answers only",
        "pending_answers": sum(
            f"{name}/{p.system_id}/{p.task_id}" not in already_scored for name, p in rows
        ),
        "max_logical_calls": calls,
        "input_tokens_upper_bound": calls * 7000,
        "output_tokens_upper_bound": calls * MAX_OUTPUT,
        "api_cost_upper_bound_usd": calls
        * (
            7000 * model.input_usd_per_million_tokens
            + MAX_OUTPUT * model.output_usd_per_million_tokens
        )
        / 1e6,
        "additional_hard_cap_usd": 1.00,
        "cumulative_judge_ceiling_usd": min(
            5,
            approval["sprint_known_usd"]
            + approval["sprint_uncertain_usd"]
            + approval["combined_additional_hard_cap_usd"],
            ledger.known_charges + ledger.uncertain_liability + remaining_judge_cost,
        ),
        "sprint_cap_usd": 5,
        "sprint_known_usd": ledger.known_charges,
        "rubric_version": RUBRIC_VERSION,
        "max_output_tokens": MAX_OUTPUT,
        "max_format_attempts": MAX_FORMAT_ATTEMPTS,
        "unconstrained_stage_call_bound": stages * MAX_FORMAT_ATTEMPTS,
        "approved_logical_call_allowance": allowance,
        "combined_approval_sha256": sha256_file(directory / "generation_preflight.json"),
        "seed": 42,
        "temperature": 0,
        "predictions_sha256": sha256_file(directory / "predictions.jsonl"),
        "paragraphs_sha256": sha256_file(directory / "judge_paragraphs.json"),
        "requires_explicit_run_it": True,
        "new_model_calls": 0,
    }
    result["protocol_sha256"] = content_hash(result)
    original = directory / "judge_preflight.json"
    archive = directory / "judge_preflight_before_transport_resume.json"
    if (
        original.exists()
        and not archive.exists()
        and json.loads(original.read_text())["predictions_sha256"] != result["predictions_sha256"]
    ):
        archive.write_bytes(original.read_bytes())
    write_json(original, result)
    return result


class DevJudge:
    def __init__(self, root, pool, ledger):
        self.root, self.pool, self.ledger = root, pool, ledger

    def call(self, msgs, context):
        if context["split"] != "dev":
            raise ValueError("Judge development adapter refuses test answers")
        self.ledger.context = {
            "phase": "B",
            "purpose": "dev_judge",
            "execution": str(DEV_DIRECTORY),
            **context,
        }
        response = self.pool.complete(
            msgs, [], max_output_tokens=MAX_OUTPUT, seed=42, temperature=0.0
        )
        append_jsonl(
            self.root / DEV_DIRECTORY / "judge_calls.jsonl",
            {"context": context, "response": response.model_dump()},
        )
        return response


def score_dev(root, *, confirm=False, env_file=None):
    directory = root / DEV_DIRECTORY
    preflight = json.loads((directory / "judge_preflight.json").read_text())
    print(json.dumps(preflight, indent=2), flush=True)
    if not confirm:
        return {"status": "awaiting_explicit_run_it", "model_calls": 0}
    protect_index(root)
    for file, key in (
        ("predictions.jsonl", "predictions_sha256"),
        ("judge_paragraphs.json", "paragraphs_sha256"),
    ):
        if sha256_file(directory / file) != preflight[key]:
            raise ValueError("Approved dev scoring inputs changed")
    config = load_configs(root / "configs")
    model = getattr(config.models, config.models.judge).model_copy(
        update={"json_mode": "object", "max_input_tokens": 7000}
    )
    ledger = PersistentCostLedger(
        root / "results/v1_1/cost_ledger.jsonl", preflight["cumulative_judge_ceiling_usd"]
    )
    pool = KeyPool(
        root,
        model,
        ledger,
        env_file,
        allowance={
            "path": root / "results/v1_1/approved_judge_usage.json",
            "max_calls": preflight["approved_logical_call_allowance"],
            "max_tokens": preflight["approved_logical_call_allowance"] * (7000 + MAX_OUTPUT),
        },
        wait_for_quota=True,
    )
    client = DevJudge(root, pool, ledger)
    items = {q.id: q for q in dev_items(root)}
    paragraphs = json.loads((directory / "judge_paragraphs.json").read_text())
    done = {r["key"] for r in read_jsonl(directory / "scores.jsonl")}
    status = {
        "status": "running",
        "protocol_sha256": preflight["protocol_sha256"],
        "authorization": "Owner explicitly approved the saved dev judge preflight",
    }
    try:
        for name, prediction in predictions(root):
            identifier = f"{name}/{prediction.system_id}/{prediction.task_id}"
            if identifier in done:
                continue
            scored = score_one(
                client, identifier, items[prediction.task_id], prediction, paragraphs, preflight
            )
            append_jsonl(directory / "scores.jsonl", {"configuration": name, **scored})
            done.add(identifier)
            print(
                f"Development scoring {len(done)}/80; sprint known ${ledger.known_charges:.6f}",
                flush=True,
            )
        status["status"] = "complete"
    except Exception as error:
        status.update(status="stopped", error=str(error))
        raise
    finally:
        pool.close()
        status.update(
            scored_answers=len(done),
            known_sprint_usd=ledger.known_charges,
            uncertain_sprint_usd=ledger.uncertain_liability,
        )
        write_json(directory / "judge_status.json", status)
    protect_index(root)
    return status
