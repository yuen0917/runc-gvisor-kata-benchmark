
import csv
import os
import random
import select
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

# Paths below are relative to the project root. Anchor there so running
# from another directory never reads or writes results/ elsewhere.
os.chdir(Path(__file__).resolve().parents[1])

RUNTIMES = ["runc", "runsc", "kata"]
IMAGE = "ubuntu:24.04"

REPEAT = 10
WARMUP = 2

OUTPUT = Path("results/startup.csv")
OUTPUT.parent.mkdir(exist_ok=True)

random.seed(42)


def benchmark(runtime):

    # Refresh sudo authentication before timing
    subprocess.run(["sudo", "-v"], check=True)

    cmd = [
        "sudo", "-n", "docker", "run",
        "--rm",
        "--pull=never",
        f"--runtime={runtime}",
        "--cpus=1",
        "--memory=2g",
        IMAGE,
        "/bin/echo", "READY"
    ]

    with tempfile.TemporaryFile() as err:

        t0 = time.perf_counter()

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=err
        )

        readable, _, _ = select.select(
            [proc.stdout], [], [], 120
        )

        if not readable:
            raise TimeoutError(
                f"{runtime}: startup timeout"
            )

        message = proc.stdout.readline()
        t1 = time.perf_counter()

        proc.communicate(timeout=120)
        t2 = time.perf_counter()

        if proc.returncode != 0 or message.strip() != b"READY":
            err.seek(0)
            raise RuntimeError(
                f"{runtime}: "
                + err.read().decode(errors="replace")
            )

    startup_ms = (t1 - t0) * 1000
    lifecycle_ms = (t2 - t0) * 1000

    return startup_ms, lifecycle_ms


if OUTPUT.exists():
    raise SystemExit(
        "results/startup.csv already exists. "
        "Back it up before running again."
    )


print("===== Warm-up =====")

for runtime in RUNTIMES:

    for i in range(WARMUP):

        benchmark(runtime)

        print(
            f"{runtime}: "
            f"warm-up {i + 1}/{WARMUP} completed"
        )

        time.sleep(1)


print("\n===== Benchmark =====")

results = {runtime: [] for runtime in RUNTIMES}

with OUTPUT.open("x", newline="") as file:

    writer = csv.writer(file)

    writer.writerow([
        "runtime",
        "trial",
        "startup_ms",
        "lifecycle_ms"
    ])

    for trial in range(1, REPEAT + 1):

        order = RUNTIMES.copy()
        random.shuffle(order)

        for runtime in order:

            startup, lifecycle = benchmark(runtime)

            results[runtime].append(
                (startup, lifecycle)
            )

            writer.writerow([
                runtime,
                trial,
                round(startup, 3),
                round(lifecycle, 3)
            ])

            file.flush()

            print(
                f"{runtime:6s} | "
                f"Trial {trial:02d} | "
                f"Startup: {startup:.3f} ms | "
                f"Lifecycle: {lifecycle:.3f} ms"
            )

            time.sleep(1)


print("\n===== Summary =====")

for runtime in RUNTIMES:

    startup = [x[0] for x in results[runtime]]
    lifecycle = [x[1] for x in results[runtime]]

    print(f"\nRuntime: {runtime}")

    print(
        f"Startup mean: "
        f"{statistics.mean(startup):.3f} ms"
    )

    print(
        f"Startup std: "
        f"{statistics.stdev(startup):.3f} ms"
    )

    print(
        f"Lifecycle mean: "
        f"{statistics.mean(lifecycle):.3f} ms"
    )

    print(
        f"Lifecycle std: "
        f"{statistics.stdev(lifecycle):.3f} ms"
    )

print(f"\nResults saved to: {OUTPUT}")
