
import argparse
import csv
import json
import os
import random
import subprocess
import time
from pathlib import Path

# Paths below are relative to the project root. Anchor there so running
# from another directory never reads or writes results/ elsewhere.
os.chdir(Path(__file__).resolve().parents[1])

RUNTIMES = ["runc", "runsc", "kata"]
MODES = ["read", "write", "randread", "randwrite"]
IMAGE = "runtime-bench:1"

parser = argparse.ArgumentParser()

parser.add_argument(
    "--trials",
    type=int,
    choices=[1, 10],
    default=1
)

args = parser.parse_args()

REPEAT = args.trials

prefix = "fio_preliminary" if REPEAT == 1 else "fio"

OUTPUT = Path(f"results/{prefix}.csv")
LOG_DIR = Path(f"results/{prefix}_logs")

OUTPUT.parent.mkdir(exist_ok=True)

if OUTPUT.exists() or LOG_DIR.exists():
    raise SystemExit(
        "Output already exists. Back up old results first."
    )

LOG_DIR.mkdir()

random.seed(42)


SHELL_SCRIPT = """
fio --name=prepare \
    --filename=/bench/fio-test.dat \
    --rw=write \
    --bs=1m \
    --size=128m \
    --ioengine=psync \
    --iodepth=1 \
    --numjobs=1 \
    --direct=0 \
    --fallocate=none \
    --invalidate=0 \
    --eta=never \
    > /dev/null

fio --name="$1" \
    --filename=/bench/fio-test.dat \
    --rw="$1" \
    --bs="$2" \
    --size=128m \
    --ioengine=psync \
    --iodepth=1 \
    --numjobs=1 \
    --direct=0 \
    --fallocate=none \
    --invalidate=0 \
    --time_based --runtime=5 --randrepeat=1 \
    --eta=never \
    --output-format=json
"""


def benchmark(runtime, mode, trial):

    subprocess.run(
        ["sudo", "-v"],
        check=True
    )

    block_size = (
        "4k" if mode.startswith("rand") else "1m"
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
        "fio-bench", mode, block_size
    ]

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=180
    )

    log = LOG_DIR / f"{runtime}_{mode}_{trial:02d}.json"

    log.write_text(result.stdout)

    if result.stderr:

        log.with_suffix(".stderr.txt").write_text(
            result.stderr
        )

    if result.returncode != 0:

        raise RuntimeError(
            f"{runtime} {mode} failed:\n"
            f"{result.stderr}"
        )

    data = json.loads(result.stdout)

    job = data["jobs"][0]

    if job["error"] != 0:

        raise RuntimeError(
            f"fio error: {log}"
        )

    direction = (
        "read" if "read" in mode else "write"
    )

    stats = job[direction]

    bw_bytes = stats.get(
        "bw_bytes",
        stats["bw"] * 1024
    )

    bandwidth = bw_bytes / (1024 ** 2)

    iops = float(stats["iops"])

    if bandwidth <= 0 or iops <= 0:

        raise RuntimeError(
            f"Invalid result: {log}"
        )

    return bandwidth, iops


print("===== Filesystem I/O Benchmark =====")

with OUTPUT.open("x", newline="") as f:

    writer = csv.writer(f)

    writer.writerow([
        "runtime",
        "trial",
        "mode",
        "bandwidth_mib_s",
        "iops"
    ])

    for trial in range(1, REPEAT + 1):

        jobs = [
            (runtime, mode)
            for runtime in RUNTIMES
            for mode in MODES
        ]

        random.shuffle(jobs)

        for runtime, mode in jobs:

            print(
                f"\nRunning {runtime} {mode} "
                f"Trial {trial:02d}",
                flush=True
            )

            bw, iops = benchmark(
                runtime, mode, trial
            )

            writer.writerow([
                runtime,
                trial,
                mode,
                round(bw, 3),
                round(iops, 3)
            ])

            f.flush()

            print(
                f"  Bandwidth: {bw:.2f} MiB/s | "
                f"IOPS: {iops:.2f}",
                flush=True
            )

            time.sleep(1)

print(f"\nResults saved to: {OUTPUT}")
print(f"Raw logs saved to: {LOG_DIR}")
