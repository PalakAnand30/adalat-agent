"""Real checkpoint logic with synthetic sources and zero network/model inference."""

import csv
import json
from types import SimpleNamespace

import pytest

from adalat_agent.config import load_configs
from adalat_agent.data.io import json_text, sha256_file, write_json
from adalat_agent.data.schemas import Document, Paragraph
from adalat_agent.schemas import ModelResponse, TokenUsage
from adalat_agent.testset.contracts import Draft, check_schema, draft_schema
from adalat_agent.testset.review import FIELDS, import_review, read_rows
from adalat_agent.testset.sampling import deterministic_flags, make_plan
from adalat_agent.testset.workflow import generate


@pytest.fixture
def generation(tmp_path, metadata, monkeypatch):
    config = load_configs()
    config.eval.testset.dev_size = config.eval.testset.test_size = 4
    documents = {}
    for number in range(48):
        doc_id = f"case-{number:02d}"
        text = (
            "The Court held that prolonged delay justified bail and protected personal liberty. "
            "Income and disability determine the compensation multiplier and future prospects. "
        )
        document = Document(
            metadata=metadata.model_copy(
                update={
                    "doc_id": doc_id,
                    "case_name": f"Example {number} v State",
                    "year": 2020,
                    "area": "bail_personal_liberty"
                    if number % 2
                    else "motor_accident_compensation",
                }
            ),
            source_sha256="0" * 64,
            parser_version="fixture",
            processing_fingerprint="fixture",
            page_count=1,
            body_marker_found=True,
            segmentation="numbered",
            paragraphs=[
                Paragraph(
                    doc_id=doc_id,
                    para_id=doc_id + "#p1",
                    number=1,
                    text=text,
                    page_start=1,
                    page_end=1,
                )
            ],
        )
        documents[doc_id] = document
    links = [
        SimpleNamespace(
            source_doc_id=a, target_doc_id=b, source_para_id=a + "#p1", matched_forms=["Example"]
        )
        for a in documents
        for b in documents
        if a != b
    ]
    paragraphs = {p.para_id: p for d in documents.values() for p in d.paragraphs}

    class Retriever:
        dense = SimpleNamespace(encoder=SimpleNamespace(close=lambda: None))

        def search(self, request, mode):
            assert mode == "hybrid"
            return [
                SimpleNamespace(
                    para_id="case-00#p1", doc_id="case-00", score=1.0, case_name="Example 0 v State"
                )
            ]

    corpus = SimpleNamespace(
        documents=documents, paragraphs=paragraphs, links=links, retriever=Retriever()
    )
    processed = tmp_path / config.data.paths.processed
    processed.mkdir(parents=True)
    (processed / "documents.jsonl").write_text("fixture corpus\n")
    (processed / "citation_links.jsonl").write_text("fixture links\n")
    write_json(
        tmp_path / config.eval.manifest_path,
        {"test_set": {"sha256": None}, "human_checkpoints": {"testset_review": "pending"}},
    )
    monkeypatch.setattr(
        "adalat_agent.testset.workflow.CorpusTools.from_project",
        lambda root, config: (corpus, {"generation": "fixture"}),
    )
    monkeypatch.setattr(
        "adalat_agent.testset.workflow.runtime_provenance",
        lambda root: {"git_commit": "fixture", "git_dirty": False},
    )

    class Client:
        def __init__(self, model, cache, ledger, **kwargs):
            self.config, self.ledger = model, ledger

        def prepare(self):
            return {"backend": "fixture", "model_id": "synthetic-drafting"}

        def prompt_bound(self, messages, tools):
            from adalat_agent.models.budget import prompt_token_upper_bound

            return prompt_token_upper_bound([m.model_dump() for m in messages], tools)

        def complete_structured(self, messages, schema, **kwargs):
            payload = json.loads(messages[-1].content)
            if "seeds" in payload:
                rows = []
                for seed in payload["seeds"]:
                    answerable = seed["type"] != "unanswerable"
                    context = seed["context"]
                    for index in (1,):
                        rows.append(
                            {
                                "seed_id": seed["id"],
                                "question": (
                                    f"For {seed['id']}, what is issue {index} "
                                    "in 2025 and what was its reason?"
                                ),
                                "gold_answer_points": [
                                    "Delay justified bail.",
                                    "Liberty was protected.",
                                ],
                                "gold_support": [p["para_id"] for p in context]
                                if answerable
                                else [],
                                "evidence": [
                                    {
                                        "para_id": context[i % len(context)]["para_id"],
                                        "quote": context[i % len(context)]["text"][:60],
                                    }
                                    for i in range(2)
                                ]
                                if answerable
                                else [],
                                "audit_query": "A missing fact in the named judgment",
                            }
                        )
                result = {"candidates": rows}
            else:
                result = {
                    "checks": [
                        {
                            "id": r["id"],
                            "points_supported": [True, True],
                            "question_matches_evidence": True,
                            "counter_evidence_found": False,
                            "reason": "Synthetic checker, never human verification.",
                        }
                        for r in payload["candidates"]
                    ]
                }
            self.ledger.known_charges += 0.0001
            return ModelResponse(
                message={"role": "assistant", "content": json_text(result)},
                usage=TokenUsage(input_tokens=0, output_tokens=0, source="fixture"),
                model_id="synthetic-drafting",
                revision="fixture",
                latency_seconds=0,
                original_latency_seconds=0,
                nominal_cost_usd=0.0001,
                charged_cost_usd=0.0001,
            )

        http = SimpleNamespace(close=lambda: None)

    monkeypatch.setattr("adalat_agent.testset.workflow.HTTPModelClient", Client)
    monkeypatch.setattr("adalat_agent.testset.workflow.close_resources", lambda *args: None)
    return tmp_path, config, corpus


