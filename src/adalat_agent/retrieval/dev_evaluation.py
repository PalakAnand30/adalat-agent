"""Versioned S2/S4 development runs; no entry point accepts a test split."""

import json
import os
import random
import re
import time
from datetime import UTC, datetime
from pathlib import Path

from adalat_agent.agent.trace import TraceWriter
from adalat_agent.agent.workflow import agent_provenance
from adalat_agent.baselines.systems import run_system
from adalat_agent.config import load_configs
from adalat_agent.data.io import sha256_file, write_json
from adalat_agent.eval.ledger import PersistentCostLedger, append_jsonl, read_jsonl
from adalat_agent.eval.protocol import estimate
from adalat_agent.models.budget import BudgetExceeded
from adalat_agent.models.cache import ResponseCache
from adalat_agent.models.client import HTTPModelClient, ModelError, load_env_file
from adalat_agent.retrieval.investigation import DIRECTORY
from adalat_agent.retrieval.study import (
    RetrieverChoice,
    load_bge,
    protect_index,
    select_top_two,
)
from adalat_agent.schemas import Prediction, TestItem
from adalat_agent.tools.runtime import CorpusTools

DEV_DIRECTORY = Path("results/v1_1/dev_evaluation_corrected")
DEV_FILE = Path("results/release/inputs/dev.jsonl")


def dev_items(root):
    items = [TestItem.model_validate(r) for r in read_jsonl(root / DEV_FILE)]
    if len(items) != 20 or any(item.split != "dev" for item in items):
        raise ValueError("Only the frozen twenty development questions are permitted")
    return items


def prepare_dev(root):
    protect_index(root)
    config = load_configs(root / "configs")
    items = dev_items(root)
    comparison_path = root / DIRECTORY / "retrieval_comparison.json"
    comparison = json.loads(comparison_path.read_text())
    selected = select_top_two(comparison)
    bound = estimate(config, {"S2": 2 * len(items), "S4": 2 * len(items)})
    bound.pop("phase5_spending_cap_usd")
    ledger = PersistentCostLedger(root / "results/v1_1/cost_ledger.jsonl", 5)
    result = {
        "purpose": "Eighty dev episodes: two retrieval choices times S2/S4 times twenty questions",
        "selected_configurations": selected,
        "selection_rule": "Real-dev Recall@8, then real-dev MRR@10, then stable name",
        "dev_sha256": sha256_file(root / DEV_FILE),
        "retrieval_comparison_sha256": sha256_file(comparison_path),
        "inference_upper_bounds": bound,
        "generation_additional_cap_usd": 1.50,
        "cumulative_generation_ceiling_usd": min(
            5, ledger.known_charges + ledger.uncertain_liability + 1.50
        ),
        "sprint_cap_usd": 5,
        "sprint_known_usd": ledger.known_charges,
        "sprint_uncertain_usd": ledger.uncertain_liability,
        "judge_calls_included": True,
        "judge_allowance": {
            "max_logical_calls_including_format_repairs": 400,
            "input_tokens_upper_bound": 400 * 7000,
            "output_tokens_upper_bound": 400 * 900,
            "api_cost_upper_bound_usd": 400
            * (
                7000 * config.models.large.input_usd_per_million_tokens
                + 900 * config.models.large.output_usd_per_million_tokens
            )
            / 1e6,
            "additional_hard_cap_usd": 1.00,
            "rubric": "unchanged v1.0 judge; stop if the approved allowance is insufficient",
        },
        "requires_explicit_run_it": True,
        "model_calls_made": 0,
    }
    result["combined_max_logical_calls"] = bound["max_model_calls"] + 400
    result["combined_max_tokens"] = bound["max_combined_tokens"] + 400 * (7000 + 900)
    result["combined_max_physical_posts_including_429_retries"] = (
        3 * result["combined_max_logical_calls"]
    )
    result["combined_api_cost_upper_bound_usd"] = (
        bound["cost_upper_bound_usd"] + result["judge_allowance"]["api_cost_upper_bound_usd"]
    )
    result["combined_additional_hard_cap_usd"] = 2.50
    # Planning uses only saved original development trajectories, never test outputs.
    prior = {}
    for row in read_jsonl(root / "results/release/inputs/dev_predictions.jsonl"):
        if row["split"] != "dev":
            raise ValueError("Original development projection contains another split")
        p = row["prediction"]
        prior[p["system_id"], p["task_id"]] = p
    result["generation_planning_usd_from_original_dev_nominal_usage"] = sum(
        p["nominal_cost_usd"] * 2 for (system, _), p in prior.items() if system in ("S2", "S4")
    )
    write_json(root / DEV_DIRECTORY / "generation_preflight.json", result)
    counter = root / "results/v1_1/approved_generation_usage.json"
    if not counter.exists():
        write_json(counter, {"logical_calls": 0, "conservative_tokens_used": 0})
    return result


