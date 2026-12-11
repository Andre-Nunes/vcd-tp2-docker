import json
import re
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter

RESULTS_DIR = Path("results")
OUT_DIR = Path("analysis")
FIG_DIR = OUT_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

ENVS = {
    "docker_local_2cpu_2gb": "Docker Local (2vCPU/2GiB)",
    "docker_local_unlimited": "Docker Local (Unlimited)",
    "docker_azure_aci_2cpu_2gb": "Azure ACI (2vCPU/2GiB)",
}

# Referência do Projeto 1 (média, desvio-padrão amostral)
PROJ1_BASELINES = {
    "VirtualBox / NEM": {
        "cpu_1t": (2633.76, 151.42),
        "cpu_2t": (3594.12, 135.25),
        "memory_1t": (16271.35, 1040.68),
        "seq_read": (716.66, 62.40),
        "seq_write": (641.19, 75.04),
        "rand_read": (1289.76, 43.74),
        "rand_write": (1694.21, 150.91),
        "seq_read_lat": (22.437, 1.912),
        "seq_write_lat": (25.188, 2.739),
        "rand_read_lat": (12.407, 0.416),
        "rand_write_lat": (9.490, 0.908),
    },
    "QEMU / TCG": {
        "cpu_1t": (327.14, 5.51),
        "cpu_2t": (543.54, 9.28),
        "memory_1t": (2913.23, 66.67),
        "seq_read": (473.52, 51.17),
        "seq_write": (423.32, 104.23),
        "rand_read": (1737.58, 104.50),
        "rand_write": (1509.38, 50.59),
        "seq_read_lat": (33.959, 3.688),
        "seq_write_lat": (38.824, 7.547),
        "rand_read_lat": (9.127, 0.556),
        "rand_write_lat": (10.451, 0.362),
    },
}


def stats(values):
    arr = np.array(values, dtype=float)
    mean = float(np.mean(arr))
    std = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
    cv = (100.0 * std / mean) if mean != 0 else 0.0
    return mean, std, cv


def parse_sysbench(env_dir: Path):
    out = {}
    for metric, pattern in [
        ("cpu_1t", r"events per second:\s+([\d.]+)"),
        ("cpu_2t", r"events per second:\s+([\d.]+)"),
        ("memory_1t", r"\(([\d.]+)\s+MiB/sec\)"),
    ]:
        vals = []
        for f in sorted((env_dir / "sysbench").glob(f"{metric}_rep*.txt")):
            m = re.search(pattern, f.read_text(encoding="utf-8", errors="ignore"))
            if m:
                vals.append(float(m.group(1)))
        out[metric] = stats(vals)
    return out


def parse_fio(env_dir: Path):
    out = {}
    specs = [
        ("seq_read", "read", "bw"),
        ("seq_write", "write", "bw"),
        ("rand_read", "read", "iops"),
        ("rand_write", "write", "iops"),
    ]
    for name, op, kind in specs:
        tput, lats = [], []
        for f in sorted((env_dir / "fio").glob(f"{name}_rep*.json")):
            job = json.loads(f.read_text(encoding="utf-8"))["jobs"][0][op]
            val = job["bw_bytes"] / (1024**2) if kind == "bw" else job["iops"]
            tput.append(float(val))
            lats.append(float(job["lat_ns"]["mean"]) / 1e6)  # ns -> ms
        out[name] = stats(tput)
        out[f"{name}_lat"] = stats(lats)
    return out


def parse_iperf3(env_dir: Path):
    out = {}
    for mode in ("tcp", "udp"):
        gbps, jitter, loss = [], [], []
        for f in sorted((env_dir / "iperf3").glob(f"{mode}_rep*.json")):
            end = json.loads(f.read_text(encoding="utf-8"))["end"]
            block = end.get("sum_received") or end.get("sum")
            gbps.append(float(block["bits_per_second"]) / 1e9)
            if mode == "udp":
                jitter.append(float(block.get("jitter_ms", 0.0)))
                loss.append(float(block.get("lost_percent", 0.0)))
        out[f"net_{mode}_gbps"] = stats(gbps)
        if mode == "udp":
            out["net_udp_jitter_ms"] = stats(jitter)
            out["net_udp_loss_pct"] = stats(loss)
    return out


