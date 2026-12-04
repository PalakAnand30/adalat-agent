"""Package a reviewable candidate and check it in an isolated clean Git clone.

Only a disposable fixture repository is committed; the working repository's
HEAD and index are checked before/after and are never changed by this script.
"""

import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from dotenv import dotenv_values

from adalat_agent.data.io import sha256_file, write_json


def command(args, cwd, *, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"{args[0]} failed:\n{result.stdout[-4000:]}\n{result.stderr[-4000:]}")
    return result.stdout + result.stderr


def release_paths(root):
    names = command(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], root)
    paths = sorted({root / name for name in names.split("\0") if name})
    paths = [p for p in paths if p.is_file() and not p.is_symlink()]
    # Existing tracked files can become local-only during publication cleanup.
    # --no-index applies the same ignore policy to tracked and untracked paths.
    ignored = subprocess.run(
        ["git", "check-ignore", "--no-index", "--stdin", "-z"],
        input="\0".join(str(p.relative_to(root)) for p in paths) + "\0",
        cwd=root,
        text=True,
        capture_output=True,
    )
    if ignored.returncode not in (0, 1):
        raise RuntimeError("Could not verify publication ignore policy")
    excluded = set(ignored.stdout.split("\0"))
    paths = [p for p in paths if str(p.relative_to(root)) not in excluded]
    secret_values = [
        v.encode()
        for k, v in dotenv_values(root / ".env").items()
        if v and len(v) > 12 and ("KEY" in k or "SECRET" in k or "TOKEN" in k)
    ]
    for path in paths:
        if path.name == ".env" or path.name.startswith(".env.") and path.name != ".env.example":
            raise ValueError("Credential file entered release allowlist")
        data = path.read_bytes()
        if any(secret in data for secret in secret_values):
            raise ValueError(f"Credential content detected in {path.relative_to(root)}")
    return paths


