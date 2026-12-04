"""Score an optional personally completed human spot-check; never fill its labels."""

import argparse
import json
from pathlib import Path

from adalat_agent.review.spot_check import SUMMARY, score

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--responses", type=Path, help="Downloaded, completed annotation JSON")
    group.add_argument("--check", action="store_true", help="Verify existing human results offline")
    args = parser.parse_args()
    raw = json.loads(args.responses.read_text()) if args.responses else None
    result = score(Path.cwd(), raw, check=args.check)
    print(
        json.dumps(
            {
                "status": "verified" if args.check else "scored",
                "summary": str(SUMMARY),
                "gold_confirmed_share": result["gold_validity"]["confirmed_share"],
                "judge_agreement": result["judge_agreement"],
                "new_model_calls": 0,
            },
            indent=2,
        )
    )
