"""Append-only evaluation attempts keep failures and retries visible."""

from typing import Literal

from pydantic import Field

from adalat_agent.schemas import Contract, Prediction


class EvaluationRecord(Contract):
    run_id: str
    split: Literal["dev", "test"]
    attempt: int = Field(ge=1)
    prediction: Prediction


ERROR_STATUSES = {"model_error", "tool_error", "cost_exhausted"}
