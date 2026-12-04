"""Reproduce the single post-hoc test comparison without inference or model assets."""

import csv
import json
import shutil
from io import StringIO

from adalat_agent.data.io import sha256_file, write_json, write_jsonl
from adalat_agent.eval.failures import CAUSES, automatic_label, public_steps
from adalat_agent.eval.ledger import ledger_state, read_jsonl
from adalat_agent.eval.metrics import aggregate, interval
from adalat_agent.eval.posthoc import failure_payload, validate_adjudication
from adalat_agent.eval.posthoc_metrics import headline, paired_delta, question_rows, verify_score
from adalat_agent.eval.posthoc_missing import missing_authorization, missing_label
from adalat_agent.eval.posthoc_protocol import DIRECTORY, LABEL, LEDGER, REGISTRATION, TEST_FILE
from adalat_agent.schemas import Prediction, TestItem

METRICS = DIRECTORY / "metrics.json"
REPORT = DIRECTORY / "report.md"


def derive(root):
    directory = root / DIRECTORY
    registration = json.loads((root / REGISTRATION).read_text())
    generation = json.loads((directory / "generation.json").read_text())
    exception = missing_authorization(root)
    missing = set(exception["missing_keys"]) if exception else set()
    for file in ("generation.json", "judging.json", "failures.json"):
        status = json.loads((directory / file).read_text())["status"]
        allowed_missing = (
            file == "judging.json" and missing and status == "complete_with_missing_scores"
        )
        if status != "complete" and not allowed_missing:
            raise ValueError("Do not report an incomplete post-hoc evaluation")
    if sha256_file(root / TEST_FILE) != registration["test_sha256"]:
        raise ValueError("Frozen test hash changed")
    approval = json.loads((directory / "preflight.json").read_text())
    if approval["preregistration_sha256"] != sha256_file(root / REGISTRATION):
        raise ValueError("Pre-registered configuration differs from the evaluated one")
    if generation["preflight_sha256"] != sha256_file(directory / "preflight.json"):
        raise ValueError("Evaluation approval changed")
    items = {r["id"]: TestItem.model_validate(r) for r in read_jsonl(root / TEST_FILE)}
    if len(items) != registration["questions_per_system"]:
        raise ValueError("Registered test question count differs")
    history = read_jsonl(directory / "predictions.jsonl")
    predicted = {}
    for r in history:
        if r["split"] != "test":
            raise ValueError("Mixed splits in post-hoc output")
        p = Prediction.model_validate(r["prediction"])
        if p.question != items[p.task_id].question:
            raise ValueError("Prediction question differs from the frozen item")
        predicted[p.system_id, p.task_id] = p
    expected = {(s, q) for s in registration["systems"] for q in items}
    scores = {r["key"]: r for r in read_jsonl(directory / "scores.jsonl")}
    expected_keys = {f"test:{s}:{q}" for s, q in expected}
    if (
        set(predicted) != expected
        or set(scores) | missing != expected_keys
        or set(scores) & missing
    ):
        raise ValueError("Predictions and scores must cover the registered pairs exactly")
    paragraphs = json.loads((directory / "paragraphs.json").read_text())
    for (system, task), p in predicted.items():
        key = f"test:{system}:{task}"
        if key not in missing:
            verify_score(items[task], p, scores[key], paragraphs)
    events = {
        r["prediction"]["trace_path"]: read_jsonl(root / r["prediction"]["trace_path"])
        for r in history
    }
    snapshot = directory / "cost_ledger.jsonl"
    if not snapshot.exists():
        raise ValueError("Seal the cost ledger before publication")
    # Nulls are reporting placeholders, never saved judge scores. Generation-only
    # metrics retain every question; the original interval code excludes nulls.
    score_view = {
        **scores,
        **{k: {"correctness": None, "faithfulness": None, "factual_support": []} for k in missing},
    }
    rows = question_rows(items, predicted, score_view, history, events, read_jsonl(snapshot))
    for row in rows:
        if row["key"] in missing:
            row.update(factual_claims=None, judge_score_missing=True)
    original = [
        r
        for r in read_jsonl(root / "results/release/inputs/question_metrics.jsonl")
        if r["split"] == "test" and r["system"] in registration["systems"]
    ]
    versions = {
        "v1.0": headline(original),
        "v1.1": {
            s: aggregate_available([r for r in rows if r["system"] == s])
            for s in registration["systems"]
        },
    }
    old_metrics = json.loads((root / "results/metrics.json").read_text())
    if versions["v1.0"] != {s: old_metrics["systems"][s] for s in registration["systems"]}:
        raise ValueError("Original headline metrics did not reproduce")
    metrics = [
        m for m, v in versions["v1.1"]["S2"].items() if isinstance(v, dict) and "estimate" in v
    ]
    pairs = {
        "S4_v1_1_minus_S4_v1_0": (
            [r for r in rows if r["system"] == "S4"],
            [r for r in original if r["system"] == "S4"],
        ),
        "S2_v1_1_minus_S2_v1_0": (
            [r for r in rows if r["system"] == "S2"],
            [r for r in original if r["system"] == "S2"],
        ),
        "S4_v1_1_minus_S2_v1_1": (
            [r for r in rows if r["system"] == "S4"],
            [r for r in rows if r["system"] == "S2"],
        ),
    }
    paired = {name: {m: paired_delta(a, b, m) for m in metrics} for name, (a, b) in pairs.items()}
    by_type = {
        t: {
            version: {
                s: aggregate_available([r for r in sample if r["type"] == t and r["system"] == s])
                for s in registration["systems"]
            }
            for version, sample in (("v1.0", original), ("v1.1", rows))
        }
        for t in sorted({q.type for q in items.values()})
    }
    saved_labels = {r["key"]: r for r in read_jsonl(directory / "failure_tags.jsonl")}
    adjudicated = {r["key"]: r for r in read_jsonl(directory / "adjudications.jsonl")}
    labels = []
    for (system, task), p in sorted(predicted.items()):
        if system != "S4":
            continue
        key = f"test:{system}:{task}"
        if key in missing:
            label = missing_label(key, system, items[task].type)
            if saved_labels.get(key) != label:
                raise ValueError("Missing judge score must remain explicitly unclassified")
            labels.append(label)
            continue
        decision = automatic_label(items[task], p, scores[key])
        label = {
            "key": key,
            "system": system,
            "split": "test",
            "type": items[task].type,
            **decision,
        }
        if decision["method"] == "ai_review_required":
            payload = failure_payload(items[task], p, scores[key])
            review = validate_adjudication(
                adjudicated[key]["adjudication"], payload, registration["model"]["model_id"]
            )
            label.update(
                primary_cause=review["primary_cause"],
                method="ai_judge",
                rationale=review["review_notes"],
                evidence_quotes=review["evidence_quotes"],
            )
        if saved_labels.get(key) != label:
            raise ValueError("Failure labels did not reproduce from fixed rules and saved reviews")
        labels.append(label)
    if len(saved_labels) != len(labels):
        raise ValueError("Extra failure labels outside the registered agent")
    classified = [r for r in labels if r["method"] != "unscored_judge_error"]
    failures = {
        cause: {
            "count": sum(r["primary_cause"] == cause for r in labels),
            "rate": interval([int(r["primary_cause"] == cause) for r in classified]),
        }
        for cause in CAUSES
    }
    old_failure_path = root / "results/phase7/analysis.json"
    old_failures = json.loads(old_failure_path.read_text())["failure_counts"]["test"]["S4"][
        "categories"
    ]
    known, uncertain, active = ledger_state(snapshot)
    sources = [
        root / REGISTRATION,
        root / TEST_FILE,
        root / "results/metrics.json",
        root / "results/release/inputs/question_metrics.jsonl",
    ]
    sources.append(old_failure_path)
    sources += [
        directory / name
        for name in (
            "preflight.json",
            "authorization.json",
            "generation.json",
            "judging.json",
            "failures.json",
            "predictions.jsonl",
            "scores.jsonl",
            "paragraphs.json",
            "failure_tags.jsonl",
            "cost_ledger.jsonl",
        )
    ]
    if (directory / "adjudications.jsonl").exists():
        sources.append(directory / "adjudications.jsonl")
    correction_path = root / "configs/v1_1/test_accounting_correction.json"
    correction = json.loads(correction_path.read_text()) if correction_path.exists() else None
    if correction:
        sources.append(correction_path)
    recovery = None
    if exception:
        for name in (
            "judge_recovery_proposal.json",
            "judge_recovery_authorization.json",
            "judge_recovery_outcome.json",
            "missing_score_reporting_proposal.json",
            "missing_score_reporting_authorization.json",
            "judge_errors.jsonl",
            "judge_calls.jsonl",
        ):
            sources.append(directory / name)
        recovery = json.loads((directory / "judge_recovery_outcome.json").read_text())
    sources += [root / name for name in events]
    return {
        "label": LABEL,
        "status": "complete",
        "human_verified": False,
        "configuration": registration["configuration"],
        "retrieval_changed_from_v1_0": False,
        "test_sha256": registration["test_sha256"],
        "preregistration_commit": generation["preregistration_commit"],
        "bootstrap": registration["bootstrap"],
        "versions": versions,
        "by_question_type": by_type,
        "paired_differences": paired,
        "failure_taxonomy": {"v1.0": {"S4": old_failures}, "v1.1": {"S4": failures}},
        "failure_labels": labels,
        "question_rows": rows,
        "sprint_cost": {
            "known_usd": known,
            "uncertain_usd": uncertain + sum(active.values()),
            "ceiling_usd": 5,
        },
        "sources_sha256": {str(p.relative_to(root)): sha256_file(p) for p in sources},
        "operational_correction": correction,
        "missing_score_reporting": exception,
        "judge_recovery": recovery,
        "missing_judge_scores": sorted(missing),
        "missing_correctness_bounds": {
            s: {
                "lower": sum(r["answer_correctness"] or 0 for r in sample) / len(sample),
                "upper": (
                    sum(r["answer_correctness"] or 0 for r in sample)
                    + sum(r["answer_correctness"] is None for r in sample)
                )
                / len(sample),
                "n_questions": len(sample),
                "n_missing": sum(r["answer_correctness"] is None for r in sample),
            }
            for s in registration["systems"]
            for sample in [[r for r in rows if r["system"] == s]]
            if any(r["answer_correctness"] is None for r in sample)
        },
        "failure_scored_agent_answers": len(classified),
        "failure_unclassified_judge_errors": len(labels) - len(classified),
    }


