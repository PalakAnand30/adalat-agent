"""Operational key selection never changes the frozen model or retries paid errors."""

import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from adalat_agent.config import load_configs
from adalat_agent.eval.ledger import append_jsonl, read_jsonl

spec = importlib.util.spec_from_file_location(
    "credential_resume", Path(__file__).parents[1] / "scripts/resume_dev_credentials.py"
)
wrapper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wrapper)


def setup_runner(tmp_path, monkeypatch, outcomes):
    config = load_configs()
    target = config.models.large.api_key_env
    monkeypatch.setenv("KEY_A", "secret-alpha")
    monkeypatch.setenv("KEY_B", "secret-beta")
    monkeypatch.setenv(target, "original-secret")
    state = {
        "split": "dev",
        "status": "partial",
        "protocol_sha256": "frozen-protocol",
        "episodes": 0,
    }
    history, seen = [], []
    monkeypatch.setattr(wrapper, "checked_run", lambda *a: (dict(state), history.copy()))

    def run(root, passed_config, **kwargs):
        assert passed_config is config
        if not kwargs.get("confirm"):
            return {"status": "not run"}
        assert kwargs["max_episodes"] == 1
        seen.append(os.environ[target])
        code = outcomes[len(seen) - 1]
        trace = Path(f"trace-{len(seen)}.jsonl")
        if code != 200:
            append_jsonl(
                root / trace,
                {
                    "kind": "model_error",
                    "data": {
                        "transport_events": [
                            {"http_status": code, "rate_limits": {"retry-after": "300"}}
                        ]
                    },
                },
            )
        history.append(SimpleNamespace(prediction=SimpleNamespace(trace_path=trace)))
        state.update(
            status="complete" if code == 200 and len(seen) == len(outcomes) else "partial",
            stop_reason="session_episode_limit" if code == 200 else "model_error",
            episodes=len(seen),
        )
        return dict(state)

    monkeypatch.setattr(wrapper, "run_evaluation", run)
    return config, seen


def test_alternates_keys_and_restores_environment(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [200, 200, 200])
    result = wrapper.rotate(tmp_path, config, "run", ["KEY_A", "KEY_B"], confirm=True)
    assert result["status"] == "complete"
    assert seen == ["secret-alpha", "secret-beta", "secret-alpha"]
    assert os.environ[config.models.large.api_key_env] == "original-secret"
    journal = tmp_path / "results/evaluation/live/run/credential_sessions.jsonl"
    assert "secret-" not in journal.read_text()
    assert [r["credential_env"] for r in read_jsonl(journal) if r["event"] == "start"] == [
        "KEY_A",
        "KEY_B",
        "KEY_A",
    ]


def test_shared_quota_stops_after_both_keys_reject(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [429, 429])
    result = wrapper.rotate(tmp_path, config, "run", ["KEY_A", "KEY_B"], confirm=True)
    assert result["status"] == "partial"
    assert seen == ["secret-alpha", "secret-beta"]


@pytest.mark.parametrize("code", [400, 500])
def test_other_failures_never_trigger_another_paid_attempt(tmp_path, monkeypatch, code):
    config, seen = setup_runner(tmp_path, monkeypatch, [code])
    wrapper.rotate(tmp_path, config, "run", ["KEY_A", "KEY_B"], confirm=True)
    assert seen == ["secret-alpha"]


def test_duplicate_keys_are_only_tried_once(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [429])
    monkeypatch.setenv("KEY_B", "secret-alpha")
    wrapper.rotate(tmp_path, config, "run", ["KEY_A", "KEY_B"], confirm=True)
    assert seen == ["secret-alpha"]


def test_no_confirmation_makes_no_inference_call(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [200])
    result = wrapper.rotate(tmp_path, config, "run", ["KEY_A", "KEY_B"])
    assert result == {"status": "not run"}
    assert seen == []
    assert not (tmp_path / "results/evaluation/live/run/credential_sessions.jsonl").exists()


def test_rejection_uses_last_transport_status(tmp_path):
    trace = tmp_path / "trace.jsonl"
    trace.write_text(json.dumps({"kind": "model_error", "data": {"transport_events": []}}) + "\n")
    assert (
        wrapper.rejection(tmp_path, [SimpleNamespace(prediction=SimpleNamespace(trace_path=trace))])
        is None
    )
