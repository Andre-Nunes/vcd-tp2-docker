#!/usr/bin/env bash
set -euo pipefail

ENV_NAME="${ENV_NAME:-docker_local_limited}"
OUT_DIR="/results/${ENV_NAME}"
DATA_DIR="/data"
IPERF_HOST="${IPERF_HOST:-}"

WARMUP=5
DURATION=30
REPS=5
PAUSE=3
FIO_FILE="${DATA_DIR}/fio_testfile"

mkdir -p "${OUT_DIR}"/{sysbench,fio,iperf3,meta}

echo "=== [1/4] A recolher metadados do ambiente (${ENV_NAME}) ==="
{
  echo "Date: $(date -Iseconds)"
  echo "Kernel: $(uname -a)"
  echo "CPUs: $(nproc)"
  echo "Sysbench: $(sysbench --version)"
  echo "FIO: $(fio --version)"
  echo "iPerf3: $(iperf3 --version | head -n 1)"
  free -h
} > "${OUT_DIR}/meta/system_info.txt"

echo "=== [2/4] Benchmarks Sysbench (CPU 1T, CPU 2T, Memória) ==="
run_sysbench() {
  local name="$1"; shift
  echo "-> Aquecimento (${WARMUP}s): ${name}"
  sysbench "$@" --time="${WARMUP}" run > /dev/null
  sleep "${PAUSE}"
  for i in $(seq 1 "${REPS}"); do
    echo "-> ${name} | Repetição ${i}/${REPS}"
    sysbench "$@" --time="${DURATION}" run > "${OUT_DIR}/sysbench/${name}_rep${i}.txt"
    sleep "${PAUSE}"
  done
}

run_sysbench "cpu_1t" cpu --cpu-max-prime=10000 --threads=1
run_sysbench "cpu_2t" cpu --cpu-max-prime=10000 --threads=2
run_sysbench "memory_1t" memory --memory-block-size=1M --memory-total-size=100T \
  --memory-oper=write --memory-access-mode=seq --threads=1

echo "=== [3/4] Benchmarks FIO (Armazenamento) ==="
echo "-> A preparar ficheiro de 512 MiB em ${FIO_FILE}"
fio --name=prep --filename="${FIO_FILE}" --rw=write --bs=1M --size=512M \
  --ioengine=libaio --iodepth=16 --numjobs=1 --direct=1 > /dev/null

run_fio() {
  local name="$1"; shift
  echo "-> Aquecimento (${WARMUP}s): ${name}"
  fio --name="${name}_warm" --filename="${FIO_FILE}" --size=512M \
    --ioengine=libaio --iodepth=16 --numjobs=1 --direct=1 \
    --time_based --runtime="${WARMUP}" "$@" > /dev/null
  sleep "${PAUSE}"
  for i in $(seq 1 "${REPS}"); do
    echo "-> ${name} | Repetição ${i}/${REPS}"
    fio --name="${name}" --filename="${FIO_FILE}" --size=512M \
      --ioengine=libaio --iodepth=16 --numjobs=1 --direct=1 \
      --time_based --runtime="${DURATION}" "$@" \
      --output-format=json > "${OUT_DIR}/fio/${name}_rep${i}.json"
    sleep "${PAUSE}"
  done
}

run_fio "seq_read"  --rw=read --bs=1M
run_fio "seq_write" --rw=write --bs=1M --end_fsync=1
run_fio "rand_read" --rw=randread --bs=4k --randrepeat=1 --randseed=20261018
run_fio "rand_write" --rw=randwrite --bs=4k --randrepeat=1 --randseed=20261018 --end_fsync=1

rm -f "${FIO_FILE}"

if [[ -n "${IPERF_HOST}" ]]; then
  echo "=== [4/4] Benchmarks iPerf3 (Rede -> ${IPERF_HOST}) ==="
  for mode in tcp udp; do
    extra=()
    [[ "${mode}" == "udp" ]] && extra=(-u -b 0)
    iperf3 -c "${IPERF_HOST}" -t "${WARMUP}" "${extra[@]}" > /dev/null
    sleep "${PAUSE}"
    for i in $(seq 1 "${REPS}"); do
      echo "-> iPerf3 ${mode} | Repetição ${i}/${REPS}"
      iperf3 -c "${IPERF_HOST}" -t "${DURATION}" "${extra[@]}" -J > "${OUT_DIR}/iperf3/${mode}_rep${i}.json"
      sleep "${PAUSE}"
    done
  done
else
  echo "=== [4/4] IPERF_HOST não definido — teste de rede ignorado ==="
fi

echo "=== Concluído! Resultados guardados em ${OUT_DIR} ==="