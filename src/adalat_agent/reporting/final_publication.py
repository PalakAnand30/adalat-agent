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
    abstentions = {}
    for system in ("S2", "S4"):
        rows = [
            r
            for r in retrieval["end_to_end"]["false_abstention_visibility"]
            if r["configuration"] == selected and r["system"] == system
        ]
        abstentions[system] = {
            "false_abstentions": len(rows),
            "gold_never_retrieved": sum(not r["gold_retrieved"] for r in rows),
            "gold_seen": sum(r["gold_retrieved"] or r["gold_read"] for r in rows),
            "gold_read": sum(r["gold_read"] for r in rows),
        }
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
            "missing_correctness_bounds": current["missing_correctness_bounds"],
            "generated_answers": sum(
                s["n_questions"] for s in current["versions"]["v1.1"].values()
            ),
        },
        "retrieval": {
            "configurations": len(retrieval["cohorts"]["dev"]),
            "answerable_dev_questions": retrieval["cohorts"]["dev"]["bm25"]["answerable_queries"],
            "paraphrased_queries": retrieval["screening"]["accepted_queries"],
            "window_coverage_faults": faults,
            "simple_setup_bug_found": audit["simple_setup_bug_found"],
            "audit_scope": "prefixes, window coverage, normalization and index similarity",
            "selection": selected,
            "lexical_bm25_recall_at_8": retrieval["cohorts"]["lexical_lookup"]["bm25"]["metrics"][
                "recall_at_8"
            ],
            "lexical_hybrid_recall_at_8": retrieval["cohorts"]["lexical_lookup"][selected][
                "metrics"
            ]["recall_at_8"],
            "dev_bm25_recall_at_8": retrieval["cohorts"]["dev"]["bm25"]["metrics"]["recall_at_8"],
            "dev_hybrid_recall_at_8": retrieval["cohorts"]["dev"][selected]["metrics"][
                "recall_at_8"
            ],
            "dev_false_abstentions": abstentions,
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


def retrieval_headline(facts, *, link):
    r = facts["retrieval"]
    counts = r["dev_false_abstentions"]
    return (
        "Retrieval is the main observed bottleneck on real dev questions. "
        f"RAG saw gold in {counts['S2']['gold_seen']} of "
        f"{counts['S2']['false_abstentions']} false abstentions; the agent saw gold in "
        f"{counts['S4']['gold_seen']} of {counts['S4']['false_abstentions']} "
        f"([audit]({link}))."
    )


def audit_findings(facts):
    r, c = facts["retrieval"], facts["comparison"]
    s2, s4 = (r["dev_false_abstentions"][s] for s in ("S2", "S4"))
    both_zero = all(
        v["ci_low"] <= 0 <= v["ci_high"]
        for v in (c["paired_agent_change"], c["paired_agent_minus_rag"])
    )
    return (
        "- **Retrieval:** BM25/hybrid Recall@8 is "
        f"{r['lexical_bm25_recall_at_8']['estimate'] * 100:.1f}/"
        f"{r['lexical_hybrid_recall_at_8']['estimate'] * 100:.1f}% on lexical lookup "
        f"(n={r['lexical_bm25_recall_at_8']['n']}), versus "
        f"{r['dev_bm25_recall_at_8']['estimate'] * 100:.1f}/"
        f"{r['dev_hybrid_recall_at_8']['estimate'] * 100:.1f}% on answerable dev "
        f"(n={r['dev_bm25_recall_at_8']['n']}).\n"
        "- **False abstentions:** on selected-hybrid dev, RAG saw gold in "
        f"{s2['gold_seen']} of {s2['false_abstentions']}; the agent saw gold "
        f"(retrieved or read) in {s4['gold_seen']} of {s4['false_abstentions']} "
        f"and read gold in {s4['gold_read']}. RAG abstains when retrieval fails; "
        "the agent sometimes abstains after reading evidence.\n"
        "- **Replication:** paired agent v1.1−v1.0 "
        f"{difference(c['paired_agent_change'])}; v1.1 agent−RAG gap "
        f"{difference(c['paired_agent_minus_rag'])}. "
        + ("Both intervals include zero.\n" if both_zero else "Exploratory post-hoc intervals.\n")
    )


def render_cv(root):
    facts = json.loads((root / METRICS).read_text())
    comparison, retrieval = (facts[k] for k in ("comparison", "retrieval"))
    delta = comparison["paired_agent_minus_rag"]
    conclusion = (
        "no clear agent-minus-RAG advantage"
        if delta["ci_low"] <= 0 <= delta["ci_high"]
        else "exploratory post-hoc difference"
    )
    choice = (
        "retained original hybrid"
        if not comparison["retrieval_changed"]
        else "selected a new retriever on dev"
    )
    bullets = [
        (
            f"Audited {retrieval['configurations']} retrieval configurations: BM25/hybrid "
            f"Recall@8 {retrieval['lexical_bm25_recall_at_8']['estimate'] * 100:.1f}/"
            f"{retrieval['lexical_hybrid_recall_at_8']['estimate'] * 100:.1f}% on lexical lookup "
            f"versus {retrieval['dev_bm25_recall_at_8']['estimate'] * 100:.1f}/"
            f"{retrieval['dev_hybrid_recall_at_8']['estimate'] * 100:.1f}% on "
            f"{retrieval['answerable_dev_questions']} answerable dev questions; {choice}.",
            "retrieval.configurations; retrieval.lexical_bm25_recall_at_8; "
            "retrieval.lexical_hybrid_recall_at_8; retrieval.dev_bm25_recall_at_8; "
            "retrieval.dev_hybrid_recall_at_8; retrieval.answerable_dev_questions; "
            "comparison.retrieval_changed",
        ),
        (
            "Diagnosed dev false abstentions: RAG saw gold in "
            f"{retrieval['dev_false_abstentions']['S2']['gold_seen']} of "
            f"{retrieval['dev_false_abstentions']['S2']['false_abstentions']}; the agent saw gold "
            f"(retrieved or read) in {retrieval['dev_false_abstentions']['S4']['gold_seen']} of "
            f"{retrieval['dev_false_abstentions']['S4']['false_abstentions']} "
            f"and read gold in {retrieval['dev_false_abstentions']['S4']['gold_read']}; "
            "distinguished retrieval failure from abstention after evidence access.",
            "retrieval.dev_false_abstentions.S2.gold_seen; "
            "retrieval.dev_false_abstentions.S2.false_abstentions; "
            "retrieval.dev_false_abstentions.S4.gold_seen; "
            "retrieval.dev_false_abstentions.S4.false_abstentions; "
            "retrieval.dev_false_abstentions.S4.gold_read",
        ),
        (
            "Replicated the API agent with unchanged retrieval: paired v1.1−v1.0 "
            f"{difference(comparison['paired_agent_change'])}, versus v1.1 agent−RAG "
            f"{difference(delta)}; {conclusion}. Agent API cost was "
            f"{comparison['agent_to_rag_cost_ratio']:.1f}× RAG.",
            "comparison.paired_agent_change; comparison.paired_agent_minus_rag; "
            "comparison.agent_to_rag_cost_ratio",
        ),
    ]
    text = (
        f"# CV bullets\n\nGenerated from {METRICS}. Intervals are "
        f"{facts['bootstrap']['confidence_level'] * 100:g}% paired bootstrap "
        "intervals. Replication is post-hoc; evaluation is automated. "
        "See [evaluation provenance](README.md#evaluation-provenance).\n\n"
        + "\n".join(f"- {text} <!-- source: {METRICS}::{source} -->" for text, source in bullets)
        + "\n"
    )
    (root / "cv_bullets.md").write_text(text)
