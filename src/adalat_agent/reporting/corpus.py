"""Generate corpus figures solely from the saved statistics artifact."""

import json
from pathlib import Path

BEGIN = "<!-- BEGIN GENERATED CORPUS -->"
END = "<!-- END GENERATED CORPUS -->"


def update_corpus_readme(stats_path: Path, readme_path: Path) -> None:
    stats = json.loads(stats_path.read_text(encoding="utf-8"))
    labels = {
        "Requested document target": "target_documents",
        "Documents": "documents",
        "Paragraphs": "paragraphs",
        "Tokens (Unicode word/punctuation units)": "tokens",
        "Citation links (source paragraph → target case)": "citation_links",
        "Distinct citing-case → cited-case edges": "case_citation_edges",
        "Metadata candidates": "eligible_metadata_candidates",
        "Candidates passing text/topic checks": "quality_passed_candidates",
        "Excluded candidates (logged)": "excluded_candidates",
    }
    lines = ["| Corpus measure | Observed |", "| --- | ---: |"]
    for label, key in labels.items():
        lines.append(f"| {label} | {stats[key]:,} |")
    for heading, key in (("Area", "documents_per_area"), ("Decision year", "documents_per_year")):
        lines.extend(["", f"| {heading} | Documents |", "| --- | ---: |"])
        for name, count in stats[key].items():
            lines.append(f"| {name.replace('_', ' ')} | {count:,} |")
    original = readme_path.read_text(encoding="utf-8")
    if original.count(BEGIN) != 1 or original.count(END) != 1:
        raise ValueError("README needs exactly one pair of generated corpus markers")
    prefix, rest = original.split(BEGIN)
    _, suffix = rest.split(END)
    readme_path.write_text(
        prefix + BEGIN + "\n" + "\n".join(lines) + "\n" + END + suffix, encoding="utf-8"
    )
