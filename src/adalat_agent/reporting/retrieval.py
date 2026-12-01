"""Reproduce retrieval tables from saved, checksummed rankings without a model."""

import json
from pathlib import Path

from adalat_agent.config import BootstrapConfig
from adalat_agent.data.io import sha256_file
from adalat_agent.retrieval.sanity import DIRECTORY, MODES, summarize_predictions

BEGIN = "<!-- BEGIN GENERATED RETRIEVAL -->"
END = "<!-- END GENERATED RETRIEVAL -->"


def report_retrieval(root: Path) -> str:
    summary = json.loads((root / DIRECTORY / "metrics.json").read_text())
    predictions = root / summary["predictions_path"]
    queries = root / summary["queries_path"]
    if (
        sha256_file(predictions) != summary["predictions_sha256"]
        or sha256_file(queries) != summary["queries_sha256"]
    ):
        raise ValueError("Saved retrieval rankings or frozen queries changed")
    manifest = json.loads((root / summary["run_manifest_path"]).read_text())
    if (
        manifest["status"] != "complete"
        or manifest["run_id"] != summary["run_id"]
        or manifest["predictions_sha256"] != summary["predictions_sha256"]
        or manifest["queries_sha256"] != summary["queries_sha256"]
    ):
        raise ValueError("Retrieval run manifest does not match the metrics inputs")
    bootstrap = BootstrapConfig.model_validate(summary["bootstrap"])
    metrics = summarize_predictions(predictions, queries, summary["cutoffs"], bootstrap)
    if metrics != summary["metrics"]:
        raise ValueError("Saved retrieval metrics do not reproduce from their rankings")
    confidence = f"{bootstrap.confidence_level * 100:g}%"
    table = [
        "| Retriever | "
        + " | ".join(f"Recall@{k} ({confidence} CI)" for k in summary["cutoffs"])
        + " |",
        "| --- | " + " | ".join("---:" for _ in summary["cutoffs"]) + " |",
    ]
    labels = {"bm25": "BM25", "dense": "Dense", "hybrid": "Hybrid (RRF)"}
    for mode in MODES:
        cells = []
        for k in summary["cutoffs"]:
            metric = metrics[mode][str(k)]
            cells.append(f"{metric['mean']:.3f} [{metric['ci_low']:.3f}, {metric['ci_high']:.3f}]")
        table.append(f"| {labels[mode]} | " + " | ".join(cells) + " |")
    table_text = "\n".join(table) + "\n"
    (root / DIRECTORY / "table.md").write_text(table_text, encoding="utf-8")
    report = (
        "# Retrieval sanity diagnostic\n\n"
        f"Measured on {manifest['query_count']} automatically generated paragraph lookups. "
        "Each query is a short exact excerpt, with a single source paragraph as gold. "
        "Sampling balances legal areas and uses distinct source documents.\n\n" + table_text + "\n"
        f"Intervals use {bootstrap.resamples:,} question-level percentile bootstrap resamples, "
        f"confidence {confidence}, seed {bootstrap.seed}. Recall is the proportion of queries "
        "whose source paragraph appears in the first k unique paragraphs. "
        "With a single gold paragraph per query, this is also hit rate.\n\n"
        "Dense retrieval scores a paragraph by its highest-scoring token window. "
        f"Hybrid fusion combines the top {manifest['retrieval_config']['fusion']['candidate_k']} "
        "unique paragraphs from each retriever with reciprocal rank fusion. "
        "All retrievers search the same corpus without gold metadata filters.\n\n"
        "These are lexical-overlap-heavy plumbing checks. Their confidence intervals describe "
        "this small convenience sample; they do not establish performance on verified legal "
        "research questions. Other paragraphs may contain equally relevant quoted text, but "
        "this strict lookup metric credits only the sampled source ID. No prompts or retrieval "
        "settings were tuned on these results. "
        "Answer-quality evaluation is reported separately in "
        "[the research report](../report.md).\n\n"
        "Source query and index identities are recorded in the [saved metrics](metrics.json). "
        "The accompanying metadata preserves corpus/model identities, code, dependencies, "
        "timings and ranking hashes.\n"
    )
    audit_path = root / "results/retrieval_alignment_check.json"
    if audit_path.exists():
        audit = json.loads(audit_path.read_text())
        if audit["index"]["generation"] == summary["index_generation"]:
            matched = sum(row["top1_is_source"] for row in audit["whole_paragraph_lookups"])
            report += (
                "\nAlignment audit: "
                + ("passed" if audit["alignment_passed"] else "failed")
                + f" on {len(audit['window_checks'])} re-encoded source windows. "
                + f"Whole-paragraph lookup smoke check: {matched}/"
                + f"{len(audit['whole_paragraph_lookups'])} source paragraphs ranked first. "
                "These checks support index integrity; "
                "they do not explain all excerpt-query errors. "
                "The saved rankings and retrieval settings remain unchanged.\n"
            )
    (root / DIRECTORY / "report.md").write_text(report, encoding="utf-8")
    readme = root / "README.md"
    original = readme.read_text(encoding="utf-8")
    if BEGIN not in original and END not in original:
        print("Retrieval report reproduced from saved rankings; concise README preserved")
        return table_text
    if original.count(BEGIN) != 1 or original.count(END) != 1:
        raise ValueError("README needs exactly one pair of generated retrieval markers")
    prefix, rest = original.split(BEGIN)
    _, suffix = rest.split(END)
    readme.write_text(prefix + BEGIN + "\n" + table_text + END + suffix, encoding="utf-8")
    print("Retrieval tables reproduced from saved rankings and frozen lookup queries")
    return table_text
