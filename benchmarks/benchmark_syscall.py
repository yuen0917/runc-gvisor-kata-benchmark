
import csv
import io
import math
import os
import random
import statistics
import subprocess
import time
from pathlib import Path

# Paths below are relative to the project root. Anchor there so running
# from another directory never reads or writes results/ elsewhere.
os.chdir(Path(__file__).resolve().parents[1])

RUNTIMES = ["runc", "runsc", "kata"]
SYSCALLS = ["getpid", "getuid", "read", "write"]
IMAGE = "runtime-bench-syscall:1"
REPEAT = 10

OUTPUT = Path("results/syscall.csv")
LOG_DIR = Path("results/syscall_logs")

OUTPUT.parent.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)

random.seed(42)

if OUTPUT.exists():
    raise SystemExit(
        "results/syscall.csv already exists. "
        "Back it up before running again."
    )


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
        "/bench/syscall_bench"
    ]

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=300
    )

    log = LOG_DIR / f"{runtime}_{trial:02d}.txt"

    log.write_text(
        result.stdout + "\nSTDERR:\n" + result.stderr
    )

    if result.returncode != 0:
        raise RuntimeError(f"Failed: {log}")

    rows = list(csv.DictReader(
        io.StringIO(result.stdout)
    ))

    if sorted(r["syscall"] for r in rows) != sorted(SYSCALLS):
        raise RuntimeError(f"Invalid output: {log}")

    values = {
        r["syscall"]: float(r["ns_per_call"])
        for r in rows
    }

    if not all(
        math.isfinite(v) and v > 0
        for v in values.values()
    ):
        raise RuntimeError(f"Invalid measurements: {log}")

    return values


results = {
    runtime: {name: [] for name in SYSCALLS}
    for runtime in RUNTIMES
}

with OUTPUT.open("x", newline="") as f:

    writer = csv.writer(f)

    writer.writerow([
        "runtime",
        "trial",
        "syscall",
        "ns_per_call"
    ])

    for trial in range(1, REPEAT + 1):

        order = RUNTIMES.copy()
        random.shuffle(order)

        for runtime in order:

            values = benchmark(runtime, trial)

            print(f"\n{runtime} | Trial {trial:02d}")

            for name in SYSCALLS:

                value = values[name]

                results[runtime][name].append(value)

                writer.writerow([
                    runtime, trial, name, value
                ])

                print(
                    f"  {name:8s}: {value:.3f} ns/call",
                    flush=True
                )

            f.flush()
            time.sleep(1)


print("\n===== Summary =====")

for name in SYSCALLS:

    print(f"\nSystem Call: {name}")

    baseline = statistics.mean(
        results["runc"][name]
    )

    for runtime in RUNTIMES:

        values = results[runtime][name]
        mean = statistics.mean(values)
        std = statistics.stdev(values)

        print(
            f"{runtime:6s}: "
            f"{mean:.3f} +/- {std:.3f} ns/call, "
            f"{mean / baseline:.2f}x runc"
        )

print(f"\nResults saved to: {OUTPUT}")
