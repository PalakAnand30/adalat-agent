"""Check the selected public tree and Git history without printing secret values."""

import io
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from dotenv import dotenv_values
from validate_release import release_paths

from adalat_agent.data.io import write_json

PATTERNS = (
    rb"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----",
    rb"\bgh[pousr]_[A-Za-z0-9]{30,}\b",
    rb"\bgithub_pat_[A-Za-z0-9_]{40,}\b",
    rb"\bgsk_[A-Za-z0-9]{35,}\b",
    rb"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{35,}\b",
    rb"\bAKIA[0-9A-Z]{16}\b",
)


def main():
    root = Path.cwd()
    secrets = [
        v.encode()
        for k, v in dotenv_values(root / ".env").items()
        if v and len(v) > 12 and any(x in k.upper() for x in ("KEY", "TOKEN", "SECRET"))
    ]

    def check(data, label):
        if any(value in data for value in secrets) or any(re.search(p, data) for p in PATTERNS):
            raise ValueError(
                f"Possible credential in {label}; publication blocked (value withheld)"
            )

    paths = release_paths(root)
    for path in paths:
        check(path.read_bytes(), str(path.relative_to(root)))
    objects = subprocess.run(
        ["git", "rev-list", "--objects", "--all"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    names = dict(line.split(" ", 1) if " " in line else (line, "[Git object]") for line in objects)
    data = subprocess.run(
        ["git", "cat-file", "--batch"],
        cwd=root,
        input=("\n".join(names) + "\n").encode(),
        capture_output=True,
        check=True,
    ).stdout
    stream = io.BytesIO(data)
    blobs = 0
    while header := stream.readline():
        identifier, kind, size = header.decode().strip().split()
        content = stream.read(int(size))
        if stream.read(1) != b"\n":
            raise ValueError("Git object framing error")
        if kind == "blob":
            blobs += 1
            check(content, f"Git history object {identifier} ({names[identifier]})")
    result = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "status": "passed",
        "selected_files_scanned": len(paths),
        "historical_git_blobs_scanned": blobs,
        "credential_findings": 0,
        "checks": [
            "Local secret-value matching",
            "Private-key and common API-token patterns",
            "Selected public files",
            "All reachable historical Git blobs",
        ],
        "limitations": "Pattern checks do not prove that every possible secret format is absent",
        "excluded": [
            "Credentials and response caches",
            "Model weights and full corpus",
            "Operational worker/quota logs",
            "Superseded run/source snapshots",
        ],
        "preserved": [
            "Source, tests, settings and lockfile",
            "Measured results and frozen inputs",
            "Public tool actions and data attribution",
            "AI-assisted coding disclosure",
        ],
    }
    write_json(root / "results/release/publication_audit.json", result)
    print(
        f"Publication audit passed: {len(paths)} selected files and {blobs} Git blobs; no findings"
    )


if __name__ == "__main__":
    main()
