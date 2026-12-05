# Scripts

Reusable implementation lives in `src/adalat_agent/`. These wrappers support the
current data pipeline and release workflow:

| Script | Purpose |
| --- | --- |
| `inspect_metadata.py` | Inspect source metadata and optional PDF layout through the checked downloader |
| `check_retrieval_alignment.py` | Diagnose embedding-window/index alignment using local model assets |
| `capture_demo.py` | Capture the actual localhost saved-dev replay UI with optional Playwright tooling |
| `validate_release.py` | Check a curated candidate in a fresh clean clone and package the source release |
| `audit_publication.py` | Check selected files and reachable Git history for credentials without printing values |

Run scripts with the locked environment, for example `uv run --locked python
scripts/validate_release.py`. See [BUILD_GUIDE.md](../BUILD_GUIDE.md) for prerequisites
and the distinction between saved-results reproduction and new inference.

Historical run and recovery scripts live in [archive/](archive/README.md). They
require the original private archive and scientific source snapshot and are not
part of saved-results reproduction. Their original run limits still apply.
`capture_demo.py` uses localhost:7861; its episode IDs and screenshot hashes are
recorded under `docs/images/`. Release validation uses a temporary fixture commit,
never changes the working repository's HEAD/index and does not push to GitHub.
