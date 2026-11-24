"""Mock HTTP transports verify both wire protocols, usage and cost accounting."""

import json

import httpx
import pytest

from adalat_agent.config import load_configs
from adalat_agent.models.budget import (
    BudgetExceeded,
    CostLedger,
    PromptBudget,
    prompt_token_upper_bound,
)
from adalat_agent.models.cache import ResponseCache
from adalat_agent.models.client import HTTPModelClient, ModelError, json_messages
from adalat_agent.schemas import Message
from adalat_agent.tools.schemas import tool_definitions


def make_client(
    tmp_path,
    monkeypatch,
    backend="groq",
    *,
    missing_usage=False,
    protocol="native",
    cap=10,
    json_mode="schema",
):
    config = getattr(load_configs().models, "large" if backend == "groq" else "small")
    config = config.model_copy(
        update={
            "tool_protocol": protocol,
            "json_mode": json_mode,
            "revision": None,
            "request_options": {},
            **(
                {"input_usd_per_million_tokens": 0.8, "output_usd_per_million_tokens": 4.0}
                if backend == "groq"
                else {}
            ),
        }
    )
    requests = []
    monkeypatch.setenv(config.api_key_env or "GROQ_API_KEY", "test-secret-not-for-cache")
    state = {"digest": "sha256:original"}

    def respond(request):
        requests.append(request)
        if request.url.path.endswith("/models"):
            data = {"data": [{"id": config.model_id, "created": 123}]}
        elif request.url.path == "/api/tags":
            data = {"models": [{"name": config.model_id, "digest": state["digest"]}]}
        elif request.url.path == "/api/show":
            data = {"capabilities": ["tools"], "details": {"family": "synthetic"}}
        else:
            body = json.loads(request.content)
            assert body["model"] == config.model_id
            call = {
                "id": "call-1",
                "function": {
                    "name": "finish",
                    "arguments": {
                        "answer": "Unknown",
                        "citations": [],
                        "abstain": True,
                        "abstain_reason": "Missing evidence",
                    },
                },
            }
            if backend == "groq":
                call["function"]["arguments"] = json.dumps(call["function"]["arguments"])
            message = {"role": "assistant", "tool_calls": [call], "content": None}
            data = (
                {
                    "model": config.model_id,
                    "choices": [{"message": message}],
                    "usage": {"prompt_tokens": 100, "completion_tokens": 20},
                    "system_fingerprint": "test-fp",
                }
                if backend == "groq"
                else {
                    "model": config.model_id,
                    "done": True,
                    "message": message,
                    "prompt_eval_count": 100,
                    "eval_count": 20,
                }
            )
            if missing_usage:
                data.pop("usage" if backend == "groq" else "eval_count")
        return httpx.Response(200, json=data)

    ledger = CostLedger(cap)
    client = HTTPModelClient(
        config,
        ResponseCache(tmp_path),
        ledger,
        http=httpx.Client(transport=httpx.MockTransport(respond)),
    )
    return client, ledger, requests, state


def complete(client):
    return client.complete(
        [Message(role="user", content="Why bail?")],
        tool_definitions(),
        max_output_tokens=100,
        seed=42,
        temperature=0.0,
    )


@pytest.mark.parametrize("backend", ["groq", "ollama"])
def test_wire_usage_cache_and_identity(tmp_path, monkeypatch, backend):
    client, ledger, requests, _ = make_client(tmp_path, monkeypatch, backend)
    client.prepare()
    result = complete(client)
    assert result.usage.total == 120
    assert result.message.tool_calls[0].name == "finish"
    count = len(requests)
    cached = complete(client)
    assert cached.cache_hit and len(requests) == count
    assert cached.charged_cost_usd == 0
    assert ledger.known_charges == result.charged_cost_usd
    assert ledger.uncertain_liability == 0
    assert "test-secret-not-for-cache" not in next(tmp_path.glob("*.json")).read_text()
    if backend == "groq":
        assert json.loads(requests[-1].content)["parallel_tool_calls"] is False
        assert json.loads(requests[-1].content)["tool_choice"] == "required"
        assert result.charged_cost_usd == pytest.approx((100 * 0.8 + 20 * 4) / 1e6)
        assert result.fingerprint == "test-fp"
    else:
        assert result.revision == "sha256:original"
        assert result.charged_cost_usd == 0


@pytest.mark.parametrize("backend", ["groq", "ollama"])
def test_missing_usage_is_never_reported_as_zero(tmp_path, monkeypatch, backend):
    client, ledger, _, _ = make_client(tmp_path, monkeypatch, backend, missing_usage=True)
    with pytest.raises(ModelError, match="measured token-usage"):
        complete(client)
    assert all(p.name.startswith("error-") for p in tmp_path.glob("*.json"))
    assert ledger.known_charges == 0
    if backend == "groq":
        assert ledger.uncertain_liability > 0


