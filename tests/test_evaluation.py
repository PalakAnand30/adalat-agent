"""Evaluation safety with synthetic data and scripted models; no network calls."""

import json
from types import SimpleNamespace

import pytest

from adalat_agent.config import load_configs
from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.data.schemas import Document, Paragraph
from adalat_agent.eval.diagnostics import report_evaluation
from adalat_agent.eval.ledger import PersistentCostLedger, ledger_state
from adalat_agent.eval.protocol import DIRECTORY, freeze_settings, frozen_datasets
from adalat_agent.eval.runner import checked_run, evaluation_lock, run_evaluation
from adalat_agent.models.budget import BudgetExceeded
from adalat_agent.models.fixture import FixtureClient
from adalat_agent.schemas import TestItem as BenchmarkItem
from adalat_agent.tools.runtime import CorpusTools


@pytest.fixture
def evaluation(tmp_path, metadata, monkeypatch):
    config = load_configs()
    config.eval.testset.dev_size = config.eval.testset.test_size = 4
    config.models.large.max_input_tokens = None
    source = tmp_path / "src/adalat_agent"
    source.mkdir(parents=True)
    (source / "__init__.py").write_text('"""Synthetic source fingerprint."""\n')
    (tmp_path / "uv.lock").write_text("synthetic lock\n")
    pointer = {"generation": "synthetic", "manifest_sha256": "synthetic"}
    write_json(tmp_path / config.retrieval.index_dir / "current.json", pointer)
    documents = []
    manifest = {
        "runs": [],
        "human_checkpoints": {"judge_calibration": "pending"},
        "testset_review": {"review_method": "ai", "human_verified": False},
    }
    for split in ("dev", "test"):
        for letter in ("a", "b"):
            doc_id = f"{split}-{letter}"
            documents.append(
                Document(
                    metadata=metadata.model_copy(update={"doc_id": doc_id}),
                    source_sha256="0" * 64,
                    parser_version="fixture",
                    processing_fingerprint="fixture",
                    page_count=1,
                    body_marker_found=True,
                    segmentation="numbered",
                    paragraphs=[
                        Paragraph(
                            doc_id=doc_id,
                            para_id=f"{doc_id}#p1",
                            number=1,
                            page_start=1,
                            page_end=1,
                            text="The Court held that prolonged delay justified bail.",
                        )
                    ],
                )
            )
        items = [
            BenchmarkItem(
                id=f"{split}-{number}",
                type=kind,
                question=f"In {split} case {number}, what was decided and for what reason?",
                gold_answer_points=["ONLY_GOLD_SECRET point one", "ONLY_GOLD_SECRET point two"],
                gold_support=[] if kind == "unanswerable" else [f"{split}-a#p1"],
                answerable=kind != "unanswerable",
                split=split,
                verified=True,
                verification_method="ai",
                notes="ONLY_GOLD_SECRET notes",
            )
            for number, kind in enumerate(config.eval.testset.question_types)
        ]
        path = tmp_path / getattr(config.eval.testset, f"{split}_path")
        write_jsonl(path, [i.model_dump() for i in items])
        manifest["test_set" if split == "test" else "dev_set"] = {
            "path": str(path.relative_to(tmp_path)),
            "sha256": sha256_file(path),
        }
    write_json(tmp_path / config.eval.manifest_path, manifest)
    processed = tmp_path / config.data.paths.processed
    write_jsonl(processed / "documents.jsonl", [d.model_dump(mode="json") for d in documents])
    write_jsonl(
        processed / "paragraphs.jsonl", [p.model_dump() for d in documents for p in d.paragraphs]
    )

    (processed / "citation_links.jsonl").write_text("")
    write_json(tmp_path / "results/citation_aliases.jsonl", [])
    write_json(tmp_path / "results/corpus_manifest.json", {"purpose": "synthetic"})

    class Retriever:
        dense = SimpleNamespace(encoder=SimpleNamespace(close=lambda: None))

        def search(self, request, mode):
            doc = documents[2 if "test" in request.query else 0]
            p = doc.paragraphs[0]
            return [
                SimpleNamespace(
                    **p.model_dump(),
                    case_name="Example case",
                    year=2020,
                    area=doc.metadata.area,
                    snippet=p.text,
                )
            ]

    corpus = CorpusTools(documents, [], [], Retriever())
    monkeypatch.setattr(
        "adalat_agent.eval.runner.CorpusTools.from_project", lambda root, cfg: (corpus, pointer)
    )
    monkeypatch.setattr(
        "adalat_agent.eval.runner.agent_provenance",
        lambda root: {"git_commit": "synthetic", "git_dirty": False},
    )

    class LiveScript(FixtureClient):
        """Imitate transport without running inference in tests."""

        def __init__(self, model, cache, ledger):
            super().__init__(model, "large" if model.backend == "groq" else "small")
            self.identity = {"backend": model.backend, "revision": "synthetic"}
            self.ledger = ledger
            self.original_model = model

    monkeypatch.setattr("adalat_agent.eval.runner.HTTPModelClient", LiveScript)
    return tmp_path, config


