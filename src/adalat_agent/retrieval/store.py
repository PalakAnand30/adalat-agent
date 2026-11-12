"""Checksummed index generations; no pickle or model calls are needed to read metadata."""

import json
from datetime import UTC, datetime
from pathlib import Path

import faiss
import numpy as np

from adalat_agent.config import DataConfig, RetrievalConfig
from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.data.schemas import Document
from adalat_agent.data.validate import read_jsonl, verify_corpus
from adalat_agent.retrieval.core import (
    TOKENIZER_VERSION,
    BM25Retriever,
    DenseRetriever,
    HybridRetriever,
    tokenize,
)
from adalat_agent.retrieval.embeddings import SentenceEncoder, token_windows
from adalat_agent.retrieval.provenance import content_hash, runtime_provenance
from adalat_agent.retrieval.schemas import DenseWindow, RetrievalRecord

INDEX_VERSION = "paragraph-hybrid-v1"


def index_settings(config: RetrievalConfig) -> dict:
    return {
        "bm25": config.bm25.model_dump(),
        "dense": config.dense.model_dump(),
        "tokenizer_version": TOKENIZER_VERSION,
        "index_version": INDEX_VERSION,
    }


def corpus_records(root: Path, config: DataConfig) -> list[RetrievalRecord]:
    verify_corpus(root, config)
    documents = [
        Document.model_validate(row)
        for row in read_jsonl(root / config.paths.processed / "documents.jsonl")
    ]
    records = [
        RetrievalRecord(
            doc_id=document.metadata.doc_id,
            para_id=paragraph.para_id,
            case_name=document.metadata.case_name,
            year=document.metadata.year,
            area=document.metadata.area,
            text=paragraph.text,
        )
        for document in documents
        for paragraph in document.paragraphs
    ]
    return sorted(records, key=lambda record: record.para_id)


def create_generation(
    records: list[RetrievalRecord],
    encoder,
    config: RetrievalConfig,
    directory: Path,
    inputs: dict,
    provenance: dict,
) -> dict:
    """Persist a complete generation, then write its manifest as the completion marker."""
    if not records or len({record.para_id for record in records}) != len(records):
        raise ValueError("An index needs nonempty records with unique paragraph IDs")
    directory.mkdir(parents=True, exist_ok=True)
    if (directory / "manifest.json").exists():
        raise ValueError("An immutable index generation already exists")
    windows = []
    for index, record in enumerate(records):
        windows.extend(
            token_windows(
                record.text,
                record.para_id,
                index,
                encoder.tokenizer,
                config.dense.max_sequence_tokens,
                config.dense.window_overlap_tokens,
            )
        )
    print(f"Embedding {len(windows)} windows from {len(records)} paragraphs", flush=True)
    vectors = encoder.encode(
        [
            records[window.record_index].text[window.start_char : window.end_char]
            for window in windows
        ],
        progress=True,
    )
    vectors = np.ascontiguousarray(vectors, dtype=np.float32)
    if vectors.shape != (len(windows), encoder.dimension) or not np.isfinite(vectors).all():
        raise ValueError("Embedding output dimensions or values are invalid")
    if not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4):
        raise ValueError("Dense embeddings must have unit length for cosine similarity")
    faiss.omp_set_num_threads(1)
    index = faiss.IndexFlatIP(encoder.dimension)
    index.add(vectors)
    faiss.write_index(index, str(directory / "dense.faiss"))
    write_jsonl(directory / "records.jsonl", [record.model_dump() for record in records])
    write_jsonl(directory / "windows.jsonl", [window.model_dump() for window in windows])
    write_jsonl(
        directory / "bm25_tokens.jsonl",
        [{"para_id": record.para_id, "tokens": tokenize(record.text)} for record in records],
    )
    manifest = {
        "index_version": INDEX_VERSION,
        "created_at": datetime.now(UTC).isoformat(),
        "settings": index_settings(config),
        "inputs": inputs,
        "runtime": provenance,
        "encoder": encoder.provenance,
        "paragraphs": len(records),
        "windows": len(windows),
        "dimension": encoder.dimension,
        "embedding_input_tokens": sum(window.token_count for window in windows),
        "artifacts": {
            name: sha256_file(directory / name)
            for name in (
                "dense.faiss",
                "records.jsonl",
                "windows.jsonl",
                "bm25_tokens.jsonl",
            )
        },
    }
    write_json(directory / "manifest.json", manifest)
    return manifest


