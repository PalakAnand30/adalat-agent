"""Traceable research and provisional dev smoke checks, separate from test evaluation."""

import hashlib
from collections import Counter
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from adalat_agent.baselines.systems import run_system
from adalat_agent.data.io import json_text, sha256_file, write_json, write_jsonl
from adalat_agent.models.budget import CostLedger
from adalat_agent.models.cache import ResponseCache
from adalat_agent.models.client import HTTPModelClient, ModelError, load_env_file
from adalat_agent.models.fixture import FixtureClient
from adalat_agent.retrieval.provenance import runtime_provenance
from adalat_agent.tools.runtime import CorpusTools

from .trace import TraceWriter


def clients_for(root, config, ledger, *, fixture=False, use_cache=True):
    clients, readiness = {}, {}
    for role in ("large", "small"):
        model = getattr(config.models, role)
        client = (
            FixtureClient(model, role)
            if fixture
            else HTTPModelClient(
                model, ResponseCache(root / config.models.cache_dir), ledger, use_cache=use_cache
            )
        )
        try:
            identity = client.prepare()
            if not fixture and (
                model.input_usd_per_million_tokens is None
                or model.output_usd_per_million_tokens is None
            ):
                raise ModelError("Verified model input/output prices are missing")
            clients[role] = client
            readiness[role] = {"status": "fixture" if fixture else "ready", "identity": identity}
        except ModelError as exc:
            readiness[role] = {
                "status": "not ready",
                "reason": str(exc),
                "model_id": model.model_id,
            }
            if isinstance(client, HTTPModelClient):
                client.http.close()
    return clients, readiness


def model_status(root: Path, config, env_file: Path | None = None) -> dict:
    load_env_file(env_file)
    clients, readiness = clients_for(root, config, CostLedger(config.eval.max_cost_usd))
    close_resources(clients)
    result = {
        "checked_at": datetime.now(UTC).isoformat(),
        "models": readiness,
        "inference_calls": 0,
        "note": "Metadata checks, not inference validation",
    }
    write_json(root / "results/model_access.json", result)
    return result


def close_resources(clients: dict, corpus=None) -> None:
    for client in clients.values():
        if isinstance(client, HTTPModelClient):
            client.http.close()
    if corpus is not None:
        encoder = corpus.retriever.dense.encoder
        if hasattr(encoder, "close"):
            encoder.close()


def smoke_questions(root: Path, corpus: CorpusTools) -> list[dict]:
    source = corpus.documents[corpus.links[0].source_doc_id].metadata
    motors = [
        doc.metadata
        for doc in corpus.documents.values()
        if doc.metadata.area == "motor_accident_compensation"
    ]
    questions = [
        {
            "id": "smoke-dev-1",
            "question": f"What reasons did the Court give in {source.case_name}? "
            "Use corpus paragraphs.",
        },
        {
            "id": "smoke-dev-2",
            "question": f"Compare the compensation reasoning in {motors[0].case_name} "
            f"and {motors[1].case_name}. Cite both judgments.",
        },
        {
            "id": "smoke-dev-3",
            "question": f"Which earlier in-corpus judgment did {source.case_name} cite, "
            "and what principle did that earlier judgment state? Read and cite both cases.",
        },
    ]
    for row in questions:
        row["purpose"] = "provisional_dev_smoke_not_verified_evaluation"
    path = root / "results/phase3_smoke/questions.jsonl"
    expected = "".join(json_text(row) + "\n" for row in questions)
    if path.exists() and path.read_text(encoding="utf-8") != expected:
        raise ValueError("Provisional smoke questions changed; keep a separate version")
    if not path.exists():
        write_jsonl(path, questions)
    return questions