def test_preflight_does_not_load_models_or_make_calls(evaluation, monkeypatch):
    root, config = evaluation

    def forbidden(*args, **kwargs):
        pytest.fail("Preflight must not load a model or corpus tools")

    monkeypatch.setattr("adalat_agent.eval.runner.HTTPModelClient", forbidden)
    monkeypatch.setattr("adalat_agent.eval.runner.CorpusTools.from_project", forbidden)
    result = run_evaluation(root, config)
    assert result["status"] == "not run"
    assert result["preflight"]["episodes"] == 20
    assert result["preflight"]["max_model_calls"] == 152
    assert result["preflight"]["inference_calls"] == 0
    assert not (root / DIRECTORY / "live").exists()


def test_empty_system_selection_cannot_accidentally_start_all_systems(evaluation):
    root, config = evaluation
    with pytest.raises(ValueError, match="distinct S1"):
        run_evaluation(root, config, fixture=True, systems=[])


def test_stricter_spending_cap_is_retained_and_cannot_be_raised_on_resume(evaluation):
    root, config = evaluation
    first = run_evaluation(root, config, fixture=True, max_episodes=1, spending_cap_usd=0.5)
    assert first["spending_cap_usd"] == 0.5
    with pytest.raises(ValueError, match="Cannot raise"):
        run_evaluation(root, config, fixture=True, resume=first["run_id"], spending_cap_usd=1)
    resumed = run_evaluation(root, config, fixture=True, resume=first["run_id"], max_episodes=1)
    assert resumed["preflight"]["effective_phase5_spending_cap_usd"] == 0.5
    with pytest.raises(ValueError, match="no greater"):
        run_evaluation(root, config, spending_cap_usd=config.eval.max_cost_usd + 1)


def test_completed_resume_does_not_load_backends_or_rewrite_manifest(evaluation, monkeypatch):
    root, config = evaluation
    run = run_evaluation(root, config, fixture=True)
    digest = sha256_file(root / run["manifest_path"])

    def forbidden(*args, **kwargs):
        pytest.fail("A completed resume must not load a model")

    monkeypatch.setattr("adalat_agent.eval.runner.FixtureClient", forbidden)
    resumed = run_evaluation(root, config, fixture=True, resume=run["run_id"])
    assert resumed["status"] == "complete"
    assert sha256_file(root / run["manifest_path"]) == digest


def test_frozen_hash_is_checked_even_on_dev_preflight(evaluation):
    root, config = evaluation
    with (root / config.eval.testset.test_path).open("a") as handle:
        handle.write("{}\n")
    with pytest.raises(ValueError, match="Frozen test hash mismatch"):
        run_evaluation(root, config)


