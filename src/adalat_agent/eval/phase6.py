"""Resumable post-hoc judging with a dev-only, explicitly AI-labelled reference.

Phase 5 predictions and its immutable settings freeze are inputs, never edited.
The owner's original cumulative cap includes judging and uncertain liabilities.
"""

import csv
import json
import os
import random
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from time import sleep, time

from pydantic import ValidationError

from adalat_agent.agent.workflow import agent_provenance
from adalat_agent.data.io import json_text, sha256_file, write_json
from adalat_agent.models.cache import ResponseCache
from adalat_agent.models.client import HTTPModelClient, ModelError, load_env_file
from adalat_agent.retrieval.provenance import content_hash
from adalat_agent.schemas import Message

from .judging import (
    MAX_FORMAT_ATTEMPTS,
    MAX_OUTPUT,
    RUBRIC,
    RUBRIC_VERSION,
    automatic_coverage,
    coverage_messages,
    packets,
    support_messages,
    validate_coverage,
    validate_support,
)
from .ledger import PersistentCostLedger, append_jsonl, ledger_state, read_jsonl
from .protocol import frozen_datasets
from .runner import checked_run, effective_records, evaluation_lock

DIRECTORY = Path("results/phase6")
MANIFEST = DIRECTORY / "manifest.json"
LEDGER = Path("results/evaluation/live/cost_ledger.jsonl")


def key(split, system, task):
    return f"{split}:{system}:{task}"


def inputs(root, config):
    datasets, hashes, _ = frozen_datasets(root, config)
    completion = json.loads((root / "results/evaluation/phase5_completion.json").read_text())
    all_rows, runs = {}, {}
    for split, entry in completion["runs"].items():
        manifest, history = checked_run(root, "live", entry["run_id"])
        if (
            manifest["status"] != "complete"
            or manifest["dataset_hashes"] != hashes
            or sha256_file(root / entry["manifest_path"]) != entry["manifest_sha256"]
        ):
            raise ValueError("Completed Phase 5 inputs changed")
        # Generation code is now historical; verify its recorded corpus files,
        # not equality with newly implemented post-hoc evaluation source.
        for name, digest in manifest["protocol"]["corpus_artifacts"].items():
            if sha256_file(root / name) != digest:
                raise ValueError("Frozen corpus changed before judging")
        runs[split] = entry
        items = {i.id: i for i in datasets[split]}
        for (system, task), row in effective_records(history).items():
            all_rows[key(split, system, task)] = (items[task], row.prediction)
    paragraphs = {
        p["para_id"]: p["text"]
        for p in map(
            json.loads,
            (root / config.data.paths.processed / "paragraphs.jsonl").read_text().splitlines(),
        )
    }
    return all_rows, paragraphs, hashes, runs, completion


def protocol(root, config, hashes, runs):
    return {
        "rubric_version": RUBRIC_VERSION,
        "rubric_sha256": content_hash(RUBRIC),
        "model": getattr(config.models, config.models.judge).model_dump(),
        "max_output_tokens": MAX_OUTPUT,
        "max_format_attempts": MAX_FORMAT_ATTEMPTS,
        "json_transport": "object; strict local Pydantic validation",
        "dataset_hashes": hashes,
        "generation_runs": runs,
        "source_sha256": {
            str(p.relative_to(root)): sha256_file(p)
            for p in sorted((root / "src/adalat_agent").rglob("*.py"))
        },
        "reference_method": "ai",
        "sample_size": config.eval.calibration.sample_size,
        "minimum_kappa": config.eval.calibration.minimum_kappa,
        "seed": config.eval.seed,
        "previous_failed_calibrations": {
            str(p.relative_to(root)): sha256_file(p)
            for p in sorted((root / "results/phase6_history").glob("*/calibration_agreement.json"))
            if not json.loads(p.read_text())["automation_gate_passed"]
        },
    }


