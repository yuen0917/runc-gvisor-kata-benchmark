
import csv
import os
import random
import re
import statistics
import subprocess
import time
from pathlib import Path

# Paths below are relative to the project root. Anchor there so running
# from another directory never reads or writes results/ elsewhere.
os.chdir(Path(__file__).resolve().parents[1])

RUNTIMES = ["runc", "runsc", "kata"]
IMAGE = "runtime-bench:1"

REPEAT = 10
DURATION = 10

OUTPUT = Path("results/cpu.csv")
LOG_DIR = Path("results/cpu_logs")

OUTPUT.parent.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)

random.seed(42)


def benchmark(runtime, trial):

    subprocess.run(["sudo", "-v"], check=True)

    cmd = [
        "sudo", "-n", "docker", "run",
        "--rm",
        "--pull=never",
        f"--runtime={runtime}",
        "--cpus=1",
        "--memory=2g",
        IMAGE,
        "sysbench", "cpu",
        "--threads=1",
        "--cpu-max-prime=20000",
        f"--time={DURATION}",
        "run"
    ]

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=120
    )

    output = result.stdout

    log_file = LOG_DIR / f"{runtime}_{trial:02d}.txt"

    log_file.write_text(
        output + "\nSTDERR:\n" + result.stderr
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"{runtime} failed. Check {log_file}"
        )

    eps_match = re.search(
        r"events per second:\s+([\d.]+)",
        output
    )

    avg_match = re.search(
        r"avg:\s+([\d.]+)",
        output
    )

    p95_match = re.search(
        r"95th percentile:\s+([\d.]+)",
        output
    )

    if not all([eps_match, avg_match, p95_match]):
        raise RuntimeError(
            f"Cannot parse output: {log_file}"
        )

    eps = float(eps_match.group(1))
    avg_ms = float(avg_match.group(1))
    p95_ms = float(p95_match.group(1))

    return eps, avg_ms, p95_ms


if OUTPUT.exists():
    raise SystemExit(
        "results/cpu.csv already exists. "
        "Back it up before running again."
    )

results = {runtime: [] for runtime in RUNTIMES}

print("===== CPU Performance Benchmark =====")

with OUTPUT.open("x", newline="") as f:

    writer = csv.writer(f)

    writer.writerow([
        "runtime",
        "trial",
        "events_per_second",
        "avg_latency_ms",
        "p95_latency_ms"
    ])

    for trial in range(1, REPEAT + 1):

        order = RUNTIMES.copy()
        random.shuffle(order)

        for runtime in order:

            eps, avg_ms, p95_ms = benchmark(
                runtime, trial
            )

            results[runtime].append(
                (eps, avg_ms, p95_ms)
            )

            writer.writerow([
                runtime,
                trial,
                eps,
                avg_ms,
                p95_ms
            ])

            f.flush()

            print(
                f"{runtime:6s} | "
                f"Trial {trial:02d} | "
                f"{eps:.2f} events/s | "
                f"Avg: {avg_ms:.3f} ms | "
                f"P95: {p95_ms:.3f} ms",
                flush=True
            )

            time.sleep(1)

print("\n===== Summary =====")

baseline = statistics.mean(
    x[0] for x in results["runc"]
)

for runtime in RUNTIMES:

    eps_values = [
        x[0] for x in results[runtime]
    ]

    mean = statistics.mean(eps_values)
    std = statistics.stdev(eps_values)
    normalized = mean / baseline * 100

    print(f"\nRuntime: {runtime}")
    print(f"Mean: {mean:.2f} events/s")
    print(f"Std: {std:.2f} events/s")
    print(f"Relative to runc: {normalized:.2f}%")

print(f"\nResults saved to: {OUTPUT}")
