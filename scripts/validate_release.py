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
    output = root / "results/release"
    output.mkdir(parents=True, exist_ok=True)
    logs = output / "validation_logs"
    logs.mkdir(exist_ok=True)
    paths = release_paths(root)
    clean_env = {
        k: v
        for k, v in os.environ.items()
        if not any(x in k.upper() for x in ("API_KEY", "TOKEN", "SECRET"))
        and k not in ("PYTHONPATH", "VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT")
    }
    clean_env["GRADIO_ANALYTICS_ENABLED"] = "False"
    clean_env["HF_HUB_OFFLINE"] = "1"
    checks = []
    with tempfile.TemporaryDirectory(prefix="adalat-release-") as temporary:
        base = Path(temporary)
        fixture, clone = base / "candidate", base / "clean-clone"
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
                    "import adalat_agent,pathlib; "
                    "p=pathlib.Path(adalat_agent.__file__); "
                    "assert p.is_relative_to(pathlib.Path.cwd()); "
                    "print('Imports resolve inside the clean clone')",
                ],
            ),
            ("lint", ["uv", "run", "--locked", "--offline", "ruff", "check", "."]),
            ("format", ["uv", "run", "--locked", "--offline", "ruff", "format", "--check", "."]),
            (
                "configuration",
                ["uv", "run", "--locked", "--offline", "adalat-agent", "check-config"],
            ),
            (
                "corpus_report",
                ["uv", "run", "--locked", "--offline", "adalat-agent", "report-corpus"],
            ),
            (
                "retrieval_report",
                ["uv", "run", "--locked", "--offline", "adalat-agent", "report-retrieval"],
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
            print(f"Clean clone: {name}", flush=True)
            text = command(args, clone, env=clean_env)
            (logs / (name + ".txt")).write_text(text, encoding="utf-8")
            checks.append(
                {
                    "name": name,
                    "status": "passed",
                    "command": args,
                    "log_sha256": sha256_file(logs / (name + ".txt")),
                }
            )
        shutil.copyfile(clone / "tests.xml", logs / "tests.xml")
        # Scientific text and tables must be identical. Raster/vector pixels
        # are not compared across platforms; same-host hashes are recorded.
        changed = command(["git", "diff", "--name-only"], clone).splitlines()
        unexpected = [p for p in changed if not p.startswith("results/charts/")]
        if unexpected:
            raise ValueError("Clean reproduction changed release files: " + ", ".join(unexpected))
    if (
        command(["git", "rev-parse", "HEAD"], root).strip() != head
        or sha256_file(root / ".git/index") != index
    ):
        raise ValueError("Working repository HEAD/index changed")
    result = {
        "status": "passed",
        "validation_scope": "Disposable local candidate Git clone",
        "remote_publication": "not performed by this validation; publication is a separate step",
        "fixture_commit": fixture_commit,
        "working_repository_commit": head,
        "working_repository_head_and_index_unchanged": True,
        "fresh_virtual_environment": True,
        "installed_from_lockfile": True,
        "credentials_removed_from_environment": True,
        "new_model_calls": 0,
        "checks": checks,
        "chart_files_changed_in_same_host_clone": changed,
        "input_manifest_sha256": sha256_file(root / "results/release/inputs/manifest.json"),
    }
    write_json(output / "validation.json", result)
    metrics = json.loads((root / "results/metrics.json").read_text())
    suite = ET.parse(logs / "tests.xml").getroot()
    test_count = sum(int(s.attrib["tests"]) for s in suite.findall("testsuite"))
    phase8 = root / "results/phase8"
    phase8.mkdir(exist_ok=True)
    artifacts = [
        root / "README.md",
        root / "cv_bullets.md",
        root / "results/metrics.json",
        root / "results/phase7/analysis.json",
        output / "validation.json",
        output / "inputs/manifest.json",
        root / "docs/images/screenshots.json",
    ]
    artifacts += sorted((root / "docs/images").glob("demo_*.png"))
    complete = {
        "phase": 8,
        "status": "local_release_complete; external publication pending",
        "human_verified": False,
        "new_model_calls": 0,
        "test_count": test_count,
        "dataset_hashes": metrics["dataset_hashes"],
        "cumulative_cost": metrics["cumulative_cost"],
        "working_repository_head_and_index_unchanged": True,
        "remote_publication": False,
        "artifacts": {str(p.relative_to(root)): sha256_file(p) for p in artifacts},
        "source_sha256": {
            str(p.relative_to(root)): sha256_file(p)
            for p in sorted((root / "src/adalat_agent").rglob("*.py"))
        },
        "lockfile_sha256": sha256_file(root / "uv.lock"),
        "screenshots": "Actual browser replay of saved dev answers, visually inspected",
        "release_archive": "dist/adalat-agent-source.tar.gz",
        "clean_clone": "passed in a fresh locked environment; see release/validation.json",
    }
    write_json(phase8 / "completion.json", complete)
    for name in ("results/manifest.json", "results/evaluation/implementation_status.json"):
        path = root / name
        state = json.loads(path.read_text())
        state.update(
            status="phase8_local_release_ready",
            phase8={
                "completion_path": "results/phase8/completion.json",
                "validation_path": "results/release/validation.json",
                "human_verified": False,
                "new_model_calls": 0,
                "remote_publication": False,
            },
        )
        if "phase" in state:
            state.update(
                phase="8",
                phase_complete=False,
                publication_status="local release complete; remote publication pending",
                offline_tests=f"passed; {test_count} tests in a fresh clean clone",
            )
        write_json(path, state)
    final_paths = release_paths(root)
    manifest = {
        "schema_version": "source-release-v1",
        "working_repository_commit": head,
        "working_tree_snapshot": True,
        "remote_publication": False,
        "files": {
            str(p.relative_to(root)): sha256_file(p)
            for p in final_paths
            if p != output / "source_manifest.json"
        },
    }
    write_json(output / "source_manifest.json", manifest)
    archive = root / "dist/adalat-agent-source.tar.gz"
    archive.parent.mkdir(exist_ok=True)
    with tarfile.open(archive, "w:gz") as tar:
        for path in release_paths(root):
            tar.add(path, arcname=Path("adalat-agent") / path.relative_to(root), recursive=False)
    (archive.parent / "SHA256SUMS").write_text(
        sha256_file(archive) + "  " + archive.name + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
    print(f"Source archive: {archive.name} ({archive.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
