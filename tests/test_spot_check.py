"""Synthetic annotations only; these tests never write real human-review results."""

import json
from collections import Counter
from pathlib import Path

import pytest

from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.reporting.language import PROVENANCE_NOTE
from adalat_agent.reporting.spot_check import provenance_note, section
from adalat_agent.review.spot_check import (
    DIRECTORY,
    SOURCES,
    SUMMARY,
    checked_submission,
    confirmed_ci,
    prepare,
    render_html,
    sample,
    score,
    score_values,
    template_submission,
)
from adalat_agent.schemas import FinalAnswer, Prediction
from adalat_agent.schemas import TestItem as Item


@pytest.fixture
def review_root(tmp_path):
    types = (
        "single_document_fact",
        "multi_document_comparison",
        "citation_tracing",
        "unanswerable",
    )
    items, predictions, scores, paragraphs = [], [], [], {}
    missing = "test:S4:citation_tracing-00"
    for kind in types:
        for i in range(15):
            identifier = f"{kind}-{i:02d}"
            answerable = kind != "unanswerable"
            item = Item(
                id=identifier,
                type=kind,
                question=f"Fictional question {identifier}?",
                gold_answer_points=["Point one.", "Point two."],
                gold_support=[identifier + "#p1"] if answerable else [],
                answerable=answerable,
                split="test",
                verified=True,
                verification_method="ai",
                notes="Synthetic test fixture, not research data.",
            )
            items.append(item.model_dump())
            paragraphs[identifier + "#p1"] = "Fixture text </script><img src=x onerror=alert(1)>"
            for system in ("S2", "S4"):
                prediction = Prediction(
                    task_id=identifier,
                    system_id=system,
                    question=item.question,
                    final=FinalAnswer(
                        answer="Point one. Point two.",
                        citations=[],
                        abstain=False,
                        abstain_reason=None,
                    ),
                    status="finished",
                    model_id="secret-model-name",
                    revision=None,
                    prompt_version="fixture",
                    trace_path="unused",
                    model_calls=1,
                    tool_calls=0,
                    valid_tool_calls=0,
                    malformed_tool_calls=0,
                    repeated_tool_calls=0,
                    validation_errors=0,
                    forced_finish=False,
                    input_tokens=0,
                    output_tokens=0,
                    charged_cost_usd=0,
                    nominal_cost_usd=0,
                    cache_hits=0,
                    latency_seconds=0,
                    retrieved_para_ids=[],
                    read_para_ids=[],
                    exposed_para_ids=[],
                )
                predictions.append({"prediction": prediction.model_dump(), "split": "test"})
                key = f"test:{system}:{identifier}"
                if key != missing:
                    scores.append({"key": key, "points": [True, False]})
    write_jsonl(tmp_path / SOURCES[1], items)
    digest = sha256_file(tmp_path / SOURCES[1])
    write_json(tmp_path / SOURCES[0], {"test_sha256": digest})
    write_jsonl(tmp_path / SOURCES[2], predictions)
    write_jsonl(tmp_path / SOURCES[3], scores)
    write_json(tmp_path / SOURCES[4], paragraphs)
    write_json(
        tmp_path / SOURCES[5],
        {"status": "complete", "test_sha256": digest, "missing_judge_scores": [missing]},
    )
    return tmp_path


def synthetic_labels(public, key):
    labels = template_submission(public)
    labels.update(reviewer="Synthetic fixture, not a real review", human_review_attested=True)
    for row in labels["gold"]:
        row["label"] = "correct_supported"
    for row in labels["judge"]:
        row["label"] = "covered" if key["judge"][row["id"]]["covered"] else "not_covered"
    return labels


def test_sampling_is_stratified_repeatable_disjoint_and_blinded(review_root):
    public, key, manifest = sample(review_root)
    assert sample(review_root) == (public, key, manifest)
    assert sorted(manifest["policy"]["gold_type_counts"].values()) == [6, 6, 6, 7]
    assert set(manifest["policy"]["judge_system_type_counts"].values()) == {5}
    assert len(public["gold"]) == 25 and len(public["judge"]) == 40
    gold_ids = {x["task_id"] for x in key["gold"].values()}
    judge_ids = {x["task_id"] for x in key["judge"].values()}
    assert not gold_ids & judge_ids
    assert len(judge_ids) == 20
    assert set(Counter((x["system"], x["task_id"]) for x in key["judge"].values()).values()) == {1}
    assert all(
        set(x) == {"id", "question", "gold_point", "answer", "explanation"} for x in public["judge"]
    )
    html = render_html(public)
    assert "secret-model-name" not in html
    assert "</script><img src=x" not in html
    assert "\\u003c/script>" in html
    assert "human-spot-check-v1" not in html


