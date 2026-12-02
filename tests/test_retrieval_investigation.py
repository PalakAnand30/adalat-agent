"""Dev isolation, synthetic screening and physical HTTP admission controls."""

import httpx
import pytest

from adalat_agent.retrieval import investigation
from adalat_agent.retrieval.investigation import SyntheticQuery, choose_candidates
from adalat_agent.retrieval.investigation import test_exclusion_ids as exclusion_ids
from adalat_agent.retrieval.query_generation import (
    ApprovedRequestLimit,
    CountedHTTP,
    acceptance,
    restore_quote,
)


def test_exclusion_reads_only_gold_identifiers(monkeypatch):
    class IDsOnly(dict):
        def __getitem__(self, key):
            assert key == "gold_support"
            return super().__getitem__(key)

    monkeypatch.setattr(investigation, "read_jsonl", lambda _: [IDsOnly(gold_support=["hold#p2"])])
    assert exclusion_ids("unused") == ({"hold"}, {"hold#p2"})


def test_sampling_excludes_entire_heldout_and_dev_documents(monkeypatch):
    monkeypatch.setattr(investigation, "CANDIDATES", 4)
    docs = ["a", "b", "c", "d", "held", "dev"]
    rows = [{"doc_id": d, "para_id": d + "#p1", "text": (d + " context ") * 40} for d in docs]
    areas = {d: "area1" if d in ("a", "b", "held") else "area2" for d in docs}
    first = choose_candidates(rows, areas, {"held"}, {"dev"})
    assert {r["doc_id"] for r in first} == {"a", "b", "c", "d"}
    assert choose_candidates(list(reversed(rows)), areas, {"held"}, {"dev"}) == first


def test_high_overlap_or_fabricated_proof_is_rejected():
    source = {"text": " ".join("term" + str(i) for i in range(20))}
    value = SyntheticQuery(
        usable=True, question=source["text"], answer="supported", evidence_quote="term1"
    )
    assert acceptance(source, value)[1] == "lexical_overlap"
    assert (
        acceptance(source, value.model_copy(update={"evidence_quote": "invented proof"}))[1]
        == "non_verbatim_evidence"
    )


def test_post_limit_counts_rejected_requests_before_any_extra_network_attempt(tmp_path):
    seen = []

    def reject(request):
        seen.append(request)
        return httpx.Response(429, json={"error": "synthetic"})

    with CountedHTTP(tmp_path / "counter.json", 2, transport=httpx.MockTransport(reject)) as http:
        http.post("https://example.invalid")
        http.post("https://example.invalid")
        with pytest.raises(ApprovedRequestLimit):
            http.post("https://example.invalid")
    assert len(seen) == 2


def test_quote_restoration_changes_whitespace_only():
    source = {"text": "The Court\n    granted   bail. No finding of guilt."}
    value = SyntheticQuery(
        usable=True, question="query", answer="answer", evidence_quote="Court granted bail."
    )
    fixed, changed = restore_quote(source, value)
    assert changed and fixed.evidence_quote == "Court\n    granted   bail."
    assert fixed.question == value.question
    fabricated = value.model_copy(update={"evidence_quote": "Court denied bail."})
    assert restore_quote(source, fabricated) == (fabricated, False)


def test_retrieval_candidate_selection_never_uses_synthetic_or_lexical():
    from adalat_agent.retrieval.study import select_top_two

    def scores(recall, mrr):
        return {"metrics": {"recall_at_8": {"estimate": recall}, "mrr_at_10": {"estimate": mrr}}}

    comparison = {
        "cohorts": {
            "dev": {"a": scores(0.3, 0.2), "b": scores(0.3, 0.4), "c": scores(0.1, 1)},
            "synthetic": None,
            "lexical_lookup": None,
        }
    }
    assert select_top_two(comparison) == ["b", "a"]


def test_dev_runner_rejects_test_rows_before_using_question_content(tmp_path):
    from adalat_agent.data.io import write_jsonl
    from adalat_agent.retrieval.dev_evaluation import DEV_FILE, dev_items

    row = {
        "id": "synthetic-guard",
        "type": "unanswerable",
        "question": "fixture question",
        "gold_answer_points": ["a", "b"],
        "gold_support": [],
        "answerable": False,
        "split": "test",
        "verified": False,
        "notes": "fixture",
    }
    write_jsonl(tmp_path / DEV_FILE, [row] * 20)
    with pytest.raises(ValueError, match="Only the frozen twenty"):
        dev_items(tmp_path)


def test_weighted_fusion_preserves_dense_window_for_visible_search_snippets():
    from types import SimpleNamespace

    from adalat_agent.retrieval.core import RankedParagraph
    from adalat_agent.retrieval.study import weighted_fusion

    records = [SimpleNamespace(para_id="a#p1"), SimpleNamespace(para_id="b#p1")]
    lexical = [RankedParagraph(0, 1), RankedParagraph(1, 0.5)]
    dense = [RankedParagraph(1, 0.9, 100, 200), RankedParagraph(0, 0.8, 30, 60)]
    result = weighted_fusion([lexical, dense], records, [2, 1])
    assert result[0].record_index == 0
    assert (result[0].start_char, result[0].end_char) == (30, 60)


def test_dev_inference_without_confirmation_makes_no_model_calls(tmp_path):
    from adalat_agent.data.io import write_json
    from adalat_agent.retrieval.dev_evaluation import DEV_DIRECTORY, run_dev

    write_json(tmp_path / DEV_DIRECTORY / "generation_preflight.json", {"fixture": True})
    assert run_dev(tmp_path) == {"status": "awaiting_explicit_run_it", "model_calls": 0}


