"""Real BM25/FAISS indexes with tiny synthetic vectors verify ranking behavior."""

import numpy as np
import pytest
from pydantic import ValidationError
from retrieval_fixtures import TinyEncoder, TinyTokenizer, tiny_config, tiny_records

from adalat_agent.retrieval.core import RankedParagraph, reciprocal_rank_fusion
from adalat_agent.retrieval.embeddings import token_windows
from adalat_agent.retrieval.schemas import SearchQuery
from adalat_agent.retrieval.store import create_generation, load_generation


@pytest.fixture
def saved_index(tmp_path):
    records, encoder, config = tiny_records(), TinyEncoder(), tiny_config()
    create_generation(records, encoder, config, tmp_path, {"source": "synthetic"}, {"test": True})
    engine = load_generation(tmp_path, config, encoder, {"source": "synthetic"})
    return engine, encoder, tmp_path


def test_windows_cover_the_tail_and_stay_within_special_token_budget():
    text = " ".join(f"word{number}" for number in range(31))
    windows = token_windows(text, "synthetic#p1", 0, TinyTokenizer(), 8, 2)
    assert len(windows) > 1
    assert all(window.token_count <= 8 for window in windows)
    assert windows[-1].end_char == len(text)
    covered = {index for window in windows for index in range(window.start_char, window.end_char)}
    assert all(index in covered for index, char in enumerate(text) if not char.isspace())


def test_wordpiece_boundary_retokenization_cannot_exceed_the_budget():
    class ExpandingTokenizer(TinyTokenizer):
        def __call__(self, text, **kwargs):
            step = 2 if text.startswith("a") else 1
            offsets = [(index, min(index + step, len(text))) for index in range(0, len(text), step)]
            return {"input_ids": list(range(len(offsets))), "offset_mapping": offsets}

    text = "abcdefghijklmnopqrst"
    tokenizer = ExpandingTokenizer()
    windows = token_windows(text, "synthetic#p1", 0, tokenizer, 6, 1)
    assert all(
        len(tokenizer(text[w.start_char : w.end_char])["input_ids"]) + 2 <= 6 for w in windows
    )
    assert set(range(len(text))) == {i for w in windows for i in range(w.start_char, w.end_char)}


@pytest.mark.parametrize("mode", ["bm25", "dense", "hybrid"])
def test_expected_paragraph_is_retrieved_after_persistence(saved_index, mode):
    engine, _, _ = saved_index
    hits = engine.search(SearchQuery(query="motor accident compensation", k=1), mode)
    assert hits[0].para_id == "b#p1"
    assert np.isfinite(hits[0].score)


def test_dense_search_finds_evidence_past_the_first_window(saved_index):
    engine, _, _ = saved_index
    hits = engine.search(SearchQuery(query="bail detention liberty", k=1), "dense")
    assert hits[0].para_id == "a#p1"
    assert "bail" in hits[0].snippet
    assert hits[0].snippet.startswith("…")


def test_filters_search_the_eligible_corpus_before_top_k(saved_index):
    engine, _, _ = saved_index
    # The global best motor paragraph is outside the requested year. A global
    # top-k followed by filtering would incorrectly return no dense result.
    hits = engine.search(SearchQuery(query="motor compensation", year_to=2010, k=1), "dense")
    assert [hit.para_id for hit in hits] == ["c#p1"]
    hits = engine.search(SearchQuery(query="compensation", area="motor_accident_compensation", k=4))
    assert hits and all(hit.area == "motor_accident_compensation" for hit in hits)


def test_unknown_filter_returns_empty_without_embedding(saved_index):
    engine, encoder, _ = saved_index
    before = len(encoder.calls)
    assert engine.search(SearchQuery(query="bail", area="unknown")) == []
    assert len(encoder.calls) == before


def test_bm25_unknown_vocabulary_does_not_return_arbitrary_paragraphs(saved_index):
    engine, _, _ = saved_index
    assert engine.search(SearchQuery(query="zzzzunknownzzzz"), "bm25") == []


def test_dense_windows_do_not_duplicate_or_boost_a_paragraph(saved_index):
    engine, _, _ = saved_index
    hits = engine.search(SearchQuery(query="bail", k=100), "dense")
    assert len(hits) == len(engine.records)
    assert len({hit.para_id for hit in hits}) == len(hits)


def test_dense_score_ties_use_stable_paragraph_ids(saved_index):
    engine, _, _ = saved_index
    hits = engine.search(SearchQuery(query="generic ordinary words", k=4), "dense")
    assert [hit.para_id for hit in hits] == ["a#p1", "c#p1", "d#p1", "b#p1"]


def test_rrf_uses_ranks_and_rewards_agreement():
    records = tiny_records()
    ranks = reciprocal_rank_fusion(
        [
            [RankedParagraph(0, 1000), RankedParagraph(1, 1)],
            [RankedParagraph(2, 0.9), RankedParagraph(1, 0.1)],
        ],
        records,
        60,
        3,
    )
    assert ranks[0].record_index == 1
    assert ranks[0].score == pytest.approx(2 / 62)
    with pytest.raises(ValueError, match="unique paragraph"):
        reciprocal_rank_fusion([[RankedParagraph(0, 1), RankedParagraph(0, 1)]], records, 60, 3)


def test_corrupted_index_is_rejected_before_reading_faiss(saved_index):
    _, encoder, directory = saved_index
    (directory / "dense.faiss").write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum mismatch"):
        load_generation(directory, tiny_config(), encoder)


def test_changed_corpus_or_model_cannot_reuse_an_index(saved_index):
    _, encoder, directory = saved_index
    with pytest.raises(ValueError, match="current corpus"):
        load_generation(directory, tiny_config(), encoder, {"source": "different"})
    encoder.provenance = {"backend": "synthetic_test_encoder", "revision": "changed"}
    with pytest.raises(ValueError, match="model assets"):
        load_generation(directory, tiny_config(), encoder)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"query": "  "},
        {"query": "bail", "k": 0},
        {"query": "bail", "year_from": 2020, "year_to": 2010},
    ],
)
def test_invalid_search_request_is_rejected(kwargs):
    with pytest.raises(ValidationError):
        SearchQuery(**kwargs)