def aggregate_available(rows):
    """Preserve original formulas and exclude unknown claims from count summaries."""
    available = [r for r in rows if not r.get("judge_score_missing")]
    missing = len(rows) - len(available)
    if not missing:
        return aggregate(rows)
    result = aggregate(
        [{**r, "factual_claims": 0} if r.get("judge_score_missing") else r for r in rows]
    )
    result.update(
        claims_evaluated=sum(r["factual_claims"] for r in available),
        answers_without_factual_claims=sum(r["factual_claims"] == 0 for r in available),
        missing_judge_scores=missing,
        scored_questions=len(available),
    )
    return result


def percent_metric(name):
    return any(
        x in name
        for x in ("correctness", "faithfulness", "citation", "abstention", "rate", "validity")
    )


def cell(value, metric):
    if value["estimate"] is None:
        return f"not applicable; n={value['n']}"
    scale = 100 if percent_metric(metric) else 1
    digits = 6 if "usd" in metric else 1 if scale == 100 else 2
    numbers = [f"{value[k] * scale:.{digits}f}" for k in ("estimate", "ci_low", "ci_high")]
    return f"{numbers[0]} [{numbers[1]}, {numbers[2]}]; n={value['n']}"


def table(headers, rows):
    return (
        "| "
        + " | ".join(headers)
        + " |\n|"
        + "---|" * len(headers)
        + "\n"
        + "".join("| " + " | ".join(map(str, row)) + " |\n" for row in rows)
    )


