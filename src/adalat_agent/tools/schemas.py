"""Exactly five tools; schemas are used for native calling and strict JSON fallback."""

from copy import deepcopy
from typing import Literal, Self

from pydantic import ConfigDict, Field, model_validator

from adalat_agent.retrieval.schemas import SearchQuery
from adalat_agent.schemas import Contract, FinalAnswer


class SearchJudgments(SearchQuery):
    """Search paragraphs with the fixed hybrid index; all filters are optional."""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class ReadDocument(Contract):
    model_config = ConfigDict(extra="forbid", strict=True)
    doc_id: str = Field(min_length=1)
    start_para: int = Field(ge=1)
    end_para: int = Field(ge=1)

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if self.end_para < self.start_para or self.end_para - self.start_para + 1 > 15:
            raise ValueError("Read an ascending range of at most 15 paragraphs")
        return self


class GetCitations(Contract):
    doc_id: str = Field(min_length=1)
    direction: Literal["cites", "cited_by"]


class LookupCase(Contract):
    query: str = Field(min_length=1, max_length=1000)


class Finish(FinalAnswer):
    """End the episode with a cited answer or a reasoned abstention."""


SCHEMAS = {
    "search_judgments": SearchJudgments,
    "read_document": ReadDocument,
    "get_citations": GetCitations,
    "lookup_case": LookupCase,
    "finish": Finish,
}
DESCRIPTIONS = {
    "search_judgments": "Hybrid search: paragraph IDs, metadata and snippets. Read for context.",
    "read_document": "Read inclusive paragraph ordinals from one document; at most 15 per call.",
    "get_citations": "Find linked cases and citing paragraphs. Read the targets for holdings.",
    "lookup_case": "Find cases by name or reporter citation, returning matches or not in corpus.",
    "finish": "End with a cited answer, or abstain with a reason when evidence is insufficient.",
}


def tool_definitions(disabled: set[str] | None = None, *, finish_only: bool = False) -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": DESCRIPTIONS[name],
                "parameters": schema.model_json_schema(),
            },
        }
        for name, schema in SCHEMAS.items()
        if name not in (disabled or set()) and (not finish_only or name == "finish")
    ]


def action_schema(definitions: list[dict]) -> dict:
    """Constrain local JSON decoding with the same Pydantic tool contracts."""
    return {
        "anyOf": [
            {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "operation": {"const": item["function"]["name"], "type": "string"},
                    "input": item["function"]["parameters"],
                },
                "required": ["operation", "input"],
            }
            for item in definitions
        ]
    }


def strict_action_schema(definitions: list[dict]) -> dict:
    """Use the object root and required fields mandated by Groq strict output.

    Optional filters already allow null; k becomes explicit. Pydantic still
    validates each action, including cross-field ranges and evidence checks.
    """
    schema = {
        "type": "object",
        "properties": {"action": deepcopy(action_schema(definitions))},
        "required": ["action"],
        "additionalProperties": False,
    }

    def visit(value):
        if isinstance(value, dict):
            value.pop("default", None)
            if "const" in value:
                value["enum"] = [value.pop("const")]
            if value.get("type") == "object":
                value["required"] = list(value.get("properties", {}))
                value["additionalProperties"] = False
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(schema)
    return schema
