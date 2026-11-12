# Scripts

Keep reusable logic in `src/adalat_agent/`; add thin command wrappers here when
the relevant phase is implemented. Phase 0 provides the installed
`adalat-agent check-config` command instead of a second validation script.

`uv run --locked python scripts/inspect_metadata.py` inspects the real metadata
schema through the same checksummed downloader as the corpus pipeline. Use
`--all-years` for configured eligibility counts or `--sample-pdf` to inspect
the layout of an English judgment. These commands download public source
objects and log their provenance; they make no inference calls.