def summary(root, *, brief):
    path = root / METRICS
    if not path.exists():
        return ""
    metrics = json.loads(path.read_text())
    heading = "## v1.1: retrieval fixes (post-hoc)\n\n"
    if brief:
        systems = metrics["versions"]["v1.1"]
        rag, agent = (systems[s]["answer_correctness"] for s in ("S2", "S4"))
        paired = metrics["paired_differences"]["S4_v1_1_minus_S2_v1_1"]["answer_correctness"]
        rag_cost = systems["S2"]["cost_usd_per_task"]["estimate"]
        agent_cost = systems["S4"]["cost_usd_per_task"]["estimate"]
        cost_note = (
            f"RAG costs about 1/{agent_cost / rag_cost:.1f} as much. "
            if rag_cost and agent_cost
            else "See per-system costs. "
        )
        conclusion = (
            "no clear advantage"
            if paired["ci_low"] <= 0 <= paired["ci_high"]
            else "exploratory difference"
        )
        return (
            heading + f"**{metrics['label']}.** Original retrieval retained.\n\n"
            f"Correctness: RAG {rag['estimate'] * 100:.1f}% (n={rag['n']}); "
            f"agent {agent['estimate'] * 100:.1f}% (n={agent['n']}). "
            f"Paired difference: {paired['estimate'] * 100:+.1f} pp "
            f"[{paired['ci_low'] * 100:+.1f}, {paired['ci_high'] * 100:+.1f}] "
            f"(95% CI, n={paired['n']}); {conclusion}. "
            f"{cost_note}"
            f"Missing judge scores: {len(metrics['missing_judge_scores'])}; no imputation. "
            "Authorized exceptions and full v1.0/v1.1 comparisons: "
            "[report](results/v1_1/test_evaluation/report.md).\n"
        )
    intro = (
        f"**{metrics['label']}.** The dev investigation retained the original balanced "
        "MiniLM hybrid, with unchanged prompts and abstention instructions. This is a "
        "replication with no selected retrieval change; score differences cannot be "
        "attributed to a new encoder or fusion setting. Original results remain above.\n\n"
    )
    intro += findings(metrics) + "\n\n"
    rows = [
        [
            s,
            version,
            cell(data["answer_correctness"], "answer_correctness"),
            cell(data["answer_correctness_answerable"], "answer_correctness"),
            cell(data["cost_usd_per_task"], "cost_usd_per_task"),
        ]
        for s in ("S2", "S4")
        for version, systems in metrics["versions"].items()
        for data in [systems[s]]
    ]
    text = (
        heading
        + intro
        + table(
            [
                "System",
                "Version",
                "Overall correctness (%) [CI]",
                "Answerable-only (%) [CI]",
                "Known USD/task [CI]",
            ],
            rows,
        )
    )
    text += "\nPaired overall correctness differences (percentage points [95% CI]):\n\n"
    text += (
        "\n".join(
            f"- {name}: {cell(values['answer_correctness'], 'answer_correctness')}."
            for name, values in metrics["paired_differences"].items()
        )
        + "\n\n"
    )
    target = "results/v1_1/test_evaluation/report.md" if brief else "v1_1/test_evaluation/report.md"
    text += (
        "Intervals condition on the frozen automated labels. Provider aliases, cache reuse "
        "and quota conditions limit attribution. "
        f"[Full metric, type and failure comparison]({target}).\n\n"
    )
    if metrics.get("missing_judge_scores"):
        text += missing_note(metrics, brief=True) + "\n\n"
    if not brief:
        text += (
            render(metrics, heading=False)
            .replace("(error_examples.md)", "(v1_1/test_evaluation/error_examples.md)")
            .replace("(charts/", "(v1_1/test_evaluation/charts/")
        )
    return text


