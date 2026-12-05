"""Bounded, cached synthetic dev generation after an explicit cost approval."""

import json
import os
from collections import Counter
from pathlib import Path

import httpx

from adalat_agent.config import load_configs
from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.eval.ledger import PersistentCostLedger, append_jsonl, ledger_state, read_jsonl
from adalat_agent.models.budget import BudgetExceeded
from adalat_agent.models.cache import ResponseCache
from adalat_agent.models.client import HTTPModelClient, ModelError, load_env_file
from adalat_agent.reporting.documentation_audit import protect_baseline
from adalat_agent.retrieval.investigation import (
    DIRECTORY,
    MAX_JACCARD,
    OUTPUT_TOKENS,
    SEED,
    TARGET,
    SyntheticQuery,
    jaccard,
    messages,
)


class ApprovedRequestLimit(ValueError):
    pass


class CountedHTTP(httpx.Client):
    """Count POSTs durably, including rejected retries, within the approved limit."""

    def __init__(self, counter, maximum, **kwargs):
        super().__init__(**kwargs)
        self.counter, self.maximum = counter, maximum

    def post(self, *args, **kwargs):
        current = json.loads(self.counter.read_text()) if self.counter.exists() else {"posts": 0}
        if current["posts"] >= self.maximum:
            raise ApprovedRequestLimit("Approved POST request limit reached")
        current["posts"] += 1
        write_json(self.counter, current)
        return super().post(*args, **kwargs)


def acceptance(candidate, value):
    if not value.usable:
        return False, "model_marked_unusable", None
    count = len(value.question.split())
    if not 12 <= count <= 45:
        return False, "question_length", None
    if not value.answer.strip() or not value.evidence_quote.strip():
        return False, "missing_answer_or_evidence", None
    if value.evidence_quote not in candidate["text"]:
        return False, "non_verbatim_evidence", None
    score = jaccard(value.question, candidate["text"])
    if score > MAX_JACCARD:
        return False, "lexical_overlap", score
    return True, "accepted", score


def restore_quote(candidate, value):
    """Restore only whitespace differences; never alter substantive characters."""
    quote, text = value.evidence_quote, candidate["text"]
    if not quote.strip() or quote in text:
        return value, False
    positions = [i for i, c in enumerate(text) if not c.isspace()]
    compact, requested = "".join(text[i] for i in positions), "".join(quote.split())
    start = compact.find(requested)
    if start < 0:
        return value, False
    original = text[positions[start] : positions[start + len(requested) - 1] + 1]
    return value.model_copy(update={"evidence_quote": original}), True


def screen(root):
    """Recheck cached drafts using a non-semantic whitespace restoration rule."""
    directory = root / DIRECTORY
    plan = {r["id"]: r for r in read_jsonl(directory / "candidate_plan.jsonl")}
    counts, reasons = Counter(), Counter()
    synthetic, repairs = [], []
    for row in read_jsonl(directory / "generation_attempts.jsonl"):
        if "output" not in row:
            continue
        source = plan[row["candidate_id"]]
        value, repaired = restore_quote(source, SyntheticQuery.model_validate(row["output"]))
        okay, reason, overlap = acceptance(source, value)
        reasons[reason] += 1
        if not okay or counts[row["area"]] >= TARGET // 2:
            continue
        counts[row["area"]] += 1
        if repaired:
            repairs.append(
                {
                    "candidate_id": source["id"],
                    "rule": "whitespace-only exact source-span restoration",
                }
            )
        synthetic.append(
            {
                "id": source["id"],
                "cohort": "synthetic",
                "question": value.question,
                "gold_support": [source["para_id"]],
                "answerable": True,
                "type": "synthetic_retrieval",
                "answer": value.answer,
                "evidence_quote": value.evidence_quote,
                "lexical_jaccard": overlap,
                "area": row["area"],
                "evidence_whitespace_restored": repaired,
            }
        )
    write_jsonl(directory / "synthetic.jsonl", synthetic)
    write_jsonl(directory / "queries.jsonl", read_jsonl(directory / "real_dev.jsonl") + synthetic)
    result = {
        "status": "complete" if len(synthetic) == TARGET else "additional_queries_needed",
        "accepted_queries": len(synthetic),
        "target": TARGET,
        "by_area": dict(counts),
        "screening_outcomes": dict(reasons),
        "format_repairs": repairs,
        "query_text_changed_by_repair": False,
        "max_jaccard": MAX_JACCARD,
        "source_records_preserved": True,
        "queries_sha256": sha256_file(directory / "queries.jsonl"),
    }
    write_json(directory / "screened_status.json", result)
    if result["status"].startswith("complete"):
        write_json(
            directory / "queries_manifest.json",
            {
                "sha256": result["queries_sha256"],
                "generation_attempts_sha256": sha256_file(directory / "generation_attempts.jsonl"),
                "policy_sha256": sha256_file(directory / "policy.json"),
                "screening": "Whitespace-only proof restoration; Jaccard/length rules unchanged",
            },
        )
    return result


