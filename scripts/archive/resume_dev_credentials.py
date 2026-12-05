"""Alternate credentials between episodes of one unchanged evaluation run.

This is an operational wrapper around the normal checked runner. Credentials
never enter prompts, caches or logs. Groq quotas are organization-scoped: two
keys can share a quota. Optional pacing waits for explicit quota refill times.
Never retry an ambiguous paid failure simply because another credential is
available. Optional network recovery retries once on the same credential,
retaining uncertain billing in the shared ledger.
"""

import argparse
import fcntl
import json
import math
import os
import subprocess
import sys
from contextlib import redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from time import sleep, time

from adalat_agent.config import load_configs
from adalat_agent.data.io import sha256_file, write_json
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


def last_model_error(root, records):
    if not records:
        return {}
    trace = root / records[-1].prediction.trace_path
    errors = [e for e in read_jsonl(trace) if e["kind"] == "model_error"]
    return errors[-1]["data"] if errors else {}


def network_failure(root, records):
    """Recognize only the client's explicit connection-failure diagnostics."""
    return last_model_error(root, records).get("error") in {
        "groq inference connection failed; billing is uncertain",
        "ollama inference connection failed; billing is uncertain",
    }


def rejection(root, records):
    """Only definite credential/quota rejections permit switching after an error."""
    if network_failure(root, records):
        # Earlier HTTP 429s do not make a subsequent connection failure free.
        return None
    events = last_model_error(root, records).get("transport_events", [])
    if not events or events[-1]["http_status"] not in (401, 403, 429):
        return None
    event = events[-1]
    scope = "credential"
    # A request-size rejection need not affect a later question. The full
    # provider body stays in the private cache; only its classification is logged.
    if event.get("error_cache_key"):
        cached = root / "results/cache" / (event["error_cache_key"] + ".json")
        if cached.is_file():
            raw = json.loads(cached.read_text()).get("raw_response", {})
            message = raw.get("error", {}).get("message", "") if isinstance(raw, dict) else ""
            if "request too large" in message.lower():
                scope = "episode"
    return {
        "http_status": event["http_status"],
        "retry_after_seconds": event.get("rate_limits", {}).get("retry-after"),
        "scope": scope,
    }


def worker_status(root, run_id, run, state, **details):
    counts = run.get("operational_status_counts", {})
    write_json(
        root / "results/evaluation/live" / run_id / "worker_status.json",
        {
            "run_id": run_id,
            "split": run["split"],
            "pid": os.getpid(),
            "state": state,
            "recorded_at": datetime.now(UTC).isoformat(),
            "wrapper_sha256": sha256_file(Path(__file__)),
            "protocol_sha256": run["protocol_sha256"],
            "completed_episodes": sum(
                v
                for k, v in counts.items()
                if k not in ("model_error", "tool_error", "cost_exhausted")
            ),
            "spending_cap_usd": run.get("spending_cap_usd"),
            "cumulative_known_cost_usd": run.get("cumulative_phase5_known_charges_usd"),
            "cumulative_uncertain_usd": run.get("cumulative_phase5_uncertain_liability_usd"),
            **details,
        },
    )


