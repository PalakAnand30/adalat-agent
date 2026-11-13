"""Read-only corpus tools and evidence visibility tracking for each episode."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from adalat_agent.data.citations import normalize_name, reporter_tokens
from adalat_agent.data.io import json_text
from adalat_agent.data.schemas import CitationLink, Document
from adalat_agent.data.validate import read_jsonl
from adalat_agent.schemas import FinalAnswer, ToolCall
from adalat_agent.tools.schemas import SCHEMAS


class ToolValidationError(ValueError):
    pass


@dataclass
class ToolOutput:
    raw: dict
    content: str
    truncated: bool
    visible_para_ids: list[str]


def compact_result(data: dict, max_characters: int, marker: str) -> ToolOutput:
    text = json_text(data)
    if max_characters <= len(marker) + 100:
        raise ValueError("Tool result limit must leave room for the truncation marker")
    truncated = len(text) > max_characters
    content = text if not truncated else text[: max_characters - len(marker) - 1] + "\n" + marker
    evidence = data.get("paragraphs", data.get("results", []))
    visible = []
    for item in evidence:
        body = item.get("text", item.get("snippet", ""))
        para_id = item.get("para_id")
        # A citation link containing only an ID does not count as read evidence.
        # For truncated results, require the ID and an actual prefix of its text.
        if para_id and body and json.dumps(para_id, ensure_ascii=False) in content:
            prefix = json.dumps(body[: min(64, len(body))], ensure_ascii=False)[1:-1]
            if prefix in content:
                visible.append(para_id)
    return ToolOutput(data, content, truncated, visible)


class CorpusTools:
    def __init__(
        self, documents: list[Document], links: list[CitationLink], aliases: list[dict], retriever
    ):
        self.documents = {document.metadata.doc_id: document for document in documents}
        self.paragraphs = {
            paragraph.para_id: paragraph
            for document in documents
            for paragraph in document.paragraphs
        }
        self.links, self.aliases, self.retriever = links, aliases, retriever

    @classmethod
    def from_project(cls, root: Path, config):
        from adalat_agent.data.validate import verify_corpus
        from adalat_agent.retrieval.store import load_current

        verify_corpus(root, config.data)
        processed = root / config.data.paths.processed
        documents = [
            Document.model_validate(row) for row in read_jsonl(processed / "documents.jsonl")
        ]
        links = [
            CitationLink.model_validate(row)
            for row in read_jsonl(processed / "citation_links.jsonl")
        ]
        aliases = read_jsonl(root / "results/citation_aliases.jsonl")
        retriever, pointer = load_current(root, config.data, config.retrieval)
        tools = cls(documents, links, aliases, retriever)
        return tools, pointer

    def execute(self, call: ToolCall, disabled: set[str] | None = None) -> dict | FinalAnswer:
        if call.name not in SCHEMAS or call.name in (disabled or set()):
            raise ToolValidationError(f"Unknown or disabled tool: {call.name}")
        try:
            arguments = (
                json.loads(call.arguments) if isinstance(call.arguments, str) else call.arguments
            )
            if not isinstance(arguments, dict):
                raise ValueError("Tool arguments must be a JSON object")
            args = SCHEMAS[call.name].model_validate(arguments)
        except ValueError as exc:
            raise ToolValidationError(str(exc)) from exc
        if call.name == "finish":
            return FinalAnswer.model_validate(args.model_dump())
        return getattr(self, call.name)(args)

    def search_judgments(self, args) -> dict:
        results = self.retriever.search(args, "hybrid")
        return {
            "results": [
                {
                    "doc_id": hit.doc_id,
                    "para_id": hit.para_id,
                    "case_name": hit.case_name,
                    "year": hit.year,
                    "area": hit.area,
                    "snippet": hit.snippet,
                }
                for hit in results
            ]
        }

    def read_document(self, args) -> dict:
        document = self.documents.get(args.doc_id)
        if document is None:
            return {"status": "not in corpus", "doc_id": args.doc_id, "paragraphs": []}
        if args.start_para > len(document.paragraphs) or args.end_para > len(document.paragraphs):
            return {
                "status": "paragraph range outside document",
                "total_paragraphs": len(document.paragraphs),
                "paragraphs": [],
            }
        return {
            "doc_id": args.doc_id,
            "case_name": document.metadata.case_name,
            "total_paragraphs": len(document.paragraphs),
            "paragraphs": [
                paragraph.model_dump()
                for paragraph in document.paragraphs[args.start_para - 1 : args.end_para]
            ],
        }

    def get_citations(self, args) -> dict:
        if args.doc_id not in self.documents:
            return {"status": "not in corpus", "cases": []}
        cases = []
        for link in self.links:
            if args.direction == "cites" and link.source_doc_id == args.doc_id:
                other = link.target_doc_id
            elif args.direction == "cited_by" and link.target_doc_id == args.doc_id:
                other = link.source_doc_id
            else:
                continue
            metadata = self.documents[other].metadata
            cases.append(
                {
                    "doc_id": other,
                    "case_name": metadata.case_name,
                    "year": metadata.year,
                    "citation_doc_id": link.source_doc_id,
                    "citation_para_id": link.source_para_id,
                    "matched_forms": link.matched_forms,
                }
            )
        return {"doc_id": args.doc_id, "direction": args.direction, "cases": cases}

    def lookup_case(self, args) -> dict:
        normalized = normalize_name(args.query)
        reporters = {token.normalized for token in reporter_tokens(args.query)}
        ids = {
            row["target_doc_id"] for row in self.aliases if row["alias"] in reporters | {normalized}
        }
        if not ids and len(normalized) >= 6:
            ids = {
                doc_id
                for doc_id, document in self.documents.items()
                if normalized in normalize_name(document.metadata.case_name)
            }
        return {
            "status": "matches" if ids else "not in corpus",
            "matches": [
                self.documents[doc_id].metadata.model_dump(mode="json") for doc_id in sorted(ids)
            ],
        }

    def citation_errors(
        self, final: FinalAnswer, exposed: set[str], *, grounded: bool
    ) -> list[str]:
        if final.abstain:
            return []
        errors = []
        if grounded and not final.citations:
            errors.append("A grounded answer needs paragraph citations or must abstain")
        inline = set(re.findall(r"\[([A-Za-z0-9._:\-]+#p\d+)\]", final.answer))
        for para_id in sorted(set(final.citations) | inline):
            if para_id not in self.paragraphs:
                errors.append(f"Unknown paragraph citation: {para_id}")
            elif grounded and para_id not in exposed:
                errors.append(f"Paragraph text was not exposed in this episode: {para_id}")
        return errors

    @staticmethod
    def citation_format_warnings(final: FinalAnswer) -> list[str]:
        inline = set(re.findall(r"\[([A-Za-z0-9._:\-]+#p\d+)\]", final.answer))
        if inline != set(final.citations):
            return ["Inline paragraph references differ from the citations list"]
        return []
