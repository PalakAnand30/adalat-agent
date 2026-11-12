"""Corpus contracts: stable local paragraph IDs are distinct from printed labels."""

from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class JudgmentMetadata(Record):
    doc_id: str
    case_name: str = Field(min_length=1)
    decision_date: date
    year: int = Field(ge=1950)
    area: str
    source_key: str
    metadata_key: str
    source_path: str
    citations: list[str]
    selection_keywords: list[str]

    @model_validator(mode="after")
    def check_year(self) -> Self:
        if self.year != self.decision_date.year:
            raise ValueError("Metadata year differs from decision date")
        return self


class Paragraph(Record):
    doc_id: str
    para_id: str
    number: int = Field(ge=1)
    text: str = Field(min_length=1)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    source_label: str | None = None

    @model_validator(mode="after")
    def check_identity(self) -> Self:
        if self.para_id != f"{self.doc_id}#p{self.number}":
            raise ValueError("Paragraph ID does not match document and ordinal")
        if self.page_end < self.page_start:
            raise ValueError("Paragraph ends before its start page")
        return self


class Document(Record):
    metadata: JudgmentMetadata
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    parser_version: str
    processing_fingerprint: str
    page_count: int = Field(ge=1)
    body_marker_found: bool
    segmentation: Literal["numbered", "blank_lines"]
    paragraphs: list[Paragraph] = Field(min_length=1)

    @model_validator(mode="after")
    def check_paragraphs(self) -> Self:
        for number, paragraph in enumerate(self.paragraphs, start=1):
            if paragraph.doc_id != self.metadata.doc_id or paragraph.number != number:
                raise ValueError("Paragraphs must be contiguous and belong to this document")
            if paragraph.page_end > self.page_count:
                raise ValueError("Paragraph page lies outside the PDF")
        return self


class CitationMention(Record):
    source_doc_id: str
    source_para_id: str
    raw_text: str
    normalized: str
    kind: Literal["reporter", "case_name"]
    start: int = Field(ge=0)
    end: int = Field(ge=1)
    target_doc_id: str | None = None
    resolution: Literal["resolved", "not_in_corpus", "ambiguous", "self_reference"]

    @model_validator(mode="after")
    def check_span(self) -> Self:
        if self.end <= self.start:
            raise ValueError("Citation span must not be empty")
        if not self.source_para_id.startswith(f"{self.source_doc_id}#p"):
            raise ValueError("Citation paragraph belongs to a different document")
        if self.resolution in ("resolved", "self_reference") and self.target_doc_id is None:
            raise ValueError("Resolved citations need a target")
        if self.resolution in ("not_in_corpus", "ambiguous") and self.target_doc_id is not None:
            raise ValueError("Unresolved citations must not have a target")
        return self


class CitationLink(Record):
    source_doc_id: str
    source_para_id: str
    target_doc_id: str
    matched_forms: list[str] = Field(min_length=1)
