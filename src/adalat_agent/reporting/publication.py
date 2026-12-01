"""Credential-free release inputs and reproducible publication outputs.

The bundle deliberately separates historical scientific inputs from the current
reporting code. Original prediction files, gold and judge decisions are copied
byte for byte; public traces omit model messages and private reasoning.
"""

import copy
import json
import re
import shutil
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

from adalat_agent.config import BootstrapConfig
from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.eval.calibration import agreement_ci
from adalat_agent.eval.contracts import EvaluationRecord
from adalat_agent.eval.failures import (
    CAUSES,
    automatic_label,
    import_review,
    review_context,
)
from adalat_agent.eval.ledger import ledger_state, read_jsonl
from adalat_agent.eval.metrics import aggregate, citation_overlap, interval
from adalat_agent.eval.runner import effective_records
from adalat_agent.retrieval.sanity import summarize_predictions
from adalat_agent.schemas import TestItem

from .analysis import AGENTS, MEASURES, PAIRS, diagnostics, paired, select_examples
from .language import PROVENANCE_NOTE
from .phase7_report import markdown, percent, pp

BUNDLE = Path("results/release/inputs")


def safe_path(root, name):
    path = root / name
    if Path(name).is_absolute() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Release path escapes its directory")
    return path


def checked_bundle(root):
    directory = root / BUNDLE
    manifest = json.loads((directory / "manifest.json").read_text())
    for name, digest in manifest["files"].items():
        if sha256_file(safe_path(directory, name)) != digest:
            raise ValueError(f"Release input checksum differs: {name}")
    return directory, manifest


def export_bundle(root):
    """Explicit allowlist: no credentials, response caches, model weights or PDFs."""
    metrics = json.loads((root / "results/metrics.json").read_text())
    complete = json.loads((root / "results/phase6/completion.json").read_text())
    for name, digest in complete["artifacts"].items():
        if sha256_file(root / name) != digest:
            raise ValueError(f"Sealed input changed: {name}")
    directory = root / BUNDLE
    directory.mkdir(parents=True, exist_ok=True)
    sources = {
        "scores.jsonl": "results/phase6/scores.jsonl",
        "question_metrics.jsonl": "results/phase6/question_metrics.jsonl",
        "reference.json": "results/phase6/calibration_reference.json",
        "ledger.jsonl": "results/evaluation/live/cost_ledger.jsonl",
        "failure_review.csv": "review/failure_review_done.csv",
        "failure_tags.jsonl": "results/phase7/failure_tags.jsonl",
    }
    records = {}
    for split, run in metrics["sources"]["generation_runs"].items():
        sources[f"{split}.jsonl"] = f"data/testset/{split}.jsonl"
        sources[f"{split}_predictions.jsonl"] = (
            f"results/evaluation/live/{run['run_id']}/predictions.jsonl"
        )
        if sha256_file(root / sources[f"{split}.jsonl"]) != metrics["dataset_hashes"][split]:
            raise ValueError("Frozen question file changed")
        if sha256_file(root / sources[f"{split}_predictions.jsonl"]) != run["prediction_sha256"]:
            raise ValueError("Frozen prediction file changed")
        history = [
            EvaluationRecord.model_validate(r)
            for r in read_jsonl(root / sources[f"{split}_predictions.jsonl"])
        ]
        records.update(
            {f"{split}:{s}:{t}": r.prediction for (s, t), r in effective_records(history).items()}
        )
    for target, source in sources.items():
        shutil.copyfile(root / source, directory / target)
    trace_map, raw_hashes = {}, {}
    trace_directory = directory / "traces"
    trace_directory.mkdir(exist_ok=True)
    for key, prediction in records.items():
        original = root / prediction.trace_path
        events = []
        for event in read_jsonl(original):
            kind, data = event["kind"], event["data"]
            fields = {
                "tool_call": ("name", "arguments", "source"),
                "tool_result": ("name", "visible_para_ids", "truncated"),
                "retrieval_context": ("name", "visible_para_ids", "truncated"),
                "budget": ("reason", "error", "message", "forced_finish", "name"),
                "validation_error": ("reason", "error", "message", "forced_finish", "name"),
                "tool_error": ("reason", "error", "message", "forced_finish", "name"),
            }.get(kind)
            if fields is not None:
                events.append(
                    {
                        "sequence": event["sequence"],
                        "kind": kind,
                        "data": {k: data[k] for k in fields if k in data},
                    }
                )
        name = "traces/" + key.replace(":", "-") + ".jsonl"
        write_jsonl(directory / name, events)
        trace_map[key] = name
        raw_hashes[prediction.trace_path] = sha256_file(original)
    needed = {p for pred in records.values() for p in pred.final.citations}
    for split in metrics["dataset_hashes"]:
        needed.update(
            p for item in read_jsonl(directory / f"{split}.jsonl") for p in item["gold_support"]
        )
    paragraphs = [
        r for r in read_jsonl(root / "data/processed/paragraphs.jsonl") if r["para_id"] in needed
    ]
    doc_ids = {r["doc_id"] for r in paragraphs}
    documents = [
        r["metadata"]
        for r in read_jsonl(root / "data/processed/documents.jsonl")
        if r["metadata"]["doc_id"] in doc_ids
    ]
    write_jsonl(directory / "paragraphs.jsonl", paragraphs)
    write_json(directory / "documents.json", documents)
    write_json(directory / "trace_index.json", trace_map)
    manifest = {
        "schema_version": "publication-inputs-v1",
        "dataset_hashes": metrics["dataset_hashes"],
        "sources": sources,
        "original_trace_sha256": raw_hashes,
        "trace_export": "Public tool actions/exposure only; model messages and reasoning omitted",
        "review": (
            "AI-only gold, calibration reference and semantic failure review; no human labels"
        ),
        "licence": "Judgment excerpts/metadata: CC BY 4.0, Dattam Labs; see DATA_SOURCES.md",
        "modifications": "PDF extraction, cleaning, segmentation, excerpt selection; AI-drafted QA",
        "files": {
            str(p.relative_to(directory)): sha256_file(p)
            for p in sorted(directory.rglob("*"))
            if p.is_file() and p.name != "manifest.json"
        },
    }
    write_json(directory / "manifest.json", manifest)
    return manifest