def generate(root, *, confirm=False, env_file=None, preflight_name="generation_preflight.json"):
    directory = root / DIRECTORY
    if Path(preflight_name).name != preflight_name:
        raise ValueError("Preflight must name a saved file in the retrieval-dev directory")
    preflight = json.loads((directory / preflight_name).read_text())
    print(json.dumps(preflight, indent=2), flush=True)
    if not confirm:
        raise ValueError("Explicit cost approval and --confirm are required before API calls")
    protect_baseline(root)
    if sha256_file(directory / "candidate_plan.jsonl") != preflight["plan_sha256"]:
        raise ValueError("Approved candidate plan changed")
    append_jsonl(
        directory / "generation_authorizations.jsonl",
        {
            "authorization": "Owner answered Run it to the saved synthetic-query preflight",
            "scope": "synthetic retrieval-dev generation only",
            "plan_sha256": preflight["plan_sha256"],
            "max_posts_including_retries": preflight["max_requests"],
            "approved_cost_bound_usd": preflight["api_cost_upper_bound_usd"],
            "end_to_end_dev_inference_authorized": False,
            "test_inference_authorized": False,
        },
    )
    if not (directory / "request_counter.json").exists():
        write_json(directory / "request_counter.json", {"posts": 0})
    config = load_configs(root / "configs")
    load_env_file(env_file)
    keys = [k for k in (config.models.large.api_key_env, "GROQ_API_KEY") if os.environ.get(k)]
    keys = list(dict.fromkeys(keys))
    if not keys:
        raise ValueError("Configure the existing API key environment variables")
    plan = read_jsonl(directory / "candidate_plan.jsonl")
    completed = read_jsonl(directory / "generation_attempts.jsonl")
    seen = {r["candidate_id"] for r in completed}
    ledger = PersistentCostLedger(root / "results/v1_1/cost_ledger.jsonl", 5)
    initial = (
        json.loads((directory / "generation_initial_budget.json").read_text())
        if (directory / "generation_initial_budget.json").exists()
        else {"known_usd": ledger.known_charges, "uncertain_usd": ledger.uncertain_liability}
    )
    write_json(directory / "generation_initial_budget.json", initial)
    generation_cap = (
        initial["known_usd"] + initial["uncertain_usd"] + preflight["api_cost_upper_bound_usd"]
    )
    ledger.max_cost_usd = min(5, preflight.get("generation_cost_ceiling_usd", generation_cap))
    cache = ResponseCache(root / "results/v1_1/cache/responses")
    clients = []
    for key in keys:
        model = config.models.large.model_copy(update={"api_key_env": key})
        http = CountedHTTP(
            directory / "request_counter.json",
            preflight["max_requests"],
            timeout=model.request_timeout_seconds,
            trust_env=False,
        )
        clients.append(HTTPModelClient(model, cache, ledger, http=http))
    counts = Counter(screen(root)["by_area"]) if completed else Counter()
    status = "in_progress"
    try:
        for candidate in plan:
            if sum(counts.values()) >= TARGET:
                status = "complete"
                break
            if candidate["id"] in seen or counts[candidate["area"]] >= TARGET // 2:
                continue
            calls = (
                json.loads((directory / "request_counter.json").read_text())["posts"]
                if (directory / "request_counter.json").exists()
                else 0
            )
            if calls >= preflight["max_requests"]:
                status = "approved_request_limit"
                break
            ledger.context = {
                "phase": "B",
                "task": "synthetic_retrieval_dev",
                "candidate_id": candidate["id"],
            }
            client = clients[len(completed) % len(clients)]
            row = {"candidate_id": candidate["id"], "area": candidate["area"], "accepted": False}
            try:
                response = client.complete_structured(
                    messages(candidate),
                    SyntheticQuery.model_json_schema(),
                    max_output_tokens=OUTPUT_TOKENS,
                    seed=SEED,
                    temperature=0,
                )
                row["response"] = response.model_dump()
                value = SyntheticQuery.model_validate_json(response.message.content)
                value, repaired = restore_quote(candidate, value)
                row["evidence_whitespace_restored"] = repaired
                okay, reason, overlap = acceptance(candidate, value)
                row.update(
                    accepted=okay,
                    reason=reason,
                    lexical_jaccard=overlap,
                    output=value.model_dump(),
                    response=response.model_dump(),
                )
                if okay:
                    counts[candidate["area"]] += 1
            except ApprovedRequestLimit:
                if ledger.current:
                    reserved = ledger_state(ledger.path)[2][ledger.current]
                    ledger.failed(reserved, definitely_rejected=True)
                row.update(reason="approved_request_limit")
                status = "approved_request_limit"
            except BudgetExceeded as exc:
                row.update(reason="cost_limit", error=str(exc))
                status = "cost_limit"
            except (ModelError, ValueError) as exc:
                row.update(reason="request_or_validation_error", error=str(exc))
            append_jsonl(directory / "generation_attempts.jsonl", row)
            completed.append(row)
            print(
                f"Synthetic retrieval-dev: accepted {sum(counts.values())}/{TARGET}; "
                f"POSTs {json.loads((directory / 'request_counter.json').read_text())['posts']}; "
                f"known ${ledger.known_charges:.6f}",
                flush=True,
            )
            if status in ("approved_request_limit", "cost_limit"):
                break
        if sum(counts.values()) >= TARGET:
            status = "complete"
        elif status == "in_progress":
            status = "candidate_plan_exhausted"
    finally:
        for client in clients:
            client.http.close()
    screened = screen(root)
    result = {
        "status": status,
        "accepted_queries": screened["accepted_queries"],
        "target": TARGET,
        "by_area": screened["by_area"],
        "known_api_usd": ledger.known_charges,
        "uncertain_api_usd": ledger.uncertain_liability,
        "sprint_cap_usd": 5,
        "post_requests": json.loads((directory / "request_counter.json").read_text())["posts"],
        "queries_sha256": sha256_file(directory / "queries.jsonl"),
    }
    write_json(directory / "generation_status.json", result)
    return {
        **result,
        "screened_status": screened["status"],
        "screened_accepted_queries": screened["accepted_queries"],
    }
