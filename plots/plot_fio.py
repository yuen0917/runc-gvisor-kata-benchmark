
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

with open("results/fio.csv") as f:
    rows = list(csv.DictReader(f))

assert len(rows) == 120, "Incomplete CSV data"

METRICS = [
    (
        "read",
        "bandwidth_mib_s",
        "Sequential Read Bandwidth",
        "Bandwidth (MiB/s)",
        "fio_seq_read"
    ),
    (
        "write",
        "bandwidth_mib_s",
        "Sequential Write Bandwidth",
        "Bandwidth (MiB/s)",
        "fio_seq_write"
    ),
    (
        "randread",
        "iops",
        "Random Read Performance",
        "IOPS",
        "fio_rand_read"
    ),
    (
        "randwrite",
        "iops",
        "Random Write Performance",
        "IOPS",
        "fio_rand_write"
    )
]

normalized_results = {}

for mode, metric, title, ylabel, filename in METRICS:

    values = []

    for runtime in RUNTIMES:

        selected = [
            row for row in rows
            if row["runtime"] == runtime
            and row["mode"] == mode
        ]

        assert sorted(
            int(row["trial"]) for row in selected
        ) == list(range(1, 11))

        values.append([
            float(row[metric])
            for row in selected
        ])

    means = [
        statistics.mean(v) for v in values
    ]

    stds = [
        statistics.stdev(v) for v in values
    ]

    normalized = [
        m / means[0] * 100 for m in means
    ]

    normalized_results[mode] = normalized

    # Absolute performance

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
        padding=8,
        fontsize=11
    )

    ax.set_title(title, fontsize=16)
    ax.set_xlabel("Container Runtime")
    ax.set_ylabel(ylabel)

    ax.set_ylim(
        0,
        max(
            m + s for m, s in zip(means, stds)
        ) * 1.2
    )

    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)

    fig.text(
        0.5, 0.01,
        "Buffered I/O | 5 s | Higher is better | "
        "Mean +/- SD, n=10",
        ha="center"
    )

    fig.tight_layout(rect=[0, 0.04, 1, 1])

    fig.savefig(
        f"figures/{filename}.png",
        dpi=300
    )

    plt.close(fig)

    print(f"\n===== {title} =====")

    for label, mean, std, norm in zip(
        LABELS, means, stds, normalized
    ):

        print(
            f"{label:8s}: "
            f"{mean:,.2f} +/- {std:,.2f} | "
            f"{norm:.2f}% of runc"
        )


# Normalized I/O performance

modes = [
    "read", "write",
    "randread", "randwrite"
]

mode_labels = [
    "Sequential\nRead",
    "Sequential\nWrite",
    "Random\nRead",
    "Random\nWrite"
]

x = list(range(len(modes)))
width = 0.24

fig, ax = plt.subplots(figsize=(10, 6))

for i, runtime in enumerate(RUNTIMES):

    positions = [
        p + (i - 1) * width for p in x
    ]

    values = [
        normalized_results[mode][i]
        for mode in modes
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
        labels=[f"{v:.1f}%" for v in values],
        padding=3,
        fontsize=9
    )

ax.axhline(
    100,
    color="gray",
    linestyle="--"
)

ax.set_xticks(x)
ax.set_xticklabels(mode_labels)

ax.set_title(
    "Normalized Filesystem I/O Performance",
    fontsize=16
)

ax.set_ylabel("Relative Performance (%)")
ax.set_xlabel("I/O Workload")
ax.legend()
ax.grid(axis="y", alpha=0.25)
ax.set_axisbelow(True)
ax.margins(y=0.2)

fig.text(
    0.5, 0.01,
    "Buffered I/O | 5 s | Baseline: runc = 100%",
    ha="center"
)

fig.tight_layout(rect=[0, 0.04, 1, 1])

fig.savefig(
    "figures/fio_normalized.png",
    dpi=300
)

plt.close(fig)

print("\nAll Filesystem I/O figures completed.")
