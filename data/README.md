# Local data

Raw judgments, processed paragraphs, citation graphs, retrieval indexes, and
test-set files are ignored by Git. Small synthetic test documents belong in
`tests/fixtures/`; real extracts require the attribution in `DATA_SOURCES.md`.

The recorded corpus has already been processed. Its public statistics, selected
judgments and source-object manifest are under `results/`. Local downloads record
object keys, access dates, byte counts, SHA-256 and available upstream versions/ETags.
See [BUILD_GUIDE.md](../BUILD_GUIDE.md) to restore exact source objects and rebuild
the corpus/index. Never put credentials here.

The public reproduction bundle under `results/release/inputs/` contains the frozen
evaluated questions and selected evidence excerpts. It is sufficient for report
reproduction and saved dev replay, and is separate from the full local corpus.