def test_fixture_resume_preserves_attempts_and_original_traces(evaluation):
    root, config = evaluation
    first = run_evaluation(root, config, fixture=True, max_episodes=2)
    directory = root / first["manifest_path"]
    original = (directory.parent / "predictions.jsonl").read_bytes()
    digests = first["traces_sha256"].copy()
    assert first["status"] == "partial" and first["episodes"] == 2
    completed = run_evaluation(root, config, fixture=True, resume=first["run_id"])
    assert completed["status"] == "complete" and completed["episodes"] == 20
    assert (directory.parent / "predictions.jsonl").read_bytes().startswith(original)
    for path, digest in digests.items():
        assert sha256_file(root / path) == digest
    _, records = checked_run(root, "fixture", first["run_id"])
    assert len(records) == len({(r.prediction.system_id, r.prediction.task_id) for r in records})
    assert not json.loads((root / config.eval.manifest_path).read_text())["runs"]
    assert all(
        "ONLY_GOLD_SECRET" not in (root / r.prediction.trace_path).read_text() for r in records
    )


def test_test_gate_requires_complete_live_dev_and_unchanged_settings(evaluation):
    root, config = evaluation
    with pytest.raises(ValueError, match="freeze-eval-settings"):
        run_evaluation(root, config, split="test", confirm=True)
    dev = run_evaluation(root, config, confirm=True)
    assert dev["status"] == "complete"
    freeze = freeze_settings(root, config, dev["run_id"], "Retain synthetic dev-checked settings")
    assert freeze["selection_data"].startswith("dev only")
    changed = config.model_copy(deep=True)
    changed.agent.temperature = 0.5
    with pytest.raises(ValueError, match="changed after settings freeze"):
        run_evaluation(root, changed, split="test", confirm=True)
    test = run_evaluation(root, config, split="test", confirm=True)
    assert test["status"] == "complete"
    assert test["dataset_hashes"] == dev["dataset_hashes"]
    assert test["settings_freeze"]["dev_run"] == dev["run_id"]
    with pytest.raises(ValueError, match="already frozen"):
        freeze_settings(root, config, dev["run_id"], "Cannot replace")
    with pytest.raises(ValueError, match="new dev tuning runs are closed"):
        run_evaluation(root, config, confirm=True)


def test_partial_live_dev_cannot_freeze_settings(evaluation):
    root, config = evaluation
    run = run_evaluation(root, config, confirm=True, max_episodes=2)
    with pytest.raises(ValueError, match="complete live"):
        freeze_settings(root, config, run["run_id"], "Insufficient dev evidence")


def test_fixture_cannot_run_test_or_become_live_dev_evidence(evaluation):
    root, config = evaluation
    with pytest.raises(ValueError, match="Fixtures run only on dev"):
        run_evaluation(root, config, split="test", fixture=True)
    run = run_evaluation(root, config, fixture=True)
    with pytest.raises(ValueError, match="fixtures cannot select"):
        freeze_settings(root, config, run["run_id"], "No real model was run")


def test_unknown_model_prices_block_live_preflight(evaluation):
    root, config = evaluation
    config.models.large.input_usd_per_million_tokens = None
    with pytest.raises(ValueError, match="Verified input/output prices"):
        run_evaluation(root, config)


def test_ai_review_cannot_silently_become_human_review(evaluation):
    root, config = evaluation
    path = root / config.eval.manifest_path
    manifest = json.loads(path.read_text())
    manifest["testset_review"]["review_method"] = "human"
    write_json(path, manifest)
    with pytest.raises(ValueError, match="verification method differs"):
        run_evaluation(root, config)


def test_last_episode_integrity_change_cannot_complete_a_run(evaluation, monkeypatch):
    root, config = evaluation
    from adalat_agent.eval import runner

    original = runner.run_system

    def changed(*args, **kwargs):
        prediction = original(*args, **kwargs)
        (root / "src/adalat_agent/__init__.py").write_text("# changed during a model request\n")
        return prediction

    monkeypatch.setattr(runner, "run_system", changed)
    run = run_evaluation(root, config, fixture=True, max_episodes=1)
    assert run["status"] == "partial" and run["attempts"] == 1
    assert "changed during an episode" in run["stop_detail"]


