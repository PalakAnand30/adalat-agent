"""Register, estimate, execute or reproduce the single post-hoc test evaluation."""

import argparse
import fcntl
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from adalat_agent.data.io import sha256_file, write_json
from adalat_agent.eval.ledger import ledger_state
from adalat_agent.eval.posthoc import run_failures, run_generation, run_judge
from adalat_agent.eval.posthoc_protocol import (
    DIRECTORY,
    LEDGER,
    REGISTRATION,
    checked_registration,
    prepare,
    register,
)
from adalat_agent.reporting.posthoc import generate


def run(root, env_file):
    registration, _ = checked_registration(root)
    approval = json.loads((root / DIRECTORY / "preflight.json").read_text())
    judge_action, failure_action = run_judge, run_failures
    if (root / DIRECTORY / "missing_score_reporting_authorization.json").exists():
        from adalat_agent.eval.posthoc_missing import finish_judging
        from adalat_agent.eval.posthoc_missing import run_failures as failures_with_missing

        judge_action, failure_action = finish_judging, failures_with_missing
    print(json.dumps(approval, indent=2), flush=True)
    if (root / DIRECTORY / "verification.json").exists():
        generate(root, check=True)
        print("The single registered evaluation is complete; no API calls or new run.", flush=True)
        return
    cache = root / "results/v1_1/cache"
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / "phase_c_worker.json"
    state = {
        "phase": "C",
        "pid": os.getpid(),
        "started_at": datetime.now(UTC).isoformat(),
        "phase_d_authorized": False,
        "remote_push_authorized": False,
    }

    def status(stage, **fields):
        state.update(stage=stage, updated_at=datetime.now(UTC).isoformat(), **fields)
        write_json(path, state)

    with (cache / "phase_c_worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            for stage, action in (
                ("generation", run_generation),
                ("judge", judge_action),
                ("failure_review", failure_action),
            ):
                status(stage, status="running")
                result = action(root, confirm=True, env_file=env_file)
                if result["status"] not in ("complete", "complete_with_missing_scores"):
                    raise ValueError(f"{stage} stopped at its original approval guard")
            status("reporting", status="running")
            generate(root)
            from adalat_agent.reporting.publication import reproduce

            reproduce(root)
            metrics = json.loads((root / DIRECTORY / "metrics.json").read_text())
            log = root / "DECISIONS.md"
            marker = "## v1.1 post-hoc test comparison — completed"
            if marker not in log.read_text():
                log.write_text(
                    log.read_text() + "\n" + marker + "\n\n"
                    "The single pre-registered S2/S4 evaluation is complete. All results and "
                    "paired confidence intervals are generated from saved predictions and the "
                    "unchanged evaluator. The original test set, v1.0 predictions, scores and "
                    "metrics remain sealed. No retrieval configuration change was selected, "
                    "so this is a clearly labelled post-hoc replication. Failure taxonomy is "
                    "recomputed with original automatic precedence and saved residual AI "
                    "review; labels remain diagnostic. No human validation is claimed. "
                    "The separately authorized missing-score exception, if present, is "
                    "disclosed with per-metric denominators; no missing score was imputed. "
                    "Stop after local checks and commit; wait for the next phase and do not push.\n"
                )
            status("verification", status="running")
            env = {
                k: v
                for k, v in os.environ.items()
                if k not in ("GROQ_API_KEY", "GROQ_API_KEY2", "OPENAI_API_KEY")
            }
            env["MPLCONFIGDIR"] = "/tmp/adalat-phase-c-matplotlib"
            checks = {}
            for label, command in (
                ("ruff", [str(root / ".venv/bin/ruff"), "check", "."]),
                ("pytest", [sys.executable, "-m", "pytest", "-q"]),
                (
                    "reproduction",
                    [str(root / ".venv/bin/adalat-agent"), "reproduce-publication", "--check"],
                ),
            ):
                checked = subprocess.run(command, cwd=root, env=env, text=True, capture_output=True)
                (cache / ("phase_c_" + label + ".log")).write_text(checked.stdout + checked.stderr)
                checks[label] = {
                    "exit_code": checked.returncode,
                    "summary": checked.stdout.strip().splitlines()[-1:],
                }
                if checked.returncode:
                    raise ValueError(f"{label} failed; inspect the saved local log")
            checked_registration(root)
            known, uncertain, active = ledger_state(root / LEDGER)
            if known + uncertain + sum(active.values()) > approval["cumulative_usd_cap"] + 1e-12:
                raise ValueError("Approved cumulative spending ceiling exceeded")
            usage = {}
            for stage, limits in approval["stages"].items():
                actual = json.loads((root / DIRECTORY / (stage + "_usage.json")).read_text())
                if (
                    actual["logical_calls"] > limits["max_calls"]
                    or actual["conservative_tokens_used"] > limits["max_tokens"]
                ):
                    raise ValueError("Approved call/token ceiling exceeded")
                usage[stage] = actual
            write_json(
                root / DIRECTORY / "verification.json",
                {
                    "checks": checks,
                    "usage": usage,
                    "test_sha256": registration["test_sha256"],
                    "single_registered_evaluation": True,
                    "known_sprint_usd": known,
                    "uncertain_sprint_usd": uncertain + sum(active.values()),
                },
            )
            staged = subprocess.run(
                ["git", "diff", "--cached", "--name-only"],
                cwd=root,
                text=True,
                capture_output=True,
                check=True,
            ).stdout
            if staged.strip():
                raise ValueError("Index contains other staged work; refusing to mix commits")
            subprocess.run(
                [
                    "git",
                    "add",
                    "--",
                    "DECISIONS.md",
                    "README.md",
                    "results/report.md",
                    "results/v1_1",
                    "BUILD_GUIDE.md",
                    "DATA_SOURCES.md",
                    "scripts/archive/phase_c.py",
                    "scripts/archive/continue_phase_c_scoring.py",
                    "src/adalat_agent/eval/posthoc_missing.py",
                    "src/adalat_agent/reporting/posthoc.py",
                    "tests/test_posthoc_continuation.py",
                    "tests/test_posthoc_missing.py",
                    "tests/test_posthoc.py",
                ],
                cwd=root,
                check=True,
            )
            subprocess.run(
                ["git", "commit", "-m", "feat: report the preregistered post-hoc test comparison"],
                cwd=root,
                check=True,
            )
            commit = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True, capture_output=True, check=True
            ).stdout.strip()
            status(
                "complete",
                status="complete",
                commit=commit,
                report=str(DIRECTORY / "report.md"),
                checks=checks,
                sprint_cost=metrics["sprint_cost"],
            )
        except BaseException as error:
            status("stopped", status="stopped", error=str(error))
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["register", "preflight", "run", "report", "check-report"]
    )
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--env-file", type=Path)
    args = parser.parse_args()
    root = Path.cwd()
    if args.action == "register":
        register(root)
        print(
            json.dumps(
                {
                    "status": "registration_written_commit_required",
                    "path": str(REGISTRATION),
                    "sha256": sha256_file(root / REGISTRATION),
                    "new_model_calls": 0,
                },
                indent=2,
            )
        )
    elif args.action == "preflight":
        prepare(root)
    elif args.action in ("report", "check-report"):
        print(json.dumps(generate(root, check=args.action == "check-report"), indent=2))
    elif args.confirm:
        run(root, args.env_file)
    else:
        print(json.dumps({"status": "awaiting_explicit_run_it", "new_model_calls": 0}))


if __name__ == "__main__":
    main()
