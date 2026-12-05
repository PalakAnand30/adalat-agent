"""Synthetic failure attribution and sealed reporting; no live inference."""

import csv
import json
from types import SimpleNamespace

import pytest
from test_evaluation import evaluation as evaluation
from test_test_evaluation import FakeJudge, reference_from_synthetic_scores
from test_test_evaluation import completed as completed

from adalat_agent.data.io import sha256_file, write_json
from adalat_agent.eval import test_evaluation
from adalat_agent.eval.calibration import calibrate
from adalat_agent.eval.failures import automatic_label, export_review, import_review, public_steps
from adalat_agent.eval.metrics import compute, report
from adalat_agent.reporting import analysis


def case(
    *,
    answerable=True,
    retrieved=(),
    read=(),
    cited=(),
    abstain=False,
    status="finished",
    correctness=0,
    faithfulness=None,
):
    item = SimpleNamespace(answerable=answerable, gold_support=["a#p1"] if answerable else [])
    pred = SimpleNamespace(
        retrieved_para_ids=list(retrieved),
        read_para_ids=list(read),
        status=status,
        final=SimpleNamespace(citations=list(cited), abstain=abstain),
    )
    return item, pred, {"correctness": correctness, "faithfulness": faithfulness}


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("budget_exhausted", "budget_exhausted"),
        ("validation_error", "tool_error"),
        ("tool_error", "tool_error"),
        ("model_error", "tool_error"),
    ],
)
def test_terminal_failures_precede_retrieval(status, expected):
    assert automatic_label(*case(status=status))["primary_cause"] == expected


def test_direct_gold_read_counts_as_discovery_without_search():
    result = automatic_label(*case(read=["a#p1"], correctness=0.5))
    assert result["method"] == "ai_review_required"
    assert result["signals"]["encountered_gold"] == ["a#p1"]


def test_search_gold_without_reading_is_reading_miss():
    assert automatic_label(*case(retrieved=["a#p1"]))["primary_cause"] == "reading_miss"


def test_faithful_alternate_citation_is_not_a_failure():
    result = automatic_label(*case(cited=["b#p4"], correctness=1, faithfulness=1))
    assert not result["failed"]
    assert result["signals"]["gold_citation_mismatch"]


def test_right_answer_wrong_citation_precedes_discovery_rule():
    result = automatic_label(*case(cited=["b#p4"], correctness=1, faithfulness=0))
    assert result["primary_cause"] == "citation_error"


def test_unanswerable_wrong_flag_fails_even_when_points_covered():
    result = automatic_label(*case(answerable=False, abstain=False, correctness=1))
    assert result["primary_cause"] == "wrong_abstention"


def test_correct_refusal_incomplete_reason_needs_semantic_review():
    result = automatic_label(*case(answerable=False, abstain=True, correctness=0.5))
    assert result["method"] == "ai_review_required"
    assert result["primary_cause"] is None


def test_public_trace_excludes_model_reasoning_and_raw_results():
    events = [
        {"kind": "model_request", "sequence": 0, "data": {"messages": "SECRET"}},
        {"kind": "model_response", "sequence": 1, "data": {"reasoning": "SECRET"}},
        {
            "kind": "tool_call",
            "sequence": 2,
            "data": {"name": "search_judgments", "arguments": {"query": "bail"}},
        },
        {
            "kind": "tool_result",
            "sequence": 3,
            "data": {"name": "search_judgments", "raw": "SECRET", "visible_para_ids": ["a#p1"]},
        },
    ]
    result = public_steps(events)
    assert len(result) == 2 and "SECRET" not in json.dumps(result)
    assert result[1]["visible_para_ids"] == ["a#p1"]


def context():
    return {
        "answer": "An unsupported assertion.",
        "abstain_reason": "",
        "gold_points": ["A fact"],
        "gold_paragraphs": {"a#p1": "A fact"},
        "cited_paragraphs": {},
    }


def complete_review(path, quote=None):
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        fields, rows = reader.fieldnames, list(reader)
    for row in rows:
        c = json.loads(row["context"])
        evidence = quote or (c["answer"] or c["abstain_reason"] or c["gold_points"][0])[:120]
        row.update(
            primary_cause="unsupported_claim",
            review_method="ai",
            reviewer="Synthetic AI",
            review_notes="Synthetic adjudication of a missing supported fact.",
            evidence_quotes=json.dumps([evidence]),
            benchmark_or_judge_issue="false",
        )
    done = path.with_name("failure_review_done.csv")
    with done.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return done


def test_missing_ai_adjudication_is_not_silently_guessed(tmp_path):
    with pytest.raises(ValueError, match="pending"):
        import_review(tmp_path / "missing.csv", {"a": context()})


