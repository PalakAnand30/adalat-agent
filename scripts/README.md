# Scripts

Keep reusable logic in `src/adalat_agent/`; add thin command wrappers here when
the relevant phase is implemented. Phase 0 provides the installed
`adalat-agent check-config` command instead of a second validation script.

`uv run --locked python scripts/inspect_metadata.py` inspects the real metadata
schema through the same checksummed downloader as the corpus pipeline. Use
`--all-years` for configured eligibility counts or `--sample-pdf` to inspect
the layout of an English judgment. These commands download public source
objects and log their provenance; they make no inference calls.

`uv run --locked python scripts/check_retrieval_alignment.py` re-encodes a
fixed sample of indexed windows and checks whole-paragraph self-retrieval. It
uses only the cached local embedding model and saves its audit under `results/`.
This investigates index integrity without changing frozen lookup queries or
retrieval settings.

`uv run --locked python scripts/resume_dev_credentials.py --run-id RUN_ID`
prints the preflight for an existing live dev run. Add `--confirm` to alternate
`GROQ_API_KEY` and `GROQ_API_KEY2` between episodes. This keeps the configured
model, frozen source/settings, seeded schedule and cumulative spending cap.
Credential values are selected in memory and never logged; the append-only
`credential_sessions.jsonl` records environment-variable names and the wrapper
hash. Definitive authentication/quota rejections try the other supplied key;
other failures stop. If both keys reject, progress remains saved for later
resumption. Groq quotas apply at organization level, so additional keys do not
necessarily provide additional capacity. No automatic tier upgrade occurs.
