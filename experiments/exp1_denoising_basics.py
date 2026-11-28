"""Experiment 1: Baseline denoising effects across three individual and mixed noise types."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from experiments.plotting_style import PALETTE, apply_style, save_figure
from src.config import (
    DEFAULT_DURATION_SEC,
    DEFAULT_SEED,
    DEFAULT_START_SEC,
    FIGURES_DIR,
    PROCESSED_DATA_DIR,
    TABLES_DIR,
)
from src.data_loader import load_ecg_segment
from src.filters import FilterConfig
from src.noise import NoiseConfig, save_noise_bundle
from src.pipeline import run_ecg_pipeline
from src.rpeak_detector import DetectorConfig
from src.spectral import compute_band_energy, compute_fft_spectrum


def run_exp1(
    record_id: str = "100",
    tables_dir: Path = TABLES_DIR,
    figures_dir: Path = FIGURES_DIR,
) -> pd.DataFrame:
    """Run Experiment 1 on Record 100 and generate Figs 01, 02, and 04."""
    apply_style()
    tables_dir.mkdir(parents=True, exist_ok=True)
    seg = load_ecg_segment(record_id, start_sec=DEFAULT_START_SEC, duration_sec=DEFAULT_DURATION_SEC)
    f_cfg = FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True)
    d_cfg = DetectorConfig()

    scenarios = {
        "Baseline Wander (0.25 Hz)": NoiseConfig(
            enable_bw=True, enable_pli=False, enable_hf=False, target_snr_db=10.0, seed=DEFAULT_SEED
        ),
        "Power-line Interference (50 Hz)": NoiseConfig(
            enable_bw=False, enable_pli=True, enable_hf=False, target_snr_db=10.0, seed=DEFAULT_SEED
        ),
        "High-frequency Noise (60-150 Hz)": NoiseConfig(
            enable_bw=False, enable_pli=False, enable_hf=True, target_snr_db=10.0, seed=DEFAULT_SEED
        ),
        "Mixed Noise (BW+PLI+HF, 10 dB)": NoiseConfig(
            enable_bw=True, enable_pli=True, enable_hf=True, target_snr_db=10.0, seed=DEFAULT_SEED
        ),
    }

    rows = []
    results = {}
    for label, n_cfg in scenarios.items():
        res = run_ecg_pipeline(seg, n_cfg, f_cfg, d_cfg)
        results[label] = res
        e_bw_n = compute_band_energy(res.spec_noisy, 0.05, 0.5)
        e_bw_f = compute_band_energy(res.spec_filtered, 0.05, 0.5)
        e_pli_n = compute_band_energy(res.spec_noisy, 49.0, 51.0)
        e_pli_f = compute_band_energy(res.spec_filtered, 49.0, 51.0)
        e_hf_n = compute_band_energy(res.spec_noisy, 60.0, 150.0)
        e_hf_f = compute_band_energy(res.spec_filtered, 60.0, 150.0)
        rows.append({
            "scenario": label,
            "record_id": record_id,
            "input_snr_db": round(res.denoising_metrics.input_snr_db, 4),
            "output_snr_db": round(res.denoising_metrics.output_snr_db, 4),
            "snr_improvement_db": round(res.denoising_metrics.snr_improvement_db, 4),
            "rmse_noisy_mv": round(res.denoising_metrics.rmse_noisy, 6),
            "rmse_filtered_mv": round(res.denoising_metrics.rmse_filtered, 6),
            "bw_band_energy_noisy": float(f"{e_bw_n:.4e}"),
            "bw_band_energy_filtered": float(f"{e_bw_f:.4e}"),
            "bw_suppression_db": round(10.0 * float(np.log10(max(e_bw_n, 1e-30) / max(e_bw_f, 1e-30))), 2),
            "pli_band_energy_noisy": float(f"{e_pli_n:.4e}"),
            "pli_band_energy_filtered": float(f"{e_pli_f:.4e}"),
            "pli_suppression_db": round(10.0 * float(np.log10(max(e_pli_n, 1e-30) / max(e_pli_f, 1e-30))), 2),
            "hf_band_energy_noisy": float(f"{e_hf_n:.4e}"),
            "hf_band_energy_filtered": float(f"{e_hf_f:.4e}"),
            "hf_suppression_db": round(10.0 * float(np.log10(max(e_hf_n, 1e-30) / max(e_hf_f, 1e-30))), 2),
            "f1_noisy": round(res.det_metrics_noisy.f1, 4),
            "f1_filtered": round(res.det_metrics_filtered.f1, 4),
            "hr_err_filtered_bpm": round(res.hr_cmp_filtered.hr_abs_error_bpm, 4),
        })

    mixed_res = results["Mixed Noise (BW+PLI+HF, 10 dB)"]
    save_noise_bundle(
        PROCESSED_DATA_DIR / f"record_{record_id}_mixed_10db_seed{DEFAULT_SEED}.npz",
        mixed_res.noise_result,
        seg.fs,
    )

    df = pd.DataFrame(rows)
    df.to_csv(tables_dir / "exp1_denoising_basics.csv", index=False)
    (tables_dir / "exp1_denoising_basics.json").write_text(
        json.dumps(rows, indent=2), encoding="utf-8"
    )

    # Fig 01: Original Reference, Noisy, and Filtered ECG Waveforms (0-10 s + zoomed 2-5 s)
    t = seg.time_s
    mask_10 = t <= 10.0
    mask_zoom = (t >= 2.0) & (t <= 5.0)
    fig = plt.figure(figsize=(12, 7.8))
    gs = fig.add_gridspec(3, 2, width_ratios=[2.2, 1.0], hspace=0.38, wspace=0.22)

    panels = [
        ("Original Reference ECG (MIT-BIH Rec. 100, MLII)", seg.reference_ecg, PALETTE["ref"]),
        ("Noisy ECG (Mixed BW + 50 Hz PLI + HF, Input SNR = 10.0 dB)", mixed_res.noise_result.noisy_ecg, PALETTE["noisy"]),
        (
            f"Filtered ECG (FIR HP+LP+BS, Output SNR = {mixed_res.denoising_metrics.output_snr_db:.2f} dB)",
            mixed_res.filtered_ecg,
            PALETTE["filtered"],
        ),
    ]
    y_min = min(np.min(mixed_res.noise_result.noisy_ecg[mask_10]), -0.8) - 0.1
    y_max = max(np.max(mixed_res.noise_result.noisy_ecg[mask_10]), 1.2) + 0.1

    for idx, (title, sig, color) in enumerate(panels):
        ax_l = fig.add_subplot(gs[idx, 0])
        ax_l.plot(t[mask_10], sig[mask_10], color=color, linewidth=1.1)
        ax_l.axvspan(2.0, 5.0, color=PALETTE["light_gray"], alpha=0.25)
        ax_l.set_title(title, loc="left")
        ax_l.set_ylabel("Amplitude (mV)")
        ax_l.set_ylim(y_min, y_max)
        if idx == 2:
            ax_l.set_xlabel("Time (s)")

        ax_r = fig.add_subplot(gs[idx, 1])
        ax_r.plot(t[mask_zoom], sig[mask_zoom], color=color, linewidth=1.3)
        if idx == 2:
            ax_r.plot(t[mask_zoom], seg.reference_ecg[mask_zoom], color=PALETTE["ref"], alpha=0.45, linestyle="--", linewidth=1.0, label="Reference")
            ax_r.legend(loc="upper right", fontsize=8)
        ax_r.set_title("Zoomed View (2–5 s)" if idx == 0 else "", loc="left")
        ax_r.set_ylim(y_min, y_max)
        if idx == 2:
            ax_r.set_xlabel("Time (s)")

    fig.suptitle("ECG Waveform Comparison: Original Reference vs. Mixed Noise vs. FIR Cascade", fontsize=13, fontweight="bold", y=0.99)
    save_figure(fig, "fig01_ecg_waveform_comparison", figures_dir)

    # Fig 02: Three Individual Noise Types (Time Domain & FFT Spectrum)
    noise_items = [
        ("Baseline Wander (0.25 Hz Sine)", mixed_res.noise_result.bw_noise, PALETTE["ref"], (0.0, 5.0)),
        ("Power-line Interference (50 Hz Sine)", mixed_res.noise_result.pli_noise, PALETTE["noisy"], (40.0, 60.0)),
        ("High-Frequency Band-Limited Noise (60–150 Hz)", mixed_res.noise_result.hf_noise, PALETTE["purple"], (0.0, 180.0)),
    ]
    fig2, axes2 = plt.subplots(3, 2, figsize=(12, 7.6))
    mask_6s = t <= 6.0
    for r, (label, n_sig, col, f_lim) in enumerate(noise_items):
        axes2[r, 0].plot(t[mask_6s], n_sig[mask_6s], color=col, linewidth=1.1)
        axes2[r, 0].set_title(f"{label} — Time Domain", loc="left")
        axes2[r, 0].set_ylabel("Amplitude (mV)")
        if r == 2:
            axes2[r, 0].set_xlabel("Time (s)")

        sp = compute_fft_spectrum(n_sig, seg.fs, window="hann")
        f_mask = (sp.freqs_hz >= f_lim[0]) & (sp.freqs_hz <= f_lim[1])
        axes2[r, 1].plot(sp.freqs_hz[f_mask], sp.magnitude[f_mask], color=col, linewidth=1.2)
        axes2[r, 1].set_title(f"{label} — FFT Spectrum", loc="left")
        axes2[r, 1].set_ylabel("Magnitude (mV)")
        if r == 2:
            axes2[r, 1].set_xlabel("Frequency (Hz)")

    fig2.suptitle("Three Simulated ECG Noise Components (Record 100, Mixed 10 dB Scaling)", fontsize=13, fontweight="bold", y=0.995)
    fig2.tight_layout()
    save_figure(fig2, "fig02_three_noise_types", figures_dir)

    # Fig 04: FFT Spectrum Comparison (Full + 0-5 Hz BW Zoom + 45-55 Hz PLI Zoom)
    fig4 = plt.figure(figsize=(12, 6.8))
    gs4 = fig4.add_gridspec(2, 2, height_ratios=[1.15, 1.0], hspace=0.38, wspace=0.22)
    ax_full = fig4.add_subplot(gs4[0, :])
    ax_bw = fig4.add_subplot(gs4[1, 0])
    ax_pli = fig4.add_subplot(gs4[1, 1])

    sp_ref = mixed_res.spec_reference
    sp_noisy = mixed_res.spec_noisy
    sp_filt = mixed_res.spec_filtered

    for ax, f_lo, f_hi, title in [
        (ax_full, 0.0, 180.0, "Full Single-Sided FFT Spectrum (0–180 Hz, Hann Window)"),
        (ax_bw, 0.0, 5.0, "Baseline Wander Zoom (0–5 Hz)"),
        (ax_pli, 45.0, 55.0, "Power-line Interference Zoom (45–55 Hz)"),
    ]:
        m = (sp_ref.freqs_hz >= f_lo) & (sp_ref.freqs_hz <= f_hi)
        ax.plot(sp_noisy.freqs_hz[m], sp_noisy.magnitude[m], color=PALETTE["noisy"], alpha=0.85, label="Noisy ECG")
        ax.plot(sp_ref.freqs_hz[m], sp_ref.magnitude[m], color=PALETTE["ref"], alpha=0.85, label="Reference ECG")
        ax.plot(sp_filt.freqs_hz[m], sp_filt.magnitude[m], color=PALETTE["filtered"], linewidth=1.4, label="Filtered ECG")
        ax.set_title(title, loc="left")
        ax.set_xlabel("Frequency (Hz)")
        ax.set_ylabel("Magnitude (mV)")
        if ax is ax_full:
            ax.set_yscale("log")
            ax.set_ylim(1e-5, 1.0)
        ax.legend(loc="upper right", fontsize=8.5)

    fig4.suptitle("Frequency-Domain Denoising Analysis (Record 100, Mixed 10 dB)", fontsize=13, fontweight="bold", y=0.99)
    save_figure(fig4, "fig04_fft_spectrum_comparison", figures_dir)
    return df


if __name__ == "__main__":
    df_out = run_exp1()
    print(df_out[["scenario", "input_snr_db", "output_snr_db", "snr_improvement_db", "rmse_filtered_mv", "f1_filtered"]].to_string(index=False))
