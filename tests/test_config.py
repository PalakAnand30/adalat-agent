"""Offline checks of configuration failures that could invalidate later experiments."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from adalat_agent.config import ProjectConfig, load_configs

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def config_data() -> dict:
    return load_configs(ROOT / "configs").model_dump()


def test_misspelled_budget_is_rejected(config_data):
    config_data["agent"]["budgets"]["max_step"] = 12
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        ProjectConfig.model_validate(config_data)


@pytest.mark.parametrize(
    ("section", "field", "value"),
    [
        ("eval", "max_cost_usd", 0.0),
        ("eval", "max_cost_usd", float("inf")),
        ("eval", "require_confirm", False),
        ("eval", "require_frozen_test_hash", False),
        ("eval", "require_verified_items", False),
        ("eval", "prediction_mode", "overwrite"),
    ],
)
def test_unsafe_evaluation_configuration_is_rejected(config_data, section, field, value):
    config_data[section][field] = value
    with pytest.raises(ValidationError):
        ProjectConfig.model_validate(config_data)


def test_reversed_date_window_is_rejected(config_data):
    config_data["data"]["selection"]["year_from"] = 2025
    with pytest.raises(ValidationError, match="year_from"):
        ProjectConfig.model_validate(config_data)


def test_ablation_cannot_silently_switch_models(config_data):
    config_data["eval"]["systems"]["S5"]["model"] = "small"
    with pytest.raises(ValidationError, match="experiment design"):
        ProjectConfig.model_validate(config_data)


def test_finish_cannot_be_removed_from_core_tools(config_data):
    config_data["agent"]["tools"].remove("finish")
    with pytest.raises(ValidationError, match="exactly the five"):
        ProjectConfig.model_validate(config_data)


def test_dev_and_test_cannot_share_a_file(config_data):
    config_data["eval"]["testset"]["test_path"] = config_data["eval"]["testset"]["dev_path"]
    with pytest.raises(ValidationError, match="distinct"):
        ProjectConfig.model_validate(config_data)


def test_empty_yaml_has_a_readable_error(tmp_path):
    (tmp_path / "data.yaml").write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="must contain a YAML mapping"):
        load_configs(tmp_path)
