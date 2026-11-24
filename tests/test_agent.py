"""Offline contracts: synthetic judgments and scripted clients, never model scores."""

import json
from types import SimpleNamespace

import pytest

from adalat_agent.agent.loop import Episode, actions_from_message
from adalat_agent.agent.prompts import system_prompt
from adalat_agent.agent.trace import TraceWriter
from adalat_agent.baselines.systems import run_system
from adalat_agent.config import load_configs
from adalat_agent.data.schemas import CitationLink, Document, Paragraph
from adalat_agent.models.budget import prompt_token_upper_bound
from adalat_agent.models.fixture import FixtureClient
from adalat_agent.schemas import FinalAnswer, Message, ToolCall
from adalat_agent.tools.runtime import CorpusTools, ToolValidationError, compact_result
from adalat_agent.tools.schemas import action_schema, strict_action_schema, tool_definitions


@pytest.fixture
def project():
    return load_configs()


@pytest.fixture
def corpus(metadata):
    docs = []
    for doc_id in ("a", "b"):
        docs.append(
            Document(
                metadata=metadata.model_copy(update={"doc_id": doc_id}),
                source_sha256="0" * 64,
                parser_version="fixture",
                processing_fingerprint="fixture",
                page_count=1,
                body_marker_found=True,
                segmentation="numbered",
                paragraphs=[
                    Paragraph(
                        doc_id=doc_id,
                        para_id=f"{doc_id}#p1",
                        number=1,
                        text="Synthetic evidence: delay justified bail.",
                        page_start=1,
                        page_end=1,
                    )
                ],
            )
        )

    class Retriever:
        calls = 0

        def search(self, query, mode):
            self.calls += 1
            assert mode == "hybrid"
            return [
                SimpleNamespace(
                    doc_id="a",
                    para_id="a#p1",
                    case_name="Fictional case",
                    year=2020,
                    area="bail_personal_liberty",
                    snippet=docs[0].paragraphs[0].text,
                    text=docs[0].paragraphs[0].text,
                )
            ]

    return CorpusTools(
        docs,
        [
            CitationLink(
                source_doc_id="a",
                source_para_id="a#p1",
                target_doc_id="b",
                matched_forms=["fictional"],
            )
        ],
        [
            {"alias": "fictional", "target_doc_id": "a"},
            {"alias": "fictional", "target_doc_id": "b"},
        ],
        Retriever(),
    )


def action(name, **args):
    return ToolCall(id="call", name=name, arguments=args)


def abstain():
    return action(
        "finish",
        answer="Insufficient evidence.",
        citations=[],
        abstain=True,
        abstain_reason="Missing evidence",
    )


def test_all_five_tools_and_ablation(corpus):
    names = {item["function"]["name"] for item in tool_definitions()}
    assert names == {"search_judgments", "read_document", "get_citations", "lookup_case", "finish"}
    assert "get_citations" not in {
        t["function"]["name"] for t in tool_definitions({"get_citations"})
    }
    hit = corpus.execute(action("search_judgments", query="bail"))["results"][0]
    assert hit["para_id"] == "a#p1"
    assert (
        corpus.execute(action("read_document", doc_id="a", start_para=1, end_para=1))[
            "total_paragraphs"
        ]
        == 1
    )
    assert (
        corpus.execute(action("read_document", doc_id="missing", start_para=1, end_para=1))[
            "status"
        ]
        == "not in corpus"
    )
    for doc_id, direction, expected in (("a", "cites", "b"), ("b", "cited_by", "a")):
        link = corpus.execute(action("get_citations", doc_id=doc_id, direction=direction))["cases"][
            0
        ]
        assert link["doc_id"] == expected and link["citation_para_id"] == "a#p1"
    assert len(corpus.execute(action("lookup_case", query="fictional"))["matches"]) == 2
    assert corpus.execute(action("lookup_case", query="absent case"))["status"] == "not in corpus"
    assert corpus.execute(abstain()).abstain
    with pytest.raises(ToolValidationError, match="disabled"):
        corpus.execute(action("get_citations", doc_id="a", direction="cites"), {"get_citations"})


@pytest.mark.parametrize("kind", ["closed_book", "single_shot_rag", "agent"])
def test_public_coverage_is_shared_with_every_system(kind):
    prompt = system_prompt(
        kind, "json", tool_definitions(), coverage={"year_from": 2010, "year_to": 2024}
    )
    assert "2010 through 2024" in prompt
    assert "abstain without repeatedly searching outside its date range" in prompt
    assert "gold_answer_points" not in prompt