def test_preparation_never_creates_human_results_and_detects_source_tampering(review_root):
    before = {p: sha256_file(review_root / p) for p in SOURCES}
    prepare(review_root)
    assert not (review_root / SUMMARY).exists()
    assert provenance_note(review_root) == PROVENANCE_NOTE
    assert section(review_root) == ""
    assert prepare(review_root, check=True)["human_review_completed"] is False
    assert before == {p: sha256_file(review_root / p) for p in SOURCES}
    path = review_root / SOURCES[1]
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ValueError, match="Frozen test hash"):
        prepare(review_root)


@pytest.mark.parametrize("invalid", ["blank", "ai", "unattested", "duplicate", "wrong_sample"])
def test_invalid_or_nonhuman_submissions_cannot_create_results(review_root, invalid):
    public, key, _ = sample(review_root)
    prepare(review_root)
    raw = synthetic_labels(public, key)
    if invalid == "blank":
        raw = template_submission(public)
    elif invalid == "ai":
        raw["review_method"] = "ai"
    elif invalid == "unattested":
        raw["human_review_attested"] = False
    elif invalid == "duplicate":
        raw["judge"][0]["id"] = raw["judge"][1]["id"]
    else:
        raw["review_id"] = "another worksheet"
    with pytest.raises(ValueError):
        score(review_root, raw)
    assert not (review_root / SUMMARY).exists()
    assert not (review_root / DIRECTORY / "human_labels.json").exists()


def test_scoring_uses_question_clusters_keeps_ambiguity_and_leaves_inputs_unchanged(review_root):
    public, key, manifest = sample(review_root)
    raw = synthetic_labels(public, key)
    raw["gold"][0].update(label="ambiguous", notes="Fixture | flag <script>\nnext line")
    raw["judge"][0]["label"] = "not_covered" if raw["judge"][0]["label"] == "covered" else "covered"
    before = {p: sha256_file(review_root / p) for p in SOURCES}
    prepare(review_root)
    measured = score(review_root, raw)
    assert measured == score_values(public, key, manifest, raw)
    assert measured["gold_validity"]["confirmed_share"]["estimate"] == 49 / 50
    assert measured["gold_validity"]["confirmed_share"]["questions"] == 25
    assert measured["judge_agreement"]["accuracy"] == 39 / 40
    assert measured["judge_questions"] == 20
    assert measured["judge_agreement"]["bootstrap_unit"].startswith("test question")
    assert score(review_root, check=True) == measured
    assert before == {p: sha256_file(review_root / p) for p in SOURCES}
    report = section(review_root)
    assert "ambiguous=1" in report and "Judge agreement" in report
    assert "&lt;script&gt;" in report and "&#124;" in report
    assert "Human spot-check by the author" in provenance_note(review_root)
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text()
    with_human_note = readme.replace(PROVENANCE_NOTE, provenance_note(review_root, brief=True))
    assert len(with_human_note.split()) < 1000
    changed = json.loads(json.dumps(raw))
    changed["gold"][0]["label"] = "incorrect"
    with pytest.raises(ValueError, match="frozen"):
        score(review_root, changed)
    measured["judge_agreement"]["accuracy"] = 1.0
    write_json(review_root / SUMMARY, measured)
    with pytest.raises(ValueError, match="do not match"):
        score(review_root, check=True)


def test_constant_label_kappa_is_undefined_and_gold_share_weights_points(review_root):
    public, key, manifest = sample(review_root)
    for value in key["judge"].values():
        value["covered"] = True
    labels = synthetic_labels(public, key)
    judged = score_values(public, key, manifest, labels)["judge_agreement"]
    assert judged["accuracy"] == 1
    assert judged["kappa"] is None and judged["kappa_valid_resamples"] == 0
    assert confirmed_ci({"a": [1, 1], "b": [0]})["estimate"] == 2 / 3
    assert checked_submission(public, labels).review_method == "human"
