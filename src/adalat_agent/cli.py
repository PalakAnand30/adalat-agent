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
    args = parser.parse_args(argv)

    try:
        config = load_configs(args.config_dir)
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
