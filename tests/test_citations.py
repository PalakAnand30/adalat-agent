"""Reporter aliases must resolve without guessing or creating dangling links."""

from adalat_agent.data.citations import (
    CitationIndex,
    extract_mentions,
    normalize_name,
    reporter_tokens,
    resolved_links,
)
from adalat_agent.data.parse import parse_document


def test_reporter_formats_and_exact_spans():
    text = "(2014) 8 SCC 273; AIR 1978 SC 597; [2020] 1 S.C.R. 10; 2020INSC1"
    tokens = reporter_tokens(text)
    assert [token.normalized for token in tokens] == [
        "2014 8 SCC 273",
        "AIR 1978 SC 597",
        "2020 1 SCR 10",
        "2020 INSC 1",
    ]
    assert all(text[token.start : token.end] == token.raw_text for token in tokens)
    assert reporter_tokens("(2014) 8 SCC (Cri) 273") == []


def test_name_variants_are_conservative():
    assert normalize_name("Alpha and Others versus Beta & Anr.") == normalize_name("Alpha v. Beta")
    assert normalize_name("Alpha v. State of X") != normalize_name("Alpha v. State of Y")


def test_parallel_alias_requires_explicit_separator():
    index = CitationIndex()
    index.add("2020 1 SCR 10", "target", {"kind": "metadata_reporter"})
    index.add_parallel_citations("observer", "(2014) 8 SCC 273; [2020] 1 SCR 10")
    assert index.resolve("2014 8 SCC 273", "source") == (None, "not_in_corpus")
    index.add_parallel_citations("observer", "(2014) 8 SCC 273 : [2020] 1 SCR 10")
    assert index.resolve("2014 8 SCC 273", "source") == ("target", "resolved")
    assert index.resolve("2014 8 SCC 273", "target") == ("target", "self_reference")


def test_ambiguous_alias_does_not_select_a_target():
    index = CitationIndex()
    index.add("2014 8 SCC 273", "first", {"kind": "metadata_reporter"})
    index.add("2014 8 SCC 273", "second", {"kind": "metadata_reporter"})
    assert index.resolve("2014 8 SCC 273", "source") == (None, "ambiguous")


def test_resolved_and_missing_mentions_are_both_retained(synthetic_pdf, metadata, processing):
    document, _ = parse_document(metadata, synthetic_pdf, processing)
    index = CitationIndex.from_documents([document])
    index.add("2014 8 SCC 273", "synthetic-b", {"kind": "metadata_reporter"})
    mentions = extract_mentions(document, index)
    assert any(
        m.resolution == "not_in_corpus" and m.normalized == "AIR 1978 SC 597" for m in mentions
    )
    links = resolved_links(mentions)
    assert len(links) == 1
    assert links[0].target_doc_id == "synthetic-b"
    assert links[0].source_para_id == "synthetic-a#p3"


def test_self_references_do_not_create_graph_edges(synthetic_pdf, metadata, processing):
    document, _ = parse_document(metadata, synthetic_pdf, processing)
    index = CitationIndex.from_documents([document])
    index.add("2014 8 SCC 273", metadata.doc_id, {"kind": "metadata_reporter"})
    assert resolved_links(extract_mentions(document, index)) == []