def load_release(root):
    directory, manifest = checked_bundle(root)
    rows, histories = {}, {}
    for split, digest in manifest["dataset_hashes"].items():
        if sha256_file(directory / f"{split}.jsonl") != digest:
            raise ValueError("Frozen test/dev SHA differs")
        items = {
            r["id"]: TestItem.model_validate(r) for r in read_jsonl(directory / f"{split}.jsonl")
        }
        history = [
            EvaluationRecord.model_validate(r)
            for r in read_jsonl(directory / f"{split}_predictions.jsonl")
        ]
        histories[split] = defaultdict(list)
        for row in history:
            p = row.prediction
            histories[split][p.system_id, p.task_id].append(p)
        for (system, task), record in effective_records(history).items():
            if record.split != split or record.prediction.question != items[task].question:
                raise ValueError("Prediction and frozen question differ")
            rows[f"{split}:{system}:{task}"] = (items[task], record.prediction)
    index = json.loads((directory / "trace_index.json").read_text())
    traces = {key: read_jsonl(safe_path(directory, name)) for key, name in index.items()}
    paragraphs = {r["para_id"]: r["text"] for r in read_jsonl(directory / "paragraphs.jsonl")}
    judged = {r["key"]: r for r in read_jsonl(directory / "scores.jsonl")}
    if set(rows) != set(judged) or set(rows) != set(traces):
        raise ValueError("Release does not contain every episode and score")
    for score in judged.values():
        if score["correctness"] != sum(score["points"]) / len(score["points"]):
            raise ValueError("Judge point decisions disagree with correctness")
        claims = score["factual_support"]
        faith = sum(c["supported"] for c in claims) / len(claims) if claims else None
        if score["faithfulness"] != faith:
            raise ValueError("Judge claim decisions disagree with faithfulness")
    return directory, rows, histories, judged, traces, paragraphs


