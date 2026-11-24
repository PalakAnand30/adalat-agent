"""A bounded native-tool/JSON loop with visible validation feedback and forced finish."""

import json
from collections import Counter
from time import perf_counter

from adalat_agent.config import AgentConfig
from adalat_agent.data.io import json_text
from adalat_agent.models.budget import BudgetExceeded, prompt_token_upper_bound
from adalat_agent.models.client import ModelError
from adalat_agent.schemas import FinalAnswer, Message, Prediction, ToolCall
from adalat_agent.tools.runtime import ToolValidationError, compact_result
from adalat_agent.tools.schemas import tool_definitions

from .prompts import system_prompt


def actions_from_message(message: Message, sequence: int) -> list[ToolCall]:
    if message.tool_calls:
        return message.tool_calls
    try:
        value = json.loads(message.content)
        if not isinstance(value, dict):
            raise ValueError("Expected a JSON object")
        if set(value) == {"action"}:
            value = value["action"]
            if not isinstance(value, dict):
                raise ValueError("The action wrapper must contain a JSON object")
        if set(value) == {"name", "arguments"} and isinstance(value["name"], str):
            return [
                ToolCall(id=f"json-{sequence}", name=value["name"], arguments=value["arguments"])
            ]
        if set(value) == {"operation", "input"} and isinstance(value["operation"], str):
            return [
                ToolCall(id=f"json-{sequence}", name=value["operation"], arguments=value["input"])
            ]
        # Some native models return the strict final JSON instead of a tool call.
        if set(value) == {"answer", "citations", "abstain", "abstain_reason"}:
            return [ToolCall(id=f"json-{sequence}", name="finish", arguments=value)]
        raise ValueError("Return a single JSON record with operation and input")
    except (ValueError, TypeError) as exc:
        raise ToolValidationError(f"Malformed model action: {exc}") from exc


