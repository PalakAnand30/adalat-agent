"""Resumable generation, screening, and export; never crosses the human gate."""

import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from adalat_agent.agent.trace import TraceWriter
from adalat_agent.agent.workflow import close_resources
from adalat_agent.data.io import json_text, sha256_file, write_json, write_jsonl
from adalat_agent.models.budget import CostLedger, prompt_token_upper_bound
from adalat_agent.models.cache import ResponseCache
from adalat_agent.models.client import HTTPModelClient, ModelError, load_env_file
from adalat_agent.retrieval.provenance import content_hash, runtime_provenance
from adalat_agent.retrieval.schemas import SearchQuery
from adalat_agent.tools.runtime import CorpusTools

from .contracts import CheckBatch, DraftBatch, check_schema, draft_schema
from .prompts import check_messages, draft_messages
from .review import export_review
from .sampling import deterministic_flags, excerpt, make_plan, plan_stats, words


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def append(path, row):
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json_text(row) + "\n")


def code_hashes(root):
    return {
        str(p.relative_to(root)): sha256_file(p)
        for p in sorted((root / "src/adalat_agent").rglob("*.py"))
    }


def smoke_documents(root):
    touched = set()
    for path in (root / "results/phase3_smoke/live").glob("*/predictions.jsonl"):
        for row in read_jsonl(path):
            for field in ("retrieved_para_ids", "read_para_ids", "exposed_para_ids"):
                touched.update(p.split("#p")[0] for p in row.get(field, []))
    return touched


def batches(plan, config):
    limit = config.models.large.max_input_tokens or config.models.large.context_window
    maximum = config.eval.testset.generation.max_seeds_per_batch
    result = []
    for seed in plan:
        if (
            result
            and len(result[-1]) < maximum
            and result[-1][0]["type"] == seed["type"]
            and result[-1][0]["split"] == seed["split"]
        ):
            proposed = result[-1] + [seed]
            if (
                prompt_token_upper_bound([m.model_dump() for m in draft_messages(proposed)], [])
                <= limit
            ):
                result[-1] = proposed
                continue
        if prompt_token_upper_bound([m.model_dump() for m in draft_messages([seed])], []) > limit:
            raise ValueError(f"Seed does not fit input admission cap: {seed['id']}")
        result.append([seed])
    return result


class GenerationStopped(ValueError):
    pass


def screening_records(batch, candidates, retrieved):
    originals = {r["id"]: r for r in candidates}
    if {r.id for r in batch.checks} != set(originals) or len(batch.checks) != len(originals):
        raise GenerationStopped("Checker IDs do not match candidates")
    records = []
    for check in batch.checks:
        row = originals[check.id]
        flags = []
        if len(check.points_supported) != len(row["gold_answer_points"]) or not all(
            check.points_supported
        ):
            flags.append("unsupported_answer_points")
        if not check.question_matches_evidence:
            flags.append("question_evidence_mismatch")
        if check.counter_evidence_found:
            flags.append("unanswerable_counter_evidence")
        records.append(
            {**check.model_dump(), "flags": flags, "retrieval": retrieved.get(check.id, [])}
        )
    return records


