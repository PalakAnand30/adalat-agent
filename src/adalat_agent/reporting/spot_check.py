"""Conditional provenance for actual author labels; no labels means no new claim."""

import html

from adalat_agent.review.spot_check import SUMMARY, score

from .language import PROVENANCE_NOTE


def results(root):
    if not (root / SUMMARY).exists():
        return None
    return score(root, check=True)


def provenance_note(root, *, brief=False):
    value = results(root)
    if value is None:
        return PROVENANCE_NOTE
    gold = value["gold_validity"]["confirmed_share"]["estimate"] * 100
    judge = value["judge_agreement"]
    kappa = "undefined" if judge["kappa"] is None else f"{judge['kappa']:.3f}"
    text = (
        "Original evaluation used automated labels. Human spot-check by the author "
        f"on {value['review_items']} items: {gold:.1f}% gold confirmed; judge agreement "
        f"{judge['accuracy'] * 100:.1f}%, κ {kappa}. Limited author review; frozen labels "
        "and scores unchanged. "
    )
    if brief:
        return text + "[Intervals and flags](results/report.md#human-spot-check)."
    return text + "This is an author-attested sample, not independent expert validation."


def escaped(value):
    # Notes are user data, not executable HTML or Markdown table syntax.
    return html.escape(str(value)).replace("|", "&#124;").replace("\n", " ").replace("`", "&#96;")


def section(root):
    value = results(root)
    if value is None:
        return ""
    gold, judge = value["gold_validity"], value["judge_agreement"]
    confirmed = gold["confirmed_share"]

    def agreement_cell(field, factor):
        if judge[field] is None:
            return "undefined (constant labels)"
        interval = judge[field + "_ci95"]
        return (
            f"{judge[field] * factor:.3f} [{interval[0] * factor:.3f}, {interval[1] * factor:.3f}]"
        )

    text = (
        "\n## Human spot-check\n\n"
        + provenance_note(root)
        + f" Reviewer: {escaped(value['reviewer'])}.\n\n"
        f"The sample contains {value['gold_questions']} gold questions "
        f"({value['gold_points']} points) and {value['judge_pairs']} answer-point pairs "
        f"over {value['judge_questions']} other questions, balanced across S2/S4 and type. "
        "System identities and automated decisions were hidden in the worksheet. "
        "The author attests to personal review without AI assistance. "
        "Source labels and historical scores remain unchanged.\n\n"
        "| Measure | Estimate [95% CI] | Labels | Question clusters |\n"
        "|---|---|---|---|\n"
        f"| Gold confirmed (%) | {confirmed['estimate'] * 100:.1f} "
        f"[{confirmed['ci_low'] * 100:.1f}, {confirmed['ci_high'] * 100:.1f}] "
        f"| {confirmed['n']} | {confirmed['questions']} |\n"
        f"| Judge agreement (%) | {agreement_cell('accuracy', 100)} "
        f"| {judge['n']} | {value['judge_questions']} |\n"
        f"| Cohen's κ | {agreement_cell('kappa', 1)} "
        f"| {judge['n']} | {value['judge_questions']} |\n\n"
        "Intervals use 1,000 question-cluster bootstrap resamples, seed 42, retaining "
        "both sampled systems together. Ambiguous gold points count as unconfirmed; "
        "they are not dropped from the denominator. Undefined κ is not assigned a "
        "perfect score. Counts: "
        + ", ".join(f"{k}={n}" for k, n in gold["counts"].items())
        + ". This small author sample is not independent expert validation. "
        "Unanswerability cannot be established from an empty support excerpt. "
        "[Saved labels and provenance](v1_1/human_spot_check.json).\n\n"
        "### Flagged sample items\n\n"
        "Flags are diagnostics only; they do not correct the frozen benchmark.\n\n"
        "| Task | Sample | Question | System | Point | Decision / flag | Note |\n"
        "|---|---|---|---|---|---|---|\n"
    )
    for kind, rows in (("Gold", value["gold_flags"]), ("Judge", value["judge_flags"])):
        for row in rows:
            flag = row["label"]
            if "disagrees" in row:
                flag += "; disagrees" if row["disagrees"] else "; note only"
            cells = [
                kind,
                row["id"],
                row["task_id"],
                row.get("system", "—"),
                row["point_index"] + 1,
                flag,
                row["notes"],
            ]
            text += "| " + " | ".join(escaped(c) for c in cells) + " |\n"
    if not value["gold_flags"] and not value["judge_flags"]:
        text += "| — | — | — | — | — | No flags in this sample | — |\n"
    return text
