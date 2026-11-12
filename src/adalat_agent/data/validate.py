"""Validate actual corpus artifacts, graph endpoints, spans, and source hashes."""

import json
from pathlib import Path

from adalat_agent.config import DataConfig
from adalat_agent.data.citations import resolved_links
from adalat_agent.data.download import Downloader
from adalat_agent.data.io import sha256_file
from adalat_agent.data.schemas import CitationLink, CitationMention, Document, Paragraph


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def validate_graph(
    documents: list[Document], mentions: list[CitationMention], links: list[CitationLink]
):
    ids = {document.metadata.doc_id for document in documents}
    if len(ids) != len(documents):
        raise ValueError("Duplicate document IDs")
    paragraphs = {
        paragraph.para_id: paragraph for document in documents for paragraph in document.paragraphs
    }
    if len(paragraphs) != sum(len(document.paragraphs) for document in documents):
        raise ValueError("Duplicate paragraph IDs")
    for mention in mentions:
        paragraph = paragraphs.get(mention.source_para_id)
        if paragraph is None or paragraph.doc_id != mention.source_doc_id:
            raise ValueError("Citation source paragraph is absent")
        if paragraph.text[mention.start : mention.end] != mention.raw_text:
            raise ValueError("Citation span does not match source paragraph")
        if mention.target_doc_id is not None and mention.target_doc_id not in ids:
            raise ValueError("Citation target is absent from corpus")
    if links != resolved_links(mentions):
        raise ValueError("Citation graph differs from resolved mentions")


def verify_corpus(root: Path, config: DataConfig, *, check_sources: bool = False) -> dict:
    root = root.resolve()
    manifest = json.loads((root / "results/corpus_manifest.json").read_text())
    for relative, expected in manifest["artifacts"].items():
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or sha256_file(path) != expected["sha256"]:
            raise ValueError(f"Corpus artifact checksum mismatch: {relative}")
        if len(read_jsonl(path)) != expected["rows"]:
            raise ValueError(f"Corpus artifact row-count mismatch: {relative}")
    if sha256_file(root / config.paths.stats) != manifest["stats_sha256"]:
        raise ValueError("Corpus statistics checksum mismatch")
    processed = root / config.paths.processed
    documents = [Document.model_validate(row) for row in read_jsonl(processed / "documents.jsonl")]
    if len({document.source_sha256 for document in documents}) != len(documents):
        raise ValueError("Corpus contains duplicate PDF bytes")
    paragraphs = [
        Paragraph.model_validate(row) for row in read_jsonl(processed / "paragraphs.jsonl")
    ]
    mentions = [
        CitationMention.model_validate(row)
        for row in read_jsonl(processed / "citation_mentions.jsonl")
    ]
    links = [
        CitationLink.model_validate(row) for row in read_jsonl(processed / "citation_links.jsonl")
    ]
    if paragraphs != [paragraph for document in documents for paragraph in document.paragraphs]:
        raise ValueError("Paragraph artifact differs from document paragraphs")
    validate_graph(documents, mentions, links)
    if check_sources:
        for record in read_jsonl(root / "results/source_objects.jsonl"):
            path = (root / record["local_path"]).resolve()
            if not path.is_relative_to(root) or sha256_file(path) != record["sha256"]:
                raise ValueError(f"Source checksum mismatch: {record['key']}")
    stats = json.loads((root / config.paths.stats).read_text())
    if (stats["documents"], stats["paragraphs"], stats["citation_links"]) != (
        len(documents),
        len(paragraphs),
        len(links),
    ):
        raise ValueError("Corpus counts disagree with artifacts")
    return stats


def restore_sources(root: Path, config: DataConfig) -> None:
    """Restore exactly the recorded objects and refuse changed upstream bytes."""
    rows = read_jsonl(root / "results/source_objects.jsonl")
    with Downloader(
        root,
        Path(config.paths.raw),
        Path(config.paths.download_manifest),
        config.source.bucket,
        config.source.region,
    ) as downloader:
        for number, record in enumerate(rows, start=1):
            downloader.fetch(record["key"], record["role"], expected_sha256=record["sha256"])
            if number % 20 == 0 or number == len(rows):
                print(f"Restored {number}/{len(rows)} source objects", flush=True)