def test_agent_prompt_leaves_room_for_a_question_within_api_admission_cap():
    project = load_configs()
    definitions = tool_definitions()
    before = json.dumps(definitions, sort_keys=True)
    prompt = system_prompt(
        "agent", "json", definitions, coverage={"year_from": 2010, "year_to": 2024}
    )
    bound = prompt_token_upper_bound(
        [
            Message(role="system", content=prompt).model_dump(),
            Message(role="user", content="q" * 500).model_dump(),
        ],
        [],
    )
    assert bound <= project.models.large.max_input_tokens
    assert json.dumps(definitions, sort_keys=True) == before


@pytest.mark.parametrize(
    "call",
    [
        action("read_document", doc_id="a", start_para=1, end_para=16),
        action("read_document", doc_id="a", start_para=2, end_para=1),
        action("read_document", doc_id="a", start_para="1", end_para=1),
        action("get_citations", doc_id="a", direction="invalid"),
        action("__getattribute__", attribute="x"),
        ToolCall(id="bad", name="finish", arguments="{bad"),
        action("finish", answer="Unknown", citations=[], abstain=True, abstain_reason=None),
        action("finish", answer=" ", citations=[], abstain=False, abstain_reason=None),
    ],
)
def test_strict_inputs(corpus, call):
    with pytest.raises(ToolValidationError):
        corpus.execute(call)


def test_abstention_can_omit_answer_text_but_keeps_reason(corpus):
    final = corpus.execute(
        action("finish", answer="", citations=[], abstain=True, abstain_reason="Missing evidence")
    )
    assert final.abstain and final.answer == "" and final.abstain_reason == "Missing evidence"
    schema = tool_definitions(finish_only=True)[0]["function"]["parameters"]
    assert "minLength" not in schema["properties"]["answer"]


def test_evidence_visibility_and_citations(corpus):
    links = corpus.execute(action("get_citations", doc_id="a", direction="cites"))
    assert not compact_result(links, 2000, "[TRUNCATED]").visible_para_ids
    data = {
        "paragraphs": [
            {"para_id": "a#p1", "text": "x" * 1000},
            {"para_id": "b#p1", "text": "hidden"},
        ]
    }
    clipped = compact_result(data, 250, "[TRUNCATED]")
    assert clipped.truncated and clipped.content.endswith("[TRUNCATED]")
    assert clipped.visible_para_ids == ["a#p1"]
    final = FinalAnswer(
        answer="Delay justified bail. [a#p1]",
        citations=["a#p1"],
        abstain=False,
        abstain_reason=None,
    )
    assert corpus.citation_errors(final, set(), grounded=True)
    assert not corpus.citation_errors(final, {"a#p1"}, grounded=True)
    wrong = final.model_copy(update={"answer": "No inline citation"})
    assert not corpus.citation_errors(wrong, {"a#p1"}, grounded=True)
    assert corpus.citation_format_warnings(wrong)
    unknown = final.model_copy(update={"answer": "Claim [missing#p1]"})
    assert corpus.citation_errors(unknown, {"a#p1"}, grounded=True)


def test_rag_preserves_answer_with_valid_source_list_and_inline_warning(tmp_path, project, corpus):
    client = Scripted(
        project.models.large,
        [
            action(
                "finish",
                answer="Delay justified bail.",
                citations=["a#p1"],
                abstain=False,
                abstain_reason=None,
            )
        ],
    )
    trace = TraceWriter(tmp_path / "trace.jsonl", "task", {}, root=tmp_path)
    result = run_system("task", "S2", "Why bail?", client, corpus, project, trace)
    assert result.status == "finished" and result.final.answer == "Delay justified bail."
    assert result.final.citations == ["a#p1"] and result.citation_format_warnings
    assert not result.final.abstain and result.validation_errors == 0


def test_constrained_json_keeps_tool_types_and_ablation():
    schema = action_schema(tool_definitions({"get_citations"}))
    branches = {b["properties"]["operation"]["const"]: b for b in schema["anyOf"]}
    assert set(branches) == {"search_judgments", "read_document", "lookup_case", "finish"}
    args = branches["read_document"]["properties"]["input"]
    assert args["properties"]["start_para"]["type"] == "integer"
    assert branches["finish"]["properties"]["input"]["properties"]["abstain"]["type"] == "boolean"
    finish = action_schema(tool_definitions(finish_only=True))
    assert len(finish["anyOf"]) == 1
    assert finish["anyOf"][0]["properties"]["operation"]["const"] == "finish"