def rotate(
    root,
    config,
    run_id,
    names,
    *,
    confirm=False,
    max_sessions=600,
    wait_for_quota=False,
    allow_test=False,
    retry_network_errors=False,
):
    if max_sessions < 1:
        raise ValueError("max_sessions must be positive")
    run, history = checked_run(root, "live", run_id)
    if run["split"] not in ("dev", "test") or config.models.large.backend != "groq":
        raise ValueError("This wrapper resumes an existing Groq-backed evaluation run only")
    if run["split"] == "test" and not allow_test:
        raise ValueError("Test resumption requires explicit --allow-test after cost approval")
    if not confirm:
        return run_evaluation(root, config, split=run["split"], resume=run_id, retry_errors=True)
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
    blocked_until = {}
    blocked_for_episode = set()
    journal = root / "results/evaluation/live" / run_id / "credential_sessions.jsonl"
    wrapper_sha256 = sha256_file(Path(__file__))
    archive = journal.parent / "worker_sources" / f"{wrapper_sha256}.py.txt"
    archive.parent.mkdir(parents=True, exist_ok=True)
    if not archive.exists():
        archive.write_bytes(Path(__file__).read_bytes())
    if sha256_file(archive) != wrapper_sha256:
        raise ValueError("Operational wrapper source archive changed")
    stream = ProgressOutput(sys.stdout)
    deadline = time() + 24 * 60 * 60
    session = 0
    network_recoveries = 0
    retry_credential = None
    try:
        while session < max_sessions and time() < deadline:
            available = [
                name
                for name in credentials
                if blocked_until.get(name, 0) <= time() and name not in blocked_for_episode
            ]
            if not available:
                refill = min(
                    (v for n, v in blocked_until.items() if n not in blocked_for_episode),
                    default=math.inf,
                )
                if wait_for_quota and math.isfinite(refill) and refill < deadline:
                    delay = max(1.0, refill - time())
                    worker_status(
                        root,
                        run_id,
                        run,
                        "waiting_for_quota",
                        next_retry_at=datetime.fromtimestamp(refill, UTC).isoformat(),
                    )
                    print(f"Waiting for quota refill: {delay:.0f} seconds remaining.", flush=True)
                    sleep(min(60.0, delay))
                    continue
                print("All supplied credentials rejected requests; progress is saved.", flush=True)
                break
            name = (
                retry_credential
                if retry_credential in available
                else available[session % len(available)]
            )
            retry_credential = None
            session += 1
            os.environ[target] = credentials[name]
            event = {
                "session": session,
                "credential_env": name,
                "wrapper_sha256": wrapper_sha256,
                "wrapper_source_path": str(archive.relative_to(root)),
                "protocol_sha256": run["protocol_sha256"],
                "network_recovery_enabled": retry_network_errors,
                "recorded_at": datetime.now(UTC).isoformat(),
            }
            append_jsonl(journal, {**event, "event": "start"})
            worker_status(
                root,
                run_id,
                run,
                "running",
                credential_env=name,
                network_recoveries=network_recoveries,
            )
            print(f"{run['split']} session {session}: {name}", flush=True)
            before = len(history)
            with redirect_stdout(stream):
                run_evaluation(
                    root,
                    config,
                    split=run["split"],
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
                if rejected["scope"] == "episode":
                    blocked_for_episode.add(name)
                else:
                    try:
                        delay = float(rejected.get("retry_after_seconds"))
                    except (ValueError, TypeError):
                        delay = math.inf
                    if rejected["http_status"] != 429 or not math.isfinite(delay) or delay < 0:
                        delay = math.inf
                    blocked_until[name] = time() + delay + 1
                print(f"{name} rejected the request; trying another supplied key.", flush=True)
            elif (
                retry_network_errors
                and network_recoveries < 1
                and session < max_sessions
                and time() + 30 < deadline
                and network_failure(root, history[before:])
            ):
                network_recoveries += 1
                retry_credential = name
                append_jsonl(
                    journal,
                    {
                        **event,
                        "event": "network_recovery",
                        "recovery_number": network_recoveries,
                        "delay_seconds": 30,
                        "uncertain_billing_retained": True,
                        "failed_trace_path": str(history[-1].prediction.trace_path),
                    },
                )
                worker_status(
                    root,
                    run_id,
                    run,
                    "recovering_connection",
                    credential_env=name,
                    network_recoveries=network_recoveries,
                    next_retry_at=datetime.fromtimestamp(time() + 30, UTC).isoformat(),
                )
                print(
                    "Connection failed; retrying once on the same key in 30 seconds. "
                    "Uncertain billing remains reserved in the shared ledger.",
                    flush=True,
                )
                sleep(30)
            elif run.get("stop_reason") != "session_episode_limit" or len(history) == before:
                print("Stopped for a non-quota failure; inspect the existing trace.", flush=True)
                break
            else:
                blocked_for_episode.clear()
    finally:
        if original is None:
            os.environ.pop(target, None)
        else:
            os.environ[target] = original
        worker_status(
            root,
            run_id,
            run,
            "complete" if run["status"] == "complete" else "stopped",
            network_recoveries=network_recoveries,
        )
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument("--keys", nargs="+", default=["GROQ_API_KEY", "GROQ_API_KEY2"])
    parser.add_argument("--max-sessions", type=int, default=600)
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--wait-for-quota", action="store_true")
    parser.add_argument("--background", action="store_true")
    parser.add_argument(
        "--retry-network-errors",
        action="store_true",
        help="Recover once per worker from an inference connection failure; retain unknown billing",
    )
    parser.add_argument(
        "--allow-test", action="store_true", help="Resume a cost-approved frozen test run"
    )
    args = parser.parse_args()
    load_env_file(args.env_file)
    root, config = Path.cwd(), load_configs()
    directory = root / "results/evaluation/live" / args.run_id
    run, _ = checked_run(root, "live", args.run_id)
    if run["split"] == "test" and not args.allow_test:
        parser.error("test runs require --allow-test after separate cost confirmation")
    if args.background:
        if not args.confirm or not args.wait_for_quota:
            parser.error("--background requires --confirm and --wait-for-quota")
        if run["status"] == "complete":
            return 0
        # Preflight and protocol checks happen before starting the independent
        # process. Its model requests still need the checked runner's --confirm.
        rotate(root, config, args.run_id, args.keys, allow_test=args.allow_test)
        command = [sys.executable, str(Path(__file__).resolve())]
        command.extend(v for v in sys.argv[1:] if v != "--background")
        with (directory / "worker.log").open("ab") as log:
            child = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        print(
            f"Started independent {run['split']} worker PID {child.pid}; "
            f"log: {directory / 'worker.log'}"
        )
        return 0
    # One long-lived wrapper per run, including quota waits. The runner also
    # holds its existing global lock around every active evaluation session.
    with (directory / "worker.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("A credential worker is already active for this run") from None
        run = rotate(
            root,
            config,
            args.run_id,
            args.keys,
            confirm=args.confirm,
            max_sessions=args.max_sessions,
            wait_for_quota=args.wait_for_quota,
            allow_test=args.allow_test,
            retry_network_errors=args.retry_network_errors,
        )
    return 0 if run["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
