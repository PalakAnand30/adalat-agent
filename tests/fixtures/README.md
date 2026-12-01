# Test fixtures

Keep small, synthetic judgment-like documents here for parser and retrieval
tests. Label synthetic text clearly. Real source excerpts require a documented
source, licence, access date, and attribution in `DATA_SOURCES.md`.

## Scripted smoke regression fixture

`smoke/` contains one saved scripted fixture run used to test report integrity,
tamper detection and terminal contracts. It is separate from the measured
dev/test evaluation. Its model outputs and token accounting are fixture values,
not inference results or answer-quality evidence.

Judgment excerpts in its tool messages derive from **Indian Supreme Court
Judgments, Dattam Labs / AWS Open Data**, CC BY 4.0. Extraction, cleaning and
paragraph segmentation are project transformations. Stable paragraph IDs and
the selected-document manifest retain source attribution; see
[DATA_SOURCES.md](../../DATA_SOURCES.md). Model weights, API keys and provider
response caches are not included.