def test_dev_manifest_change_after_settings_freeze_blocks_test(evaluation):
    root, config = evaluation
    dev = run_evaluation(root, config, confirm=True)
    freeze_settings(root, config, dev["run_id"], "Retain the dev-checked settings")
    path = root / dev["manifest_path"]
    altered = json.loads(path.read_text())
    altered["updated_at"] = "changed"
    write_json(path, altered)
    with pytest.raises(ValueError, match="dev run.*changed after freeze"):
        run_evaluation(root, config, split="test", confirm=True)


def test_changed_model_identity_blocks_test_before_inference(evaluation, monkeypatch):
    root, config = evaluation
    from adalat_agent.eval import runner

    dev = run_evaluation(root, config, confirm=True)
    freeze_settings(root, config, dev["run_id"], "Retain dev-checked settings")
    monkeypatch.setattr(
        runner.HTTPModelClient, "prepare", lambda self: {"backend": "groq", "revision": "changed"}
    )
    run = run_evaluation(root, config, split="test", confirm=True)
    assert run["status"] == "partial" and run["attempts"] == 0
    assert "Model identity changed" in run["stop_detail"]


def test_live_runs_share_one_persistent_spend_cap(evaluation, monkeypatch):
    root, config = evaluation
    from adalat_agent.eval import runner

    config.eval.max_cost_usd = 0.01
    path = root / DIRECTORY / "live/cost_ledger.jsonl"
    ledger = PersistentCostLedger(path, 0.01)
    reserved = ledger.reserve(1000, 2000, config.models.large)
    ledger.settle(reserved, 0.008)
    original = runner.HTTPModelClient.complete

    def charged(self, *args, **kwargs):
        # The remaining shared cap cannot admit this request; the scripted
        # generation below must never occur. Episode records the budget exit.
        reservation = self.ledger.reserve(1000, 1000, self.original_model)
        self.ledger.settle(reservation, 0.001)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(runner.HTTPModelClient, "complete", charged)
    run = run_evaluation(root, config, confirm=True, systems=["S1"])
    assert run["status"] == "partial"
    assert run["operational_status_counts"] == {"cost_exhausted": 1}
    assert ledger_state(path)[0] == 0.008


def test_cost_journal_tampering_blocks_resume(evaluation):
    root, config = evaluation
    path = root / DIRECTORY / "fixture/cost_ledger.jsonl"
    ledger = PersistentCostLedger(path, 10)
    reservation = ledger.reserve(1000, 1000, config.models.large)
    ledger.settle(reservation, 0.001)
    run = run_evaluation(root, config, fixture=True, max_episodes=1)
    data = path.read_text().replace('"actual": 0.001', '"actual": 0.002')
    path.write_text(data)
    with pytest.raises(ValueError, match="cost ledger prefix changed"):
        run_evaluation(root, config, fixture=True, resume=run["run_id"])


@pytest.mark.parametrize("target", ["predictions", "trace"])
def test_tampered_artifacts_prevent_resume(evaluation, target):
    root, config = evaluation
    run = run_evaluation(root, config, fixture=True, max_episodes=1)
    path = (
        (root / run["manifest_path"]).parent / "predictions.jsonl"
        if target == "predictions"
        else root / next(iter(run["traces_sha256"]))
    )
    data = path.read_text()
    path.write_text(data.replace("fixture", "changed", 1))
    with pytest.raises(ValueError, match="changed"):
        run_evaluation(root, config, fixture=True, resume=run["run_id"])


def test_resume_rejects_protocol_changes(evaluation):
    root, config = evaluation
    run = run_evaluation(root, config, fixture=True, max_episodes=1)
    config.agent.prompt_version = "changed-on-dev"
    with pytest.raises(ValueError, match="Cannot mix changed"):
        run_evaluation(root, config, fixture=True, resume=run["run_id"])