def prepare(root, config, *, review_method="human"):
    if review_method != "ai":
        raise ValueError("This owner-authorized workflow requires explicit --review-method ai")
    rows, _, hashes, runs, completion = inputs(root, config)
    spec = protocol(root, config, hashes, runs)
    path = root / MANIFEST
    if path.exists():
        m = json.loads(path.read_text())
        if m["protocol_sha256"] != content_hash(spec):
            raise ValueError(
                "Phase 6 protocol changed; retain this run and create a new rubric run"
            )
        return m
    groups = defaultdict(list)
    excluded = set()
    for name in spec["previous_failed_calibrations"]:
        prior = json.loads((root / name).with_name("manifest.json").read_text())
        excluded.update(prior["calibration_keys"])
    for identifier, (item, prediction) in rows.items():
        if item.split == "dev" and identifier not in excluded:
            groups[(prediction.system_id, item.type)].append(identifier)
    if not groups:
        raise ValueError("Not enough fresh dev answers per calibration stratum")
    per_group = config.eval.calibration.sample_size // len(groups)
    if per_group * len(groups) != config.eval.calibration.sample_size:
        raise ValueError("Calibration sample must balance system/type strata")
    rng = random.Random(config.eval.seed)
    sample = []
    for group in sorted(groups):
        candidates = sorted(groups[group])
        if len(candidates) < per_group:
            raise ValueError("Not enough fresh dev answers per calibration stratum")
        rng.shuffle(candidates)
        sample.extend(candidates[:per_group])
    m = {
        "created_at": datetime.now(UTC).isoformat(),
        "status": "prepared",
        "protocol": spec,
        "protocol_sha256": content_hash(spec),
        "calibration_keys": sample,
        "previous_calibration_keys_excluded": sorted(excluded),
        "spending_cap_usd": min(config.eval.max_cost_usd, completion["hard_cumulative_cap_usd"]),
        "runtime": agent_provenance(root),
        "review_provenance": {
            "method": "ai",
            "reviewer": "Codex assistant",
            "human_verified": False,
            "authority": "Owner explicitly delegated all Phase 6 review; no manual work requested",
        },
        "calibration_passed": False,
    }
    write_json(path, m)
    write_json(root / DIRECTORY / "rubric.json", {"version": RUBRIC_VERSION, "text": RUBRIC})
    return m


def scores(root, manifest):
    result = {}
    for row in read_jsonl(root / DIRECTORY / "scores.jsonl"):
        if row["protocol_sha256"] != manifest["protocol_sha256"] or row["key"] in result:
            raise ValueError("Scoring history has a duplicate key or mixed judge protocol")
        result[row["key"]] = row
    return result


def require_calibration(root, manifest):
    path = root / DIRECTORY / "calibration_agreement.json"
    reference = root / "review/judge_calibration_done.csv"
    if (
        not manifest["calibration_passed"]
        or not path.exists()
        or sha256_file(path) != manifest.get("calibration_agreement_sha256")
        or not reference.exists()
        or sha256_file(reference) != manifest.get("reference_sha256")
    ):
        raise ValueError("Dev-only calibration and its frozen reference must pass first")
    report = json.loads(path.read_text())
    if not report["automation_gate_passed"] or report["reference_method"] != "ai":
        raise ValueError("Calibration agreement does not authorize AI-only scoring")


class JudgeClient:
    def __init__(self, root, config, manifest, env_file):
        load_env_file(env_file)
        self.root, self.manifest = root, manifest
        self.ledger = PersistentCostLedger(root / LEDGER, manifest["spending_cap_usd"])
        self.target = getattr(config.models, config.models.judge).api_key_env
        self.original = os.environ.get(self.target)
        self.credentials = {}
        for name in ("GROQ_API_KEY", "GROQ_API_KEY2"):
            value = os.environ.get(name)
            if value and value not in self.credentials.values():
                self.credentials[name] = value
        if not self.credentials:
            raise ValueError("No configured Groq credential is available")
        model = getattr(config.models, config.models.judge).model_copy(
            update={"json_mode": "object", "max_input_tokens": 7000}
        )
        self.client = HTTPModelClient(
            model, ResponseCache(root / config.models.cache_dir), self.ledger
        )
        self.cooldowns, self.ordinal, self.network_retries = {}, 0, 0
        os.environ[self.target] = next(iter(self.credentials.values()))
        self.client.prepare()
        old = manifest.get("judge_identity")
        if old and old != self.client.identity:
            raise ValueError("Judge identity changed on resume")
        manifest["judge_identity"] = self.client.identity
        write_json(root / MANIFEST, manifest)

    def close(self):
        self.client.http.close()
        if self.original is None:
            os.environ.pop(self.target, None)
        else:
            os.environ[self.target] = self.original

    def call(self, msgs, context):
        trace = self.root / DIRECTORY / "judge_calls.jsonl"
        while True:
            available = [n for n in self.credentials if self.cooldowns.get(n, 0) <= time()]
            if not available:
                delay = min(self.cooldowns.values()) - time()
                if not 0 <= delay <= 3600:
                    raise ValueError(
                        "All judge credentials unavailable; resume after quota recovery"
                    )
                print(f"Judge quota wait: {delay:.0f}s", flush=True)
                sleep(min(60, max(1, delay)))
                continue
            name = available[self.ordinal % len(available)]
            self.ordinal += 1
            os.environ[self.target] = self.credentials[name]
            self.ledger.context = {
                "phase": 6,
                "run_id": self.manifest["protocol_sha256"],
                **context,
            }
            append_jsonl(
                trace,
                {
                    "event": "request",
                    "context": context,
                    "credential_env": name,
                    "messages": [m.model_dump() for m in msgs],
                },
            )
            try:
                response = self.client.complete(
                    msgs, [], max_output_tokens=MAX_OUTPUT, seed=42, temperature=0.0
                )
            except ModelError as error:
                append_jsonl(
                    trace,
                    {
                        "event": "error",
                        "context": context,
                        "error": str(error),
                        "transport_events": error.transport_events,
                    },
                )
                events = error.transport_events
                if "inference connection failed" in str(error) and self.network_retries < 1:
                    self.network_retries += 1
                    sleep(30)
                    continue
                if events and events[-1].get("http_status") in (401, 403, 429):
                    event = events[-1]
                    try:
                        delay = float(event.get("rate_limits", {}).get("retry-after", 60))
                    except ValueError:
                        delay = 60
                    cache_key = event.get("error_cache_key")
                    if cache_key:
                        raw = json.loads(
                            (self.root / "results/cache" / (cache_key + ".json")).read_text()
                        )
                        message = raw.get("raw_response", {}).get("error", {}).get("message", "")
                        if "request too large" in message.lower():
                            raise ValueError(
                                "Judge request exceeds account limit; inspect dev configuration"
                            ) from error
                    if event["http_status"] in (401, 403):
                        delay = 86400
                    self.cooldowns[name] = time() + max(1, delay) + 1
                    continue
                raise
            append_jsonl(
                trace,
                {
                    "event": "response",
                    "context": context,
                    "credential_env": name,
                    "response": response.model_dump(),
                },
            )
            return response


