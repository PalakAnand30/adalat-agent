"""Final publication facts and three CV bullets, derived only from saved metrics."""

import json
from pathlib import Path

from adalat_agent.data.io import sha256_file, write_json

DIRECTORY = Path("results/v1_1/publication")
METRICS = DIRECTORY / "metrics.json"


def derive(root):
    paths = [
        "results/metrics.json",
        "results/corpus_stats.json",
        "results/v1_1/retrieval_investigation.json",
        "results/v1_1/test_evaluation/metrics.json",
    ]
    original, corpus, retrieval, current = [json.loads((root / p).read_text()) for p in paths]
    if current["status"] != "complete" or retrieval["end_to_end"]["status"] != "complete":
        raise ValueError("Final publication requires completed saved comparisons")
    if original["dataset_hashes"]["test"] != current["test_sha256"]:
        raise ValueError("Versions do not share the frozen test set")
    audit = retrieval["dense_audit"]
    faults = audit["stored_windows_over_limit"] + audit["uncovered_non_whitespace_spans"]
    selected = retrieval["end_to_end"]["recommended_configuration"]
    if selected != current["configuration"]:
        raise ValueError("Published retrieval choice differs from the evaluated configuration")
    s2, s4 = (current["versions"]["v1.1"][s] for s in ("S2", "S4"))
    return {
        "schema_version": "final-publication-v1.1",
        "bootstrap": current["bootstrap"],
        "test_sha256": current["test_sha256"],
        "benchmark": {
            "systems": len(original["systems"]),
            "test_questions": s2["n_questions"],
            "documents": corpus["documents"],
            "paragraphs": corpus["paragraphs"],
        },
        "comparison": {
            "label": current["label"],
            "rag_correctness": s2["answer_correctness"],
            "agent_correctness": s4["answer_correctness"],
            "rag_cost_usd": s2["cost_usd_per_task"],
            "agent_cost_usd": s4["cost_usd_per_task"],
            "agent_to_rag_cost_ratio": s4["cost_usd_per_task"]["estimate"]
            / s2["cost_usd_per_task"]["estimate"],
            "paired_agent_minus_rag": current["paired_differences"]["S4_v1_1_minus_S2_v1_1"][
                "answer_correctness"
            ],
            "paired_agent_change": current["paired_differences"]["S4_v1_1_minus_S4_v1_0"][
                "answer_correctness"
            ],
            "missing_judge_scores": len(current["missing_judge_scores"]),
            "retrieval_changed": current["retrieval_changed_from_v1_0"],
        },
        "retrieval": {
            "configurations": len(retrieval["cohorts"]["dev"]),
            "answerable_dev_questions": retrieval["cohorts"]["dev"]["bm25"]["answerable_queries"],
            "paraphrased_queries": retrieval["screening"]["accepted_queries"],
            "window_coverage_faults": faults,
            "simple_setup_bug_found": audit["simple_setup_bug_found"],
            "audit_scope": "prefixes, window coverage, normalization and index similarity",
            "selection": selected,
        },
        "sources_sha256": {p: sha256_file(root / p) for p in paths},
    }


def generate(root, *, check=False):
    facts = derive(root)
    if check:
        if json.loads((root / METRICS).read_text()) != facts:
            raise ValueError("Final publication facts did not reproduce from saved metrics")
    else:
        write_json(root / METRICS, facts)
    return {"status": "verified" if check else "generated", "new_model_calls": 0}


def difference(value):
    return (
        f"{value['estimate'] * 100:+.1f} [{value['ci_low'] * 100:+.1f}, "
        f"{value['ci_high'] * 100:+.1f}] pp (n={value['n']})"
    )


def render_cv(root):
    facts = json.loads((root / METRICS).read_text())
    benchmark, comparison, retrieval = (facts[k] for k in ("benchmark", "comparison", "retrieval"))
    delta = comparison["paired_agent_minus_rag"]
    conclusion = (
        "CI includes zero"
        if delta["ci_low"] <= 0 <= delta["ci_high"]
        else "exploratory post-hoc difference"
    )
    audit = (
        "no simple setup bug found"
        if not retrieval["simple_setup_bug_found"]
        else "setup faults recorded"
    )
    choice = (
        "retained original hybrid"
        if not comparison["retrieval_changed"]
        else "selected a new retriever on dev"
    )
    bullets = [
        (
            f"Built a custom legal research agent over {benchmark['documents']:,} judgments and "
            f"{benchmark['paragraphs']:,} paragraphs; compared {benchmark['systems']} systems on "
            f"{benchmark['test_questions']} frozen questions using automated evaluation.",
            "benchmark.documents; benchmark.paragraphs; benchmark.systems; "
            "benchmark.test_questions",
        ),
        (
            f"Measured RAG at ${comparison['rag_cost_usd']['estimate']:.6f}/task versus "
            f"${comparison['agent_cost_usd']['estimate']:.6f} for the API agent "
            f"({comparison['agent_to_rag_cost_ratio']:.1f}×); paired agent-minus-RAG correctness "
            f"{difference(delta)}, {conclusion}.",
            "comparison.rag_cost_usd; comparison.agent_cost_usd; "
            "comparison.agent_to_rag_cost_ratio; comparison.paired_agent_minus_rag",
        ),
        (
            f"Compared {retrieval['configurations']} retrieval configurations on "
            f"{retrieval['answerable_dev_questions']} answerable dev and "
            f"{retrieval['paraphrased_queries']} paraphrased queries; {audit}, {choice}; "
            f"post-hoc agent change {difference(comparison['paired_agent_change'])}.",
            "retrieval.configurations; retrieval.answerable_dev_questions; "
            "retrieval.paraphrased_queries; retrieval.simple_setup_bug_found; "
            "comparison.retrieval_changed; comparison.paired_agent_change",
        ),
    ]
    text = (
        f"# CV bullets\n\nGenerated from {METRICS}. Intervals are "
        f"{facts['bootstrap']['confidence_level'] * 100:g}% paired bootstrap "
        "intervals. The later comparison is post-hoc; missing judge scores are excluded "
        "only from affected metrics. "
        "See [evaluation provenance](README.md#evaluation-provenance).\n\n"
        + "\n".join(f"- {text} <!-- source: {METRICS}::{source} -->" for text, source in bullets)
        + "\n"
    )
    (root / "cv_bullets.md").write_text(text)
