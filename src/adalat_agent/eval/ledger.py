"""Durable request reservations, shared by all Phase 5 live runs.

A process may die after a provider received a request but before usage arrives.
Write the reservation before sending; on restart retain its full liability.
The evaluation driver holds an exclusive process lock while using this ledger.
"""

import json
import math
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from adalat_agent.data.io import json_text
from adalat_agent.models.budget import CostLedger


def append_jsonl(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json_text(value) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    # Never silently discard a truncated record or rewrite append-only history.
    data = path.read_text(encoding="utf-8")
    if data and not data.endswith("\n"):
        raise ValueError(f"Incomplete JSONL record in {path}; inspect before resuming")
    return [json.loads(line) for line in data.splitlines()]


def ledger_state(path: Path) -> tuple[float, float, dict]:
    known, uncertain, active = 0.0, 0.0, {}
    seen = set()
    for row in read_jsonl(path):
        identifier = row["reservation_id"]
        if row["event"] == "reserve":
            if identifier in seen or not math.isfinite(row["amount"]) or row["amount"] < 0:
                raise ValueError("Invalid or duplicate durable cost reservation")
            seen.add(identifier)
            active[identifier] = row["amount"]
        else:
            if identifier not in active:
                raise ValueError("Cost settlement has no matching reservation")
            amount = active.pop(identifier)
            if row["event"] == "settle" and math.isfinite(row["actual"]) and row["actual"] >= 0:
                known += row["actual"]
            elif row["event"] == "uncertain":
                uncertain += amount
            elif row["event"] != "rejected":
                raise ValueError("Invalid durable cost event")
    return known, uncertain, active


class PersistentCostLedger(CostLedger):
    def __init__(self, path: Path, max_cost_usd: float):
        super().__init__(max_cost_usd)
        self.path = path
        self.context = {}
        self.known_charges, self.uncertain_liability, active = ledger_state(path)
        self.current = None
        for identifier, amount in active.items():
            append_jsonl(path, {"event": "uncertain", "reservation_id": identifier})
            self.uncertain_liability += amount

    def reserve(self, input_bound, max_output, config):
        if self.current is not None:
            raise ValueError("Evaluation requests must be sequential")
        amount = super().reserve(input_bound, max_output, config)
        self.current = uuid4().hex
        append_jsonl(
            self.path,
            {
                "event": "reserve",
                "reservation_id": self.current,
                "amount": amount,
                "context": self.context,
                "model_id": config.model_id,
                "input_admission_bound": input_bound,
                "max_output_tokens": max_output,
                "recorded_at": datetime.now(UTC).isoformat(),
            },
        )
        return amount

    def settle(self, reserved, actual):
        append_jsonl(
            self.path,
            {"event": "settle", "reservation_id": self.current, "actual": actual},
        )
        self.current = None
        super().settle(reserved, actual)

    def failed(self, reserved, *, definitely_rejected):
        append_jsonl(
            self.path,
            {
                "event": "rejected" if definitely_rejected else "uncertain",
                "reservation_id": self.current,
            },
        )
        self.current = None
        super().failed(reserved, definitely_rejected=definitely_rejected)