def test_cost_cap_blocks_inference_before_post(tmp_path, monkeypatch):
    client, _, requests, _ = make_client(tmp_path, monkeypatch, cap=0.000001)
    with pytest.raises(BudgetExceeded, match="max_cost_usd"):
        complete(client)
    assert all(request.method == "GET" for request in requests)


def test_per_request_input_limit_blocks_before_inference_or_cost_reservation(tmp_path, monkeypatch):
    client, ledger, requests, _ = make_client(tmp_path, monkeypatch)
    client.config.max_input_tokens = 1
    with pytest.raises(ModelError, match="per-request input limit"):
        complete(client)
    assert all(request.method == "GET" for request in requests)
    assert ledger.known_charges == ledger.uncertain_liability == 0


def test_unexpected_provider_usage_is_retained_even_when_budget_guard_stops(tmp_path, monkeypatch):
    client, ledger, _, _ = make_client(tmp_path, monkeypatch)
    client.prepare()
    original = client.http

    def respond(request):
        raw = original.send(request).json()
        raw["usage"]["prompt_tokens"] = 1_000_000
        return httpx.Response(200, json=raw)

    client.http = httpx.Client(transport=httpx.MockTransport(respond))
    with pytest.raises(BudgetExceeded) as error:
        complete(client)
    observed = error.value.response
    assert observed.usage.input_tokens == 1_000_000
    assert observed.charged_cost_usd == ledger.known_charges
    assert list(tmp_path.glob("*.json"))


def test_local_digest_checked_before_inference(tmp_path, monkeypatch):
    client, _, requests, state = make_client(tmp_path, monkeypatch, "ollama")
    client.prepare()
    state["digest"] = "changed"
    with pytest.raises(ModelError, match="digest changed"):
        complete(client)
    assert not any(request.url.path == "/api/chat" for request in requests)


@pytest.mark.parametrize("backend", ["groq", "ollama"])
def test_json_protocol_request(tmp_path, monkeypatch, backend):
    client, _, requests, _ = make_client(tmp_path, monkeypatch, backend, protocol="json")
    complete(client)
    body = json.loads(requests[-1].content)
    assert "tools" not in body
    if backend == "groq":
        # Native-tool controls can trigger tool_use_failed before JSON decoding.
        assert "tool_choice" not in body
        assert "parallel_tool_calls" not in body
    assert (
        body["response_format"]["type"] == "json_schema"
        and body["response_format"]["json_schema"]["strict"] is True
        if backend == "groq"
        else len(body["format"]["anyOf"]) == 5
    )


@pytest.mark.parametrize(
    "backend,json_mode", [("groq", "schema"), ("groq", "object"), ("ollama", "schema")]
)
def test_structured_data_uses_shared_cache_without_registering_extra_tools(
    tmp_path, monkeypatch, backend, json_mode
):
    client, ledger, requests, _ = make_client(
        tmp_path, monkeypatch, backend, protocol="json", json_mode=json_mode
    )
    schema = {
        "type": "object",
        "properties": {"label": {"type": "string"}},
        "required": ["label"],
        "additionalProperties": False,
    }
    kwargs = {"max_output_tokens": 100, "seed": 42, "temperature": 0.0}
    messages = [Message(role="user", content="Classify this record")]
    response = client.complete_structured(messages, schema, **kwargs)
    cached = client.complete_structured(messages, schema, **kwargs)
    assert cached.cache_hit and cached.charged_cost_usd == 0
    assert ledger.known_charges == response.charged_cost_usd
    body = json.loads(requests[-1].content)
    assert "tools" not in body and len(tool_definitions()) == 5
    sent = body["response_format"]["json_schema"]["schema"] if backend == "groq" else body["format"]
    assert sent == schema
    if backend == "groq":
        assert body["response_format"]["type"] == "json_schema"


def test_object_action_transport_does_not_reuse_schema_mode_cache(tmp_path, monkeypatch):
    client, _, requests, _ = make_client(tmp_path, monkeypatch, protocol="json")
    first = complete(client)
    client.config.json_mode = "object"
    second = complete(client)
    body = json.loads(requests[-1].content)
    assert body["response_format"] == {"type": "json_object"}
    assert "tools" not in body and "tool_choice" not in body
    assert not second.cache_hit and second.cache_key != first.cache_key


def test_interrupt_reserves_unknown_billing(tmp_path, monkeypatch):
    client, ledger, _, _ = make_client(tmp_path, monkeypatch)
    client.prepare()

    def interrupt(request):
        raise KeyboardInterrupt()

    client.http = httpx.Client(transport=httpx.MockTransport(interrupt))
    with pytest.raises(KeyboardInterrupt):
        complete(client)
    assert ledger.uncertain_liability > 0 and ledger._reserved == 0