def main():
    root = Path.cwd()
    head = command(["git", "rev-parse", "HEAD"], root).strip()
    index = sha256_file(root / ".git/index")
    output = root / "results/v1_1/publication"
    output.mkdir(parents=True, exist_ok=True)
    logs = root / "results/v1_1/cache/publication_validation"
    logs.mkdir(parents=True, exist_ok=True)
    controls = {output / "validation.json", output / "source_manifest.json"}
    paths = [p for p in release_paths(root) if p not in controls]
    source_hashes = {str(p.relative_to(root)): sha256_file(p) for p in paths}
    clean_env = {
        k: v
        for k, v in os.environ.items()
        if not any(x in k.upper() for x in ("API_KEY", "TOKEN", "SECRET"))
        and k not in ("PYTHONPATH", "VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT")
    }
    clean_env.update(GRADIO_ANALYTICS_ENABLED="False", HF_HUB_OFFLINE="1")
    checks = []
    test_counts = {}
    with tempfile.TemporaryDirectory(prefix="adalat-release-") as temporary:
        base = Path(temporary)
        clean_env["MPLCONFIGDIR"] = str(base / "matplotlib")
        fixture, clone, baseline = base / "candidate", base / "clean-clone", base / "v1.0"
        fixture.mkdir()
        for path in paths:
            target = fixture / path.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        command(["git", "init", "--quiet"], fixture)
        command(["git", "add", "."], fixture)
        command(
            [
                "git",
                "-c",
                "user.name=Reproduction Fixture",
                "-c",
                "user.email=reproduction@example.invalid",
                "commit",
                "--quiet",
                "-m",
                "Disposable local release candidate",
            ],
            fixture,
        )
        fixture_commit = command(["git", "rev-parse", "HEAD"], fixture).strip()
        command(["git", "clone", "--quiet", "--no-local", str(fixture), str(clone)], base)
        # A second genuine clone checks the untouched historical tag, separately
        # from the candidate's combined original/post-hoc reproduction.
        command(
            [
                "git",
                "clone",
                "--quiet",
                "--no-local",
                "--single-branch",
                "--branch",
                "v1.0",
                str(root),
                str(baseline),
            ],
            base,
        )
        baseline_commit = command(["git", "rev-parse", "HEAD"], baseline).strip()
        for version, checkout in (("v1.0", baseline), ("v1.1", clone)):
            jobs = [
                ("dependencies", ["uv", "sync", "--locked", "--offline"]),
                (
                    "import_location",
                    [
                        "uv",
                        "run",
                        "--locked",
                        "--offline",
                        "python",
                        "-c",
                        "import adalat_agent,pathlib; p=pathlib.Path(adalat_agent.__file__); "
                        "assert p.is_relative_to(pathlib.Path.cwd()); "
                        "print('Imports resolve inside this clean clone')",
                    ],
                ),
                ("lint", ["uv", "run", "--locked", "--offline", "ruff", "check", "."]),
                (
                    "format",
                    ["uv", "run", "--locked", "--offline", "ruff", "format", "--check", "."],
                ),
                (
                    "configuration",
                    ["uv", "run", "--locked", "--offline", "adalat-agent", "check-config"],
                ),
                (
                    "reproduce",
                    ["uv", "run", "--locked", "--offline", "adalat-agent", "reproduce-publication"],
                ),
                (
                    "check",
                    [
                        "uv",
                        "run",
                        "--locked",
                        "--offline",
                        "adalat-agent",
                        "reproduce-publication",
                        "--check",
                    ],
                ),
                ("tests", ["uv", "run", "--locked", "--offline", "pytest", "--junitxml=tests.xml"]),
            ]
            for name, args in jobs:
                print(f"Clean clone {version}: {name}", flush=True)
                text = command(args, checkout, env=clean_env)
                log = logs / f"{version}-{name}.txt"
                log.write_text(text, encoding="utf-8")
                checks.append(
                    {
                        "version": version,
                        "name": name,
                        "status": "passed",
                        "command": args,
                        "log_sha256": sha256_file(log),
                    }
                )
            suite = ET.parse(checkout / "tests.xml").getroot()
            test_counts[version] = sum(int(s.attrib["tests"]) for s in suite.findall("testsuite"))
            shutil.copyfile(checkout / "tests.xml", logs / f"{version}-tests.xml")
            changes = command(["git", "diff", "--name-only"], checkout).splitlines()
            allowed = (
                "results/charts/",
                "results/v1_1/test_evaluation/charts/",
                "results/v1_1/retrieval_dev/recall_at_8.",
            )
            unexpected = [
                p for p in changes if not (p.startswith(allowed) and p.endswith((".png", ".svg")))
            ]
            if unexpected:
                raise ValueError(f"{version} reproduction changed source/text/data: {unexpected}")
    if (
        command(["git", "rev-parse", "HEAD"], root).strip() != head
        or sha256_file(root / ".git/index") != index
    ):
        raise ValueError("Working repository HEAD/index changed")
    if any(sha256_file(root / p) != h for p, h in source_hashes.items()):
        raise ValueError("Source files changed during isolated validation")
    result = {
        "status": "passed",
        "scope": "Separate clean clones of v1.0 tag and v1.1 candidate",
        "historical_tag_commit": baseline_commit,
        "candidate_fixture_commit": fixture_commit,
        "working_repository_commit": head,
        "working_tree_snapshot": True,
        "fresh_locked_environments": True,
        "dependency_installation": "uv sync --locked --offline",
        "credentials_removed": True,
        "new_model_calls": 0,
        "remote_publication": False,
        "working_repository_head_and_index_unchanged": True,
        "test_counts": test_counts,
        "checks": checks,
    }
    write_json(output / "validation.json", result)
    write_json(
        output / "source_manifest.json",
        {
            "schema_version": "versioned-source-snapshot-v1",
            "working_tree_snapshot": True,
            "files": source_hashes,
            "excluded_control_records": [str(p.relative_to(root)) for p in sorted(controls)],
        },
    )
    archive = root / "dist/adalat-agent-v1.1-source.tar.gz"
    archive.parent.mkdir(exist_ok=True)
    with tarfile.open(archive, "w:gz") as tar:
        for path in release_paths(root):
            tar.add(path, arcname=Path("adalat-agent") / path.relative_to(root), recursive=False)
    archive.with_suffix(archive.suffix + ".sha256").write_text(
        sha256_file(archive) + "  " + archive.name + "\n"
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
