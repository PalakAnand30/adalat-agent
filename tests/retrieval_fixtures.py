"""Labelled synthetic tokenizer/encoder: no pretrained weights or network calls."""

import re
from pathlib import Path

import numpy as np

from adalat_agent.config import load_configs
from adalat_agent.retrieval.core import tokenize
from adalat_agent.retrieval.schemas import RetrievalRecord


class TinyTokenizer:
    def num_special_tokens_to_add(self, pair=False):
        return 2

    def __call__(self, text, **kwargs):
        offsets = [(match.start(), match.end()) for match in re.finditer(r"\S+", text)]
        return {"input_ids": list(range(len(offsets))), "offset_mapping": offsets}


class TinyEncoder:
    tokenizer = TinyTokenizer()
    dimension = 3
    provenance = {"backend": "synthetic_test_encoder", "revision": "fixture-v1"}

    def __init__(self):
        self.calls = []

    def encode(self, texts, *, progress=False):
        self.calls.append(texts)
        vectors = []
        for text in texts:
            words = tokenize(text)
            vector = np.array(
                [
                    sum(word in {"bail", "detention", "liberty", "custody"} for word in words),
                    sum(word in {"motor", "accident", "compensation", "insurer"} for word in words),
                    0.25,
                ],
                dtype=np.float32,
            )
            vectors.append(vector / np.linalg.norm(vector))
        return np.array(vectors, dtype=np.float32)


def tiny_config():
    config = load_configs(Path(__file__).resolve().parents[1] / "configs").retrieval
    return config.model_copy(
        update={
            "dense": config.dense.model_copy(
                update={"max_sequence_tokens": 8, "window_overlap_tokens": 2, "batch_size": 4}
            ),
            "sanity": config.sanity.model_copy(
                update={"queries": 4, "query_words": 2, "min_paragraph_words": 6}
            ),
        }
    )


def tiny_records():
    rows = [
        (
            "a",
            2018,
            "bail_personal_liberty",
            "generic words " * 12 + "bail liberty detention custody",
        ),
        (
            "b",
            2020,
            "motor_accident_compensation",
            "motor accident compensation insurer assessment",
        ),
        ("c", 2010, "bail_personal_liberty", "court constitutional ordinary procedural words"),
        ("d", 2022, "motor_accident_compensation", "generic ordinary assessment court other words"),
    ]
    return [
        RetrievalRecord(
            doc_id=doc,
            para_id=f"{doc}#p1",
            case_name=f"Synthetic {doc} v. State",
            year=year,
            area=area,
            text=text,
        )
        for doc, year, area, text in rows
    ]
