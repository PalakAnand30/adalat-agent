"""Conservative PDF text cleaning, body detection, and page-backed segmentation.

IDs use the extracted paragraph ordinal. Printed numbers are preserved separately
because judgments may quote numbered paragraphs or restart numbering in an opinion.
OCR is deliberately excluded: failed or scanned files are logged and dropped.
"""

import hashlib
import math
import re
import unicodedata
from collections import Counter
from importlib.metadata import version
from pathlib import Path

from pypdf import PdfReader

from adalat_agent.config import ProcessingConfig
from adalat_agent.data.io import json_text, sha256_file
from adalat_agent.data.schemas import Document, JudgmentMetadata, Paragraph

PARSER_VERSION = "pdf-paragraph-v2"
PARSER_CODE_SHA256 = sha256_file(Path(__file__))
NUMBER = re.compile(r"^\s*(\d{1,3}(?:\.\d{1,2}){1,2}|\d{1,3}[.)])[.)]?\s+(?=\S)")
DELIVERY = re.compile(
    r"^[ \t]*(?:[A-H][ \t]+)?(?:The\s+)?(?:following\s+)?(?:Judgment|Order)\s+"
    r"(?:of\s+(?:the\s+)?Court\s+)?(?:was\s+)?delivered\s+by\b[ \t]*",
    re.IGNORECASE | re.MULTILINE,
)
HEADING = re.compile(r"^\s*(?:J\s*U\s*D\s*G\s*M\s*E\s*N\s*T|O\s*R\s*D\s*E\s*R)\s*$", re.M)


class ExtractionError(ValueError):
    """A judgment cannot safely enter the text corpus."""


def processing_fingerprint(config: ProcessingConfig) -> str:
    content = json_text(
        {
            "parser_version": PARSER_VERSION,
            "config": config.model_dump(),
            "parser_code_sha256": PARSER_CODE_SHA256,
            "pypdf_version": version("pypdf"),
            "fonttools_version": version("fonttools"),
        }
    )
    return hashlib.sha256(content.encode()).hexdigest()


def extract_pages(path: Path, config: ProcessingConfig) -> list[str]:
    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            raise ExtractionError("encrypted_pdf")
        if not reader.pages or len(reader.pages) > config.max_pdf_pages:
            raise ExtractionError("page_count_outside_limits")
        pages = []
        for page in reader.pages:
            content = page.get_contents()
            if content is not None and len(content.get_data()) > config.max_decoded_page_bytes:
                raise ExtractionError("decoded_page_stream_exceeds_limit")
            pages.append(page.extract_text() or "")
        return pages
    except ExtractionError:
        raise
    except Exception as exc:
        # Malformed PDFs raise several parser-specific error types. Keep the
        # source-specific reason in the failure log instead of stopping the run.
        raise ExtractionError(f"pdf_parse_error: {type(exc).__name__}: {exc}") from exc


def clean_pages(pages: list[str]) -> list[str]:
    lines_by_page: list[list[str]] = []
    edge_counts: Counter[str] = Counter()
    for page in pages:
        page = unicodedata.normalize("NFKC", page).replace("\u00ad", "")
        lines = [line.strip() for line in page.splitlines()]
        # SCR reports print A–H down the margin, often extracted together first.
        margins = {line for line in lines if line in set("ABCDEFGH")}
        if len(margins) >= 6:
            lines = [line for line in lines if line not in margins]
        nonempty = [index for index, line in enumerate(lines) if line]
        edges = set(nonempty[:3] + nonempty[-3:])
        for index in edges:
            if re.fullmatch(r"\d{1,4}", lines[index]):
                lines[index] = ""
        edge_counts.update({lines[index] for index in edges if lines[index]})
        lines_by_page.append(lines)

    threshold = max(2, math.ceil(len(pages) * 0.4))
    repeated = {
        line
        for line, count in edge_counts.items()
        if count >= threshold and len(line) < 200 and not NUMBER.match(line)
    }
    result = []
    for lines in lines_by_page:
        nonempty = [index for index, line in enumerate(lines) if line]
        edges = set(nonempty[:3] + nonempty[-3:])
        case_header_lines = set()
        for index in edges:
            line = lines[index]
            letters = [character for character in line if character.isalpha()]
            if re.search(r"\s[vV]\.\s", line) and len(letters) > 10:
                if sum(character.isupper() for character in letters) / len(letters) > 0.85:
                    case_header_lines.add(index)
                    # A long case-name footer can wrap over a second line.
                    following = next((i for i in nonempty if i > index), None)
                    if following in edges and lines[following].isupper():
                        case_header_lines.add(following)
        cleaned = []
        for index, line in enumerate(lines):
            if "SUPREME COURT REPORTS" in line and len(line) < 160:
                continue
            if index in case_header_lines or index in edges and line in repeated:
                continue
            cleaned.append(line)
        result.append("\n".join(cleaned))
    return result


