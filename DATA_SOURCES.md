# Data sources and attribution

Documentation checked on 2026-11-12. Phase 1 downloads are recorded in
`results/source_objects.jsonl` and the local `data/download_manifest.jsonl`.

## Primary corpus: Indian Supreme Court Judgments

- Maintainer: Dattam Labs; judgments originate from the Supreme Court's eCourts site.
- Source: [AWS registry](https://registry.opendata.aws/indian-supreme-court-judgments/).
- Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), as stated by
  the registry and [maintainer](https://github.com/vanga/indian-supreme-court-judgments).
- Documentation: the [registry-linked guide](https://github.com/vanga/indian-supreme-court-judgments/blob/main/opendata/docs/dataset.md)
  flags itself as outdated and redirects to the maintainer README. Both were read.
- Location: public unsigned S3 bucket `indian-supreme-court-judgments`, `ap-south-1`.
  Current documentation recommends TAR archives and parquet metadata for bulk
  access, with individual PDF/JSON objects for targeted access.
- Downloaded objects: yearly parquet metadata, English archive indexes, and
  targeted English PDFs. The source-object manifest records exact keys, URLs,
  access timestamps, byte counts, ETags, version IDs when provided, and SHA-256.
  The current selection is recorded in `results/selected_documents.jsonl`.

Retain attribution and licence links with redistributed derived files and
describe modifications (text extraction, cleaning, paragraph segmentation,
citation resolution). Attribution (exact access times are in the manifest):
“Indian Supreme Court Judgments, Dattam Labs, accessed on 2026-11-12
from the AWS Open Data Registry; CC BY 4.0. Modified for Adalat Agent.” Keep
raw and processed data ignored by default.

Committed derived metadata, citation aliases, and source records carry this
CC BY 4.0 attribution. Full PDFs and extracted paragraphs remain local. The
metadata's HTML subject summaries are used for keyword selection; editorial
headnotes are not exposed as judgment-body evidence. The scripted smoke regression
fixture under `tests/fixtures/smoke/` includes derived judgment excerpts under
the same CC BY 4.0 attribution above. Its model responses are scripted contract
checks, not measured answer-quality results. Paragraph IDs and the selected-document
manifest identify the source judgments. Other parser fixtures are authored
synthetic examples and are labelled as such.

## Optional sources: not used

| Source | Licence status | Decision |
| --- | --- | --- |
| [IL-TUR](https://huggingface.co/datasets/Exploration-Lab/IL-TUR) | Not checked | Do not download or redistribute until verified |
| [India Code](https://www.indiacode.nic.in/) | Not checked | Deferred until core completion and licence review |

## Model assets and fixtures

The selected embedding model,
[`sentence-transformers/all-MiniLM-L6-v2`](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2),
is labelled Apache 2.0 by its model card. Its repository revision is recorded
in `configs/retrieval.yaml`; no weights are included. The card describes a
short-text encoder with input truncation, which Phase 2 must handle explicitly.

Phase 2 downloaded the pinned inference assets to ignored `data/models/` on
2026-11-12. `results/retrieval_index.json` records the exact model revision and
SHA-256 of each asset used, including safetensors weights and tokenizer files.
No weights or derived embeddings are committed. The frozen diagnostic queries
under `results/retrieval_sanity/` contain short derived judgment excerpts and
retain the primary corpus's CC BY 4.0 attribution in their freeze manifest.

Ollama's [`llama3.1:8b`](https://ollama.com/library/llama3.1:8b) is subject to
the Llama 3.1 Community License. Groq serves the larger model remotely. Do not
commit model weights, secrets, or cached responses by default. Record any new
data source and its licence before using it; synthetic test fixtures must be
labelled as synthetic and require no third-party attribution.

Phase 4's draft questions and evidence quotes are derived from this same
CC BY 4.0 corpus. Private candidate plans retain document IDs, paragraph IDs,
exact excerpt offsets, and the frozen corpus hash. Human review exports show
full support paragraphs, case names and original PDF page ranges. Keep these
local with the held-out questions; the public generation manifests contain
aggregate counts and provenance only. Any later release of derived questions
must retain the corpus attribution above and identify model-assisted drafting.

## Phase 8 derived-data release

The evaluated dev/test questions and selected supporting/cited paragraphs are
now explicitly released in `results/release/inputs/`. The test evaluation was
completed before release. Exact frozen question bytes and their original
SHA-256 hashes are preserved; model-assisted drafting and automated verification
remain recorded. See the [evaluation provenance](README.md#evaluation-provenance)
for the review method and its limitations.

Judgment excerpts and metadata are attributed to **Dattam Labs, Indian Supreme
Court Judgments, AWS Open Data**, under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with the
[dataset source](https://registry.opendata.aws/indian-supreme-court-judgments/).
Changes include PDF text extraction, cleaning, paragraph segmentation and
excerpt selection; questions and evaluation annotations add model-generated text.
`documents.json` retains case names, dates and original AWS PDF/metadata keys;
`paragraphs.jsonl` retains stable IDs and PDF page ranges. No endorsement by the
dataset maintainer or Court is implied.

The release contains no PDFs, model weights, embeddings, provider response
caches, credentials or private model reasoning. Normalized judge decisions,
final answers and public tool actions are included for audit and arithmetic
reproduction. Repository code is licensed under [Apache-2.0](LICENSE); judgment
data retains its CC BY 4.0 attribution. This notice does not relicense third-party
model assets.

## Additional retrieval development assets

The development investigation uses
[`BAAI/bge-base-en-v1.5`](https://huggingface.co/BAAI/bge-base-en-v1.5),
revision `a5beb1e3e68b9ab74eb54cfd186867f64f240e1a`, under the model card's
MIT licence. Its documented query instruction is applied to queries only;
passages receive no prefix. Downloaded weights and newly derived embeddings
stay in ignored directories. The new index manifest records asset checksums,
window settings and runtime provenance separately from the original index.

The new retrieval-development questions and evidence quotes derive from the
same Dattam Labs CC BY 4.0 corpus. They were drafted by the configured API
model and screened automatically, without independent human verification.
The saved selection policy excludes entire test-gold documents through an
ID-only projection, and also excludes dev-gold documents. Raw draft records
remain available; whitespace-only evidence-quote restoration is recorded
separately and does not change question wording. Corpus attribution and the
limitations on inferred legal relevance continue to apply.

## Post-hoc comparison artifacts

`results/v1_1/test_evaluation/` contains the separately saved comparison over the
already released frozen questions. Its selected paragraph text, answer citations
and public tool traces derive from the same Dattam Labs corpus and retain the
CC BY 4.0 attribution above. The transformations remain extraction, cleaning,
segmentation and excerpt selection; answers and evaluation annotations are
model-generated. Normalized judge replies, including rejected formatting
attempts, are retained for audit. Raw provider caches and credentials stay local.
The disclosed missing-score exception changes reporting eligibility, without
changing frozen questions, gold labels or original results. It adds no human
validation claim and no new data source.

The optional worksheet under `results/v1_1/spot_check/` displays selected frozen
questions, answers and full support paragraphs under the same corpus attribution
and CC BY 4.0 terms above. Its empty template is not a human annotation. Actual
author labels, if supplied later, remain separate from the frozen benchmark;
their authorship is recorded explicitly, without a new source of judgment text.
