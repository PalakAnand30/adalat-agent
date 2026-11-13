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
headnotes are not exposed as judgment-body evidence. Phase 3 commits derived
paragraph excerpts in provisional smoke traces for reproducible debugging,
under the same CC BY 4.0 attribution above. These traces retain paragraph IDs;
the selected-document manifest identifies their source judgments. Small committed test
fixtures are authored synthetic examples, not real case extracts.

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
