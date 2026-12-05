"""Local dev retrieval comparisons; original settings/indexes are read-only."""

import json
from collections import defaultdict
from time import perf_counter

import numpy as np
import yaml

from adalat_agent.config import DenseConfig, load_configs
from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.eval.ledger import read_jsonl
from adalat_agent.eval.metrics import interval
from adalat_agent.reporting.documentation_audit import protect_baseline
from adalat_agent.retrieval.core import RankedParagraph, snippet
from adalat_agent.retrieval.embeddings import EmbeddingClient
from adalat_agent.retrieval.investigation import DIRECTORY
from adalat_agent.retrieval.provenance import content_hash, runtime_provenance
from adalat_agent.retrieval.schemas import SearchHit
from adalat_agent.retrieval.store import (
    corpus_inputs,
    corpus_records,
    create_generation,
    load_current,
    load_generation,
)


def settings(root):
    return yaml.safe_load((root / "configs/v1_1/retrieval_study.yaml").read_text())


def protect_index(root):
    protect_baseline(root)
    baseline = json.loads((root / DIRECTORY / "baseline_index.json").read_text())
    for path, digest in baseline["sha256"].items():
        if sha256_file(root / path) != digest:
            raise ValueError("Original retrieval index changed")


def bge_config(root):
    config = load_configs(root / "configs")
    s = settings(root)["stronger_encoder"]
    dense = config.retrieval.dense.model_copy(
        update={k: v for k, v in s.items() if k in DenseConfig.model_fields}
    )
    retrieval = config.retrieval.model_copy(
        update={"dense": dense, "index_dir": settings(root)["index_root"]}
    )
    return config, retrieval, s["query_prefix"]


def build_bge(root):
    protect_index(root)
    config, retrieval, prefix = bge_config(root)
    encoder = EmbeddingClient(root, retrieval.dense)
    start = perf_counter()
    try:
        provenance = runtime_provenance(root)
        inputs = corpus_inputs(root, config.data)
        fingerprint = content_hash(
            {
                "retrieval": retrieval.model_dump(),
                "query_prefix": prefix,
                "corpus": inputs,
                "encoder": encoder.provenance,
            }
        )
        directory = root / retrieval.index_dir / fingerprint
        if (directory / "manifest.json").exists():
            manifest = json.loads((directory / "manifest.json").read_text())
        else:
            manifest = create_generation(
                corpus_records(root, config.data), encoder, retrieval, directory, inputs, provenance
            )
        result = {
            "directory": str(directory.relative_to(root)),
            "manifest_sha256": sha256_file(directory / "manifest.json"),
            "config": retrieval.model_dump(),
            "query_prefix": prefix,
            "elapsed_seconds": perf_counter() - start,
            "windows": manifest["windows"],
            "model_id": retrieval.dense.model_id,
            "revision": retrieval.dense.revision,
        }
        write_json(root / DIRECTORY / "bge_index.json", result)
    finally:
        encoder.close()
    protect_index(root)
    return result


class QueryPrefix:
    def __init__(self, encoder, prefix):
        self.encoder, self.prefix = encoder, prefix
        self.dimension, self.tokenizer = encoder.dimension, encoder.tokenizer

    def encode(self, texts, **kwargs):
        return self.encoder.encode([self.prefix + t for t in texts], **kwargs)


def load_bge(root):
    config, retrieval, prefix = bge_config(root)
    pointer = json.loads((root / DIRECTORY / "bge_index.json").read_text())
    directory = root / pointer["directory"]
    if sha256_file(directory / "manifest.json") != pointer["manifest_sha256"]:
        raise ValueError("BGE index manifest changed")
    encoder = EmbeddingClient(root, retrieval.dense)
    engine = load_generation(directory, retrieval, encoder, corpus_inputs(root, config.data))
    # Prefix consumes query tokens. Passage windows retain the full model budget.
    reserve = len(encoder.tokenizer(prefix)["input_ids"])
    engine.dense.config = retrieval.model_copy(
        update={
            "dense": retrieval.dense.model_copy(
                update={"max_sequence_tokens": retrieval.dense.max_sequence_tokens - reserve}
            )
        }
    )
    engine.dense.encoder = QueryPrefix(encoder, prefix)
    return engine, encoder