def main():
    rows = []
    vb = PROJ1_BASELINES["VirtualBox / NEM"]

    # Adicionar baselines do Projeto 1
    for env_label, metrics in PROJ1_BASELINES.items():
        for metric, (mean, std) in metrics.items():
            delta_vb = 100.0 * (mean / vb[metric][0] - 1.0) if metric in vb else np.nan
            rows.append({
                "Ambiente": env_label, "Métrica": metric,
                "Média": mean, "DP": std,
                "CV (%)": 100.0 * std / mean if mean else 0.0,
                "Delta_vs_VBox (%)": delta_vb,
            })

    # Processar ambientes Docker do Projeto 2
    for folder, label in ENVS.items():
        env_dir = RESULTS_DIR / folder
        if not env_dir.exists():
            print(f"[AVISO] Pasta não encontrada: {env_dir}")
            continue
        parsed = {}
        parsed.update(parse_sysbench(env_dir))
        parsed.update(parse_fio(env_dir))
        parsed.update(parse_iperf3(env_dir))

        for metric, (mean, std, cv) in parsed.items():
            delta_vb = 100.0 * (mean / vb[metric][0] - 1.0) if metric in vb else np.nan
            rows.append({
                "Ambiente": label, "Métrica": metric,
                "Média": mean, "DP": std, "CV (%)": cv,
                "Delta_vs_VBox (%)": delta_vb,
            })

    df = pd.DataFrame(rows)
    df.to_csv(OUT_DIR / "summary.csv", index=False)
    print(df.to_string(index=False, float_format=lambda x: f"{x:,.2f}"))

    # --- Gráficos IEEE (Escala Logarítmica) ---
  

    order_all = [
        "VirtualBox / NEM",
        "QEMU / TCG",
        "Docker Local (2vCPU/2GiB)",
        "Docker Local (Unlimited)",
        "Azure ACI (2vCPU/2GiB)",
    ]
    colors = ["#2b5c8f", "#c97425", "#2e8b57", "#66bb6a", "#7b5ea7"]

    def fmt_val(v):
        if v >= 10000:
            return f"{v/1000:.1f}k"
        if v >= 1000:
            return f"{v:.0f}"
        if v >= 10:
            return f"{v:.1f}"
        return f"{v:.2f}"

    def grouped_bar_log(ax, metrics, labels, ylabel, title, envs=order_all, cols=colors):
        x = np.arange(len(metrics))
        w = 0.80 / len(envs)
        all_vals, all_tops = [], []

        for i, env in enumerate(envs):
            sub = df[df["Ambiente"] == env].set_index("Métrica")
            means = np.array([sub.loc[m, "Média"] if m in sub.index else 0.0 for m in metrics])
            stds = np.array([sub.loc[m, "DP"] if m in sub.index else 0.0 for m in metrics])
            # Evita erro de barra inferior <= 0 em escala logarítmica
            yerr_low = np.minimum(stds, means * 0.95)
            pos = x + (i - (len(envs) - 1) / 2) * w

            bars = ax.bar(pos, means, w, yerr=[yerr_low, stds],
                          capsize=2.5, label=env, color=cols[i], edgecolor="white", linewidth=0.5)

            for bar, m, s in zip(bars, means, stds):
                if m > 0:
                    all_vals.append(m)
                    top = m + s
                    all_tops.append(top)
                    ax.text(bar.get_x() + bar.get_width() / 2, top * 1.12,
                            fmt_val(m), ha="center", va="bottom", fontsize=7, rotation=45)

        ax.set_yscale("log")
        ax.set_ylim(min(all_vals) * 0.4, max(all_tops) * 3.2)
        ax.yaxis.set_major_formatter(ScalarFormatter())
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.set_ylabel(f"{ylabel} (escala log)")
        ax.set_title(title, fontsize=10)
        ax.grid(axis="y", which="major", linestyle="--", alpha=0.45)
        ax.grid(axis="y", which="minor", linestyle=":", alpha=0.2)
        ax.spines[["top", "right"]].set_visible(False)

    # Fig 1: CPU e Memória
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.3))
    grouped_bar_log(ax1, ["cpu_1t", "cpu_2t"], ["1 thread", "2 threads"], "eventos/s", "(a) CPU (números primos)")
    grouped_bar_log(ax2, ["memory_1t"], ["Escrita seq. 1 MiB"], "MiB/s", "(b) Memória (1 thread)")
    handles, lbls = ax1.get_legend_handles_labels()
    fig.legend(handles, lbls, loc="upper center", ncol=3, frameon=False, fontsize=8.5)
    plt.tight_layout(rect=[0, 0, 1, 0.88])
    fig.savefig(FIG_DIR / "fig_cpu_mem.png", dpi=300)

    # Fig 2: Armazenamento (Seq e Aleatório)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.3))
    grouped_bar_log(ax1, ["seq_read", "seq_write"], ["Leitura", "Escrita"], "MiB/s", "(a) Sequencial (1 MiB)")
    grouped_bar_log(ax2, ["rand_read", "rand_write"], ["Leitura", "Escrita"], "IOPS", "(b) Aleatório (4 KiB)")
    handles, lbls = ax1.get_legend_handles_labels()
    fig.legend(handles, lbls, loc="upper center", ncol=3, frameon=False, fontsize=8.5)
    plt.tight_layout(rect=[0, 0, 1, 0.88])
    fig.savefig(FIG_DIR / "fig_io.png", dpi=300)

    # Fig 3: Rede iPerf3 (apenas ambientes Docker)
    docker_envs = list(ENVS.values())
    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    grouped_bar_log(ax, ["net_tcp_gbps", "net_udp_gbps"], ["TCP", "UDP"], "Gbps",
                    "Débito de Rede (iPerf3)", envs=docker_envs, cols=colors[2:])
    ax.legend(frameon=False, fontsize=8.5)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig_net.png", dpi=300)

    print(f"\nFicheiros gerados em: {OUT_DIR}/summary.csv e {FIG_DIR}/")

if __name__ == "__main__":
    main()