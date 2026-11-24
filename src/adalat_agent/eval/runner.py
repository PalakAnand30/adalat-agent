"""Sequential, resumable S1–S5 runs with no gold answers in model requests.

Only --confirm admits live calls. Fixtures have their own artifact namespace
and cannot open the test gate. All live runs share a durable Phase 5 spend cap.
"""

import fcntl
import hashlib
import json
import math
import random
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from adalat_agent.agent.trace import TraceWriter
from adalat_agent.agent.workflow import agent_provenance, close_resources, episode_metadata
from adalat_agent.baselines.systems import run_system
from adalat_agent.data.io import json_text, sha256_file, write_json
from adalat_agent.models.cache import ResponseCache
from adalat_agent.models.client import HTTPModelClient, ModelError, load_env_file
from adalat_agent.models.fixture import FixtureClient
from adalat_agent.retrieval.provenance import content_hash
from adalat_agent.tools.runtime import CorpusTools

from .contracts import ERROR_STATUSES, EvaluationRecord
from .ledger import PersistentCostLedger, append_jsonl, ledger_state, read_jsonl
from .protocol import (
    DIRECTORY,
    FREEZE,
    estimate,
    frozen_datasets,
    protocol_snapshot,
    require_settings_freeze,
)


@contextmanager
def evaluation_lock(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "evaluation.lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Another evaluation process holds the Phase 5 lock") from exc
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def checked_run(root, mode, run_id):
    if mode not in ("fixture", "live") or Path(run_id).name != run_id:
        raise ValueError("Expected a safe evaluation run ID and mode")
    directory = root / DIRECTORY / mode / run_id
    manifest = json.loads((directory / "manifest.json").read_text())
    if (
        manifest["run_id"] != run_id
        or manifest["mode"] != mode
        or content_hash(manifest["protocol"]) != manifest["protocol_sha256"]
    ):
        raise ValueError("Evaluation manifest identity or protocol checksum changed")
    ledger_path = root / DIRECTORY / mode / "cost_ledger.jsonl"
    ledger_data = ledger_path.read_bytes() if ledger_path.exists() else b""
    size = manifest["ledger_bytes"]
    if (
        len(ledger_data) < size
        or hashlib.sha256(ledger_data[:size]).hexdigest() != manifest["ledger_sha256"]
    ):
        raise ValueError("Saved cost ledger prefix changed")
    path = directory / "predictions.jsonl"
    data = path.read_bytes() if path.exists() else b""
    size = manifest["predictions_bytes"]
    if (
        len(data) < size
        or hashlib.sha256(data[:size]).hexdigest() != manifest["predictions_sha256"]
    ):
        raise ValueError("Saved prediction prefix changed; refusing to resume")
    if manifest["status"] == "complete" and len(data) != size:
        raise ValueError("Completed predictions changed")
    records = [EvaluationRecord.model_validate(r) for r in read_jsonl(path)]
    previous = {}
    expected = {(s, t) for s in manifest["systems"] for t in manifest["task_ids"]}
    for row in records:
        p = row.prediction
        key = (p.system_id, p.task_id)
        if row.run_id != run_id or row.split != manifest["split"] or key not in expected:
            raise ValueError("Prediction belongs to a different run or task")
        if key in previous and (
            row.attempt <= previous[key].attempt
            or previous[key].prediction.status not in ERROR_STATUSES
        ):
            raise ValueError("Duplicate successful episode or invalid retry order")
        previous[key] = row
        trace_path = root / p.trace_path
        if not trace_path.resolve().is_relative_to((directory / "traces").resolve()):
            raise ValueError("Prediction trace is outside its run")
        if not trace_path.is_file():
            raise ValueError("Prediction trace is missing")
    for name, digest in manifest["traces_sha256"].items():
        if not (root / name).resolve().is_relative_to((directory / "traces").resolve()):
            raise ValueError("Manifest trace is outside its run")
        if sha256_file(root / name) != digest:
            raise ValueError("Saved trace changed")
    if manifest["status"] == "complete" and (
        set(previous) != expected
        or any(
            r.prediction.status in ERROR_STATUSES or not r.prediction.usage_complete
            for r in previous.values()
        )
    ):
        raise ValueError("Complete run is missing usable terminal episodes")
    return manifest, records


