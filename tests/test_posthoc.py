"""Synthetic fixtures for the one-run gate, paired statistics and offline post-hoc report."""

import subprocess
from pathlib import Path

import pytest

from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.eval import posthoc, posthoc_protocol
from adalat_agent.eval.failures import CAUSES, automatic_label
from adalat_agent.eval.ledger import read_jsonl
from adalat_agent.eval.metrics import interval
from adalat_agent.eval.posthoc_metrics import headline, paired_delta, question_rows
from adalat_agent.eval.posthoc_protocol import DIRECTORY, REGISTRATION, TEST_FILE
from adalat_agent.schemas import FinalAnswer, Prediction
from adalat_agent.schemas import TestItem as Item


def test_generation_without_confirmation_never_opens_test_questions(tmp_path, monkeypatch):
    monkeypatch.setattr(posthoc, "approved", lambda *args: None)
    monkeypatch.setattr(
        posthoc, "question_projection", lambda *args: pytest.fail("Gold/test read before approval")
    )
    assert posthoc.run_generation(tmp_path) == {
        "status": "awaiting_explicit_run_it",
        "new_model_calls": 0,
    }


def test_generation_projection_does_not_access_gold(monkeypatch):
    class QuestionOnly(dict):
        def __getitem__(self, key):
            assert key in ("id", "question", "split")
            return super().__getitem__(key)

    monkeypatch.setattr(
        posthoc,
        "read_jsonl",
        lambda _: [QuestionOnly(id="fixture", question="Fictional question?", split="test")],
    )
    assert posthoc.question_projection(Path("/unused"), {"questions_per_system": 1}) == [
        {"id": "fixture", "question": "Fictional question?"}
    ]


def test_registration_requires_commit_and_preserves_scientific_hashes(tmp_path, monkeypatch):
    monkeypatch.setattr(posthoc_protocol, "protect_index", lambda _: None)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    source = tmp_path / "source.py"
    source.write_text("# synthetic fixture\n")
    write_jsonl(tmp_path / TEST_FILE, [])
    record = {
        "test_sha256": sha256_file(tmp_path / TEST_FILE),
        "source_sha256": {"source.py": sha256_file(source)},
    }
    write_json(tmp_path / REGISTRATION, record)
    (tmp_path / "DECISIONS.md").write_text(
        "## v1.1 pre-registration\n" + sha256_file(tmp_path / REGISTRATION)
    )
    with pytest.raises(ValueError, match="committed"):
        posthoc_protocol.checked_registration(tmp_path)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=Synthetic Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "fixture registration",
        ],
        cwd=tmp_path,
        check=True,
    )
    assert posthoc_protocol.checked_registration(tmp_path)[0] == record
    source.write_text("# changed fixture\n")
    with pytest.raises(ValueError, match="scientific"):
        posthoc_protocol.checked_registration(tmp_path)


def test_paired_citations_use_answerable_questions_and_quantiles_stay_paired():
    a = [
        {"task_id": "a", "answerable": True, "citation_precision": 1, "active_seconds": 1},
        {"task_id": "u", "answerable": False, "citation_precision": 0, "active_seconds": 100},
    ]
    b = [
        {"task_id": "a", "answerable": True, "citation_precision": 0, "active_seconds": 0},
        {"task_id": "u", "answerable": False, "citation_precision": 0, "active_seconds": 10},
    ]
    assert paired_delta(a, b, "citation_precision")["estimate"] == 1
    assert paired_delta(a, b, "citation_precision")["n"] == 1
    assert paired_delta(a, b, "latency_p95_seconds")["estimate"] == pytest.approx(85.55)


def test_paired_validity_uses_ratio_of_totals():
    a = [
        {"task_id": "a", "valid_tool_calls": 1, "tool_calls": 1},
        {"task_id": "b", "valid_tool_calls": 0, "tool_calls": 9},
    ]
    b = [
        {"task_id": "a", "valid_tool_calls": 0, "tool_calls": 1},
        {"task_id": "b", "valid_tool_calls": 1, "tool_calls": 1},
    ]
    assert paired_delta(a, b, "tool_call_validity")["estimate"] == pytest.approx(-0.4)


def test_stage_cap_cannot_spend_another_stage_allowance(tmp_path):
    from adalat_agent.config import load_configs
    from adalat_agent.models.budget import BudgetExceeded

    ledger_path = tmp_path / posthoc_protocol.LEDGER
    write_jsonl(
        ledger_path,
        [
            {
                "event": "reserve",
                "reservation_id": "fixture",
                "amount": 0.05,
                "context": {"phase": "C", "stage": "judge"},
            },
            {"event": "settle", "reservation_id": "fixture", "actual": 0.05},
        ],
    )
    approval = {"cumulative_usd_cap": 5, "stages": {"judge": {"additional_usd_cap": 0.05}}}
    ledger = posthoc_protocol.PhaseCLedger(tmp_path, approval, "judge")
    model = load_configs(Path(__file__).resolve().parents[1] / "configs").models.large
    with pytest.raises(BudgetExceeded, match="stage USD"):
        ledger.reserve(1, 1, model)
    assert len(read_jsonl(ledger_path)) == 2


def test_judge_substage_cannot_override_billing_stage(tmp_path):
    from types import SimpleNamespace

    class Pool:
        def complete(self, *args, **kwargs):
            return SimpleNamespace(model_dump=lambda: {"fixture": True})

    ledger = SimpleNamespace(context={})
    judge = posthoc.TestJudge(tmp_path, Pool(), ledger, "judge")
    judge.call([], {"split": "test", "stage": "coverage", "task_id": "fixture", "system_id": "S2"})
    assert ledger.context["stage"] == "judge"
    assert ledger.context["judge_substage"] == "coverage"