def generate(
    root, config, *, confirm=False, env_file=None, resume=None, max_calls=None, use_cache=True
):
    if (root / config.eval.checkpoints.testset_review).exists():
        raise ValueError(
            "Completed human review exists. Use import-testset-review; do not regenerate."
        )
    global_manifest = json.loads((root / config.eval.manifest_path).read_text())
    if global_manifest["test_set"]["sha256"] is not None:
        raise ValueError("The test set is frozen. Generation is closed.")
    gen = config.eval.testset.generation
    if config.models.large.tool_protocol != "json":
        raise ValueError("Candidate generation uses structured JSON; select JSON model protocol")
    corpus, index = CorpusTools.from_project(root, config)
    client = None
    try:
        provenance = runtime_provenance(root)
        fingerprint = {
            "config": content_hash(config.model_dump()),
            "code": code_hashes(root),
            "corpus": sha256_file(root / config.data.paths.processed / "documents.jsonl"),
            "links": sha256_file(root / config.data.paths.processed / "citation_links.jsonl"),
        }
        if resume:
            if Path(resume).name != resume:
                raise ValueError("Resume expects a run ID, not a path")
            manifest_path = root / "results/testset_generation" / resume / "manifest.json"
            run = json.loads(manifest_path.read_text())
            if run["fingerprint"] != fingerprint:
                raise ValueError(
                    "Generation code, configuration or corpus changed; cannot mix a resumed run"
                )
            private = root / run["private_dir"]
            for name, digest in run["artifacts"].items():
                if sha256_file(private / name) != digest:
                    raise ValueError("A saved generation artifact changed")
            for name, digest in run.get("traces_sha256", {}).items():
                if sha256_file(root / name) != digest:
                    raise ValueError("A saved generation trace changed")
            if run["status"] == "running":
                raise ValueError("Run lacks a durable stopping checkpoint; inspect artifacts first")
            plan = read_jsonl(private / "plan.jsonl")
        else:
            if (root / "review/testset_review.csv").exists():
                raise ValueError(
                    "Existing review found. Resume its generation run; never overwrite review work."
                )
            plan, partitions = make_plan(corpus, config, smoke_documents(root))
            run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
            private = root / "data/testset/generation" / run_id
            manifest_path = root / "results/testset_generation" / run_id / "manifest.json"
            run = {
                "run_id": run_id,
                "manifest_path": str(manifest_path.relative_to(root)),
                "private_dir": str(private.relative_to(root)),
                "fingerprint": fingerprint,
                "runtime": provenance,
                "config": config.model_dump(),
                "index": index,
                "prompt_version": gen.prompt_version,
                "status": "prepared",
                "plan_counts": plan_stats(plan),
                "known_charges_usd": 0.0,
                "uncertain_cost_liability_usd": 0.0,
            }
        seed_by_id = {s["id"]: s for s in plan}
        groups = batches(plan, config)
        limit = config.models.large.max_input_tokens or config.models.large.context_window
        # Checking may split a seed into individual candidates to fit its input cap.
        draft_calls, check_calls = len(groups), len(plan) * gen.candidates_per_seed
        maximum_input = limit * (draft_calls + check_calls)
        maximum_output = (
            draft_calls * gen.draft_output_tokens + check_calls * gen.check_output_tokens
        )
        prices = config.models.large
        if (
            prices.input_usd_per_million_tokens is None
            or prices.output_usd_per_million_tokens is None
        ):
            raise ValueError("Verified prices are required before generation")
        estimate = {
            "draft_candidates": len(plan) * gen.candidates_per_seed,
            "max_calls": draft_calls + check_calls,
            "max_input_tokens": maximum_input,
            "max_output_tokens": maximum_output,
            "cost_upper_bound_usd": (
                maximum_input * prices.input_usd_per_million_tokens
                + maximum_output * prices.output_usd_per_million_tokens
            )
            / 1_000_000,
        }
        print(
            "Generation preflight (upper bounds, not measured usage): " + json_text(estimate),
            flush=True,
        )
        if not confirm:
            print(
                "No model calls made. Pass --confirm to draft and screen; "
                "manual review remains mandatory."
            )
            return {"status": "not run", "estimate": estimate}
        if not resume:
            private.mkdir(parents=True)
            write_jsonl(private / "plan.jsonl", plan)
            write_json(private / "partitions.json", partitions)
            (private / "candidates.jsonl").touch()
            run["artifacts"] = {
                name: sha256_file(private / name) for name in ("plan.jsonl", "partitions.json")
            }
        run.update(status="running", estimate=estimate)
        write_json(manifest_path, run)
        write_json(
            root / "results/testset_generation/latest.json", {"manifest_path": run["manifest_path"]}
        )
        load_env_file(env_file)
        ledger = CostLedger(config.eval.max_cost_usd)
        ledger.known_charges = run["known_charges_usd"]
        ledger.uncertain_liability = run["uncertain_cost_liability_usd"]
        client = HTTPModelClient(
            config.models.large,
            ResponseCache(root / config.models.cache_dir),
            ledger,
            use_cache=use_cache,
        )
        run["model_identity"] = client.prepare()
        candidates = read_jsonl(private / "candidates.jsonl")
        checked = {r["id"]: r for r in read_jsonl(private / "checks.jsonl")}
        prior = {
            " ".join(re.findall(r"\w+", r["question"].lower())): words(r["question"])
            for r in candidates
        }
        session_calls = 0

        def call(stage, identifiers, messages, schema, output_tokens):
            nonlocal session_calls
            if max_calls is not None and session_calls >= max_calls:
                raise GenerationStopped("Configured call limit reached; resume the same run")
            session_calls += 1
            trace_id = f"{stage}-{len(read_jsonl(private / 'calls.jsonl')) + 1:04d}"
            trace = TraceWriter(
                private / "traces" / (trace_id + ".jsonl"),
                trace_id,
                {
                    "run_id": run["run_id"],
                    "stage": stage,
                    "ids": identifiers,
                    "prompt_version": gen.prompt_version,
                    "runtime_git_commit": provenance["git_commit"],
                },
                root=root,
            )
            trace.write(
                "model_request",
                {
                    "messages": [m.model_dump() for m in messages],
                    "response_schema": schema,
                    "max_output_tokens": output_tokens,
                    "seed": config.eval.seed,
                },
            )
            log = {"stage": stage, "ids": identifiers, "trace_path": trace.label}
            try:
                response = client.complete_structured(
                    messages,
                    schema,
                    max_output_tokens=output_tokens,
                    seed=config.eval.seed,
                    temperature=0.0,
                )
                trace.write("model_response", response.model_dump(mode="json"))
                log.update(
                    status="received",
                    input_tokens=response.usage.input_tokens,
                    output_tokens=response.usage.output_tokens,
                    cache_hit=response.cache_hit,
                )
                return json.loads(response.message.content)
            except (ModelError, ValueError, KeyboardInterrupt) as exc:
                trace.write(
                    "generation_error",
                    {
                        "error_type": type(exc).__name__,
                        "transport_events": getattr(exc, "transport_events", []),
                    },
                )
                log.update(status="error", error_type=type(exc).__name__)
                raise GenerationStopped(
                    f"{stage} stopped: {type(exc).__name__}; see private trace"
                ) from exc
            finally:
                log.update(
                    known_charges_usd=ledger.known_charges,
                    uncertain_cost_liability_usd=ledger.uncertain_liability,
                )
                append(private / "calls.jsonl", log)
                run.update(
                    known_charges_usd=ledger.known_charges,
                    uncertain_cost_liability_usd=ledger.uncertain_liability,
                )
                write_json(manifest_path, run)

        try:
            for group in groups:
                existing = Counter(r["seed_id"] for r in candidates)
                pending = [s for s in group if existing[s["id"]] < gen.candidates_per_seed]
                if pending:
                    draft = DraftBatch.model_validate(
                        call(
                            "draft",
                            [s["id"] for s in pending],
                            draft_messages(pending),
                            draft_schema(pending, gen.candidates_per_seed),
                            gen.draft_output_tokens,
                        )
                    )
                    counts = Counter(r.seed_id for r in draft.candidates)
                    if counts != Counter({s["id"]: gen.candidates_per_seed for s in pending}):
                        raise GenerationStopped(
                            "Draft did not return the requested candidates per seed; "
                            "inspect cached response"
                        )
                    offsets = Counter()
                    for item in draft.candidates:
                        seed = next(s for s in pending if s["id"] == item.seed_id)
                        offsets[item.seed_id] += 1
                        row = item.model_dump()
                        row["id"] = f"{item.seed_id}-{offsets[item.seed_id]}"
                        if any(old["id"] == row["id"] for old in candidates):
                            continue
                        row["deterministic_flags"] = deterministic_flags(item, seed, corpus, prior)
                        append(private / "candidates.jsonl", row)
                        candidates.append(row)
                combined = [
                    r
                    for r in candidates
                    if r["seed_id"] in {s["id"] for s in group} and r["id"] not in checked
                ]
                if len(group) > 1 and combined and group[0]["type"] != "unanswerable":
                    messages = check_messages(
                        group, combined, [], max(d.metadata.year for d in corpus.documents.values())
                    )
                    if client.prompt_bound(messages, []) <= limit:
                        ids = {r["id"] for r in combined}
                        batch = CheckBatch.model_validate(
                            call(
                                "check",
                                sorted(ids),
                                messages,
                                check_schema(ids),
                                gen.check_output_tokens,
                            )
                        )
                        for record in screening_records(batch, combined, {}):
                            append(private / "checks.jsonl", record)
                            checked[record["id"]] = record
                for seed in group:
                    rows = [
                        r
                        for r in candidates
                        if r["seed_id"] == seed["id"] and r["id"] not in checked
                    ]
                    if not rows:
                        continue
                    retrieved = {}
                    if seed["type"] == "unanswerable":
                        for row in rows:
                            hits = corpus.retriever.search(
                                SearchQuery(query=row["audit_query"], k=gen.retrieval_k), "hybrid"
                            )
                            retrieved[row["id"]] = [
                                {
                                    "para_id": h.para_id,
                                    "doc_id": h.doc_id,
                                    "score": h.score,
                                    "case_name": h.case_name,
                                }
                                for h in hits
                            ]
                    queue = [rows]
                    while queue:
                        current = queue.pop(0)
                        ids = {r["id"] for r in current}
                        hit_ids = list(
                            dict.fromkeys(
                                h["para_id"]
                                for k, hits in retrieved.items()
                                if k in ids
                                for h in hits
                            )
                        )
                        evidence = [
                            excerpt(
                                corpus.paragraphs[p],
                                350,
                                " ".join(r["audit_query"] for r in current),
                            )
                            for p in hit_ids
                        ]
                        messages = check_messages(
                            seed,
                            current,
                            evidence,
                            max(d.metadata.year for d in corpus.documents.values()),
                        )
                        if len(current) == 1 and client.prompt_bound(messages, []) > limit:
                            for window in (200, 100):
                                evidence = [
                                    excerpt(corpus.paragraphs[p], window, current[0]["audit_query"])
                                    for p in hit_ids
                                ]
                                messages = check_messages(
                                    seed,
                                    current,
                                    evidence,
                                    max(d.metadata.year for d in corpus.documents.values()),
                                )
                                if client.prompt_bound(messages, []) <= limit:
                                    break
                        if client.prompt_bound(messages, []) > limit:
                            if len(current) > 1:
                                queue[:0] = [[r] for r in current]
                                continue
                            raise GenerationStopped(
                                "Screening prompt exceeds input cap; "
                                "inspect the seed before resuming"
                            )
                        batch = CheckBatch.model_validate(
                            call(
                                "check",
                                sorted(ids),
                                messages,
                                check_schema(ids),
                                gen.check_output_tokens,
                            )
                        )
                        if {r.id for r in batch.checks} != ids or len(batch.checks) != len(ids):
                            raise GenerationStopped("Checker IDs do not match candidates")
                        for check in batch.checks:
                            row = next(r for r in current if r["id"] == check.id)
                            flags = []
                            if len(check.points_supported) != len(
                                row["gold_answer_points"]
                            ) or not all(check.points_supported):
                                flags.append("unsupported_answer_points")
                            if not check.question_matches_evidence:
                                flags.append("question_evidence_mismatch")
                            if check.counter_evidence_found:
                                flags.append("unanswerable_counter_evidence")
                            checked_row = {
                                **check.model_dump(),
                                "flags": flags,
                                "retrieval": retrieved.get(check.id, []),
                            }
                            append(private / "checks.jsonl", checked_row)
                            checked[check.id] = checked_row
                    print(
                        f"Screened {seed['id']}; drafts={len(candidates)}, checked={len(checked)}",
                        flush=True,
                    )
            if len(candidates) != len(plan) * gen.candidates_per_seed or len(checked) != len(
                candidates
            ):
                raise GenerationStopped("Candidate/check totals incomplete; no human gate opened")
            run["status"] = "awaiting_human_review"
        except (GenerationStopped, ValueError, KeyboardInterrupt) as exc:
            reason = "Invalid generation/checking output; see private trace"
            if isinstance(exc, GenerationStopped):
                reason = str(exc)
            elif isinstance(exc, KeyboardInterrupt):
                reason = "Interrupted; resume same run"
            # Pydantic errors can include draft text: keep them out of public manifests.
            run.update(status="partial", pause_reason=reason, pause_error_type=type(exc).__name__)
        finally:
            run.update(
                known_charges_usd=ledger.known_charges,
                uncertain_cost_liability_usd=ledger.uncertain_liability,
                updated_at=datetime.now(UTC).isoformat(),
                candidate_count=len(candidates),
                checked_count=len(checked),
                candidate_counts=dict(
                    Counter(
                        f"{seed_by_id[r['seed_id']]['split']}:{seed_by_id[r['seed_id']]['type']}"
                        for r in candidates
                    )
                ),
                calls=len(read_jsonl(private / "calls.jsonl")),
            )
            run["artifacts"].update(
                {
                    name: sha256_file(private / name)
                    for name in ("candidates.jsonl", "checks.jsonl", "calls.jsonl")
                    if (private / name).exists()
                }
            )
            run["candidates_sha256"] = sha256_file(private / "candidates.jsonl")
            run["traces_sha256"] = {
                str(p.relative_to(root)): sha256_file(p)
                for p in (private / "traces").glob("*.jsonl")
            }
            write_json(manifest_path, run)
            if candidates:
                exported = export_review(root, run, corpus)
                run["automatic_pass_counts"] = dict(
                    Counter(
                        f"{r['proposed_split']}:{r['type']}"
                        for r in exported
                        if r["auto_status"] == "pass"
                    )
                )
                write_json(manifest_path, run)
        instruction = (
            "STOP: complete review/testset_review_done.csv before freezing or evaluation."
            if run["status"] == "awaiting_human_review"
            else f"Generation paused: {run.get('pause_reason')}. Review is incomplete."
        )
        print(f"Run {run['run_id']}: {run['status']}. {instruction}", flush=True)
        return run
    finally:
        close_resources({"large": client} if client is not None else {}, corpus)