def smoke_estimate(config, systems: list[str], questions: int = 3) -> dict:
    calls = sum(
        questions
        * (1 if config.eval.systems[system].kind != "agent" else config.agent.budgets.max_steps)
        for system in systems
    )
    tokens = questions * len(systems) * config.agent.budgets.max_total_tokens
    maximum = 0.0
    for system in systems:
        model = getattr(config.models, config.eval.systems[system].model)
        rates = [model.input_usd_per_million_tokens, model.output_usd_per_million_tokens]
        if None in rates:
            return {"max_model_calls": calls, "max_tokens": tokens, "cost_upper_bound_usd": None}
        maximum += questions * config.agent.budgets.max_total_tokens * max(rates) / 1_000_000
    return {"max_model_calls": calls, "max_tokens": tokens, "cost_upper_bound_usd": maximum}


def episode_metadata(config, runtime, pointer, client, purpose):
    return {
        "purpose": purpose,
        "runtime": runtime,
        "model_identity": client.identity,
        "model_config": client.config.model_dump(),
        "prompt_version": config.agent.prompt_version,
        "seed": config.agent.seed,
        "retrieval_index": pointer,
        "budgets": config.agent.budgets.model_dump(),
    }


def agent_provenance(root: Path) -> dict:
    provenance = runtime_provenance(root)
    provenance["python_source_sha256"] = {
        str(path.relative_to(root)): sha256_file(path)
        for path in sorted((root / "src/adalat_agent").rglob("*.py"))
    }
    provenance["uv_lock_sha256"] = sha256_file(root / "uv.lock")
    provenance["dependencies"].update(
        {name: version(name) for name in ("httpx", "pydantic", "gradio", "python-dotenv")}
    )
    return provenance


def smoke_contracts_passed(predictions, config, selected, task_ids, skipped) -> bool:
    """Check plumbing and intended guards; do not score model answer quality.

    Require a normal model finish for each system as well as every requested
    episode. Budget/validation guard exits are expected supported outcomes.
    Transport/tool failures and missing provider usage do not pass this check.
    """
    expected = {(system, task_id) for system in selected for task_id in task_ids}
    if skipped or len(predictions) != len(expected):
        return False
    if {(p.system_id, p.task_id) for p in predictions} != expected:
        return False
    for system in selected:
        if not any(p.system_id == system and p.status == "finished" for p in predictions):
            return False
    for prediction in predictions:
        kind = config.eval.systems[prediction.system_id].kind
        limit = config.agent.budgets.max_steps if kind == "agent" else 1
        if (
            prediction.status not in {"finished", "budget_exhausted", "validation_error"}
            or not prediction.usage_complete
            or prediction.model_calls > limit
            or prediction.input_tokens + prediction.output_tokens
            > config.agent.budgets.max_total_tokens
        ):
            return False
        if prediction.status != "finished" and not prediction.forced_finish:
            return False
        if prediction.status == "validation_error" and not prediction.final.abstain:
            return False
    return True


