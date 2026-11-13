"""Explicit, bounded recovery from provider-rejected JSON; never edits candidates."""

import argparse
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path


def retryable(root, run):
    path = root / run["private_dir"] / "calls.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if not rows or rows[-1]["status"] != "error":
        return False
    last = rows[-1]
    key = (last["stage"], tuple(last["ids"]))
    counts = Counter((r["stage"], tuple(r["ids"])) for r in rows if r["status"] == "error")
    if counts[key] >= 2:
        return False
    events = [json.loads(line) for line in (root / last["trace_path"]).read_text().splitlines()]
    errors = [e for e in events if e["kind"] == "generation_error"]
    transport = errors[-1]["data"].get("transport_events", []) if errors else []
    return bool(
        transport
        and transport[-1].get("http_status") == 400
        and transport[-1].get("provider_error_code") == "json_validate_failed"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id:
        parser.error("Expected a run ID, not a path")
    root = Path.cwd()
    path = root / "results/testset_generation" / args.run_id / "manifest.json"
    run = json.loads(path.read_text())
    print(
        "Recovery preflight: at most one extra call per failed stage; conservative base-plus-"
        f"retries bound USD {2 * run['estimate']['cost_upper_bound_usd']:.6f}. "
        "The original run's cumulative spending cap remains enforced.",
        flush=True,
    )
    if not args.confirm:
        print("No calls made. Pass --confirm to resume with bounded invalid-JSON recovery.")
        return 0
    for _ in range(run["estimate"]["max_calls"] + 1):
        run = json.loads(path.read_text())
        if run["status"] == "awaiting_human_review":
            print("STOP: human review required. No splits frozen.")
            return 0
        if not retryable(root, run):
            print("Stopped: failure is not eligible for another bounded JSON retry.")
            return 2
        print(
            f"Resuming {args.run_id}: drafted={run.get('candidate_count', 0)}, "
            f"checked={run.get('checked_count', 0)}",
            flush=True,
        )
        time.sleep(10)
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "adalat_agent",
                "draft-testset",
                "--resume",
                args.run_id,
                "--env-file",
                str(args.env_file),
                "--confirm",
            ],
            check=False,
        )
        if result.returncode not in (0, 2):
            return result.returncode
    print("Recovery bound reached; inspect the saved manifest and traces.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
