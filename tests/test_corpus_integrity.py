"""Small synthetic parse-to-graph integration and deterministic corpus selection."""

import pytest

from adalat_agent.data.citations import CitationIndex, extract_mentions, resolved_links
from adalat_agent.data.parse import parse_document
from adalat_agent.data.pipeline import deduplicate_documents, select_documents
from adalat_agent.data.validate import validate_graph


@pytest.fixture
def two_documents(synthetic_pdf, metadata, processing):
    first, _ = parse_document(metadata, synthetic_pdf, processing)
    second_metadata = metadata.model_copy(
        update={
            "doc_id": "synthetic-b",
            "case_name": "Fictional Earlier v. Fictional Respondent",
            "citations": ["(2014) 8 SCC 273"],
            "area": "motor_accident_compensation",
        }
    )
    second, _ = parse_document(second_metadata, synthetic_pdf, processing)
    index = CitationIndex.from_documents([first, second])
    mentions = extract_mentions(first, index) + extract_mentions(second, index)
    return [first, second], mentions, resolved_links(mentions)


def test_parse_to_graph_preserves_real_support_spans(two_documents):
    documents, mentions, links = two_documents
    validate_graph(documents, mentions, links)
    assert any(
        link.source_doc_id == "synthetic-a" and link.target_doc_id == "synthetic-b"
        for link in links
    )


def test_dangling_target_is_rejected(two_documents):
    documents, mentions, links = two_documents
    with pytest.raises(ValueError, match="target is absent"):
        validate_graph(documents[:1], mentions, links)


def test_wrong_citation_text_span_is_rejected(two_documents):
    documents, mentions, links = two_documents
    changed = [mention.model_copy(update={"start": mention.start + 1}) for mention in mentions]
    with pytest.raises(ValueError, match="span does not match"):
        validate_graph(documents, changed, links)


def test_selection_is_independent_of_source_order(two_documents):
    documents, _, links = two_documents
    assert select_documents(documents, links, 2, 42) == select_documents(
        list(reversed(documents)), links, 2, 42
    )
    assert {document.metadata.area for document in select_documents(documents, links, 2, 42)} == {
        "bail_personal_liberty",
        "motor_accident_compensation",
    }


def test_identical_pdf_bytes_are_not_counted_as_distinct_judgments(two_documents):
    documents, _, _ = two_documents
    kept, rejected = deduplicate_documents(list(reversed(documents)))
    assert len(kept) == 1
    assert kept[0].metadata.doc_id == "synthetic-a"
    assert rejected[0]["reason"] == "duplicate_pdf_sha256"
    assert rejected[0]["retained_doc_id"] == "synthetic-a"
