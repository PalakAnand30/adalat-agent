"""Setup checks and corpus construction; evaluation arrives in later phases."""

import argparse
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
    args = parser.parse_args(argv)

    try:
        config = load_configs(args.config_dir)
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
        label = "Configuration error" if args.command == "check-config" else "Corpus error"
        print(f"{label}: {exc}", file=sys.stderr)
        return 1

    print(f"Configuration valid: {args.config_dir}")
    print("Setup check only; model access, pricing, corpus, and frozen test set are not checked.")
    return 0
