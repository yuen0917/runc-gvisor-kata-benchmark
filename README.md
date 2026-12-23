# Performance and Isolation Analysis of runc, gVisor, and Kata Containers

Final project (Group 6) for the course *Virtualization Technology and Its Applications*.

![Architecture of the three runtimes: where each one handles an application's system calls (runc in the host kernel, gVisor in the user-space Sentry, Kata in a guest kernel inside a VM)](docs/architecture.png)

We compare three OCI container runtimes that put different isolation layers between an application and the host kernel:

| Runtime | Docker name | Isolation design |
|---|---|---|
| runc | `runc` | Namespaces, cgroups and seccomp on the shared host kernel |
| gVisor | `runsc` | User-space application kernel (Sentry) that implements the Linux API |
| Kata Containers | `kata` | Lightweight VM per container sandbox (QEMU/KVM) with its own guest kernel |

Six benchmarks (startup, CPU, system calls, filesystem I/O, Redis, idle memory) were run with the same images and the same resource limits on one Ubuntu VM. Each runtime ran every benchmark 10 times, which gives 390 result rows in total.

## Key results

Numbers are mean ± sample SD over 10 trials. The values in parentheses are relative to runc. ↓ means lower is better and ↑ means higher is better.

| Benchmark | runc | gVisor (runsc) | Kata |
|---|---|---|---|
| Startup latency (ms) ↓ | 155.6 ± 8.1 | 159.1 ± 15.0 (1.02×) | 2,875.8 ± 18.5 (18.48×) |
| Lifecycle latency (ms) ↓ | 241.5 ± 9.3 | 233.4 ± 12.3 (0.97×) | 3,227.8 ± 24.5 (13.37×) |
| CPU, sysbench (events/s) ↑ | 2,396.4 ± 4.6 | 2,319.3 ± 11.1 (96.8%) | 2,379.5 ± 14.3 (99.3%) |
| Syscall `getpid` (ns/call) ↓ | 334.4 ± 12.4 | 6,383.6 ± 94.4 (19.09×) | 33.3 ± 2.4 (0.10×) |
| Syscall `getuid` (ns/call) ↓ | 300.4 ± 1.7 | 6,360.0 ± 30.4 (21.17×) | 32.9 ± 1.8 (0.11×) |
| Syscall `read` (ns/call) ↓ | 418.3 ± 1.6 | 6,834.9 ± 79.8 (16.34×) | 55.4 ± 2.4 (0.13×) |
| Syscall `write` (ns/call) ↓ | 401.4 ± 1.5 | 6,519.3 ± 30.4 (16.24×) | 37.3 ± 0.5 (0.09×) |
| fio sequential read (MiB/s) ↑ | 21,617 ± 1,584 | 8,715 ± 437 (40.3%) | 9,528 ± 610 (44.1%) |
| fio sequential write (MiB/s) ↑ | 8,246 ± 429 | 5,407 ± 428 (65.6%) | 3,057 ± 298 (37.1%) |
| fio random read (kIOPS) ↑ | 705.0 ± 19.5 | 345.3 ± 15.6 (49.0%) | 1,027.6 ± 111.3 (145.8%) |
| fio random write (kIOPS) ↑ | 211.5 ± 7.6 | 284.6 ± 15.5 (134.6%) | 21.2 ± 2.9 (10.0%) |
| Redis SET (k req/s) ↑ | 53.7 ± 0.8 | 20.3 ± 0.2 (37.8%) | 171.5 ± 9.8 (319.2%) |
| Redis GET (k req/s) ↑ | 53.4 ± 0.7 | 20.0 ± 0.2 (37.4%) | 179.2 ± 8.6 (335.6%) |
| Idle memory, host MemAvailable drop (MiB) ↓ | 11.9 ± 7.5 | 13.5 ± 2.8 | 199.9 ± 8.9 |
| Idle memory, `docker stats` (MiB) ↓ | 0.441 ± 0.005 | 9.862 ± 0.213 | 2.353 ± 0.133 |

No runtime wins everywhere:

- **Kata** has much higher startup latency and idle memory use. In this setup, however, it was the fastest on short system calls and on local Redis.
- **gVisor** stays close to runc on pure computation. It pays 16–21× on system calls and reaches about 37% of runc's Redis throughput.
- **runc** and gVisor start in about the same time. runc leads on sequential I/O.

Read these numbers together with the [Limitations](#limitations) below. The presentation slides are not part of this repository.

## Repository layout

```
runtime_project/
├── README.md
├── .gitignore
├── .dockerignore
├── docker/
│   ├── Dockerfile            # runtime-bench:1 (sysbench, fio, redis, gcc, ...)
│   ├── Dockerfile.syscall    # runtime-bench-syscall:1 (adds the compiled syscall benchmark)
│   └── syscall.c             # system-call latency microbenchmark
├── benchmarks/
│   ├── benchmark_startup.py
│   ├── benchmark_cpu.py
│   ├── benchmark_syscall.py
│   ├── benchmark_fio.py
│   ├── benchmark_redis.py
│   ├── benchmark_memory.py
│   └── legacy/
│       └── benchmark_fio_fixedsize.py   # superseded fio variant, see "Other files in results/"
├── plots/                    # plot_<benchmark>.py, one per benchmark
├── results/                  # formal CSVs, raw logs, preliminary runs, environment records
├── figures/                  # PNG figures produced by plots/
└── docs/
    └── architecture.png      # the architecture diagram at the top of this README
```

## Experimental environment

| Item | Value |
|---|---|
| Physical host | AMD Ryzen 7 7700, 32 GB RAM, Windows 11 |
| Hypervisor | VMware Workstation Pro, nested AMD-V enabled |
| Guest VM | Ubuntu 24.04.5 LTS, kernel 7.0.0-38-generic, 4 vCPU, 8 GB RAM (7.7 GiB reported by `free`) |
| Docker / containerd | Docker Engine 29.10.1, containerd 2.4.2 |
| runc | 1.5.3 (libseccomp 2.5.5) |
| gVisor | runsc release-20261123.2 |
| Kata Containers | 4.4.0, runtime-rs shim with QEMU/KVM; guest kernel 6.18.62; `default_vcpus = 1`, `default_memory = 2048`, virtio-fs with `cache = auto` |

The full records are `results/environment.txt`, `results/docker_daemon_config.txt` (runtime registration in `daemon.json`) and `results/kata_config_summary.txt`.

## Reproducing the experiments

### 1. Prerequisites

- A Linux host or VM with KVM. Kata needs `/dev/kvm`. Inside a VM, nested virtualization must be enabled.
- Docker Engine with the `runsc` and `kata` runtimes registered. The `daemon.json` used here is in `results/docker_daemon_config.txt`.
- Python 3. The benchmark scripts use only the standard library. The plot scripts need `matplotlib`.
- `sudo` rights for the user running the benchmarks. Every trial calls `sudo -v` and then `sudo -n docker run ...`.

### 2. Build the images

Run these from the project root. `Dockerfile.syscall` copies `docker/syscall.c` relative to that build context.

```bash
docker pull ubuntu:24.04
docker build -f docker/Dockerfile         -t runtime-bench:1 .
docker build -f docker/Dockerfile.syscall -t runtime-bench-syscall:1 .
```

The tags must match exactly, because the benchmarks start containers with `--pull=never`.

### 3. Run the benchmarks

The scripts can be launched from any directory. They always write to `results/` under the project root.

```bash
python3 benchmarks/benchmark_startup.py              # always 10 trials
python3 benchmarks/benchmark_cpu.py                  # always 10 trials
python3 benchmarks/benchmark_syscall.py              # always 10 trials
python3 benchmarks/benchmark_fio.py    --trials 10
python3 benchmarks/benchmark_redis.py  --trials 10
python3 benchmarks/benchmark_memory.py --trials 10
```

- `benchmark_fio.py`, `benchmark_redis.py` and `benchmark_memory.py` default to `--trials 1`. That is a preliminary run, and it writes `results/<name>_preliminary.csv` instead of the formal CSV.
- In each trial the three runtimes run in random order, with a fixed seed of 42. fio shuffles all runtime × mode pairs.
- **A script will not overwrite existing results.** If its output CSV (or log directory) already exists, it exits before starting any container. Move the current `results/` contents somewhere else before re-running.

### 4. Plot

```bash
python3 plots/plot_startup.py
python3 plots/plot_cpu.py
python3 plots/plot_syscall.py
python3 plots/plot_fio.py
python3 plots/plot_redis.py
python3 plots/plot_memory.py
```

The plot scripts can also be launched from any directory. Each one reads a formal CSV from `results/` and asserts that all 10 trials are present for every runtime. It writes 300-dpi PNGs to `figures/`. With a different matplotlib version or font setup, regenerated images may not be pixel-identical to the committed ones.

## Benchmarks

Every container runs with `--rm --pull=never --cpus=1 --memory=2g`.

| Benchmark | Workload and parameters | Output | Figures |
|---|---|---|---|
| Startup | `ubuntu:24.04` running `/bin/echo READY`. The host measures with `perf_counter` around `sudo -n docker run`. **Startup** is the time until `READY` is read. **Lifecycle** is the time until `docker run --rm` returns. 2 warm-up runs per runtime. | `startup.csv` | `startup*.png`, `lifecycle*.png` |
| CPU | `sysbench cpu`, 1 thread, prime limit 20,000, 10 s | `cpu.csv`, `cpu_logs/` | `cpu_*.png` |
| System call | `docker/syscall.c` (gcc -O2). Calls `getpid`, `getuid`, a 1-byte `read` from `/dev/zero` and a 1-byte `write` to `/dev/null` through `syscall()`. 10k warm-up calls, then 1M timed calls each, timed with `CLOCK_MONOTONIC` | `syscall.csv`, `syscall_logs/` | `syscall_*.png` |
| Filesystem I/O | `fio` on a 128 MiB file in the container rootfs, laid out by a preparatory write. Sequential read/write uses 1 MiB blocks; random read/write uses 4 KiB blocks. Settings: `psync`, iodepth 1, 1 job, `direct=0` (buffered), `invalidate=0`, 5 s time-based | `fio.csv`, `fio_logs/` | `fio_*.png` |
| Redis | `redis-server` and `redis-benchmark` in the same container over 127.0.0.1, with no persistence. 50 clients, 256 B values, one key, pipeline 1. 10k warm-up requests, then 100k requests each for SET and GET | `redis.csv`, `redis_logs/` | `redis_*.png` |
| Memory | Idle `sleep 300` container. Host `MemAvailable` is sampled 10 times at 0.5 s intervals in three phases: before start, while running (after 5 s settling) and after removal (after 5 s). The median of each phase is used. Overhead = before − running; drift = before − after. `docker stats` is also recorded | `memory.csv`, `memory_logs/` | `memory_*.png` |

### Other files in `results/`

- `runtime_resource_info.txt` and `redis_cpu_config.txt`: CPU count and cgroup limits as seen inside each runtime.
- `fio_filesystem_info.txt`: the root filesystem each runtime presents. runc uses overlayfs, gVisor uses its own overlay, and Kata uses virtio-fs.
- `*_preliminary.csv` and `*_preliminary_logs/`: single-trial runs (`--trials 1`) made before the formal runs.
- `cpu_preliminary/`: one sysbench output per runtime, recorded before the formal CPU benchmark.
- `fio_fixedsize_preliminary/`: output of `benchmarks/legacy/benchmark_fio_fixedsize.py`. That variant ran fio for a fixed size instead of a fixed time, and `benchmark_fio.py` replaced it. It writes to the same paths as the preliminary run of `benchmark_fio.py`, so its earlier output was moved into this folder by hand.

## Limitations

- **Nested virtualization.** Every runtime runs inside a VMware guest, and Kata adds a second VM layer (nested KVM). The absolute numbers do not carry over to bare metal.
- **Equal limits do not mean equal resources.** Inside the container, runc sees 4 CPUs, gVisor 2 and Kata 2 (`results/runtime_resource_info.txt`). gVisor also does not expose cgroup v2 `cpu.max` inside the sandbox.
- **Kernel-path differences are not isolated.** Kata runs its own guest kernel (6.18.62). runc uses the host kernel (7.0.0) with Docker's default seccomp profile. The system-call and Redis results may depend on kernel version, CPU-vulnerability mitigations and seccomp, and this study does not separate those factors.
- **fio measures buffered I/O on each runtime's rootfs**, including page-cache effects. It does not measure raw disk throughput.
- **Redis runs client and server in one container**, so no cross-container or network path is exercised. A Kubernetes deployment [2] is not directly comparable.
- **The memory measurements have different boundaries.** Host `MemAvailable` deltas are noisy at the 10 MiB level. `docker stats` does not count Kata's VM.
- **Isolation strength and container density are not measured.** Isolation is analysed only at the architecture level.

## References

[1] X. Wang, J. Du, and H. Liu, "Performance and isolation analysis of RunC, gVisor and Kata Containers runtimes," *Cluster Computing*, vol. 25, pp. 1497–1513, 2022. doi:10.1007/s10586-021-03517-8

[2] W. Viktorsson, C. Klein, and J. Tordsson, "Security-Performance Trade-offs of Kubernetes Container Runtimes," *IEEE MASCOTS*, 2020. doi:10.1109/MASCOTS50786.2020.9285946

[3] E. G. Young et al., "The True Cost of Containing: A gVisor Case Study," *USENIX HotCloud*, 2019.

[4] K. Lee et al., "Impact of Secure Container Runtimes on File I/O Performance in Edge Computing," *Applied Sciences*, vol. 13, no. 24, p. 13329, 2023. doi:10.3390/app132413329

Documentation: [gVisor](https://gvisor.dev/docs/), [Kata Containers](https://kata-containers.github.io/kata-containers/), [`/proc` filesystem](https://docs.kernel.org/filesystems/proc.html), [`docker stats`](https://docs.docker.com/reference/cli/docker/container/stats/)