def csv_tables(metrics):
    result = {}
    groups = {}
    groups["main_results"] = [
        {"version": version, "system": system, "metric": metric, **value}
        for version, systems in metrics["versions"].items()
        for system, values in systems.items()
        for metric, value in values.items()
        if isinstance(value, dict) and "estimate" in value
    ]
    groups["paired_differences"] = [
        {"pair": pair, "metric": metric, **value}
        for pair, values in metrics["paired_differences"].items()
        for metric, value in values.items()
    ]
    groups["correctness_by_type"] = [
        {"type": kind, "version": version, "system": system, **values["answer_correctness"]}
        for kind, versions in metrics["by_question_type"].items()
        for version, systems in versions.items()
        for system, values in systems.items()
    ]
    groups["failure_taxonomy"] = [
        {
            "version": version,
            "system": system,
            "cause": cause,
            "count": value["count"],
            **value["rate"],
        }
        for version, systems in metrics["failure_taxonomy"].items()
        for system, values in systems.items()
        for cause, value in values.items()
    ]
    for name, rows in groups.items():
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        result[name + ".csv"] = stream.getvalue()
    return result


def render(metrics, *, heading=True):
    text = "# Post-hoc test comparison\n\n" if heading else ""
    text += f"**{metrics['label']}. Automated evaluation; no independent human validation.**\n\n"
    text += (
        "The unchanged balanced MiniLM retriever was selected on dev. This replication "
        "does not test a new retrieval configuration. Percent metrics use percentage "
        "units; currency, tokens, calls and seconds retain their named units. "
        "Cells show estimates [95% question-bootstrap CI].\n\n"
    )
    systems = metrics["versions"]
    if metrics.get("missing_judge_scores"):
        text += missing_note(metrics) + "\n\n"
    text += findings(metrics) + "\n\n"
    if metrics.get("operational_correction"):
        fix = metrics["operational_correction"]
        text += (
            "A billing-stage metadata bug was corrected before judging began. "
            f"The {fix['completed_pairs_retained']} completed generation pairs were retained; "
            "no completed answer was rerun. Scientific settings and the original "
            "registration stayed unchanged. The correction enforces the already approved "
            "stage cost limits and is documented in the decision log and "
            "`configs/v1_1/test_accounting_correction.json`.\n\n"
        )
    names = [(version, s) for s in ("S2", "S4") for version in ("v1.0", "v1.1")]
    measures = [
        m for m, v in systems["v1.1"]["S2"].items() if isinstance(v, dict) and "estimate" in v
    ]
    text += table(
        ["Metric"] + [f"{s} {version}" for version, s in names],
        [[m] + [cell(systems[v][s][m], m) for v, s in names] for m in measures],
    )
    text += "\n## Correctness by question type\n\n"
    text += table(
        ["Type"] + [f"{s} {v}" for v, s in names],
        [
            [t] + [cell(values[v][s]["answer_correctness"], "answer_correctness") for v, s in names]
            for t, values in metrics["by_question_type"].items()
        ],
    )
    text += "\n## Paired differences\n\n"
    text += (
        "Citation and answerable-correctness differences use answerable questions; "
        "abstention uses its corresponding split. Faithfulness uses the intersection "
        "of answers with factual claims. When scored cohorts differ, paired differences "
        "need not equal differences between headline means. Latency quantiles and "
        "tool-validity ratios "
        "are recomputed inside each paired bootstrap draw.\n\n"
    )
    pairs = metrics["paired_differences"]
    text += table(
        ["Metric"] + list(pairs), [[m] + [cell(pairs[p][m], m) for p in pairs] for m in measures]
    )
    text += "\n## S4 failure taxonomy\n\n"
    text += table(
        [
            "Primary category",
            "v1.0 count",
            "v1.1 count",
            "v1.0 rate (%) [CI]",
            "v1.1 rate (%) [CI]",
        ],
        [
            [
                cause,
                metrics["failure_taxonomy"]["v1.0"]["S4"][cause]["count"],
                r["count"],
                cell(metrics["failure_taxonomy"]["v1.0"]["S4"][cause]["rate"], "rate"),
                cell(r["rate"], "rate"),
            ]
            for cause, r in metrics["failure_taxonomy"]["v1.1"]["S4"].items()
        ],
    )
    text += (
        "\nOriginal automatic precedence is retained. Residual AI review uses saved "
        "judge decisions and answer/gold-point text; it does not independently validate "
        "gold or judges. Cause labels are diagnostic hypotheses. "
        "[Saved examples](error_examples.md) retain public tool actions.\n\n"
    )
    if metrics.get("missing_judge_scores"):
        text += (
            f"Taxonomy rates use {metrics['failure_scored_agent_answers']} scored agent answers. "
            f"A further {metrics['failure_unclassified_judge_errors']} answer is unclassified "
            "because judging failed; it is not counted as an agent success or failure.\n\n"
        )
    text += (
        "## Cost, latency and limitations\n\n"
        f"Sprint known configured-price charges: ${metrics['sprint_cost']['known_usd']:.6f}; "
        f"uncertain liability: ${metrics['sprint_cost']['uncertain_usd']:.6f}; "
        f"ceiling: ${metrics['sprint_cost']['ceiling_usd']:.2f}. CPU hardware costs are excluded. "
        "Per-system known cost includes recorded generation attempts, not judging. "
        "Reported tokens and steps describe latest terminal trajectories, including cache hits. "
        "Active latency includes HTTP attempts and retries, excluding explicit external quota "
        "queues and idle gaps. Full queue times remain in saved question metrics. "
        "Cache reuse and provider limits prevent treating latency as pure compute time.\n\n"
        "Selection on a small dev set and use of the already published frozen test set make "
        "this a post-hoc replication, not a new unbiased confirmation. Shared model/label "
        "errors, exact gold citation overlap and unversioned provider aliases limit conclusions. "
        "Confidence intervals do not capture systematic annotation error. Gold, v1.0 "
        "predictions and v1.0 scores remain unchanged. No extra test candidate was evaluated.\n"
    )
    text += (
        "\n## Comparison charts\n\n"
        "![Correctness by type and version](charts/correctness_by_type.png)\n\n"
        "![Correctness versus cost by version](charts/correctness_vs_cost.png)\n\n"
        "![Agent diagnostic counts and scoring missingness](charts/failure_comparison.png)\n\n"
        "Each figure has an SVG export and saved numerical chart inputs. "
        "Scored denominators are shown; the unclassified judge item is not an agent failure.\n"
    )
    return text


