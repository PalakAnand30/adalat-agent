"""Local embedding worker. Do not import FAISS here: native runtimes must stay separate."""

import argparse
import json
import sys
import traceback
from pathlib import Path

import numpy as np

from adalat_agent.config import DenseConfig
from adalat_agent.data.io import json_text, sha256_file
from adalat_agent.retrieval.embeddings import SentenceEncoder


def reply(value: dict) -> None:
    print(json_text(value), flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        config = DenseConfig.model_validate_json(args.config)
        work_dir = args.work_dir.resolve()
        if not work_dir.is_relative_to((args.root / config.model_cache_dir).resolve()):
            raise ValueError("Worker outputs must remain in the model cache")
        encoder = SentenceEncoder(args.root, config, offline=True)
        reply({"status": "ready", "dimension": encoder.dimension, "provenance": encoder.provenance})
        for line in sys.stdin:
            request = json.loads(line)
            if request["action"] == "close":
                break
            if request["action"] != "encode":
                raise ValueError("Unknown embedding worker action")
            vectors = encoder.encode(request["texts"], progress=request["progress"])
            path = work_dir / "vectors.npy"
            np.save(path, vectors, allow_pickle=False)
            reply({"status": "encoded", "sha256": sha256_file(path)})
        return 0
    except Exception as exc:
        traceback.print_exc(file=sys.stderr)
        reply({"status": "error", "message": f"{type(exc).__name__}: {exc}"})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
