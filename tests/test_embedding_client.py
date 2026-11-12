"""Local tokenizer and worker transport checks without pretrained model files."""

import io
import json
from pathlib import Path

import numpy as np
import pytest
from retrieval_fixtures import tiny_config
from tokenizers import Tokenizer, models, pre_tokenizers, processors

from adalat_agent.data.io import sha256_file
from adalat_agent.retrieval.embeddings import EmbeddingClient, OffsetTokenizer, token_windows


@pytest.fixture
def local_tokenizer(tmp_path):
    tokenizer = Tokenizer(
        models.WordLevel(
            {"[UNK]": 0, "[CLS]": 1, "[SEP]": 2, "bail": 3, "court": 4}, unk_token="[UNK]"
        )
    )
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    tokenizer.post_processor = processors.TemplateProcessing(
        single="[CLS] $A [SEP]", special_tokens=[("[CLS]", 1), ("[SEP]", 2)]
    )
    tokenizer.save(str(tmp_path / "tokenizer.json"))
    return tmp_path


def test_parent_tokenizer_counts_special_tokens_and_covers_full_text(local_tokenizer):
    tokenizer = OffsetTokenizer(local_tokenizer / "tokenizer.json")
    assert tokenizer.num_special_tokens_to_add() == 2
    text = "bail court " * 12
    windows = token_windows(text, "synthetic#p1", 0, tokenizer, 8, 2)
    assert all(window.token_count <= 8 for window in windows)
    assert windows[-1].end_char == len(text.rstrip())
    assert tokenizer("bail court")["input_ids"] == [3, 4]


@pytest.fixture
def worker_stub(monkeypatch, local_tokenizer):
    monkeypatch.setattr(
        "adalat_agent.retrieval.embeddings.fetch_model", lambda *_args, **_kw: local_tokenizer
    )
    state = {}

    class Process:
        def __init__(self, command, **kwargs):
            assert "adalat_agent.retrieval.embedding_worker" in command
            output = Path(command[-1]) / "vectors.npy"
            np.save(output, np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float32))
            ready = {"status": "ready", "dimension": 3, "provenance": {"backend": "synthetic"}}
            encoded = {"status": "encoded", "sha256": sha256_file(output)}
            self.stdin = io.StringIO()
            self.stdout = io.StringIO(json.dumps(ready) + "\n" + json.dumps(encoded) + "\n")
            state["process"] = self

        def poll(self):
            return 0

    monkeypatch.setattr("adalat_agent.retrieval.embeddings.subprocess.Popen", Process)
    return state


def test_worker_vectors_are_verified_and_never_serialized_as_json(tmp_path, worker_stub):
    client = EmbeddingClient(tmp_path, tiny_config().dense)
    try:
        vectors = client.encode(["bail", "court"])
        assert vectors.shape == (2, 3)
        assert np.array_equal(vectors[0], [1, 0, 0])
        request = json.loads(worker_stub["process"].stdin.getvalue())
        assert request["texts"] == ["bail", "court"]
        assert client.provenance["execution"] == "persistent_subprocess"
    finally:
        client.close()


def test_dead_worker_returns_an_error_instead_of_empty_embeddings(tmp_path, worker_stub):
    client = EmbeddingClient(tmp_path, tiny_config().dense)
    worker_stub["process"].stdout = io.StringIO("")
    try:
        with pytest.raises(ValueError, match="worker stopped unexpectedly"):
            client.encode(["bail"])
    finally:
        client.close()