class KeyPool:
    """Alternate configured credentials without changing the scientific model settings."""

    def __init__(
        self,
        root,
        model,
        ledger,
        env_file=None,
        *,
        allowance=None,
        wait_for_quota=False,
        cache_directory=None,
    ):
        load_env_file(env_file)
        keys = [k for k in (model.api_key_env, "GROQ_API_KEY") if os.environ.get(k)]
        keys = list(dict.fromkeys(keys))
        if not keys:
            raise ValueError("No configured API credentials")
        self.cache_directory = cache_directory or root / "results/v1_1/cache/responses"
        cache = ResponseCache(self.cache_directory)
        self.clients = [
            HTTPModelClient(model.model_copy(update={"api_key_env": k}), cache, ledger)
            for k in keys
        ]
        # Admission, evidence clipping and completion must observe the same prefix
        # usage even when credentials rotate. This restores one ModelClient's behavior.
        for client in self.clients[1:]:
            client.prompt_budget = self.clients[0].prompt_budget
        self.ordinal = 0
        self.allowance = allowance
        self.wait_for_quota = wait_for_quota
        self.quota_path = root / "results/v1_1/cache/credential_availability.json"
        self.cooldowns = json.loads(self.quota_path.read_text()) if self.quota_path.exists() else {}

    def __getattr__(self, name):
        return getattr(self.clients[0], name)

    def complete(self, *args, **kwargs):
        started = time.perf_counter()
        self.routing_events = []
        while True:
            try:
                response = self._complete_available(*args, **kwargs)
            except ModelError as error:
                if not self.wait_for_quota or not any(
                    e.get("http_status") == 429 for e in error.transport_events
                ):
                    raise
                until = min(self.cooldowns.get(c.config.api_key_env, 0) for c in self.clients)
                wait_started = time.perf_counter()
                while time.time() < until:
                    seconds = min(60, until - time.time())
                    print(
                        f"Credentials awaiting quota refill; checking in {seconds:.0f}s", flush=True
                    )
                    time.sleep(max(0.1, seconds))
                self.routing_events.append(
                    {"event": "external_quota_wait", "seconds": time.perf_counter() - wait_started}
                )
                continue
            return response.model_copy(
                update={
                    "latency_seconds": time.perf_counter() - started,
                    "transport_events": self.routing_events + response.transport_events,
                }
            )

    def _complete_available(self, *args, **kwargs):
        last_error = None
        order = (
            self.clients[self.ordinal % len(self.clients) :]
            + self.clients[: self.ordinal % len(self.clients)]
        )
        for client in order:
            name = client.config.api_key_env
            if self.cooldowns.get(name, 0) > time.time():
                continue
            try:
                response = self._complete_one(client, *args, **kwargs)
            except ModelError as error:
                for event in error.transport_events:
                    event["credential_env"] = name
                self.routing_events.extend(error.transport_events)
                if (
                    not error.transport_events
                    or error.transport_events[-1].get("http_status") != 429
                ):
                    raise
                last_error = error
                event = error.transport_events[-1]
                delay = 60
                key = event.get("error_cache_key")
                if key and (self.cache_directory / (key + ".json")).exists():
                    raw = json.loads((self.cache_directory / (key + ".json")).read_text())
                    message = raw.get("raw_response", {}).get("error", {}).get("message", "")
                    match = re.search(r"try again in\s+([\d.dhms]+)", message, re.IGNORECASE)
                    if match:
                        delay = sum(
                            float(v) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600, "d": 86400}[u]
                            for v, u in re.findall(r"(\d+(?:\.\d+)?)(ms|[smhd])", match[1])
                        )
                self.cooldowns[name] = time.time() + max(1, delay) + 2
                write_json(self.quota_path, self.cooldowns)
                continue
            if not response.cache_hit:
                for event in getattr(response, "transport_events", []):
                    event["credential_env"] = name
                self.ordinal = (self.clients.index(client) + 1) % len(self.clients)
            return response
        if last_error:
            raise last_error
        delay = max(
            1, min(self.cooldowns.get(c.config.api_key_env, 0) for c in self.clients) - time.time()
        )
        raise ModelError(
            "Configured credentials await quota refill",
            transport_events=[
                {
                    "http_status": 429,
                    "retry_wait_seconds": delay,
                    "source": "saved_credential_cooldown",
                }
            ],
        )

    def _complete_one(self, client, *args, **kwargs):
        reserved = 0
        if self.allowance:
            counter = json.loads(self.allowance["path"].read_text())
            reserved = self.prompt_bound(args[0], args[1]) + kwargs["max_output_tokens"]
            if (
                counter["logical_calls"] >= self.allowance["max_calls"]
                or counter["conservative_tokens_used"] + reserved > self.allowance["max_tokens"]
            ):
                raise BudgetExceeded("Approved development call/token allowance reached")
            counter["logical_calls"] += 1
            counter["conservative_tokens_used"] += reserved
            write_json(self.allowance["path"], counter)
        try:
            response = client.complete(*args, **kwargs)
        except ModelError as error:
            if (
                self.allowance
                and error.transport_events
                and all(e.get("http_status") == 429 for e in error.transport_events)
            ):
                # These requests were definitely rejected, so no tokens were generated.
                counter["conservative_tokens_used"] -= reserved
                write_json(self.allowance["path"], counter)
            raise
        if self.allowance:
            counter["conservative_tokens_used"] += response.usage.total - reserved
            write_json(self.allowance["path"], counter)
        return response

    def close(self):
        for client in self.clients:
            client.http.close()


