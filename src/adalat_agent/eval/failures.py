"""Primary failure labels from terminal traces, then explicit AI adjudication.

These are diagnostic attributions, not experimentally established causes. Gold
paragraph discovery is strict: alternate valid evidence can be missed by it.
"""

import csv
import json
from typing import Literal

from pydantic import Field

from adalat_agent.retrieval.provenance import content_hash
from adalat_agent.schemas import Contract

CAUSES = (
    "retrieval_miss",
    "reading_miss",
    "reasoning_error",
    "citation_error",
    "unsupported_claim",
    "wrong_abstention",
    "budget_exhausted",
    "tool_error",
)
Cause = Literal[
    "retrieval_miss",
    "reading_miss",
    "reasoning_error",
    "citation_error",
    "unsupported_claim",
    "wrong_abstention",
    "budget_exhausted",
    "tool_error",
]
POLICY = "primary-failure-v1"


class Adjudication(Contract):
    primary_cause: Cause
    review_method: Literal["ai"]
    reviewer: str = Field(min_length=1)
    review_notes: str = Field(min_length=15)
    evidence_quotes: list[str] = Field(min_length=1, max_length=3)
    benchmark_or_judge_issue: bool = False


def failure_signals(item, prediction, score):
    gold = set(item.gold_support)
    retrieved = gold & set(prediction.retrieved_para_ids)
    read = gold & set(prediction.read_para_ids)
    return {
        "incomplete_answer": score["correctness"] < 1,
        "unfaithful_answer": score["faithfulness"] is not None and score["faithfulness"] < 1,
        "abstention_mismatch": prediction.final.abstain == item.answerable,
        "terminal_failure": prediction.status != "finished",
        "retrieved_gold": sorted(retrieved),
        "read_gold": sorted(read),
        "encountered_gold": sorted(retrieved | read),
        "missing_gold": sorted(gold - retrieved - read),
        "retrieved_not_read": sorted(retrieved - read),
        "gold_citation_mismatch": set(prediction.final.citations) != gold,
    }


def automatic_label(item, prediction, score):
    signals = failure_signals(item, prediction, score)
    failed = any(
        signals[k]
        for k in (
            "incomplete_answer",
            "unfaithful_answer",
            "abstention_mismatch",
            "terminal_failure",
        )
    )
    label, reason = None, "No correctness, faithfulness, abstention or terminal failure."
    if failed:
        if prediction.status == "budget_exhausted":
            label, reason = "budget_exhausted", "Terminal generation status is budget_exhausted."
        elif prediction.status != "finished":
            label, reason = (
                "tool_error",
                "Terminal execution/validation error prevented completion.",
            )
        elif not item.answerable and not prediction.final.abstain:
            label, reason = "wrong_abstention", "Unanswerable item did not set abstain=true."
        elif (
            item.answerable
            and score["correctness"] == 1
            and signals["unfaithful_answer"]
            and signals["gold_citation_mismatch"]
        ):
            label, reason = (
                "citation_error",
                (
                    "All gold points covered, but the judge found unsupported claims and "
                    "the citation list differs from gold. Alternate evidence remains a caveat."
                ),
            )
        elif item.answerable and not signals["encountered_gold"]:
            label, reason = (
                "retrieval_miss",
                ("No gold paragraph ID appeared in visible search results or read results."),
            )
        elif item.answerable and signals["retrieved_not_read"]:
            label, reason = (
                "reading_miss",
                (
                    "At least one visible gold search result was never exposed by read_document. "
                    "Search snippets may still contain evidence; this is a diagnostic rule."
                ),
            )
        elif item.answerable and prediction.final.abstain:
            label, reason = "wrong_abstention", "Abstained after encountering gold in read results."
    return {
        "failed": failed,
        "primary_cause": label,
        "method": "trace_rule" if label else ("ai_review_required" if failed else "not_failed"),
        "rationale": reason if not failed or label else "Needs semantic failure adjudication.",
        "signals": signals,
    }


def public_steps(events):
    """Export actions and exposure metadata, never model requests or hidden reasoning."""
    result = []
    for event in events:
        kind, data = event["kind"], event["data"]
        row = {"sequence": event["sequence"], "kind": kind}
        if kind == "tool_call":
            row.update(name=data["name"], arguments=data["arguments"])
        elif kind in ("tool_result", "retrieval_context"):
            row.update(
                name=data.get("name", "baseline_retrieval"),
                visible_para_ids=data.get("visible_para_ids", []),
                truncated=data.get("truncated", False),
            )
        elif kind in ("budget", "validation_error", "tool_error"):
            row["details"] = {
                k: v
                for k, v in data.items()
                if k in ("reason", "error", "message", "forced_finish", "name")
            }
        else:
            continue
        result.append(row)
    return result


def review_context(identifier, item, prediction, score, paragraphs, events):
    return {
        "key": identifier,
        "split": item.split,
        "system": prediction.system_id,
        "type": item.type,
        "question": item.question,
        "gold_points": item.gold_answer_points,
        "gold_paragraphs": {p: paragraphs[p] for p in item.gold_support},
        "answer": prediction.final.answer,
        "abstain_reason": prediction.final.abstain_reason,
        "abstain": prediction.final.abstain,
        "cited_paragraphs": {
            p: paragraphs[p] for p in prediction.final.citations if p in paragraphs
        },
        "judge_points": score["points"],
        "judge_claims": score["claims"],
        "judge_support": score["factual_support"],
        "signals": failure_signals(item, prediction, score),
        "trace_steps": public_steps(events),
        "trace_path": prediction.trace_path,
    }


def export_review(path, contexts):
    fields = [
        "key",
        "context_sha256",
        "context",
        "primary_cause",
        "review_method",
        "reviewer",
        "review_notes",
        "evidence_quotes",
        "benchmark_or_judge_issue",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "key": key,
            "context_sha256": content_hash(value),
            "context": json.dumps(value, ensure_ascii=False),
        }
        for key, value in sorted(contexts.items())
    ]
    if path.exists():
        with path.open(newline="", encoding="utf-8") as handle:
            old = list(csv.DictReader(handle))
        if [{k: r[k] for k in ("key", "context_sha256", "context")} for r in old] != rows:
            raise ValueError(
                "Existing failure review context differs; preserve it before a new run"
            )
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def import_review(path, contexts):
    if not contexts:
        return {}
    if not path.exists():
        raise ValueError("AI failure adjudication is pending: review/failure_review_done.csv")
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != len(contexts) or {r["key"] for r in rows} != set(contexts):
        raise ValueError("AI failure review must contain every residual case exactly once")
    result = {}
    for row in rows:
        context = contexts[row["key"]]
        if row["context_sha256"] != content_hash(context) or json.loads(row["context"]) != context:
            raise ValueError("Failure review context changed")
        review = Adjudication.model_validate(
            {
                k: json.loads(row.get(k, "false"))
                if k in ("evidence_quotes", "benchmark_or_judge_issue")
                else row[k]
                for k in Adjudication.model_fields
            }
        )
        sources = [context["answer"], context["abstain_reason"] or ""]
        sources += context["gold_points"] + list(context["gold_paragraphs"].values())
        sources += list(context["cited_paragraphs"].values())
        for quote in review.evidence_quotes:
            if not quote.strip() or len(quote) > 240 or not any(quote in s for s in sources):
                raise ValueError("AI review needs short verbatim evidence from the saved context")
        result[row["key"]] = review.model_dump()
    return result
