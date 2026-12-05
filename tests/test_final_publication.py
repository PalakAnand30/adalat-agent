"""Final claims must retain real denominators and valid metric provenance."""

import json
from pathlib import Path

import pytest

from adalat_agent.data.io import write_json
from adalat_agent.reporting.final_publication import (
    METRICS,
    audit_findings,
    derive,
    generate,
    render_cv,
    retrieval_headline,
)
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


def test_diagnosis_uses_selected_dev_cohort_and_new_metric_values(tmp_path):
    for name in derive(ROOT)["sources_sha256"]:
        write_json(tmp_path / name, json.loads((ROOT / name).read_text()))
    path = tmp_path / "results/v1_1/retrieval_investigation.json"
    study = json.loads(path.read_text())
    selected = study["end_to_end"]["recommended_configuration"]
    study["end_to_end"]["false_abstention_visibility"] = [
        {
            "configuration": configuration,
            "system": system,
            "gold_retrieved": retrieved,
            "gold_read": read,
        }
        for configuration, system, retrieved, read in (
            (selected, "S2", False, False),
            (selected, "S2", True, False),
            (selected, "S4", False, False),
            (selected, "S4", False, True),
            (selected, "S4", True, True),
            ("other_configuration", "S2", False, False),
        )
    ]
    study["cohorts"]["lexical_lookup"]["bm25"]["metrics"]["recall_at_8"]["estimate"] = 0.9
    write_json(path, study)
    facts = derive(tmp_path)
    text = audit_findings(facts)
    assert "90.0/80.0%" in text
    assert facts["retrieval"]["dev_false_abstentions"]["S4"]["gold_seen"] == 2
    assert "1 of 2" in text and "2 of 3" in text and "read gold in 2" in text
    assert "after reading evidence" in text
    assert "main observed bottleneck" in retrieval_headline(facts, link="#audit")
    headline = retrieval_headline(facts, link="#audit")
    assert "S2" not in headline and "S4" not in headline and "/" not in headline
    assert len(headline.split(". ")) == 2


def test_summary_wording_and_single_score_footnote():
    import re

    readme = (ROOT / "README.md").read_text()
    report = (ROOT / "results/report.md").read_text()
    cv = (ROOT / "cv_bullets.md").read_text()
    for text in (readme, report, cv):
        assert not re.search(r"\bowner\b|\bauthoriz\w*\b|protocol[- ]exception", text, re.I)
    for text in (readme, report):
        assert "## v1.1: retrieval audit and replication" in text
        assert text.count("[^unscored]:") == 1
        assert "48.3–50.0%" in text
    assert "Mean steps" in readme and "Input tokens/task" in readme
    assert "Active p50 / p95" not in readme
    assert "long-tail latency" in report and "not pure model compute time" in report
    # Full historical details stay in the versioned report, outside public summaries.
    full = (ROOT / "results/v1_1/test_evaluation/report.md").read_text()
    assert "owner-approved" in full and "protocol" in full