def test_native_finish_uses_one_tool_when_provider_validation_is_disabled(tmp_path, monkeypatch):
    client, _, requests, _ = make_client(tmp_path, monkeypatch)
    client.config.request_options["disable_tool_validation"] = True
    client.complete(
        [Message(role="user", content="Question")],
        tool_definitions(finish_only=True),
        max_output_tokens=100,
        seed=42,
        temperature=0.0,
        force_finish=True,
    )
    body = json.loads(requests[-1].content)
    assert body["disable_tool_validation"] and body["tool_choice"] == "auto"
    assert [t["function"]["name"] for t in body["tools"]] == ["finish"]


def test_missing_credentials_no_http_call(tmp_path, monkeypatch):
    client, _, requests, _ = make_client(tmp_path, monkeypatch)
    monkeypatch.delenv(client.config.api_key_env)
    with pytest.raises(ModelError, match="missing"):
        complete(client)
    assert not requests


def test_json_transport_keeps_prior_actions_as_data_not_native_messages():
    messages = [
        Message(role="system", content="Generate JSON"),
        Message(role="user", content="Question"),
        Message(role="assistant", content='{"name":"lookup_case","arguments":{}}'),
        Message(role="user", content="Action result for lookup_case: matches"),
    ]
    wire = json_messages(messages)
    assert [m["role"] for m in wire] == ["system", "user"]
    transcript = json.loads(wire[1]["content"].split("\n", 1)[1])["transcript"]
    assert transcript == [
        {"kind": "generated_record" if m.role == "assistant" else "observation", "text": m.content}
        for m in messages[1:]
    ]
    assert all("tool_calls" not in record and "role" not in record for record in transcript)


def test_only_rate_rejections_retry_with_bounded_wait(tmp_path, monkeypatch):
    client, ledger, _, _ = make_client(tmp_path, monkeypatch)
    client.prepare()
    original = client.http
    waits, requests = [], []
    monkeypatch.setattr("adalat_agent.models.client.sleep", waits.append)

    def respond(request):
        requests.append(request)
        if len(requests) < 3:
            return httpx.Response(429, headers={"retry-after": "2"})
        return original.send(request)

    client.http = httpx.Client(transport=httpx.MockTransport(respond))
    result = complete(client)
    assert waits == [3.0, 3.0] and len(requests) == 3
    assert [e["http_status"] for e in result.transport_events] == [429, 429, 200]
    assert ledger.known_charges == result.charged_cost_usd and ledger.uncertain_liability == 0


@pytest.mark.parametrize("status", [400, 429, 500])
def test_failed_inference_accounting(tmp_path, monkeypatch, status):
    client, ledger, _, _ = make_client(tmp_path, monkeypatch)
    client.prepare()
    monkeypatch.setattr("adalat_agent.models.client.sleep", lambda duration: None)
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(status)

    client.http = httpx.Client(transport=httpx.MockTransport(respond))
    with pytest.raises(ModelError) as error:
        complete(client)
    assert len(requests) == (3 if status == 429 else 1)
    assert error.value.transport_events[-1]["http_status"] == status
    assert (ledger.uncertain_liability > 0) == (status != 429)
    assert ledger.known_charges == 0
    assert all(p.name.startswith("error-") for p in tmp_path.glob("*.json"))
    archived = tmp_path / (error.value.transport_events[-1]["error_cache_key"] + ".json")
    assert archived.exists() and "test-secret-not-for-cache" not in archived.read_text()


def test_prompt_admission_reuses_only_an_unchanged_measured_prefix():
    tracker = PromptBudget()
    prefix = [{"role": "user", "content": "long synthetic evidence " * 1000}]
    tools = tool_definitions()
    assert tracker.bound(prefix, tools) == prompt_token_upper_bound(prefix, tools)
    tracker.observe(prefix, tools, 2000)
    appended = prefix + [{"role": "assistant", "content": "short result"}]
    expected = 2000 + prompt_token_upper_bound(appended[1:], [])
    assert tracker.bound(appended, tools) == expected
    # Neither a changed user question nor replacing a supplied source may reuse
    # a measured count from a different request.
    changed = [{"role": "user", "content": "different question"}] + appended[1:]
    assert tracker.bound(changed, tools) == prompt_token_upper_bound(changed, tools)
    finish = tool_definitions(finish_only=True)
    assert tracker.bound(appended, finish) == min(
        prompt_token_upper_bound(appended, finish),
        2000 + prompt_token_upper_bound(appended[1:], finish),
    )