def verify_generation(directory: Path, config: RetrievalConfig, inputs: dict | None = None) -> dict:
    manifest = json.loads((directory / "manifest.json").read_text())
    if manifest["settings"] != index_settings(config):
        raise ValueError("Retrieval settings differ from the saved index; build a new generation")
    if inputs is not None and manifest["inputs"] != inputs:
        raise ValueError("Saved index does not match the current corpus")
    for name, expected in manifest["artifacts"].items():
        path = (directory / name).resolve()
        if not path.is_relative_to(directory.resolve()) or sha256_file(path) != expected:
            raise ValueError(f"Retrieval index checksum mismatch: {name}")
    return manifest


def load_generation(directory: Path, config: RetrievalConfig, encoder, inputs: dict | None = None):
    manifest = verify_generation(directory, config, inputs)
    if encoder.provenance != manifest["encoder"]:
        raise ValueError("Embedding model assets or runtime settings differ from the saved index")
    records = [
        RetrievalRecord.model_validate(row) for row in read_jsonl(directory / "records.jsonl")
    ]
    windows = [DenseWindow.model_validate(row) for row in read_jsonl(directory / "windows.jsonl")]
    lexical = read_jsonl(directory / "bm25_tokens.jsonl")
    if [row["para_id"] for row in lexical] != [record.para_id for record in records]:
        raise ValueError("BM25 token rows do not align with paragraph records")
    if len(records) != manifest["paragraphs"] or len(windows) != manifest["windows"]:
        raise ValueError("Retrieval index counts disagree with manifest")
    faiss.omp_set_num_threads(1)
    index = faiss.read_index(str(directory / "dense.faiss"))
    bm25 = BM25Retriever(records, [row["tokens"] for row in lexical], config.bm25)
    dense = DenseRetriever(records, windows, index, encoder, config)
    return HybridRetriever(records, bm25, dense, config)


def corpus_inputs(root: Path, config: DataConfig) -> dict:
    paths = [
        root / config.paths.processed / "documents.jsonl",
        root / config.paths.processed / "paragraphs.jsonl",
    ]
    manifest = json.loads((root / "results/corpus_manifest.json").read_text())
    for path in paths:
        relative = str(path.relative_to(root))
        if sha256_file(path) != manifest["artifacts"][relative]["sha256"]:
            raise ValueError(f"Corpus changed since its recorded build: {relative}")
    return {str(path.relative_to(root)): sha256_file(path) for path in paths}


def build_indexes(root: Path, data: DataConfig, config: RetrievalConfig) -> dict:
    root = root.resolve()
    provenance = runtime_provenance(root)
    inputs = corpus_inputs(root, data)
    encoder = SentenceEncoder(root, config.dense, offline=True)
    fingerprint = content_hash(
        {
            "inputs": inputs,
            "settings": index_settings(config),
            "code": provenance["code_sha256"],
            "dependencies": provenance["dependencies"],
            "encoder": encoder.provenance,
        }
    )
    directory = root / config.index_dir / fingerprint
    if (directory / "manifest.json").exists():
        manifest = verify_generation(directory, config, inputs)
        print(f"Verified existing index generation: {fingerprint}", flush=True)
    else:
        manifest = create_generation(
            corpus_records(root, data), encoder, config, directory, inputs, provenance
        )
    pointer = {
        "generation": fingerprint,
        "manifest_sha256": sha256_file(directory / "manifest.json"),
    }
    write_json(root / config.index_dir / "current.json", pointer)
    write_json(root / "results/retrieval_index.json", {"generation": fingerprint, **manifest})
    return manifest


def load_current(root: Path, data: DataConfig, config: RetrievalConfig):
    pointer = json.loads((root / config.index_dir / "current.json").read_text())
    generation = pointer["generation"]
    if len(generation) != 64 or any(
        character not in "0123456789abcdef" for character in generation
    ):
        raise ValueError("Invalid retrieval generation ID")
    directory = root / config.index_dir / generation
    if sha256_file(directory / "manifest.json") != pointer["manifest_sha256"]:
        raise ValueError("Index completion manifest changed")
    encoder = SentenceEncoder(root, config.dense, offline=True)
    return load_generation(directory, config, encoder, corpus_inputs(root, data)), pointer
