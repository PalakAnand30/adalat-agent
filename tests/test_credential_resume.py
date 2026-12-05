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
    "credential_resume", Path(__file__).parents[1] / "scripts/archive/resume_dev_credentials.py"
)
wrapper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wrapper)


def setup_runner(tmp_path, monkeypatch, outcomes, *, split="dev"):
    config = load_configs()
    target = config.models.large.api_key_env
    monkeypatch.setenv("KEY_A", "secret-alpha")
    monkeypatch.setenv("KEY_B", "secret-beta")
    monkeypatch.setenv(target, "original-secret")
    state = {
        "split": split,
        "status": "partial",
        "protocol_sha256": "frozen-protocol",
        "episodes": 0,
    }
    history, seen = [], []
    monkeypatch.setattr(wrapper, "checked_run", lambda *a: (dict(state), history.copy()))

    def run(root, passed_config, **kwargs):
        assert passed_config is config
        assert kwargs["split"] == split
        assert kwargs["resume"] == "run"
        assert "spending_cap_usd" not in kwargs
        if not kwargs.get("confirm"):
            return {"status": "not run"}
        assert kwargs["max_episodes"] == 1
        seen.append(os.environ[target])
        code = outcomes[len(seen) - 1]
        trace = Path(f"trace-{len(seen)}.jsonl")
        if code == "network":
            append_jsonl(
                root / trace,
                {
                    "kind": "model_error",
                    "data": {
                        "error": "groq inference connection failed; billing is uncertain",
                        "transport_events": [],
                    },
                },
            )
        elif code != 200:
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


def test_request_size_rejection_does_not_exclude_later_questions(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [429, 200, 200])
    monkeypatch.setattr(
        wrapper,
        "rejection",
        lambda root, rows: (
            {"http_status": 429, "scope": "episode"}
            if rows[-1].prediction.trace_path.name == "trace-1.jsonl"
            else None
        ),
    )
    result = wrapper.rotate(tmp_path, config, "run", ["KEY_A", "KEY_B"], confirm=True)
    assert result["status"] == "complete"
    assert seen == ["secret-alpha", "secret-beta", "secret-alpha"]


def test_request_size_rejection_is_classified_without_logging_body(tmp_path):
    trace = tmp_path / "trace.jsonl"
    append_jsonl(
        trace,
        {
            "kind": "model_error",
            "data": {"transport_events": [{"http_status": 429, "error_cache_key": "error-size"}]},
        },
    )
    cached = tmp_path / "results/cache/error-size.json"
    cached.parent.mkdir(parents=True)
    cached.write_text(
        json.dumps({"raw_response": {"error": {"message": "Request too large for model"}}})
    )
    outcome = wrapper.rejection(
        tmp_path, [SimpleNamespace(prediction=SimpleNamespace(trace_path=trace))]
    )
    assert outcome == {"http_status": 429, "retry_after_seconds": None, "scope": "episode"}


def test_quota_pacing_waits_and_retries_after_refill(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [429, 429, 200])
    now, waits = [1000.0], []
    monkeypatch.setattr(wrapper, "time", lambda: now[0])

    def wait(seconds):
        waits.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(wrapper, "sleep", wait)
    result = wrapper.rotate(
        tmp_path, config, "run", ["KEY_A", "KEY_B"], confirm=True, wait_for_quota=True
    )
    assert result["status"] == "complete"
    assert seen == ["secret-alpha", "secret-beta", "secret-alpha"]
    assert sum(waits) >= 300
    assert max(waits) <= 60
    assert os.environ[config.models.large.api_key_env] == "original-secret"


def test_pacing_does_not_retry_an_unsupported_request_forever(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [429, 429])
    monkeypatch.setattr(wrapper, "rejection", lambda *a: {"http_status": 429, "scope": "episode"})
    monkeypatch.setattr(wrapper, "sleep", lambda *a: pytest.fail("No quota refill is known"))
    wrapper.rotate(tmp_path, config, "run", ["KEY_A", "KEY_B"], confirm=True, wait_for_quota=True)
    assert len(seen) == 2


def test_pacing_is_bounded_to_one_day(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [429, 429])
    monkeypatch.setattr(
        wrapper,
        "rejection",
        lambda *a: {"http_status": 429, "scope": "credential", "retry_after_seconds": "100000"},
    )
    monkeypatch.setattr(wrapper, "sleep", lambda *a: pytest.fail("Refill exceeds the deadline"))
    wrapper.rotate(tmp_path, config, "run", ["KEY_A", "KEY_B"], confirm=True, wait_for_quota=True)
    assert len(seen) == 2


