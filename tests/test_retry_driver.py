"""The explicit recovery driver cannot repeatedly retry the same paid failure."""

import json
import runpy
from pathlib import Path


def test_recovery_retries_only_one_provider_json_failure(tmp_path):
    driver = runpy.run_path(
        Path(__file__).resolve().parents[1] / "scripts/archive/resume_testset.py"
    )
    private = tmp_path / "private"
    private.mkdir()
    row = {"status": "error", "stage": "draft", "ids": ["seed"], "trace_path": "trace.jsonl"}
    (private / "calls.jsonl").write_text(json.dumps(row) + "\n")
    trace = {
        "kind": "generation_error",
        "data": {
            "transport_events": [
                {"http_status": 400, "provider_error_code": "json_validate_failed"}
            ]
        },
    }
    (tmp_path / "trace.jsonl").write_text(json.dumps(trace) + "\n")
    run = {"private_dir": "private"}
    assert driver["retryable"](tmp_path, run)
    (private / "calls.jsonl").write_text((json.dumps(row) + "\n") * 2)
    assert not driver["retryable"](tmp_path, run)


def test_recovery_does_not_retry_quota_or_other_provider_errors(tmp_path):
    driver = runpy.run_path(
        Path(__file__).resolve().parents[1] / "scripts/archive/resume_testset.py"
    )
    (tmp_path / "calls.jsonl").write_text(
        json.dumps(
            {"status": "error", "stage": "draft", "ids": ["seed"], "trace_path": "trace.jsonl"}
        )
        + "\n"
    )
    (tmp_path / "trace.jsonl").write_text(
        json.dumps(
            {
                "kind": "generation_error",
                "data": {
                    "transport_events": [
                        {"http_status": 429, "provider_error_code": "rate_limit_exceeded"}
                    ]
                },
            }
        )
        + "\n"
    )
    assert not driver["retryable"](tmp_path, {"private_dir": "."})


def test_recovery_allows_one_explicit_temporary_capacity_response(tmp_path):
    driver = runpy.run_path(
        Path(__file__).resolve().parents[1] / "scripts/archive/resume_testset.py"
    )
    row = {"status": "error", "stage": "draft", "ids": ["seed"], "trace_path": "trace.jsonl"}
    (tmp_path / "calls.jsonl").write_text(json.dumps(row) + "\n")
    (tmp_path / "trace.jsonl").write_text(
        json.dumps(
            {
                "kind": "generation_error",
                "data": {"transport_events": [{"http_status": 503, "error_cache_key": "capacity"}]},
            }
        )
        + "\n"
    )
    cache = tmp_path / "results/cache"
    cache.mkdir(parents=True)
    (cache / "capacity.json").write_text(
        json.dumps(
            {
                "raw_response": {
                    "error": {"message": "Model is currently over capacity. Please back off."}
                }
            }
        )
    )
    assert driver["retryable"](tmp_path, {"private_dir": "."})
    (tmp_path / "calls.jsonl").write_text((json.dumps(row) + "\n") * 2)
    assert not driver["retryable"](tmp_path, {"private_dir": "."})
