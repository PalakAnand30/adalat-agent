"""Drafts remain unverified; only the human-reviewed import creates TestItems."""

from typing import Literal

from pydantic import Field

from adalat_agent.schemas import Contract

QuestionType = Literal[
    "single_document_fact", "multi_document_comparison", "citation_tracing", "unanswerable"
]


class Evidence(Contract):
    para_id: str
    quote: str = Field(min_length=20, max_length=240)


class Draft(Contract):
    seed_id: str
    question: str = Field(min_length=30, max_length=500)
    gold_answer_points: list[str] = Field(min_length=2, max_length=4)
    gold_support: list[str]
    evidence: list[Evidence]
    audit_query: str = Field(min_length=5, max_length=250)


class DraftBatch(Contract):
    candidates: list[Draft]


class SupportCheck(Contract):
    id: str
    points_supported: list[bool]
    question_matches_evidence: bool
    counter_evidence_found: bool
    reason: str


class CheckBatch(Contract):
    checks: list[SupportCheck]


def strict_schema(model) -> dict:
    """Close every object and make nullable fields explicit for strict decoding."""
    schema = model.model_json_schema()

    def visit(value):
        if isinstance(value, dict):
            value.pop("default", None)
            if value.get("type") == "object":
                value["additionalProperties"] = False
                value["required"] = list(value.get("properties", {}))
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(schema)
    return schema


def draft_schema(seeds, per_seed=1):
    schema = strict_schema(DraftBatch)
    schema["properties"]["candidates"].update(
        minItems=per_seed * len(seeds), maxItems=per_seed * len(seeds)
    )
    schema["$defs"]["Draft"]["properties"]["seed_id"]["enum"] = [s["id"] for s in seeds]
    properties = schema["$defs"]["Draft"]["properties"]
    if seeds[0].get("type") == "unanswerable":
        properties["gold_support"]["maxItems"] = 0
        properties["evidence"]["maxItems"] = 0
    else:
        properties["gold_support"]["minItems"] = 1
        properties["evidence"]["minItems"] = 2
    return schema


def check_schema(identifiers):
    schema = strict_schema(CheckBatch)
    schema["properties"]["checks"].update(minItems=len(identifiers), maxItems=len(identifiers))
    schema["$defs"]["SupportCheck"]["properties"]["id"]["enum"] = sorted(identifiers)
    return schema