def audit_bge(root):
    """Verify stored passage coverage mechanically, without loading a language model."""
    import faiss

    from adalat_agent.retrieval.embeddings import OffsetTokenizer, fetch_model

    protect_index(root)
    _, retrieval, prefix = bge_config(root)
    pointer = json.loads((root / DIRECTORY / "bge_index.json").read_text())
    directory = root / pointer["directory"]
    tokenizer = OffsetTokenizer(fetch_model(root, retrieval.dense, offline=True) / "tokenizer.json")
    records, windows = (
        read_jsonl(directory / "records.jsonl"),
        read_jsonl(directory / "windows.jsonl"),
    )
    grouped = defaultdict(list)
    for window in windows:
        grouped[window["record_index"]].append(window)
    gaps = 0
    for index, record in enumerate(records):
        end = 0
        for w in sorted(grouped[index], key=lambda w: w["start_char"]):
            gaps += bool(record["text"][end : w["start_char"]].strip())
            end = max(end, w["end_char"])
        gaps += bool(record["text"][end:].strip())
    index = faiss.read_index(str(directory / "dense.faiss"))
    norms = np.linalg.norm(index.reconstruct_n(0, index.ntotal), axis=1)
    result = {
        "model_id": retrieval.dense.model_id,
        "revision": retrieval.dense.revision,
        "model_max_sequence_tokens": retrieval.dense.max_sequence_tokens,
        "query_prefix": prefix,
        "passage_prefix": "",
        "query_prefix_tokens_reserved": len(tokenizer(prefix)["input_ids"]),
        "paragraphs": len(records),
        "windows": len(windows),
        "stored_windows_over_limit": sum(w["token_count"] > 512 for w in windows),
        "uncovered_non_whitespace_spans": gaps,
        "unit_norm_vectors": bool(np.allclose(norms, 1, atol=1e-5)),
        "inner_product": bool(index.metric_type == faiss.METRIC_INNER_PRODUCT),
        "manifest_sha256": sha256_file(directory / "manifest.json"),
    }
    write_json(root / DIRECTORY / "bge_dense_audit.json", result)
    return result


def weighted_fusion(lists, records, weights, constant=60, k=50):
    scores = defaultdict(float)
    excerpts = {}
    for ranks, weight in zip(lists, weights, strict=True):
        for rank, item in enumerate(ranks, 1):
            scores[item.record_index] += weight / (constant + rank)
            excerpts[item.record_index] = item
    indices = sorted(scores, key=lambda i: (-scores[i], records[i].para_id))[:k]
    return [
        RankedParagraph(i, scores[i], excerpts[i].start_char, excerpts[i].end_char) for i in indices
    ]


class RetrieverChoice:
    """Use the selected ranking consistently for baseline and agent searches."""

    def __init__(self, engine, name):
        self.engine, self.name = engine, name
        allowed = {
            "bm25",
            "dense_minilm_v1_0",
            "dense_bge_base_v1_5",
            "hybrid_minilm_balanced",
            "hybrid_minilm_bm25_weighted",
            "hybrid_bge_balanced",
            "hybrid_bge_bm25_weighted",
        }
        if name not in allowed:
            raise ValueError("Unknown retrieval candidate")

    def search(self, query, mode="hybrid"):
        mask = self.engine.eligible(query)
        count = max(query.k, 50)
        if self.name == "bm25":
            ranks = self.engine.bm25.ranks(query.query, mask, count)
            kind = "bm25"
        elif self.name.startswith("dense_"):
            ranks = self.engine.dense.ranks(query.query, mask, count)
            kind = "dense"
        else:
            lexical = self.engine.bm25.ranks(query.query, mask, count)
            dense = self.engine.dense.ranks(query.query, mask, count)
            weights = [2, 1] if self.name.endswith("bm25_weighted") else [1, 1]
            ranks = weighted_fusion([lexical, dense], self.engine.records, weights, k=count)
            kind = "hybrid"
        return [
            SearchHit(
                **self.engine.records[r.record_index].model_dump(),
                score=r.score,
                retriever=kind,
                snippet=snippet(self.engine.records[r.record_index].text, r.start_char, r.end_char),
            )
            for r in ranks[: query.k]
        ]


def select_top_two(comparison):
    """Selection never reads synthetic or lexical diagnostic scores."""
    dev = comparison["cohorts"]["dev"]
    return sorted(
        dev,
        key=lambda name: (
            -dev[name]["metrics"]["recall_at_8"]["estimate"],
            -dev[name]["metrics"]["mrr_at_10"]["estimate"],
            name,
        ),
    )[:2]


def query_metrics(ranked, gold):
    if not gold:
        return None
    g = set(gold)
    result = {f"recall_at_{k}": len(g & set(ranked[:k])) / len(g) for k in (1, 5, 8, 10)}
    result["mrr_at_10"] = next((1 / i for i, p in enumerate(ranked[:10], 1) if p in g), 0)
    result["mrr_at_50"] = next((1 / i for i, p in enumerate(ranked[:50], 1) if p in g), 0)
    return result


