"""Experiment 2: Comparison of individual HP, LP, BS, and cascaded FIR/IIR filters."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from experiments.plotting_style import PALETTE, apply_style, save_figure
from src.config import DEFAULT_DURATION_SEC, DEFAULT_SEED, DEFAULT_START_SEC, FIGURES_DIR, TABLES_DIR
from src.data_loader import load_ecg_segment
from src.filters import FilterConfig, compute_cascade_frequency_response
from src.noise import NoiseConfig
from src.pipeline import run_ecg_pipeline
from src.rpeak_detector import DetectorConfig
from src.spectral import compute_band_energy


def run_exp2(
    record_id: str = "100",
    tables_dir: Path = TABLES_DIR,
    figures_dir: Path = FIGURES_DIR,
) -> pd.DataFrame:
    """Compare individual and combined FIR/IIR filters and generate Figs 03 and 10."""
    apply_style()
    tables_dir.mkdir(parents=True, exist_ok=True)
    seg = load_ecg_segment(record_id, start_sec=DEFAULT_START_SEC, duration_sec=DEFAULT_DURATION_SEC)
    noise_cfg = NoiseConfig(enable_bw=True, enable_pli=True, enable_hf=True, target_snr_db=10.0, seed=DEFAULT_SEED)
    d_cfg = DetectorConfig()

    filter_variants = [
        ("FIR HP Only", FilterConfig(family="fir", enable_hp=True, enable_lp=False, enable_bs=False)),
        ("FIR LP Only", FilterConfig(family="fir", enable_hp=False, enable_lp=True, enable_bs=False)),
        ("FIR BS Only", FilterConfig(family="fir", enable_hp=False, enable_lp=False, enable_bs=True)),
        ("FIR HP + LP", FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=False)),
        ("FIR HP + BS", FilterConfig(family="fir", enable_hp=True, enable_lp=False, enable_bs=True)),
        ("FIR HP + LP + BS", FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True)),
        ("IIR HP + LP", FilterConfig(family="iir", enable_hp=True, enable_lp=True, enable_bs=False)),
        ("IIR HP + LP + BS", FilterConfig(family="iir", enable_hp=True, enable_lp=True, enable_bs=True)),
        ("Causal FIR HP+LP+BS", FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True, causal=True)),
    ]

    rows = []
    for label, f_cfg in filter_variants:
        res = run_ecg_pipeline(seg, noise_cfg, f_cfg, d_cfg)
        e50_noisy = compute_band_energy(res.spec_noisy, 49.0, 51.0)
        e50_filt = compute_band_energy(res.spec_filtered, 49.0, 51.0)
        rows.append({
            "method": label,
            "family": f_cfg.family,
            "causal": f_cfg.causal,
            "input_snr_db": round(res.denoising_metrics.input_snr_db, 4),
            "output_snr_db": round(res.denoising_metrics.output_snr_db, 4),
            "snr_improvement_db": round(res.denoising_metrics.snr_improvement_db, 4),
            "rmse_filtered_mv": round(res.denoising_metrics.rmse_filtered, 6),
            "pli_50hz_energy": float(f"{e50_filt:.4e}"),
            "pli_50hz_suppression_db": round(10.0 * float(np.log10(max(e50_noisy, 1e-30) / max(e50_filt, 1e-30))), 2),
            "f1_score": round(res.det_metrics_filtered.f1, 4),
            "hr_abs_error_bpm": round(res.hr_cmp_filtered.hr_abs_error_bpm, 4),
            "filter_time_ms": round(res.filter_time_ms, 3),
        })

    df = pd.DataFrame(rows)
    df.to_csv(tables_dir / "exp2_filter_comparison.csv", index=False)
    (tables_dir / "exp2_filter_comparison.json").write_text(
        json.dumps(rows, indent=2), encoding="utf-8"
    )

    # Fig 03: Frequency Responses of HP, LP, BS, and Cascaded Filters (FIR vs IIR)
    resp_fir = compute_cascade_frequency_response(seg.fs, FilterConfig(family="fir"), worN=8192)
    resp_iir = compute_cascade_frequency_response(seg.fs, FilterConfig(family="iir"), worN=8192)

    fig3, axes3 = plt.subplots(2, 2, figsize=(12, 7.4))
    # Panel A: High-pass zoom (0-5 Hz)
    m_hp = resp_fir.freqs_hz <= 5.0
    axes3[0, 0].plot(resp_fir.freqs_hz[m_hp], resp_fir.hp_mag_db[m_hp], color=PALETTE["ref"], label="FIR HP (1441 taps / order 1440, Hamming)")
    axes3[0, 0].plot(resp_iir.freqs_hz[m_hp], resp_iir.hp_mag_db[m_hp], color=PALETTE["noisy"], linestyle="--", label="Butterworth IIR HP (2nd-ord sosfiltfilt, |H|^2)")
    axes3[0, 0].axvline(0.5, color=PALETTE["gray"], linestyle=":", label="fc = 0.5 Hz")
    axes3[0, 0].set_title("High-Pass Filter Response (0–5 Hz Zoom)", loc="left")
    axes3[0, 0].set_xlabel("Frequency (Hz)")
    axes3[0, 0].set_ylabel("Magnitude (dB)")
    axes3[0, 0].set_ylim(-60, 3)
    axes3[0, 0].legend(fontsize=8)

    # Panel B: Low-pass (0-120 Hz)
    m_lp = resp_fir.freqs_hz <= 120.0
    axes3[0, 1].plot(resp_fir.freqs_hz[m_lp], resp_fir.lp_mag_db[m_lp], color=PALETTE["filtered"], label="FIR LP (101 taps / order 100, fc=40 Hz)")
    axes3[0, 1].plot(resp_iir.freqs_hz[m_lp], resp_iir.lp_mag_db[m_lp], color=PALETTE["noisy"], linestyle="--", label="Butterworth IIR LP (3rd-ord sosfiltfilt, |H|^2)")
    axes3[0, 1].axvline(40.0, color=PALETTE["gray"], linestyle=":", label="fc = 40 Hz")
    axes3[0, 1].axvline(50.0, color=PALETTE["accent"], linestyle=":", label="50 Hz PLI")
    axes3[0, 1].set_title("Low-Pass Filter Response (0–120 Hz)", loc="left")
    axes3[0, 1].set_xlabel("Frequency (Hz)")
    axes3[0, 1].set_ylabel("Magnitude (dB)")
    axes3[0, 1].set_ylim(-85, 3)
    axes3[0, 1].legend(fontsize=8)

    # Panel C: Band-stop zoom (35-65 Hz)
    m_bs = (resp_fir.freqs_hz >= 35.0) & (resp_fir.freqs_hz <= 65.0)
    axes3[1, 0].plot(resp_fir.freqs_hz[m_bs], resp_fir.bs_mag_db[m_bs], color=PALETTE["purple"], label="FIR BS (301 taps / order 300, 47–53 Hz)")
    axes3[1, 0].plot(resp_iir.freqs_hz[m_bs], resp_iir.bs_mag_db[m_bs], color=PALETTE["noisy"], linestyle="--", label="Butterworth IIR BS (2nd-ord sosfiltfilt, 48–52 Hz)")
    axes3[1, 0].axvline(50.0, color=PALETTE["accent"], linestyle=":", label="50 Hz")
    axes3[1, 0].set_title("Band-Stop Filter Response (35–65 Hz Zoom)", loc="left")
    axes3[1, 0].set_xlabel("Frequency (Hz)")
    axes3[1, 0].set_ylabel("Magnitude (dB)")
    axes3[1, 0].set_ylim(-85, 3)
    axes3[1, 0].legend(fontsize=8)

    # Panel D: Overall Cascade (0-180 Hz)
    axes3[1, 1].plot(resp_fir.freqs_hz, resp_fir.cascade_mag_db, color=PALETTE["ref"], label="FIR Cascade (HP+LP+BS)")
    axes3[1, 1].plot(resp_iir.freqs_hz, resp_iir.cascade_mag_db, color=PALETTE["noisy"], linestyle="--", label="IIR Cascade (HP+LP+BS)")
    axes3[1, 1].set_title("Cascaded Filter Magnitude Response (0–180 Hz)", loc="left")
    axes3[1, 1].set_xlabel("Frequency (Hz)")
    axes3[1, 1].set_ylabel("Magnitude (dB)")
    axes3[1, 1].set_ylim(-95, 3)
    axes3[1, 1].legend(fontsize=8)

    fig3.suptitle("Classical Digital Filter Frequency Responses (fs = 360 Hz)", fontsize=13, fontweight="bold", y=0.995)
    fig3.tight_layout()
    save_figure(fig3, "fig03_filter_frequency_responses", figures_dir)

    # Fig 10: Comprehensive Filter Methods Comparison (SNR Improvement, RMSE, F1)
    # Exclude causal from SNR/RMSE alignment skew or show explicitly with annotation
    plot_df = df.copy()
    x_pos = np.arange(len(plot_df))
    fig10, axes10 = plt.subplots(1, 3, figsize=(14, 5.0))

    bar_colors = [
        PALETTE["accent"] if c else (PALETTE["noisy"] if f == "iir" else PALETTE["ref"])
        for f, c in zip(plot_df["family"], plot_df["causal"])
    ]

    axes10[0].barh(x_pos, plot_df["snr_improvement_db"], color=bar_colors, alpha=0.9)
    axes10[0].axvline(0.0, color=PALETTE["gray"], linewidth=0.9)
    axes10[0].set_yticks(x_pos)
    axes10[0].set_yticklabels(plot_df["method"], fontsize=8.5)
    axes10[0].invert_yaxis()
    axes10[0].set_xlabel("SNR Improvement (dB)")
    axes10[0].set_title("SNR Improvement", loc="left")

    axes10[1].barh(x_pos, plot_df["rmse_filtered_mv"], color=bar_colors, alpha=0.9)
    axes10[1].set_yticks(x_pos)
    axes10[1].set_yticklabels([])
    axes10[1].invert_yaxis()
    axes10[1].set_xlabel("RMSE vs. Reference (mV)")
    axes10[1].set_title("Waveform RMSE (Lower is Better)", loc="left")

    axes10[2].barh(x_pos, plot_df["f1_score"], color=bar_colors, alpha=0.9)
    axes10[2].set_yticks(x_pos)
    axes10[2].set_yticklabels([])
    axes10[2].invert_yaxis()
    axes10[2].set_xlim(0.0, 1.08)
    axes10[2].set_xlabel("R-Peak Detection F1-score")
    axes10[2].set_title("R-Peak Detection F1-score", loc="left")

    fig10.suptitle("Filter Stage & Family Comparison (Record 100, Mixed Noise 10 dB)", fontsize=13, fontweight="bold", y=1.01)
    fig10.tight_layout()
    save_figure(fig10, "fig10_filter_methods_comparison", figures_dir)
    return df


if __name__ == "__main__":
    df_out = run_exp2()
    print(df_out.to_string(index=False))
