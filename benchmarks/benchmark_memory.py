
import argparse
import csv
import os
import random
import statistics
import subprocess
import time
import uuid
from pathlib import Path

# Paths below are relative to the project root. Anchor there so running
# from another directory never reads or writes results/ elsewhere.
os.chdir(Path(__file__).resolve().parents[1])

RUNTIMES = ["runc", "runsc", "kata"]
IMAGE = "runtime-bench:1"

SAMPLES = 10
INTERVAL = 0.5
STABILIZE = 5

parser = argparse.ArgumentParser()
parser.add_argument(
    "--trials",
    type=int,
    choices=[1, 10],
    default=1
)

args = parser.parse_args()
REPEAT = args.trials

prefix = (
    "memory_preliminary"
    if REPEAT == 1 else "memory"
)

OUTPUT = Path(f"results/{prefix}.csv")
LOG_DIR = Path(f"results/{prefix}_logs")

OUTPUT.parent.mkdir(exist_ok=True)

if OUTPUT.exists() or LOG_DIR.exists():
    raise SystemExit(
        "Output already exists. "
        "Back up old results first."
    )

LOG_DIR.mkdir()

random.seed(42)


def docker(*args):

    return subprocess.run(
        ["sudo", "-n", "docker", *args],
        capture_output=True,
        text=True,
        check=True,
        timeout=120
    ).stdout.strip()


def available_mib():

    with open("/proc/meminfo") as f:

        for line in f:

            if line.startswith("MemAvailable:"):

                return int(line.split()[1]) / 1024

    raise RuntimeError("MemAvailable not found")


def sample_memory():

    values = []

    for _ in range(SAMPLES):

        values.append(available_mib())

        time.sleep(INTERVAL)

    return values


def benchmark(runtime, trial):

    subprocess.run(
        ["sudo", "-v"],
        check=True
    )

    name = (
        f"memory-{runtime}-"
        f"{trial}-{uuid.uuid4().hex[:8]}"
    )

    before_samples = sample_memory()

    before = statistics.median(before_samples)

    stats = "N/A"

    try:

        cid = docker(
            "run",
            "-d",
            "--rm",
            "--pull=never",
            "--name", name,
            f"--runtime={runtime}",
            "--cpus=1",
            "--memory=2g",
            IMAGE,
            "sleep", "300"
        )

        time.sleep(STABILIZE)

        running_samples = sample_memory()

        running = statistics.median(
            running_samples
        )

        if docker(
            "inspect",
            "-f", "{{.State.Running}}",
            cid
        ) != "true":

            raise RuntimeError(
                f"{runtime} is not running"
            )

        try:

            stats = docker(
                "stats",
                "--no-stream",
                "--format", "{{.MemUsage}}",
                cid
            )

        except (
            subprocess.CalledProcessError,
            subprocess.TimeoutExpired
        ):

            stats = "N/A"

    finally:

        subprocess.run(
            [
                "sudo", "-n", "docker",
                "rm", "-f", name
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=120
        )

        if docker(
            "ps", "-a",
            "--filter", f"name=^/{name}$",
            "--format", "{{.Names}}"
        ):
            raise RuntimeError(
                f"Cleanup failed: {name}"
            )

    time.sleep(STABILIZE)

    after_samples = sample_memory()

    after_stop = statistics.median(after_samples)

    overhead = before - running

    drift = before - after_stop

    log = LOG_DIR / f"{runtime}_{trial:02d}.csv"

    with log.open("w", newline="") as f:

        writer = csv.writer(f)

        writer.writerow([
            "phase",
            "sample",
            "available_mib"
        ])

        for phase, samples in [
            ("before", before_samples),
            ("running", running_samples),
            ("after_stop", after_samples)
        ]:

            for i, value in enumerate(samples, 1):

                writer.writerow([
                    phase,
                    i,
                    value
                ])

    print(f"  Before:      {before:.2f} MiB")
    print(f"  Running:     {running:.2f} MiB")
    print(f"  Overhead:    {overhead:.2f} MiB")
    print(f"  After stop:  {after_stop:.2f} MiB")
    print(f"  Drift:       {drift:.2f} MiB")
    print(f"  Docker Stats: {stats}", flush=True)

    return before, running, overhead, after_stop, drift, stats


results = {
    runtime: []
    for runtime in RUNTIMES
}

print("===== Memory Overhead Benchmark =====")

with OUTPUT.open("x", newline="") as f:

    writer = csv.writer(f)

    writer.writerow([
        "runtime",
        "trial",
        "before_mib",
        "running_mib",
        "overhead_mib",
        "after_stop_mib",
        "baseline_drift_mib",
        "docker_stats"
    ])

    for trial in range(1, REPEAT + 1):

        order = RUNTIMES.copy()

        random.shuffle(order)

        for runtime in order:

            print(
                f"\n===== {runtime} "
                f"Trial {trial:02d} =====",
                flush=True
            )

            values = benchmark(
                runtime,
                trial
            )

            writer.writerow([
                runtime,
                trial,
                *values
            ])

            f.flush()

            results[runtime].append(
                values[2]
            )

            time.sleep(1)


print("\n===== Memory Summary =====")

for runtime in RUNTIMES:

    values = results[runtime]

    mean = statistics.mean(values)

    std = (
        f"{statistics.stdev(values):.2f}"
        if len(values) > 1 else "N/A"
    )

    print(
        f"{runtime:6s}: "
        f"{mean:.2f} +/- {std} MiB"
    )

print(f"\nResults saved to: {OUTPUT}")
print(f"Raw logs saved to: {LOG_DIR}")

