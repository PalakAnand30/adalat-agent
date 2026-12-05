"""Synthetic scoring checks: no live model calls or genuine calibration labels."""

import csv
import json
from types import SimpleNamespace

import pytest
from test_evaluation import evaluation as evaluation

from adalat_agent.data.io import sha256_file, write_json
from adalat_agent.eval import test_evaluation
from adalat_agent.eval.calibration import agreement, binary_list, calibrate
from adalat_agent.eval.judging import (
    Claim,
    packets,
    quote_options,
    source_pieces,
    validate_coverage,
    validate_support,
)
from adalat_agent.eval.metrics import citation_overlap, compute, interval
from adalat_agent.eval.protocol import freeze_settings
from adalat_agent.eval.runner import run_evaluation
from adalat_agent.schemas import Message, ModelResponse, TokenUsage


@pytest.fixture
def completed(evaluation, monkeypatch):
    root, config = evaluation
    monkeypatch.setattr(test_evaluation, "agent_provenance", lambda root: {"purpose": "synthetic"})
    config.eval.calibration.sample_size = 20
    dev = run_evaluation(root, config, confirm=True)
    freeze_settings(root, config, dev["run_id"], "Synthetic test settings")
    test = run_evaluation(root, config, split="test", confirm=True)
    entries = {}
    for split, run in (("dev", dev), ("test", test)):
        entries[split] = {
            "run_id": run["run_id"],
            "manifest_path": run["manifest_path"],
            "manifest_sha256": sha256_file(root / run["manifest_path"]),
            "prediction_sha256": run["predictions_sha256"],
        }
    write_json(
        root / "results/evaluation/completion.json",
        {"runs": entries, "hard_cumulative_cap_usd": 4.73},
    )
    return root, config


class FakeJudge:
    def __init__(self, root, config, manifest, env_file):
        self.contexts = []

    def call(self, msgs, context):
        payload = json.loads(msgs[1].content)
        assert "gold_points" in payload
        answer = payload["answer"]
        value = {
            "points": [not payload["answerable"]] * len(payload["gold_points"]),
            "claims": [{"text": answer, "factual": False}] if answer else [],
        }
        return ModelResponse(
            message=Message(role="assistant", content=json.dumps(value)),
            usage=TokenUsage(input_tokens=1, output_tokens=1, source="fixture"),
            model_id="synthetic",
            revision="fixture",
            latency_seconds=0,
            original_latency_seconds=0,
            nominal_cost_usd=0,
            charged_cost_usd=0,
        )

    def close(self):
        pass