def recompute_questions(directory, rows, histories, judged, generation):
    requests = {}
    for event in read_jsonl(directory / "ledger.jsonl"):
        rid = event["reservation_id"]
        if event["event"] == "reserve":
            requests[rid] = {**event, "outcome": "pending", "actual": 0.0}
        else:
            requests[rid].update(outcome=event["event"], actual=event.get("actual", 0.0))
    result = []
    for key, (item, p) in rows.items():
        score = judged[key]
        overlap = citation_overlap(p.final.citations, item.gold_support)
        doc = citation_overlap(
            [x.split("#p")[0] for x in p.final.citations],
            [x.split("#p")[0] for x in item.gold_support],
        )
        charges = [
            r
            for r in requests.values()
            if r.get("context", {}).get("run_id") == generation[item.split]["run_id"]
            and r["context"].get("system_id") == p.system_id
            and r["context"].get("task_id") == item.id
        ]
        attempts = histories[item.split][p.system_id, item.id]
        result.append(
            {
                "key": key,
                "task_id": item.id,
                "split": item.split,
                "system": p.system_id,
                "type": item.type,
                "answerable": item.answerable,
                "answer_correctness": score["correctness"],
                "faithfulness": score["faithfulness"],
                "factual_claims": len(score["factual_support"]),
                "citation_precision": overlap["precision"],
                "citation_recall": overlap["recall"],
                "document_citation_precision": doc["precision"],
                "document_citation_recall": doc["recall"],
                "abstain": p.final.abstain,
                "status": p.status,
                "mean_steps": p.model_calls,
                "tool_calls": p.tool_calls,
                "valid_tool_calls": p.valid_tool_calls,
                "repeated_calls": p.repeated_tool_calls,
                "budget_exhausted_rate": int(p.status == "budget_exhausted"),
                "tokens_in_per_task": p.input_tokens,
                "tokens_out_per_task": p.output_tokens,
                "cost_usd_per_task": sum(r["actual"] for r in charges if r["outcome"] == "settle"),
                "uncertain_cost_usd": sum(
                    r["amount"] for r in charges if r["outcome"] in ("pending", "uncertain")
                ),
                "nominal_latest_trajectory_usd": p.nominal_cost_usd,
                "active_seconds": sum(a.latency_seconds for a in attempts),
                "attempts": len(attempts),
                "historical_usage_complete": all(a.usage_complete for a in attempts),
                "trace_path": p.trace_path,
            }
        )
    expected = {r["key"]: r for r in read_jsonl(directory / "question_metrics.jsonl")}
    if {r["key"]: r for r in result} != expected:
        raise ValueError("Question metrics did not reproduce from prediction history")
    # Preserve the original question order for identical floating point summation.
    return [next(r for r in result if r["key"] == key) for key in expected]


def recompute_calibration(directory, judged, expected):
    reference = json.loads((directory / "reference.json").read_text())
    groups = ({}, {}, {})
    for row in reference:
        if not row["key"].startswith("dev:") or row["review_method"] != "ai":
            raise ValueError("Calibration must retain explicit AI dev provenance")
        score = judged[row["key"]]
        task = score["task_id"]
        pairs = [
            (groups[0], row["points"], score["points"]),
            (groups[2], row["claims"], [int(c["supported"]) for c in score["factual_support"]]),
        ]
        if score["coverage_method"] == "llm":
            pairs.append((groups[1], row["points"], score["points"]))
        for group, a, b in pairs:
            group.setdefault(task, ([], []))[0].extend(a)
            group[task][1].extend(map(int, b))
    for name, group in zip(
        ("point_agreement_all", "point_agreement_llm_only", "faithfulness_claim_agreement"),
        groups,
        strict=True,
    ):
        actual = agreement_ci({k: v for k, v in group.items() if v[0]})
        if actual != expected[name]:
            raise ValueError(f"AI calibration did not reproduce: {name}")
    if len(reference) != expected["sample_answers"]:
        raise ValueError("Calibration sample count differs")


def reproduce(root, *, check=False):
    """Recalculate numerical results from public files with HTTP disabled."""
    with patch("httpx.Client.request", side_effect=RuntimeError("Publication is offline")):
        return _reproduce(root, check=check)


