"""Retrieval contracts retain paragraph identity independently of dense windows."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RetrievalRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    doc_id: str
    para_id: str
    case_name: str
    year: int
    area: str
    text: str = Field(min_length=1)


class SearchQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=4000)
    area: str | None = None
    year_from: int | None = Field(default=None, ge=1950)
    year_to: int | None = Field(default=None, ge=1950)
    k: int = Field(default=8, ge=1, le=100)

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        if (
            self.year_from is not None
            and self.year_to is not None
            and self.year_from > self.year_to
        ):
            raise ValueError("year_from must not exceed year_to")
        return self


class SearchHit(RetrievalRecord):
    score: float = Field(allow_inf_nan=False)
    retriever: Literal["bm25", "dense", "hybrid"]
    snippet: str


class DenseWindow(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    para_id: str
    record_index: int = Field(ge=0)
    start_char: int = Field(ge=0)
    end_char: int = Field(ge=1)
    token_count: int = Field(ge=1)

    @model_validator(mode="after")
    def check_span(self) -> Self:
        if self.end_char <= self.start_char:
            raise ValueError("Dense window must have nonempty source text")
        return self


class LookupQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str
    query: str
    gold_para_id: str
    doc_id: str
    area: str
    source_word_start: int = Field(ge=0)
    source_word_end: int = Field(ge=1)
