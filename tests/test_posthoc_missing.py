"""Missing judge scores do not become successes, failures or free generation."""

import ast
import json
from pathlib import Path

import pytest
from test_posthoc import synthetic_posthoc  # noqa: F401

from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.eval.ledger import read_jsonl
from adalat_agent.eval.posthoc_missing import missing_authorization, missing_label
from adalat_agent.eval.posthoc_protocol import DIRECTORY
from adalat_agent.reporting.posthoc import derive, generate


@pytest.fixture
def missing_case(request):
    root = request.getfixturevalue("synthetic_posthoc")
    directory = root / DIRECTORY
    key = "test:S4:a"
    original_scores = read_jsonl(directory / "scores.jsonl")
    original_scores = [r for r in original_scores if r["key"] != key]
    write_jsonl(directory / "scores.jsonl", original_scores)
    write_json(
        directory / "judge_recovery_proposal.json",
        {
            "failed_key": key,
            "completed_scores": len(original_scores),
            "preserve_sha256": {
                name: sha256_file(directory / name)
                for name in ("scores.jsonl", "predictions.jsonl")
            },
        },
    )
    write_json(
        directory / "judge_recovery_outcome.json",
        {
            "status": "exhausted_without_valid_score",
            "key": key,
            "additional_fresh_replies": 4,
            "additional_usage_tokens": 100,
            "additional_known_usd": 0.001,
        },
    )
    proposal = directory / "missing_score_reporting_proposal.json"
    write_json(
        proposal,
        {
            "failed_keys": [key],
            "recovery_outcome_sha256": sha256_file(directory / "judge_recovery_outcome.json"),
        },
    )
    write_json(
        directory / "missing_score_reporting_authorization.json",
        {
            "status": "authorized",
            "proposal_sha256": sha256_file(proposal),
            "missing_keys": [key],
        },
    )
    write_jsonl(directory / "judge_errors.jsonl", [{"key": key}])
    write_json(directory / "judge_recovery_authorization.json", {"synthetic_fixture": True})
    write_jsonl(directory / "judge_calls.jsonl", [])
    labels = read_jsonl(directory / "failure_tags.jsonl")
    labels = [
        missing_label(key, "S4", "single_document_fact") if r["key"] == key else r for r in labels
    ]
    write_jsonl(directory / "failure_tags.jsonl", labels)
    write_json(directory / "judging.json", {"status": "complete_with_missing_scores"})
    return root


def test_missing_score_keeps_generation_cost_denominator_and_excludes_only_judged_metrics(
    missing_case,
):
    metrics = derive(missing_case)
    system = metrics["versions"]["v1.1"]["S4"]
    assert system["n_questions"] == 2
    assert system["answer_correctness"]["n"] == 1
    assert system["cost_usd_per_task"]["n"] == 2
    assert system["citation_precision"]["n"] == 1
    assert system["answers_without_factual_claims"] == 1  # Only the scored empty answer.
    assert metrics["failure_unclassified_judge_errors"] == 1
    assert metrics["failure_scored_agent_answers"] == 1
    assert metrics["missing_correctness_bounds"]["S4"] == {
        "lower": 0.5,
        "upper": 1.0,
        "n_questions": 2,
        "n_missing": 1,
    }
    assert metrics["paired_differences"]["S4_v1_1_minus_S4_v1_0"]["answer_correctness"]["n"] == 1
    assert metrics["paired_differences"]["S4_v1_1_minus_S4_v1_0"]["cost_usd_per_task"]["n"] == 2
    row = next(r for r in metrics["question_rows"] if r["key"] == "test:S4:a")
    assert row["answer_correctness"] is None
    assert row["factual_claims"] is None
    generate(missing_case)
    assert generate(missing_case, check=True)["status"] == "reproduced"
    assert "Scoring exception" in (missing_case / DIRECTORY / "report.md").read_text()
    from adalat_agent.reporting.posthoc import summary

    assert "Missing judge scores: 1; no imputation" in summary(missing_case, brief=True)


def test_missing_exception_cannot_exclude_additional_items_or_rewrite_prior_scores(missing_case):
    directory = missing_case / DIRECTORY
    path = directory / "missing_score_reporting_authorization.json"
    value = json.loads(path.read_text())
    value["missing_keys"].append("test:S2:a")
    write_json(path, value)
    with pytest.raises(ValueError, match="exclude other"):
        missing_authorization(missing_case)
    value["missing_keys"].pop()
    write_json(path, value)
    scores = read_jsonl(directory / "scores.jsonl")
    scores[0]["correctness"] = 0
    write_jsonl(directory / "scores.jsonl", scores)
    with pytest.raises(ValueError, match="previously completed"):
        missing_authorization(missing_case)


def test_residual_judge_prompt_is_identical_to_original():
    root = Path(__file__).resolve().parents[1]

    def instruction(name):
        tree = ast.parse((root / "src/adalat_agent/eval" / name).read_text())
        function = next(
            n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run_failures"
        )
        for node in ast.walk(function):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "Message"
            ):
                values = {k.arg: k.value for k in node.keywords}
                if (
                    isinstance(values.get("role"), ast.Constant)
                    and values["role"].value == "system"
                ):
                    return ast.dump(values["content"], include_attributes=False)
        pytest.fail("No residual-review instruction found")

    assert instruction("posthoc.py") == instruction("posthoc_missing.py")


def test_json_packing_preserves_every_value_and_only_changes_over_limit_requests():
    from adalat_agent.eval.posthoc_missing import pack_payload
    from adalat_agent.models.budget import prompt_token_upper_bound
    from adalat_agent.schemas import Message

    payload = {f"field_{i}": " keep  exact spaces Ω " for i in range(30)}
    messages = [
        Message(role="system", content="Fixed rubric"),
        Message(role="user", content=json.dumps(payload, ensure_ascii=False)),
    ]
    original = prompt_token_upper_bound([m.model_dump() for m in messages], [])
    assert pack_payload(messages, original) is messages
    packed = pack_payload(messages, original - 1)
    assert packed[0] is messages[0]
    assert json.loads(packed[1].content) == payload
    assert messages[1].content != packed[1].content
    assert prompt_token_upper_bound([m.model_dump() for m in packed], []) < original
