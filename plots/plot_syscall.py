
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

SYSCALLS = ["getpid", "getuid", "read", "write"]

Path("figures").mkdir(exist_ok=True)

with open("results/syscall.csv") as f:
    rows = list(csv.DictReader(f))

assert len(rows) == 120

means = {}
stds = {}

for runtime in RUNTIMES:

    means[runtime] = []
    stds[runtime] = []

    for name in SYSCALLS:

        selected = [
            r for r in rows
            if r["runtime"] == runtime
            and r["syscall"] == name
        ]

        assert sorted(
            int(r["trial"]) for r in selected
        ) == list(range(1, 11))

        values = [
            float(r["ns_per_call"])
            for r in selected
        ]

        means[runtime].append(
            statistics.mean(values)
        )

        stds[runtime].append(
            statistics.stdev(values)
        )


# Grouped bar chart

x = list(range(len(SYSCALLS)))
width = 0.24

fig, ax = plt.subplots(figsize=(10, 6))

for i, runtime in enumerate(RUNTIMES):

    positions = [
        p + (i - 1) * width for p in x
    ]

    ax.bar(
        positions,
        means[runtime],
        width=width,
        yerr=stds[runtime],
        capsize=4,
        label=LABELS[i],
        color=COLORS[i]
    )

ax.set_xticks(x)
ax.set_xticklabels(SYSCALLS)
ax.set_xlabel("System Call")
ax.set_ylabel("Latency (ns/call)")
ax.set_title("System Call Latency")
ax.legend()
ax.grid(axis="y", alpha=0.25)
ax.set_axisbelow(True)

fig.text(
    0.5, 0.01,
    "Lower is better | Mean +/- SD, n=10",
    ha="center"
)

fig.tight_layout(rect=[0, 0.04, 1, 1])
fig.savefig("figures/syscall_latency.png", dpi=300)
plt.close(fig)


# Normalized latency

fig, ax = plt.subplots(figsize=(10, 6))

for i, runtime in enumerate(RUNTIMES):

    positions = [
        p + (i - 1) * width for p in x
    ]

    normalized = [
        a / b for a, b in zip(
            means[runtime], means["runc"]
        )
    ]

    bars = ax.bar(
        positions,
        normalized,
        width=width,
        label=LABELS[i],
        color=COLORS[i]
    )

    ax.bar_label(
        bars,
        labels=[f"{v:.2f}x" for v in normalized],
        padding=3,
        fontsize=8
    )

ax.axhline(1, color="gray", linestyle="--")
ax.set_xticks(x)
ax.set_xticklabels(SYSCALLS)
ax.set_xlabel("System Call")
ax.set_ylabel("Relative Latency (runc = 1)")
ax.set_title("Normalized System Call Latency")
ax.legend()
ax.grid(axis="y", alpha=0.25)
ax.set_axisbelow(True)
ax.margins(y=0.15)

fig.tight_layout()
fig.savefig("figures/syscall_normalized.png", dpi=300)
plt.close(fig)


# Individual system call figures

for j, name in enumerate(SYSCALLS):

    fig, ax = plt.subplots(figsize=(8, 5))

    values = [means[r][j] for r in RUNTIMES]
    errors = [stds[r][j] for r in RUNTIMES]

    bars = ax.bar(
        LABELS,
        values,
        yerr=errors,
        capsize=6,
        color=COLORS
    )

    ax.bar_label(
        bars,
        labels=[f"{v:.2f}" for v in values],
        padding=8
    )

    ax.set_title(f"{name}() System Call Latency")
    ax.set_ylabel("Latency (ns/call)")
    ax.set_xlabel("Container Runtime")

    ax.set_ylim(
        0,
        max(m+s for m,s in zip(values,errors))*1.2
    )

    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)

    fig.tight_layout()
    fig.savefig(
        f"figures/syscall_{name}.png",
        dpi=300
    )
    plt.close(fig)

print("All system call figures completed.")
