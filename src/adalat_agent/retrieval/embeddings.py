"""Pinned local Sentence Transformers encoder and lossless token-window coverage."""

import os
from importlib.metadata import version
from pathlib import Path

import numpy as np

from adalat_agent.config import DenseConfig
from adalat_agent.data.io import sha256_file
from adalat_agent.retrieval.schemas import DenseWindow

# Fetch only the PyTorch/safetensors inference assets, not alternative runtimes.
MODEL_FILES = [
    "1_Pooling/config.json",
    "config.json",
    "config_sentence_transformers.json",
    "modules.json",
    "sentence_bert_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.txt",
    "model.safetensors",
    "README.md",
    "LICENSE*",
]


def fetch_model(root: Path, config: DenseConfig, *, offline: bool = False) -> Path:
    from huggingface_hub import snapshot_download

    cache = root / config.model_cache_dir
    os.environ.setdefault("HF_XET_CACHE", str(cache / "xet"))
    snapshot = Path(
        snapshot_download(
            config.model_id,
            revision=config.revision,
            cache_dir=cache / "hub",
            token=False,
            local_files_only=offline,
            allow_patterns=MODEL_FILES,
            max_workers=4,
        )
    )
    if snapshot.name != config.revision:
        raise ValueError("Downloaded model snapshot does not match the pinned revision")
    if not (snapshot / "model.safetensors").is_file():
        raise ValueError("Embedding snapshot is missing safetensors weights")
    return snapshot


class SentenceEncoder:
    """All inference runs locally on CPU; no hosted embedding endpoint is used."""

    def __init__(self, root: Path, config: DenseConfig, *, offline: bool = True):
        import torch
        from sentence_transformers import SentenceTransformer

        torch.manual_seed(42)
        torch.set_num_threads(config.threads)
        torch.use_deterministic_algorithms(True)
        snapshot = fetch_model(root, config, offline=offline)
        self.model = SentenceTransformer(
            str(snapshot),
            device=config.device,
            local_files_only=True,
            trust_remote_code=False,
            model_kwargs={"dtype": torch.float32},
        )
        if config.max_sequence_tokens > self.model.max_seq_length:
            raise ValueError(
                "Configured window exceeds the embedding model's supported input length"
            )
        self.model.max_seq_length = config.max_sequence_tokens
        self.tokenizer = self.model.tokenizer
        if not self.tokenizer.is_fast:
            raise ValueError("A fast tokenizer with character offsets is required")
        self.config = config
        self.dimension = self.model.get_embedding_dimension()
        self.provenance = {
            "backend": "sentence_transformers",
            "model_id": config.model_id,
            "revision": config.revision,
            "device": config.device,
            "dtype": "float32",
            "seed": 42,
            "libraries": {
                name: version(name)
                for name in (
                    "sentence-transformers",
                    "transformers",
                    "torch",
                    "tokenizers",
                    "numpy",
                )
            },
            "files": {
                str(path.relative_to(snapshot)): sha256_file(path)
                for path in sorted(snapshot.rglob("*"))
                if path.is_file()
            },
        }

    def encode(self, texts: list[str], *, progress: bool = False) -> np.ndarray:
        embeddings = self.model.encode(
            texts,
            batch_size=self.config.batch_size,
            show_progress_bar=progress,
            convert_to_numpy=True,
            normalize_embeddings=True,
            prompt="",
        )
        embeddings = np.ascontiguousarray(embeddings, dtype=np.float32)
        if not np.isfinite(embeddings).all():
            raise ValueError("Embedding model returned non-finite vectors")
        return embeddings


def token_windows(
    text: str, para_id: str, record_index: int, tokenizer, max_tokens: int, overlap: int
) -> list[DenseWindow]:
    """Cover every non-whitespace token while preserving original character spans.

    Cutting a wordpiece sequence can change tokenization at the new boundary.
    Retokenize each substring and shrink it if necessary before encoding it.
    """
    special = tokenizer.num_special_tokens_to_add(pair=False)
    payload = max_tokens - special
    if payload <= 0 or not 0 <= overlap < payload:
        raise ValueError("Window overlap must be smaller than the usable token budget")
    encoded = tokenizer(
        text, add_special_tokens=False, truncation=False, return_offsets_mapping=True, verbose=False
    )
    offsets = [(start, end) for start, end in encoded["offset_mapping"] if end > start]
    windows = []
    start = 0
    while start < len(offsets):
        end = min(start + payload, len(offsets))
        while end > start:
            left, right = offsets[start][0], offsets[end - 1][1]
            count = len(
                tokenizer(
                    text[left:right], add_special_tokens=False, truncation=False, verbose=False
                )["input_ids"]
            )
            if count <= payload:
                break
            end -= 1
        if end <= start:
            raise ValueError("A single token cannot fit within the embedding window")
        windows.append(
            DenseWindow(
                para_id=para_id,
                record_index=record_index,
                start_char=left,
                end_char=right,
                token_count=count + special,
            )
        )
        if end == len(offsets):
            break
        start = max(start + 1, end - overlap)
    if not windows:
        raise ValueError(f"No embeddable text in paragraph {para_id}")
    return windows