def retryable_quota_failure(root, prediction):
    if prediction["status"] != "model_error":
        return False
    return any(
        e["kind"] == "model_error"
        and any(t.get("http_status") == 429 for t in e["data"].get("transport_events", []))
        for e in read_jsonl(root / prediction["trace_path"])
    )


def run_dev(root, *, confirm=False, env_file=None):
    directory = root / DEV_DIRECTORY
    preflight = json.loads((directory / "generation_preflight.json").read_text())
    print(json.dumps(preflight, indent=2), flush=True)
    if not confirm:
        return {"status": "awaiting_explicit_run_it", "model_calls": 0}
    protect_index(root)
    if (
        sha256_file(root / DEV_FILE) != preflight["dev_sha256"]
        or sha256_file(root / DIRECTORY / "retrieval_comparison.json")
        != preflight["retrieval_comparison_sha256"]
    ):
        raise ValueError("Approved inputs changed")
    config = load_configs(root / "configs")
    items = dev_items(root)
    ledger = PersistentCostLedger(
        root / "results/v1_1/cost_ledger.jsonl", preflight["cumulative_generation_ceiling_usd"]
    )
    client = KeyPool(
        root,
        config.models.large,
        ledger,
        env_file,
        allowance={
            "path": root / "results/v1_1/approved_generation_usage.json",
            "max_calls": preflight["inference_upper_bounds"]["max_model_calls"],
            "max_tokens": preflight["inference_upper_bounds"]["max_combined_tokens"],
        },
        wait_for_quota=True,
    )
    corpus = extra = extra_encoder = None
    path = directory / "manifest.json"
    manifest = (
        json.loads(path.read_text())
        if path.exists()
        else {
            "created_at": datetime.now(UTC).isoformat(),
            "split": "dev",
            "authorization": "Owner explicitly approved the saved dev generation preflight",
            "preflight_sha256": sha256_file(directory / "generation_preflight.json"),
            "configurations": preflight["selected_configurations"],
            "dev_sha256": preflight["dev_sha256"],
            "runtime": agent_provenance(root),
            "agent_settings": config.agent.model_dump(),
            "model_settings": config.models.large.model_dump(),
            "known_usd_at_start": ledger.known_charges,
        }
    )
    if manifest["preflight_sha256"] != sha256_file(directory / "generation_preflight.json"):
        raise ValueError("Cannot change a resumed run's approved preflight")
    records = read_jsonl(directory / "predictions.jsonl")
    runtime = agent_provenance(root)
    if "execution_sessions" not in manifest:
        manifest["execution_sessions"] = [{"runtime": manifest["runtime"], "episodes_at_start": 0}]
    if records:
        manifest["execution_sessions"].append(
            {"runtime": runtime, "episodes_at_start": len(records)}
        )
    latest = {
        (r["configuration"], r["prediction"]["system_id"], r["prediction"]["task_id"]): r
        for r in records
    }
    done = {key for key, r in latest.items() if not retryable_quota_failure(root, r["prediction"])}
    schedule = [
        (name, system, item)
        for name in manifest["configurations"]
        for system in ("S2", "S4")
        for item in items
    ]
    random.Random(42).shuffle(schedule)
    try:
        client.prepare()
        manifest["model_identity"] = client.identity
        corpus, _ = CorpusTools.from_project(root, config)
        baseline = corpus.retriever
        if any("bge" in n for n in manifest["configurations"]):
            extra, extra_encoder = load_bge(root)
        manifest["status"] = "running"
        write_json(path, manifest)
        for name, system, item in schedule:
            if (name, system, item.id) in done:
                continue
            protect_index(root)
            if sha256_file(root / DEV_FILE) != manifest["dev_sha256"]:
                raise ValueError("Frozen dev data changed")
            corpus.retriever = RetrieverChoice(extra if "bge" in name else baseline, name)
            ordinal = len(list((directory / "traces").glob("*.jsonl"))) + 1
            trace = TraceWriter(
                directory / "traces" / f"{ordinal:03d}-{name}-{system}-{item.id}.jsonl",
                f"dev-{name}-{system}-{item.id}",
                {
                    "split": "dev",
                    "configuration": name,
                    "runtime": runtime,
                    "dev_sha256": manifest["dev_sha256"],
                    "model_identity": manifest["model_identity"],
                    "agent_settings": manifest["agent_settings"],
                },
                root=root,
            )
            ledger.context = {
                "phase": "B",
                "purpose": "dev_generation",
                "execution": str(DEV_DIRECTORY),
                "configuration": name,
                "system_id": system,
                "task_id": item.id,
            }
            prediction = run_system(item.id, system, item.question, client, corpus, config, trace)
            row = {
                "configuration": name,
                "split": "dev",
                "prediction": prediction.model_dump(mode="json"),
            }
            append_jsonl(directory / "predictions.jsonl", row)
            records.append(row)
            latest[name, system, item.id] = row
            if not retryable_quota_failure(root, row["prediction"]):
                done.add((name, system, item.id))
            print(
                f"Development episodes {len(done)}/80; sprint known ${ledger.known_charges:.6f}",
                flush=True,
            )
            if prediction.status == "cost_exhausted":
                manifest["status"] = "stopped_for_budget"
                break
            if retryable_quota_failure(root, row["prediction"]):
                manifest["status"] = "waiting_for_quota"
                break
        else:
            manifest["status"] = "complete"
    finally:
        client.close()
        if corpus is not None:
            baseline.dense.encoder.close()
        if extra_encoder is not None:
            extra_encoder.close()
        manifest.update(
            completed_episodes=len(done),
            prediction_attempts=len(records),
            known_sprint_usd=ledger.known_charges,
            uncertain_sprint_usd=ledger.uncertain_liability,
        )
        write_json(path, manifest)
    protect_index(root)
    return manifest


def predictions(root):
    """Load only this study's dev outputs, validating scope before returning them."""
    result = {}
    for row in read_jsonl(root / DEV_DIRECTORY / "predictions.jsonl"):
        if row["split"] != "dev":
            raise ValueError("Test data prohibited in development analysis")
        p = Prediction.model_validate(row["prediction"])
        result[row["configuration"], p.system_id, p.task_id] = (row["configuration"], p)
    return list(result.values())