def test_api_strict_schema_requires_all_fields_without_mutating_native_contracts():
    definitions = tool_definitions({"get_citations"})
    original = json.dumps(definitions)
    schema = strict_action_schema(definitions)
    branches = schema["properties"]["action"]["anyOf"]
    assert {b["properties"]["operation"]["enum"][0] for b in branches} == {
        "search_judgments",
        "lookup_case",
        "read_document",
        "finish",
    }

    def check(value):
        if isinstance(value, dict):
            assert "default" not in value
            if value.get("type") == "object":
                assert set(value["required"]) == set(value["properties"])
                assert value["additionalProperties"] is False
            for child in value.values():
                check(child)
        elif isinstance(value, list):
            for child in value:
                check(child)

    check(schema)
    assert json.dumps(definitions) == original


def test_json_action_wrapper_is_parsed_strictly():
    value = {"action": {"name": "lookup_case", "arguments": {"query": "Fictional"}}}
    calls = actions_from_message(Message(role="assistant", content=json.dumps(value)), 0)
    assert calls[0].name == "lookup_case" and calls[0].arguments == {"query": "Fictional"}
    frame = {"action": {"operation": "lookup_case", "input": {"query": "Fictional"}}}
    calls = actions_from_message(Message(role="assistant", content=json.dumps(frame)), 0)
    assert calls[0].name == "lookup_case" and calls[0].arguments == {"query": "Fictional"}
    for value in ({"action": None}, {"action": {}, "extra": True}):
        with pytest.raises(ToolValidationError):
            actions_from_message(Message(role="assistant", content=json.dumps(value)), 0)


def test_fixture_executes_json_protocol_without_claiming_inference(tmp_path, project, corpus):
    client = FixtureClient(
        project.models.small.model_copy(update={"tool_protocol": "json"}), "test"
    )
    result = run_episode(tmp_path, project, corpus, client)
    assert result.status == "finished" and result.valid_tool_calls == 3
    assert result.input_tokens == result.output_tokens == 0


class Scripted(FixtureClient):
    def __init__(self, config, responses, protocol="native"):
        super().__init__(config.model_copy(update={"tool_protocol": protocol}), "large")
        self.responses = iter(responses)
        self.requests = []

    def complete(self, messages, tools, **kwargs):
        self.requests.append((messages.copy(), tools, kwargs))
        response = super().complete(messages, tools, **kwargs)
        call = next(self.responses)
        if isinstance(call, Message):
            message = call
        elif self.config.tool_protocol == "json":
            message = Message(
                role="assistant",
                content=json.dumps({"name": call.name, "arguments": call.arguments}),
            )
        else:
            message = Message(role="assistant", tool_calls=[call])
        return response.model_copy(update={"message": message})


def run_episode(tmp_path, project, corpus, client, **kwargs):
    trace = TraceWriter(tmp_path / "trace.jsonl", "task", {}, root=tmp_path)
    return Episode("task", "S4", "Why bail?", client, corpus, project.agent, trace, **kwargs).run()


def test_per_request_input_guard_finishes_before_model_call(tmp_path, project, corpus):
    client = Scripted(project.models.large.model_copy(update={"max_input_tokens": 1}), [])
    client.config.max_input_tokens = 1  # Exercise the guard, beyond fixture-only account bypass.
    prediction = run_episode(tmp_path, project, corpus, client)
    assert prediction.status == "budget_exhausted" and prediction.final.abstain
    assert prediction.model_calls == 0 and client.requests == []
    assert prediction.usage_complete and prediction.forced_finish
    assert "Per-request input budget" in prediction.final.abstain_reason


def test_result_fits_remaining_input_space_and_only_exposes_visible_evidence(
    tmp_path, project, corpus
):
    client = Scripted(project.models.large, [])
    client.config.max_input_tokens = 800
    client.prompt_bound = lambda messages, tools: sum(len(m.content.encode()) for m in messages)
    trace = TraceWriter(tmp_path / "trace.jsonl", "task", {}, root=tmp_path)
    episode = Episode("task", "S4", "Why bail?", client, corpus, project.agent, trace)
    raw = {
        "paragraphs": [
            {"para_id": "a#p1", "text": "a" * 600},
            {"para_id": "b#p1", "text": "b" * 1500},
        ]
    }
    output, message, bound = episode.prepare_tool_result(
        [],
        action("read_document", doc_id="a", start_para=1, end_para=2),
        raw,
        tool_definitions(),
    )
    assert bound <= 800 and "Application budget:" in message.content
    assert output.truncated and project.agent.budgets.truncation_marker in message.content
    assert output.raw == raw and output.visible_para_ids == ["a#p1"]
    assert "b#p1" not in message.content


