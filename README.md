# VCD — TP2: Desempenho de Containers Docker (Local vs. Cloud)

Repositório do Segundo Projeto Laboratorial de **Virtualização e Centros de Dados** (Universidade da Beira Interior). Avalia o desempenho de containers Docker em ambiente local (**Docker Desktop / WSL2**) e na nuvem (**Microsoft Azure Container Instances**), comparando os resultados com as máquinas virtuais (**VirtualBox/NEM** e **QEMU/TCG**) do primeiro projeto.

**Autores:** Rodrigo Soares (E11926), André Nunes (M15382), Martim Silva (M16873)  
**Imagem Docker Hub:** [`notnene/vcd-tp2-bench:latest`](https://hub.docker.com/r/notnene/vcd-tp2-bench)

---

## Estrutura do Repositório

```text
vcd-tp2-docker/
├── Dockerfile                        # Imagem unificada Ubuntu 24.04 (sysbench, fio, iperf3)
├── docker-compose.yml                # Perfis locais (limitado vs. ilimitado) + servidor iPerf3
├── scripts/
│   └── run_benchmarks.sh             # Script automatizado de execução e recolha de metadados
├── results/
│   ├── docker_local_2cpu_2gb/        # Resultados locais com limites cgroups v2 (2 vCPU / 2 GiB)
│   ├── docker_local_unlimited/       # Resultados locais sem limites explícitos
│   └── docker_azure_aci_2cpu_2gb/    # Resultados remotos em Azure ACI (France Central)
└── analysis/
    ├── analyze_results.py            # Processamento estatístico (média, DP, CV, Δ vs. TP1) e gráficos
    ├── summary.csv                   # Tabela consolidada dos 5 ambientes
    └── figures/                      # Gráficos IEEE em escala logarítmica (300 DPI)
```

---

## Ambientes e Protocolo Experimental

Todos os testes utilizam a mesma imagem base (`ubuntu:24.04`) com **`sysbench 1.0.20`**, **`fio 3.36`** e **`iperf 3.16`**, garantindo paridade de *userland* com as VMs do TP1. Os ensaios locais correram no mesmo equipamento físico do TP1 (ASUS TUF Gaming A15, AMD Ryzen 7 7435HS, 16 GB RAM, SSD NVMe, Windows 11 Home / WSL2).

* **Protocolo:** 5 s de aquecimento (*warm-up*) + **5 repetições de 30 s** por cenário, com pausas de 3 s.
* **Cargas (9 cenários / 135 medições válidas):**
  * **CPU:** `sysbench cpu` (primos até `10000`, 1 e 2 *threads*).
  * **Memória:** `sysbench memory` (escrita sequencial, bloco 1 MiB, 1 *thread*).
  * **Armazenamento:** `fio` sobre ficheiro de 512 MiB (`libaio`, `iodepth=16`, `direct=1`) — leitura/escrita sequencial (1 MiB) e aleatória (4 KiB, `randseed=20261018`, `end_fsync=1` nas escritas).
  * **Rede:** `iperf3` TCP e UDP (`-u -b 0`), em rede *bridge* (local) e *loopback* no mesmo *Container Group* (Azure ACI).

---

## Resumo dos Resultados Principais

| Cenário | VirtualBox/NEM (TP1) | Docker Local (2vCPU/2GiB) | Docker Local (Unlimited) | Azure ACI (2vCPU/2GiB) |
| :--- | :---: | :---: | :---: | :---: |
| **CPU 1T** (ev/s) | 2 633,76 | **4 775,41** (+81,3%) | 4 765,89 (+81,0%) | 955,16 (-63,7%) |
| **CPU 2T** (ev/s) | 3 594,12 | **9 097,45** (+153,1%) | 9 128,59 (+154,0%) | 1 782,63 (-50,4%) |
| **Memória 1T** (MiB/s) | 16 271,35 | **32 445,96** (+99,4%) | 32 628,87 (+100,5%) | 16 126,36 (-0,9%) |
| **Leitura Seq.** (MiB/s) | 716,66 | **4 248,02** (+492,8%) | 4 359,45 (+508,3%) | 392,28 (-45,3%) |
| **Escrita Seq.** (MiB/s) | 641,19 | **1 462,33** (+128,1%) | 1 218,25 (+90,0%) | 88,23 (-86,2%) |
| **Leitura Aleat.** (IOPS) | 1 289,76 | **67 536,19** (+5136%) | 70 842,90 (+5393%) | 16 350,36 (+1168%) |
| **Escrita Aleat.** (IOPS) | 1 694,21 | **39 710,51** (+2244%) | 31 037,72 (+1732%) | 554,08 (-67,3%) |
| **Rede TCP** (Gbps) | N/A | 24,81 (*bridge*) | 25,06 (*bridge*) | 47,97 (*loopback*) |
| **Rede UDP** (Gbps / Perda) | N/A | 0,52 (0,01%) | 0,44 (0,00%) | 20,60 (67,69%) |

---

## Como Reproduzir

### 1. Benchmarks Locais (Docker Compose)
```bash
git clone https://github.com/Andre-Nunes/vcd-tp2-docker.git
cd vcd-tp2-docker

# Perfil com paridade de recursos (2 vCPUs / 2048 MiB)
docker compose up --abort-on-container-exit --exit-code-from bench-limited bench-limited
docker compose down -v

# Perfil sem limites explícitos
docker compose up --abort-on-container-exit --exit-code-from bench-unlimited bench-unlimited
docker compose down -v
```

### 2. Benchmarks na Cloud (Azure Container Instances)
A execução remota utilizou um *Container Group* Linux em `francecentral` com `notnene/vcd-tp2-bench:latest` (`bench`: 2 vCPUs / 2 GiB + `iperf-server`: 1 vCPU / 0,5 GiB), volume efémero `emptyDir` em `/data` e *Azure File Share* (`Standard_LRS`) em `/results`. Por motivos de segurança, o manifesto com credenciais (`aci-bench.yaml`) não é versionado neste repositório.

### 3. Análise Estatística e Gráficos
```bash
pip install numpy pandas matplotlib
python3 analysis/analyze_results.py
```
Os resultados agregados são gravados em `analysis/summary.csv` e as figuras em `analysis/figures/`.