"""Validated contracts shared by tools, model adapters, traces, and future evaluation."""

from datetime import UTC, datetime
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

SystemId = Literal["S1", "S2", "S3", "S4", "S5"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ToolCall(Contract):
    id: str = Field(min_length=1)
    name: str
    # Preserve malformed JSON so the loop can send one validation-error response.
    arguments: Any


class Message(Contract):
    role: Literal["system", "user", "assistant", "tool"]
    content: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_call_id: str | None = None
    tool_name: str | None = None


class TokenUsage(Contract):
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    source: Literal["provider", "fixture"] = "provider"

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens


class ModelResponse(Contract):
    message: Message
    usage: TokenUsage
    model_id: str
    revision: str | None
    fingerprint: str | None = None
    latency_seconds: float = Field(ge=0)
    original_latency_seconds: float = Field(ge=0)
    cache_hit: bool = False
    cache_key: str | None = None
    nominal_cost_usd: float = Field(ge=0)
    charged_cost_usd: float = Field(ge=0)
    transport_events: list[dict[str, Any]] = Field(default_factory=list)


class FinalAnswer(Contract):
    answer: str = Field(
        description="Concise cited answer; may be empty when abstain=true and a reason is given."
    )
    citations: list[str] = Field(
        description="Unique paragraph IDs used inline in answer. Must be [] when abstain=true."
    )
    abstain: bool
    abstain_reason: str | None = Field(
        description="Brief nonempty reason when abstain=true; null otherwise."
    )

    @model_validator(mode="after")
    def check_abstention(self) -> Self:
        if not self.abstain and not self.answer.strip():
            raise ValueError("An answered question requires nonempty answer text")
        if self.abstain and not (self.abstain_reason or "").strip():
            raise ValueError("Abstention requires a reason")
        if not self.abstain and self.abstain_reason:
            raise ValueError("An answered question must not have an abstention reason")
        if self.abstain and self.citations:
            raise ValueError("Abstention must not assert supporting citations")
        if len(self.citations) != len(set(self.citations)):
            raise ValueError("Citations must be unique paragraph IDs")
        return self


class TestItem(Contract):
    id: str
    type: Literal[
        "single_document_fact", "multi_document_comparison", "citation_tracing", "unanswerable"
    ]
    question: str = Field(min_length=1)
    gold_answer_points: list[str] = Field(min_length=2, max_length=4)
    gold_support: list[str]
    answerable: bool
    split: Literal["dev", "test"]
    verified: bool
    # Historical/unreviewed records may omit this. New review imports always
    # state who verified them; verified=True alone does not mean human review.
    verification_method: Literal["human", "ai"] | None = None
    notes: str

    @model_validator(mode="after")
    def check_support(self) -> Self:
        if self.answerable != (self.type != "unanswerable"):
            raise ValueError("Question type and answerability disagree")
        if self.answerable and not self.gold_support:
            raise ValueError("Answerable items require gold paragraph support")
        if not self.answerable and self.gold_support:
            raise ValueError("Unanswerable items must not assert gold paragraph support")
        return self


class TraceEvent(Contract):
    episode_id: str
    sequence: int = Field(ge=0)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    kind: str
    data: dict[str, Any]


class Prediction(Contract):
    task_id: str
    system_id: SystemId
    question: str
    final: FinalAnswer
    status: Literal[
        "finished",
        "budget_exhausted",
        "validation_error",
        "tool_error",
        "model_error",
        "cost_exhausted",
    ]
    model_id: str
    revision: str | None
    fingerprint: str | None = None
    prompt_version: str
    trace_path: str
    model_calls: int = Field(ge=0)
    tool_calls: int = Field(ge=0)
    valid_tool_calls: int = Field(ge=0)
    malformed_tool_calls: int = Field(ge=0)
    repeated_tool_calls: int = Field(ge=0)
    validation_errors: int = Field(ge=0)
    forced_finish: bool
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    charged_cost_usd: float = Field(ge=0)
    nominal_cost_usd: float = Field(ge=0)
    cache_hits: int = Field(ge=0)
    latency_seconds: float = Field(ge=0)
    retrieved_para_ids: list[str]
    read_para_ids: list[str]
    exposed_para_ids: list[str]
    citation_errors: list[str] = Field(default_factory=list)
    citation_format_warnings: list[str] = Field(default_factory=list)
    usage_complete: bool = True
