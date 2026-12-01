"""Deterministic, exportable scientific figures from saved numerical artifacts."""

import os

import numpy as np

from adalat_agent.eval.failures import CAUSES

COLORS = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#666666"]
TYPES = {
    "single_document_fact": "Single-document\nfact",
    "multi_document_comparison": "Multi-document\ncomparison",
    "citation_tracing": "Citation\ntracing",
    "unanswerable": "Unanswerable\ncontrols",
}


def charts(root, metrics, analysis):
    os.environ.setdefault("MPLCONFIGDIR", str(root / ".cache/matplotlib"))
    os.environ.setdefault("XDG_CACHE_HOME", str(root / ".cache"))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    directory = root / "results/charts"
    directory.mkdir(parents=True, exist_ok=True)
    systems = list(metrics["systems"])

    def save(fig, name):
        fig.savefig(directory / (name + ".png"), dpi=180, metadata={"Software": "adalat-agent"})
        fig.savefig(directory / (name + ".svg"), metadata={"Date": None, "Creator": "adalat-agent"})
        plt.close(fig)

    with plt.rc_context(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.hashsalt": "adalat-phase7-v1",
            "axes.axisbelow": True,
        }
    ):
        fig, ax = plt.subplots(figsize=(10.5, 5.2), layout="constrained")
        x = np.arange(len(TYPES))
        width = 0.15
        for index, system in enumerate(systems):
            values = [metrics["by_question_type"][t][system]["answer_correctness"] for t in TYPES]
            y = np.array([v["estimate"] for v in values])
            err = np.array(
                [
                    [v["estimate"] - v["ci_low"] for v in values],
                    [v["ci_high"] - v["estimate"] for v in values],
                ]
            )
            ax.bar(
                x + (index - 2) * width,
                y,
                width,
                yerr=err,
                capsize=2,
                color=COLORS[index],
                label=system,
                error_kw={"linewidth": 1},
            )
        ax.set_xticks(x, TYPES.values())
        ax.set_ylim(0, 1.08)
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.set_ylabel("Gold-point correctness")
        ax.set_title("Correctness by question type · provisional automated scoring", pad=36)
        ax.legend(ncol=len(systems), loc="lower center", bbox_to_anchor=(0.5, 1.01), frameon=False)
        ax.grid(axis="y", alpha=0.2)
        n = next(iter(metrics["by_question_type"].values()))[systems[0]]["n_questions"]
        fig.supxlabel(
            f"Test questions per type/system: {n}; error bars: question bootstrap 95% CI",
            fontsize=9,
        )
        save(fig, "correctness_by_question_type")

        fig, ax = plt.subplots(figsize=(9, 5.5), layout="constrained")
        offsets = [(9, -16), (9, -17), (10, 9), (9, 9), (9, -17)]
        for index, system in enumerate(systems):
            data = metrics["systems"][system]
            cost, accuracy = data["cost_usd_per_task"], data["answer_correctness"]
            xvalue, yvalue = cost["estimate"], accuracy["estimate"]
            ax.errorbar(
                xvalue,
                yvalue,
                xerr=[[xvalue - cost["ci_low"]], [cost["ci_high"] - xvalue]],
                yerr=[[yvalue - accuracy["ci_low"]], [accuracy["ci_high"] - yvalue]],
                fmt="o",
                markersize=8,
                color=COLORS[index],
                capsize=3,
                linewidth=1.2,
            )
            ax.annotate(system, (xvalue, yvalue), xytext=offsets[index], textcoords="offset points")
        ax.set_ylim(0, 1)
        ax.set_xlim(left=-0.0005)
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.set_xlabel(
            "Known API list-price cost per test question (USD; generation retries included)"
        )
        ax.set_ylabel("Gold-point correctness")
        ax.set_title("Correctness versus API cost · provisional automated scoring")
        ax.grid(alpha=0.2)
        fig.supxlabel(
            "Bars: 95% CIs. Local hardware/electricity and uncertain billing are excluded.",
            fontsize=9,
        )
        save(fig, "accuracy_vs_cost")

        fig, ax = plt.subplots(figsize=(11.8, 5.1), layout="constrained")
        palette = [
            "#0072B2",
            "#56B4E9",
            "#009E73",
            "#E69F00",
            "#D55E00",
            "#CC79A7",
            "#6E5A92",
            "#666666",
        ]
        agents = list(analysis["failure_counts"]["test"])
        left = np.zeros(len(agents))
        for cause, color in zip(CAUSES, palette, strict=True):
            values = np.array(
                [
                    analysis["failure_counts"]["test"][s]["categories"][cause]["count"]
                    for s in agents
                ]
            )
            ax.barh(
                agents, values, left=left, color=color, label=cause.replace("_", " "), height=0.58
            )
            for index, value in enumerate(values):
                if value >= 3:
                    ax.text(
                        left[index] + value / 2,
                        index,
                        str(value),
                        ha="center",
                        va="center",
                        fontsize=9,
                        color="white"
                        if color in ("#0072B2", "#D55E00", "#6E5A92", "#666666")
                        else "black",
                    )
            left += values
        ax.set_xlim(0, max(1, max(left)) * 1.08)
        ax.invert_yaxis()
        ax.set_xlabel("Failed test answers (one primary diagnostic category each)")
        ax.set_title("Agent failure taxonomy · automated diagnostic attributions")
        ax.grid(axis="x", alpha=0.15)
        ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False)
        n = analysis["failure_counts"]["test"][agents[0]]["n_questions"]
        fig.supxlabel(
            f"Each system: {n} test questions. Counts exclude non-failed answers; "
            "labels are not proven causes.",
            fontsize=9,
        )
        save(fig, "failure_taxonomy")