def save_review(root, rows, done=True):
    path = root / "review" / ("testset_review_done.csv" if done else "testset_review.csv")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def complete_reviews(root):
    rows = read_rows(root / "review/testset_review.csv")
    for row in rows:
        row.update(
            decision="edit",
            support_confirmed="yes",
            unanswerable_confirmed="yes",
            reviewer="Synthetic reviewer",
            review_notes="Confirmed synthetic fixtures.",
        )
    save_review(root, rows)
    return rows


def test_sampling_is_fixed_and_source_disjoint(generation):
    _, config, corpus = generation
    first, partitions = make_plan(corpus, config, {"case-00"})
    assert first == make_plan(corpus, config, {"case-00"})[0]
    assert len(first) == 16 and partitions["case-00"] == "dev"
    dev = {d for s in first if s["split"] == "dev" for d in s["source_doc_ids"]}
    test = {d for s in first if s["split"] == "test" for d in s["source_doc_ids"]}
    assert not dev & test
    assert all(
        p["text"] == corpus.paragraphs[p["para_id"]].text[p["start_char"] : p["end_char"]]
        for seed in first
        for p in seed["context"]
    )


def test_transport_schema_requires_complete_batches():
    schema = draft_schema([{"id": "source-a"}, {"id": "source-b"}])
    array = schema["properties"]["candidates"]
    assert array["minItems"] == array["maxItems"] == 2
    assert schema["$defs"]["Draft"]["properties"]["seed_id"]["enum"] == ["source-a", "source-b"]
    positive = schema["$defs"]["Draft"]["properties"]
    assert positive["gold_support"]["minItems"] == 1 and positive["evidence"]["minItems"] == 2
    negative = draft_schema([{"id": "negative", "type": "unanswerable"}])
    fields = negative["$defs"]["Draft"]["properties"]
    assert fields["gold_support"]["maxItems"] == fields["evidence"]["maxItems"] == 0
    checker = check_schema({"candidate-a", "candidate-b"})
    assert checker["properties"]["checks"]["minItems"] == 2
    assert checker["$defs"]["SupportCheck"]["properties"]["id"]["enum"] == [
        "candidate-a",
        "candidate-b",
    ]


def test_resume_preserves_review_edits_and_never_auto_verifies(generation):
    root, config, corpus = generation
    partial = generate(root, config, confirm=True, max_calls=2)
    assert partial["status"] == "partial"
    rows = read_rows(root / "review/testset_review.csv")
    rows[0]["review_notes"] = "My review work must survive resumption."
    save_review(root, rows, done=False)
    final = generate(root, config, confirm=True, resume=partial["run_id"])
    assert final["status"] == "awaiting_human_review"
    assert final["candidate_count"] == final["checked_count"] == 16
    assert final["known_charges_usd"] > partial["known_charges_usd"]
    assert (
        read_rows(root / "review/testset_review.csv")[0]["review_notes"] == rows[0]["review_notes"]
    )
    assert not (root / config.eval.testset.test_path).exists()
    assert json.loads((root / config.eval.manifest_path).read_text())["test_set"]["sha256"] is None
    with pytest.raises(ValueError, match="human checkpoint"):
        import_review(root, config, corpus)
    assert "Every item is UNVERIFIED" in (root / "review/testset_review.md").read_text()