def validation_feedback(error):
    if isinstance(error, ValidationError):
        return json.dumps(
            [
                {"field": list(e["loc"]), "error": e["type"]}
                for e in error.errors(include_input=False, include_url=False)
            ]
        )
    return str(error)[:500]


def validated_call(client, msgs, validate, context):
    calls = []
    for attempt in range(MAX_FORMAT_ATTEMPTS):
        response = client.call(msgs, {**context, "validation_attempt": attempt})
        calls.append(
            {
                k: response.model_dump()[k]
                for k in (
                    "cache_key",
                    "cache_hit",
                    "usage",
                    "model_id",
                    "revision",
                    "fingerprint",
                    "charged_cost_usd",
                    "nominal_cost_usd",
                    "latency_seconds",
                )
            }
        )
        try:
            value = json.loads(response.message.content)
            return validate(value), calls
        except ValueError as error:
            feedback = validation_feedback(error)
            if attempt == MAX_FORMAT_ATTEMPTS - 1:
                raise ValueError(
                    f"Judge JSON validation failed {MAX_FORMAT_ATTEMPTS} times: {feedback}"
                ) from None
            msgs = msgs + [
                response.message,
                Message(
                    role="user",
                    content=f"Validation error: {feedback}. Return corrected JSON only.",
                ),
            ]
    raise AssertionError("Unreachable")


def score_one(client, identifier, item, prediction, paragraphs, manifest):
    context = {
        "key": identifier,
        "task_id": item.id,
        "system_id": prediction.system_id,
        "split": item.split,
    }
    calls = []
    coverage = automatic_coverage(item, prediction)
    method = "deterministic_empty_or_controller_answer" if coverage else "llm"
    if coverage is None:
        coverage, new = validated_call(
            client,
            coverage_messages(item, prediction),
            lambda v: validate_coverage(v, item, prediction),
            {**context, "stage": "coverage"},
        )
        calls.extend(new)
    factual = [c for c in coverage.claims if c.factual]
    decisions = [{"supported": False, "evidence": []} for _ in factual]
    source_packets = packets(prediction, factual, paragraphs) if factual else []
    for index, packet in enumerate(source_packets):
        verified, new = validated_call(
            client,
            support_messages(factual, packet),
            lambda v, p=packet: validate_support(v, factual, p),
            {**context, "stage": "faithfulness", "packet": index},
        )
        calls.extend(new)
        for i, decision in enumerate(verified.support):
            if decision.supported:
                decisions[i] = decision.model_dump()
    return {
        "key": identifier,
        "split": item.split,
        "task_id": item.id,
        "system_id": prediction.system_id,
        "type": item.type,
        "protocol_sha256": manifest["protocol_sha256"],
        "coverage_method": method,
        "points": coverage.points,
        "claims": [c.model_dump() for c in coverage.claims],
        "factual_support": decisions,
        "source_packets": len(source_packets),
        "calls": calls,
        "correctness": sum(coverage.points) / len(coverage.points),
        "faithfulness": sum(d["supported"] for d in decisions) / len(decisions)
        if decisions
        else None,
    }


