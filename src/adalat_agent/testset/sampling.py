"""Fixed-seed source reservation and bounded, explicitly labelled excerpts."""

import random
import re
from collections import Counter

from adalat_agent.data.io import json_text

TYPES = ("single_document_fact", "multi_document_comparison", "citation_tracing", "unanswerable")
STOP = set("the a an and or of to in for on is was were that this with by as be it from at".split())
THEMES = {
    "bail_personal_liberty": ("bail", "delay", "liberty", "detention", "custody"),
    "motor_accident_compensation": (
        "multiplier",
        "income",
        "disability",
        "prospects",
        "compensation",
    ),
}


def words(text):
    return set(re.findall(r"[a-z]{3,}", text.lower())) - STOP


def excerpt(paragraph, limit, query=""):
    text = paragraph.text
    terms = words(query)
    positions = [m.start() for m in re.finditer(r"\b\w+\b", text) if m.group().lower() in terms]
    center = positions[len(positions) // 2] if positions else 0
    start = max(0, min(center - limit // 2, len(text) - limit))
    if start:
        boundary = text.find(" ", start, start + 40)
        start = boundary + 1 if boundary >= 0 else start
    end = min(len(text), start + limit)
    if end < len(text):
        boundary = text.rfind(" ", start, end)
        end = boundary if boundary > start else end
    return {
        "para_id": paragraph.para_id,
        "start_char": start,
        "end_char": end,
        "text": text[start:end],
        "is_excerpt": start != 0 or end != len(text),
    }


def best_paragraph(document, query):
    eligible = [p for p in document.paragraphs if len(p.text) >= 120]
    if not eligible:
        raise ValueError("No substantive paragraph")
    terms = words(query)
    return max(
        eligible,
        key=lambda p: (
            len(words(p.text) & terms) / (1 + len(words(p.text))) ** 0.5,
            bool(re.search(r"therefore|held|because|conclude|accordingly", p.text, re.I)),
            -p.number,
        ),
    )


def make_plan(corpus, config, smoke_doc_ids=None):
    rng = random.Random(config.eval.seed)
    identifiers = sorted(corpus.documents)
    rng.shuffle(identifiers)
    dev = set(identifiers[: len(identifiers) // 4]) | set(smoke_doc_ids or [])
    partitions = {doc: "dev" if doc in dev else "test" for doc in identifiers}
    gen = config.eval.testset.generation
    limit = gen.source_characters_per_seed
    result = []
    for split, final_size in (
        ("dev", config.eval.testset.dev_size),
        ("test", config.eval.testset.test_size),
    ):
        # Two candidates per seed and a twofold draft pool give one seed per
        # final question, balanced before the model sees the data.
        seeds_per_type = final_size // len(TYPES)
        docs = [corpus.documents[d] for d in identifiers if partitions[d] == split]
        links = [
            link
            for link in corpus.links
            if partitions[link.source_doc_id] == split and partitions[link.target_doc_id] == split
        ]
        rng.shuffle(links)
        pairs = list(dict.fromkeys((link.source_doc_id, link.target_doc_id) for link in links))
        if len(pairs) < seeds_per_type:
            raise ValueError(f"Insufficient within-{split} citation pairs")
        for kind in TYPES:
            used = set()
            for number in range(seeds_per_type):
                source = docs[(number * 7 + TYPES.index(kind) * 13) % len(docs)]
                query = " ".join(THEMES[source.metadata.area]) + " therefore held because"
                paragraph = best_paragraph(source, query)
                contexts = [excerpt(paragraph, limit, query)]
                source_ids = [source.metadata.doc_id]
                citation_link = None
                if kind == "multi_document_comparison":
                    theme = THEMES[source.metadata.area][number % len(THEMES[source.metadata.area])]
                    ranked = sorted(
                        [
                            d
                            for d in docs
                            if d.metadata.area == source.metadata.area and d != source
                        ],
                        key=lambda d: (
                            -sum(theme in p.text.lower() for p in d.paragraphs),
                            d.metadata.doc_id,
                        ),
                    )
                    target = next((d for d in ranked if d.metadata.doc_id not in used), ranked[0])
                    used.update((source.metadata.doc_id, target.metadata.doc_id))
                    contexts = [
                        excerpt(best_paragraph(d, theme), limit // 2, theme)
                        for d in (source, target)
                    ]
                    source_ids.append(target.metadata.doc_id)
                elif kind == "citation_tracing":
                    source_id, target_id = pairs[number]
                    source, target = corpus.documents[source_id], corpus.documents[target_id]
                    link = next(
                        candidate
                        for candidate in links
                        if candidate.source_doc_id == source_id
                        and candidate.target_doc_id == target_id
                    )
                    citing = corpus.paragraphs[link.source_para_id]
                    target_para = best_paragraph(target, citing.text)
                    contexts = [
                        excerpt(citing, limit // 2, " ".join(link.matched_forms)),
                        excerpt(target_para, limit // 2, citing.text),
                    ]
                    source_ids = [source_id, target_id]
                    citation_link = {
                        "source_para_id": link.source_para_id,
                        "target_doc_id": target_id,
                        "matched_forms": link.matched_forms,
                    }
                result.append(
                    {
                        "id": f"{split}-{kind}-{number + 1:02d}",
                        "type": kind,
                        "split": split,
                        "source_doc_ids": source_ids,
                        "context": contexts,
                        "citation_link": citation_link,
                        "corpus_year_range": [
                            config.data.selection.year_from,
                            config.data.selection.year_to,
                        ],
                        "cases": [
                            {
                                "doc_id": d,
                                "case_name": corpus.documents[d].metadata.case_name,
                                "year": corpus.documents[d].metadata.year,
                                "area": corpus.documents[d].metadata.area,
                                "citations": corpus.documents[d].metadata.citations,
                            }
                            for d in source_ids
                        ],
                        "unanswerable_kind": (
                            "temporal_out_of_scope"
                            if number % 2 == 0
                            else "missing_fact_in_named_case"
                        )
                        if kind == "unanswerable"
                        else None,
                    }
                )
    assert all(partitions[d] == s["split"] for s in result for d in s["source_doc_ids"])
    return result, partitions


def deterministic_flags(draft, seed, corpus, prior_questions):
    flags = []
    key = " ".join(re.findall(r"\w+", draft.question.lower()))
    if key in prior_questions:
        flags.append("duplicate_question")
    tokens = words(draft.question)
    if any(
        len(tokens & old) / max(1, len(tokens | old)) >= 0.88 for old in prior_questions.values()
    ):
        flags.append("near_duplicate_question")
    prior_questions[key] = tokens
    allowed = {p["para_id"]: p["text"] for p in seed["context"]}
    if seed["type"] == "unanswerable":
        if draft.gold_support or draft.evidence:
            flags.append("unanswerable_has_support")
        if seed["unanswerable_kind"] == "temporal_out_of_scope" and not re.search(
            r"\b202[5-9]\b", draft.question
        ):
            flags.append("missing_temporal_scope")
    else:
        if not draft.gold_support or not set(draft.gold_support) <= allowed.keys():
            flags.append("support_not_in_supplied_context")
        if len(draft.evidence) != len(draft.gold_answer_points):
            flags.append("missing_point_evidence")
        for evidence in draft.evidence:
            if evidence.para_id not in draft.gold_support or evidence.quote not in allowed.get(
                evidence.para_id, ""
            ):
                flags.append("quote_not_verbatim")
        documents = {
            corpus.paragraphs[p].doc_id for p in draft.gold_support if p in corpus.paragraphs
        }
        if seed["type"] in ("multi_document_comparison", "citation_tracing") and documents != set(
            seed["source_doc_ids"]
        ):
            flags.append("both_documents_required")
    if len(draft.gold_support) != len(set(draft.gold_support)):
        flags.append("duplicate_support_id")
    return sorted(set(flags))


def plan_stats(plan):
    return dict(Counter(f"{s['split']}:{s['type']}" for s in plan))


def seed_payload(seeds):
    # Keep model input separate from the hidden intended split.
    return json_text([{k: v for k, v in s.items() if k != "split"} for s in seeds])
