
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
ENV LC_ALL=C

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        sysbench \
        gcc \
        libc6-dev \
        fio \
        redis-server \
        redis-tools \
        iperf3 \
        procps \
        time \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /bench

CMD ["/bin/bash"]
