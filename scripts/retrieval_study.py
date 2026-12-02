"""Dev-only retrieval investigation; paid tasks require explicit confirmation."""

import argparse
import json
from pathlib import Path

from adalat_agent.retrieval.investigation import audit, prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=[
            "prepare",
            "audit",
            "screen",
            "generate",
            "build-bge",
            "baseline-dev",
            "compare",
            "prepare-dev",
            "run-dev",
            "prepare-judge",
            "score-dev",
            "report",
            "check-report",
        ],
    )
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--preflight", default="generation_preflight.json")
    args = parser.parse_args()
    if args.action == "generate":
        from adalat_agent.retrieval.query_generation import generate

        result = generate(
            Path.cwd(), confirm=args.confirm, env_file=args.env_file, preflight_name=args.preflight
        )
    elif args.action == "screen":
        from adalat_agent.retrieval.query_generation import screen

        result = screen(Path.cwd())
    elif args.action in ("report", "check-report"):
        from adalat_agent.reporting.retrieval_investigation import generate

        result = generate(Path.cwd(), check=args.action == "check-report")
    elif args.action in ("prepare-dev", "run-dev"):
        from adalat_agent.retrieval.dev_evaluation import prepare_dev, run_dev

        result = (
            prepare_dev(Path.cwd())
            if args.action == "prepare-dev"
            else run_dev(Path.cwd(), confirm=args.confirm, env_file=args.env_file)
        )
    elif args.action in ("prepare-judge", "score-dev"):
        from adalat_agent.retrieval.dev_judging import prepare_judge, score_dev

        result = (
            prepare_judge(Path.cwd())
            if args.action == "prepare-judge"
            else score_dev(Path.cwd(), confirm=args.confirm, env_file=args.env_file)
        )
    elif args.action in ("build-bge", "baseline-dev", "compare"):
        from adalat_agent.retrieval.study import build_bge, compare

        result = (
            build_bge(Path.cwd())
            if args.action == "build-bge"
            else compare(Path.cwd(), stronger=args.action == "compare")
        )
    else:
        operation = prepare if args.action == "prepare" else audit
        result = operation(Path.cwd())
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
