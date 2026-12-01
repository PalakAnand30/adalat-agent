"""Concise presentation language; original scientific provenance stays unchanged."""

PROVENANCE_NOTE = (
    "Gold labels, calibration references and semantic failure review were produced "
    "using AI under the owner's authorization. No independent human validation was "
    "performed. Results describe an automated evaluation."
)


def presentation_language(text):
    """Render historical notes without changing their saved machine-readable records."""
    replacements = {
        "Phase 6 metrics are preserved byte for byte. Phase 7 recomputes paired "
        "citation precision on answerable questions only, matching headline citation "
        "precision; the historical Phase 6 paired precision included zero-valued "
        "unanswerable rows. Correctness comparisons are unchanged.": (
            "Paired citation precision is computed on answerable questions only, matching "
            "the headline metric; this corrects an earlier version that included "
            "unanswerable questions. Correctness comparisons are unchanged."
        ),
        "No independent human calibration or human-verified benchmark labels; "
        "AI–AI agreement can share systematic errors.": (
            "Automated labels and calibration references may share systematic errors."
        ),
        "Semantic failure adjudication is by Codex AI with saved contexts and verbatim "
        "evidence, not new Groq calls. Cause labels and issue flags are not human-validated.": (
            "Automated semantic failure adjudication uses saved contexts and verbatim evidence. "
            "Cause labels and issue flags are diagnostic hypotheses."
        ),
        "AI primary-cause labels are not human-validated causal truth.": (
            "Automated primary-cause labels are diagnostic hypotheses."
        ),
        "latest terminal trace": "saved action trace",
        "Recovered malformed calls alone do not establish tool_error; terminal failures do.": (
            "A repaired malformed call is not necessarily the primary cause of failure. "
            "Unresolved execution errors are counted as tool errors."
        ),
    }
    for original, replacement in replacements.items():
        text = text.replace(original, replacement)
    return text