def reference_from_synthetic_scores(root, manifest):
    done = test_evaluation.scores(root, manifest)
    path = root / "review/judge_calibration.csv"
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        fields, rows = reader.fieldnames, list(reader)
    for row in rows:
        row.update(
            covered_points=json.dumps(list(map(int, done[row["sample_id"]]["points"]))),
            supported_claims="[]",
            review_method="ai",
            reviewer="Synthetic test reference",
            claim_extraction_acceptable="true",
            review_notes="Synthetic fixture only",
        )
    with (root / "review/judge_calibration_done.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def test_reference_selection_is_dev_only_and_balanced(completed):
    root, config = completed
    manifest = test_evaluation.prepare(root, config, review_method="ai")
    assert len(manifest["calibration_keys"]) == 20
    assert all(k.startswith("dev:") for k in manifest["calibration_keys"])
    assert manifest["review_provenance"]["human_verified"] is False


def test_explicit_ai_mode_required(completed):
    root, config = completed
    with pytest.raises(ValueError, match="explicit"):
        test_evaluation.prepare(root, config)


def test_insufficient_reference_stratum_rejected(completed):
    root, config = completed
    config.eval.calibration.sample_size = 40
    with pytest.raises(ValueError, match="Not enough"):
        test_evaluation.prepare(root, config, review_method="ai")


def test_preflight_never_loads_a_client(completed, monkeypatch):
    root, config = completed
    monkeypatch.setattr(
        test_evaluation, "JudgeClient", lambda *a: pytest.fail("No inference allowed")
    )
    assert test_evaluation.score(root, config)["status"] == "not run"


def test_failed_calibration_items_cannot_be_reused(completed):
    root, config = completed
    manifest = test_evaluation.prepare(root, config, review_method="ai")
    directory = root / "results/judging_history/synthetic_failed"
    directory.parent.mkdir(exist_ok=True)
    (root / test_evaluation.DIRECTORY).rename(directory)
    write_json(directory / "calibration_agreement.json", {"automation_gate_passed": False})
    assert len(manifest["calibration_keys"]) == 20
    with pytest.raises(ValueError, match="Not enough fresh"):
        test_evaluation.prepare(root, config, review_method="ai")


def test_test_scoring_blocked_before_reference(completed, monkeypatch):
    root, config = completed
    monkeypatch.setattr(
        test_evaluation, "JudgeClient", lambda *a: pytest.fail("Gate must run first")
    )
    with pytest.raises(ValueError, match="calibration"):
        test_evaluation.score(root, config, scope="all", confirm=True)


def test_changed_data_blocked_before_calls(completed, monkeypatch):
    root, config = completed
    test_evaluation.prepare(root, config, review_method="ai")
    path = root / config.eval.testset.test_path
    path.write_text(path.read_text() + "\n")
    monkeypatch.setattr(
        test_evaluation, "JudgeClient", lambda *a: pytest.fail("Data gate must run first")
    )
    with pytest.raises(ValueError, match="hash mismatch"):
        test_evaluation.score(root, config, confirm=True)


def test_blind_export_resume_and_metrics_provenance(completed, monkeypatch):
    root, config = completed
    monkeypatch.setattr(test_evaluation, "JudgeClient", FakeJudge)
    test_evaluation.score(root, config, confirm=True)
    manifest = test_evaluation.prepare(root, config, review_method="ai")
    with (root / "review/judge_calibration.csv").open(newline="") as handle:
        exported = list(csv.DictReader(handle))
    assert all(not r["covered_points"] and not r["supported_claims"] for r in exported)
    assert all(r["sample_id"].startswith("dev:") for r in exported)
    before = (root / test_evaluation.DIRECTORY / "scores.jsonl").read_bytes()
    test_evaluation.score(root, config, confirm=True)
    assert (root / test_evaluation.DIRECTORY / "scores.jsonl").read_bytes() == before
    reference_from_synthetic_scores(root, manifest)
    result = calibrate(root, config, review_method="ai")
    assert result["automation_gate_passed"] is True
    assert result["human_verified"] is False
    test_evaluation.score(root, config, scope="all", confirm=True)
    metrics = compute(root, config)
    assert metrics["human_verified"] is False
    assert metrics["judge_human_agreement"]["status"].startswith("not performed")
    assert all(r["n_questions"] == 4 for r in metrics["systems"].values())
    assert len(test_evaluation.scores(root, manifest)) == 40


def test_point_labels_cannot_be_missing_or_floats():
    for value in ("[1]", "[true, false]", "[0.0, 1]", "[2, 0]"):
        with pytest.raises(ValueError):
            binary_list(value, 2)


def test_kappa_undefined_for_single_constant_class():
    assert agreement([1, 1], [1, 1])["kappa"] is None
    assert agreement([0, 1, 0, 1], [0, 1, 0, 1])["kappa"] == 1


def test_claim_partition_cannot_drop_a_false_sentence():
    item = SimpleNamespace(gold_answer_points=["A", "B"])
    pred = SimpleNamespace(final=SimpleNamespace(answer="First. Second."))
    with pytest.raises(ValueError, match="partition"):
        validate_coverage(
            {"points": [True, False], "claims": [{"text": "First.", "factual": True}]}, item, pred
        )


def test_empty_answer_does_not_inherit_claims_from_abstention_reason():
    item = SimpleNamespace(gold_answer_points=["Outside corpus"])
    pred = SimpleNamespace(final=SimpleNamespace(answer=""))
    value = validate_coverage(
        {"points": [True], "claims": [{"text": "Outside corpus", "factual": True}]},
        item,
        pred,
    )
    assert value.points == [True]
    assert value.claims == []


def test_markdown_span_repair_preserves_all_words_and_classifications():
    item = SimpleNamespace(gold_answer_points=["A", "B"])
    answer = "The **court** held this. Another **claim**."
    pred = SimpleNamespace(final=SimpleNamespace(answer=answer))
    result = validate_coverage(
        {
            "points": [True, False],
            "claims": [
                {"text": "The court held this.", "factual": True},
                {"text": "Another claim.", "factual": False},
            ],
        },
        item,
        pred,
    )
    assert "".join(c.text for c in result.claims) == answer
    assert [c.factual for c in result.claims] == [True, False]
    with pytest.raises(ValueError, match="partition"):
        validate_coverage(
            {
                "points": [True, False],
                "claims": [{"text": "The court held this. Different claim.", "factual": True}],
            },
            item,
            pred,
        )


def test_support_cannot_invent_quotes_or_swap_inline_citations():
    claim = Claim(text="Bail granted [case#p1]", factual=True)
    packet = [
        {"para_id": "case#p1", "text": "Bail was granted."},
        {"para_id": "case#p2", "text": "Bail was granted."},
    ]
    for pid, quote in (("case#p1", "invented text"), ("case#p2", "Bail was granted.")):
        with pytest.raises(ValueError):
            validate_support(
                {"support": [{"supported": True, "evidence": [{"para_id": pid, "quote": quote}]}]},
                [claim],
                packet,
            )


def test_source_windows_cover_long_paragraphs_without_truncation():
    text = "0123456789 " * 1000
    p = SimpleNamespace(final=SimpleNamespace(citations=["a#p1"]))
    pieces = source_pieces(p, {"a#p1": text})
    coverage = set()
    for piece in pieces:
        start = piece["part"] * 1300
        coverage.update(range(start, start + len(piece["text"])))
    assert coverage == set(range(len(text)))
    assert len(packets(p, [Claim(text="A claim", factual=True)], {"a#p1": text})) > 1


def test_numbered_evidence_preserves_ocr_and_rejects_absent_ids():
    text = "The High Court held that the first remand date was included. " * 12
    piece = {"para_id": "a#p1", "part": 2, "text": text}
    excerpts = quote_options(piece)
    assert "".join(excerpts.values()) == text
    value = {"support": [{"supported": True, "evidence": [{"para_id": "a#p1", "quote_id": "2:0"}]}]}
    result = validate_support(value, [Claim(text="A claim", factual=True)], [piece])
    assert result.support[0].evidence[0].quote == excerpts["2:0"]
    value["support"][0]["evidence"][0]["quote_id"] = "2:99"
    with pytest.raises(ValueError, match="absent"):
        validate_support(value, [Claim(text="A claim", factual=True)], [piece])


def test_citation_overlap_uses_unique_ids_and_no_empty_precision_reward():
    assert citation_overlap([], ["a#p1"])["precision"] == 0
    assert citation_overlap(["a#p1", "a#p1"], ["a#p1", "b#p2"]) == {"precision": 1, "recall": 0.5}


def test_bootstrap_preserves_constant_paired_difference():
    result = interval([0.25] * 60)
    assert result["ci_low"] == result["estimate"] == result["ci_high"] == 0.25


def test_validation_feedback_does_not_reveal_blind_judge_values():
    try:
        Claim.model_validate({"text": "SECRET", "factual": "SECRET"})
    except ValueError as error:
        feedback = test_evaluation.validation_feedback(error)
    assert "SECRET" not in feedback
    assert "factual" in feedback


@pytest.mark.parametrize("failures", [2, None])
def test_support_format_repairs_are_counted_and_bounded(failures):
    seen = []

    def call(msgs, context):
        seen.append((msgs, context))
        support = (
            []
            if failures is None or len(seen) <= failures
            else [{"supported": False, "evidence": []}, {"supported": False, "evidence": []}]
        )
        return ModelResponse(
            message=Message(role="assistant", content=json.dumps({"support": support})),
            usage=TokenUsage(input_tokens=1, output_tokens=1, source="fixture"),
            model_id="synthetic",
            revision="fixture",
            latency_seconds=0,
            original_latency_seconds=0,
            nominal_cost_usd=0,
            charged_cost_usd=0,
        )

    client = SimpleNamespace(call=call)
    claims = [Claim(text="A", factual=True), Claim(text="B", factual=True)]

    def validate(v):
        return validate_support(v, claims, [])

    if failures is None:
        with pytest.raises(ValueError, match="failed 4 times"):
            test_evaluation.validated_call(client, [], validate, {})
        assert len(seen) == 4
    else:
        result, calls = test_evaluation.validated_call(client, [], validate, {})
        assert len(result.support) == 2
        assert len(calls) == len(seen) == 3
    assert "exactly 2 support decisions" in seen[1][0][-1].content
