"""Eligibility uses real decision dates and visible subject text, not boilerplate."""

from pathlib import Path

from adalat_agent.config import load_configs
from adalat_agent.data.metadata import (
    archive_filenames,
    balanced_order,
    normalize_row,
    subject_text,
)


def selection_config():
    return load_configs(Path(__file__).resolve().parents[1] / "configs").data.selection


def test_empty_description_uses_subject_summary_but_ignores_disclaimer():
    row = {
        "title": "Fictional A versus Fictional B",
        "path": "synthetic",
        "description": "",
        "available_languages": "ENG,HIN",
        "decision_date": "02-01-2020",
        "raw_html": "<div id='DisclaimerModal'><p>bail</p></div>"
        "Motor Vehicles Act &ndash; compensation",
    }
    assert "bail" not in subject_text(row)
    result = normalize_row(row, 2021, {"synthetic_EN.pdf"}, selection_config())
    assert result.year == 2020  # Reporting year is not the decision year.
    assert result.source_key == "data/pdf/year=2021/english/synthetic_EN.pdf"
    assert result.area == "motor_accident_compensation"


def test_phrase_boundaries_do_not_classify_bailiff_as_bail():
    row = {
        "title": "Fictional Bailiff",
        "path": "synthetic",
        "available_languages": "ENG",
        "decision_date": "02-01-2020",
    }
    assert normalize_row(row, 2020, {"synthetic_EN.pdf"}, selection_config()) is None


def test_out_of_window_decision_is_excluded():
    row = {
        "title": "Fictional bail",
        "path": "synthetic",
        "available_languages": "ENG",
        "decision_date": "31-12-2009",
    }
    assert normalize_row(row, 2010, {"synthetic_EN.pdf"}, selection_config()) is None


def test_vehicle_registration_without_compensation_context_is_excluded():
    row = {
        "title": "Fictional tax case",
        "path": "synthetic",
        "available_languages": "ENG",
        "decision_date": "02-01-2020",
        "description": "Motor Vehicles Act: registration tax",
    }
    assert normalize_row(row, 2020, {"synthetic_EN.pdf"}, selection_config()) is None


def test_v2_archive_parts_and_deterministic_candidate_order(metadata):
    assert archive_filenames({"parts": [{"files": ["a.pdf"]}, {"files": ["b.pdf"]}]}) == {
        "a.pdf",
        "b.pdf",
    }
    candidates = [metadata.model_copy(update={"doc_id": str(index)}) for index in range(10)]
    assert balanced_order(candidates, 42) == balanced_order(list(reversed(candidates)), 42)
