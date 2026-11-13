"""Saved smoke artifacts reproduce without a corpus or any model calls."""

import json
import shutil
from pathlib import Path

import pytest

from adalat_agent.agent.workflow import run_smoke, smoke_estimate
from adalat_agent.config import load_configs
from adalat_agent.reporting.agent import load_run, report_agent


@pytest.fixture
def saved_smoke(tmp_path):
    source = Path(__file__).resolve().parents[1]
    shutil.copytree(source / "results/phase3_smoke", tmp_path / "results/phase3_smoke")
    shutil.copyfile(source / "README.md", tmp_path / "README.md")
    return tmp_path


def test_report_replays_without_api_or_corpus(saved_smoke, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    first = report_agent(saved_smoke)
    assert report_agent(saved_smoke) == first
    assert "S3" in first and "Scripted fixture" in first
    assert not (saved_smoke / "data").exists()


@pytest.mark.parametrize("artifact", ["predictions", "trace", "questions"])
def test_tampered_artifacts_block_report(saved_smoke, artifact):
    pointer = json.loads((saved_smoke / "results/phase3_smoke/latest_fixture.json").read_text())
    manifest = json.loads((saved_smoke / pointer["manifest_path"]).read_text())
    path = (
        saved_smoke / pointer["predictions_path"]
        if artifact == "predictions"
        else saved_smoke / next(iter(manifest["traces_sha256"]))
        if artifact == "trace"
        else saved_smoke / "results/phase3_smoke/questions.jsonl"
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
