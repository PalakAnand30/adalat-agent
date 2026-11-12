"""Reporting must use saved data and preserve hand-written README content."""

import json

import pytest

from adalat_agent.reporting.corpus import BEGIN, END, update_corpus_readme


def test_report_reads_saved_counts_and_preserves_surrounding_text(tmp_path):
    stats = {
        "target_documents": 1400,
        "documents": 1234,
        "paragraphs": 5678,
        "tokens": 9012,
        "citation_links": 34,
        "case_citation_edges": 12,
        "eligible_metadata_candidates": 1400,
        "quality_passed_candidates": 1300,
        "excluded_candidates": 100,
        "documents_per_area": {"synthetic_area": 1234},
        "documents_per_year": {"2020": 1234},
    }
    path = tmp_path / "synthetic_stats.json"
    path.write_text(json.dumps(stats))
    readme = tmp_path / "README.md"
    readme.write_text(f"Keep this introduction.\n{BEGIN}\nold\n{END}\nKeep this conclusion.")
    update_corpus_readme(path, readme)
    result = readme.read_text()
    assert result.startswith("Keep this introduction.\n")
    assert result.endswith("\nKeep this conclusion.")
    assert "| Documents | 1,234 |" in result
    assert "| synthetic area | 1,234 |" in result
    assert "old" not in result


def test_missing_report_markers_do_not_overwrite_readme(tmp_path):
    stats = tmp_path / "stats.json"
    stats.write_text(
        json.dumps(
            {
                "target_documents": 0,
                "documents": 0,
                "paragraphs": 0,
                "tokens": 0,
                "citation_links": 0,
                "case_citation_edges": 0,
                "eligible_metadata_candidates": 0,
                "quality_passed_candidates": 0,
                "excluded_candidates": 0,
                "documents_per_area": {},
                "documents_per_year": {},
            }
        )
    )
    readme = tmp_path / "README.md"
    readme.write_text("Keep this document.")
    with pytest.raises(ValueError, match="markers"):
        update_corpus_readme(stats, readme)
    assert readme.read_text() == "Keep this document."
