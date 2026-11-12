"""Paragraph-level BM25, exact dense search, and reciprocal rank fusion."""

import re
import unicodedata
from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from typing import Literal

import faiss
import numpy as np
from rank_bm25 import BM25Okapi

from adalat_agent.config import BM25Config, RetrievalConfig
from adalat_agent.retrieval.embeddings import token_windows
from adalat_agent.retrieval.schemas import DenseWindow, RetrievalRecord, SearchHit, SearchQuery

TOKENIZER_VERSION = "nfkc-casefold-word-v1"


def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold())


@dataclass(frozen=True)
class RankedParagraph:
    record_index: int
    score: float
    start_char: int = 0
    end_char: int | None = None


def ranked_indices(
    scores: np.ndarray, records: list[RetrievalRecord], eligible: np.ndarray, k: int
):
    """Resolve every score tie by stable paragraph ID, independent of FAISS ordering."""
    indices = np.flatnonzero(eligible & np.isfinite(scores))
    return sorted(indices, key=lambda index: (-float(scores[index]), records[index].para_id))[:k]


class BM25Retriever:
    def __init__(self, records: list[RetrievalRecord], tokens: list[list[str]], config: BM25Config):
        if not records or len(tokens) != len(records) or not any(tokens):
            raise ValueError("BM25 requires aligned nonempty records and tokenized text")
        self.records = records
        self.index = BM25Okapi(tokens, k1=config.k1, b=config.b, epsilon=config.epsilon)

    def ranks(self, query: str, eligible: np.ndarray, k: int) -> list[RankedParagraph]:
        words = tokenize(query)
        if not words:
            return []
        scores = self.index.get_scores(words)
        # Do not return arbitrary zero-score paragraphs for out-of-vocabulary
        # queries. Matching common terms can legitimately have nonpositive IDF.
        overlaps = np.array(
            [any(word in counts for word in words) for counts in self.index.doc_freqs]
        )
        return [
            RankedParagraph(int(index), float(scores[index]))
            for index in ranked_indices(scores, self.records, eligible & overlaps, k)
        ]


class DenseRetriever:
    def __init__(
        self,
        records: list[RetrievalRecord],
        windows: list[DenseWindow],
        index,
        encoder,
        config: RetrievalConfig,
    ):
        if len(windows) != index.ntotal or not windows:
            raise ValueError("Dense index and window metadata are misaligned")
        if index.d != encoder.dimension or index.metric_type != faiss.METRIC_INNER_PRODUCT:
            raise ValueError("Dense index dimension or similarity metric is incorrect")
        self.records, self.windows, self.index = records, windows, index
        self.encoder, self.config = encoder, config
        self._query_cache: OrderedDict[str, np.ndarray] = OrderedDict()
        self.record_indices = np.array([window.record_index for window in windows])
        for window in windows:
            if (
                window.record_index >= len(records)
                or records[window.record_index].para_id != window.para_id
            ):
                raise ValueError("Dense window refers to an absent or different paragraph")
            if window.end_char > len(records[window.record_index].text):
                raise ValueError("Dense window extends beyond its paragraph")

    def _query_vectors(self, query: str) -> np.ndarray:
        if query in self._query_cache:
            self._query_cache.move_to_end(query)
            return self._query_cache[query]
        dense = self.config.dense
        windows = token_windows(
            query,
            "query",
            0,
            self.encoder.tokenizer,
            dense.max_sequence_tokens,
            dense.window_overlap_tokens,
        )
        vectors = self.encoder.encode(
            [query[window.start_char : window.end_char] for window in windows]
        )
        self._query_cache[query] = vectors
        if len(self._query_cache) > 128:
            self._query_cache.popitem(last=False)
        return vectors

    def ranks(self, query: str, eligible: np.ndarray, k: int) -> list[RankedParagraph]:
        if not eligible.any():
            return []
        vectors = self._query_vectors(query)
        # Exact search over all windows lets us apply filters BEFORE paragraph
        # ranking. Filtering a global top-k list would miss eligible paragraphs.
        scores, window_ids = self.index.search(vectors, self.index.ntotal)
        window_scores = np.full(self.index.ntotal, -np.inf, dtype=np.float32)
        for row_scores, row_ids in zip(scores, window_ids, strict=True):
            np.maximum.at(window_scores, row_ids, row_scores)
        paragraph_scores = np.full(len(self.records), -np.inf, dtype=np.float32)
        np.maximum.at(paragraph_scores, self.record_indices, window_scores)
        ranks = []
        for index in ranked_indices(paragraph_scores, self.records, eligible, k):
            candidates = np.flatnonzero(self.record_indices == index)
            best = int(candidates[np.argmax(window_scores[candidates])])
            window = self.windows[best]
            ranks.append(
                RankedParagraph(
                    int(index), float(paragraph_scores[index]), window.start_char, window.end_char
                )
            )
        return ranks


