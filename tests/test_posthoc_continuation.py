"""Scheduling failures never become semantic scores or trigger automatic retries."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.eval.ledger import read_jsonl
from adalat_agent.eval.posthoc_protocol import DIRECTORY

spec = importlib.util.spec_from_file_location(
    "posthoc_continuation",
    Path(__file__).resolve().parents[1] / "scripts/archive/continue_phase_c_scoring.py",
)
continuation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(continuation)


def test_exhausted_items_are_skipped_and_never_imputed(tmp_path, monkeypatch):
    directory = tmp_path / DIRECTORY
    (tmp_path / "results/v1_1/cache").mkdir(parents=True)
    proposal = directory / "judge_recovery_proposal.json"
    write_json(proposal, {"failed_key": "test:S4:blocked"})
    write_json(
        directory / "judge_recovery_authorization.json",
        {"proposal_sha256": sha256_file(proposal)},
    )
    write_jsonl(directory / "judge_errors.jsonl", [{"key": "test:S4:blocked"}])
    write_jsonl(directory / "scores.jsonl", [{"key": "test:S2:done"}])
    predicted = {("S2", "done"): None}
    predicted.update({("S4", task): None for task in ("blocked", "first", "next")})
    monkeypatch.setattr(continuation, "approved", lambda *args: ({}, {"episodes": 4}, "fixture"))
    monkeypatch.setattr(
        continuation, "scored_inputs", lambda _: ({q: None for _, q in predicted}, predicted)
    )
    monkeypatch.setattr(continuation, "save_evidence", lambda *args: {})
    monkeypatch.setattr(continuation, "content_protocol", lambda _: "fixture")
    closed = []
    pool = SimpleNamespace(close=lambda: closed.append(True))
    monkeypatch.setattr(continuation, "clients", lambda *args: (None, None, pool))
    attempted = []

    def score(client, key, *args):
        attempted.append(key)
        if key == "test:S4:first":
            raise ValueError("Judge JSON validation failed 4 times: synthetic formatting failure")
        return {"key": key}

    monkeypatch.setattr(continuation, "score_one", score)
    continuation.run(tmp_path, None)
    assert attempted == ["test:S4:first", "test:S4:next"]
    assert [r["key"] for r in read_jsonl(directory / "scores.jsonl")] == [
        "test:S2:done",
        "test:S4:next",
    ]
    assert len(read_jsonl(directory / "judge_errors.jsonl")) == 2
    assert json.loads((directory / "judging.json").read_text()) == {
        "status": "incomplete",
        "scored_answers": 2,
        "failed_judging_items": 2,
    }
    continuation.run(tmp_path, None)
    assert attempted == ["test:S4:first", "test:S4:next"]
    assert len(closed) == 2


def test_incomplete_judging_cannot_be_published(tmp_path):
    import pytest

    from adalat_agent.reporting.posthoc import derive

    write_json(tmp_path / "configs/v1_1/test_preregistration.json", {})
    write_json(tmp_path / DIRECTORY / "generation.json", {"status": "complete"})
    write_json(tmp_path / DIRECTORY / "judging.json", {"status": "incomplete"})
    with pytest.raises(ValueError, match="incomplete"):
        derive(tmp_path)
