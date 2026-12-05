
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

with open("results/startup.csv") as f:
    rows = list(csv.DictReader(f))

for runtime in RUNTIMES:
    trials = [int(r["trial"]) for r in rows
              if r["runtime"] == runtime]
    assert sorted(trials) == list(range(1, 11))

metrics = [
    ("startup_ms",
     "Container Startup Latency",
     "startup"),

    ("lifecycle_ms",
     "Container Lifecycle Latency",
     "lifecycle")
]

for metric, title, filename in metrics:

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

    # Figure 1: Absolute latency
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
    ax.set_ylabel("Latency (ms)")
    ax.set_ylim(0, max(
        m + s for m, s in zip(means, stds)
    ) * 1.2)

    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)

    fig.tight_layout()
    fig.savefig(
        f"figures/{filename}.png", dpi=300
    )
    plt.close(fig)

    # Figure 2: Normalized latency
    normalized = [m / means[0] for m in means]

    fig, ax = plt.subplots(figsize=(8, 5))

    bars = ax.bar(
        LABELS,
        normalized,
        color=COLORS,
        width=0.55
    )

    ax.bar_label(
        bars,
        labels=[f"{v:.2f}x" for v in normalized],
        padding=8,
        fontsize=12
    )

    ax.axhline(1, linestyle="--", color="gray")
    ax.set_title(f"Normalized {title}")
    ax.set_ylabel("Relative Latency (runc = 1)")
    ax.set_ylim(0, max(normalized) * 1.2)
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)

    fig.tight_layout()
    fig.savefig(
        f"figures/{filename}_normalized.png",
        dpi=300
    )
    plt.close(fig)

    print(f"\n===== {title} =====")

    for name, mean, std, ratio in zip(
        LABELS, means, stds, normalized
    ):
        print(
            f"{name:8s}: "
            f"{mean:.2f} +/- {std:.2f} ms, "
            f"{ratio:.2f}x runc"
        )

# Figure 3: Trial-by-trial startup latency
fig, ax = plt.subplots(figsize=(8, 5))

for runtime, label, color in zip(
    RUNTIMES, LABELS, COLORS
):
    data = sorted(
        [row for row in rows
         if row["runtime"] == runtime],
        key=lambda row: int(row["trial"])
    )

    ax.plot(
        [int(row["trial"]) for row in data],
        [float(row["startup_ms"]) for row in data],
        marker="o",
        label=label,
        color=color
    )

ax.set_yscale("log")
ax.set_xlabel("Trial")
ax.set_ylabel("Startup Latency (ms, log scale)")
ax.set_title("Startup Latency Across 10 Trials")
ax.set_xticks(range(1, 11))
ax.legend()
ax.grid(alpha=0.25)

fig.tight_layout()
fig.savefig("figures/startup_trials.png", dpi=300)
plt.close(fig)

print("\nAll figures saved to figures/")