def reciprocal_rank_fusion(
    rank_lists: list[list[RankedParagraph]],
    records: list[RetrievalRecord],
    rank_constant: int,
    k: int,
) -> list[RankedParagraph]:
    if rank_constant <= 0 or k <= 0:
        raise ValueError("RRF rank constant and k must be positive")
    scores = defaultdict(float)
    excerpts = {}
    for ranks in rank_lists:
        seen = set()
        for rank, item in enumerate(ranks, start=1):
            if item.record_index in seen:
                raise ValueError("RRF expects unique paragraph ranks within each retriever")
            seen.add(item.record_index)
            scores[item.record_index] += 1 / (rank_constant + rank)
            excerpts[item.record_index] = item
    ordered = sorted(scores, key=lambda index: (-scores[index], records[index].para_id))[:k]
    return [
        RankedParagraph(index, scores[index], excerpts[index].start_char, excerpts[index].end_char)
        for index in ordered
    ]


def snippet(text: str, start: int = 0, end: int | None = None, limit: int = 600) -> str:
    end = min(len(text) if end is None else end, start + limit)
    return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")


class HybridRetriever:
    def __init__(
        self,
        records: list[RetrievalRecord],
        bm25: BM25Retriever,
        dense: DenseRetriever,
        config: RetrievalConfig,
    ):
        if len({record.para_id for record in records}) != len(records):
            raise ValueError("Retrieval records contain duplicate paragraph IDs")
        self.records, self.bm25, self.dense, self.config = records, bm25, dense, config

    def eligible(self, query: SearchQuery) -> np.ndarray:
        return np.array(
            [
                (query.area is None or record.area == query.area)
                and (query.year_from is None or record.year >= query.year_from)
                and (query.year_to is None or record.year <= query.year_to)
                for record in self.records
            ],
            dtype=bool,
        )

    def rank_all(
        self, query: SearchQuery, candidate_k: int | None = None
    ) -> dict[str, list[RankedParagraph]]:
        count = self.config.fusion.candidate_k if candidate_k is None else candidate_k
        mask = self.eligible(query)
        if not mask.any():
            return {"bm25": [], "dense": [], "hybrid": []}
        lexical = self.bm25.ranks(query.query, mask, count)
        dense = self.dense.ranks(query.query, mask, count)
        fused = reciprocal_rank_fusion(
            [lexical, dense], self.records, self.config.fusion.rank_constant, count
        )
        return {"bm25": lexical, "dense": dense, "hybrid": fused}

    def search(
        self, query: SearchQuery, mode: Literal["bm25", "dense", "hybrid"] = "hybrid"
    ) -> list[SearchHit]:
        mask = self.eligible(query)
        if not mask.any():
            return []
        if mode == "bm25":
            ranks = self.bm25.ranks(query.query, mask, query.k)
        elif mode == "dense":
            ranks = self.dense.ranks(query.query, mask, query.k)
        elif mode == "hybrid":
            # For larger requested k, deepen both candidate lists equally.
            ranks = self.rank_all(query, max(query.k, self.config.fusion.candidate_k))[mode][
                : query.k
            ]
        else:
            raise ValueError(f"Unknown retriever: {mode}")
        return [
            SearchHit(
                **self.records[item.record_index].model_dump(),
                score=item.score,
                retriever=mode,
                snippet=snippet(
                    self.records[item.record_index].text, item.start_char, item.end_char
                ),
            )
            for item in ranks
        ]
