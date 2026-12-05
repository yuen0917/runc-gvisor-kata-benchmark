
import argparse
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
OPERATIONS = ["SET", "GET"]
IMAGE = "runtime-bench:1"

CLIENTS = 50
REQUESTS = 100000
WARMUP = 10000
DATA_SIZE = 256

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
    "redis_preliminary"
    if REPEAT == 1 else "redis"
)

OUTPUT = Path(f"results/{prefix}.csv")
LOG_DIR = Path(f"results/{prefix}_logs")

OUTPUT.parent.mkdir(exist_ok=True)

if OUTPUT.exists() or LOG_DIR.exists():
    raise SystemExit(
        "Output already exists. Back up old results first."
    )

LOG_DIR.mkdir()
random.seed(42)


SHELL_SCRIPT = r"""
redis-server \
    --bind 127.0.0.1 \
    --port 6379 \
    --save "" \
    --appendonly no \
    --daemonize no \
    > /tmp/redis-server.log 2>&1 &

server_pid=$!

cleanup() {
    kill "$server_pid" 2>/dev/null || true
    wait "$server_pid" 2>/dev/null || true
}

trap cleanup EXIT

ready=0

for i in $(seq 1 100); do

    if [ "$(redis-cli ping 2>/dev/null)" = "PONG" ]; then
        ready=1
        break
    fi

    sleep 0.1
done

if [ "$ready" != "1" ]; then
    cat /tmp/redis-server.log >&2
    exit 1
fi

# Warm-up benchmark
redis-benchmark \
    -h 127.0.0.1 \
    -p 6379 \
    -c "$1" \
    -n "$2" \
    -d "$3" \
    -r 1 \
    -P 1 \
    -k 1 \
    -t set,get \
    --csv > /dev/null

# Check the warmed-up keyspace
test "$(redis-cli DBSIZE)" = "1"

# Formal benchmark
redis-benchmark \
    -h 127.0.0.1 \
    -p 6379 \
    -c "$1" \
    -n "$4" \
    -d "$3" \
    -r 1 \
    -P 1 \
    -k 1 \
    -t set,get \
    --csv
"""


def benchmark(runtime, trial):

    subprocess.run(
        ["sudo", "-v"],
        check=True
    )

    cmd = [
        "sudo", "-n", "docker", "run",
        "--rm",
        "--pull=never",
        f"--runtime={runtime}",
        "--cpus=1",
        "--memory=2g",
        IMAGE,
        "sh", "-ec", SHELL_SCRIPT,
        "redis-bench",
        str(CLIENTS),
        str(WARMUP),
        str(DATA_SIZE),
        str(REQUESTS)
    ]

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=300
    )

    log = LOG_DIR / f"{runtime}_{trial:02d}.csv"
    log.write_text(result.stdout)

    if result.stderr:
        log.with_suffix(".stderr.txt").write_text(
            result.stderr
        )

    if result.returncode != 0:
        raise RuntimeError(
            f"{runtime} failed. Check {log}\n"
            f"{result.stderr}"
        )

    rows = list(
        csv.DictReader(
            io.StringIO(result.stdout)
        )
    )

    if sorted(r["test"].upper() for r in rows) != sorted(OPERATIONS):
        raise RuntimeError(
            f"Invalid Redis output: {log}"
        )

    values = {}

    for row in rows:

        operation = row["test"].upper()

        rps = float(row["rps"])
        avg = float(row["avg_latency_ms"])
        p95 = float(row["p95_latency_ms"])

        if not all(
            math.isfinite(v) and v >= 0
            for v in [rps, avg, p95]
        ) or rps <= 0:
            raise RuntimeError(
                f"Invalid measurements: {log}"
            )

        values[operation] = (rps, avg, p95)

    return values


results = {
    runtime: {
        operation: []
        for operation in OPERATIONS
    }
    for runtime in RUNTIMES
}


print("===== Redis Throughput Benchmark =====")

with OUTPUT.open("x", newline="") as f:

    writer = csv.writer(f)

    writer.writerow([
        "runtime",
        "trial",
        "operation",
        "requests_per_second",
        "avg_latency_ms",
        "p95_latency_ms"
    ])

    for trial in range(1, REPEAT + 1):

        order = RUNTIMES.copy()
        random.shuffle(order)

        for runtime in order:

            print(
                f"\nRunning {runtime} "
                f"Trial {trial:02d}",
                flush=True
            )

            values = benchmark(runtime, trial)

            for operation in OPERATIONS:

                rps, avg, p95 = values[operation]

                results[runtime][operation].append(
                    (rps, avg, p95)
                )

                writer.writerow([
                    runtime,
                    trial,
                    operation,
                    rps,
                    avg,
                    p95
                ])

                print(
                    f"  {operation}: "
                    f"{rps:.2f} requests/s | "
                    f"Avg: {avg:.3f} ms | "
                    f"P95: {p95:.3f} ms",
                    flush=True
                )

            f.flush()
            time.sleep(1)


print("\n===== Summary =====")

for operation in OPERATIONS:

    print(f"\n===== {operation} =====")

    baseline = statistics.mean(
        x[0] for x in results["runc"][operation]
    )

    for runtime in RUNTIMES:

        measurements = results[runtime][operation]

        throughput = [
            x[0] for x in measurements
        ]

        mean = statistics.mean(throughput)

        std = (
            statistics.stdev(throughput)
            if len(throughput) > 1 else None
        )

        normalized = mean / baseline * 100

        avg_latency = statistics.mean(
            x[1] for x in measurements
        )

        p95_latency = statistics.mean(
            x[2] for x in measurements
        )

        std_text = (
            f"{std:.2f}"
            if std is not None else "N/A"
        )

        print(
            f"{runtime:6s}: "
            f"{mean:.2f} +/- {std_text} requests/s | "
            f"{normalized:.2f}% of runc"
        )

        print(
            f"        Avg: {avg_latency:.3f} ms | "
            f"P95: {p95_latency:.3f} ms"
        )

print(f"\nResults saved to: {OUTPUT}")
print(f"Raw logs saved to: {LOG_DIR}")
