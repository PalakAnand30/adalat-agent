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
                # Scripted Python actions make no provider requests. Account
                # admission limits are tested with HTTP mocks and guard tests.
                "max_input_tokens": None,
            }
        )
        self.identity = {
            "backend": "fixture",
            "model_id": self.config.model_id,
            "revision": "scripted-contract-v1",
            "account_input_limit_applied": False,
        }

    def prepare(self):
        return self.identity

    def complete(self, messages, tools, **kwargs):
        last = messages[-1]
        tool_name, content = last.tool_name, last.content
        if last.role == "user" and content.startswith("Action result for "):
            header, content = content.split("\n", 1)
            tool_name = header.removeprefix("Action result for ").removesuffix(":")
        names = {tool["function"]["name"] for tool in tools}
        arguments = {
            "answer": "Fixture contract check abstained; no language model was run.",
            "citations": [],
            "abstain": True,
            "abstain_reason": "Fixture-only execution",
        }
        name = "finish"
        if tool_name == "search_judgments":
            results = payload(content).get("results", [])
            if results:
                row = results[0]
                number = int(row["para_id"].split("#p")[1])
                name, arguments = (
                    "read_document",
                    {"doc_id": row["doc_id"], "start_para": number, "end_para": number},
                )
        elif tool_name == "read_document":
            rows = payload(content).get("paragraphs", [])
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
        message = (
            Message(role="assistant", content=json.dumps({"operation": name, "input": arguments}))
            if self.config.tool_protocol == "json"
            else Message(
                role="assistant",
                tool_calls=[ToolCall(id="fixture-call", name=name, arguments=arguments)],
            )
        )
        return ModelResponse(
            message=message,
            usage=TokenUsage(input_tokens=0, output_tokens=0, source="fixture"),
            model_id=self.config.model_id,
            revision="scripted-contract-v1",
            latency_seconds=0.0,
            original_latency_seconds=0.0,
            nominal_cost_usd=0.0,
            charged_cost_usd=0.0,
        )
