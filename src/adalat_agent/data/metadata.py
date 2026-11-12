"""Normalize the actual public metadata and select topic-eligible candidates."""

import hashlib
import json
import random
import re
from collections import defaultdict
from datetime import datetime
from html.parser import HTMLParser
from pathlib import PurePosixPath

import pyarrow.parquet as parquet

from adalat_agent.config import DataConfig, SelectionConfig
from adalat_agent.data.download import Downloader
from adalat_agent.data.schemas import JudgmentMetadata


class SubjectText(HTMLParser):
    """Extract visible text while excluding the repeated translation disclaimer."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.ignored_depth = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if self.ignored_depth:
            if tag not in ("br", "input", "img", "hr", "meta", "link"):
                self.ignored_depth += 1
        elif tag in ("script", "style") or attributes.get("id") == "DisclaimerModal":
            self.ignored_depth = 1
        elif tag == "br":
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.ignored_depth and tag not in ("br", "input", "img", "hr", "meta", "link"):
            self.ignored_depth -= 1
        elif not self.ignored_depth:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.ignored_depth:
            self.parts.append(data)


def subject_text(row: dict) -> str:
    parser = SubjectText()
    parser.feed(row.get("raw_html") or "")
    return " ".join([row.get("title") or "", row.get("description") or "", *parser.parts])


def keyword_matches(
    text: str, areas: dict[str, list[str]], required_context: dict[str, list[str]] | None = None
) -> dict[str, list[str]]:
    # Word boundaries prevent "bail" matching names such as "Bailiff".
    normalized = " ".join(text.casefold().split())
    matches = {
        area: [word for word in words if re.search(r"\b" + re.escape(word) + r"\b", normalized)]
        for area, words in areas.items()
    }
    for area, phrases in (required_context or {}).items():
        if not any(re.search(r"\b" + re.escape(phrase) + r"\b", normalized) for phrase in phrases):
            matches[area] = []
    return matches


def normalize_row(row: dict, year: int, filenames: set[str], config: SelectionConfig):
    if "ENG" not in (row.get("available_languages") or "").upper().split(","):
        return None
    name = (row.get("title") or "").strip()
    path = (row.get("path") or "").strip()
    if not name or not path or PurePosixPath(path).name != path or "\\" in path:
        raise ValueError("Metadata needs a title and a safe source path")
    decision_date = datetime.strptime(row["decision_date"], "%d-%m-%Y").date()
    # SCR reporting year and decision year can differ; eligibility uses the
    # actual decision date, while object keys keep the source partition year.
    if not config.year_from <= decision_date.year <= config.year_to:
        return None
    matches = keyword_matches(subject_text(row), config.areas, config.required_context)
    area = next((area for area, words in matches.items() if words), None)
    if area is None:
        return None
    filename = f"{path}_EN.pdf"
    if filename not in filenames:
        raise ValueError(f"English PDF absent from archive index: {filename}")
    key = f"data/pdf/year={year}/english/{filename}"
    return JudgmentMetadata(
        doc_id="sc-" + hashlib.sha256(key.encode()).hexdigest()[:16],
        case_name=name,
        decision_date=decision_date,
        year=decision_date.year,
        area=area,
        source_key=key,
        metadata_key=f"metadata/parquet/year={year}/metadata.parquet",
        source_path=path,
        citations=[value for value in (row.get("citation"), row.get("case_id")) if value],
        selection_keywords=matches[area],
    )


def archive_filenames(index: dict) -> set[str]:
    files = index.get("files", [])
    if "parts" in index:
        files = [name for part in index["parts"] for name in part["files"]]
    if not isinstance(files, list) or not all(isinstance(name, str) for name in files):
        raise ValueError("Unsupported archive index schema")
    return set(files)


def load_candidates(downloader: Downloader, config: DataConfig):
    candidates: dict[str, JudgmentMetadata] = {}
    failures: list[dict] = []
    counts: dict[str, int] = {}
    for year in range(config.selection.year_from, config.selection.year_to + 1):
        metadata_key = f"metadata/parquet/year={year}/metadata.parquet"
        path = downloader.fetch(metadata_key, "metadata")
        index_key = f"data/tar/year={year}/english/english.index.json"
        index = json.loads(downloader.fetch(index_key, "archive_index").read_text())
        filenames = archive_filenames(index)
        # ParquetFile avoids interpreting year=YYYY as a new inferred partition
        # that conflicts with the file's original string-typed year column.
        rows = parquet.ParquetFile(path).read().to_pylist()
        counts[str(year)] = len(rows)
        for row in rows:
            try:
                candidate = normalize_row(row, year, filenames, config.selection)
                if candidate:
                    previous = candidates.get(candidate.doc_id)
                    if previous and previous != candidate:
                        raise ValueError("Conflicting rows for a stable document ID")
                    candidates[candidate.doc_id] = candidate
            except (ValueError, KeyError, TypeError) as exc:
                failures.append(
                    {
                        "stage": "metadata",
                        "year": year,
                        "source_path": row.get("path"),
                        "reason": str(exc),
                    }
                )
        print(f"Metadata {year}: {len(rows)} rows; {len(candidates)} eligible so far", flush=True)
    return sorted(candidates.values(), key=lambda item: item.doc_id), failures, counts


def balanced_order(candidates: list[JudgmentMetadata], seed: int) -> list[JudgmentMetadata]:
    """Shuffle sorted IDs per area, then interleave without depending on input order."""
    groups = defaultdict(list)
    for candidate in sorted(candidates, key=lambda item: item.doc_id):
        groups[candidate.area].append(candidate)
    rng = random.Random(seed)
    for area in sorted(groups):
        rng.shuffle(groups[area])
    result = []
    for index in range(max((len(group) for group in groups.values()), default=0)):
        for area in sorted(groups):
            if index < len(groups[area]):
                result.append(groups[area][index])
    return result
