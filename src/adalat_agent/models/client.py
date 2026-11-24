"""One model interface, explicit Groq/Ollama adapters, and cached measured responses."""

import json
import os
from pathlib import Path
from time import perf_counter, sleep
from typing import Protocol
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv

from adalat_agent.config import ModelConfig
from adalat_agent.data.io import json_text
from adalat_agent.models.budget import (
    BudgetExceeded,
    CostLedger,
    PromptBudget,
    usage_cost,
)
from adalat_agent.models.cache import ResponseCache
from adalat_agent.schemas import Message, ModelResponse, TokenUsage, ToolCall
from adalat_agent.tools.schemas import action_schema, strict_action_schema


class ModelError(ValueError):
    """A backend failed without a usable normalized response."""

    def __init__(self, message: str, *, transport_events=None):
        super().__init__(message)
        self.transport_events = transport_events or []


class ModelClient(Protocol):
    config: ModelConfig
    identity: dict

    def prepare(self) -> dict: ...
    def complete_structured(self, messages, schema, *, max_output_tokens, seed, temperature): ...
    def complete(
        self,
        messages: list[Message],
        tools: list[dict],
        *,
        max_output_tokens: int,
        seed: int,
        temperature: float,
        force_finish: bool = False,
    ) -> ModelResponse: ...


def load_env_file(path: Path | None) -> None:
    if path is not None:
        if not path.is_file():
            raise ModelError("The specified environment file does not exist")
        load_dotenv(path, override=False, encoding="utf-8-sig")


def groq_messages(messages: list[Message]) -> list[dict]:
    result = []
    for message in messages:
        value = {"role": message.role, "content": message.content}
        if message.tool_calls:
            value["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.name,
                        "arguments": call.arguments
                        if isinstance(call.arguments, str)
                        else json.dumps(call.arguments, ensure_ascii=False),
                    },
                }
                for call in message.tool_calls
            ]
        if message.tool_call_id:
            value["tool_call_id"] = message.tool_call_id
        result.append(value)
    return result


def ollama_messages(messages: list[Message]) -> list[dict]:
    result = []
    for message in messages:
        value = {"role": message.role, "content": message.content}
        if message.tool_calls:
            calls = []
            for index, call in enumerate(message.tool_calls):
                arguments = call.arguments
                if isinstance(arguments, str):
                    try:
                        arguments = json.loads(arguments)
                    except ValueError:
                        arguments = {"_invalid_arguments": arguments}
                calls.append(
                    {
                        "type": "function",
                        "function": {
                            "index": index,
                            "name": call.name,
                            "arguments": arguments,
                        },
                    }
                )
            value["tool_calls"] = calls
        if message.tool_name:
            value["tool_name"] = message.tool_name
        result.append(value)
    return result


def json_messages(messages: list[Message]) -> list[dict]:
    """JSON planning is a record-generation task, not a native tool session.

    Keep the research transcript as data in one user message. In particular,
    historical JSON actions must not become native assistant/tool messages.
    """
    system = [m for m in messages if m.role == "system"]
    history = []
    for message in messages:
        if message.role == "system":
            continue
        # Native metadata is not part of the JSON record protocol.
        item = {
            "kind": "generated_record" if message.role == "assistant" else "observation",
            "text": message.content,
        }
        if message.tool_calls:
            item["generated_records"] = [
                {"operation": call.name, "input": call.arguments} for call in message.tool_calls
            ]
        history.append(item)
    return [{"role": "system", "content": m.content} for m in system] + [
        {
            "role": "user",
            "content": "Research transcript as data. Generate the next JSON record:\n"
            + json_text({"transcript": history}),
        }
    ]


