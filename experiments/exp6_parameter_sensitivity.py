"""Experiment 6: Filter cutoff, filter order, and detection threshold sensitivity (Dev set only)."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from experiments.plotting_style import PALETTE, apply_style, save_figure
from src.config import DEFAULT_DURATION_SEC, DEFAULT_SEED, DEFAULT_START_SEC, DEV_RECORDS, FIGURES_DIR, TABLES_DIR
from src.data_loader import load_ecg_segment
from src.filters import FilterConfig
from src.noise import NoiseConfig
from src.pipeline import run_ecg_pipeline
from src.rpeak_detector import DetectorConfig


def run_exp6(
    tables_dir: Path = TABLES_DIR,
    figures_dir: Path = FIGURES_DIR,
) -> pd.DataFrame:
    """Inspect parameter trade-offs on the development split (100, 101, 105) and save Fig 11."""
    apply_style()
    tables_dir.mkdir(parents=True, exist_ok=True)
    dev_segs = [load_ecg_segment(r, start_sec=DEFAULT_START_SEC, duration_sec=DEFAULT_DURATION_SEC) for r in DEV_RECORDS]
    noise_cfg = NoiseConfig(enable_bw=True, enable_pli=True, enable_hf=True, target_snr_db=5.0, seed=DEFAULT_SEED)

    rows = []

    # Sweep 1: Low-pass cutoff frequency
    for lp_fc in [20.0, 30.0, 40.0, 60.0, 80.0]:
        f_cfg = FilterConfig(family="fir", lp_cutoff_hz=lp_fc)
        d_cfg = DetectorConfig()
        vals = [run_ecg_pipeline(seg, noise_cfg, f_cfg, d_cfg) for seg in dev_segs]
        rows.append({
            "study": "LP_Cutoff_Hz",
            "param_value": lp_fc,
            "mean_snr_imp_db": round(float(np.mean([v.denoising_metrics.snr_improvement_db for v in vals])), 3),
            "mean_rmse_mv": round(float(np.mean([v.denoising_metrics.rmse_filtered for v in vals])), 5),
            "mean_f1": round(float(np.mean([v.det_metrics_filtered.f1 for v in vals])), 4),
            "mean_hr_err_bpm": round(float(np.mean([v.hr_cmp_filtered.hr_abs_error_bpm for v in vals])), 3),
        })

    # Sweep 2: FIR Low-pass filter length (numtaps M; filter order N = M - 1)
    for lp_taps in [21, 51, 101, 201, 401]:
        f_cfg = FilterConfig(family="fir", lp_taps=lp_taps)
        d_cfg = DetectorConfig()
        vals = [run_ecg_pipeline(seg, noise_cfg, f_cfg, d_cfg) for seg in dev_segs]
        rows.append({
            "study": "FIR_LP_Taps",
            "param_value": float(lp_taps),
            "mean_snr_imp_db": round(float(np.mean([v.denoising_metrics.snr_improvement_db for v in vals])), 3),
            "mean_rmse_mv": round(float(np.mean([v.denoising_metrics.rmse_filtered for v in vals])), 5),
            "mean_f1": round(float(np.mean([v.det_metrics_filtered.f1 for v in vals])), 4),
            "mean_hr_err_bpm": round(float(np.mean([v.hr_cmp_filtered.hr_abs_error_bpm for v in vals])), 3),
        })

    # Sweep 3: R-peak threshold factor
    for thr in [0.25, 0.35, 0.45, 0.55, 0.65, 0.75]:
        f_cfg = FilterConfig(family="fir")
        d_cfg = DetectorConfig(threshold_factor=thr)
        vals = [run_ecg_pipeline(seg, noise_cfg, f_cfg, d_cfg) for seg in dev_segs]
        rows.append({
            "study": "RPeak_Threshold",
            "param_value": thr,
            "mean_snr_imp_db": round(float(np.mean([v.denoising_metrics.snr_improvement_db for v in vals])), 3),
            "mean_rmse_mv": round(float(np.mean([v.denoising_metrics.rmse_filtered for v in vals])), 5),
            "mean_f1": round(float(np.mean([v.det_metrics_filtered.f1 for v in vals])), 4),
            "mean_hr_err_bpm": round(float(np.mean([v.hr_cmp_filtered.hr_abs_error_bpm for v in vals])), 3),
        })

    # Sweep 4: Maximum FWHM peak-width constraint (ms) on Dev split
    for max_w in [50.0, 60.0, 80.0, 100.0, 120.0, 150.0]:
        f_cfg = FilterConfig(family="fir")
        d_cfg = DetectorConfig(max_peak_width_ms=max_w)
        vals = [run_ecg_pipeline(seg, noise_cfg, f_cfg, d_cfg) for seg in dev_segs]
        rows.append({
            "study": "Max_Peak_Width_ms",
            "param_value": max_w,
            "mean_snr_imp_db": round(float(np.mean([v.denoising_metrics.snr_improvement_db for v in vals])), 3),
            "mean_rmse_mv": round(float(np.mean([v.denoising_metrics.rmse_filtered for v in vals])), 5),
            "mean_f1": round(float(np.mean([v.det_metrics_filtered.f1 for v in vals])), 4),
            "mean_hr_err_bpm": round(float(np.mean([v.hr_cmp_filtered.hr_abs_error_bpm for v in vals])), 3),
        })

    df = pd.DataFrame(rows)
    df.to_csv(tables_dir / "exp6_parameter_sensitivity.csv", index=False)
    (tables_dir / "exp6_parameter_sensitivity.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")

    # Fig 11: Four-panel parameter sensitivity summary (2x2)
    fig, axes_grid = plt.subplots(2, 2, figsize=(12.0, 7.6))
    axes = axes_grid.ravel()

    s1 = df[df["study"] == "LP_Cutoff_Hz"]
    ax1_r = axes[0].twinx()
    l1 = axes[0].plot(s1["param_value"], s1["mean_snr_imp_db"], marker="o", color=PALETTE["ref"], label="SNR Imp (dB)")
    l2 = ax1_r.plot(s1["param_value"], s1["mean_rmse_mv"], marker="s", linestyle="--", color=PALETTE["noisy"], label="RMSE (mV)")
    axes[0].axvline(40.0, color=PALETTE["gray"], linestyle=":", label="Default (40 Hz)")
    axes[0].set_title("Low-Pass Cutoff vs. Denoising", loc="left")
    axes[0].set_xlabel("LP Cutoff Frequency (Hz)")
    axes[0].set_ylabel("SNR Improvement (dB)")
    ax1_r.set_ylabel("RMSE (mV)")
    ax1_r.spines["top"].set_visible(False)
    lines = l1 + l2
    axes[0].legend(lines, [l.get_label() for l in lines], loc="upper right", fontsize=8)

    s2 = df[df["study"] == "FIR_LP_Taps"]
    axes[1].plot(s2["param_value"], s2["mean_snr_imp_db"], marker="o", color=PALETTE["filtered"], label="SNR Imp (dB)")
    axes[1].axvline(101, color=PALETTE["gray"], linestyle=":", label="Default (101 taps / order 100)")
    axes[1].set_title("FIR LP Length (Taps M, Order M-1) vs. SNR Gain", loc="left")
    axes[1].set_xlabel("FIR Tap Count M (Order N = M - 1)")
    axes[1].set_ylabel("SNR Improvement (dB)")
    axes[1].legend(loc="lower right", fontsize=8)

    s3 = df[df["study"] == "RPeak_Threshold"]
    axes[2].plot(s3["param_value"], s3["mean_f1"], marker="o", color=PALETTE["purple"], label="Mean F1-Score")
    axes[2].axvline(0.45, color=PALETTE["gray"], linestyle=":", label="Default (0.45)")
    axes[2].set_title("R-Peak Threshold Sensitivity", loc="left")
    axes[2].set_xlabel("Threshold Factor")
    axes[2].set_ylabel("F1-Score")
    axes[2].set_ylim(0.5, 1.03)
    axes[2].legend(loc="lower left", fontsize=8)

    s4 = df[df["study"] == "Max_Peak_Width_ms"]
    axes[3].plot(s4["param_value"], s4["mean_f1"], marker="o", color=PALETTE["ref"], label="Dev Mean F1-Score")
    axes[3].axvline(100.0, color=PALETTE["gray"], linestyle=":", label="Selected Guard (100 ms)")
    axes[3].set_title("Peak Width Guard Sensitivity (Dev FWHM <= 46 ms)", loc="left")
    axes[3].set_xlabel("Max Allowed FWHM Peak Width (ms)")
    axes[3].set_ylabel("F1-Score")
    axes[3].set_ylim(0.5, 1.03)
    axes[3].legend(loc="lower left", fontsize=8)

    fig.suptitle("Filter & Detector Parameter Sensitivity (Dev Records: 100, 101, 105; Mixed 5 dB)", fontsize=12.5, fontweight="bold", y=0.995)
    fig.tight_layout()
    save_figure(fig, "fig11_parameter_sensitivity", figures_dir)
    return df


if __name__ == "__main__":
    df_out = run_exp6()
    print(df_out.to_string(index=False))
