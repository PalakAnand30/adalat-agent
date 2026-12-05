"""Score untouched answers after an exhausted judge item, without imputing its score.

This scheduling-only continuation uses the original scorer and original approval.
It never retries an item whose formatting allowance has been exhausted, and never
publishes a complete comparison while any registered score remains missing.
"""

import argparse
import fcntl
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from adalat_agent.data.io import sha256_file, write_json
from adalat_agent.eval.ledger import append_jsonl, read_jsonl
from adalat_agent.eval.posthoc import (
    TestJudge,
    approved,
    clients,
    content_protocol,
    save_evidence,
    scored_inputs,
)
from adalat_agent.eval.posthoc_protocol import DIRECTORY
from adalat_agent.eval.test_evaluation import score_one
from adalat_agent.models.budget import BudgetExceeded
from adalat_agent.models.client import ModelError


def run(root, env_file):
    cache = root / "results/v1_1/cache"
    with (cache / "phase_c_worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        registration, approval, _ = approved(root, True)
        directory = root / DIRECTORY
        proposal = json.loads((directory / "judge_recovery_proposal.json").read_text())
        authorization = json.loads((directory / "judge_recovery_authorization.json").read_text())
        if authorization["proposal_sha256"] != sha256_file(
            directory / "judge_recovery_proposal.json"
        ):
            raise ValueError("Recovery proposal changed after approval")
        # No further calls for the exhausted item. Preserve it as missing, rather
        # than turning a failed judge response into a negative support decision.
        errors = {r["key"] for r in read_jsonl(directory / "judge_errors.jsonl")}
        if proposal["failed_key"] not in errors:
            raise ValueError("Record the exhausted recovery before continuing")
        items, predicted = scored_inputs(root)
        paragraphs = save_evidence(root, items, predicted)
        done = {r["key"] for r in read_jsonl(directory / "scores.jsonl")}
        state = {
            "phase": "C",
            "pid": os.getpid(),
            "stage": "judge",
            "status": "running",
            "phase_d_authorized": False,
            "remote_push_authorized": False,
            "started_at": datetime.now(UTC).isoformat(),
        }

        def status(value, **extra):
            state.update(
                status=value,
                updated_at=datetime.now(UTC).isoformat(),
                scored_answers=len(done),
                failed_judging_items=len(errors),
                **extra,
            )
            write_json(cache / "phase_c_worker.json", state)
            write_json(
                directory / "judging.json",
                {k: state[k] for k in ("status", "scored_answers", "failed_judging_items")},
            )

        status("running")
        _, ledger, pool = clients(root, approval, "judge", env_file)
        client = TestJudge(root, pool, ledger, "judge")
        try:
            for (system, task), prediction in sorted(predicted.items()):
                key = f"test:{system}:{task}"
                if key in done or key in errors:
                    continue
                try:
                    score = score_one(
                        client,
                        key,
                        items[task],
                        prediction,
                        paragraphs,
                        {"protocol_sha256": content_protocol(registration)},
                    )
                except (BudgetExceeded, ModelError):
                    raise
                except ValueError as error:
                    if not str(error).startswith("Judge JSON validation failed 4 times:"):
                        raise
                    append_jsonl(
                        directory / "judge_errors.jsonl",
                        {
                            "key": key,
                            "error": str(error),
                            "status": "scoring_failed_no_score_imputed",
                            "recorded_at": datetime.now(UTC).isoformat(),
                        },
                    )
                    errors.add(key)
                else:
                    append_jsonl(directory / "scores.jsonl", score)
                    done.add(key)
                status("running")
                print(
                    f"Valid scores {len(done)}/{approval['episodes']}; failures {len(errors)}",
                    flush=True,
                )
            status(
                "incomplete" if errors else "complete",
                stage="scoring_incomplete" if errors else "judge",
                error="Judge formatting allowance exhausted; missing scores were not imputed"
                if errors
                else None,
            )
        except BaseException as error:
            status("stopped", error=str(error))
            raise
        finally:
            pool.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--env-file", type=Path)
    args = parser.parse_args()
    if args.confirm:
        run(Path.cwd(), args.env_file)
    else:
        print(json.dumps({"status": "awaiting_confirmation", "new_model_calls": 0}))