def prediction(task, system, question, answerable, trace):
    return Prediction(
        task_id=task,
        system_id=system,
        question=question,
        final=FinalAnswer(
            answer="Point one. Point two. [doc#p1]" if answerable else "",
            citations=["doc#p1"] if answerable else [],
            abstain=not answerable,
            abstain_reason=None if answerable else "Fictional corpus cannot support this.",
        ),
        status="finished",
        model_id="synthetic-fixture",
        revision=None,
        prompt_version="fixture",
        trace_path=trace,
        model_calls=1,
        tool_calls=1,
        valid_tool_calls=1,
        malformed_tool_calls=0,
        repeated_tool_calls=0,
        validation_errors=0,
        forced_finish=False,
        input_tokens=10,
        output_tokens=5,
        charged_cost_usd=0,
        nominal_cost_usd=0,
        cache_hits=0,
        latency_seconds=0.01,
        retrieved_para_ids=["doc#p1"] if answerable else [],
        read_para_ids=[],
        exposed_para_ids=["doc#p1"] if answerable else [],
    )


@pytest.fixture
def synthetic_posthoc(tmp_path):
    items = {
        name: Item(
            id=name,
            type="single_document_fact" if value else "unanswerable",
            question=f"Fictional question {name}?",
            gold_answer_points=["Point one.", "Point two."],
            gold_support=["doc#p1"] if value else [],
            answerable=value,
            split="test",
            verified=True,
            verification_method="ai",
            notes="Synthetic test fixture, not measured research",
        )
        for name, value in (("a", True), ("u", False))
    }
    write_jsonl(tmp_path / TEST_FILE, [q.model_dump() for q in items.values()])
    registration = {
        "test_sha256": sha256_file(tmp_path / TEST_FILE),
        "systems": ["S2", "S4"],
        "questions_per_system": 2,
        "configuration": "synthetic_fixture",
        "model": {"model_id": "synthetic-fixture"},
        "bootstrap": {"seed": 42, "resamples": 1000, "confidence_level": 0.95},
    }
    write_json(tmp_path / REGISTRATION, registration)
    directory = tmp_path / DIRECTORY
    write_json(
        directory / "preflight.json",
        {"preregistration_sha256": sha256_file(tmp_path / REGISTRATION)},
    )
    for name in ("judging.json", "failures.json"):
        write_json(directory / name, {"status": "complete"})
    write_json(directory / "authorization.json", {"scope": "synthetic fixture"})
    write_json(
        directory / "generation.json",
        {
            "status": "complete",
            "preregistration_commit": "fixture",
            "preflight_sha256": sha256_file(directory / "preflight.json"),
        },
    )
    predicted, scores, history, events, labels = {}, {}, [], {}, []
    for system in ("S2", "S4"):
        for task, q in items.items():
            trace = str(DIRECTORY / "traces" / (system + task + ".jsonl"))
            p = prediction(task, system, q.question, q.answerable, trace)
            predicted[system, task] = p
            write_jsonl(tmp_path / trace, [])
            events[trace] = []
            history.append({"split": "test", "prediction": p.model_dump()})
            key = f"test:{system}:{task}"
            score = {
                "key": key,
                "correctness": 1,
                "faithfulness": 1 if q.answerable else None,
                "points": [True, True],
                "claims": [{"text": p.final.answer, "factual": True}] if q.answerable else [],
                "factual_support": [
                    {
                        "supported": True,
                        "evidence": [{"para_id": "doc#p1", "quote": "Point one. Point two."}],
                    }
                ]
                if q.answerable
                else [],
            }
            scores[key] = score
            if system == "S4":
                labels.append(
                    {
                        "key": key,
                        "system": system,
                        "split": "test",
                        "type": q.type,
                        **automatic_label(q, p, score),
                    }
                )
    write_jsonl(directory / "predictions.jsonl", history)
    write_jsonl(directory / "scores.jsonl", list(scores.values()))
    write_jsonl(directory / "failure_tags.jsonl", labels)
    write_json(directory / "paragraphs.json", {"doc#p1": "Point one. Point two."})
    write_jsonl(directory / "cost_ledger.jsonl", [])
    old = question_rows(items, predicted, scores, history, events, [])
    write_jsonl(tmp_path / "results/release/inputs/question_metrics.jsonl", old)
    write_json(tmp_path / "results/metrics.json", {"systems": headline(old)})
    write_json(
        tmp_path / "results/analysis/analysis.json",
        {
            "failure_counts": {
                "test": {
                    "S4": {
                        "categories": {c: {"count": 0, "rate": interval([0, 0])} for c in CAUSES}
                    }
                }
            }
        },
    )
    return tmp_path


def test_synthetic_comparison_reproduces_offline(synthetic_posthoc, monkeypatch):
    import httpx

    from adalat_agent.reporting.posthoc import derive, generate

    monkeypatch.setattr(
        httpx.Client, "request", lambda *a, **k: pytest.fail("No HTTP in reporting")
    )
    generate(synthetic_posthoc)
    assert generate(synthetic_posthoc, check=True)["status"] == "reproduced"
    metrics = derive(synthetic_posthoc)
    assert (
        metrics["paired_differences"]["S4_v1_1_minus_S4_v1_0"]["answer_correctness"]["estimate"]
        == 0
    )
    assert metrics["versions"]["v1.1"]["S4"]["n_questions"] == 2


def test_changed_scalar_score_is_rejected(synthetic_posthoc):
    from adalat_agent.reporting.posthoc import derive

    path = synthetic_posthoc / DIRECTORY / "scores.jsonl"
    rows = read_jsonl(path)
    rows[0]["correctness"] = 0.5
    write_jsonl(path, rows)
    with pytest.raises(ValueError, match="scalar scores"):
        derive(synthetic_posthoc)
