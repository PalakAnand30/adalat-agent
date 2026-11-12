"""Content hashes and environment details for retrieval builds and diagnostics."""

import hashlib
import platform
import subprocess
from importlib.metadata import version
from pathlib import Path

from adalat_agent.data.io import json_text, sha256_file


def content_hash(value: dict | list) -> str:
    return hashlib.sha256(json_text(value).encode()).hexdigest()


def runtime_provenance(root: Path) -> dict:
    def git(*args):
        result = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, check=True
        )
        return result.stdout.strip()

    paths = sorted((root / "src/adalat_agent/retrieval").glob("*.py"))
    return {
        "git_commit": git("rev-parse", "HEAD"),
        "git_dirty": bool(git("status", "--porcelain")),
        "code_sha256": {str(path.relative_to(root)): sha256_file(path) for path in paths},
        "dependencies": {
            name: version(name)
            for name in (
                "numpy",
                "rank-bm25",
                "faiss-cpu",
                "sentence-transformers",
                "torch",
                "transformers",
                "huggingface-hub",
                "tokenizers",
            )
        },
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
    }