def _reproduce(root, *, check):
    from .phase7_charts import charts
    from .phase7_report import error_examples, render

    directory, rows, histories, judged, traces, paragraphs = load_release(root)
    metrics = json.loads((root / "results/metrics.json").read_text())
    _, bundle_manifest = checked_bundle(root)
    if metrics["dataset_hashes"] != bundle_manifest["dataset_hashes"]:
        raise ValueError("Published metrics and frozen dataset hashes differ")
    for split, run in metrics["sources"]["generation_runs"].items():
        if sha256_file(directory / f"{split}_predictions.jsonl") != run["prediction_sha256"]:
            raise ValueError("Release predictions differ from the original generation record")
    if sha256_file(directory / "scores.jsonl") != metrics["sources"]["judge_scores_sha256"]:
        raise ValueError("Release judge decisions differ from sealed metrics")
    qrows = recompute_questions(
        directory, rows, histories, judged, metrics["sources"]["generation_runs"]
    )
    test = [r for r in qrows if r["split"] == "test"]
    systems = {s: aggregate([r for r in test if r["system"] == s]) for s in metrics["systems"]}
    by_type = {
        t: {s: aggregate([r for r in test if r["type"] == t and r["system"] == s]) for s in systems}
        for t in metrics["by_question_type"]
    }
    if systems != metrics["systems"] or by_type != metrics["by_question_type"]:
        raise ValueError("Headline metrics did not reproduce from saved predictions")
    # Preserve and verify the historical Phase 6 paired cohort as well as the
    # corrected Phase 7 citation cohort below. Neither is silently overwritten.
    for pair, expected in metrics["paired_differences"].items():
        a, b = pair.split("_minus_")
        x = {r["task_id"]: r for r in test if r["system"] == a}
        y = {r["task_id"]: r for r in test if r["system"] == b}
        for measure, saved in expected.items():
            actual = interval(
                [
                    x[k][measure] - y[k][measure]
                    for k in sorted(x)
                    if x[k][measure] is not None and y[k][measure] is not None
                ]
            )
            if actual != saved:
                raise ValueError("Historical paired differences did not reproduce")
    recompute_calibration(directory, judged, metrics["judge_ai_reference_agreement"])
    known, uncertain, active = ledger_state(directory / "ledger.jsonl")
    if (
        known != metrics["cumulative_cost"]["known_list_price_usd"]
        or uncertain + sum(active.values()) != metrics["cumulative_cost"]["uncertain_usd"]
    ):
        raise ValueError("Cumulative API costs did not reproduce")
    analysis = json.loads((root / "results/phase7/analysis.json").read_text())
    labels, contexts, trajectory = {}, {}, {}
    for key, (item, p) in sorted(rows.items()):
        if p.system_id not in AGENTS:
            continue
        decision = automatic_label(item, p, judged[key])
        labels[key] = {
            "key": key,
            "split": item.split,
            "system": p.system_id,
            "type": item.type,
            **decision,
        }
        trajectory[key] = diagnostics(p, traces[key])
        if decision["method"] == "ai_review_required":
            contexts[key] = review_context(key, item, p, judged[key], paragraphs, traces[key])
    reviewed = import_review(directory / "failure_review.csv", contexts)
    for key, review in reviewed.items():
        labels[key].update(
            primary_cause=review["primary_cause"],
            method="ai_judge",
            rationale=review["review_notes"],
            reviewer=review["reviewer"],
            evidence_quotes=review["evidence_quotes"],
            benchmark_or_judge_issue=review["benchmark_or_judge_issue"],
        )
    if list(labels.values()) != read_jsonl(directory / "failure_tags.jsonl"):
        raise ValueError("Failure labels did not reproduce from traces and AI review")
    for split in ("dev", "test"):
        for system in AGENTS:
            sample = [r for r in labels.values() if r["split"] == split and r["system"] == system]
            expected = analysis["failure_counts"][split][system]
            actual = {
                "n_questions": len(sample),
                "n_failed": sum(r["failed"] for r in sample),
                "categories": {
                    cause: {
                        "count": sum(r["primary_cause"] == cause for r in sample),
                        "rate": interval([int(r["primary_cause"] == cause) for r in sample]),
                    }
                    for cause in CAUSES
                },
            }
            if actual != expected:
                raise ValueError("Failure taxonomy counts did not reproduce")
            exposure = analysis["trajectory_diagnostics"][split][system]
            if (
                sum(trajectory[r["key"]]["citation_tool_used"] for r in sample)
                != exposure["citation_tool_episode_count"]
            ):
                raise ValueError("Citation-following exposure differs")
    comparisons = {
        a + "_minus_" + b: {m: paired(test, a, b, m) for m in MEASURES} for a, b in PAIRS
    }
    by_type_pairs = {
        t: {
            a + "_minus_" + b: {
                m: paired([r for r in test if r["type"] == t], a, b, m) for m in MEASURES
            }
            for a, b in PAIRS
        }
        for t in by_type
    }
    if (
        comparisons != analysis["paired_differences"]
        or by_type_pairs != analysis["paired_by_question_type"]
        or select_examples(labels) != analysis["examples"]
    ):
        raise ValueError("Paired differences or example selection did not reproduce")
    retrieval = json.loads((root / "results/retrieval_sanity/metrics.json").read_text())
    for kind in ("queries", "predictions"):
        if sha256_file(root / retrieval[kind + "_path"]) != retrieval[kind + "_sha256"]:
            raise ValueError("Retrieval input checksum differs")
    recall = summarize_predictions(
        root / retrieval["predictions_path"],
        root / retrieval["queries_path"],
        retrieval["cutoffs"],
        BootstrapConfig.model_validate(retrieval["bootstrap"]),
    )
    if recall != retrieval["metrics"]:
        raise ValueError("Retrieval recall did not reproduce")
    outputs = [root / "README.md", root / "cv_bullets.md", root / "results/report.md"]
    outputs += sorted((root / "results/tables").glob("*"))
    outputs += [root / "results/error_examples.md", root / "results/phase7/findings.md"]
    outputs += sorted((root / "results/error_traces").rglob("*.json"))
    before = {p: p.read_bytes() if p.exists() else None for p in outputs}
    # Supply recomputed values to the renderers; metadata stays historically sealed.
    regenerated = copy.deepcopy(metrics)
    regenerated.update(systems=systems, by_question_type=by_type)
    regenerated = json.loads(json.dumps(regenerated, sort_keys=True))
    render(root, regenerated, analysis, retrieval)
    error_examples(root, rows, judged, labels, traces, analysis)
    if not check:
        charts(root, regenerated, analysis)
    render_publication(root, regenerated, analysis)
    changed = [str(p.relative_to(root)) for p in outputs if p.read_bytes() != before[p]]
    if check and changed:
        for p, content in before.items():
            if content is not None:
                p.write_bytes(content)
        raise ValueError("Publication outputs differ: " + ", ".join(changed))
    return {
        "status": "verified",
        "episodes": len(rows),
        "prediction_attempts": sum(
            len(v) for groups in histories.values() for v in groups.values()
        ),
        "question_metrics_recomputed": len(qrows),
        "new_model_calls": 0,
        "dataset_hashes": metrics["dataset_hashes"],
        "tables": len(list((root / "results/tables").glob("*.csv"))),
        "human_verified": False,
    }


