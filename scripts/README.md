# Scripts

Reusable implementation lives in `src/adalat_agent/`. These wrappers support the
current data pipeline, evaluation recovery and release workflow:

| Script | Purpose |
| --- | --- |
| `inspect_metadata.py` | Inspect source metadata and optional PDF layout through the checked downloader |
| `check_retrieval_alignment.py` | Diagnose embedding-window/index alignment using local model assets |
| `resume_testset.py` | Resume bounded candidate generation without replacing recorded attempts |
| `resume_dev_credentials.py` | Resume an explicitly confirmed evaluation while preserving settings and cost limits |
| `capture_demo.py` | Capture the actual localhost saved-dev replay UI with optional Playwright tooling |
| `validate_release.py` | Check a curated candidate in a fresh clean clone and package the source release |
| `audit_publication.py` | Check selected files and reachable Git history for credentials without printing values |
| `prepare_phase_a.py` | Prepare aggregate presentation facts and a dev-only timing projection without inference |

Run scripts with the locked environment, for example `uv run --locked python
scripts/validate_release.py`. See [BUILD_GUIDE.md](../BUILD_GUIDE.md) for prerequisites
and the distinction between saved-results reproduction and new inference.

Evaluation recovery scripts require the original local run archive and the same
frozen protocol. They never authorize additional model calls on their own.
`capture_demo.py` uses localhost:7861; its episode IDs and screenshot hashes are
recorded under `docs/images/`. Release validation uses a temporary fixture commit,
never changes the working repository's HEAD/index and does not push to GitHub.