def effective_records(records):
    """Latest attempts are explicit; all prior failures remain in JSONL history."""
    return {(r.prediction.system_id, r.prediction.task_id): r for r in records}


def _checkpoint(root, directory, run, records, ledger):
    data = (directory / "predictions.jsonl").read_bytes()
    current = effective_records(records)
    ledger_data = ledger.path.read_bytes() if ledger.path.exists() else b""
    run.update(
        updated_at=datetime.now(UTC).isoformat(),
        predictions_bytes=len(data),
        predictions_sha256=hashlib.sha256(data).hexdigest(),
        traces_sha256={
            r.prediction.trace_path: sha256_file(root / r.prediction.trace_path) for r in records
        },
        attempts=len(records),
        episodes=len(current),
        operational_status_counts=dict(Counter(r.prediction.status for r in current.values())),
        cumulative_phase5_known_charges_usd=ledger.known_charges,
        cumulative_phase5_uncertain_liability_usd=ledger.uncertain_liability,
        ledger_bytes=len(ledger_data),
        ledger_sha256=hashlib.sha256(ledger_data).hexdigest(),
    )
    write_json(directory / "manifest.json", run)
    if run["mode"] == "live":
        path = root / run["global_manifest_path"]
        global_manifest = json.loads(path.read_text())
        entries = [r for r in global_manifest["runs"] if r["run_id"] != run["run_id"]]
        entries.append({k: run[k] for k in ("run_id", "split", "status", "manifest_path")})
        global_manifest["runs"] = entries
        global_manifest["status"] = f"phase5_{run['split']}_{run['status']}"
        write_json(path, global_manifest)