def run_smoke(
    root: Path,
    config,
    *,
    fixture=False,
    confirm=False,
    env_file=None,
    systems: list[str] | None = None,
    use_cache=True,
) -> dict:
    load_env_file(env_file)
    selected = list(config.eval.systems) if systems is None else systems
    if (
        not selected
        or len(selected) != len(set(selected))
        or set(selected) - set(config.eval.systems)
    ):
        raise ValueError("Choose valid S1–S5 systems")
    estimate = smoke_estimate(config, selected)
    if fixture:
        estimate["cost_upper_bound_usd"] = 0.0
    print("Smoke preflight (upper bounds, not measured usage): " + json_text(estimate), flush=True)
    if not fixture and not confirm:
        raise ValueError("Live smoke inference requires --confirm after reviewing the estimate")
    ledger = CostLedger(config.eval.max_cost_usd)
    clients, readiness = clients_for(root, config, ledger, fixture=fixture, use_cache=use_cache)
    runtime = agent_provenance(root)
    setup = perf_counter()
    corpus, pointer = CorpusTools.from_project(root, config)
    setup_seconds = perf_counter() - setup
    questions = smoke_questions(root, corpus)
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    mode = "fixture" if fixture else "live"
    directory = root / "results/phase3_smoke" / mode / run_id
    directory.mkdir(parents=True, exist_ok=False)
    predictions_path = directory / "predictions.jsonl"
    manifest = {
        "run_id": run_id,
        "mode": mode,
        "status": "running",
        "runtime": runtime,
        "purpose": "contract_test_no_model_inference" if fixture else "provisional_dev_smoke",
        "readiness": readiness,
        "questions_sha256": sha256_file(root / "results/phase3_smoke/questions.jsonl"),
        "retrieval_index": pointer,
        "config": config.model_dump(),
        "estimate": estimate,
        "setup_latency_seconds": setup_seconds,
        "systems": selected,
        "note": "Smoke validity is not answer correctness. Verified splits follow human review.",
    }
    write_json(directory / "manifest.json", manifest)
    predictions, skipped = [], {}
    with predictions_path.open("a", encoding="utf-8") as handle:
        for system in selected:
            role = config.eval.systems[system].model
            if role not in clients:
                skipped[system] = readiness[role]["reason"]
                continue
            client = clients[role]
            for question in questions:
                if (
                    sha256_file(root / "results/phase3_smoke/questions.jsonl")
                    != manifest["questions_sha256"]
                ):
                    raise ValueError("Smoke questions changed during the run")
                episode_id = f"{system}-{question['id']}"
                trace = TraceWriter(
                    directory / "traces" / f"{episode_id}.jsonl",
                    episode_id,
                    episode_metadata(config, runtime, pointer, client, manifest["purpose"]),
                    root=root,
                )
                prediction = run_system(
                    question["id"], system, question["question"], client, corpus, config, trace
                )
                handle.write(prediction.model_dump_json() + "\n")
                handle.flush()
                predictions.append(prediction)
                print(f"{episode_id}: {prediction.status}", flush=True)
    manifest.update(
        status="partial" if skipped else "complete",
        skipped_systems=skipped,
        completed_at=datetime.now(UTC).isoformat(),
        predictions_sha256=sha256_file(predictions_path),
        prediction_count=len(predictions),
        operational_status_counts=dict(Counter(pred.status for pred in predictions)),
        checks_passed=not skipped and all(pred.status == "finished" for pred in predictions),
        contracts_passed=smoke_contracts_passed(
            predictions, config, selected, {q["id"] for q in questions}, skipped
        ),
        contract_check_version="phase3-contract-v1",
        traces_sha256={
            str(path.relative_to(root)): sha256_file(path)
            for path in sorted((directory / "traces").glob("*.jsonl"))
        },
        known_charges_usd=ledger.known_charges,
        uncertain_cost_liability_usd=ledger.uncertain_liability,
    )
    write_json(directory / "manifest.json", manifest)
    latest = {
        "manifest_path": str((directory / "manifest.json").relative_to(root)),
        "predictions_path": str(predictions_path.relative_to(root)),
        "mode": mode,
    }
    write_json(root / "results/phase3_smoke" / f"latest_{mode}.json", latest)
    close_resources(clients, corpus)
    return manifest


def research(root: Path, config, question: str, system: str, *, env_file=None):
    load_env_file(env_file)
    ledger = CostLedger(config.eval.max_cost_usd)
    clients, readiness = clients_for(root, config, ledger)
    role = config.eval.systems[system].model
    if role not in clients:
        raise ModelError(readiness[role]["reason"])
    corpus, pointer = CorpusTools.from_project(root, config)
    runtime = agent_provenance(root)
    task_id = "question-" + hashlib.sha256(question.encode()).hexdigest()[:12]
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    directory = root / "results/interactive" / run_id
    trace = TraceWriter(
        directory / "trace.jsonl",
        task_id,
        episode_metadata(config, runtime, pointer, clients[role], "interactive_research"),
        root=root,
    )
    try:
        result = run_system(task_id, system, question, clients[role], corpus, config, trace)
    finally:
        close_resources(clients, corpus)
    write_json(directory / "prediction.json", result.model_dump(mode="json"))
    return result, corpus