def preflight(root, config, manifest, rows, paragraphs, selected, done):
    stages = 0
    for identifier in selected:
        if identifier in done:
            continue
        item, prediction = rows[identifier]
        if automatic_coverage(item, prediction) is None:
            stages += 1
        # Conservative per-cited-paragraph chunk allowance, without knowing
        # future claim segmentation; actual packets often combine these chunks.
        for pid in prediction.final.citations:
            size = len(paragraphs.get(pid, ""))
            stages += max(1, (size + 1299) // 1300) if size else 0
    known, uncertain, active = ledger_state(root / LEDGER)
    model = getattr(config.models, config.models.judge)
    calls = stages * MAX_FORMAT_ATTEMPTS  # Bounded structural repairs per stage.
    result = {
        "pending_answers": sum(k not in done for k in selected),
        "max_logical_calls": calls,
        "max_tokens": calls * (7000 + MAX_OUTPUT),
        "cost_bound_usd": calls
        * (
            7000 * model.input_usd_per_million_tokens
            + MAX_OUTPUT * model.output_usd_per_million_tokens
        )
        / 1e6,
        "known_global_usd": known,
        "uncertain_global_usd": uncertain + sum(active.values()),
        "hard_cumulative_cap_usd": manifest["spending_cap_usd"],
        "remaining_usd": manifest["spending_cap_usd"] - known - uncertain - sum(active.values()),
        "note": (
            "Bounds, not results; excludes new rubric rounds and ambiguous network retries. "
            "Cap is enforced per request."
        ),
    }
    write_json(root / DIRECTORY / "preflight.json", result)
    print("Phase 6 preflight: " + json_text(result), flush=True)
    return result


def score(root, config, *, scope="calibration", confirm=False, env_file=None, max_items=None):
    if scope not in ("calibration", "all") or (max_items is not None and max_items < 1):
        raise ValueError("Invalid scoring scope or item limit")
    manifest = prepare(root, config, review_method="ai")
    rows, paragraphs, _, _, _ = inputs(root, config)
    selected = manifest["calibration_keys"] if scope == "calibration" else sorted(rows)
    if scope == "all":
        require_calibration(root, manifest)
    done = scores(root, manifest)
    preflight(root, config, manifest, rows, paragraphs, selected, done)
    if not confirm:
        return {"status": "not run"}
    with evaluation_lock(root / "results/evaluation"):
        client = JudgeClient(root, config, manifest, env_file)
        count = 0
        try:
            for identifier in selected:
                if identifier in done:
                    continue
                if max_items is not None and count >= max_items:
                    break
                # Recheck frozen data/source and immutable predictions on resume.
                item, prediction = rows[identifier]
                result = score_one(client, identifier, item, prediction, paragraphs, manifest)
                append_jsonl(root / DIRECTORY / "scores.jsonl", result)
                done[identifier] = result
                count += 1
                manifest["scored_answers"] = len(done)
                write_json(root / MANIFEST, manifest)
                print(f"Judged {len(done)}/{len(rows)}: {identifier}", flush=True)
        finally:
            client.close()
    if all(k in done for k in manifest["calibration_keys"]):
        export_review(root, config, manifest, done)
    return {
        "status": "complete" if all(k in done for k in selected) else "partial",
        "scored_answers": len(done),
    }


def export_review(root, config, manifest, done):
    """The reference reviewer sees claim units and sources, never judge labels."""
    rows, paragraphs, _, _, _ = inputs(root, config)
    path = root / "review/judge_calibration.csv"
    if path.exists():
        if sha256_file(path) != manifest.get("review_export_sha256"):
            raise ValueError("Original calibration export changed")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "sample_id",
        "task_id",
        "system",
        "type",
        "question",
        "gold_points",
        "answer",
        "abstain_reason",
        "factual_claims",
        "gold_paragraphs",
        "cited_paragraphs",
        "covered_points",
        "supported_claims",
        "review_method",
        "reviewer",
        "review_notes",
        "claim_extraction_acceptable",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for identifier in manifest["calibration_keys"]:
            item, p = rows[identifier]
            row = done[identifier]
            writer.writerow(
                {
                    "sample_id": identifier,
                    "task_id": item.id,
                    "system": p.system_id,
                    "type": item.type,
                    "question": item.question,
                    "gold_points": json.dumps(item.gold_answer_points, ensure_ascii=False),
                    "answer": p.final.answer,
                    "abstain_reason": p.final.abstain_reason or "",
                    "factual_claims": json.dumps(
                        [c["text"] for c in row["claims"] if c["factual"]], ensure_ascii=False
                    ),
                    "gold_paragraphs": json.dumps(
                        {i: paragraphs[i] for i in item.gold_support}, ensure_ascii=False
                    ),
                    "cited_paragraphs": json.dumps(
                        {i: paragraphs.get(i, "MISSING") for i in p.final.citations},
                        ensure_ascii=False,
                    ),
                }
            )
    manifest["review_export_sha256"] = sha256_file(path)
    write_json(root / MANIFEST, manifest)
