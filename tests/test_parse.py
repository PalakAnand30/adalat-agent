"""Exercise actual PDF extraction, layout cleanup, paragraph IDs, and rejection."""

import pytest
from pydantic import ValidationError
from pypdf import PdfWriter

from adalat_agent.data.parse import (
    ExtractionError,
    clean_pages,
    parse_document,
    segment_pages,
)
from adalat_agent.data.schemas import Paragraph


def test_pdf_has_stable_page_backed_paragraphs(synthetic_pdf, metadata, processing):
    first, _ = parse_document(metadata, synthetic_pdf, processing)
    second, _ = parse_document(metadata, synthetic_pdf, processing)
    assert first == second
    assert first.body_marker_found
    assert first.segmentation == "numbered"
    assert [paragraph.para_id for paragraph in first.paragraphs] == [
        f"synthetic-a#p{number}" for number in range(1, 6)
    ]
    assert [p.source_label for p in first.paragraphs] == ["1", "2", "2.1", "2.2", "3"]
    assert first.paragraphs[1].page_start == 1
    assert first.paragraphs[1].page_end == 2
    text = " ".join(paragraph.text for paragraph in first.paragraphs)
    assert "Editorial headnote" not in text
    assert "SUPREME COURT REPORTS" not in text
    assert "WRAPPED CASE NAME" not in text
    assert "(2014) 8 SCC 273" in text
    assert "AIR 1978 SC 597" in text


def test_blank_line_segmentation_preserves_unnumbered_text():
    paragraphs, marker, mode = segment_pages(
        "synthetic", ["JUDGMENT\nFirst fictional paragraph.\n\nSecond fictional paragraph."]
    )
    assert marker and mode == "blank_lines"
    assert [p.text for p in paragraphs] == [
        "First fictional paragraph.",
        "Second fictional paragraph.",
    ]


def test_headnote_discussing_an_order_is_not_a_delivery_marker():
    text = (
        "Editorial headnote. The order passed by the trial court was reversed.\n"
        "the order passed by\nthe trial judge is discussed here.\n"
        "The Judgment of the Court was delivered by\nFICTIONAL JUDGE, J.\n"
        "1. Actual fictional judgment reasoning.\n2. Fictional appeal allowed."
    )
    paragraphs, found, _ = segment_pages("synthetic", [text])
    assert found
    assert paragraphs[0].text == "1. Actual fictional judgment reasoning."
    assert all("headnote" not in paragraph.text for paragraph in paragraphs)


def test_delivery_marker_can_follow_an_scr_margin_letter():
    paragraphs, found, _ = segment_pages(
        "synthetic",
        [
            "Editorial headnote.\nF The Judgment of the Court was delivered by\n"
            "FICTIONAL JUDGE, J.\n1. Fictional reasoning.\n2. Fictional outcome."
        ],
    )
    assert found
    assert paragraphs[0].text == "1. Fictional reasoning."


def test_cleaning_preserves_reporter_numbers_and_ordinary_body_lines():
    assert clean_pages(["1\nA body reference to [2014] 8 SCR 273.\n2"])[0].strip() == (
        "A body reference to [2014] 8 SCR 273."
    )


def test_scanned_blank_pdf_is_rejected(tmp_path, metadata, processing):
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    path = tmp_path / "blank.pdf"
    writer.write(path)
    with pytest.raises(ExtractionError, match="body_marker_not_found"):
        parse_document(metadata, path, processing)


def test_malformed_pdf_is_rejected(tmp_path, metadata, processing):
    path = tmp_path / "invalid.pdf"
    path.write_bytes(b"This is not a PDF.")
    with pytest.raises(ExtractionError, match="pdf_parse_error"):
        parse_document(metadata, path, processing)


def test_quality_and_resource_limits(synthetic_pdf, metadata, processing):
    with pytest.raises(ExtractionError, match="too_little_text"):
        parse_document(
            metadata,
            synthetic_pdf,
            processing.model_copy(
                update={
                    "min_extracted_characters": 100000,
                }
            ),
        )
    with pytest.raises(ExtractionError, match="page_count_outside_limits"):
        parse_document(metadata, synthetic_pdf, processing.model_copy(update={"max_pdf_pages": 1}))
    with pytest.raises(ExtractionError, match="decoded_page_stream_exceeds_limit"):
        parse_document(
            metadata,
            synthetic_pdf,
            processing.model_copy(
                update={
                    "max_decoded_page_bytes": 10,
                }
            ),
        )
    with pytest.raises(ExtractionError, match="low_alphabetic_fraction"):
        parse_document(
            metadata,
            synthetic_pdf,
            processing.model_copy(
                update={
                    "min_alphabetic_fraction": 0.99,
                }
            ),
        )


def test_encrypted_pdf_is_logged_as_unusable(tmp_path, metadata, processing):
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.encrypt("synthetic-test-password")
    path = tmp_path / "encrypted.pdf"
    writer.write(path)
    with pytest.raises(ExtractionError, match="encrypted_pdf"):
        parse_document(metadata, path, processing)


def test_paragraph_contract_rejects_wrong_document_id():
    with pytest.raises(ValidationError, match="Paragraph ID"):
        Paragraph(
            doc_id="a", para_id="b#p1", number=1, text="Synthetic text", page_start=1, page_end=1
        )
