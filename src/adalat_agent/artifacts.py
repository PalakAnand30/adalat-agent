"""Resolve renamed artifacts without rewriting sealed historical JSON records.

File locations can change; recorded names, bytes and hashes remain historical.
New code writes purpose-named locations. Readers explicitly resolve old names.
"""

from pathlib import Path

RELOCATIONS = {
    "src/adalat_agent/eval/phase6.py": "src/adalat_agent/eval/test_evaluation.py",
    "src/adalat_agent/reporting/phase7_report.py": (
        "src/adalat_agent/reporting/evaluation_report.py"
    ),
    "src/adalat_agent/reporting/phase7_charts.py": (
        "src/adalat_agent/reporting/evaluation_charts.py"
    ),
    "src/adalat_agent/reporting/phase_a.py": "src/adalat_agent/reporting/documentation_audit.py",
    "results/phase7": "results/analysis",
    "results/v1_1/phase_a": "results/v1_1/documentation_audit",
    "results/v1_1/phase_b_cost_ledger.jsonl": "results/v1_1/retrieval_cost_ledger.jsonl",
    "results/v1_1/phase_b_verification.json": "results/v1_1/retrieval_verification.json",
    "results/phase3_smoke": "results/agent_smoke",
    "results/phase6_history": "results/judging_history",
    "results/phase6": "results/judging",
    "results/phase8": "results/legacy_release",
    "results/evaluation/phase5_completion.json": "results/evaluation/completion.json",
    **{
        f"scripts/{name}": f"scripts/archive/{name}"
        for name in (
            "continue_phase_b.py",
            "continue_phase_c_scoring.py",
            "phase_c.py",
            "prepare_phase_a.py",
            "resume_dev_credentials.py",
            "resume_testset.py",
        )
    },
}


def relocated_name(name):
    name = str(name)
    for old, new in RELOCATIONS.items():
        if name == old or name.startswith(old + "/"):
            return new + name[len(old) :]
    return name


def historical_name(name):
    name = str(name)
    for old, new in RELOCATIONS.items():
        if name == new or name.startswith(new + "/"):
            return old + name[len(new) :]
    return name


def artifact_path(root, recorded_name):
    name = str(recorded_name)
    if Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError("Recorded artifact path must stay within its root")
    current = root / relocated_name(name)
    # Private historical archives can still be local under their original names.
    legacy = root / historical_name(name)
    return current if current.exists() or not legacy.exists() else legacy
