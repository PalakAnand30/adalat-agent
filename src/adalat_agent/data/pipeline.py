"""Build a deterministic, focused corpus and audit every source and exclusion."""

import hashlib
import json
import re
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import httpx

from adalat_agent.config import DataConfig
from adalat_agent.data.citations import CitationIndex, extract_mentions, resolved_links
from adalat_agent.data.download import Downloader
from adalat_agent.data.io import json_text, sha256_file, write_json, write_jsonl
from adalat_agent.data.metadata import balanced_order, keyword_matches, load_candidates
from adalat_agent.data.parse import ExtractionError, parse_document, processing_fingerprint
from adalat_agent.data.schemas import Document, JudgmentMetadata

PIPELINE_VERSION = "focused-corpus-v1"


def _git_state(root: Path) -> dict:
    def git(*args):
        result = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, check=True
        )
        return result.stdout.strip()

    return {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain"))}


def _process_candidate(
    metadata: JudgmentMetadata, downloader: Downloader, config: DataConfig, root: Path
) -> tuple[Document | None, list[str], dict | None]:
    stage = "download"
    try:
        path = downloader.fetch(metadata.source_key, "judgment_pdf")
        stage = "extraction"
        cache_path = root / config.paths.processed / "candidates" / f"{metadata.doc_id}.json"
        document = None
        if cache_path.exists():
            cached = json.loads(cache_path.read_text())
            document = Document.model_validate(cached["document"])
            if (
                document.processing_fingerprint != processing_fingerprint(config.processing)
                or document.source_sha256 != sha256_file(path)
                or document.metadata != metadata
            ):
                document = None
            else:
                pages = cached["cleaned_pages"]
        if document is None:
            document, pages = parse_document(metadata, path, config.processing)
            write_json(
                cache_path, {"document": document.model_dump(mode="json"), "cleaned_pages": pages}
            )
        body = " ".join(paragraph.text for paragraph in document.paragraphs)
        if not keyword_matches(body, config.selection.areas, config.selection.required_context)[
            metadata.area
        ]:
            raise ExtractionError("topic_not_confirmed_in_judgment_body")
        return document, pages, None
    except (httpx.HTTPError, ExtractionError) as exc:
        return (
            None,
            [],
            {
                "doc_id": metadata.doc_id,
                "source_key": metadata.source_key,
                "stage": stage,
                "reason": str(exc),
            },
        )


def deduplicate_documents(documents: list[Document]) -> tuple[list[Document], list[dict]]:
    """Keep the first stable ID when different source paths hold identical PDFs."""
    kept = {}
    failures = []
    for document in sorted(documents, key=lambda item: item.metadata.doc_id):
        previous = kept.get(document.source_sha256)
        if previous:
            failures.append(
                {
                    "stage": "deduplication",
                    "doc_id": document.metadata.doc_id,
                    "source_key": document.metadata.source_key,
                    "reason": "duplicate_pdf_sha256",
                    "retained_doc_id": previous.metadata.doc_id,
                }
            )
        else:
            kept[document.source_sha256] = document
    return list(kept.values()), failures


def select_documents(
    documents: list[Document], links: list, target: int, seed: int
) -> list[Document]:
    """Prefer connected cases within each area, with seeded ties and balanced turns."""
    neighbors = defaultdict(set)
    for link in links:
        neighbors[link.source_doc_id].add(link.target_doc_id)
        neighbors[link.target_doc_id].add(link.source_doc_id)
    order = balanced_order([document.metadata for document in documents], seed)
    tie_rank = {metadata.doc_id: index for index, metadata in enumerate(order)}
    by_area = defaultdict(list)
    for document in documents:
        by_area[document.metadata.area].append(document)
    for group in by_area.values():
        group.sort(
            key=lambda document: (
                -len(neighbors[document.metadata.doc_id]),
                tie_rank[document.metadata.doc_id],
            )
        )
    selected = []
    for index in range(max((len(group) for group in by_area.values()), default=0)):
        for area in sorted(by_area):
            if index < len(by_area[area]) and len(selected) < target:
                selected.append(by_area[area][index])
    return sorted(selected, key=lambda document: document.metadata.doc_id)


def _make_index(documents: list[Document], pages: dict[str, list[str]]) -> CitationIndex:
    index = CitationIndex.from_documents(documents)
    for document in documents:
        index.add_parallel_citations(
            document.metadata.doc_id, "\n".join(pages[document.metadata.doc_id])
        )
    return index


def build_corpus(
    root: Path, config: DataConfig, *, offline: bool = False, workers: int = 4
) -> dict:
    root = root.resolve()
    started_at = datetime.now(UTC).isoformat()
    git_state = _git_state(root)
    source = config.source
    with Downloader(
        root,
        Path(config.paths.raw),
        Path(config.paths.download_manifest),
        source.bucket,
        source.region,
        offline=offline,
    ) as downloader:
        candidates, failures, metadata_counts = load_candidates(downloader, config)
        ordered = balanced_order(candidates, config.selection.seed)
        documents = []
        pages = {}
        # Modest parallelism overlaps S3 requests; workers share a thread-safe
        # HTTP client and serialize manifest appends. Results retain input order.
        with ThreadPoolExecutor(max_workers=workers) as executor:
            outcomes = executor.map(
                lambda item: _process_candidate(item, downloader, config, root), ordered
            )
            for number, (document, cleaned_pages, failure) in enumerate(outcomes, start=1):
                if failure:
                    failures.append(failure)
                elif document:
                    documents.append(document)
                    pages[document.metadata.doc_id] = cleaned_pages
                if number % 20 == 0 or number == len(ordered):
                    print(
                        f"Processed {number}/{len(ordered)} candidates; "
                        f"{len(documents)} passed quality/topic checks",
                        flush=True,
                    )

        documents, duplicates = deduplicate_documents(documents)
        failures.extend(duplicates)
        index = _make_index(documents, pages)
        all_mentions = [
            mention for document in documents for mention in extract_mentions(document, index)
        ]
        selected = select_documents(
            documents,
            resolved_links(all_mentions),
            config.selection.target_documents,
            config.selection.seed,
        )
        if len(selected) < 400:
            write_jsonl(root / "results/corpus_failures.jsonl", failures)
            raise ValueError(
                f"Only {len(selected)} documents passed; at least 400 required. "
                "See results/corpus_failures.jsonl; do not silently widen selection."
            )
        selected_ids = {document.metadata.doc_id for document in selected}
        # Re-resolve against the final corpus: links to dropped candidates must
        # become 'not in corpus', never dangling graph edges.
        final_index = CitationIndex()
        for evidence in index.evidence:
            if evidence["target_doc_id"] in selected_ids:
                evidence = dict(evidence)
                alias = evidence.pop("alias")
                target = evidence.pop("target_doc_id")
                final_index.add(alias, target, evidence)
        mentions = [
            mention for document in selected for mention in extract_mentions(document, final_index)
        ]
        links = resolved_links(mentions)
        if not links:
            raise ValueError(
                "No in-corpus citation links resolved; inspect citations before proceeding"
            )

        processed = root / config.paths.processed
        artifacts = {
            processed / "documents.jsonl": [
                document.model_dump(mode="json") for document in selected
            ],
            processed / "paragraphs.jsonl": [
                paragraph.model_dump() for document in selected for paragraph in document.paragraphs
            ],
            processed / "citation_mentions.jsonl": [mention.model_dump() for mention in mentions],
            processed / "citation_links.jsonl": [link.model_dump() for link in links],
            root / "results/selected_documents.jsonl": [
                document.metadata.model_dump(mode="json") for document in selected
            ],
            root / "results/citation_aliases.jsonl": final_index.evidence,
            root / "results/corpus_failures.jsonl": sorted(failures, key=json_text),
            root / "results/source_objects.jsonl": [
                downloader.records[key] for key in sorted(downloader.records)
            ],
        }
        for path, rows in artifacts.items():
            write_jsonl(path, rows)
        paragraphs = [paragraph for document in selected for paragraph in document.paragraphs]
        stats = {
            "status": "complete"
            if len(selected) == config.selection.target_documents
            else "shortfall",
            "documents": len(selected),
            "paragraphs": len(paragraphs),
            "tokens": sum(
                len(re.findall(r"\w+|[^\w\s]", paragraph.text)) for paragraph in paragraphs
            ),
            "token_count_method": "unicode_wordpunct_regex_v1; not model billing tokens",
            "citation_links": len(links),
            "case_citation_edges": len(
                {(link.source_doc_id, link.target_doc_id) for link in links}
            ),
            "citation_mentions": len(mentions),
            "citation_resolution_counts": dict(
                sorted(Counter(m.resolution for m in mentions).items())
            ),
            "documents_with_outgoing_links": len({link.source_doc_id for link in links}),
            "documents_per_area": dict(sorted(Counter(d.metadata.area for d in selected).items())),
            "documents_per_year": dict(
                sorted(Counter(str(d.metadata.year) for d in selected).items())
            ),
            "segmentation_modes": dict(sorted(Counter(d.segmentation for d in selected).items())),
            "max_paragraph_characters": max(len(paragraph.text) for paragraph in paragraphs),
            "source_metadata_rows_per_partition_year": metadata_counts,
            "eligible_metadata_candidates": len(candidates),
            "quality_passed_candidates": len(documents),
            "excluded_candidates": len(candidates) - len(documents),
            "duplicate_pdf_documents": len(duplicates),
            "failures_per_stage": dict(sorted(Counter(row["stage"] for row in failures).items())),
            "target_documents": config.selection.target_documents,
            "pipeline_version": PIPELINE_VERSION,
        }
        write_json(root / config.paths.stats, stats)
        code_files = sorted((root / "src/adalat_agent/data").glob("*.py"))
        manifest = {
            "schema_version": 1,
            "started_at": started_at,
            "completed_at": datetime.now(UTC).isoformat(),
            "git": git_state,
            "pipeline_version": PIPELINE_VERSION,
            "seed": config.selection.seed,
            "config": config.model_dump(),
            "config_sha256": hashlib.sha256(json_text(config.model_dump()).encode()).hexdigest(),
            "code_sha256": {str(path.relative_to(root)): sha256_file(path) for path in code_files},
            "dependencies": {
                name: version(name)
                for name in ("pydantic", "pypdf", "fonttools", "pyarrow", "httpx")
            },
            "artifacts": {
                str(path.relative_to(root)): {"sha256": sha256_file(path), "rows": len(rows)}
                for path, rows in artifacts.items()
            },
            "stats_sha256": sha256_file(root / config.paths.stats),
            "attribution": "Indian Supreme Court Judgments, Dattam Labs; CC BY 4.0. "
            "Access dates and source URLs: results/source_objects.jsonl. "
            "Modified: PDF text extraction, cleaning, segmentation, and citation resolution.",
            "limitations": [
                "Keyword-selected focused corpus; not representative of all Supreme Court cases.",
                "No OCR. Text quality checks cannot catch every OCR or layout error.",
                "Extracted ordinals differ from printed numbers; page ranges and labels retained.",
                "Exact matching favors precision; unresolved mentions can still be in corpus.",
                "Parallel aliases use front matter only as case identity evidence.",
            ],
        }
        write_json(root / "results/corpus_manifest.json", manifest)
    print(
        f"Corpus ready: {stats['documents']} documents, {stats['paragraphs']} paragraphs, "
        f"{stats['citation_links']} paragraph-level citation links",
        flush=True,
    )
    return stats