def test_paired_citation_comparison_excludes_unanswerable_controls():
    from types import SimpleNamespace

    from adalat_agent.reporting.retrieval_investigation import paired_metric

    items = {
        "answerable": SimpleNamespace(answerable=True),
        "unanswerable": SimpleNamespace(answerable=False),
    }
    a = {"answerable": {"citation_precision": 0.5}, "unanswerable": {"citation_precision": 0}}
    b = {q: {"citation_precision": 0} for q in items}
    result = paired_metric(a, b, items, "citation_precision")
    assert result["n"] == 1
    assert result["estimate"] == 0.5


def test_rotating_keys_share_admission_observations(tmp_path, monkeypatch):
    from pathlib import Path

    from adalat_agent.config import load_configs
    from adalat_agent.models.budget import CostLedger
    from adalat_agent.retrieval.dev_evaluation import KeyPool
    from adalat_agent.schemas import Message

    monkeypatch.setenv("GROQ_API_KEY", "fixture-key-one")
    monkeypatch.setenv("GROQ_API_KEY2", "fixture-key-two")
    model = load_configs(Path(__file__).resolve().parents[1] / "configs").models.large
    pool = KeyPool(tmp_path, model, CostLedger(5))
    try:
        prefix = [Message(role="system", content="long fixture policy " * 200)]
        future = prefix + [Message(role="user", content="append fixture evidence")]
        pool.clients[0].prompt_budget.observe([m.model_dump() for m in prefix], [], 100)
        assert pool.prompt_bound(future, []) == pool.clients[1].prompt_bound(future, [])
        pool.clients[1].prompt_budget.observe([m.model_dump() for m in future], [], 150)
        assert pool.prompt_bound(future, []) == pool.clients[1].prompt_bound(future, [])
    finally:
        pool.close()


def test_correction_cannot_exceed_original_call_allowance(tmp_path, monkeypatch):
    from pathlib import Path

    from adalat_agent.config import load_configs
    from adalat_agent.data.io import write_json
    from adalat_agent.models.budget import BudgetExceeded, CostLedger
    from adalat_agent.retrieval.dev_evaluation import KeyPool
    from adalat_agent.schemas import Message, ModelResponse, TokenUsage

    monkeypatch.setenv("GROQ_API_KEY", "fixture-key-one")
    monkeypatch.setenv("GROQ_API_KEY2", "fixture-key-two")
    path = tmp_path / "counter.json"
    write_json(path, {"logical_calls": 0, "conservative_tokens_used": 0})
    model = load_configs(Path(__file__).resolve().parents[1] / "configs").models.large
    pool = KeyPool(
        tmp_path,
        model,
        CostLedger(5),
        allowance={"path": path, "max_calls": 1, "max_tokens": 10000},
    )
    calls = []

    def complete(*args, **kwargs):
        calls.append(True)
        return ModelResponse(
            message=Message(role="assistant", content="fixture"),
            usage=TokenUsage(input_tokens=41, output_tokens=1),
            model_id=model.model_id,
            revision=None,
            latency_seconds=0,
            original_latency_seconds=0,
            nominal_cost_usd=0,
            charged_cost_usd=0,
        )

    for client in pool.clients:
        monkeypatch.setattr(client, "complete", complete)
    try:
        pool.complete([Message(role="user", content="fixture")], [], max_output_tokens=10)
        with pytest.raises(BudgetExceeded, match="allowance"):
            pool.complete([Message(role="user", content="fixture")], [], max_output_tokens=10)
        assert len(calls) == 1
    finally:
        pool.close()


def test_quota_failure_tries_other_key_and_refunds_only_rejected_tokens(tmp_path, monkeypatch):
    import json
    from pathlib import Path

    from adalat_agent.config import load_configs
    from adalat_agent.data.io import write_json
    from adalat_agent.models.budget import CostLedger
    from adalat_agent.models.client import ModelError
    from adalat_agent.retrieval.dev_evaluation import KeyPool
    from adalat_agent.schemas import Message, ModelResponse, TokenUsage

    monkeypatch.setenv("GROQ_API_KEY", "fixture-key-one")
    monkeypatch.setenv("GROQ_API_KEY2", "fixture-key-two")
    path = tmp_path / "usage.json"
    write_json(path, {"logical_calls": 0, "conservative_tokens_used": 0})
    model = load_configs(Path(__file__).resolve().parents[1] / "configs").models.large
    pool = KeyPool(
        tmp_path,
        model,
        CostLedger(5),
        allowance={"path": path, "max_calls": 3, "max_tokens": 20000},
    )

    def limited(*args, **kwargs):
        raise ModelError("fixture quota", transport_events=[{"http_status": 429}])

    response = ModelResponse(
        message=Message(role="assistant", content="fixture"),
        usage=TokenUsage(input_tokens=41, output_tokens=1),
        model_id=model.model_id,
        revision=None,
        latency_seconds=0,
        original_latency_seconds=0,
        nominal_cost_usd=0,
        charged_cost_usd=0,
    )
    monkeypatch.setattr(pool.clients[0], "complete", limited)
    monkeypatch.setattr(pool.clients[1], "complete", lambda *args, **kwargs: response)
    try:
        result = pool.complete([Message(role="user", content="fixture")], [], max_output_tokens=10)
        assert result.message.content == "fixture"
        usage = json.loads(path.read_text())
        assert usage["logical_calls"] == 2
        assert usage["conservative_tokens_used"] == 42
        assert result.transport_events[0]["http_status"] == 429
    finally:
        pool.close()
