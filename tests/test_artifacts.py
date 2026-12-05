"""Relocation must preserve checksums and reject escaping historical paths."""

import hashlib

import pytest

from adalat_agent.artifacts import artifact_path, historical_name, relocated_name
from adalat_agent.data.io import sha256_file


def test_historical_record_resolves_moved_bytes_and_detects_tampering(tmp_path):
    recorded = "results/phase7/analysis.json"
    current = "results/analysis/analysis.json"
    content = b'{"historical_path": "results/phase7"}\n'
    path = tmp_path / current
    path.parent.mkdir(parents=True)
    path.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    assert relocated_name(recorded) == current
    assert historical_name(current) == recorded
    assert artifact_path(tmp_path, recorded) == path
    assert sha256_file(artifact_path(tmp_path, recorded)) == digest
    path.write_bytes(content + b" ")
    assert sha256_file(artifact_path(tmp_path, recorded)) != digest


def test_private_legacy_archive_resolves_from_either_name(tmp_path):
    old = tmp_path / "results/phase6/scores.jsonl"
    old.parent.mkdir(parents=True)
    old.write_text("{}\n")
    assert artifact_path(tmp_path, "results/judging/scores.jsonl") == old
    assert artifact_path(tmp_path, "results/phase6/scores.jsonl") == old
    current = tmp_path / "results/judging/scores.jsonl"
    current.parent.mkdir(parents=True)
    current.write_text("{}\n")
    assert artifact_path(tmp_path, "results/phase6/scores.jsonl") == current


@pytest.mark.parametrize("name", ["/etc/passwd", "../private", "results/../../private"])
def test_historical_paths_cannot_escape_root(tmp_path, name):
    with pytest.raises(ValueError, match="within its root"):
        artifact_path(tmp_path, name)