def test_crash_after_trace_before_prediction_keeps_orphan_and_uses_new_attempt(
    evaluation, monkeypatch
):
    root, config = evaluation
    from adalat_agent.eval import runner

    append = runner.append_jsonl

    def interrupted(path, value):
        if path.name == "predictions.jsonl":
            raise KeyboardInterrupt("simulated crash after response")
        return append(path, value)

    monkeypatch.setattr(runner, "append_jsonl", interrupted)
    run = run_evaluation(root, config, fixture=True)
    directory = (root / run["manifest_path"]).parent
    orphan = next((directory / "traces").glob("*.jsonl"))
    original_digest = sha256_file(orphan)
    assert run["status"] == "partial" and run["attempts"] == 0
    monkeypatch.setattr(runner, "append_jsonl", append)
    completed = run_evaluation(root, config, fixture=True, resume=run["run_id"])
    assert completed["status"] == "complete"
    assert sha256_file(orphan) == original_digest
    _, records = checked_run(root, "fixture", run["run_id"])
    assert any(r.attempt == 2 for r in records)


def test_model_errors_are_preserved_and_only_explicitly_retried(evaluation, monkeypatch):
    root, config = evaluation
    from adalat_agent.eval import runner

    original = runner.run_system

    def failed(*args, **kwargs):
        return original(*args, **kwargs).model_copy(
            update={"status": "model_error", "usage_complete": False}
        )

    monkeypatch.setattr(runner, "run_system", failed)
    run = run_evaluation(root, config, fixture=True)
    assert run["status"] == "partial" and run["episodes"] == 1
    monkeypatch.setattr(runner, "run_system", original)
    resumed = run_evaluation(root, config, fixture=True, resume=run["run_id"])
    assert resumed["episodes"] == 20 and resumed["status"] == "partial"
    retried = run_evaluation(root, config, fixture=True, resume=run["run_id"], retry_errors=True)
    assert retried["status"] == "complete" and retried["attempts"] == 21
    _, history = checked_run(root, "fixture", run["run_id"])
    assert history[0].prediction.status == "model_error"
    assert history[-1].attempt == 2


def test_durable_ledger_retains_interrupted_request_liability(tmp_path):
    config = load_configs().models.large
    path = tmp_path / "ledger.jsonl"
    ledger = PersistentCostLedger(path, 1)
    amount = ledger.reserve(1000, 1000, config)
    assert amount > 0
    resumed = PersistentCostLedger(path, 1)
    assert resumed.uncertain_liability == amount
    assert resumed.known_charges == 0
    reserved = resumed.reserve(1000, 1000, config)
    resumed.settle(reserved, 0.001)
    restored = PersistentCostLedger(path, 1)
    assert restored.known_charges == 0.001
    assert restored.uncertain_liability == amount
    with pytest.raises(BudgetExceeded):
        PersistentCostLedger(path, amount + 0.001).reserve(1, 1, config)


def test_definite_rejection_does_not_create_unknown_charges(tmp_path):
    config = load_configs().models.large
    path = tmp_path / "ledger.jsonl"
    ledger = PersistentCostLedger(path, 1)
    amount = ledger.reserve(1000, 1000, config)
    ledger.failed(amount, definitely_rejected=True)
    assert ledger_state(path) == (0, 0, {})
    with path.open("a") as handle:
        handle.write('{"unfinished":')
    with pytest.raises(ValueError, match="Incomplete JSONL"):
        PersistentCostLedger(path, 1)


def test_process_lock_prevents_concurrent_phase5_runs(tmp_path):
    with evaluation_lock(tmp_path):
        with pytest.raises(ValueError, match="Another evaluation"):
            with evaluation_lock(tmp_path):
                pytest.fail("Second process lock must not be admitted")


def test_offline_diagnostics_retain_failures_and_do_not_claim_quality(evaluation):
    root, config = evaluation
    run = run_evaluation(root, config, fixture=True)
    result = report_evaluation(root, config, run["run_id"], fixture=True)
    assert result["mode"] == "fixture"
    assert all(s["correctness"].startswith("not scored") for s in result["systems"].values())
    assert all(s["input_tokens_all_attempts"] == 0 for s in result["systems"].values())
    assert ((root / run["manifest_path"]).parent / "dev_review.csv").is_file()
    frozen_datasets(root, config)