def test_only_completed_review_freezes_balanced_splits(generation):
    root, config, corpus = generation
    generate(root, config, confirm=True)
    complete_reviews(root)
    manifest = import_review(root, config, corpus)
    assert manifest["test_set"]["sha256"] == sha256_file(root / config.eval.testset.test_path)
    assert manifest["human_checkpoints"]["testset_review"]["status"] == "completed"
    assert manifest["testset_review"]["human_verified"] is True
    for split, path in (
        ("dev", config.eval.testset.dev_path),
        ("test", config.eval.testset.test_path),
    ):
        rows = [json.loads(line) for line in (root / path).read_text().splitlines()]
        assert len(rows) == 4 and all(r["verified"] and r["split"] == split for r in rows)
        assert all(r["verification_method"] == "human" for r in rows)
        assert len({r["type"] for r in rows}) == 4
    with pytest.raises(ValueError, match="already frozen"):
        import_review(root, config, corpus)


def test_ai_review_requires_opt_in_and_preserves_human_checkpoint(generation):
    root, config, corpus = generation
    generate(root, config, confirm=True)
    rows = complete_reviews(root)
    for row in rows:
        row["review_method"] = "ai"
        row["reviewer"] = "Synthetic AI reviewer"
    save_review(root, rows)
    with pytest.raises(ValueError, match="Review method mismatch"):
        import_review(root, config, corpus)
    assert not (root / config.eval.testset.test_path).exists()
    manifest = import_review(root, config, corpus, review_method="ai")
    assert manifest["testset_review"]["review_method"] == "ai"
    assert manifest["testset_review"]["human_verified"] is False
    assert manifest["human_checkpoints"]["testset_review"]["status"] == "replaced_by_ai_review"
    assert manifest["test_set"]["verification_method"] == "ai"
    for path in (config.eval.testset.dev_path, config.eval.testset.test_path):
        items = [json.loads(line) for line in (root / path).read_text().splitlines()]
        assert all(r["verified"] and r["verification_method"] == "ai" for r in items)


@pytest.mark.parametrize("problem", ["pending_confirmation", "mixed_methods"])
def test_ai_review_keeps_evidence_confirmation_and_method_guards(generation, problem):
    root, config, corpus = generation
    generate(root, config, confirm=True)
    rows = complete_reviews(root)
    for row in rows:
        row["review_method"] = "ai"
    if problem == "pending_confirmation":
        rows[0]["support_confirmed"] = "pending"
        rows[0]["unanswerable_confirmed"] = "pending"
    else:
        rows[0]["review_method"] = "human"
    save_review(root, rows)
    with pytest.raises(ValueError):
        import_review(root, config, corpus, review_method="ai")
    assert not (root / config.eval.testset.test_path).exists()
    assert json.loads((root / config.eval.manifest_path).read_text())["test_set"]["sha256"] is None


@pytest.mark.parametrize(
    "problem",
    ["missing_decision", "missing_confirmation", "changed_split", "cross_support", "tamper"],
)
def test_invalid_review_does_not_write_splits(generation, problem):
    root, config, corpus = generation
    run = generate(root, config, confirm=True)
    rows = complete_reviews(root)
    row = next(r for r in rows if r["answerable"] == "true")
    if problem == "missing_decision":
        row["decision"] = ""
    elif problem == "missing_confirmation":
        row["support_confirmed"] = ""
    elif problem == "changed_split":
        row["proposed_split"] = "test" if row["proposed_split"] == "dev" else "dev"
    elif problem == "cross_support":
        partitions = json.loads((root / run["private_dir"] / "partitions.json").read_text())
        other = next(d for d, s in partitions.items() if s != row["proposed_split"])
        row["gold_support"] = json_text([other + "#p1"])
    else:
        with (root / run["private_dir"] / "candidates.jsonl").open("a") as handle:
            handle.write("{}\n")
    save_review(root, rows)
    with pytest.raises(ValueError):
        import_review(root, config, corpus)
    assert not (root / config.eval.testset.test_path).exists()


def test_quote_and_duplicate_filters_reject_unsupported_drafts(generation):
    _, config, corpus = generation
    seed = make_plan(corpus, config)[0][0]
    draft = Draft(
        seed_id=seed["id"],
        question="What reason did the Court give for prolonged delay?",
        gold_answer_points=["One point", "Another point"],
        gold_support=["missing#p1"],
        evidence=[{"para_id": "missing#p1", "quote": "An invented quote that is absent."}],
        audit_query="prolonged delay bail",
    )
    prior = {}
    assert "quote_not_verbatim" in deterministic_flags(draft, seed, corpus, prior)
    assert "duplicate_question" in deterministic_flags(draft, seed, corpus, prior)
