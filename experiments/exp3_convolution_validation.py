"""Experiment 3: Time-domain direct convolution vs. zero-padded FFT convolution."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from experiments.plotting_style import PALETTE, apply_style, save_figure
from src.config import DEFAULT_START_SEC, FIGURES_DIR, TABLES_DIR
from src.convolution import compare_time_freq_convolution, convolve_time_domain
from src.data_loader import load_ecg_segment
from src.filters import design_fir_bandstop, design_fir_lowpass
from src.noise import NoiseConfig, add_noise


def run_exp3(
    record_id: str = "100",
    tables_dir: Path = TABLES_DIR,
    figures_dir: Path = FIGURES_DIR,
) -> pd.DataFrame:
    """Validate dual-domain convolution accuracy and benchmark runtime (Fig 05)."""
    apply_style()
    tables_dir.mkdir(parents=True, exist_ok=True)
    seg_full = load_ecg_segment(record_id, start_sec=DEFAULT_START_SEC, duration_sec=180.0)
    noisy_full = add_noise(
        seg_full.reference_ecg,
        seg_full.fs,
        NoiseConfig(enable_bw=True, enable_pli=True, enable_hf=True, target_snr_db=10.0, seed=42),
    ).noisy_ecg

    h_lp = design_fir_lowpass(seg_full.fs, cutoff_hz=40.0, numtaps=101)
    h_bs = design_fir_bandstop(seg_full.fs, center_hz=50.0, half_bw_hz=3.0, numtaps=301)

    # Core numerical validation on 60 s segment
    n_60 = int(round(60.0 * seg_full.fs))
    x_60 = noisy_full[:n_60]
    cmp_lp = compare_time_freq_convolution(x_60, h_lp, mode="same", n_repeats=5)
    cmp_bs = compare_time_freq_convolution(x_60, h_bs, mode="same", n_repeats=5)
    y_causal = convolve_time_domain(x_60, h_lp, mode="causal")

    # Benchmark across signal durations (3s to 180s) for 101-tap and 301-tap filters
    rows = []
    for dur_s in [3, 10, 30, 60, 120, 180]:
        n_samp = int(round(dur_s * seg_full.fs))
        x_sub = noisy_full[:n_samp]
        for filt_name, h_kern in [("FIR_LP_101taps", h_lp), ("FIR_BS_301taps", h_bs)]:
            c = compare_time_freq_convolution(x_sub, h_kern, mode="same", n_repeats=5)
            rows.append({
                "filter": filt_name,
                "num_taps": len(h_kern),
                "duration_s": dur_s,
                "n_samples": n_samp,
                "nfft": c.nfft,
                "delay_samples": c.delay_samples,
                "max_abs_error": c.max_abs_error,
                "mse": c.mse,
                "time_domain_ms": round(c.time_domain_ms, 4),
                "freq_domain_ms": round(c.freq_domain_ms, 4),
                "speedup_x": round(c.speedup, 2),
            })

    df = pd.DataFrame(rows)
    df.to_csv(tables_dir / "exp3_convolution_validation.csv", index=False)
    (tables_dir / "exp3_convolution_validation.json").write_text(
        json.dumps({
            "core_60s_lp": {
                "max_abs_error": cmp_lp.max_abs_error,
                "mse": cmp_lp.mse,
                "time_domain_ms": cmp_lp.time_domain_ms,
                "freq_domain_ms": cmp_lp.freq_domain_ms,
                "delay_samples": cmp_lp.delay_samples,
            },
            "core_60s_bs": {
                "max_abs_error": cmp_bs.max_abs_error,
                "mse": cmp_bs.mse,
                "time_domain_ms": cmp_bs.time_domain_ms,
                "freq_domain_ms": cmp_bs.freq_domain_ms,
                "delay_samples": cmp_bs.delay_samples,
            },
            "benchmarks": rows,
        }, indent=2),
        encoding="utf-8",
    )

    # Fig 05: Time vs Frequency Convolution Outputs, Error Curve, and Runtime Scaling
    t_60 = seg_full.time_s[:n_60]
    m_zoom = (t_60 >= 2.0) & (t_60 <= 5.0)
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.2))

    axes[0, 0].plot(t_60[m_zoom], cmp_lp.y_time[m_zoom], color=PALETTE["ref"], linewidth=2.0, label="Time-Domain Direct Conv")
    axes[0, 0].plot(t_60[m_zoom], cmp_lp.y_freq[m_zoom], color=PALETTE["filtered"], linestyle="--", linewidth=1.4, label="FFT Frequency-Domain Conv")
    axes[0, 0].plot(t_60[m_zoom], y_causal[m_zoom], color=PALETTE["noisy"], alpha=0.65, linewidth=1.0, label=f"Causal (Unaligned, +{cmp_lp.delay_samples} samp delay)")
    axes[0, 0].set_title("FIR LP (101 taps) Output Comparison (2–5 s)", loc="left")
    axes[0, 0].set_xlabel("Time (s)")
    axes[0, 0].set_ylabel("Amplitude (mV)")
    axes[0, 0].legend(fontsize=8)

    axes[0, 1].plot(t_60, np.abs(cmp_lp.error), color=PALETTE["accent"], linewidth=0.9)
    axes[0, 1].set_title(
        f"Absolute Difference |y_time - y_freq| (Max = {cmp_lp.max_abs_error:.2e})",
        loc="left",
    )
    axes[0, 1].set_xlabel("Time (s)")
    axes[0, 1].set_ylabel("Absolute Error (mV)")
    axes[0, 1].ticklabel_format(axis="y", style="sci", scilimits=(-2, 2))

    for filt_name, marker, col in [("FIR_LP_101taps", "o", PALETTE["ref"]), ("FIR_BS_301taps", "s", PALETTE["purple"])]:
        sub = df[df["filter"] == filt_name]
        axes[1, 0].plot(sub["n_samples"], sub["time_domain_ms"], marker=marker, color=col, label=f"Time Conv ({filt_name})")
        axes[1, 0].plot(sub["n_samples"], sub["freq_domain_ms"], marker=marker, linestyle="--", color=col, alpha=0.75, label=f"FFT Conv ({filt_name})")
    axes[1, 0].set_title("Execution Time vs. Signal Length", loc="left")
    axes[1, 0].set_xlabel("Signal Length (samples)")
    axes[1, 0].set_ylabel("Runtime (ms)")
    axes[1, 0].legend(fontsize=8)

    sub_lp = df[df["filter"] == "FIR_LP_101taps"]
    sub_bs = df[df["filter"] == "FIR_BS_301taps"]
    axes[1, 1].plot(sub_lp["n_samples"], sub_lp["speedup_x"], marker="o", color=PALETTE["filtered"], label="101-tap FIR LP Speedup")
    axes[1, 1].plot(sub_bs["n_samples"], sub_bs["speedup_x"], marker="s", color=PALETTE["noisy"], label="301-tap FIR BS Speedup")
    axes[1, 1].axhline(1.0, color=PALETTE["gray"], linestyle=":", label="Parity (1.0x)")
    axes[1, 1].set_title("FFT vs. Time-Domain Speedup Factor", loc="left")
    axes[1, 1].set_xlabel("Signal Length (samples)")
    axes[1, 1].set_ylabel("Speedup (Time / FFT)")
    axes[1, 1].legend(fontsize=8)

    fig.suptitle("Dual-Domain Convolution Verification & Runtime Benchmark (Record 100)", fontsize=13, fontweight="bold", y=0.995)
    fig.tight_layout()
    save_figure(fig, "fig05_time_vs_freq_convolution", figures_dir)
    return df


if __name__ == "__main__":
    df_out = run_exp3()
    print(df_out.to_string(index=False))
