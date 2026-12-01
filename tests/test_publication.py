"""Release integrity and actual saved-prediction arithmetic, without API calls."""

import asyncio
import json
import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from adalat_agent.config import load_configs
from adalat_agent.data.io import write_json
from adalat_agent.demo.app import build_replay_demo
from adalat_agent.reporting.publication import (
    BUNDLE,
    checked_bundle,
    load_release,
    reproduce,
    safe_path,
)

ROOT = Path(__file__).resolve().parents[1]


def test_saved_release_reproduces_without_http():
    with patch("httpx.Client.request", side_effect=AssertionError("No HTTP permitted")):
        result = reproduce(ROOT, check=True)
    assert result["episodes"] == 400
    assert result["prediction_attempts"] == 567
    assert result["tables"] == 9
    assert result["new_model_calls"] == 0
    assert not result["human_verified"]
    from adalat_agent.reporting.language import PROVENANCE_NOTE

    assert (ROOT / "README.md").read_text().count(PROVENANCE_NOTE) == 1
    assert (ROOT / "results/report.md").read_text().count(PROVENANCE_NOTE) == 1


@pytest.mark.parametrize("name", ["../private", "/etc/passwd", "inputs/../../private"])
def test_publication_rejects_escaping_paths(tmp_path, name):
    with pytest.raises(ValueError, match="escapes"):
        safe_path(tmp_path, name)


def test_corrupt_bundle_stops_before_reporting(tmp_path):
    target = tmp_path / BUNDLE
    shutil.copytree(ROOT / BUNDLE, target)
    (target / "test.jsonl").write_text("corrupted")
    with pytest.raises(ValueError, match="checksum"):
        checked_bundle(tmp_path)


def test_release_has_public_actions_and_attribution():
    directory, manifest = checked_bundle(ROOT)
    _, rows, _, _, traces, paragraphs = load_release(ROOT)
    assert "CC BY 4.0" in manifest["licence"]
    assert "no human labels" in manifest["review"]
    assert all(
        e["kind"] not in ("model_request", "model_response", "metadata")
        for events in traces.values()
        for e in events
    )
    assert all(pid in paragraphs for item, _ in rows.values() for pid in item.gold_support)
    assert (directory / "reference.json").exists()


def test_numeric_judge_tampering_is_detected_even_after_rehash(tmp_path):
    from adalat_agent.data.io import sha256_file

    target = tmp_path / BUNDLE
    shutil.copytree(ROOT / BUNDLE, target)
    path = target / "scores.jsonl"
    lines = path.read_text().splitlines()
    score = json.loads(lines[0])
    score["correctness"] = 0.123
    lines[0] = json.dumps(score)
    path.write_text("\n".join(lines) + "\n")
    manifest = json.loads((target / "manifest.json").read_text())
    manifest["files"]["scores.jsonl"] = sha256_file(path)
    write_json(target / "manifest.json", manifest)
    with pytest.raises(ValueError, match="point decisions"):
        load_release(tmp_path)


def test_replay_demo_uses_saved_dev_answers(monkeypatch):
    monkeypatch.setenv("GRADIO_ANALYTICS_ENABLED", "False")

    async def check():
        with patch("httpx.Client.request", side_effect=AssertionError("No HTTP permitted")):
            app = build_replay_demo(ROOT, load_configs(ROOT / "configs"))
            config = app.get_config_file()
        rendered = json.dumps(config)
        assert "Saved dev replay" in rendered
        assert "not legal advice" in rendered
        assert "Automated evaluation" in rendered
        assert "Evaluation provenance" in rendered
        assert "Replay makes no model calls" in rendered
        assert config["dependencies"][0]["api_name"] == "replay"
        app.close()

    asyncio.run(check())
