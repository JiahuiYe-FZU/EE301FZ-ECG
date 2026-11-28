"""Experiment 5: Robustness evaluation across varying input SNR levels (20, 10, 5, 0 dB)."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from experiments.plotting_style import PALETTE, apply_style, save_figure
from src.config import (
    ALL_RECORDS,
    DEFAULT_DURATION_SEC,
    DEFAULT_START_SEC,
    EXP5_SEEDS,
    EXP5_SNR_LEVELS_DB,
    FIGURES_DIR,
    TABLES_DIR,
)
from src.data_loader import load_ecg_segment
from src.filters import FilterConfig
from src.noise import NoiseConfig
from src.pipeline import run_ecg_pipeline
from src.rpeak_detector import DetectorConfig


def run_exp5(
    tables_dir: Path = TABLES_DIR,
    figures_dir: Path = FIGURES_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Evaluate R-peak F1 and HR MAE across 10 records, 4 SNR levels, and 3 seeds (Figs 08, 09)."""
    apply_style()
    tables_dir.mkdir(parents=True, exist_ok=True)
    segments = {
        r: load_ecg_segment(r, start_sec=DEFAULT_START_SEC, duration_sec=DEFAULT_DURATION_SEC)
        for r in ALL_RECORDS
    }
    f_cfg = FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True)
    d_cfg = DetectorConfig()

    rows = []
    for rec_id, seg in segments.items():
        for snr_db in EXP5_SNR_LEVELS_DB:
            for seed in EXP5_SEEDS:
                n_cfg = NoiseConfig(
                    enable_bw=True, enable_pli=True, enable_hf=True, target_snr_db=snr_db, seed=seed
                )
                res = run_ecg_pipeline(seg, n_cfg, f_cfg, d_cfg)
                rows.append({
                    "record_id": rec_id,
                    "split": seg.split,
                    "snr_db": snr_db,
                    "seed": seed,
                    "noisy_f1": res.det_metrics_noisy.f1,
                    "filtered_f1": res.det_metrics_filtered.f1,
                    "noisy_hr_abs_err_bpm": res.hr_cmp_noisy.hr_abs_error_bpm,
                    "filtered_hr_abs_err_bpm": res.hr_cmp_filtered.hr_abs_error_bpm,
                    "output_snr_db": res.denoising_metrics.output_snr_db,
                    "snr_improvement_db": res.denoising_metrics.snr_improvement_db,
                    "rmse_noisy_mv": res.denoising_metrics.rmse_noisy,
                    "rmse_filtered_mv": res.denoising_metrics.rmse_filtered,
                })

    raw_df = pd.DataFrame(rows)
    raw_df.to_csv(tables_dir / "exp5_snr_robustness_raw.csv", index=False)

    def _agg(sub_df: pd.DataFrame, subset_name: str) -> list[dict]:
        out = []
        for snr_db in EXP5_SNR_LEVELS_DB:
            s = sub_df[sub_df["snr_db"] == snr_db]
            out.append({
                "subset": subset_name,
                "snr_db": snr_db,
                "n_runs": len(s),
                "noisy_f1_mean": round(float(s["noisy_f1"].mean()), 4),
                "noisy_f1_std": round(float(s["noisy_f1"].std(ddof=1)), 4),
                "filtered_f1_mean": round(float(s["filtered_f1"].mean()), 4),
                "filtered_f1_std": round(float(s["filtered_f1"].std(ddof=1)), 4),
                "noisy_hr_mae_bpm": round(float(np.nanmean(s["noisy_hr_abs_err_bpm"])), 3),
                "noisy_hr_err_std_bpm": round(float(np.nanstd(s["noisy_hr_abs_err_bpm"], ddof=1)), 3),
                "filtered_hr_mae_bpm": round(float(np.nanmean(s["filtered_hr_abs_err_bpm"])), 3),
                "filtered_hr_err_std_bpm": round(float(np.nanstd(s["filtered_hr_abs_err_bpm"], ddof=1)), 3),
                "snr_improvement_mean_db": round(float(s["snr_improvement_db"].mean()), 3),
            })
        return out

    summary_rows = (
        _agg(raw_df[raw_df["split"] == "dev"], "Dev_3")
        + _agg(raw_df[raw_df["split"] == "test"], "Test_7")
        + _agg(raw_df, "All_10_Records")
    )
    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(tables_dir / "exp5_snr_robustness_summary.csv", index=False)
    (tables_dir / "exp5_snr_robustness_summary.json").write_text(
        json.dumps(summary_rows, indent=2), encoding="utf-8"
    )

    dev_sum = summary_df[summary_df["subset"] == "Dev_3"].sort_values("snr_db")
    test_sum = summary_df[summary_df["subset"] == "Test_7"].sort_values("snr_db")
    all_sum = summary_df[summary_df["subset"] == "All_10_Records"].sort_values("snr_db")

    # Fig 08: F1-score vs Input SNR (Dev vs Test vs All 10)
    fig8, ax8 = plt.subplots(figsize=(9.5, 5.0))
    ax8.errorbar(
        all_sum["snr_db"], all_sum["noisy_f1_mean"], yerr=all_sum["noisy_f1_std"],
        marker="o", capsize=4, color=PALETTE["noisy"], label="Noisy ECG (All 10)"
    )
    ax8.plot(
        dev_sum["snr_db"], dev_sum["filtered_f1_mean"],
        marker="D", linestyle=":", color=PALETTE["purple"], linewidth=1.6, label="Filtered ECG (Dev 3)"
    )
    ax8.plot(
        test_sum["snr_db"], test_sum["filtered_f1_mean"],
        marker="^", linestyle="--", color=PALETTE["ref"], linewidth=1.6, label="Filtered ECG (Test 7)"
    )
    ax8.errorbar(
        all_sum["snr_db"], all_sum["filtered_f1_mean"], yerr=all_sum["filtered_f1_std"],
        marker="s", capsize=4, color=PALETTE["filtered"], linewidth=1.8, label="Filtered ECG (All 10)"
    )
    ax8.set_title("R-Peak Detection F1-Score Across Input SNR Levels (Dev-3 vs. Test-7, 3 Seeds)", loc="left")
    ax8.set_xlabel("Input SNR (dB)")
    ax8.set_ylabel("F1-Score")
    ax8.set_xticks(EXP5_SNR_LEVELS_DB)
    ax8.invert_xaxis()
    ax8.set_ylim(0.5, 1.06)
    ax8.legend(loc="lower left", fontsize=8.5)
    fig8.tight_layout()
    save_figure(fig8, "fig08_f1_vs_snr", figures_dir)

    # Fig 09: Heart Rate MAE vs Input SNR (Dev vs Test vs All 10)
    fig9, ax9 = plt.subplots(figsize=(9.5, 5.0))
    ax9.plot(
        all_sum["snr_db"], all_sum["noisy_hr_mae_bpm"],
        marker="o", color=PALETTE["noisy"], label="Noisy ECG HR MAE (All 10)"
    )
    ax9.plot(
        dev_sum["snr_db"], dev_sum["filtered_hr_mae_bpm"],
        marker="D", linestyle=":", color=PALETTE["purple"], linewidth=1.6, label="Filtered ECG HR MAE (Dev 3)"
    )
    ax9.plot(
        test_sum["snr_db"], test_sum["filtered_hr_mae_bpm"],
        marker="^", linestyle="--", color=PALETTE["ref"], linewidth=1.6, label="Filtered ECG HR MAE (Test 7)"
    )
    ax9.plot(
        all_sum["snr_db"], all_sum["filtered_hr_mae_bpm"],
        marker="s", color=PALETTE["filtered"], linewidth=1.8, label="Filtered ECG HR MAE (All 10)"
    )
    ax9.set_title("Average Heart Rate Absolute Error Across Input SNR Levels", loc="left")
    ax9.set_xlabel("Input SNR (dB)")
    ax9.set_ylabel("Heart Rate MAE (BPM)")
    ax9.set_xticks(EXP5_SNR_LEVELS_DB)
    ax9.invert_xaxis()
    ax9.set_ylim(bottom=0.0)
    ax9.legend(loc="upper left", fontsize=8.5)
    fig9.tight_layout()
    save_figure(fig9, "fig09_hr_error_vs_snr", figures_dir)
    return raw_df, summary_df


if __name__ == "__main__":
    _, s_df = run_exp5()
    print(s_df.to_string(index=False))
