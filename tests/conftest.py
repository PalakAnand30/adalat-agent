"""Generate tiny PDFs from labelled synthetic page text, without external data."""

import json
from datetime import date
from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from adalat_agent.config import ProcessingConfig
from adalat_agent.data.schemas import JudgmentMetadata


@pytest.fixture
def synthetic_pages():
    path = Path(__file__).parent / "fixtures/numbered_pages.json"
    return json.loads(path.read_text())


@pytest.fixture
def synthetic_pdf(tmp_path, synthetic_pages):
    writer = PdfWriter()
    for text in synthetic_pages:
        page = writer.add_blank_page(width=612, height=1000)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
        )
        commands = ["BT /F1 10 Tf 30 950 Td"]
        for line in text.splitlines():
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            commands.append(f"({escaped}) Tj 0 -12 Td")
        commands.append("ET")
        content = DecodedStreamObject()
        content.set_data("\n".join(commands).encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(content)
    path = tmp_path / "synthetic.pdf"
    writer.write(path)
    return path


@pytest.fixture
def metadata():
    return JudgmentMetadata(
        doc_id="synthetic-a",
        case_name="Fictional Applicant v. Fictional State",
        decision_date=date(2020, 1, 2),
        year=2020,
        area="bail_personal_liberty",
        source_key="data/pdf/year=2020/english/synthetic_EN.pdf",
        metadata_key="metadata/parquet/year=2020/metadata.parquet",
        source_path="synthetic",
        citations=["[2020] 1 SCR 10", "2020 INSC 1"],
        selection_keywords=["bail"],
    )


@pytest.fixture
def processing():
    return ProcessingConfig(
        min_extracted_characters=100,
        min_alphabetic_fraction=0.6,
        paragraph_id_format="{doc_id}#p{number}",
    )
