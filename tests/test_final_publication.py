"""Final claims must retain real denominators and valid metric provenance."""

import json
from pathlib import Path

import pytest

from adalat_agent.data.io import write_json
from adalat_agent.reporting.final_publication import METRICS, derive, generate, render_cv
from adalat_agent.reporting.posthoc_charts import chart_data, charts

ROOT = Path(__file__).resolve().parents[1]


def test_final_cv_has_three_bullets_and_every_source_field_exists():
    facts = derive(ROOT)
    assert facts == json.loads((ROOT / METRICS).read_text())
    lines = [
        line for line in (ROOT / "cv_bullets.md").read_text().splitlines() if line.startswith("- ")
    ]
    assert len(lines) == 3
    for line in lines:
        pointers = line.split(f"<!-- source: {METRICS}::", 1)[1].split(" -->", 1)[0]
        for pointer in pointers.split(";"):
            value = facts
            for key in pointer.strip().split("."):
                value = value[key]
            assert value is not None
    assert facts["comparison"]["paired_agent_minus_rag"]["n"] < facts["benchmark"]["test_questions"]
    assert facts["comparison"]["missing_judge_scores"] > 0


def test_cv_wording_tracks_changed_fixture_metrics_without_mutating_real_results(tmp_path):
    facts = derive(ROOT)
    facts["comparison"]["agent_to_rag_cost_ratio"] = 10.0
    facts["comparison"]["paired_agent_minus_rag"].update(ci_low=0.01, ci_high=0.1)
    write_json(tmp_path / METRICS, facts)
    render_cv(tmp_path)
    text = (tmp_path / "cv_bullets.md").read_text()
    assert "10.0×" in text
    assert "CI includes zero" not in text
    assert "post-hoc" in text and "retained original hybrid" in text


def test_tampered_final_facts_and_missingness_in_chart_data_are_detected(tmp_path):
    # Copy only metric sources; no raw corpus, index, credentials or model is needed.
    actual = derive(ROOT)
    for name in actual["sources_sha256"]:
        write_json(tmp_path / name, json.loads((ROOT / name).read_text()))
    generate(tmp_path)
    corrupted = json.loads((tmp_path / METRICS).read_text())
    corrupted["comparison"]["paired_agent_minus_rag"]["n"] += 1
    write_json(tmp_path / METRICS, corrupted)
    with pytest.raises(ValueError, match="did not reproduce"):
        generate(tmp_path, check=True)
    metric_path = Path("results/v1_1/test_evaluation/metrics.json")
    original = json.loads((ROOT / metric_path).read_text())
    write_json(tmp_path / metric_path, original)
    data = chart_data(original)
    assert data["failure_unclassified_judge_errors"] > 0
    data["failure_unclassified_judge_errors"] = 0
    write_json(tmp_path / metric_path.parent / "charts/inputs.json", data)
    with pytest.raises(ValueError, match="chart inputs"):
        charts(tmp_path, check=True)
