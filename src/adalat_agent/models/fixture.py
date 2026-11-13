"""Scripted contract tests only. Never offered in the live demo."""

import json

from adalat_agent.schemas import Message, ModelResponse, TokenUsage, ToolCall


def payload(text):
    try:
        return json.loads(text)
    except ValueError:
        return {}


class FixtureClient:
    """Exercise the loop and real corpus tools, without claiming model inference."""

    def __init__(self, config, role):
        self.config = config.model_copy(
            update={
                "model_id": f"fixture-{role}",
                "input_usd_per_million_tokens": 0.0,
                "output_usd_per_million_tokens": 0.0,
            }
        )
        self.identity = {
            "backend": "fixture",
            "model_id": self.config.model_id,
            "revision": "scripted-contract-v1",
        }

    def prepare(self):
        return self.identity

    def complete(self, messages, tools, **kwargs):
        last = messages[-1]
        names = {tool["function"]["name"] for tool in tools}
        arguments = {
            "answer": "Fixture contract check abstained; no language model was run.",
            "citations": [],
            "abstain": True,
            "abstain_reason": "Fixture-only execution",
        }
        name = "finish"
        if last.role == "tool" and last.tool_name == "search_judgments":
            results = payload(last.content).get("results", [])
            if results:
                row = results[0]
                number = int(row["para_id"].split("#p")[1])
                name, arguments = (
                    "read_document",
                    {"doc_id": row["doc_id"], "start_para": number, "end_para": number},
                )
        elif last.role == "tool" and last.tool_name == "read_document":
            rows = payload(last.content).get("paragraphs", [])
            if rows:
                row = rows[0]
                arguments = {
                    "answer": row["text"][:300] + f" [{row['para_id']}]",
                    "citations": [row["para_id"]],
                    "abstain": False,
                    "abstain_reason": None,
                }
        elif last.role == "user" and last.content.startswith("Retrieved corpus evidence:\n"):
            rows = payload(last.content.split("\n", 1)[1]).get("paragraphs", [])
            if rows:
                row = rows[0]
                arguments = {
                    "answer": row["text"][:200] + f" [{row['para_id']}]",
                    "citations": [row["para_id"]],
                    "abstain": False,
                    "abstain_reason": None,
                }
        elif "search_judgments" in names:
            name, arguments = "search_judgments", {"query": last.content[:4000], "k": 1}
        return ModelResponse(
            message=Message(
                role="assistant",
                tool_calls=[ToolCall(id="fixture-call", name=name, arguments=arguments)],
            ),
            usage=TokenUsage(input_tokens=0, output_tokens=0, source="fixture"),
            model_id=self.config.model_id,
            revision="scripted-contract-v1",
            latency_seconds=0.0,
            original_latency_seconds=0.0,
            nominal_cost_usd=0.0,
            charged_cost_usd=0.0,
        )
