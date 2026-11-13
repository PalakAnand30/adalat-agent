"""Audit saved vector/window alignment without changing retrieval settings."""

from collections import Counter
from pathlib import Path

import numpy as np

from adalat_agent.config import load_configs
from adalat_agent.data.io import sha256_file, write_json
from adalat_agent.retrieval.provenance import runtime_provenance
from adalat_agent.retrieval.schemas import SearchQuery
from adalat_agent.retrieval.store import load_current

root = Path.cwd()
config = load_configs()
engine, pointer = load_current(root, config.data, config.retrieval)
checks = []
rows = np.linspace(0, len(engine.dense.windows) - 1, 5, dtype=int)
for row in rows:
    window = engine.dense.windows[int(row)]
    record = engine.records[window.record_index]
    encoded = engine.dense.encoder.encode([record.text[window.start_char : window.end_char]])[0]
    stored = engine.dense.index.reconstruct(int(row))
    checks.append(
        {
            "window_row": int(row),
            "para_id": window.para_id,
            "cosine_to_reencoded_window": float(stored @ encoded),
            "max_absolute_error": float(np.abs(stored - encoded).max()),
        }
    )

counts = Counter(record.text for record in engine.records)
candidates = [
    record
    for record in engine.records
    if 400 <= len(record.text) <= 900 and counts[record.text] == 1
]
lookups = []
for record in candidates[:5]:
    hits = engine.search(SearchQuery(query=record.text, k=3), "dense")
    lookups.append(
        {
            "gold_para_id": record.para_id,
            "top_para_id": hits[0].para_id,
            "top_score": hits[0].score,
            "top1_is_source": hits[0].para_id == record.para_id,
        }
    )
report = {
    "purpose": "vector_alignment_and_whole_paragraph_smoke_check",
    "index": pointer,
    "runtime": runtime_provenance(root),
    "script_sha256": sha256_file(Path(__file__)),
    "window_checks": checks,
    "whole_paragraph_lookups": lookups,
    "alignment_passed": all(check["cosine_to_reencoded_window"] > 0.9999 for check in checks),
}
write_json(root / "results/retrieval_alignment_check.json", report)
print(report)
if not report["alignment_passed"]:
    raise SystemExit("Vector/window alignment failed")
