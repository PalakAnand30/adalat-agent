"""Saved smoke artifacts reproduce without a corpus or any model calls."""

import json
import shutil
from pathlib import Path

import pytest

from adalat_agent.agent.workflow import run_smoke, smoke_contracts_passed, smoke_estimate
from adalat_agent.artifacts import artifact_path
from adalat_agent.config import load_configs
from adalat_agent.reporting.agent import load_run, report_agent


@pytest.fixture
def saved_smoke(tmp_path):
    source = Path(__file__).resolve().parents[1]
    shutil.copytree(source / "tests/fixtures/smoke", tmp_path, dirs_exist_ok=True)
    (tmp_path / "README.md").write_text(
        "Synthetic reporting harness.\n<!-- BEGIN GENERATED AGENT SMOKE -->\n"
        "<!-- END GENERATED AGENT SMOKE -->\n"
    )
    return tmp_path


def test_report_replays_without_api_or_corpus(saved_smoke, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY2", raising=False)
    first = report_agent(saved_smoke)
    assert report_agent(saved_smoke) == first
    assert "S3" in first and "Fixture episodes" in first
    assert not (saved_smoke / "data").exists()


@pytest.mark.parametrize("artifact", ["predictions", "trace", "questions"])
def test_tampered_artifacts_block_report(saved_smoke, artifact):
    pointer = json.loads((saved_smoke / "results/agent_smoke/latest_fixture.json").read_text())
    manifest = json.loads(artifact_path(saved_smoke, pointer["manifest_path"]).read_text())
    path = (
        artifact_path(saved_smoke, pointer["predictions_path"])
        if artifact == "predictions"
        else artifact_path(saved_smoke, next(iter(manifest["traces_sha256"])))
        if artifact == "trace"
        else saved_smoke / "results/agent_smoke/questions.jsonl"
    )
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ValueError, match="changed"):
        load_run(saved_smoke, "fixture")


def test_live_requires_confirm_before_loading_corpus_or_credentials(tmp_path):
    config = load_configs()
    estimate = smoke_estimate(config, ["S1", "S4"])
    assert estimate["max_model_calls"] == 3 * (1 + config.agent.budgets.max_steps)
    with pytest.raises(ValueError, match="--confirm"):
        run_smoke(tmp_path, config)
    assert not (tmp_path / "results").exists()


def test_smoke_contract_accepts_budget_guard_but_rejects_transport_and_missing_items(saved_smoke):
    manifest, rows = load_run(saved_smoke, "fixture")
    config = load_configs()
    systems = manifest["systems"]
    ids = {p.task_id for p in rows}
    assert smoke_contracts_passed(rows, config, systems, ids, {})
    agent = next(i for i, p in enumerate(rows) if p.system_id == "S4")
    guarded = rows.copy()
    guarded[agent] = rows[agent].model_copy(
        update={"status": "budget_exhausted", "forced_finish": True}
    )
    assert smoke_contracts_passed(guarded, config, systems, ids, {})
    guarded[agent] = rows[agent].model_copy(
        update={"status": "model_error", "usage_complete": False}
    )
    assert not smoke_contracts_passed(guarded, config, systems, ids, {})
    assert not smoke_contracts_passed(rows[:-1], config, systems, ids, {})
    guarded[agent] = rows[agent].model_copy(
        update={"input_tokens": config.agent.budgets.max_total_tokens + 1}
    )
    assert not smoke_contracts_passed(guarded, config, systems, ids, {})
