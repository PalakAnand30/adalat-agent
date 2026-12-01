"""Frozen diagnostic inputs and saved rankings are sufficient to reproduce metrics."""

import json

import pytest
from retrieval_fixtures import tiny_config, tiny_records

from adalat_agent.config import BootstrapConfig
from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.eval.bootstrap import bootstrap_mean
from adalat_agent.reporting.retrieval import BEGIN, END, report_retrieval
from adalat_agent.retrieval.sanity import (
    DIRECTORY,
    MODES,
    WORD,
    freeze_queries,
    generate_queries,
    summarize_predictions,
)


def diagnostic_records():
    return [
        record.model_copy(update={"text": record.text + " synthetic descriptive context" * 6})
        for record in tiny_records()
    ]


def test_lookup_generation_is_balanced_unique_and_independent_of_input_order():
    records = diagnostic_records()
    queries = generate_queries(records, tiny_config())
    assert queries == generate_queries(list(reversed(records)), tiny_config())
    assert len({query.doc_id for query in queries}) == 4
    assert sum(query.area == "bail_personal_liberty" for query in queries) == 2
    sources = {record.para_id: record for record in records}
    for query in queries:
        text = sources[query.gold_para_id].text
        words = list(WORD.finditer(text))
        assert (
            query.query
            == text[words[query.source_word_start].start() : words[query.source_word_end - 1].end()]
        )


def test_frozen_diagnostic_cannot_be_silently_replaced(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "adalat_agent.retrieval.sanity.corpus_records", lambda *_: diagnostic_records()
    )
    monkeypatch.setattr(
        "adalat_agent.retrieval.sanity.corpus_inputs", lambda *_: {"synthetic": "fixed"}
    )
    first = freeze_queries(tmp_path, None, tiny_config())
    assert freeze_queries(tmp_path, None, tiny_config()) == first
    path = tmp_path / DIRECTORY / "queries.jsonl"
    path.write_text(path.read_text().replace("synthetic", "changed"))
    with pytest.raises(ValueError, match="Frozen diagnostic"):
        freeze_queries(tmp_path, None, tiny_config())


@pytest.fixture
def saved_rankings(tmp_path):
    directory = tmp_path / DIRECTORY
    queries = generate_queries(diagnostic_records(), tiny_config())
    query_path = directory / "queries.jsonl"
    prediction_path = directory / "runs/synthetic/predictions.jsonl"
    write_jsonl(query_path, [query.model_dump() for query in queries])
    rows = []
    for number, query in enumerate(queries):
        for mode in MODES:
            ranks = [query.gold_para_id, "other#p1"]
            if mode == "bm25" and number == 1 or mode == "dense" and number == 0:
                ranks.reverse()
            rows.append({"query_id": query.id, "retriever": mode, "para_ids": ranks})
    write_jsonl(prediction_path, rows)
    bootstrap = BootstrapConfig(resamples=1000, confidence_level=0.95, seed=42)
    metrics = summarize_predictions(prediction_path, query_path, [1, 5], bootstrap)
    manifest_path = directory / "runs/synthetic/manifest.json"
    write_json(
        manifest_path,
        {
            "run_id": "synthetic",
            "status": "complete",
            "query_count": 4,
            "queries_sha256": sha256_file(query_path),
            "predictions_sha256": sha256_file(prediction_path),
            "retrieval_config": tiny_config().model_dump(),
        },
    )
    summary = {
        "run_id": "synthetic",
        "cutoffs": [1, 5],
        "bootstrap": bootstrap.model_dump(),
        "metrics": metrics,
        "predictions_path": str(prediction_path.relative_to(tmp_path)),
        "queries_path": str(query_path.relative_to(tmp_path)),
        "predictions_sha256": sha256_file(prediction_path),
        "queries_sha256": sha256_file(query_path),
        "run_manifest_path": str(manifest_path.relative_to(tmp_path)),
        "index_generation": "synthetic-test-only",
    }
    write_json(directory / "metrics.json", summary)
    (tmp_path / "README.md").write_text(f"Keep intro.\n{BEGIN}\nold\n{END}\nKeep conclusion.")
    return tmp_path, summary


def test_recall_comes_from_each_querys_exact_source_paragraph(saved_rankings):
    _, summary = saved_rankings
    assert summary["metrics"]["bm25"]["1"]["mean"] == 0.75
    assert summary["metrics"]["dense"]["1"]["mean"] == 0.75
    assert summary["metrics"]["hybrid"]["1"]["mean"] == 1.0
    assert all(summary["metrics"][mode]["5"]["mean"] == 1.0 for mode in MODES)


def test_bootstrap_is_repeatable_and_handles_constant_samples():
    assert bootstrap_mean([0, 1, 0, 1]) == bootstrap_mean([0, 1, 0, 1])
    assert bootstrap_mean([1, 1, 1]) == {"mean": 1.0, "ci_low": 1.0, "ci_high": 1.0, "n": 3}
    with pytest.raises(ValueError, match="nonempty"):
        bootstrap_mean([])


def test_partial_or_duplicate_predictions_cannot_be_reported(saved_rankings):
    root, summary = saved_rankings
    predictions = root / summary["predictions_path"]
    queries = root / summary["queries_path"]
    rows = [json.loads(line) for line in predictions.read_text().splitlines()]
    write_jsonl(predictions, rows[:-1])
    bootstrap = BootstrapConfig.model_validate(summary["bootstrap"])
    with pytest.raises(ValueError, match="partial runs"):
        summarize_predictions(predictions, queries, [1, 5], bootstrap)
    write_jsonl(predictions, rows + rows[:1])
    with pytest.raises(ValueError, match="duplicate"):
        summarize_predictions(predictions, queries, [1, 5], bootstrap)


def test_reports_reproduce_without_model_or_corpus_files(saved_rankings, monkeypatch):
    root, _ = saved_rankings
    monkeypatch.setattr(
        "adalat_agent.retrieval.embeddings.SentenceEncoder.__init__",
        lambda *_args, **_kwargs: pytest.fail("Report tried to load a model"),
    )
    first = report_retrieval(root)
    assert report_retrieval(root) == first
    assert "0.750" in first and "95% CI" in first
    assert (root / "README.md").read_text().startswith("Keep intro.\n")
    assert (root / "README.md").read_text().endswith("\nKeep conclusion.")


def test_retrieval_report_keeps_a_concise_readme_without_table_markers(saved_rankings):
    root, _ = saved_rankings
    text = "# Concise project overview\n\nRead the full report for retrieval details.\n"
    (root / "README.md").write_text(text)
    assert "Recall@" in report_retrieval(root)
    assert (root / "README.md").read_text() == text
    assert (root / "results/retrieval_sanity/report.md").exists()


def test_changed_saved_rankings_are_rejected(saved_rankings):
    root, summary = saved_rankings
    with (root / summary["predictions_path"]).open("a") as handle:
        handle.write("{}\n")
    with pytest.raises(ValueError, match="rankings or frozen queries changed"):
        report_retrieval(root)


def test_alignment_report_uses_saved_checks_from_the_same_index(saved_rankings):
    root, summary = saved_rankings
    write_json(
        root / "results/retrieval_alignment_check.json",
        {
            "index": {"generation": summary["index_generation"]},
            "alignment_passed": True,
            "window_checks": [{"synthetic": True}, {"synthetic": True}],
            "whole_paragraph_lookups": [{"top1_is_source": True}, {"top1_is_source": False}],
        },
    )
    report_retrieval(root)
    report = (root / DIRECTORY / "report.md").read_text()
    assert "passed on 2 re-encoded source windows" in report
    assert "1/2 source paragraphs ranked first" in report
