"""Conservative reporter/name matching with explicit unresolved/ambiguous states.

Parallel reporter aliases are learned only from colon-separated citations to a
uniquely identified case. No approximate title match is promoted to a graph edge.
"""

import re
from collections import defaultdict
from dataclasses import dataclass

from adalat_agent.data.schemas import CitationLink, CitationMention, Document

REPORTER = re.compile(
    r"[\[(]?(?P<year>(?:19|20)\d{2})[\])]?\s*\(?\s*(?P<volume>\d{1,2})\s*\)?\s*"
    r"(?P<reporter>S\.?\s*C\.?\s*[CR]\.?)\s+(?P<page>\d{1,5})\b",
    re.I,
)
AIR = re.compile(r"\bAIR\s*\(?(?P<year>(?:19|20)\d{2})\)?\s*SC\s*(?P<page>\d{1,5})\b", re.I)
NEUTRAL = re.compile(r"\b(?P<year>(?:19|20)\d{2})\s*INSC\s*(?P<number>\d{1,5})\b", re.I)
ONLINE = re.compile(r"\b(?P<year>(?:19|20)\d{2})\s*SCC\s*OnLine\s*SC\s*(?P<number>\d{1,5})\b", re.I)
PARTY_WORD = r"(?:[A-Z][\w’'&.,()\-]*|of|the|and|for|through|in|on)"
CASE_NAME = re.compile(
    rf"\b[A-Z][\w’'&.,()\-]*(?:\s+{PARTY_WORD}){{0,12}}\s+"
    rf"(?:v\.|vs\.?|versus)\s+[A-Z][\w’'&.,()\-]*(?:\s+{PARTY_WORD}){{0,12}}"
)


@dataclass(frozen=True)
class CitationToken:
    raw_text: str
    normalized: str
    start: int
    end: int
    kind: str = "reporter"


def reporter_tokens(text: str) -> list[CitationToken]:
    tokens = []
    for pattern in (REPORTER, AIR, NEUTRAL, ONLINE):
        for match in pattern.finditer(text):
            fields = match.groupdict()
            if pattern is REPORTER:
                reporter = re.sub(r"\W", "", fields["reporter"]).upper()
                normalized = (
                    f"{fields['year']} {int(fields['volume'])} {reporter} {int(fields['page'])}"
                )
            elif pattern is AIR:
                normalized = f"AIR {fields['year']} SC {int(fields['page'])}"
            else:
                reporter = "INSC" if pattern is NEUTRAL else "SCCONLINE SC"
                normalized = f"{fields['year']} {reporter} {int(fields['number'])}"
            tokens.append(CitationToken(match.group(), normalized, match.start(), match.end()))
    return sorted(tokens, key=lambda token: (token.start, token.end))


def normalize_name(name: str) -> str:
    name = re.sub(r"\b(?:versus|vs\.?)\b", "v", name.casefold())
    name = name.replace("&", " and ")
    name = re.sub(r"\b(?:and\s+)?(?:anr|ors|another|others)\b\.?", " ", name)
    name = re.sub(r"\bm\s*/\s*s\.?", " ", name)
    name = re.sub(r"[^\w\s]", " ", name)
    return " ".join(name.split())


class CitationIndex:
    def __init__(self):
        self.aliases: dict[str, set[str]] = defaultdict(set)
        self.evidence: list[dict] = []

    def add(self, alias: str, doc_id: str, evidence: dict) -> None:
        self.aliases[alias].add(doc_id)
        self.evidence.append({"alias": alias, "target_doc_id": doc_id, **evidence})

    @classmethod
    def from_documents(cls, documents: list[Document]):
        index = cls()
        for document in documents:
            metadata = document.metadata
            index.add(
                normalize_name(metadata.case_name), metadata.doc_id, {"kind": "metadata_name"}
            )
            for citation in metadata.citations:
                for token in reporter_tokens(citation):
                    index.add(token.normalized, metadata.doc_id, {"kind": "metadata_reporter"})
        return index

    def add_parallel_citations(self, observed_doc_id: str, text: str) -> None:
        tokens = reporter_tokens(text)
        for left, right in zip(tokens, tokens[1:], strict=False):
            if not re.fullmatch(r"\s*:\s*", text[left.end : right.start]):
                continue
            # Anchor only to direct metadata identities, never to a chained guess.
            for known, alias in ((left, right), (right, left)):
                targets = {
                    row["target_doc_id"]
                    for row in self.evidence
                    if row["alias"] == known.normalized and row["kind"] == "metadata_reporter"
                }
                if len(targets) == 1:
                    self.add(
                        alias.normalized,
                        next(iter(targets)),
                        {
                            "kind": "parallel_reporter",
                            "observed_in_doc_id": observed_doc_id,
                            "raw_text": text[left.start : right.end],
                        },
                    )

    def resolve(self, alias: str, source_doc_id: str) -> tuple[str | None, str]:
        targets = self.aliases.get(alias, set())
        if not targets:
            return None, "not_in_corpus"
        if len(targets) > 1:
            return None, "ambiguous"
        target = next(iter(targets))
        return target, "self_reference" if target == source_doc_id else "resolved"


def extract_mentions(document: Document, index: CitationIndex) -> list[CitationMention]:
    mentions = []
    for paragraph in document.paragraphs:
        tokens = reporter_tokens(paragraph.text)
        for match in CASE_NAME.finditer(paragraph.text):
            tokens.append(
                CitationToken(
                    match.group(),
                    normalize_name(match.group()),
                    match.start(),
                    match.end(),
                    "case_name",
                )
            )
        for token in sorted(tokens, key=lambda item: (item.start, item.end)):
            target, resolution = index.resolve(token.normalized, document.metadata.doc_id)
            mentions.append(
                CitationMention(
                    source_doc_id=document.metadata.doc_id,
                    source_para_id=paragraph.para_id,
                    raw_text=token.raw_text,
                    normalized=token.normalized,
                    kind=token.kind,
                    start=token.start,
                    end=token.end,
                    target_doc_id=target,
                    resolution=resolution,
                )
            )
    return mentions


def resolved_links(mentions: list[CitationMention]) -> list[CitationLink]:
    grouped = defaultdict(set)
    for mention in mentions:
        if mention.resolution == "resolved":
            grouped[(mention.source_doc_id, mention.source_para_id, mention.target_doc_id)].add(
                mention.raw_text
            )
    return [
        CitationLink(
            source_doc_id=source,
            source_para_id=paragraph,
            target_doc_id=target,
            matched_forms=sorted(forms),
        )
        for (source, paragraph, target), forms in sorted(grouped.items())
    ]
