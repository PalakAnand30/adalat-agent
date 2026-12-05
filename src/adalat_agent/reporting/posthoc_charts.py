"""Standalone figures for the post-hoc comparison, with explicit scoring cohorts."""

import json

import numpy as np

from adalat_agent.data.io import write_json
from adalat_agent.eval.failures import CAUSES
from adalat_agent.eval.posthoc_protocol import DIRECTORY
from adalat_agent.reporting.evaluation_charts import COLORS, TYPES

NAMES = ("correctness_by_type", "correctness_vs_cost", "failure_comparison")


def chart_data(metrics):
    return {
        "label": metrics["label"],
        "versions": metrics["versions"],
        "by_question_type": metrics["by_question_type"],
        "failure_taxonomy": metrics["failure_taxonomy"],
        "missing_judge_scores": metrics["missing_judge_scores"],
        "failure_scored_agent_answers": metrics["failure_scored_agent_answers"],
        "failure_unclassified_judge_errors": metrics["failure_unclassified_judge_errors"],
    }


def charts(root, *, check=False):
    metrics = json.loads((root / DIRECTORY / "metrics.json").read_text())
    data = chart_data(metrics)
    directory = root / DIRECTORY / "charts"
    path = directory / "inputs.json"
    if check:
        if json.loads(path.read_text()) != data or any(
            not (directory / f"{name}.{ext}").exists() for name in NAMES for ext in ("png", "svg")
        ):
            raise ValueError("Post-hoc chart inputs or exports did not reproduce")
        return
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    directory.mkdir(parents=True, exist_ok=True)

    def save(fig, name):
        fig.savefig(directory / f"{name}.png", dpi=180, metadata={"Software": "adalat-agent"})
        fig.savefig(directory / f"{name}.svg", metadata={"Date": None, "Creator": "adalat-agent"})
        plt.close(fig)

    order = [(version, system) for system in ("S2", "S4") for version in ("v1.0", "v1.1")]
    with plt.rc_context(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "svg.hashsalt": "adalat-v1.1-posthoc",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.axisbelow": True,
        }
    ):
        fig, ax = plt.subplots(figsize=(11, 6.2), layout="constrained")
        x, width = np.arange(len(TYPES)), 0.19
        cohort_notes = []
        for index, (version, system) in enumerate(order):
            values = [
                data["by_question_type"][t][version][system]["answer_correctness"] for t in TYPES
            ]
            y = np.array([v["estimate"] for v in values])
            error = [
                [v["estimate"] - v["ci_low"] for v in values],
                [v["ci_high"] - v["estimate"] for v in values],
            ]
            ax.bar(
                x + (index - 1.5) * width,
                y,
                width,
                yerr=error,
                capsize=3,
                color=COLORS[index // 2],
                alpha=0.5 if version == "v1.0" else 1,
                hatch="//" if version == "v1.0" else None,
                label=f"{system} {version}",
            )
            cohort_notes.append(f"{system} {version}: " + "/".join(str(v["n"]) for v in values))
        ax.set_xticks(x, TYPES.values())
        ax.set_ylim(0, 1.12)
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.set_ylabel("Gold-point correctness")
        ax.set_title("Post-hoc replication · correctness by question type", pad=34)
        ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=4, frameon=False)
        ax.grid(axis="y", alpha=0.2)
        fig.supxlabel(
            "95% question-bootstrap CIs. Scored n in type order:\n"
            + "; ".join(cohort_notes)
            + "\nAutomated labels; unchanged retriever.",
            fontsize=8,
        )
        save(fig, NAMES[0])

        fig, ax = plt.subplots(figsize=(9, 6), layout="constrained")
        offsets = [(5, -25), (5, 15), (8, 18), (8, -25)]
        notes = []
        for index, (version, system) in enumerate(order):
            row = data["versions"][version][system]
            cost, correct = row["cost_usd_per_task"], row["answer_correctness"]
            xvalue, yvalue = cost["estimate"], correct["estimate"]
            color = COLORS[index // 2]
            ax.errorbar(
                xvalue,
                yvalue,
                xerr=[[xvalue - cost["ci_low"]], [cost["ci_high"] - xvalue]],
                yerr=[[yvalue - correct["ci_low"]], [correct["ci_high"] - yvalue]],
                fmt="o" if version == "v1.0" else "D",
                color=color,
                markerfacecolor="white" if version == "v1.0" else color,
                capsize=3,
                markersize=7,
                alpha=0.7 if version == "v1.0" else 1,
            )
            ax.annotate(
                f"{system} {version}",
                (xvalue, yvalue),
                xytext=offsets[index],
                textcoords="offset points",
            )
            notes.append(f"{system} {version}: {correct['n']}/{cost['n']}")
        ax.set_ylim(0.15, 0.85)
        ax.set_xlim(left=0)
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.set_xlabel("Known generation cost per question (USD; retries included)")
        ax.set_ylabel("Gold-point correctness")
        ax.set_title("Post-hoc replication · correctness versus API cost")
        ax.grid(alpha=0.2)
        fig.supxlabel(
            "95% CIs. Correctness n / generation n: "
            + "; ".join(notes)
            + "\nHardware and uncertain billing excluded; scoring missingness may be systematic.",
            fontsize=8,
        )
        save(fig, NAMES[1])

        fig, ax = plt.subplots(figsize=(11, 6), layout="constrained")
        causes = list(CAUSES) + ["unclassified judge item"]
        y = np.arange(len(causes))
        for index, version in enumerate(("v1.0", "v1.1")):
            values = [data["failure_taxonomy"][version]["S4"][c]["count"] for c in CAUSES]
            values.append(data["failure_unclassified_judge_errors"] if version == "v1.1" else 0)
            bars = ax.barh(
                y + (index - 0.5) * 0.35,
                values,
                height=0.35,
                color=COLORS[index],
                label=f"S4 {version}",
            )
            bars[-1].set_hatch("//")
            bars[-1].set_facecolor("#d8dde0")
            for bar, count in zip(bars, values, strict=True):
                if count:
                    ax.text(
                        count + 0.15,
                        bar.get_y() + bar.get_height() / 2,
                        str(count),
                        va="center",
                        fontsize=9,
                    )
        ax.set_yticks(y, [c.replace("_", " ") for c in causes])
        ax.invert_yaxis()
        ax.set_xlim(right=max(ax.get_xlim()[1], 1) * 1.08)
        ax.set_xlabel("Recorded count (one primary diagnostic category per failed answer)")
        ax.set_title("API agent · diagnostic categories and separate scoring missingness")
        ax.legend(frameon=False)
        ax.grid(axis="x", alpha=0.2)
        old_n = data["versions"]["v1.0"]["S4"]["n_questions"]
        fig.supxlabel(
            f"Scored cohort: v1.0 n={old_n}; v1.1 "
            f"n={data['failure_scored_agent_answers']}. Hatched item is unscored, "
            "not an agent failure.\nAutomated categories are diagnostic hypotheses.",
            fontsize=8,
        )
        save(fig, NAMES[2])
    write_json(path, data)
