"""Frozen paragraph-lookup diagnostics, separate from the human-reviewed test set.

Queries are exact short excerpts of sampled paragraphs. This checks retrieval
plumbing; it cannot establish performance on legal research questions.
"""

import hashlib
import json
import random
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from adalat_agent.config import BootstrapConfig, DataConfig, RetrievalConfig
from adalat_agent.data.io import json_text, sha256_file, write_json, write_jsonl
from adalat_agent.data.validate import read_jsonl
from adalat_agent.eval.bootstrap import bootstrap_mean
from adalat_agent.retrieval.core import reciprocal_rank_fusion
from adalat_agent.retrieval.provenance import runtime_provenance
from adalat_agent.retrieval.schemas import LookupQuery, RetrievalRecord, SearchQuery
from adalat_agent.retrieval.store import corpus_inputs, corpus_records, load_current

MODES = ("bm25", "dense", "hybrid")
DIRECTORY = Path("results/retrieval_sanity")
WORD = re.compile(r"[^\W_]+(?:['’\-][^\W_]+)*")


def generate_queries(records: list[RetrievalRecord], config: RetrievalConfig) -> list[LookupQuery]:
    rng = random.Random(config.sanity.seed)
    groups = defaultdict(list)
    for record in sorted(records, key=lambda row: row.para_id):
        if len(WORD.findall(record.text)) >= config.sanity.min_paragraph_words:
            groups[record.area].append(record)
    for area in sorted(groups):
        rng.shuffle(groups[area])
    positions = {area: 0 for area in groups}
    queries = []
    used_documents, used_text = set(), set()
    while len(queries) < config.sanity.queries:
        before = len(queries)
        for area in sorted(groups):
            while positions[area] < len(groups[area]):
                record = groups[area][positions[area]]
                positions[area] += 1
                if record.doc_id in used_documents:
                    continue
                words = list(WORD.finditer(record.text))
                start = rng.randrange(len(words) - config.sanity.query_words + 1)
                end = start + config.sanity.query_words
                text = record.text[words[start].start() : words[end - 1].end()]
                if text.casefold() in used_text or len(text) > 4000:
                    continue
                queries.append(
                    LookupQuery(
                        id=f"lookup-{len(queries) + 1:03d}",
                        query=text,
                        gold_para_id=record.para_id,
                        doc_id=record.doc_id,
                        area=record.area,
                        source_word_start=start,
                        source_word_end=end,
                    )
                )
                used_documents.add(record.doc_id)
                used_text.add(text.casefold())
                break
            if len(queries) == config.sanity.queries:
                break
        if len(queries) == before:
            raise ValueError("Not enough eligible distinct documents for the lookup diagnostic")
    return queries


def freeze_queries(root: Path, data: DataConfig, config: RetrievalConfig) -> dict:
    queries = generate_queries(corpus_records(root, data), config)
    rows = [query.model_dump() for query in queries]
    digest = hashlib.sha256("".join(json_text(row) + "\n" for row in rows).encode()).hexdigest()
    path = root / DIRECTORY / "queries.jsonl"
    manifest_path = root / DIRECTORY / "queries_manifest.json"
    inputs = corpus_inputs(root, data)
    if path.exists() or manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        if (
            sha256_file(path) != digest
            or manifest["sha256"] != digest
            or manifest["corpus"] != inputs
            or manifest["query_generation"] != config.sanity.model_dump()
        ):
            raise ValueError(
                "Frozen diagnostic queries or their inputs changed; create a separate version"
            )
        print(f"Verified frozen lookup queries: {digest}", flush=True)
        return manifest
    write_jsonl(path, rows)
    manifest = {
        "purpose": "paragraph_lookup_diagnostic_not_dev_or_test",
        "generator_version": "exact_excerpt_lookup-v1",
        "frozen_at": datetime.now(UTC).isoformat(),
        "sha256": digest,
        "queries": len(queries),
        "corpus": inputs,
        "query_generation": config.sanity.model_dump(),
        "attribution": "Derived excerpts: Indian Supreme Court Judgments, Dattam Labs, CC BY 4.0; "
        "source keys and access dates in results/source_objects.jsonl.",
    }
    write_json(manifest_path, manifest)
    print(f"Frozen {len(queries)} lookup queries: {digest}", flush=True)
    return manifest


def summarize_predictions(
    predictions: Path, queries_path: Path, cutoffs: list[int], bootstrap: BootstrapConfig
) -> dict:
    queries = [LookupQuery.model_validate(row) for row in read_jsonl(queries_path)]
    gold = {query.id: query.gold_para_id for query in queries}
    if len(gold) != len(queries) or not queries:
        raise ValueError("Diagnostic queries must have unique IDs and be nonempty")
    seen = {}
    for row in read_jsonl(predictions):
        key = (row["query_id"], row["retriever"])
        if key[0] not in gold or key[1] not in MODES or key in seen:
            raise ValueError("Unexpected or duplicate retrieval prediction")
        if len(row["para_ids"]) != len(set(row["para_ids"])):
            raise ValueError("Predictions contain duplicate paragraph ranks")
        seen[key] = row
    expected = {(query.id, mode) for query in queries for mode in MODES}
    if set(seen) != expected:
        raise ValueError("Incomplete retrieval predictions; do not report partial runs")
    return {
        mode: {
            str(k): bootstrap_mean(
                [
                    int(gold[query.id] in seen[(query.id, mode)]["para_ids"][:k])
                    for query in queries
                ],
                resamples=bootstrap.resamples,
                confidence=bootstrap.confidence_level,
                seed=bootstrap.seed,
            )
            for k in cutoffs
        }
        for mode in MODES
    }


