"""Finish the approved Phase B work through quota waits, then verify and commit locally."""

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
from adalat_agent.reporting.documentation_audit import protect_baseline
from adalat_agent.reporting.retrieval_investigation import generate
from adalat_agent.retrieval.dev_evaluation import DEV_DIRECTORY, run_dev
from adalat_agent.retrieval.dev_judging import prepare_judge, score_dev


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--env-file", type=Path)
    args = parser.parse_args()
    root = Path.cwd()
    cache = root / "results/v1_1/cache"
    cache.mkdir(parents=True, exist_ok=True)
    status_path = cache / "phase_b_worker.json"
    state = {
        "pid": os.getpid(),
        "started_at": datetime.now(UTC).isoformat(),
        "phase": "B",
        "phase_c_authorized": False,
        "remote_push_authorized": False,
    }

    def status(stage, **extra):
        state.update(stage=stage, updated_at=datetime.now(UTC).isoformat(), **extra)
        write_json(status_path, state)

    preflight = json.loads((root / DEV_DIRECTORY / "generation_preflight.json").read_text())
    usage = json.loads((root / "results/v1_1/approved_generation_usage.json").read_text())
    print(
        json.dumps(
            {
                "scope": "Continuation of the owner's existing combined Run it approval",
                "remaining_generation_calls": preflight["inference_upper_bounds"]["max_model_calls"]
                - usage["logical_calls"],
                "remaining_generation_tokens": preflight["inference_upper_bounds"][
                    "max_combined_tokens"
                ]
                - usage["conservative_tokens_used"],
                "combined_additional_usd_cap": preflight["combined_additional_hard_cap_usd"],
                "sprint_usd_cap": preflight["sprint_cap_usd"],
                "new_test_evaluations": 0,
            },
            indent=2,
        ),
        flush=True,
    )
    if not args.confirm:
        return
    with (cache / "phase_b_worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        protected_sources = list((root / "src").rglob("*.py")) + list(
            (root / "configs").rglob("*.yaml")
        )
        protected_sources += [
            root / "scripts/retrieval_study.py",
            Path(__file__).resolve(),
            root / "tests/test_retrieval_investigation.py",
            root / "DECISIONS.md",
            root / "BUILD_GUIDE.md",
            root / "DATA_SOURCES.md",
            root / ".gitignore",
        ]
        hashes = {p: sha256_file(p) for p in protected_sources}

        def check_sources():
            if any(sha256_file(p) != h for p, h in hashes.items()):
                raise ValueError(
                    "Source/settings changed during evaluation; refusing automatic publication"
                )

        try:
            status("generation", status="running")
            run = run_dev(root, confirm=True, env_file=args.env_file)
            if run["status"] != "complete" or run["completed_episodes"] != 80:
                raise ValueError("Generation stopped at an approval guard; do not increase limits")
            check_sources()
            status("judging", status="running")
            prepare_judge(root)
            scored = score_dev(root, confirm=True, env_file=args.env_file)
            if scored["status"] != "complete" or scored["scored_answers"] != 80:
                raise ValueError("Scoring incomplete; no results or commit will be claimed")
            check_sources()
            status("reporting", status="running")
            generate(root)
            metrics = json.loads((root / "results/v1_1/retrieval_investigation.json").read_text())
            recommendation = metrics["end_to_end"]["recommended_configuration"]
            log = root / "DECISIONS.md"
            completion = (
                "\n## v1.1 retrieval investigation — completed\n\n"
                f"Recommend `{recommendation}` from the saved development comparison. "
                "The rule uses mean S2/S4 answerable correctness, then the predeclared "
                "real-dev retrieval shortlist order. Full estimates and paired intervals are "
                "in `results/v1_1/retrieval_investigation.md`; selection is provisional and "
                "does not establish a held-out improvement. No abstention-instruction "
                "candidate was tested. The initial wrapper error is disclosed and its "
                "invalidated answers excluded. Quota failures are retained as append-only "
                "attempts and resumed with direct key fallback and shared prompt accounting. "
                "External quota queueing is separately logged and excluded from active "
                "latency, while HTTP retries and earlier recorded attempt time remain included. "
                "Normally completed answers are never retried. No test evaluation occurred.\n\n"
                "Finish local lint, tests and offline reproduction before the local commit. "
                "Stop here; Phase C requires the owner's next instruction, a committed "
                "pre-registration and separate API cost approval. Do not push.\n"
            )
            log.write_text(log.read_text() + completion)
            hashes[log] = sha256_file(log)
            status("verification", status="running")
            env = {
                k: v
                for k, v in os.environ.items()
                if k not in ("GROQ_API_KEY", "GROQ_API_KEY2", "OPENAI_API_KEY")
            }
            env["MPLCONFIGDIR"] = "/tmp/adalat-phase-b-matplotlib"
            checks = {}
            commands = {
                "ruff": [str(root / ".venv/bin/ruff"), "check", "."],
                "pytest": [sys.executable, "-m", "pytest", "-q"],
                "reproduction": [
                    str(root / ".venv/bin/adalat-agent"),
                    "reproduce-publication",
                    "--check",
                ],
            }
            for label, command in commands.items():
                result = subprocess.run(command, cwd=root, env=env, text=True, capture_output=True)
                (cache / ("phase_b_" + label + ".log")).write_text(result.stdout + result.stderr)
                checks[label] = {
                    "exit_code": result.returncode,
                    "summary": result.stdout.strip().splitlines()[-1:],
                }
                if result.returncode:
                    raise ValueError(f"{label} failed; inspect the saved verification log")
            baseline = protect_baseline(root)
            known, uncertain, active = ledger_state(root / "results/v1_1/cost_ledger.jsonl")
            cumulative_cap = (
                preflight["sprint_known_usd"]
                + preflight["sprint_uncertain_usd"]
                + preflight["combined_additional_hard_cap_usd"]
            )
            if known + uncertain + sum(active.values()) > min(5, cumulative_cap) + 1e-12:
                raise ValueError("Original approval spending limit exceeded")
            allowance_checks = {}
            for role, max_calls, max_tokens in (
                (
                    "generation",
                    preflight["inference_upper_bounds"]["max_model_calls"],
                    preflight["inference_upper_bounds"]["max_combined_tokens"],
                ),
                (
                    "judge",
                    preflight["judge_allowance"]["max_logical_calls_including_format_repairs"],
                    preflight["judge_allowance"]["input_tokens_upper_bound"]
                    + preflight["judge_allowance"]["output_tokens_upper_bound"],
                ),
            ):
                allowance = json.loads(
                    (root / f"results/v1_1/approved_{role}_usage.json").read_text()
                )
                if (
                    allowance["logical_calls"] > max_calls
                    or allowance["conservative_tokens_used"] > max_tokens
                ):
                    raise ValueError("Original approval call/token limit exceeded")
                allowance_checks[role] = allowance
            write_json(
                root / "results/v1_1/retrieval_verification.json",
                {
                    "checks": checks,
                    "test_sha256": baseline["sha256"]["results/release/inputs/test.jsonl"],
                    "test_unchanged": True,
                    "new_test_evaluations": 0,
                    "known_sprint_usd": known,
                    "uncertain_sprint_usd": uncertain + sum(active.values()),
                    "recommended_configuration": recommendation,
                    "approval_usage": allowance_checks,
                },
            )
            check_sources()
            staged = subprocess.run(
                ["git", "diff", "--cached", "--name-only"],
                cwd=root,
                text=True,
                capture_output=True,
                check=True,
            ).stdout
            if staged.strip():
                raise ValueError("Index already contains staged work; refusing to mix commits")
            paths = [
                ".gitignore",
                "BUILD_GUIDE.md",
                "DATA_SOURCES.md",
                "DECISIONS.md",
                "configs/v1_1",
                "scripts/retrieval_study.py",
                "scripts/archive/continue_phase_b.py",
                "src/adalat_agent/retrieval/investigation.py",
                "src/adalat_agent/retrieval/query_generation.py",
                "src/adalat_agent/retrieval/study.py",
                "src/adalat_agent/retrieval/dev_evaluation.py",
                "src/adalat_agent/retrieval/dev_judging.py",
                "src/adalat_agent/reporting/retrieval_investigation.py",
                "src/adalat_agent/reporting/retrieval_chart.py",
                "src/adalat_agent/reporting/publication.py",
                "tests/test_retrieval_investigation.py",
                "results/v1_1",
            ]
            subprocess.run(["git", "add", "--", *paths], cwd=root, check=True)
            subprocess.run(
                [
                    "git",
                    "commit",
                    "-m",
                    "feat: investigate retrieval on protected development data",
                ],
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
                recommendation=recommendation,
                report="results/v1_1/retrieval_investigation.md",
                checks=checks,
            )
        except BaseException as error:
            status("stopped", status="stopped", error=str(error))
            raise


if __name__ == "__main__":
    main()