def summarize(rows):
    cohorts = sorted({r["cohort"] for r in rows})
    systems = sorted({r["configuration"] for r in rows})
    result = {}
    for cohort in cohorts:
        result[cohort] = {}
        for system in systems:
            sample = [r for r in rows if r["cohort"] == cohort and r["configuration"] == system]
            scored = [r for r in sample if r["metrics"] is not None]
            result[cohort][system] = {
                "queries": len(sample),
                "answerable_queries": len(scored),
                "unanswerable_excluded": len(sample) - len(scored),
                "metrics": {
                    metric: interval([r["metrics"][metric] for r in scored])
                    for metric in (
                        "recall_at_1",
                        "recall_at_5",
                        "recall_at_8",
                        "recall_at_10",
                        "mrr_at_10",
                        "mrr_at_50",
                    )
                },
                "latency_seconds": interval([r["latency_seconds"] for r in sample]),
            }
    return result


def compare(root, *, stronger=False):
    protect_index(root)
    config = load_configs(root / "configs")
    if stronger:
        status = json.loads((root / DIRECTORY / "screened_status.json").read_text())
        if not status["status"].startswith("complete"):
            raise ValueError(
                "Finish the frozen synthetic retrieval-dev set before final comparison"
            )
        queries = read_jsonl(root / DIRECTORY / "queries.jsonl")
    else:
        queries = read_jsonl(root / DIRECTORY / "real_dev.jsonl")
    # The old lexical diagnostic is reported separately and never used for selection.
    queries += [
        {
            "id": r["id"],
            "cohort": "lexical_lookup",
            "question": r["query"],
            "gold_support": [r["gold_para_id"]],
            "answerable": True,
        }
        for r in read_jsonl(root / "results/retrieval_sanity/queries.jsonl")
    ]
    if any(
        r.get("split") == "test" or r["cohort"] not in ("dev", "synthetic", "lexical_lookup")
        for r in queries
    ):
        raise ValueError("No test questions may enter retrieval investigation")
    engine, _ = load_current(root, config.data, config.retrieval)
    extra, extra_encoder = load_bge(root) if stronger else (None, None)
    rows = []
    try:
        for number, q in enumerate(queries, 1):
            mask = np.ones(len(engine.records), dtype=bool)
            start = perf_counter()
            lexical = engine.bm25.ranks(q["question"], mask, 50)
            lex_time = perf_counter() - start
            start = perf_counter()
            dense = engine.dense.ranks(q["question"], mask, 50)
            dense_time = perf_counter() - start
            configs = {"bm25": (lexical, lex_time), "dense_minilm_v1_0": (dense, dense_time)}
            for name, weights in (("balanced", [1, 1]), ("bm25_weighted", [2, 1])):
                start = perf_counter()
                fused = weighted_fusion([lexical, dense], engine.records, weights)
                configs["hybrid_minilm_" + name] = (
                    fused,
                    lex_time + dense_time + perf_counter() - start,
                )
            if extra is not None:
                start = perf_counter()
                bge = extra.dense.ranks(q["question"], mask, 50)
                elapsed = perf_counter() - start
                configs["dense_bge_base_v1_5"] = (bge, elapsed)
                for name, weights in (("balanced", [1, 1]), ("bm25_weighted", [2, 1])):
                    start = perf_counter()
                    fused = weighted_fusion([lexical, bge], engine.records, weights)
                    configs["hybrid_bge_" + name] = (
                        fused,
                        lex_time + elapsed + perf_counter() - start,
                    )
            for name, (ranked, elapsed) in configs.items():
                identifiers = [engine.records[r.record_index].para_id for r in ranked]
                rows.append(
                    {
                        "id": q["id"],
                        "cohort": q["cohort"],
                        "configuration": name,
                        "para_ids": identifiers,
                        "latency_seconds": elapsed,
                        "metrics": query_metrics(identifiers, q["gold_support"]),
                    }
                )
            print(f"Local retrieval compared {number}/{len(queries)}", flush=True)
    finally:
        engine.dense.encoder.close()
        if extra_encoder is not None:
            extra_encoder.close()
    filename = "retrieval_comparison" if stronger else "baseline_dev_comparison"
    write_jsonl(root / DIRECTORY / (filename + ".jsonl"), rows)
    result = {
        "status": "complete",
        "cohorts": summarize(rows),
        "mrr_definition": "Reciprocal rank at common depths 10 and 50, zero beyond depth",
        "primary_selection_cohort": "dev",
        "lexical_cohort_used_for_selection": False,
        "new_api_calls": 0,
    }
    write_json(root / DIRECTORY / (filename + ".json"), result)
    protect_index(root)
    return result
