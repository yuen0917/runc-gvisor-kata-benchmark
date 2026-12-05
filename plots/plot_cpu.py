
import csv
import os
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Paths below are relative to the project root. Anchor there so running
# from another directory never reads or writes results/ elsewhere.
os.chdir(Path(__file__).resolve().parents[1])

RUNTIMES = ["runc", "runsc", "kata"]
LABELS = ["runc", "gVisor", "Kata"]
COLORS = ["#4384C5", "#C69332", "#479C84"]

Path("figures").mkdir(exist_ok=True)

with open("results/cpu.csv") as f:
    rows = list(csv.DictReader(f))

assert len(rows) == 30

for runtime in RUNTIMES:
    trials = [
        int(row["trial"])
        for row in rows
        if row["runtime"] == runtime
    ]

    assert sorted(trials) == list(range(1, 11))

metrics = [
    (
        "events_per_second",
        "CPU Performance",
        "Events per Second",
        "cpu_performance",
        "Higher is better"
    ),
    (
        "avg_latency_ms",
        "CPU Average Event Latency",
        "Latency (ms)",
        "cpu_latency",
        "Lower is better"
    ),
    (
        "p95_latency_ms",
        "CPU P95 Event Latency",
        "Latency (ms)",
        "cpu_p95_latency",
        "Lower is better"
    )
]

for metric, title, ylabel, filename, direction in metrics:

    values = [
        [
            float(row[metric])
            for row in rows
            if row["runtime"] == runtime
        ]
        for runtime in RUNTIMES
    ]

    means = [statistics.mean(v) for v in values]
    stds = [statistics.stdev(v) for v in values]

    fig, ax = plt.subplots(figsize=(8, 5))

    bars = ax.bar(
        LABELS,
        means,
        yerr=stds,
        capsize=6,
        color=COLORS,
        width=0.55
    )

    ax.bar_label(
        bars,
        labels=[f"{v:.2f}" for v in means],
        padding=10,
        fontsize=12
    )

    ax.set_title(title, fontsize=16)
    ax.set_xlabel("Container Runtime")
    ax.set_ylabel(ylabel)

    ax.set_ylim(
        0,
        max(m+s for m, s in zip(means, stds))*1.2
    )

    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)

    fig.text(
        0.5, 0.01,
        f"{direction} | Mean +/- SD, n=10",
        ha="center"
    )

    fig.tight_layout(rect=[0, 0.04, 1, 1])

    fig.savefig(
        f"figures/{filename}.png",
        dpi=300
    )

    plt.close(fig)

    print(f"\n===== {title} =====")

    for label, mean, std in zip(
        LABELS, means, stds
    ):
        print(
            f"{label}: {mean:.4f} +/- {std:.4f}"
        )

    # Normalized CPU Performance
    if metric == "events_per_second":

        normalized = [
            m / means[0] * 100
            for m in means
        ]

        fig, ax = plt.subplots(figsize=(8, 5))

        bars = ax.bar(
            LABELS,
            normalized,
            color=COLORS,
            width=0.55
        )

        ax.bar_label(
            bars,
            labels=[
                f"{v:.2f}%"
                for v in normalized
            ],
            padding=8,
            fontsize=12
        )

        ax.axhline(
            100,
            linestyle="--",
            color="gray"
        )

        ax.set_title(
            "Normalized CPU Performance"
        )

        ax.set_ylabel(
            "Relative Performance (%)"
        )

        ax.set_xlabel("Container Runtime")
        ax.set_ylim(0, max(normalized)*1.2)

        ax.grid(axis="y", alpha=0.25)
        ax.set_axisbelow(True)

        fig.tight_layout()

        fig.savefig(
            "figures/cpu_normalized.png",
            dpi=300
        )

        plt.close(fig)

print("\nAll CPU figures completed.")