def run_sanity(
    root: Path, data: DataConfig, config: RetrievalConfig, bootstrap: BootstrapConfig
) -> dict:
    frozen_path = root / DIRECTORY / "queries_manifest.json"
    queries_path = root / DIRECTORY / "queries.jsonl"
    frozen = json.loads(frozen_path.read_text())
    if (
        frozen["corpus"] != corpus_inputs(root, data)
        or frozen["query_generation"] != config.sanity.model_dump()
    ):
        raise ValueError("Diagnostic inputs/configuration differ from their freeze")
    if sha256_file(queries_path) != frozen["sha256"]:
        raise ValueError("Frozen lookup query hash mismatch")
    queries = [LookupQuery.model_validate(row) for row in read_jsonl(queries_path)]
    runtime = runtime_provenance(root)
    engine, pointer = load_current(root, data, config)
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = root / DIRECTORY / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    predictions = run_dir / "predictions.jsonl"
    manifest_path = run_dir / "manifest.json"
    manifest = {
        "run_id": run_id,
        "status": "running",
        "purpose": frozen["purpose"],
        "started_at": datetime.now(UTC).isoformat(),
        "runtime": runtime,
        "queries_sha256": frozen["sha256"],
        "query_count": len(queries),
        "index": pointer,
        "corpus": frozen["corpus"],
        "retrieval_config": config.model_dump(),
        "bootstrap": bootstrap.model_dump(),
        "prompt_version": "not_applicable_retrieval_only",
        "generative_api_calls": 0,
        "latency_protocol": "Per-query BM25, dense, then RRF measured once; hybrid is their sum. "
        "Model load excluded. Dense query cache starts empty.",
    }
    write_json(manifest_path, manifest)
    print(
        f"Retrieval diagnostic: {len(queries)} frozen queries; {len(MODES)} retrievers; "
        "local embeddings; no generative API calls",
        flush=True,
    )
    with predictions.open("a", encoding="utf-8") as handle:
        for query in queries:
            if sha256_file(queries_path) != frozen["sha256"]:
                raise ValueError("Frozen lookup queries changed during the run")
            request = SearchQuery(query=query.query, k=max(config.sanity.recall_at))
            eligible = engine.eligible(request)
            start = perf_counter()
            lexical = engine.bm25.ranks(query.query, eligible, config.fusion.candidate_k)
            lexical_time = perf_counter() - start
            start = perf_counter()
            dense = engine.dense.ranks(query.query, eligible, config.fusion.candidate_k)
            dense_time = perf_counter() - start
            start = perf_counter()
            hybrid = reciprocal_rank_fusion(
                [lexical, dense],
                engine.records,
                config.fusion.rank_constant,
                config.fusion.candidate_k,
            )
            fusion_time = perf_counter() - start
            times = (lexical_time, dense_time, lexical_time + dense_time + fusion_time)
            for mode, ranks, elapsed in zip(MODES, (lexical, dense, hybrid), times, strict=True):
                handle.write(
                    json_text(
                        {
                            "query_id": query.id,
                            "retriever": mode,
                            "latency_seconds": elapsed,
                            "para_ids": [
                                engine.records[item.record_index].para_id for item in ranks
                            ],
                            "scores": [item.score for item in ranks],
                        }
                    )
                    + "\n"
                )
            handle.flush()
            print(f"Retrieved {query.id}", flush=True)
    metrics = summarize_predictions(predictions, queries_path, config.sanity.recall_at, bootstrap)
    manifest.update(
        status="complete",
        completed_at=datetime.now(UTC).isoformat(),
        predictions_sha256=sha256_file(predictions),
        predictions=len(queries) * len(MODES),
    )
    write_json(manifest_path, manifest)
    summary = {
        "run_id": run_id,
        "purpose": frozen["purpose"],
        "metrics": metrics,
        "cutoffs": config.sanity.recall_at,
        "bootstrap": bootstrap.model_dump(),
        "predictions_path": str(predictions.relative_to(root)),
        "predictions_sha256": manifest["predictions_sha256"],
        "queries_path": str(queries_path.relative_to(root)),
        "queries_sha256": frozen["sha256"],
        "run_manifest_path": str(manifest_path.relative_to(root)),
        "index_generation": pointer["generation"],
    }
    write_json(root / DIRECTORY / "metrics.json", summary)
    return summary