def test_background_requires_cost_confirmation_and_pacing(tmp_path, monkeypatch):
    config, _ = setup_runner(tmp_path, monkeypatch, [200])
    monkeypatch.setattr(wrapper, "load_env_file", lambda *a: None)
    monkeypatch.setattr(wrapper, "load_configs", lambda: config)
    monkeypatch.setattr(wrapper.sys, "argv", ["worker", "--run-id", "run", "--background"])
    monkeypatch.setattr(
        wrapper.subprocess, "Popen", lambda *a, **k: pytest.fail("Must not start a process")
    )
    with pytest.raises(SystemExit, match="2"):
        wrapper.main()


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


def test_network_recovery_is_opt_in(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, ["network"])
    wrapper.rotate(tmp_path, config, "run", ["KEY_A", "KEY_B"], confirm=True)
    assert seen == ["secret-alpha"]


def test_network_recovery_reuses_same_key_and_preserves_resumer(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, ["network", 200])
    waits = []
    monkeypatch.setattr(wrapper, "sleep", waits.append)
    result = wrapper.rotate(
        tmp_path,
        config,
        "run",
        ["KEY_A", "KEY_B"],
        confirm=True,
        retry_network_errors=True,
    )
    assert result["status"] == "complete"
    assert seen == ["secret-alpha", "secret-alpha"]
    assert waits == [30]
    assert os.environ[config.models.large.api_key_env] == "original-secret"
    journal = read_jsonl(tmp_path / "results/evaluation/live/run/credential_sessions.jsonl")
    recoveries = [r for r in journal if r["event"] == "network_recovery"]
    assert len(recoveries) == 1
    assert recoveries[0]["uncertain_billing_retained"] is True


def test_repeated_network_failure_stops_after_one_recovery(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, ["network", "network"])
    waits = []
    monkeypatch.setattr(wrapper, "sleep", waits.append)
    result = wrapper.rotate(
        tmp_path,
        config,
        "run",
        ["KEY_A", "KEY_B"],
        confirm=True,
        retry_network_errors=True,
    )
    assert result["status"] == "partial"
    assert seen == ["secret-alpha", "secret-alpha"]
    assert waits == [30]


@pytest.mark.parametrize("code", [400, 500])
def test_network_recovery_does_not_retry_other_paid_errors(tmp_path, monkeypatch, code):
    config, seen = setup_runner(tmp_path, monkeypatch, [code])
    wrapper.rotate(
        tmp_path,
        config,
        "run",
        ["KEY_A", "KEY_B"],
        confirm=True,
        retry_network_errors=True,
    )
    assert seen == ["secret-alpha"]


def test_network_error_after_429_is_not_a_definite_rejection(tmp_path):
    trace = tmp_path / "trace.jsonl"
    append_jsonl(
        trace,
        {
            "kind": "model_error",
            "data": {
                "error": "groq inference connection failed; billing is uncertain",
                "transport_events": [{"http_status": 429, "rate_limits": {"retry-after": "1"}}],
            },
        },
    )
    records = [SimpleNamespace(prediction=SimpleNamespace(trace_path=trace))]
    assert wrapper.network_failure(tmp_path, records) is True
    assert wrapper.rejection(tmp_path, records) is None


def test_test_split_requires_explicit_approval_flag(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [200], split="test")
    with pytest.raises(ValueError, match="allow-test"):
        wrapper.rotate(tmp_path, config, "run", ["KEY_A", "KEY_B"], confirm=True)
    assert seen == []


def test_approved_test_split_reaches_the_same_checked_runner(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [200], split="test")
    result = wrapper.rotate(
        tmp_path, config, "run", ["KEY_A", "KEY_B"], confirm=True, allow_test=True
    )
    assert result["status"] == "complete"
    assert seen == ["secret-alpha"]


def test_test_flag_without_confirmation_makes_no_inference_calls(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [200], split="test")
    result = wrapper.rotate(tmp_path, config, "run", ["KEY_A", "KEY_B"], allow_test=True)
    assert result == {"status": "not run"}
    assert seen == []


def test_background_test_cannot_bypass_explicit_flag(tmp_path, monkeypatch):
    config, seen = setup_runner(tmp_path, monkeypatch, [200], split="test")
    monkeypatch.setattr(wrapper, "load_env_file", lambda *a: None)
    monkeypatch.setattr(wrapper, "load_configs", lambda: config)
    monkeypatch.setattr(
        wrapper.sys,
        "argv",
        ["worker", "--run-id", "run", "--background", "--confirm", "--wait-for-quota"],
    )
    monkeypatch.setattr(
        wrapper.subprocess, "Popen", lambda *a, **k: pytest.fail("Test flag is missing")
    )
    with pytest.raises(SystemExit, match="2"):
        wrapper.main()
    assert seen == []


def test_rejection_uses_last_transport_status(tmp_path):
    trace = tmp_path / "trace.jsonl"
    trace.write_text(json.dumps({"kind": "model_error", "data": {"transport_events": []}}) + "\n")
    assert (
        wrapper.rejection(tmp_path, [SimpleNamespace(prediction=SimpleNamespace(trace_path=trace))])
        is None
    )
