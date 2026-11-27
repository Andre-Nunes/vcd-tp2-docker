FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    sysbench \
    fio \
    iperf3 \
    iputils-ping \
    procps \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /bench
COPY scripts/run_benchmarks.sh /bench/run_benchmarks.sh
RUN sed -i 's/\r$//' /bench/run_benchmarks.sh && chmod +x /bench/run_benchmarks.sh

ENTRYPOINT ["/bench/run_benchmarks.sh"]