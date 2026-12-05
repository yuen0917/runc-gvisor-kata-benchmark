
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

OPERATIONS = ["SET", "GET"]

Path("figures").mkdir(exist_ok=True)

with open("results/redis.csv") as f:
    rows = list(csv.DictReader(f))

assert len(rows) == 60, "Incomplete Redis data"


def get_stats(operation, metric):

    means = []
    stds = []

    for runtime in RUNTIMES:

        selected = [
            row for row in rows
            if row["runtime"] == runtime
            and row["operation"] == operation
        ]

        assert sorted(
            int(row["trial"]) for row in selected
        ) == list(range(1, 11))

        values = [
            float(row[metric])
            for row in selected
        ]

        means.append(statistics.mean(values))
        stds.append(statistics.stdev(values))

    return means, stds


normalized = {}

# SET / GET throughput

for operation in OPERATIONS:

    means, stds = get_stats(
        operation,
        "requests_per_second"
    )

    normalized[operation] = [
        m / means[0] * 100
        for m in means
    ]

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
        labels=[f"{v:,.2f}" for v in means],
        padding=8
    )

    ax.set_title(f"Redis {operation} Throughput")
    ax.set_ylabel("Requests per Second")
    ax.set_xlabel("Container Runtime")

    ax.set_ylim(
        0,
        max(m+s for m,s in zip(means,stds))*1.2
    )

    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)

    fig.text(
        0.5, 0.01,
        "Higher is better | Mean +/- SD, n=10",
        ha="center"
    )

    fig.tight_layout(rect=[0, 0.04, 1, 1])

    fig.savefig(
        f"figures/redis_{operation.lower()}_throughput.png",
        dpi=300
    )

    plt.close(fig)

    print(f"\n===== Redis {operation} =====")

    for label, mean, std, norm in zip(
        LABELS, means, stds, normalized[operation]
    ):
        print(
            f"{label}: {mean:.2f} +/- {std:.2f} | "
            f"{norm:.2f}% of runc"
        )


# Average / P95 latency

metrics = [
    (
        "avg_latency_ms",
        "Redis Average Latency",
        "redis_avg_latency"
    ),
    (
        "p95_latency_ms",
        "Redis P95 Latency",
        "redis_p95_latency"
    )
]

x = [0, 1]
width = 0.24

for metric, title, filename in metrics:

    stats = [
        get_stats(op, metric)
        for op in OPERATIONS
    ]

    fig, ax = plt.subplots(figsize=(9, 5))

    for i, runtime in enumerate(RUNTIMES):

        positions = [
            p + (i-1)*width for p in x
        ]

        means = [s[0][i] for s in stats]
        stds = [s[1][i] for s in stats]

        bars = ax.bar(
            positions,
            means,
            width=width,
            yerr=stds,
            capsize=4,
            label=LABELS[i],
            color=COLORS[i]
        )

        ax.bar_label(
            bars,
            labels=[f"{v:.3f}" for v in means],
            padding=5,
            fontsize=9
        )

    ax.set_xticks(x)
    ax.set_xticklabels(OPERATIONS)
    ax.set_title(title)
    ax.set_ylabel("Latency (ms)")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)
    ax.margins(y=0.2)

    fig.text(
        0.5, 0.01,
        "Lower is better | Mean +/- SD, n=10",
        ha="center"
    )

    fig.tight_layout(rect=[0, 0.04, 1, 1])

    fig.savefig(
        f"figures/{filename}.png",
        dpi=300
    )

    plt.close(fig)


# Normalized throughput

fig, ax = plt.subplots(figsize=(9, 5))

for i, runtime in enumerate(RUNTIMES):

    positions = [
        p + (i-1)*width for p in x
    ]

    values = [
        normalized[op][i]
        for op in OPERATIONS
    ]

    bars = ax.bar(
        positions,
        values,
        width=width,
        label=LABELS[i],
        color=COLORS[i]
    )

    ax.bar_label(
        bars,
        labels=[f"{v:.2f}%" for v in values],
        padding=5,
        fontsize=10
    )

ax.axhline(
    100,
    color="gray",
    linestyle="--"
)

ax.set_xticks(x)
ax.set_xticklabels(OPERATIONS)
ax.set_title("Normalized Redis Throughput")
ax.set_ylabel("Relative Performance (%)")
ax.legend()
ax.grid(axis="y", alpha=0.25)
ax.set_axisbelow(True)
ax.margins(y=0.2)

fig.tight_layout()

fig.savefig(
    "figures/redis_normalized.png",
    dpi=300
)

plt.close(fig)

print("\nAll Redis figures completed.")