@pytest.mark.parametrize("protocol", ["native", "json"])
def test_loop_reads_and_finishes_with_visible_citations(tmp_path, project, corpus, protocol):
    calls = [
        action("search_judgments", query="bail"),
        action("read_document", doc_id="a", start_para=1, end_para=1),
        action(
            "finish",
            answer="Delay justified bail. [a#p1]",
            citations=["a#p1"],
            abstain=False,
            abstain_reason=None,
        ),
    ]
    client = Scripted(project.models.large, calls, protocol)
    prediction = run_episode(tmp_path, project, corpus, client)
    assert prediction.status == "finished" and prediction.valid_tool_calls == 3
    assert prediction.read_para_ids == prediction.retrieved_para_ids == ["a#p1"]
    events = [json.loads(line) for line in (tmp_path / "trace.jsonl").read_text().splitlines()]
    assert [event["sequence"] for event in events] == list(range(len(events)))
    assert events[-1]["kind"] == "episode_end"
    assert client.requests[1][0][-1].role == ("tool" if protocol == "native" else "user")


def test_one_validation_feedback_then_forced_abstention(tmp_path, project, corpus):
    bad = Message(role="assistant", content="not JSON")
    client = Scripted(project.models.large, [bad, bad])
    prediction = run_episode(tmp_path, project, corpus, client)
    assert prediction.status == "validation_error"
    assert prediction.validation_errors == prediction.malformed_tool_calls == 2
    assert prediction.forced_finish and prediction.final.abstain
    assert client.requests[1][0][-1].role == "user"


def test_native_final_json_validation_feedback_uses_user_role(tmp_path, project, corpus):
    invalid = Message(
        role="assistant",
        content=json.dumps(
            {
                "answer": "Unknown [b#p1]",
                "citations": ["b#p1"],
                "abstain": False,
                "abstain_reason": None,
            }
        ),
    )
    client = Scripted(project.models.large, [invalid, abstain()])
    prediction = run_episode(tmp_path, project, corpus, client)
    assert prediction.final.abstain and prediction.validation_errors == 1
    assert client.requests[1][0][-1].role == "user"


def test_one_correction_applies_per_failure_streak_not_entire_episode(tmp_path, project, corpus):
    invalid = Message(role="assistant", content="invalid action")
    client = Scripted(
        project.models.large,
        [invalid, action("lookup_case", query="absent case"), invalid, abstain()],
    )
    prediction = run_episode(tmp_path, project, corpus, client)
    assert prediction.status == "finished" and prediction.validation_errors == 2
    assert len(client.requests) == 4


def test_repeats_and_step_budget(tmp_path, project, corpus):
    project.agent.budgets.max_steps = 3
    call = action("lookup_case", query="absent case")
    client = Scripted(project.models.large, [call, call, abstain()])
    prediction = run_episode(tmp_path, project, corpus, client)
    assert prediction.status == "budget_exhausted" and prediction.repeated_tool_calls == 1
    assert client.requests[-1][2]["force_finish"]
    assert [t["function"]["name"] for t in client.requests[-1][1]] == ["finish"]


def test_token_guard_makes_no_request(tmp_path, project, corpus):
    project.agent.budgets.max_total_tokens = 1
    client = Scripted(project.models.large, [])
    prediction = run_episode(tmp_path, project, corpus, client)
    assert prediction.status == "budget_exhausted" and not client.requests


@pytest.mark.parametrize("system", ["S1", "S2", "S3", "S4", "S5"])
@pytest.mark.parametrize("question", ["Fact?", "Comparison?", "Citation?"])
def test_every_system_three_provisional_questions(tmp_path, project, corpus, system, question):
    client = FixtureClient(getattr(project.models, project.eval.systems[system].model), "test")
    trace = TraceWriter(tmp_path / "trace.jsonl", "task", {}, root=tmp_path)
    result = run_system("task", system, question, client, corpus, project, trace)
    assert result.status == "finished"
    assert result.model_calls == (1 if system in ("S1", "S2") else 3)
    assert corpus.retriever.calls == (0 if system == "S1" else 1)
    if system == "S5":
        for line in (tmp_path / "trace.jsonl").read_text().splitlines():
            event = json.loads(line)
            if event["kind"] == "model_request":
                assert "get_citations" not in {
                    t["function"]["name"] for t in event["data"]["tools"]
                }
