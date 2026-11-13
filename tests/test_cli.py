"""The installed entry point validates setup without credentials or network access."""

import os
import subprocess
import sys
from pathlib import Path

from adalat_agent.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_installed_package_checks_real_configs_without_credentials():
    environment = {name: value for name, value in os.environ.items() if name != "GROQ_API_KEY"}
    result = subprocess.run(
        [sys.executable, "-m", "adalat_agent", "check-config"],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert "Configuration valid" in result.stdout
    assert "Setup check only" in result.stdout


def test_missing_config_directory_exits_with_an_actionable_error(tmp_path, capsys):
    assert main(["check-config", "--config-dir", str(tmp_path)]) == 1
    assert "Configuration error:" in capsys.readouterr().err


def test_invalid_search_count_is_rejected_before_loading_a_model(capsys):
    assert main(["search", "bail", "--k", "0", "--config-dir", str(ROOT / "configs")]) == 1
    assert "greater than or equal to 1" in capsys.readouterr().err


def test_human_checkpoint_blocks_import_before_loading_models(capsys, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert main(["import-testset-review", "--config-dir", str(ROOT / "configs")]) == 1
    assert "STOP: complete" in capsys.readouterr().err