def render_publication(root, metrics, analysis):
    """README statistics and all CV numbers are generated, never typed in prose."""
    s4, s2 = metrics["systems"]["S4"], metrics["systems"]["S2"]
    delta = metrics["paired_differences"]["S4_minus_S2"]["answer_correctness"]
    bullets = [
        (
            f"Built a legal research benchmark comparing {len(metrics['systems'])} systems on "
            f"{s4['n_questions']} frozen test questions using automated evaluation.",
            "systems (count); systems.S4.n_questions",
        ),
        (
            f"Implemented a tool-using API agent achieving {percent(s4['answer_correctness'])}% "
            "gold-point coverage under provisional automated calibration.",
            "systems.S4.answer_correctness",
        ),
        (
            f"Evaluated the agent against single-shot RAG: {pp(delta)} percentage-point "
            "correctness difference; the confidence interval includes zero.",
            "paired_differences.S4_minus_S2.answer_correctness",
        ),
        (
            f"Measured API generation cost of ${s4['cost_usd_per_task']['estimate']:.6f}/task "
            f"for the agent versus ${s2['cost_usd_per_task']['estimate']:.6f}/task for RAG, "
            "including recorded retries.",
            "systems.S4.cost_usd_per_task; systems.S2.cost_usd_per_task",
        ),
    ]
    (root / "cv_bullets.md").write_text(
        "# CV bullets\n\nGenerated from results/metrics.json. "
        "Brackets contain bootstrap intervals. "
        "See [evaluation provenance](README.md#evaluation-provenance).\n\n"
        + "\n".join(
            f"- {text} <!-- source: results/metrics.json::{source} -->" for text, source in bullets
        )
        + "\n",
        encoding="utf-8",
    )
    old = (root / "README.md").read_text()
    legacy = []
    for marker in ("CORPUS", "RETRIEVAL"):
        pattern = rf"<!-- BEGIN GENERATED {marker} -->.*?<!-- END GENERATED {marker} -->"
        found = re.search(pattern, old, re.S)
        if found:
            legacy.append(found.group())
    report = (root / "results/report.md").read_text()
    body = report.split("\n\n", 1)[1].replace(PROVENANCE_NOTE + "\n\n", "", 1)
    body = (
        body.replace("(charts/", "(results/charts/")
        .replace("(error_examples.md)", "(results/error_examples.md)")
        .replace("(phase7/issue_review.json)", "(results/phase7/issue_review.json)")
    )
    corpus = json.loads((root / "results/corpus_stats.json").read_text())
    runs = metrics["sources"]["generation_runs"]
    system_count = len(metrics["systems"])
    dev_n, test_n = (runs[split]["episodes"] // system_count for split in ("dev", "test"))
    larger_than_closed = analysis["paired_differences"]["S4_minus_S1"]["answer_correctness"]
    headline_table = markdown(
        [
            "System",
            "Correctness (%) [95% CI]",
            "Citation precision (%) [95% CI]",
            "Faithfulness (%) [95% CI]",
            "API USD/task",
            "p50 active seconds",
        ],
        [
            [
                s,
                percent(row["answer_correctness"]),
                percent(row["citation_precision"]),
                percent(row["faithfulness"]),
                f"${row['cost_usd_per_task']['estimate']:.6f}",
                f"{row['latency_p50_seconds']['estimate']:.2f}",
            ]
            for s, row in metrics["systems"].items()
        ],
    )
    tool_episodes = analysis["trajectory_diagnostics"]["test"]["S4"]["citation_tool_episode_count"]
    intro = f"""# Adalat Agent

[![CI](https://github.com/PalakAnand30/adalat-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/PalakAnand30/adalat-agent/actions/workflows/ci.yml)

**When does a tool-using legal research agent improve on plain RAG—and what does it cost?**

Adalat Agent researches Indian Supreme Court judgments by searching paragraphs, reading
cases and following citations. It returns paragraph-level evidence or abstains when the
corpus cannot support an answer. The main deliverable is a reproducible evaluation of
closed-book generation, single-shot RAG and agents using local and API models.

**Built by Palak Anand with AI-assisted coding using OpenAI Codex.** AI assistance was used
for implementation, debugging, tests and documentation. The design rationale is recorded
in [DECISIONS.md](DECISIONS.md); evaluation provenance is disclosed below.

**Research prototype, not legal advice.**

## Findings at a glance

- The API agent (S4) achieved **{percent(s4["answer_correctness"])}% gold-point correctness**.
- Compared with single-shot RAG, its paired difference was **{pp(delta)} percentage points**.
  The interval includes zero: this experiment does **not** establish an overall advantage
  for the agent over RAG.
- Compared with closed-book generation, the paired difference was
  **{pp(larger_than_closed)} percentage points**.
  The local agent performed worse than the API agent.
- Mean known API generation cost was **${s4["cost_usd_per_task"]["estimate"]:.6f}/task**
  for S4 versus **${s2["cost_usd_per_task"]["estimate"]:.6f}/task** for RAG,
  including recorded retries.
- Citation following was successfully used in only **{tool_episodes} of {test_n}** S4 test episodes.
  The ablation does not isolate the benefit of actually following citation links.

Brackets show bootstrap confidence intervals. See the [full report](results/report.md),
[failure examples](results/error_examples.md) and [machine-readable metrics](results/metrics.json).

## Try it without API keys

Python 3.11 and [uv](https://docs.astral.sh/uv/) are required:

```sh
git clone https://github.com/PalakAnand30/adalat-agent.git
cd adalat-agent
uv sync --locked
uv run --locked adalat-agent demo --replay
```

Open the localhost URL printed by Gradio. Select a saved **dev** question and system,
then click **Replay saved answer** to inspect its answer, citations and public tool actions.
Replay shows recorded behavior and historical usage; it makes no new model calls.

![Saved answer, cited paragraph and tool actions](docs/images/demo_answer.png)

<details>
<summary>See an abstention example</summary>

![Saved abstention](docs/images/demo_abstention.png)

</details>

To ask new questions, rebuild the full corpus/index and configure the model backends
using [BUILD_GUIDE.md](BUILD_GUIDE.md). Live inference has separate API and hardware costs.

## What is implemented

- A custom agent loop with structured tool calls, Pydantic validation, bounded steps/tokens,
  one validation-repair attempt, forced termination and evidence-based abstention.
- Hybrid retrieval using BM25, sentence-transformer embeddings, FAISS and reciprocal rank fusion.
- A shared model interface for a Groq-compatible API and a local Ollama model,
  with response caching.
- Append-only prediction histories, public action traces, fixed settings, frozen test hashes,
  cost admission checks and resumable evaluation.
- Automated scoring, question-level bootstrap intervals, paired comparisons and diagnostic
  failure attribution; pandas tables and matplotlib charts reproduce from saved files.
- A Gradio demo and GitHub Actions for lint, tests and report reproducibility.

The agent loop is implemented directly, without LangChain or LangGraph agent abstractions.

```mermaid
flowchart LR
    Q[Research question] --> S[Shared system interface]
    S --> CB[Closed-book model]
    S --> RAG[Single-shot RAG]
    S --> A[Agent loop]
    A --> T[Search / read / citations / lookup]
    RAG --> C[Hybrid paragraph index]
    T --> C
    C --> J[Supreme Court corpus]
    CB --> F[Structured answer or abstention]
    RAG --> F
    A --> F
    F --> E[Saved predictions and evaluation]
```

The five tools are `search_judgments`, `read_document`, `get_citations`, `lookup_case` and `finish`.

## Evaluation methodology

**Corpus.** {corpus["documents"]:,} English judgments dated
{min(corpus["documents_per_year"])}–{max(corpus["documents_per_year"])},
focused on bail/personal liberty and motor accident compensation. Processing produced
{corpus["paragraphs"]:,} stable paragraphs and
{corpus["citation_links"]:,} paragraph-to-case citation links.
Judgments come from Dattam Labs' AWS Open Data dataset under CC BY 4.0;
[DATA_SOURCES.md](DATA_SOURCES.md) records attribution, source keys and transformations.

**Questions.** {dev_n} dev and {test_n} frozen test questions cover single-document facts,
multi-document comparisons, citation tracing and unanswerable controls. Prompt/settings
decisions used dev only. The frozen test SHA-256 is recorded in the
[input manifest](results/release/inputs/manifest.json) and checked during reproduction.
All {system_count} systems use the same corpus, answer format and scoring definitions.

| System | Condition |
| --- | --- |
| S1 | Closed-book API model; no retrieval |
| S2 | Single-shot hybrid RAG with the API model |
| S3 | Agent with local `llama3.1:8b` |
| S4 | Agent with API `qwen/qwen3.8-27b` |
| S5 | S4 with `get_citations` disabled |

**Scoring.** Correctness measures the fraction of gold answer points covered. Citation metrics
measure exact gold paragraph/document overlap on answerable questions. Faithfulness measures
supported factual claims, excluding answers without factual claims. Separate abstention metrics
distinguish correct refusals from false abstention. Trajectory metrics measure valid calls,
repetition and exhausted budgets. Cost comes from the recorded ledger; latency sums active
attempt execution and excludes idle waits.

Intervals use **{metrics["bootstrap"]["resamples"]:,} question bootstrap resamples**, seed
**{metrics["bootstrap"]["seed"]}**, at
**{metrics["bootstrap"]["confidence_level"] * 100:g}%** confidence.
System differences use paired questions. Type comparisons are exploratory and unadjusted for
multiple comparisons. Generation model identities and revisions are recorded in the report.

## Results

{headline_table}
Faithfulness is conditional on answers containing factual claims, so its denominators differ
across systems. API dollars for the local model exclude hardware/electricity. All headline
metrics, denominators, confidence intervals and costs are in the extended tables below.

![Correctness by question type](results/charts/correctness_by_question_type.png)

## Evaluation provenance

{PROVENANCE_NOTE}

## Limitations

- The small focused benchmark, question ambiguities and shared generator/judge biases limit
  generalization. Bootstrap intervals condition on the saved labels; they do not measure
  systematic annotation or judge error.
- Exact gold citations can penalize alternative supporting paragraphs. Search/read exposure
  does not prove that decisive evidence survived truncation or was understood.
- The local/API comparison changes model family, backend, quantization and hardware together;
  it does not isolate parameter count. Provider aliases may change over time.
- Failure categories are diagnostic hypotheses with precedence rules, not established causes.
  Recorded issue flags preserve possible gold/judge inconsistencies without editing frozen scores.
- This prototype is neither a legal authority nor a production service. No hosted live demo
  or legal-advice capability is claimed.

## Future work

- Obtain independent subject-matter annotations and audit ambiguous questions before freezing
  a new benchmark.
- Improve case-name lookup and evidence visibility; compare retrieval configurations on dev.
- Evaluate deliberate citation-following strategies and broader claim-support windows.
- Repeat with multiple seeds and matched budgets, extending legal coverage and model families.

## Reproduce the report

```sh
uv run --locked adalat-agent reproduce-publication
uv run --locked adalat-agent reproduce-publication --check
uv run --locked ruff check .
uv run --locked pytest
```

The included bundle contains original append-only prediction histories, frozen questions,
normalized judge decisions, calibration references, public traces and selected gold/cited
paragraphs. Reproduction verifies their checksums, recalculates numerical results, and regenerates
the report, tables, charts, README and [CV bullets](cv_bullets.md). It needs no credentials,
full corpus, model weights or new model calls. Initial dependency installation requires package
access; report reproduction disables HTTP. `--check` checks text/tables and skips rendering charts
whose pixels may vary across platforms.

The historical aggregate and analysis remain unchanged. Paired citation precision uses the
documented answerable-only correction in the analysis; headline correctness is unchanged.
Reproducing saved judge decisions verifies arithmetic and provenance,
not independent label validity.
[Clean-clone validation](results/release/validation.json) records the checks performed.

## Repository map

```text
configs/                 Data selection, retrieval, model and evaluation settings
src/adalat_agent/        Data pipeline, retrieval, tools, agent, baselines and model clients
  eval/                 Scoring, calibration, cost ledger, bootstrap and failure analysis
  reporting/            Reproducible tables, plots and publication generation
  demo/                 Live research and saved dev replay UI
tests/                  Unit/integration tests and small regression fixtures
results/                Current metrics, report, charts and checksummed reproduction inputs
docs/images/            Actual demo screenshots
scripts/                Data diagnostics, evaluation recovery and release checks
```

Operational worker logs, superseded run snapshots, response caches, credentials, full PDFs,
model weights and local indexes are excluded from the published tree. Historical/private run
material is retained locally. See [BUILD_GUIDE.md](BUILD_GUIDE.md) for current developer commands
and [DECISIONS.md](DECISIONS.md) for design tradeoffs.

## Extended results

<details>
<summary>Full metrics, paired comparisons, costs, failure taxonomy and judge agreement</summary>

<!-- BEGIN GENERATED PUBLICATION -->
"""
    footer = (
        "\n<!-- END GENERATED PUBLICATION -->\n\n</details>\n\n"
        "<details>\n<summary>Corpus statistics and retrieval sanity diagnostic</summary>\n\n"
        + "\n\n".join(legacy)
        + "\n\n</details>\n"
    )
    (root / "README.md").write_text(intro + body + footer, encoding="utf-8")