def missing_note(metrics, *, brief=False):
    count = len(metrics["missing_judge_scores"])
    total = sum(s["n_questions"] for s in metrics["versions"]["v1.1"].values())
    retry = metrics["judge_recovery"]
    if brief:
        return (
            f"**Scoring exception:** {count} of {total} answers has no valid judge score "
            "after the authorized extra attempts. No score was imputed. Judged metrics "
            "and paired comparisons use available matching scores; every cell shows n. "
            "Generation metrics retain all answers. The full report discloses the "
            "protocol exception, missingness limits and lossless diagnostic JSON packing fix."
        )
    note = (
        f"**Scoring exception:** {count} of {total} answers has no valid judge score. "
        f"The owner-approved {retry['additional_fresh_replies']} extra formatting attempts "
        "also failed the unchanged citation validator. No score was imputed. "
        "Correctness and faithfulness use available scores; paired comparisons use "
        "matching eligible questions. Every metric cell reports its n. Citation overlap, "
        "abstention, trajectory, cost and latency retain all generated answers. "
        "Missingness may be systematic; confidence intervals do not account for it. "
        "This explicitly approved reporting exception and the extra attempts deviate "
        "from the original complete-scoring protocol. See the saved recovery outcome "
        "and reporting authorization."
    )
    if metrics["missing_score_reporting"].get("implementation_revisions"):
        note += (
            " Residual review also encountered a local request-size guard; lossless "
            "JSON whitespace compaction fixed it without clipping evidence or changing "
            "the rubric. Completed reviews were retained."
        )
    for system, bounds in metrics["missing_correctness_bounds"].items():
        note += (
            f" Allowing any score from zero to one for the missing item(s), {system}'s "
            f"mean over all {bounds['n_questions']} questions lies between "
            f"{bounds['lower'] * 100:.1f}% and {bounds['upper'] * 100:.1f}%. "
            "These are identification bounds, not imputed scores or confidence intervals."
        )
    return note


