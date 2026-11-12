# Data sources and attribution

Documentation checked on 2026-11-12. No dataset files have been downloaded.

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
- Planned files: yearly `metadata/parquet/year=YYYY/metadata.parquet`, archive
  indexes, and English PDFs selected using `configs/data.yaml`. Exact keys,
  access timestamps, upstream versions/ETags, and SHA-256 hashes will be recorded
  in `data/download_manifest.jsonl` when Phase 1 runs.

Retain attribution and licence links with redistributed derived files and
describe modifications (text extraction, cleaning, paragraph segmentation,
citation resolution). Proposed attribution, with the actual access date filled
at download: “Indian Supreme Court Judgments, Dattam Labs, accessed on DATE
from the AWS Open Data Registry; CC BY 4.0. Modified for Adalat Agent.” Keep
raw and processed data ignored by default.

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

Ollama's [`llama3.1:8b`](https://ollama.com/library/llama3.1:8b) is subject to
the Llama 3.1 Community License. Groq serves the larger model remotely. Do not
commit model weights, secrets, or cached responses by default. Record any new
data source and its licence before using it; synthetic test fixtures must be
labelled as synthetic and require no third-party attribution.