def segment_pages(doc_id: str, pages: list[str]) -> tuple[list[Paragraph], bool, str]:
    full = "\n".join(pages)
    offsets = []
    offset = 0
    for page in pages:
        offsets.append(offset)
        offset += len(page) + 1
    marker = DELIVERY.search(full) or HEADING.search(full)
    start = marker.end() if marker else 0

    # Discard the judge-name prelude when the first printed paragraph follows it.
    first = re.search(r"^\s*1[.)]\s+", full[start : start + 800], re.M)
    if first and marker:
        start += first.start()
    lines = []
    for page_number, page_start in enumerate(offsets, start=1):
        cursor = page_start
        for line in pages[page_number - 1].splitlines(keepends=True):
            end = cursor + len(line)
            if end > start:
                lines.append((line[max(0, start - cursor) :].strip(), page_number))
            cursor = end
    numbered = sum(bool(NUMBER.match(line)) for line, _ in lines) >= 2
    paragraphs = []
    buffer: list[str] = []
    page_start = page_end = 1
    source_label = None

    def flush():
        nonlocal buffer
        if not buffer:
            return
        text = " ".join(buffer)
        text = re.sub(r"(?<=\w)-\s+(?=\w)", "-", text)
        number = len(paragraphs) + 1
        paragraphs.append(
            Paragraph(
                doc_id=doc_id,
                para_id=f"{doc_id}#p{number}",
                number=number,
                text=text,
                page_start=page_start,
                page_end=page_end,
                source_label=source_label,
            )
        )
        buffer = []

    for line, page_number in lines:
        match = NUMBER.match(line)
        if numbered and match or not numbered and not line:
            flush()
            source_label = match.group(1).rstrip(".)") if match else None
        if line:
            if not buffer:
                page_start = page_number
            page_end = page_number
            buffer.append(line)
    flush()
    return paragraphs, marker is not None, "numbered" if numbered else "blank_lines"


def parse_document(
    metadata: JudgmentMetadata, path: Path, config: ProcessingConfig
) -> tuple[Document, list[str]]:
    pages = clean_pages(extract_pages(path, config))
    paragraphs, marker_found, segmentation = segment_pages(metadata.doc_id, pages)
    if config.require_body_marker and not marker_found:
        raise ExtractionError("judgment_body_marker_not_found")
    text = " ".join(paragraph.text for paragraph in paragraphs)
    nonspace = [character for character in text if not character.isspace()]
    fraction = sum(character.isalpha() for character in nonspace) / max(1, len(nonspace))
    if len(text) < config.min_extracted_characters:
        raise ExtractionError(f"too_little_text: {len(text)} characters")
    if fraction < config.min_alphabetic_fraction:
        raise ExtractionError(f"low_alphabetic_fraction: {fraction:.6f}")
    if not paragraphs:
        raise ExtractionError("no_paragraphs")
    return Document(
        metadata=metadata,
        source_sha256=sha256_file(path),
        parser_version=PARSER_VERSION,
        processing_fingerprint=processing_fingerprint(config),
        page_count=len(pages),
        body_marker_found=marker_found,
        segmentation=segmentation,
        paragraphs=paragraphs,
    ), pages
