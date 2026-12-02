"""A compact diagnostic comparison; all plotted values come from saved metrics."""

import json

from adalat_agent.data.io import write_json

NAMES = [
    "bm25",
    "dense_minilm_v1_0",
    "dense_bge_base_v1_5",
    "hybrid_minilm_balanced",
    "hybrid_minilm_bm25_weighted",
    "hybrid_bge_balanced",
    "hybrid_bge_bm25_weighted",
]
LABELS = [
    "BM25",
    "MiniLM dense",
    "BGE dense",
    "MiniLM hybrid 1:1",
    "MiniLM hybrid 2:1",
    "BGE hybrid 1:1",
    "BGE hybrid 2:1",
]


def chart(root, metrics, *, check=False):
    directory = root / "results/v1_1/retrieval_dev"
    data = {
        cohort: {name: metrics["cohorts"][cohort][name]["metrics"]["recall_at_8"] for name in NAMES}
        for cohort in ("dev", "synthetic", "lexical_lookup")
    }
    path = directory / "recall_at_8_chart.json"
    if check:
        if json.loads(path.read_text()) != data or any(
            not (directory / ("recall_at_8." + ext)).exists() for ext in ("png", "svg")
        ):
            raise ValueError("Retrieval chart inputs did not reproduce")
        return
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    matplotlib.rcParams["svg.hashsalt"] = "adalat-retrieval-dev"
    figure, axes = plt.subplots(1, 3, figsize=(13, 4.8), sharey=True, layout="constrained")
    colors = ["#667481", "#426f99", "#b57940", "#426f99", "#426f99", "#b57940", "#b57940"]
    for ax, (cohort, rows) in zip(axes, data.items(), strict=True):
        values = np.array([rows[n]["estimate"] * 100 for n in NAMES])
        low = np.array([rows[n]["ci_low"] * 100 for n in NAMES])
        high = np.array([rows[n]["ci_high"] * 100 for n in NAMES])
        ax.barh(range(len(NAMES)), values, color=colors, height=0.6)
        ax.errorbar(
            values,
            range(len(NAMES)),
            xerr=[values - low, high - values],
            fmt="none",
            ecolor="#252b31",
            capsize=3,
            linewidth=1,
        )
        ax.set(xlim=(0, 100), xlabel="Recall@8 (%)", yticks=range(len(NAMES)), yticklabels=LABELS)
        ax.set_title(f"{cohort.replace('_', ' ').title()} (n={rows[NAMES[0]]['n']})")
        ax.grid(axis="x", alpha=0.2)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].invert_yaxis()
    figure.suptitle("Paragraph retrieval: real questions, paraphrased queries, lexical lookup")
    figure.savefig(directory / "recall_at_8.png", dpi=180)
    figure.savefig(directory / "recall_at_8.svg", metadata={"Date": None})
    plt.close(figure)
    write_json(path, data)
