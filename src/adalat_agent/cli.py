"""CLI for data preparation, research, guarded evaluation and saved-result reproduction."""

import argparse
import json
import sys
from pathlib import Path

import httpx
from pydantic import ValidationError
from yaml import YAMLError

from adalat_agent import __version__
from adalat_agent.config import load_configs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Adalat Agent: research prototype, not legal advice."
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser(
        "check-config", help="Validate YAML configuration without API calls"
    )
    check.add_argument("--config-dir", type=Path, default=Path("configs"))
    build = commands.add_parser("build-corpus", help="Download and process the focused corpus")
    build.add_argument("--config-dir", type=Path, default=Path("configs"))
    build.add_argument("--offline", action="store_true", help="Use verified local downloads only")
    build.add_argument("--workers", type=int, choices=range(1, 5), default=4)
    verify = commands.add_parser("verify-corpus", help="Check corpus hashes and citation integrity")
    verify.add_argument("--config-dir", type=Path, default=Path("configs"))
    verify.add_argument(
        "--check-sources", action="store_true", help="Also hash every raw source file"
    )
    restore = commands.add_parser("restore-sources", help="Restore the checksummed source snapshot")
    restore.add_argument("--config-dir", type=Path, default=Path("configs"))
    report = commands.add_parser(
        "report-corpus", help="Generate the README corpus table from results"
    )
    report.add_argument("--config-dir", type=Path, default=Path("configs"))
    fetch = commands.add_parser(
        "fetch-embedding-model", help="Download the pinned local embedding model"
    )
    fetch.add_argument("--config-dir", type=Path, default=Path("configs"))
    for name, help_text in (
        ("build-index", "Build checked BM25 and dense index generations"),
        ("freeze-lookup-queries", "Freeze the separate retrieval diagnostic queries"),
        ("retrieval-sanity", "Run all retrievers on frozen paragraph lookups"),
        ("report-retrieval", "Reproduce retrieval tables from saved rankings"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--config-dir", type=Path, default=Path("configs"))
    search = commands.add_parser("search", help="Search the local paragraph indexes")
    search.add_argument("query")
    search.add_argument("--config-dir", type=Path, default=Path("configs"))
    search.add_argument("--retriever", choices=("bm25", "dense", "hybrid"), default="hybrid")
    search.add_argument("--area")
    search.add_argument("--year-from", type=int)
    search.add_argument("--year-to", type=int)
    search.add_argument("--k", type=int)
    status = commands.add_parser("model-status", help="Check model access without inference")
    status.add_argument("--config-dir", type=Path, default=Path("configs"))
    status.add_argument("--env-file", type=Path)
    smoke = commands.add_parser("agent-smoke", help="Provisional dev smoke checks for S1–S5")
    smoke.add_argument("--config-dir", type=Path, default=Path("configs"))
    smoke.add_argument("--env-file", type=Path)
    smoke.add_argument(
        "--fixture", action="store_true", help="Scripted contract checks, not real models"
    )
    smoke.add_argument("--confirm", action="store_true")
    smoke.add_argument("--no-cache", action="store_true")
    smoke.add_argument("--systems", nargs="+", choices=["S1", "S2", "S3", "S4", "S5"])
    report_agent = commands.add_parser(
        "report-agent", help="Reproduce smoke status from saved predictions"
    )
    report_agent.add_argument("--config-dir", type=Path, default=Path("configs"))
    ask = commands.add_parser("research", help="Run one traced research episode")
    ask.add_argument("question")
    ask.add_argument("--system", choices=["S1", "S2", "S3", "S4", "S5"], default="S4")
    ask.add_argument("--config-dir", type=Path, default=Path("configs"))
    ask.add_argument("--env-file", type=Path)
    demo = commands.add_parser("demo", help="Start the local Gradio demo")
    demo.add_argument("--config-dir", type=Path, default=Path("configs"))
    demo.add_argument("--env-file", type=Path)
    demo.add_argument("--port", type=int, default=7860)
    demo.add_argument(
        "--replay", action="store_true", help="Replay saved dev answers without models"
    )
    publication = commands.add_parser(
        "reproduce-publication", help="Rebuild release outputs offline"
    )
    publication.add_argument("--config-dir", type=Path, default=Path("configs"))
    publication.add_argument(
        "--check", action="store_true", help="Verify text/tables without changes"
    )
    draft = commands.add_parser(
        "draft-testset", help="Draft/screen candidates, export and stop for human review"
    )
    draft.add_argument("--config-dir", type=Path, default=Path("configs"))
    draft.add_argument("--env-file", type=Path)
    draft.add_argument("--confirm", action="store_true")
    draft.add_argument("--resume", help="Resume a saved generation run ID")
    draft.add_argument(
        "--no-cache", action="store_true", help="Retry pending calls without cached responses"
    )
    draft.add_argument(
        "--max-calls", type=int, help="Stop after this many logical calls in this session"
    )
    reviewed = commands.add_parser(
        "import-testset-review", help="Import completed review and freeze labelled splits"
    )
    reviewed.add_argument("--config-dir", type=Path, default=Path("configs"))
    reviewed.add_argument(
        "--review-method",
        choices=("human", "ai"),
        default="human",
        help="AI review must be explicitly selected and does not complete a human checkpoint",
    )
    evaluation = commands.add_parser(
        "evaluate", help="Preflight or resume frozen dev/test evaluation; live calls need --confirm"
    )
    evaluation.add_argument("--config-dir", type=Path, default=Path("configs"))
    evaluation.add_argument("--split", choices=("dev", "test"), default="dev")
    evaluation.add_argument("--systems", nargs="+", choices=["S1", "S2", "S3", "S4", "S5"])
    evaluation.add_argument("--confirm", action="store_true")
    evaluation.add_argument("--fixture", action="store_true")
    evaluation.add_argument("--env-file", type=Path)
    evaluation.add_argument("--resume", help="Resume the same run ID without rewriting predictions")
    evaluation.add_argument("--retry-errors", action="store_true")
    evaluation.add_argument("--max-episodes", type=int)
    evaluation.add_argument(
        "--spending-cap-usd",
        type=float,
        help="Optional stricter shared Phase 5 spending cap; cannot exceed the configured cap",
    )
    frozen = commands.add_parser(
        "freeze-eval-settings", help="Freeze settings selected on a complete live S1–S5 dev run"
    )
    frozen.add_argument("--config-dir", type=Path, default=Path("configs"))
    frozen.add_argument("--dev-run", required=True)
    frozen.add_argument("--rationale", required=True)
    diagnostics = commands.add_parser(
        "report-evaluation", help="Reproduce operational diagnostics and a dev-only review CSV"
    )
    diagnostics.add_argument("run_id")
    diagnostics.add_argument("--config-dir", type=Path, default=Path("configs"))
    diagnostics.add_argument("--fixture", action="store_true")
    for name, alias in (
        ("prepare-analysis", "phase7-prepare"),
        ("report-analysis", "phase7-report"),
    ):
        command = commands.add_parser(
            name, aliases=[alias], help="Offline failure analysis and research reporting"
        )
        command.add_argument("--config-dir", type=Path, default=Path("configs"))
    for name, alias in (
        ("prepare-judging", "phase6-prepare"),
        ("calibrate-judge", "phase6-calibrate"),
        ("compute-metrics", "phase6-metrics"),
    ):
        command = commands.add_parser(
            name, aliases=[alias], help="Post-hoc evaluation with explicit AI-review provenance"
        )
        command.add_argument("--config-dir", type=Path, default=Path("configs"))
        command.add_argument("--review-method", choices=("human", "ai"), default="human")
    judge = commands.add_parser(
        "score-answers",
        aliases=["phase6-score"],
        help="Score saved answers; test judging requires dev calibration",
    )
    judge.add_argument("--config-dir", type=Path, default=Path("configs"))
    judge.add_argument("--scope", choices=("calibration", "all"), default="calibration")
    judge.add_argument("--confirm", action="store_true")
    judge.add_argument("--env-file", type=Path)
    judge.add_argument("--max-items", type=int)
    args = parser.parse_args(argv)
    # Historical commands remain accepted for reproducibility of run instructions.
    args.command = {
        "phase7-prepare": "prepare-analysis",
        "phase7-report": "report-analysis",
        "phase6-prepare": "prepare-judging",
        "phase6-calibrate": "calibrate-judge",
        "phase6-metrics": "compute-metrics",
        "phase6-score": "score-answers",
    }.get(args.command, args.command)

    try:
        config = load_configs(args.config_dir)
        if args.command == "reproduce-publication":
            from adalat_agent.reporting.publication import reproduce

            print(json.dumps(reproduce(Path.cwd(), check=args.check), indent=2))
            return 0
        if args.command in {"prepare-analysis", "report-analysis"}:
            from unittest.mock import patch

            from adalat_agent.reporting.analysis import build, prepare

            with patch("httpx.Client.request", side_effect=RuntimeError("Analysis is offline")):
                if args.command == "prepare-analysis":
                    prepare(Path.cwd(), config)
                    print("Failure context exported for AI adjudication; no API calls.")
                else:
                    build(Path.cwd(), config)
                    print("Analysis report, tables, charts and failure examples saved offline.")
            return 0
        if args.command in {
            "prepare-judging",
            "calibrate-judge",
            "compute-metrics",
            "score-answers",
        }:
            from adalat_agent.eval.test_evaluation import prepare, score

            if args.command == "score-answers":
                result = score(
                    Path.cwd(),
                    config,
                    scope=args.scope,
                    confirm=args.confirm,
                    env_file=args.env_file,
                    max_items=args.max_items,
                )
                print(result)
                return 0 if result["status"] in ("complete", "not run") else 2
            if args.review_method != "ai":
                raise ValueError("This substitute requires explicit --review-method ai")
            if args.command == "prepare-judging":
                result = prepare(Path.cwd(), config, review_method=args.review_method)
                print(
                    "Prepared AI-only reference calibration: "
                    f"{len(result['calibration_keys'])} dev answers"
                )
            elif args.command == "calibrate-judge":
                from adalat_agent.eval.calibration import calibrate

                result = calibrate(Path.cwd(), config, review_method=args.review_method)
                print(result)
            else:
                from adalat_agent.eval.metrics import compute, report

                result = compute(Path.cwd(), config)
                report(Path.cwd(), result)
                print("Evaluation metrics saved; AI-only calibration, not human-validated.")
            return 0
        if args.command == "evaluate":
            from adalat_agent.eval.runner import run_evaluation

            result = run_evaluation(
                Path.cwd(),
                config,
                split=args.split,
                systems=args.systems,
                confirm=args.confirm,
                fixture=args.fixture,
                env_file=args.env_file,
                resume=args.resume,
                retry_errors=args.retry_errors,
                max_episodes=args.max_episodes,
                spending_cap_usd=args.spending_cap_usd,
            )
            if result.get("stop_detail"):
                print("Evaluation stopped: " + result["stop_detail"], file=sys.stderr)
            return 0 if result["status"] in ("complete", "not run") else 2
        if args.command == "freeze-eval-settings":
            from adalat_agent.eval.protocol import freeze_settings
            from adalat_agent.eval.runner import evaluation_lock

            with evaluation_lock(Path.cwd() / "results/evaluation"):
                freeze_settings(Path.cwd(), config, args.dev_run, args.rationale)
            print("Evaluation settings frozen from dev only. Test inference is now permitted.")
            return 0
        if args.command == "report-evaluation":
            from adalat_agent.data.io import json_text
            from adalat_agent.eval.diagnostics import report_evaluation

            print(
                json_text(report_evaluation(Path.cwd(), config, args.run_id, fixture=args.fixture))
            )
            return 0
        if args.command == "draft-testset":
            from adalat_agent.testset.workflow import generate

            if args.max_calls is not None and args.max_calls < 1:
                raise ValueError("--max-calls must be positive")
            result = generate(
                Path.cwd(),
                config,
                confirm=args.confirm,
                env_file=args.env_file,
                resume=args.resume,
                max_calls=args.max_calls,
                use_cache=not args.no_cache,
            )
            return 0 if result["status"] in ("awaiting_human_review", "not run") else 2
        if args.command == "import-testset-review":
            from adalat_agent.agent.workflow import close_resources
            from adalat_agent.testset.review import import_review
            from adalat_agent.tools.runtime import CorpusTools

            if not Path(config.eval.checkpoints.testset_review).is_file():
                raise ValueError("STOP: complete review/testset_review_done.csv before importing")
            corpus, _ = CorpusTools.from_project(Path.cwd(), config)
            try:
                import_review(Path.cwd(), config, corpus, review_method=args.review_method)
            finally:
                close_resources({}, corpus)
            print(
                f"{args.review_method.capitalize()}-reviewed splits written; test hash frozen. "
                "Evaluation has not been run."
            )
            return 0
        if args.command == "model-status":
            from adalat_agent.agent.workflow import model_status
            from adalat_agent.data.io import json_text

            print(json_text(model_status(Path.cwd(), config, args.env_file)))
            return 0
        if args.command == "agent-smoke":
            from adalat_agent.agent.workflow import run_smoke

            result = run_smoke(
                Path.cwd(),
                config,
                fixture=args.fixture,
                confirm=args.confirm,
                env_file=args.env_file,
                systems=args.systems,
                use_cache=not args.no_cache,
            )
            print(f"Smoke run: {result['status']}. Completion does not score answer correctness.")
            print(
                f"Plumbing contracts passed: {result['contracts_passed']}. "
                f"All episodes finished without guard exits: {result['checks_passed']}."
            )
            return 0 if result["contracts_passed"] else 1
        if args.command == "report-agent":
            from adalat_agent.reporting.agent import report_agent

            report_agent(Path.cwd())
            return 0
        if args.command == "research":
            from adalat_agent.agent.workflow import research

            prediction, _ = research(
                Path.cwd(), config, args.question, args.system, env_file=args.env_file
            )
            print(prediction.model_dump_json(indent=2))
            return 0
        if args.command == "demo":
            from adalat_agent.demo.app import build_demo, build_replay_demo

            app = (
                build_replay_demo(Path.cwd(), config)
                if args.replay
                else build_demo(Path.cwd(), config, env_file=args.env_file)
            )
            app.launch(server_name="127.0.0.1", server_port=args.port, share=False)
            return 0
        if args.command == "build-index":
            from adalat_agent.retrieval.store import build_indexes

            manifest = build_indexes(Path.cwd(), config.data, config.retrieval)
            print(
                f"Index ready: {manifest['paragraphs']} paragraphs; {manifest['windows']} windows"
            )
            return 0
        if args.command == "freeze-lookup-queries":
            from adalat_agent.retrieval.sanity import freeze_queries

            freeze_queries(Path.cwd(), config.data, config.retrieval)
            return 0
        if args.command == "retrieval-sanity":
            from adalat_agent.retrieval.sanity import run_sanity

            run_sanity(Path.cwd(), config.data, config.retrieval, config.eval.bootstrap)
            return 0
        if args.command == "report-retrieval":
            from adalat_agent.reporting.retrieval import report_retrieval

            report_retrieval(Path.cwd())
            return 0
        if args.command == "search":
            from adalat_agent.data.io import json_text
            from adalat_agent.retrieval.schemas import SearchQuery
            from adalat_agent.retrieval.store import load_current

            request = SearchQuery(
                query=args.query,
                area=args.area,
                year_from=args.year_from,
                year_to=args.year_to,
                k=config.retrieval.top_k if args.k is None else args.k,
            )
            engine, _ = load_current(Path.cwd(), config.data, config.retrieval)
            for hit in engine.search(request, args.retriever):
                print(json_text(hit.model_dump()))
            return 0
        if args.command == "fetch-embedding-model":
            from adalat_agent.retrieval.embeddings import fetch_model

            snapshot = fetch_model(Path.cwd(), config.retrieval.dense)
            print(f"Pinned embedding snapshot ready: {snapshot}")
            return 0
        if args.command == "build-corpus":
            from adalat_agent.data.pipeline import build_corpus

            build_corpus(Path.cwd(), config.data, offline=args.offline, workers=args.workers)
            return 0
        if args.command == "verify-corpus":
            from adalat_agent.data.validate import verify_corpus

            stats = verify_corpus(Path.cwd(), config.data, check_sources=args.check_sources)
            print(f"Corpus integrity verified: {stats['documents']} documents")
            return 0
        if args.command == "restore-sources":
            from adalat_agent.data.validate import restore_sources

            restore_sources(Path.cwd(), config.data)
            return 0
        if args.command == "report-corpus":
            from adalat_agent.reporting.corpus import update_corpus_readme

            update_corpus_readme(Path(config.data.paths.stats), Path("README.md"))
            print("README corpus tables generated from saved statistics")
            return 0
    except (OSError, ValueError, ValidationError, YAMLError, httpx.HTTPError) as exc:
        label = "Configuration error" if args.command == "check-config" else "Command failed"
        print(f"{label}: {exc}", file=sys.stderr)
        return 1

    print(f"Configuration valid: {args.config_dir}")
    print("Setup check only; model access, pricing, corpus, and frozen test set are not checked.")
    return 0