def test_ai_review_is_evidence_checked_and_context_bound(tmp_path):
    contexts = {"test:S4:a": context()}
    path = tmp_path / "failure_review.csv"
    export_review(path, contexts)
    done = complete_review(path)
    assert import_review(done, contexts)["test:S4:a"]["primary_cause"] == "unsupported_claim"
    complete_review(path, "fabricated quote")
    with pytest.raises(ValueError, match="verbatim"):
        import_review(done, contexts)
    complete_review(path)
    contexts["test:S4:a"]["answer"] = "Changed answer."
    with pytest.raises(ValueError, match="context changed"):
        import_review(done, contexts)


def test_paired_citation_cohort_excludes_unanswerable_zeros():
    rows = [
        {
            "task_id": q,
            "system": system,
            "answerable": q == "a",
            "citation_precision": value,
            "answer_correctness": value,
        }
        for q in ("a", "u")
        for system, value in (("S4", 1.0 if q == "a" else 0), ("S2", 0))
    ]
    result = analysis.paired(rows, "S4", "S2", "citation_precision")
    assert result["n"] == 1 and result["estimate"] == 1
    with pytest.raises(ValueError, match="same question"):
        analysis.paired(rows[:-1], "S4", "S2", "answer_correctness")


@pytest.fixture
def sealed(completed, monkeypatch):
    root, config = completed
    monkeypatch.setattr(test_evaluation, "JudgeClient", FakeJudge)
    test_evaluation.score(root, config, confirm=True)
    manifest = test_evaluation.prepare(root, config, review_method="ai")
    reference_from_synthetic_scores(root, manifest)
    calibrate(root, config, review_method="ai")
    test_evaluation.score(root, config, scope="all", confirm=True)
    metrics = compute(root, config)
    report(root, metrics)
    for name in manifest["protocol"]["source_sha256"]:
        path = root / "results/judging/source_archive" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((root / name).read_bytes())
    names = [
        "results/metrics.json",
        "results/judging/scores.jsonl",
        "results/judging/manifest.json",
        "results/judging/question_metrics.jsonl",
        "results/judging/calibration_agreement.json",
        "review/judge_calibration_done.csv",
    ]
    write_json(
        root / "results/judging/completion.json",
        {
            "status": "complete_under_owner_authorized_ai_review",
            "scored_answers": 40,
            "dataset_hashes": metrics["dataset_hashes"],
            "artifacts": {name: sha256_file(root / name) for name in names},
        },
    )
    (root / "pyproject.toml").write_text("synthetic reporting environment\n")
    directory = root / "results/retrieval_sanity"
    directory.mkdir(parents=True)
    for name in ("predictions", "queries"):
        (directory / (name + ".jsonl")).write_text("{}\n")
    write_json(
        directory / "metrics.json",
        {
            "cutoffs": [1, 5, 8, 10],
            "metrics": {
                mode: {
                    str(k): {"mean": 0.5, "ci_low": 0.1, "ci_high": 0.9, "n": 4}
                    for k in (1, 5, 8, 10)
                }
                for mode in ("bm25", "dense", "hybrid")
            },
            **{
                name + "_path": str((directory / (name + ".jsonl")).relative_to(root))
                for name in ("predictions", "queries")
            },
            **{
                name + "_sha256": sha256_file(directory / (name + ".jsonl"))
                for name in ("predictions", "queries")
            },
        },
    )
    return root, config


def test_sealed_metric_tampering_is_detected(sealed):
    root, config = sealed
    analysis.load_inputs(root, config)
    path = root / "results/metrics.json"
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="artifact changed"):
        analysis.load_inputs(root, config)


def test_full_report_reproduces_without_http_or_mutating_scores(sealed, monkeypatch):
    root, config = sealed
    monkeypatch.setattr("httpx.Client.request", lambda *a, **kw: pytest.fail("No HTTP"))
    prepared = analysis.prepare(root, config)
    if prepared[5]:
        complete_review(root / "review/failure_review.csv")
    before = (root / "results/metrics.json").read_bytes()
    first = analysis.build(root, config)
    report_bytes = (root / "results/report.md").read_bytes()
    chart = root / "results/charts/accuracy_vs_cost.svg"
    chart_bytes = chart.read_bytes()
    manifest_bytes = (root / "results/analysis/manifest.json").read_bytes()
    second = analysis.build(root, config)
    assert first == second
    assert (root / "results/metrics.json").read_bytes() == before
    assert (root / "results/report.md").read_bytes() == report_bytes
    assert chart.read_bytes() == chart_bytes
    assert (root / "results/analysis/manifest.json").read_bytes() == manifest_bytes
    for data in second["failure_counts"]["test"].values():
        assert sum(d["count"] for d in data["categories"].values()) == data["n_failed"]
        assert data["n_questions"] == 4
    assert second["new_api_calls"] == 0
    assert "not performed" in (root / "results/tables/judge_agreement.md").read_text()
    assert "No observed cases" in (root / "results/error_examples.md").read_text()
