"""Offline setup checks; research and evaluation commands arrive in later phases."""

import argparse
import sys
from pathlib import Path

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
    args = parser.parse_args(argv)

    try:
        load_configs(args.config_dir)
    except (OSError, ValueError, ValidationError, YAMLError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    print(f"Configuration valid: {args.config_dir}")
    print("Setup check only; model access, pricing, corpus, and frozen test set are not checked.")
    return 0