class HTTPModelClient:
    """No automatic paid retries. The caller controls loop and validation retries."""

    def __init__(
        self,
        config: ModelConfig,
        cache: ResponseCache,
        ledger: CostLedger,
        *,
        http: httpx.Client | None = None,
        use_cache: bool = True,
    ):
        self.config, self.cache, self.ledger = config, cache, ledger
        self.use_cache = use_cache
        self.base_url = os.environ.get(config.base_url_env or "", config.base_url).rstrip("/")
        parsed = urlsplit(self.base_url)
        if parsed.username or parsed.password:
            raise ModelError("Use an API-key environment variable, not credentials in a base URL")
        self.http = http or httpx.Client(timeout=config.request_timeout_seconds, trust_env=False)
        self.identity: dict = {}
        self.prompt_budget = PromptBudget()

    def prompt_bound(self, messages, tools) -> int:
        effective = tools if self.config.tool_protocol == "native" else []
        return self.prompt_budget.bound([message.model_dump() for message in messages], effective)

    def observe_prompt(self, messages, tools, response):
        effective = tools if self.config.tool_protocol == "native" else []
        self.prompt_budget.observe(
            [message.model_dump() for message in messages], effective, response.usage.input_tokens
        )

    def _headers(self) -> dict:
        if self.config.backend == "groq":
            secret = os.environ.get(self.config.api_key_env or "")
            if not secret:
                raise ModelError(
                    f"{self.config.api_key_env} is missing; export it or pass --env-file .env"
                )
            return {"Authorization": f"Bearer {secret}"}
        return {}

    def _get_json(self, suffix: str, *, method: str = "GET", body: dict | None = None) -> dict:
        try:
            response = self.http.request(
                method, self.base_url + suffix, headers=self._headers(), json=body
            )
        except httpx.HTTPError as exc:
            raise ModelError(f"{self.config.backend} model preflight connection failed") from exc
        if response.status_code != 200:
            raise ModelError(
                f"{self.config.backend} model preflight returned HTTP {response.status_code}"
            )
        return response.json()

    def prepare(self) -> dict:
        if self.config.backend == "groq":
            rows = self._get_json("/models").get("data", [])
            model = next((row for row in rows if row.get("id") == self.config.model_id), None)
            if model is None:
                raise ModelError(
                    f"Configured model is absent from Groq catalogue: {self.config.model_id}"
                )
            self.identity = {
                "backend": "groq",
                "model_id": self.config.model_id,
                "revision": self.config.revision,
                "catalogue_created": model.get("created"),
                "base_url": self.base_url,
                "tool_protocol": self.config.tool_protocol,
            }
        else:
            rows = self._get_json("/api/tags").get("models", [])
            model = next(
                (
                    row
                    for row in rows
                    if self.config.model_id in (row.get("name"), row.get("model"))
                ),
                None,
            )
            if model is None:
                raise ModelError(f"Local model is not installed: {self.config.model_id}")
            digest = model.get("digest")
            if not digest or self.config.revision and digest != self.config.revision:
                raise ModelError(
                    "Local model digest is absent or differs from the configured revision"
                )
            shown = self._get_json("/api/show", method="POST", body={"model": self.config.model_id})
            if self.config.tool_protocol == "native" and "tools" not in shown.get(
                "capabilities", []
            ):
                raise ModelError(
                    "Local model does not advertise native tools; choose JSON protocol explicitly"
                )
            self.identity = {
                "backend": "ollama",
                "model_id": self.config.model_id,
                "revision": digest,
                "base_url": self.base_url,
                "tool_protocol": self.config.tool_protocol,
                "details": shown.get("details", {}),
            }
        return self.identity

    def _request(self, messages, tools, max_output_tokens, seed, temperature, force_finish):
        if self.config.backend == "groq":
            body = {
                "model": self.config.model_id,
                "messages": (
                    groq_messages(messages)
                    if self.config.tool_protocol == "native"
                    else json_messages(messages)
                ),
                "max_tokens": max_output_tokens,
                "temperature": temperature,
                "seed": seed,
                **self.config.request_options,
            }
            if self.config.tool_protocol == "native":
                body["tools"] = tools
                body["parallel_tool_calls"] = False
                if body.get("disable_tool_validation"):
                    # Preserve model mistakes as measured responses for our
                    # own allowlist/argument checks and one feedback attempt.
                    # "required" still triggers provider-side rejection when
                    # a model emits text instead of a native call.
                    body["tool_choice"] = "auto"
                else:
                    body["tool_choice"] = (
                        {"type": "function", "function": {"name": "finish"}}
                        if force_finish
                        else "required"
                    )
            else:
                # Structured output is a separate wire protocol. Do not send
                # native-tool controls: GPT-OSS can otherwise enter Groq's
                # tool validator before its JSON schema is applied.
                body["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "research_action",
                        "strict": True,
                        "schema": strict_action_schema(tools),
                    },
                }
                if self.config.json_mode == "object":
                    # Pydantic/controller validation remains authoritative;
                    # this avoids provider schema-decoder failures on actions.
                    body["response_format"] = {"type": "json_object"}
            return "/chat/completions", body
        body = {
            "model": self.config.model_id,
            "messages": (
                ollama_messages(messages)
                if self.config.tool_protocol == "native"
                else json_messages(messages)
            ),
            "stream": False,
            "options": {
                "num_predict": max_output_tokens,
                "num_ctx": self.config.context_window,
                "seed": seed,
                "temperature": temperature,
            },
            **self.config.request_options,
        }
        if self.config.tool_protocol == "native":
            body["tools"] = tools
        else:
            body["format"] = action_schema(tools)
        return "/api/chat", body

    def complete_structured(self, messages, schema, *, max_output_tokens, seed, temperature):
        """Generate data without registering an additional application tool."""
        return self.complete(
            messages,
            [],
            max_output_tokens=max_output_tokens,
            seed=seed,
            temperature=temperature,
            response_schema=schema,
        )

    def complete(
        self,
        messages,
        tools,
        *,
        max_output_tokens,
        seed,
        temperature,
        force_finish=False,
        response_schema=None,
    ):
        if max_output_tokens < 1:
            raise ModelError("Model output allowance must be positive")
        if not self.identity:
            self.prepare()
        suffix, body = self._request(
            messages, tools, max_output_tokens, seed, temperature, force_finish
        )
        if response_schema is not None:
            if self.config.tool_protocol != "json":
                raise ModelError("Structured data generation requires JSON protocol")
            if self.config.backend == "groq":
                # A data-generation/judge request supplies its own schema even
                # when the agent's action transport uses plain JSON objects.
                body["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "research_data",
                        "strict": True,
                        "schema": response_schema,
                    },
                }
            else:
                body["format"] = response_schema
        cache_identity = {**self.identity, "context_window": self.config.context_window}
        key = self.cache.key(cache_identity, body)
        start = perf_counter()
        cached = self.cache.get(key) if self.use_cache else None
        if cached:
            response, _ = cached
            self.observe_prompt(messages, tools, response)
            # Logical tokens still count against the episode budget; no new API
            # charge is incurred. Preserve original generation latency separately.
            return response.model_copy(
                update={
                    "cache_hit": True,
                    "cache_key": key,
                    "latency_seconds": perf_counter() - start,
                    "charged_cost_usd": 0.0,
                    "nominal_cost_usd": usage_cost(response.usage, self.config),
                    "transport_events": [],
                }
            )
        bound = self.prompt_bound(messages, tools)
        if self.config.max_input_tokens is not None and bound > self.config.max_input_tokens:
            raise ModelError("Conservative prompt bound exceeds configured per-request input limit")
        if bound + max_output_tokens > self.config.context_window:
            raise ModelError(
                "Conservative prompt bound exceeds model context; finish or reduce evidence"
            )
        reservation = self.ledger.reserve(bound, max_output_tokens, self.config)
        if self.config.backend == "ollama":
            try:
                models = self._get_json("/api/tags").get("models", [])
                if not any(
                    row.get("digest") == self.identity["revision"]
                    and self.config.model_id in (row.get("name"), row.get("model"))
                    for row in models
                ):
                    raise ModelError("Local model digest changed during the run")
            except ModelError:
                self.ledger.failed(reservation, definitely_rejected=True)
                raise
        transport_events = []
        try:
            # A 429 rejects inference. Retry only these definite rejections,
            # bounded to three attempts; never retry ambiguous paid failures.
            for attempt in range(3):
                raw_response = self.http.post(
                    self.base_url + suffix, headers=self._headers(), json=body
                )
                event = {
                    "attempt": attempt + 1,
                    "http_status": raw_response.status_code,
                    "rate_limits": {
                        k: v
                        for k, v in raw_response.headers.items()
                        if k.startswith("x-ratelimit-") or k == "retry-after"
                    },
                }
                transport_events.append(event)
                if raw_response.status_code != 429 or attempt == 2:
                    break
                try:
                    delay = float(raw_response.headers.get("retry-after", "60"))
                except ValueError:
                    delay = 60.0
                # Very large/invalid Retry-After values remain explicit errors.
                if not 0 <= delay <= 60:
                    break
                # Integer Retry-After values can round below the actual refill
                # time. A small cushion avoids spending the final attempt early.
                event["retry_wait_seconds"] = min(60.0, max(1.0, delay + 1.0))
                sleep(event["retry_wait_seconds"])
        except KeyboardInterrupt:
            self.ledger.failed(reservation, definitely_rejected=False)
            raise
        except httpx.HTTPError as exc:
            self.ledger.failed(reservation, definitely_rejected=False)
            raise ModelError(
                f"{self.config.backend} inference connection failed; billing is uncertain",
                transport_events=transport_events,
            ) from exc
        if raw_response.status_code != 200:
            self.ledger.failed(
                reservation, definitely_rejected=raw_response.status_code in (401, 403, 404, 429)
            )
            try:
                error_body = raw_response.json()
            except ValueError:
                error_body = raw_response.text
            transport_events[-1]["error_cache_key"] = self.cache.put_error(
                cache_identity, body, raw_response.status_code, error_body
            )
            # Error bodies can contain rejected generations. Record the bounded
            # provider code for diagnosis while keeping their full text out of logs.
            try:
                code = raw_response.json().get("error", {}).get("code")
                if isinstance(code, str) and len(code) < 100:
                    transport_events[-1]["provider_error_code"] = code
            except (ValueError, AttributeError):
                pass
            raise ModelError(
                f"{self.config.backend} inference returned HTTP {raw_response.status_code}; "
                "response body omitted",
                transport_events=transport_events,
            )
        try:
            raw = raw_response.json()
            message, usage, model_id, fingerprint = self._normalize(raw)
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            self.ledger.failed(reservation, definitely_rejected=False)
            try:
                malformed = raw_response.json()
            except ValueError:
                malformed = raw_response.text
            transport_events[-1]["error_cache_key"] = self.cache.put_error(
                cache_identity, body, raw_response.status_code, malformed
            )
            raise ModelError(
                "Model response lacked valid tool/message or measured token-usage fields",
                transport_events=transport_events,
            ) from exc
        cost = usage_cost(usage, self.config)
        elapsed = perf_counter() - start
        response = ModelResponse(
            message=message,
            usage=usage,
            model_id=model_id,
            revision=self.identity["revision"],
            fingerprint=fingerprint,
            latency_seconds=elapsed,
            original_latency_seconds=elapsed,
            cache_key=key,
            nominal_cost_usd=cost,
            charged_cost_usd=cost,
            transport_events=transport_events,
        )
        self.observe_prompt(messages, tools, response)
        try:
            self.ledger.settle(reservation, cost)
        except BudgetExceeded as exc:
            # A provider-side usage surprise must still retain observed tokens,
            # cost and raw response, even though the episode must stop.
            exc.response = self.cache.put(key, response, raw)
            raise
        return self.cache.put(key, response, raw)

    def _normalize(self, raw):
        if self.config.backend == "groq":
            value = raw["choices"][0]["message"]
            usage = TokenUsage(
                input_tokens=raw["usage"]["prompt_tokens"],
                output_tokens=raw["usage"]["completion_tokens"],
            )
        else:
            if not raw.get("done"):
                raise ValueError("Non-streaming local response was incomplete")
            value = raw["message"]
            usage = TokenUsage(
                input_tokens=raw["prompt_eval_count"], output_tokens=raw["eval_count"]
            )
        calls = [
            ToolCall(
                id=call.get("id") or f"call-{index}",
                name=call["function"]["name"],
                arguments=call["function"].get("arguments"),
            )
            for index, call in enumerate(value.get("tool_calls") or [])
        ]
        message = Message(role="assistant", content=value.get("content") or "", tool_calls=calls)
        model_id = raw["model"]
        if model_id != self.config.model_id:
            raise ValueError("Provider returned a different model identity")
        return message, usage, model_id, raw.get("system_fingerprint")