def findings(metrics):
    current = metrics["versions"]["v1.1"]
    rag_cost = current["S2"]["cost_usd_per_task"]["estimate"]
    agent_cost = current["S4"]["cost_usd_per_task"]["estimate"]
    cost_sentence = (
        f"Single-shot RAG costs about 1/{agent_cost / rag_cost:.1f} of the API agent "
        "per generated answer. "
        if rag_cost and agent_cost
        else ""
    )
    difference = metrics["paired_differences"]["S4_v1_1_minus_S2_v1_1"]["answer_correctness"]
    interval_note = (
        "Its interval includes zero, so these matched scored questions do not establish "
        "an overall agent advantage."
        if difference["ci_low"] <= 0 <= difference["ci_high"]
        else "Its interval excludes zero within the matched scored cohort; this remains "
        "an exploratory post-hoc comparison."
    )
    return (
        cost_sentence + "Paired agent-minus-RAG correctness (percentage points) is "
        f"{cell(difference, 'answer_correctness')}. {interval_note} "
        "The original retriever was retained, so "
        "these differences provide no evidence that a retrieval fix improved performance."
    )


def generate(root, *, check=False):
    directory = root / DIRECTORY
    snapshot = directory / "cost_ledger.jsonl"
    if not check and not snapshot.exists():
        if json.loads((directory / "failures.json").read_text())["status"] != "complete":
            raise ValueError("Do not seal unfinished analysis")
        shutil.copyfile(root / LEDGER, snapshot)
    metrics = derive(root)
    text = render(metrics)
    tables = csv_tables(metrics)
    examples = "# Post-hoc S4 failure examples\n\nDiagnostic labels, not verified causes.\n\n"
    predicted = {
        (r["prediction"]["system_id"], r["prediction"]["task_id"]): r["prediction"]
        for r in read_jsonl(directory / "predictions.jsonl")
    }
    for cause in CAUSES:
        sample = [r for r in metrics["failure_labels"] if r["primary_cause"] == cause][:3]
        examples += f"## {cause}\n\n"
        if not sample:
            examples += "No recorded examples.\n\n"
        for label in sample:
            p = predicted["S4", label["key"].split(":", 2)[2]]
            examples += f"### {p['task_id']}\n\n{p['question']}\n\n{label['rationale']}\n\n"
            examples += (
                "```json\n"
                + json.dumps(public_steps(read_jsonl(root / p["trace_path"])), indent=2)
                + "\n```\n\n"
            )
    if check:
        if (
            json.loads((root / METRICS).read_text()) != metrics
            or (root / REPORT).read_text() != text
        ):
            raise ValueError("Post-hoc comparison did not reproduce from saved decisions")
        if (directory / "error_examples.md").read_text() != examples:
            raise ValueError("Post-hoc failure examples did not reproduce")
        if read_jsonl(directory / "question_metrics.jsonl") != metrics["question_rows"]:
            raise ValueError("Post-hoc question metrics did not reproduce")
        if any((directory / "tables" / name).read_text() != text for name, text in tables.items()):
            raise ValueError("Post-hoc numerical tables did not reproduce")
    else:
        write_json(root / METRICS, metrics)
        write_jsonl(directory / "question_metrics.jsonl", metrics["question_rows"])
        (root / REPORT).write_text(text)
        (directory / "error_examples.md").write_text(examples)
        (directory / "tables").mkdir(exist_ok=True)
        for name, text in tables.items():
            (directory / "tables" / name).write_text(text)
    return {
        "status": "reproduced" if check else "generated",
        "report": str(REPORT),
        "new_model_calls": 0,
    }
