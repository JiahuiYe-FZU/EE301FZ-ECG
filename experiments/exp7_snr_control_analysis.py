"""Experiment 7: Clean-reference control & linear SNR decomposition for negative high-SNR gain."""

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
    DEFAULT_SEED,
    DEFAULT_START_SEC,
    EXP5_SNR_LEVELS_DB,
    FIGURES_DIR,
    TABLES_DIR,
)
from src.data_loader import load_ecg_segment
from src.filters import FilterConfig, apply_filter_cascade
from src.metrics import compute_rmse, compute_snr_db
from src.noise import NoiseConfig, add_noise


def _xcorr_lag_samples(ref: np.ndarray, sig: np.ndarray, max_lag: int = 1200) -> int:
    """Estimate sample lag between ``sig`` and ``ref`` via normalized cross-correlation."""
    n = len(ref)
    lags = np.arange(-max_lag, max_lag + 1)
    best_lag = 0
    best_corr = -np.inf
    for lag in lags:
        if lag >= 0:
            a = ref[: n - lag]
            b = sig[lag:]
        else:
            a = ref[-lag:]
            b = sig[: n + lag]
        c = float(np.dot(a, b))
        if c > best_corr:
            best_corr = c
            best_lag = int(lag)
    return best_lag


def run_exp7(
    tables_dir: Path = TABLES_DIR,
    figures_dir: Path = FIGURES_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run zero-noise clean-reference control and linear SNR decomposition across Dev & Test."""
    apply_style()
    tables_dir.mkdir(parents=True, exist_ok=True)

    fc_all = FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True)
    fc_hp = FilterConfig(family="fir", enable_hp=True, enable_lp=False, enable_bs=False)
    fc_lp = FilterConfig(family="fir", enable_hp=False, enable_lp=True, enable_bs=False)
    fc_bs = FilterConfig(family="fir", enable_hp=False, enable_lp=False, enable_bs=True)
    fc_causal = FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True, causal=True)

    per_record_rows = []
    decomp_rows = []

    for rec_id in ALL_RECORDS:
        seg = load_ecg_segment(rec_id, start_sec=DEFAULT_START_SEC, duration_sec=DEFAULT_DURATION_SEC)
        ref = seg.reference_ecg
        fs = seg.fs

        y_all, _ = apply_filter_cascade(ref, fs, fc_all)
        y_hp, _ = apply_filter_cascade(ref, fs, fc_hp)
        y_lp, _ = apply_filter_cascade(ref, fs, fc_lp)
        y_bs, _ = apply_filter_cascade(ref, fs, fc_bs)
        y_causal, _ = apply_filter_cascade(ref, fs, fc_causal)

        edge_n = int(round(5.0 * fs))
        m_in = slice(edge_n, len(ref) - edge_n)
        edge_ref = np.concatenate([ref[:edge_n], ref[-edge_n:]])
        edge_y = np.concatenate([y_all[:edge_n], y_all[-edge_n:]])

        lag_aligned = _xcorr_lag_samples(ref, y_all, max_lag=1200)
        lag_causal = _xcorr_lag_samples(ref, y_causal, max_lag=1200)

        p_ref = float(np.mean(ref ** 2))
        p_href = float(np.mean(y_all ** 2))
        p_ref_diff = float(np.mean((y_all - ref) ** 2))

        per_record_rows.append({
            "record_id": rec_id,
            "split": seg.split,
            "clean_out_snr_all_db": round(compute_snr_db(ref, y_all), 3),
            "clean_out_snr_interior_db": round(compute_snr_db(ref[m_in], y_all[m_in]), 3),
            "clean_out_snr_hp_db": round(compute_snr_db(ref, y_hp), 3),
            "clean_out_snr_lp_db": round(compute_snr_db(ref, y_lp), 3),
            "clean_out_snr_bs_db": round(compute_snr_db(ref, y_bs), 3),
            "clean_out_snr_causal_db": round(compute_snr_db(ref, y_causal), 3),
            "rmse_full_mv": round(compute_rmse(ref, y_all), 5),
            "rmse_interior_mv": round(compute_rmse(ref[m_in], y_all[m_in]), 5),
            "rmse_edge_5s_mv": round(compute_rmse(edge_ref, edge_y), 5),
            "lag_aligned_samples": lag_aligned,
            "lag_causal_samples": lag_causal,
            "p_ref_mv2": float(f"{p_ref:.4e}"),
            "p_href_minus_ref_mv2": float(f"{p_ref_diff:.4e}"),
        })

        for snr_db in EXP5_SNR_LEVELS_DB:
            nres = add_noise(
                ref, fs, NoiseConfig(enable_bw=True, enable_pli=True, enable_hf=True, target_snr_db=snr_db, seed=DEFAULT_SEED)
            )
            y_noisy, _ = apply_filter_cascade(nres.noisy_ecg, fs, fc_all)
            y_noise_only, _ = apply_filter_cascade(nres.total_noise, fs, fc_all)

            p_v_in = float(np.mean(nres.total_noise ** 2))
            p_v_res = float(np.mean(y_noise_only ** 2))
            p_total_err = float(np.mean((y_noisy - ref) ** 2))
            noise_supp_db = 10.0 * float(np.log10(p_v_in / max(p_v_res, 1e-30)))
            out_snr_raw = compute_snr_db(ref, y_noisy)
            snr_imp_raw = out_snr_raw - nres.actual_input_snr_db
            out_snr_vs_href = 10.0 * float(np.log10(p_href / max(p_v_res, 1e-30)))

            decomp_rows.append({
                "record_id": rec_id,
                "split": seg.split,
                "input_snr_db": snr_db,
                "noise_suppression_db": round(noise_supp_db, 3),
                "p_v_in_mv2": float(f"{p_v_in:.4e}"),
                "p_hv_res_mv2": float(f"{p_v_res:.4e}"),
                "p_href_minus_ref_mv2": float(f"{p_ref_diff:.4e}"),
                "p_total_err_mv2": float(f"{p_total_err:.4e}"),
                "ref_change_to_input_noise_ratio": round(p_ref_diff / max(p_v_in, 1e-30), 3),
                "output_snr_vs_raw_ref_db": round(out_snr_raw, 3),
                "snr_imp_vs_raw_ref_db": round(snr_imp_raw, 3),
                "output_snr_vs_filtered_ref_db": round(out_snr_vs_href, 3),
            })

    per_df = pd.DataFrame(per_record_rows)
    decomp_df = pd.DataFrame(decomp_rows)
    per_df.to_csv(tables_dir / "exp7_snr_control_per_record.csv", index=False)

    summary_rows = []
    for subset_name, mask_fn in [
        ("Dev_3", lambda d: d["split"] == "dev"),
        ("Test_7", lambda d: d["split"] == "test"),
        ("All_10_Records", lambda d: pd.Series(True, index=d.index)),
    ]:
        p_sub = per_df[mask_fn(per_df)]
        for snr_db in EXP5_SNR_LEVELS_DB:
            d_sub = decomp_df[mask_fn(decomp_df) & (decomp_df["input_snr_db"] == snr_db)]
            summary_rows.append({
                "subset": subset_name,
                "input_snr_db": snr_db,
                "n_records": int(len(p_sub)),
                "clean_out_snr_all_mean_db": round(float(p_sub["clean_out_snr_all_db"].mean()), 3),
                "clean_out_snr_hp_mean_db": round(float(p_sub["clean_out_snr_hp_db"].mean()), 3),
                "clean_out_snr_lp_mean_db": round(float(p_sub["clean_out_snr_lp_db"].mean()), 3),
                "clean_out_snr_bs_mean_db": round(float(p_sub["clean_out_snr_bs_db"].mean()), 3),
                "rmse_interior_mean_mv": round(float(p_sub["rmse_interior_mv"].mean()), 5),
                "rmse_edge_5s_mean_mv": round(float(p_sub["rmse_edge_5s_mv"].mean()), 5),
                "artificial_noise_suppression_mean_db": round(float(d_sub["noise_suppression_db"].mean()), 3),
                "ref_change_to_input_noise_ratio_mean": round(float(d_sub["ref_change_to_input_noise_ratio"].mean()), 3),
                "snr_imp_vs_raw_ref_mean_db": round(float(d_sub["snr_imp_vs_raw_ref_db"].mean()), 3),
                "output_snr_vs_filtered_ref_mean_db": round(float(d_sub["output_snr_vs_filtered_ref_db"].mean()), 3),
            })

    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(tables_dir / "exp7_snr_control_summary.csv", index=False)
    (tables_dir / "exp7_snr_control_analysis.json").write_text(
        json.dumps(
            {
                "per_record_clean_control": per_record_rows,
                "per_record_snr_decomposition": decomp_rows,
                "summary": summary_rows,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Fig 12: Clean-Reference Control & SNR Anomaly Decomposition
    fig12, axes = plt.subplots(1, 3, figsize=(14.5, 4.8))

    # Panel A: Clean-Reference Output SNR by Stage (Dev-3 vs Test-7)
    dev_p = per_df[per_df["split"] == "dev"]
    test_p = per_df[per_df["split"] == "test"]
    stages = ["HP Only\n(0.5 Hz)", "LP Only\n(40 Hz)", "BS Only\n(50 Hz)", "Full Cascade\n(HP+LP+BS)"]
    cols_stage = ["clean_out_snr_hp_db", "clean_out_snr_lp_db", "clean_out_snr_bs_db", "clean_out_snr_all_db"]
    x_pos = np.arange(len(stages))
    w = 0.34
    dev_means = [float(dev_p[c].mean()) for c in cols_stage]
    test_means = [float(test_p[c].mean()) for c in cols_stage]
    axes[0].bar(x_pos - w / 2, dev_means, width=w, color=PALETTE["ref"], label="Dev 3 Mean")
    axes[0].bar(x_pos + w / 2, test_means, width=w, color=PALETTE["noisy"], label="Test 7 Mean")
    axes[0].axhline(20.0, color=PALETTE["accent"], linestyle="--", linewidth=1.2, label="20 dB Input SNR Ceiling")
    axes[0].set_xticks(x_pos)
    axes[0].set_xticklabels(stages, fontsize=8.5)
    axes[0].set_ylabel("Clean-Ref Output SNR (dB)")
    axes[0].set_title("A. Zero-Noise Filter Control by Stage", loc="left")
    axes[0].legend(fontsize=8, loc="upper left")

    # Panel B: SNR Improvement vs Raw Reference vs Filtered Reference (Dev-3 & Test-7)
    dev_s = summary_df[summary_df["subset"] == "Dev_3"].sort_values("input_snr_db")
    test_s = summary_df[summary_df["subset"] == "Test_7"].sort_values("input_snr_db")
    axes[1].plot(dev_s["input_snr_db"], dev_s["snr_imp_vs_raw_ref_mean_db"], marker="o", color=PALETTE["ref"], label="vs. Raw Ref (Dev 3)")
    axes[1].plot(test_s["input_snr_db"], test_s["snr_imp_vs_raw_ref_mean_db"], marker="s", color=PALETTE["noisy"], label="vs. Raw Ref (Test 7)")
    axes[1].axhline(0.0, color=PALETTE["gray"], linestyle=":", linewidth=1.0)
    axes[1].axhline(22.94, color=PALETTE["filtered"], linestyle="--", linewidth=1.2, label="True Noise Suppression (+22.9 dB)")
    axes[1].set_xticks(EXP5_SNR_LEVELS_DB)
    axes[1].invert_xaxis()
    axes[1].set_xlabel("Input Artificial Noise SNR (dB)")
    axes[1].set_ylabel("Measured Gain / Suppression (dB)")
    axes[1].set_title("B. Raw-Ref SNR Gain vs. Noise Suppression", loc="left")
    axes[1].legend(fontsize=8, loc="lower left")

    # Panel C: Interior vs Edge (0-5s, 55-60s) RMSE on Clean Reference
    x_rec = np.arange(len(per_df))
    axes[2].bar(x_rec - 0.18, per_df["rmse_interior_mv"], width=0.36, color=PALETTE["filtered"], label="Interior [5–55 s]")
    axes[2].bar(x_rec + 0.18, per_df["rmse_edge_5s_mv"], width=0.36, color=PALETTE["purple"], label="Edges [0–5 s, 55–60 s]")
    axes[2].set_xticks(x_rec)
    axes[2].set_xticklabels(per_df["record_id"], fontsize=8.5)
    axes[2].set_xlabel("MIT-BIH Record (Dev: 100–105 | Test: 103–234)")
    axes[2].set_ylabel("Clean-Ref RMSE (mV)")
    axes[2].set_title("C. Reference Change: Interior vs. Edges", loc="left")
    axes[2].legend(fontsize=8, loc="upper left")

    fig12.suptitle("Clean-Reference Control & High-SNR Negative Gain Decomposition (FIR HP+LP+BS)", fontsize=12.5, fontweight="bold", y=1.01)
    fig12.tight_layout()
    save_figure(fig12, "fig12_snr_anomaly_decomposition", figures_dir)
    return per_df, summary_df


if __name__ == "__main__":
    _, s_df = run_exp7()
    print(s_df.to_string(index=False))
