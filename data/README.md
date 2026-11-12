# Local data

Raw judgments, processed paragraphs, citation graphs, retrieval indexes, and
test-set files are ignored by Git. Small synthetic test documents belong in
`tests/fixtures/`; real extracts require the attribution in `DATA_SOURCES.md`.

Phase 1 must record each downloaded object key, access date, byte count, SHA-256,
and any upstream version/ETag in `data/download_manifest.jsonl`. Store corpus
statistics in `results/corpus_stats.json`. Neither file exists until processing
has actually run. Never put credentials here.
