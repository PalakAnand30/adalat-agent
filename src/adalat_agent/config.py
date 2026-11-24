"""Typed setup configuration shared by later pipeline phases.

Loading these files never downloads data, contacts a model, or starts evaluation.
Validation catches misspelled settings and invalid budgets before paid work.
"""

from pathlib import Path
from typing import Annotated, Any, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator

PositiveFloat = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Fraction = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
ToolName = Literal["search_judgments", "read_document", "get_citations", "lookup_case", "finish"]
TOOLS = {"search_judgments", "read_document", "get_citations", "lookup_case", "finish"}


class Config(BaseModel):
    """Reject unknown keys rather than silently ignoring configuration mistakes."""

    model_config = ConfigDict(extra="forbid", strict=True)


class SourceConfig(Config):
    registry_url: str
    documentation_url: str
    bucket: str
    region: str
    licence: Literal["CC-BY-4.0"]
    unsigned: Literal[True]


class SelectionConfig(Config):
    language: Literal["english"]
    year_from: int = Field(ge=1950)
    year_to: int = Field(ge=1950)
    target_documents: int = Field(ge=400, le=600)
    seed: int
    areas: dict[str, list[str]] = Field(min_length=2, max_length=3)
    required_context: dict[str, list[str]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_selection(self) -> Self:
        if self.year_from > self.year_to:
            raise ValueError("year_from must not exceed year_to")
        if any(
            not keywords or any(not word.strip() for word in keywords)
            for keywords in self.areas.values()
        ):
            raise ValueError("Every area needs nonempty keyword phrases")
        if not self.required_context.keys() <= self.areas.keys():
            raise ValueError("Required context refers to an unknown legal area")
        if any(
            not words or any(not word.strip() for word in words)
            for words in self.required_context.values()
        ):
            raise ValueError("Required context needs nonempty keyword phrases")
        return self


class ProcessingConfig(Config):
    min_extracted_characters: PositiveInt
    min_alphabetic_fraction: Fraction
    paragraph_id_format: Literal["{doc_id}#p{number}"]
    max_pdf_pages: PositiveInt = 400
    max_decoded_page_bytes: PositiveInt = 20000000
    require_body_marker: bool = True


class DataPaths(Config):
    raw: str
    processed: str
    download_manifest: str
    stats: str


class DataConfig(Config):
    source: SourceConfig
    selection: SelectionConfig
    processing: ProcessingConfig
    paths: DataPaths


class BM25Config(Config):
    implementation: Literal["rank_bm25"]
    k1: PositiveFloat
    b: Fraction
    epsilon: Fraction = 0.25


class DenseConfig(Config):
    model_id: str
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    normalize_embeddings: Literal[True]
    index_type: Literal["IndexFlatIP"]
    max_sequence_tokens: PositiveInt
    window_overlap_tokens: int = Field(ge=0)
    batch_size: PositiveInt
    device: Literal["cpu"]
    threads: PositiveInt
    model_cache_dir: str

    @model_validator(mode="after")
    def check_window(self) -> Self:
        if (
            self.max_sequence_tokens < 8
            or self.window_overlap_tokens >= self.max_sequence_tokens - 2
        ):
            raise ValueError("Embedding overlap must leave space for payload and special tokens")
        return self


class FusionConfig(Config):
    method: Literal["reciprocal_rank_fusion"]
    rank_constant: PositiveInt
    candidate_k: PositiveInt


class SanityConfig(Config):
    queries: PositiveInt
    seed: int
    recall_at: list[PositiveInt] = Field(min_length=1)
    min_paragraph_words: PositiveInt
    query_words: PositiveInt

    @model_validator(mode="after")
    def check_query_length(self) -> Self:
        if self.query_words >= self.min_paragraph_words:
            raise ValueError("Lookup query must be shorter than its source paragraph")
        return self


class RetrievalConfig(Config):
    bm25: BM25Config
    dense: DenseConfig
    fusion: FusionConfig
    top_k: PositiveInt
    index_dir: str
    sanity: SanityConfig

    @model_validator(mode="after")
    def check_candidates(self) -> Self:
        if self.fusion.candidate_k < max(self.top_k, *self.sanity.recall_at):
            raise ValueError("candidate_k must cover top_k and sanity recall cutoffs")
        return self


class BudgetConfig(Config):
    max_steps: int = Field(ge=1, le=12)
    max_total_tokens: PositiveInt
    max_output_tokens_per_call: PositiveInt
    max_tool_result_characters: PositiveInt
    max_read_paragraphs: int = Field(ge=1, le=15)
    validation_error_retries: Literal[1]
    truncation_marker: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_token_budget(self) -> Self:
        if self.max_output_tokens_per_call > self.max_total_tokens:
            raise ValueError("Per-call output budget exceeds total token budget")
        return self


class AgentConfig(Config):
    prompt_version: str = Field(min_length=1)
    seed: int
    temperature: float = Field(ge=0, le=2, allow_inf_nan=False)
    budgets: BudgetConfig
    tools: list[ToolName]
    trace_dir: str
    disclaimer: Literal["This is a research prototype, not legal advice."]

    @model_validator(mode="after")
    def check_tools(self) -> Self:
        if len(self.tools) != len(TOOLS) or set(self.tools) != TOOLS:
            raise ValueError("The core agent must expose exactly the five specified tools")
        return self


class ModelConfig(Config):
    backend: Literal["groq", "ollama"]
    model_id: str = Field(min_length=1)
    base_url: str
    api_key_env: str | None = None
    base_url_env: str | None = None
    revision: str | None
    input_usd_per_million_tokens: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None
    output_usd_per_million_tokens: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None
    pricing_source: str
    availability: Literal[
        "requires_account_verification", "requires_local_installation", "catalogue_verified"
    ]
    tool_protocol: Literal["native", "json"] = "native"
    json_mode: Literal["schema", "object"] = "schema"
    context_window: PositiveInt = 16384
    max_input_tokens: PositiveInt | None = None
    request_timeout_seconds: PositiveInt = 120
    request_options: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_credentials(self) -> Self:
        if self.json_mode == "object" and (self.backend != "groq" or self.tool_protocol != "json"):
            raise ValueError("JSON object mode requires the API backend and JSON tool protocol")
        if self.max_input_tokens is not None and self.max_input_tokens > self.context_window:
            raise ValueError("max_input_tokens must not exceed context_window")
        if self.backend == "groq" and not self.api_key_env:
            raise ValueError("The API backend needs an API-key environment variable name")
        reserved = {
            "model",
            "messages",
            "tools",
            "max_tokens",
            "max_completion_tokens",
            "seed",
            "temperature",
            "stream",
            "options",
            "tool_choice",
        }
        if reserved & self.request_options.keys():
            raise ValueError(
                "request_options cannot override identities, messages, or budget controls"
            )
        return self


class ModelsConfig(Config):
    large: ModelConfig
    small: ModelConfig
    judge: Literal["large"]
    cache_dir: str

    @model_validator(mode="after")
    def check_backends(self) -> Self:
        if self.large.backend != "groq" or self.small.backend != "ollama":
            raise ValueError("Use an API large model and an Ollama small model")
        return self


class GenerationConfig(Config):
    prompt_version: str = "testset-v4"
    candidates_per_seed: Literal[1] = 1
    draft_multiplier: Literal[2] = 2
    max_seeds_per_batch: int = Field(default=2, ge=1, le=2)
    source_characters_per_seed: int = Field(default=1500, ge=800, le=1800)
    draft_output_tokens: int = Field(default=1000, ge=512, le=1000)
    check_output_tokens: int = Field(default=512, ge=256, le=1000)
    retrieval_k: int = Field(default=8, ge=4, le=20)


class TestsetConfig(Config):
    dev_path: str
    test_path: str
    dev_size: PositiveInt
    test_size: PositiveInt
    question_types: list[
        Literal[
            "single_document_fact", "multi_document_comparison", "citation_tracing", "unanswerable"
        ]
    ]
    generation: GenerationConfig = Field(default_factory=GenerationConfig)

    @model_validator(mode="after")
    def check_balance(self) -> Self:
        if len(self.question_types) != 4 or len(set(self.question_types)) != 4:
            raise ValueError("Exactly four distinct question types are required")
        if self.dev_size % 4 or self.test_size % 4:
            raise ValueError("Each split must balance evenly across question types")
        if self.dev_path == self.test_path:
            raise ValueError("Dev and test paths must be distinct")
        return self


class BootstrapConfig(Config):
    resamples: PositiveInt
    confidence_level: float = Field(gt=0, lt=1, allow_inf_nan=False)
    seed: int


class CalibrationConfig(Config):
    sample_size: PositiveInt
    minimum_kappa: Fraction
    rubric_version: str = Field(min_length=1)


class CheckpointsConfig(Config):
    testset_review: str
    judge_calibration: str


class SystemConfig(Config):
    kind: Literal["closed_book", "single_shot_rag", "agent"]
    model: Literal["small", "large"]
    disabled_tools: list[ToolName]


class EvalConfig(Config):
    seed: int
    max_cost_usd: PositiveFloat
    require_confirm: Literal[True]
    require_frozen_test_hash: Literal[True]
    require_verified_items: Literal[True]
    prediction_mode: Literal["append_only"]
    manifest_path: str
    testset: TestsetConfig
    bootstrap: BootstrapConfig
    calibration: CalibrationConfig
    checkpoints: CheckpointsConfig
    systems: dict[str, SystemConfig]

    @model_validator(mode="after")
    def check_systems(self) -> Self:
        # The ablation must change only citation following, keeping its model fixed.
        expected = {
            "S1": ("closed_book", "large", []),
            "S2": ("single_shot_rag", "large", []),
            "S3": ("agent", "small", []),
            "S4": ("agent", "large", []),
            "S5": ("agent", "large", ["get_citations"]),
        }
        actual = {
            name: (system.kind, system.model, system.disabled_tools)
            for name, system in self.systems.items()
        }
        if actual != expected:
            raise ValueError("Systems must match the S1–S5 experiment design")
        return self


class ProjectConfig(Config):
    data: DataConfig
    retrieval: RetrievalConfig
    agent: AgentConfig
    models: ModelsConfig
    eval: EvalConfig


def load_configs(directory: Path = Path("configs")) -> ProjectConfig:
    """Load the five repository configs; relative paths are relative to the project root.

    Null model prices/revisions are allowed at setup time. The evaluation runner
    must resolve prices, identities, and the frozen test hash before spending.
    """
    sections = {}
    for name in ProjectConfig.model_fields:
        path = directory / f"{name}.yaml"
        with path.open(encoding="utf-8") as handle:
            content = yaml.safe_load(handle)
        if not isinstance(content, dict):
            raise ValueError(f"{path} must contain a YAML mapping")
        sections[name] = content
    return ProjectConfig.model_validate(sections)