class Episode:
    """State is isolated per question; tools hold only the immutable corpus/index."""

    def __init__(
        self,
        task_id,
        system_id,
        question,
        client,
        corpus,
        config: AgentConfig,
        trace,
        *,
        disabled: set[str] | None = None,
        kind: str = "agent",
    ):
        self.task_id, self.system_id, self.question = task_id, system_id, question
        self.client, self.corpus, self.config, self.trace = client, corpus, config, trace
        self.disabled, self.kind = disabled or set(), kind
        self.exposed, self.retrieved, self.read = set(), set(), set()
        self.model_calls = self.tool_calls = self.valid_calls = self.malformed = (
            self.validation_errors
        ) = 0
        self.consecutive_validation_errors = 0
        self.input_tokens = self.output_tokens = self.cache_hits = 0
        self.charged_cost = self.nominal_cost = 0.0
        self.repeated = 0
        self.signatures = Counter()
        self.fingerprint = None
        self.revision = client.identity.get("revision")
        self.forced = False
        self.usage_complete = True
        self.citation_errors = []
        self.citation_format_warnings = []

    def result_message(self, call: ToolCall, content: str) -> Message:
        if self.client.config.tool_protocol == "json":
            return Message(role="user", content=f"Action result for {call.name}:\n{content}")
        return Message(role="tool", tool_call_id=call.id, tool_name=call.name, content=content)

    def prepare_tool_result(self, messages, call, raw, definitions):
        """Fit visible evidence before exposing IDs or spending the next request.

        A fixed result ceiling can exceed the remaining input space. Clip only
        this result, retain its raw trace, and let the model choose a supported
        finish or abstention. The admission guard still handles exhausted space.
        """
        marker = self.config.budgets.truncation_marker
        size = self.config.budgets.max_tool_result_characters
        minimum = len(marker) + 101
        limit = self.client.config.max_input_tokens
        while True:
            output = compact_result(raw, size, marker)
            message = self.result_message(call, output.content)
            bound = self.prompt_bound(messages + [message], definitions)
            if limit is not None and bound >= limit - 1500:
                message.content += (
                    "\nApplication budget: input space is nearly full. Finish with supported "
                    "evidence or abstain; additional reading may not fit."
                )
                bound = self.prompt_bound(messages + [message], definitions)
            if limit is None or bound <= limit or size <= minimum:
                return output, message, bound
            size = max(minimum, size - max(1, bound - limit + 256))

    def record_model(self, response) -> None:
        self.trace.write("model_response", response.model_dump(mode="json"))
        self.input_tokens += response.usage.input_tokens
        self.output_tokens += response.usage.output_tokens
        self.charged_cost += response.charged_cost_usd
        self.nominal_cost += response.nominal_cost_usd
        self.cache_hits += int(response.cache_hit)
        self.fingerprint = response.fingerprint
        self.revision = response.revision

    def allowance(self, messages: list[Message], definitions: list[dict]) -> int:
        remaining = self.config.budgets.max_total_tokens - self.input_tokens - self.output_tokens
        bound = self.prompt_bound(messages, definitions)
        input_limit = self.client.config.max_input_tokens
        if input_limit is not None and bound > input_limit:
            return 0
        headroom = min(remaining, self.client.config.context_window) - bound
        return min(self.config.budgets.max_output_tokens_per_call, max(0, headroom))

    def prompt_bound(self, messages, definitions):
        if hasattr(self.client, "prompt_bound"):
            return self.client.prompt_bound(messages, definitions)
        effective = definitions if self.client.config.tool_protocol == "native" else []
        return prompt_token_upper_bound([message.model_dump() for message in messages], effective)

    def forced_answer(self, reason: str) -> FinalAnswer:
        started = perf_counter()
        self.forced = True
        call = ToolCall(
            id="controller-finish",
            name="finish",
            arguments={
                "answer": "The episode ended without sufficient validated corpus evidence.",
                "citations": [],
                "abstain": True,
                "abstain_reason": reason,
            },
        )
        self.trace.write("tool_call", {**call.model_dump(), "source": "controller", "forced": True})
        final = self.corpus.execute(call)
        self.trace.write(
            "finish",
            {
                "final": final.model_dump(),
                "source": "controller",
                "reason": reason,
                "latency_seconds": perf_counter() - started,
            },
        )
        return final

    def prediction(self, final, status, started):
        return Prediction(
            task_id=self.task_id,
            system_id=self.system_id,
            question=self.question,
            final=final,
            status=status,
            model_id=self.client.config.model_id,
            revision=self.revision,
            fingerprint=self.fingerprint,
            prompt_version=self.config.prompt_version,
            trace_path=self.trace.label,
            model_calls=self.model_calls,
            tool_calls=self.tool_calls,
            valid_tool_calls=self.valid_calls,
            malformed_tool_calls=self.malformed,
            repeated_tool_calls=self.repeated,
            validation_errors=self.validation_errors,
            forced_finish=self.forced,
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            charged_cost_usd=self.charged_cost,
            nominal_cost_usd=self.nominal_cost,
            cache_hits=self.cache_hits,
            latency_seconds=perf_counter() - started,
            retrieved_para_ids=sorted(self.retrieved),
            read_para_ids=sorted(self.read),
            exposed_para_ids=sorted(self.exposed),
            citation_errors=self.citation_errors,
            citation_format_warnings=self.citation_format_warnings,
            usage_complete=self.usage_complete,
        )

    def run(self, evidence: dict | None = None, *, started_at: float | None = None) -> Prediction:
        started = perf_counter() if started_at is None else started_at
        baseline = self.kind != "agent"
        definitions = tool_definitions(self.disabled, finish_only=baseline)
        # Share public corpus coverage with every system, including S1. This
        # reveals no case membership, gold support, labels or question answers.
        years = [document.metadata.year for document in self.corpus.documents.values()]
        coverage = {"year_from": min(years), "year_to": max(years)} if years else None
        messages = [
            Message(
                role="system",
                content=system_prompt(
                    self.kind, self.client.config.tool_protocol, definitions, coverage=coverage
                ),
            ),
            Message(role="user", content=self.question),
        ]
        if evidence is not None:
            output = compact_result(
                evidence,
                self.config.budgets.max_tool_result_characters,
                self.config.budgets.truncation_marker,
            )
            self.exposed.update(output.visible_para_ids)
            self.retrieved.update(output.visible_para_ids)
            messages.append(
                Message(role="user", content="Retrieved corpus evidence:\n" + output.content)
            )
            self.trace.write(
                "retrieval_context",
                {
                    "raw": output.raw,
                    "sent_content": output.content,
                    "truncated": output.truncated,
                    "visible_para_ids": output.visible_para_ids,
                },
            )
        turns = 1 if baseline else self.config.budgets.max_steps
        final, status = None, "finished"
        for turn in range(turns):
            force = baseline or turn == turns - 1
            active = tool_definitions(self.disabled, finish_only=force)
            if force and not baseline:
                self.forced = True
                messages.append(
                    Message(
                        role="user",
                        content="Budget reached. Use finish with existing evidence, or abstain.",
                    )
                )
                self.trace.write("budget", {"reason": "last_step", "forced_finish": True})
            allowance = self.allowance(messages, active)
            if allowance < 1:
                reason = "Token/context budget exhausted before another model request"
                bound = self.prompt_bound(messages, active)
                input_limit = self.client.config.max_input_tokens
                if input_limit is not None and bound > input_limit:
                    reason = f"Per-request input budget exhausted: bound {bound} > {input_limit}"
                self.trace.write("budget", {"reason": reason, "forced_finish": True})
                final, status = (
                    self.forced_answer(reason),
                    "budget_exhausted",
                )
                break
            self.trace.write(
                "model_request",
                {
                    "messages": [message.model_dump() for message in messages],
                    "tools": active,
                    "max_output_tokens": allowance,
                    "seed": self.config.seed,
                    "temperature": self.config.temperature,
                    "force_finish": force,
                    "prompt_token_admission_bound": self.prompt_bound(messages, active),
                },
            )
            self.model_calls += 1
            request_started = perf_counter()
            try:
                response = self.client.complete(
                    messages,
                    active,
                    max_output_tokens=allowance,
                    seed=self.config.seed,
                    temperature=self.config.temperature,
                    force_finish=force,
                )
                self.record_model(response)
            except BudgetExceeded as exc:
                if getattr(exc, "response", None) is not None:
                    self.record_model(exc.response)
                self.trace.write(
                    "budget",
                    {"reason": str(exc), "latency_seconds": perf_counter() - request_started},
                )
                final, status = self.forced_answer(str(exc)), "cost_exhausted"
                break
            except ModelError as exc:
                self.usage_complete = False
                self.trace.write(
                    "model_error",
                    {
                        "error": str(exc),
                        "usage_complete": False,
                        "latency_seconds": perf_counter() - request_started,
                        "transport_events": exc.transport_events,
                    },
                )
                final, status = self.forced_answer("Model backend failed; see trace"), "model_error"
                break
            messages.append(response.message)
            calls = response.message.tool_calls
            counted = False
            if self.input_tokens + self.output_tokens > self.config.budgets.max_total_tokens:
                final, status = (
                    self.forced_answer("Provider usage exceeded the token budget"),
                    "budget_exhausted",
                )
                break
            try:
                calls = actions_from_message(response.message, turn)
                self.tool_calls += len(calls)
                counted = True
                if len(calls) != 1:
                    raise ToolValidationError("Use exactly one tool call per model turn")
                call = calls[0]
                arguments = call.arguments
                if isinstance(arguments, str):
                    try:
                        arguments = json.loads(arguments)
                    except ValueError:
                        pass
                signature = json_text({"name": call.name, "arguments": arguments})
                self.repeated += int(self.signatures[signature] > 0)
                self.signatures[signature] += 1
                self.trace.write("tool_call", call.model_dump())
                disabled = self.disabled | (
                    {name for name in self.config.tools if name != "finish"} if force else set()
                )
                tool_started = perf_counter()
                try:
                    result = self.corpus.execute(call, disabled)
                except ToolValidationError:
                    raise
                except (OSError, RuntimeError, ValueError) as exc:
                    self.trace.write(
                        "tool_error",
                        {
                            "name": call.name,
                            "error": str(exc),
                            "latency_seconds": perf_counter() - tool_started,
                        },
                    )
                    final, status = (
                        self.forced_answer("Corpus tool failed; see trace"),
                        "tool_error",
                    )
                    break
                if isinstance(result, FinalAnswer):
                    self.citation_format_warnings = self.corpus.citation_format_warnings(result)
                    self.citation_errors = self.corpus.citation_errors(
                        result, self.exposed, grounded=self.kind != "closed_book"
                    )
                    if self.citation_errors and self.kind != "closed_book":
                        raise ToolValidationError("; ".join(self.citation_errors))
                    self.valid_calls += 1
                    self.consecutive_validation_errors = 0
                    final = result
                    status = "budget_exhausted" if self.forced and not baseline else "finished"
                    self.trace.write(
                        "finish",
                        {
                            "final": final.model_dump(),
                            "source": "model",
                            "latency_seconds": perf_counter() - tool_started,
                        },
                    )
                    break
                self.valid_calls += 1
                self.consecutive_validation_errors = 0
                output, message, next_bound = self.prepare_tool_result(
                    messages, call, result, active
                )
                self.exposed.update(output.visible_para_ids)
                if call.name == "search_judgments":
                    self.retrieved.update(output.visible_para_ids)
                if call.name == "read_document":
                    self.read.update(output.visible_para_ids)
                self.trace.write(
                    "tool_result",
                    {
                        "name": call.name,
                        "raw": output.raw,
                        "sent_content": message.content,
                        "truncated": output.truncated,
                        "source_characters": len(output.content),
                        "next_input_admission_bound": next_bound,
                        "visible_para_ids": output.visible_para_ids,
                        "latency_seconds": perf_counter() - tool_started,
                    },
                )
                messages.append(message)
            except ToolValidationError as exc:
                if not counted:
                    self.tool_calls += max(1, len(calls))
                self.malformed += max(1, len(calls))
                self.validation_errors += 1
                self.consecutive_validation_errors += 1
                self.trace.write(
                    "validation_error",
                    {
                        "error": str(exc),
                        "retry": self.consecutive_validation_errors,
                        "total_validation_errors": self.validation_errors,
                    },
                )
                if (
                    baseline
                    or self.consecutive_validation_errors
                    > self.config.budgets.validation_error_retries
                    or turn == turns - 1
                ):
                    final, status = (
                        self.forced_answer(
                            "Tool/finish validation failed after the allowed feedback"
                        ),
                        "budget_exhausted" if force and not baseline else "validation_error",
                    )
                    break
                feedback = json_text(
                    {
                        "validation_error": str(exc),
                        "instruction": "Correct the tool call once, or use finish to abstain.",
                    }
                )
                if response.message.tool_calls and self.client.config.tool_protocol == "native":
                    messages.extend(self.result_message(call, feedback) for call in calls)
                else:
                    messages.append(Message(role="user", content=feedback))
        if final is None:
            final, status = self.forced_answer("Step budget exhausted"), "budget_exhausted"
        prediction = self.prediction(final, status, started)
        self.trace.write("episode_end", prediction.model_dump(mode="json"))
        return prediction