def run_evaluation(
    root,
    config,
    *,
    split="dev",
    systems=None,
    confirm=False,
    fixture=False,
    env_file=None,
    resume=None,
    retry_errors=False,
    max_episodes=None,
    spending_cap_usd=None,
):
    root = root.resolve()
    if split not in ("dev", "test"):
        raise ValueError("Choose dev or test")
    if fixture and split != "dev":
        raise ValueError("Fixtures run only on dev and cannot be formal test results")
    if max_episodes is not None and max_episodes < 1:
        raise ValueError("max_episodes must be positive")
    if retry_errors and not resume:
        raise ValueError("Retrying errors requires the original --resume run ID")
    mode = "fixture" if fixture else "live"
    datasets, hashes, global_manifest = frozen_datasets(root, config)
    snapshot = protocol_snapshot(root, config, hashes)
    fingerprint = content_hash(snapshot)
    prior, records = checked_run(root, mode, resume) if resume else (None, [])
    if spending_cap_usd is None:
        spending_cap_usd = (
            prior.get("spending_cap_usd", config.eval.max_cost_usd)
            if prior
            else config.eval.max_cost_usd
        )
    if not math.isfinite(spending_cap_usd) or not 0 < spending_cap_usd <= config.eval.max_cost_usd:
        raise ValueError("Spending cap must be positive and no greater than configs/eval.yaml")
    if prior and spending_cap_usd > prior.get("spending_cap_usd", config.eval.max_cost_usd):
        raise ValueError("Cannot raise a resumed run's original spending cap")
    selected = list(
        (prior["systems"] if prior else config.eval.systems) if systems is None else systems
    )
    if (
        not selected
        or len(set(selected)) != len(selected)
        or set(selected) - set(config.eval.systems)
    ):
        raise ValueError("Choose distinct S1–S5 systems")
    if prior and (
        prior["protocol_sha256"] != fingerprint
        or prior["split"] != split
        or prior["systems"] != selected
    ):
        raise ValueError("Cannot mix changed settings, source, split or systems in a resumed run")
    freeze = require_settings_freeze(root, snapshot) if split == "test" and confirm else None
    if split == "test" and set(selected) != set(config.eval.systems):
        raise ValueError("Formal test runs compare all five frozen systems")
    if split == "dev" and not fixture and (root / FREEZE).exists() and not resume:
        raise ValueError("Settings are frozen; new dev tuning runs are closed")
    items = datasets[split]
    current = effective_records(records)
    rng = random.Random(config.eval.seed)
    ordered = items.copy()
    rng.shuffle(ordered)
    schedule = []
    for item in ordered:
        order = selected.copy()
        rng.shuffle(order)
        for system in order:
            previous = current.get((system, item.id))
            if previous is None or (retry_errors and previous.prediction.status in ERROR_STATUSES):
                schedule.append((system, item))
    counts = Counter(system for system, _ in schedule)
    preflight = estimate(config, counts, fixture=fixture)
    ledger_path = root / DIRECTORY / mode / "cost_ledger.jsonl"
    known, uncertain, active = ledger_state(ledger_path)
    preflight.update(
        split=split,
        mode=mode,
        dataset_hashes=hashes,
        protocol_sha256=fingerprint,
        cumulative_known_charges_usd=known,
        cumulative_uncertain_liability_usd=uncertain + sum(active.values()),
        remaining_spending_cap_usd=max(
            0, spending_cap_usd - known - uncertain - sum(active.values())
        ),
        session_episode_limit=max_episodes,
        inference_calls=0,
        test_settings_frozen=(root / FREEZE).exists(),
    )
    preflight["effective_phase5_spending_cap_usd"] = spending_cap_usd
    preflight["upper_bound_fits_remaining_cap"] = (
        preflight["cost_upper_bound_usd"] <= preflight["remaining_spending_cap_usd"]
    )
    write_json(root / DIRECTORY / f"preflight_{mode}_{split}.json", preflight)
    print("Evaluation preflight: " + json_text(preflight), flush=True)
    if not fixture and not confirm:
        print(
            "No model calls made. Review this estimate and pass --confirm to proceed.", flush=True
        )
        return {"status": "not run", "preflight": preflight}
    with evaluation_lock(root / DIRECTORY):
        # Recheck inside the lock: another process may have updated this run
        # while this process was performing its preflight.
        if resume:
            locked_run, locked_records = checked_run(root, mode, resume)
            if locked_run != prior or len(locked_records) != len(records):
                raise ValueError("Evaluation changed during preflight; retry from current state")
            if prior["status"] == "complete":
                print("Run is already complete; no model calls or artifact rewrites.", flush=True)
                return prior
        ledger = PersistentCostLedger(ledger_path, spending_cap_usd)
        run_id = resume or datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        directory = root / DIRECTORY / mode / run_id
        if not resume:
            directory.mkdir(parents=True, exist_ok=False)
            (directory / "predictions.jsonl").touch()
        run = prior or {
            "run_id": run_id,
            "mode": mode,
            "split": split,
            "systems": selected,
            "manifest_path": str((directory / "manifest.json").relative_to(root)),
            "global_manifest_path": config.eval.manifest_path,
            "created_at": datetime.now(UTC).isoformat(),
            "purpose": "fixture_contract_only" if fixture else "formal_evaluation_predictions",
            "task_ids": [r.id for r in items],
            "dataset_hashes": hashes,
            "protocol_sha256": fingerprint,
            "protocol": snapshot,
            "review_provenance": global_manifest.get("testset_review"),
            "runtime": agent_provenance(root),
            "model_readiness": {},
            "settings_freeze": freeze,
            "known_charges_at_start_usd": ledger.known_charges,
            "uncertain_liability_at_start_usd": ledger.uncertain_liability,
        }
        run.update(status="running", preflight=preflight, spending_cap_usd=spending_cap_usd)
        _checkpoint(root, directory, run, records, ledger)
        clients, corpus = {}, None
        try:
            load_env_file(env_file)
            for role in sorted({config.eval.systems[s].model for s in selected}):
                model = getattr(config.models, role)
                client = (
                    FixtureClient(model, role)
                    if fixture
                    else HTTPModelClient(
                        model,
                        ResponseCache(root / config.models.cache_dir),
                        ledger,
                    )
                )
                clients[role] = client
                identity = client.prepare()
                if not fixture and identity.get("backend") != model.backend:
                    raise ValueError("Live evaluation requires the configured real model backend")
                old_identity = run["model_readiness"].get(role)
                frozen_identity = freeze["model_readiness"].get(role) if freeze else None
                if (old_identity and old_identity != identity) or (
                    frozen_identity and frozen_identity != identity
                ):
                    raise ValueError("Model identity changed across resume or dev/test freeze")
                run["model_readiness"][role] = identity
            started = perf_counter()
            corpus, pointer = CorpusTools.from_project(root, config)
            run["last_setup_latency_seconds"] = perf_counter() - started
            if pointer != snapshot["index_pointer"]:
                raise ValueError("Loaded retrieval index differs from preflight")
            starts = read_jsonl(directory / "episodes.jsonl")
            attempts = Counter()
            for row in starts:
                key = (row["system"], row["task_id"])
                attempts[key] = max(attempts[key], row["attempt"])
            session_episodes = 0
            for system, item in schedule:
                if max_episodes is not None and session_episodes >= max_episodes:
                    run["stop_reason"] = "session_episode_limit"
                    break
                _, now_hashes, _ = frozen_datasets(root, config)
                if now_hashes != hashes or protocol_snapshot(root, config, now_hashes) != snapshot:
                    raise ValueError("Frozen data or execution source changed during evaluation")
                key = (system, item.id)
                attempts[key] += 1
                attempt = attempts[key]
                episode_id = f"{system}-{item.id}-a{attempt}"
                append_jsonl(
                    directory / "episodes.jsonl",
                    {
                        "system": system,
                        "task_id": item.id,
                        "attempt": attempt,
                        "started_at": datetime.now(UTC).isoformat(),
                    },
                )
                client = clients[config.eval.systems[system].model]
                ledger.context = {
                    "run_id": run_id,
                    "system_id": system,
                    "task_id": item.id,
                    "attempt": attempt,
                }
                trace = TraceWriter(
                    directory / "traces" / f"{episode_id}.jsonl",
                    episode_id,
                    {
                        **episode_metadata(config, run["runtime"], pointer, client, run["purpose"]),
                        "run_id": run_id,
                        "split": split,
                        "test_sha256": hashes["test"],
                        "protocol_sha256": fingerprint,
                        "attempt": attempt,
                    },
                    root=root,
                )
                # Only the question reaches the system. No gold points, support,
                # notes, answerability or question-type labels enter its prompt.
                prediction = run_system(
                    item.id, system, item.question, client, corpus, config, trace
                )
                record = EvaluationRecord(
                    run_id=run_id,
                    split=split,
                    attempt=attempt,
                    prediction=prediction,
                )
                append_jsonl(directory / "predictions.jsonl", record.model_dump(mode="json"))
                records.append(record)
                session_episodes += 1
                _checkpoint(root, directory, run, records, ledger)
                print(f"{episode_id}: {prediction.status}", flush=True)
                _, after_hashes, _ = frozen_datasets(root, config)
                if (
                    after_hashes != hashes
                    or protocol_snapshot(root, config, after_hashes) != snapshot
                ):
                    raise ValueError("Frozen data or execution source changed during an episode")
                if prediction.status in ERROR_STATUSES or not prediction.usage_complete:
                    run["stop_reason"] = prediction.status
                    break
            current = effective_records(records)
            expected = {(s, r.id) for s in selected for r in items}
            run["status"] = (
                "complete"
                if set(current) == expected
                and all(
                    r.prediction.status not in ERROR_STATUSES and r.prediction.usage_complete
                    for r in current.values()
                )
                else "partial"
            )
            if run["status"] == "complete":
                run.pop("stop_reason", None)
                run.pop("stop_detail", None)
        except (ModelError, ValueError, OSError, RuntimeError, KeyboardInterrupt) as exc:
            run.update(status="partial", stop_reason=type(exc).__name__, stop_detail=str(exc))
        finally:
            _checkpoint(root, directory, run, records, ledger)
            close_resources(clients, corpus)
        print(f"Evaluation {run_id}: {run['status']}", flush=True)
        return run
