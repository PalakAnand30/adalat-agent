"""Prepare the optional blinded author worksheet without API calls."""

import argparse
import json
import webbrowser
from pathlib import Path

from adalat_agent.review.spot_check import DIRECTORY, prepare

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the saved worksheet offline")
    parser.add_argument("--open", action="store_true", help="Open the local HTML in your browser")
    args = parser.parse_args()
    root = Path.cwd()
    manifest = prepare(root, check=args.check)
    path = root / DIRECTORY / "review.html"
    print(
        json.dumps(
            {
                "status": "verified" if args.check else "prepared_unreviewed",
                "page": str(path),
                "gold_questions": manifest["policy"]["gold_questions"],
                "judge_pairs": manifest["policy"]["judge_pairs"],
                "new_model_calls": 0,
                "human_results_created": False,
            },
            indent=2,
        )
    )
    if args.open:
        webbrowser.open(path.as_uri())
