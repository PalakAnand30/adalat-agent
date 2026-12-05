"""Presentation changes use aggregates and dev timing, preserving measured inputs."""

import copy
import json
import re
from pathlib import Path

import pytest

from adalat_agent.reporting.documentation_audit import (
    check,
    presentation_facts,
    protect_baseline,
    takeaway,
    timing_summary,
)

ROOT = Path(__file__).resolve().parents[1]


def test_timing_separates_recorded_sleep_without_inventing_model_time():
    rows = [
        {
            "split": "dev",
            "system": system,
            "task_id": system,
            "active_seconds": 80,
            "calls": [
                {
                    "kind": "model_response",
                    "elapsed_seconds": 65,
                    "cache_hit": False,
                    "transport": [
                        {"http_status": 429, "retry_wait_seconds": 60},
                        {"http_status": 200},
                    ],
                },
                {
                    "kind": "model_error",
                    "elapsed_seconds": 10,
                    "cache_hit": False,
                    "transport": [{"http_status": 429}],
                },
            ],
        }
        for system in ("S1", "S2", "S4")
    ]
    result = timing_summary(rows)["systems"]["S1"]
    assert result["recorded_retry_wait_seconds"] == 60
    assert result["client_elapsed_excluding_recorded_waits_seconds"] == 15
    assert result["outside_client_elapsed_seconds"] == 5
    assert result["pure_model_time_seconds"] is None
    assert result["timeout_wait_seconds"] is None


def test_latency_investigation_rejects_test_rows():
    with pytest.raises(ValueError, match="Only dev timing"):
        timing_summary([{"split": "test"}])


def test_headline_is_computed_and_conclusion_follows_the_interval():
    metrics = copy.deepcopy(json.loads((ROOT / "results/metrics.json").read_text()))
    metrics["systems"]["S2"]["answer_correctness"]["estimate"] = 0.4
    metrics["systems"]["S4"]["answer_correctness"]["estimate"] = 0.5
    metrics["systems"]["S2"]["cost_usd_per_task"]["estimate"] = 2
    metrics["systems"]["S4"]["cost_usd_per_task"]["estimate"] = 14
    delta = metrics["paired_differences"]["S4_minus_S2"]["answer_correctness"]
    delta.update(ci_low=-0.1, ci_high=0.2)
    text = takeaway(presentation_facts(metrics))
    assert "80.0%" in text and "1/7.0" in text and "does not establish" in text
    delta.update(ci_low=0.01, ci_high=0.2)
    assert "interval favors the agent" in takeaway(presentation_facts(metrics))


def test_saved_inputs_are_protected_and_public_docs_are_concise():
    snapshot = protect_baseline(ROOT)
    facts, timing = check(ROOT)
    assert snapshot["tag"] == "v1.0" and snapshot["sha256"]
    assert facts["new_model_calls"] == facts["new_api_cost_usd"] == 0
    assert "dev only" in timing["scope"]
    assert len((ROOT / "README.md").read_text().split()) < 1000
    banned = re.compile(r"Phase\s+[0-9]+|byte[ -]for[ -]byte|\bworker\b|\brun_id\b", re.I)
    for name in ("README.md", "results/report.md", "cv_bullets.md"):
        if banned.search((ROOT / name).read_text()):
            raise AssertionError(f"Internal process language in public document: {name}")
