
import csv
import os
import re
import math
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

with open("results/memory.csv") as f:
    rows = list(csv.DictReader(f))

assert len(rows) == 30, "Incomplete memory data"


def get_rows(runtime):

    selected = [
        row for row in rows
        if row["runtime"] == runtime
    ]

    assert sorted(
        int(row["trial"]) for row in selected
    ) == list(range(1, 11))

    return sorted(
        selected,
        key=lambda row: int(row["trial"])
    )


def get_values(runtime, metric):

    values = [
        float(row[metric])
        for row in get_rows(runtime)
    ]

    assert all(math.isfinite(v) for v in values)

    return values


def get_stats(metric):

    values = [
        get_values(runtime, metric)
        for runtime in RUNTIMES
    ]

    means = [
        statistics.mean(v) for v in values
    ]

    stds = [
        statistics.stdev(v) for v in values
    ]

    return means, stds


# Convert Docker Stats units into MiB

def docker_to_mib(text):

    usage = text.split("/")[0].strip()

    match = re.fullmatch(
        r"([\d.]+)\s*(B|KiB|MiB|GiB|kB|KB|MB|GB)",
        usage
    )

    if not match:
        return None

    value = float(match.group(1))
    unit = match.group(2)

    factors = {
        "B": 1 / 1024**2,
        "KiB": 1 / 1024,
        "MiB": 1,
        "GiB": 1024,
        "kB": 1000 / 1024**2,
        "KB": 1000 / 1024**2,
        "MB": 1000**2 / 1024**2,
        "GB": 1000**3 / 1024**2
    }

    return value * factors[unit]


def bar_plot(
    means, stds, title,
    ylabel, filename, footer
):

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
        padding=7,
        fontsize=11
    )

    ax.set_title(title, fontsize=16)
    ax.set_xlabel("Container Runtime")
    ax.set_ylabel(ylabel)

    low = min(
        0,
        min(m-s for m, s in zip(means, stds))
    )

    high = max(
        0,
        max(m+s for m, s in zip(means, stds))
    )

    padding = max((high-low)*0.20, 0.01)

    ax.set_ylim(
        low-padding if low < 0 else 0,
        high+padding
    )

    ax.axhline(0, color="gray", linewidth=0.8)
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)

    fig.text(
        0.5, 0.01,
        footer,
        ha="center"
    )

    fig.tight_layout(rect=[0, 0.04, 1, 1])

    fig.savefig(
        f"figures/{filename}.png",
        dpi=300
    )

    plt.close(fig)


# 1. Host memory overhead

means, stds = get_stats("overhead_mib")

bar_plot(
    means,
    stds,
    "Host Memory Overhead",
    "MemAvailable Reduction (MiB)",
    "memory_overhead",
    "Idle container | Mean +/- SD, n=10"
)

print("\n===== Host Memory Overhead =====")

for label, mean, std in zip(
    LABELS, means, stds
):
    print(
        f"{label:8s}: "
        f"{mean:.2f} +/- {std:.2f} MiB"
    )


# 2. Baseline drift

drift_means, drift_stds = get_stats(
    "baseline_drift_mib"
)

bar_plot(
    drift_means,
    drift_stds,
    "Memory Baseline Drift",
    "Baseline Drift (MiB)",
    "memory_baseline_drift",
    "Before minus after stop | Mean +/- SD, n=10"
)

print("\n===== Baseline Drift =====")

for label, mean, std in zip(
    LABELS, drift_means, drift_stds
):
    print(
        f"{label:8s}: "
        f"{mean:.2f} +/- {std:.2f} MiB"
    )


# 3. Individual trial results

fig, ax = plt.subplots(figsize=(10, 5))

for runtime, label, color in zip(
    RUNTIMES, LABELS, COLORS
):

    values = get_values(
        runtime, "overhead_mib"
    )

    ax.plot(
        range(1, 11),
        values,
        marker="o",
        linewidth=1.8,
        label=label,
        color=color
    )

ax.set_title("Memory Overhead Across Trials")
ax.set_xlabel("Trial")
ax.set_ylabel("MemAvailable Reduction (MiB)")
ax.set_xticks(range(1, 11))
ax.axhline(0, color="gray", linestyle="--")
ax.legend()
ax.grid(alpha=0.25)

fig.tight_layout()

fig.savefig(
    "figures/memory_trials.png",
    dpi=300
)

plt.close(fig)


# 4. Docker-reported memory usage

docker_values = []

for runtime in RUNTIMES:

    values = [
        docker_to_mib(row["docker_stats"])
        for row in get_rows(runtime)
    ]

    docker_values.append(values)

if all(
    v is not None
    for group in docker_values
    for v in group
):

    docker_means = [
        statistics.mean(v)
        for v in docker_values
    ]

    docker_stds = [
        statistics.stdev(v)
        for v in docker_values
    ]

    bar_plot(
        docker_means,
        docker_stds,
        "Docker-reported Memory Usage",
        "Memory Usage (MiB)",
        "memory_docker_stats",
        "Runtime-reported usage | Mean +/- SD, n=10"
    )

    print("\n===== Docker Stats Memory =====")

    for label, mean, std in zip(
        LABELS, docker_means, docker_stds
    ):
        print(
            f"{label:8s}: "
            f"{mean:.3f} +/- {std:.3f} MiB"
        )

else:
    print(
        "\nDocker Stats contains missing values. "
        "Docker Stats figure skipped."
    )

print("\nAll available memory figures completed.")
