"""Reserve worst-case request costs before inference; report provider tokens separately."""

from threading import Lock

from adalat_agent.config import ModelConfig
from adalat_agent.data.io import json_text
from adalat_agent.schemas import TokenUsage


class BudgetExceeded(ValueError):
    pass


def prompt_token_upper_bound(messages: list[dict], tools: list[dict]) -> int:
    # Byte-level tokenizers cannot emit more ordinary text tokens than UTF-8
    # bytes. Additional headroom covers chat templates and native tool wrappers.
    # This is a preflight bound, never reported as measured model token usage.
    return len(json_text({"messages": messages, "tools": tools}).encode("utf-8")) + 1024


class PromptBudget:
    """Reuse measured prefix usage; bound appended content by bytes.

    Chat templates can change at the generation boundary, so retain template
    headroom. Changed prefixes fall back to the full byte bound. These are
    admission bounds only; reported usage always comes from the provider.
    """

    def __init__(self):
        self.messages, self.tools, self.input_tokens = [], [], None

    def observe(self, messages: list[dict], tools: list[dict], input_tokens: int):
        self.messages = messages.copy()
        self.tools = tools.copy()
        self.input_tokens = input_tokens

    def bound(self, messages: list[dict], tools: list[dict]) -> int:
        full = prompt_token_upper_bound(messages, tools)
        prefix = len(self.messages)
        if self.input_tokens is None or messages[:prefix] != self.messages:
            return full
        # Count all replacement tool schemas if they change, retaining the old
        # schema overhead already present in measured usage as extra headroom.
        changed_tools = tools if tools != self.tools else []
        appended = prompt_token_upper_bound(messages[prefix:], changed_tools)
        return min(full, self.input_tokens + appended)


def usage_cost(usage: TokenUsage, config: ModelConfig) -> float:
    if config.input_usd_per_million_tokens is None or config.output_usd_per_million_tokens is None:
        raise BudgetExceeded("Configure verified input/output prices before inference")
    return (
        usage.input_tokens * config.input_usd_per_million_tokens
        + usage.output_tokens * config.output_usd_per_million_tokens
    ) / 1_000_000


class CostLedger:
    """Shared across a run, including both API and local-model clients.

    On an ambiguous request failure keep its full reservation: a provider may
    have generated tokens even when the client never received their usage.
    This conservative liability is separate from measured/known charges.
    """

    def __init__(self, max_cost_usd: float):
        self.max_cost_usd = max_cost_usd
        self.known_charges = 0.0
        self.uncertain_liability = 0.0
        self._reserved = 0.0
        self._lock = Lock()

    def reserve(self, input_bound: int, max_output: int, config: ModelConfig) -> float:
        amount = usage_cost(TokenUsage(input_tokens=input_bound, output_tokens=max_output), config)
        with self._lock:
            if (
                self.known_charges + self.uncertain_liability + self._reserved + amount
                > self.max_cost_usd
            ):
                raise BudgetExceeded("Run max_cost_usd would be exceeded by this request")
            self._reserved += amount
        return amount

    def settle(self, reserved: float, actual: float) -> None:
        with self._lock:
            self._reserved = max(0, self._reserved - reserved)
            self.known_charges += actual
            if actual > reserved + 1e-12:
                raise BudgetExceeded("Provider usage exceeded the conservative request reservation")

    def failed(self, reserved: float, *, definitely_rejected: bool) -> None:
        with self._lock:
            self._reserved = max(0, self._reserved - reserved)
            if not definitely_rejected:
                self.uncertain_liability += reserved
