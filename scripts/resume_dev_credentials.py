"""Alternate existing credentials between episodes of one unchanged dev run.

This is an operational wrapper around the normal checked runner. Credentials
never enter prompts, caches or logs. Groq quotas are organization-scoped: two
keys can share a quota, so stop if neither accepts a request. Never retry an
ambiguous paid failure simply because another credential is available.
"""

import argparse
import json
import os
import sys
from contextlib import redirect_stdout
from datetime import UTC, datetime
from pathlib import Path

from adalat_agent.config import load_configs
from adalat_agent.data.io import sha256_file
from adalat_agent.eval.ledger import append_jsonl, read_jsonl
from adalat_agent.eval.runner import checked_run, run_evaluation
from adalat_agent.models.client import load_env_file


class ProgressOutput:
    """Print the cost preflight before inference without repeating its full JSON."""

    def __init__(self, output):
        self.output, self.buffer = output, ""

    def write(self, value):
        self.buffer += value
        while "\n" in self.buffer:
            line, self.buffer = self.buffer.split("\n", 1)
            if line.startswith("Evaluation preflight: "):
                p = json.loads(line.split(": ", 1)[1])
                line = (
                    f"Preflight: {p['episodes']} remaining episodes, at most "
                    f"{p['max_model_calls']} calls / {p['max_combined_tokens']} tokens / "
                    f"${p['cost_upper_bound_usd']:.6f}; "
                    f"${p['remaining_spending_cap_usd']:.6f} of the approved cap remains."
                )
            self.output.write(line + "\n")
            self.output.flush()
        return len(value)

    def flush(self):
        self.output.flush()


def rejection(root, records):
    """Only definite credential/quota rejections permit switching after an error."""
    if not records:
        return None
    trace = root / records[-1].prediction.trace_path
    errors = [e for e in read_jsonl(trace) if e["kind"] == "model_error"]
    events = errors[-1]["data"].get("transport_events", []) if errors else []
    if not events or events[-1]["http_status"] not in (401, 403, 429):
        return None
    event = events[-1]
    return {
        "http_status": event["http_status"],
        "retry_after_seconds": event.get("rate_limits", {}).get("retry-after"),
    }


def rotate(root, config, run_id, names, *, confirm=False, max_sessions=200):
    if max_sessions < 1:
        raise ValueError("max_sessions must be positive")
    run, history = checked_run(root, "live", run_id)
    if run["split"] != "dev" or config.models.large.backend != "groq":
        raise ValueError("This wrapper resumes an existing Groq-backed dev run only")
    if not confirm:
        return run_evaluation(root, config, resume=run_id, retry_errors=True)
    if run["status"] == "complete":
        return run
    credentials = {}
    for name in names:
        value = os.environ.get(name)
        if not value:
            raise ValueError(f"Credential environment variable is missing: {name}")
        if value not in credentials.values():
            credentials[name] = value
    if not credentials:
        raise ValueError("At least one credential is required")
    target = config.models.large.api_key_env
    original = os.environ.get(target)
    blocked = set()
    journal = root / "results/evaluation/live" / run_id / "credential_sessions.jsonl"
    wrapper_sha256 = sha256_file(Path(__file__))
    stream = ProgressOutput(sys.stdout)
    try:
        for session in range(max_sessions):
            available = [name for name in credentials if name not in blocked]
            if not available:
                print("All supplied credentials rejected requests; progress is saved.", flush=True)
                break
            name = available[session % len(available)]
            os.environ[target] = credentials[name]
            event = {
                "session": session + 1,
                "credential_env": name,
                "wrapper_sha256": wrapper_sha256,
                "protocol_sha256": run["protocol_sha256"],
                "recorded_at": datetime.now(UTC).isoformat(),
            }
            append_jsonl(journal, {**event, "event": "start"})
            print(f"Dev session {session + 1}: {name}", flush=True)
            before = len(history)
            with redirect_stdout(stream):
                run_evaluation(
                    root,
                    config,
                    resume=run_id,
                    retry_errors=True,
                    confirm=True,
                    max_episodes=1,
                )
            run, history = checked_run(root, "live", run_id)
            rejected = rejection(root, history[before:])
            append_jsonl(
                journal,
                {
                    **event,
                    "event": "end",
                    "finished_at": datetime.now(UTC).isoformat(),
                    "status": run["status"],
                    "stop_reason": run.get("stop_reason"),
                    "recorded_episodes": run["episodes"],
                    "rejection": rejected,
                },
            )
            if run["status"] == "complete":
                break
            if rejected:
                blocked.add(name)
                print(f"{name} rejected the request; trying another supplied key.", flush=True)
            elif run.get("stop_reason") != "session_episode_limit" or len(history) == before:
                print("Stopped for a non-quota failure; inspect the existing trace.", flush=True)
                break
    finally:
        if original is None:
            os.environ.pop(target, None)
        else:
            os.environ[target] = original
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument("--keys", nargs="+", default=["GROQ_API_KEY", "GROQ_API_KEY2"])
    parser.add_argument("--max-sessions", type=int, default=200)
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    load_env_file(args.env_file)
    run = rotate(
        Path.cwd(),
        load_configs(),
        args.run_id,
        args.keys,
        confirm=args.confirm,
        max_sessions=args.max_sessions,
    )
    return 0 if run["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
