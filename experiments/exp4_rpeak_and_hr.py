"""Experiment 4: R-peak detection & heart rate evaluation across 10 core + 4 confirmation MIT-BIH records."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from experiments.plotting_style import PALETTE, apply_style, save_figure
from src.config import (
    ALL_RECORDS,
    CONFIRM_RECORDS,
    CONFIRM_WINDOWS_SEC,
    DEFAULT_DURATION_SEC,
    DEFAULT_MAX_PEAK_WIDTH_MS,
    DEFAULT_SEED,
    DEFAULT_START_SEC,
    FIGURES_DIR,
    RAW_DATA_DIR,
    TABLES_DIR,
)
from src.data_loader import _record_files_present, load_ecg_segment
from src.filters import FilterConfig
from src.noise import NoiseConfig
from src.pipeline import PipelineResult, run_ecg_pipeline
from src.rpeak_detector import DetectorConfig


def _evaluate_record(
    rec_id: str,
    start_sec: float,
    duration_sec: float,
    noise_cfg: NoiseConfig,
    filter_cfg: FilterConfig,
    base_det_cfg: DetectorConfig,
    upd_det_cfg: DetectorConfig,
) -> tuple[dict, PipelineResult, PipelineResult]:
    seg = load_ecg_segment(rec_id, start_sec=start_sec, duration_sec=duration_sec)
    res_base = run_ecg_pipeline(seg, noise_cfg, filter_cfg, base_det_cfg)
    res_upd = run_ecg_pipeline(seg, noise_cfg, filter_cfg, upd_det_cfg)

    row = {
        "record_id": rec_id,
        "split": seg.split,
        "segment": f"{start_sec:.0f}-{start_sec + duration_sec:.0f}s",
        "num_ref_beats": len(seg.beat_samples),
        "ref_avg_hr_bpm": round(res_upd.hr_annotation.avg_hr_bpm, 2),
        # Round-1 baseline detector (no peak-width guard)
        "base_orig_f1": round(res_base.det_metrics_reference.f1, 4),
        "base_noisy_f1": round(res_base.det_metrics_noisy.f1, 4),
        "base_filt_tp": res_base.det_metrics_filtered.tp,
        "base_filt_fp": res_base.det_metrics_filtered.fp,
        "base_filt_fn": res_base.det_metrics_filtered.fn,
        "base_filt_f1": round(res_base.det_metrics_filtered.f1, 4),
        "base_filt_hr_abs_err_bpm": round(res_base.hr_cmp_filtered.hr_abs_error_bpm, 2),
        # Updated detector (with 100 ms FWHM width guard)
        "orig_tp": res_upd.det_metrics_reference.tp,
        "orig_fp": res_upd.det_metrics_reference.fp,
        "orig_fn": res_upd.det_metrics_reference.fn,
        "orig_precision": round(res_upd.det_metrics_reference.precision, 4),
        "orig_recall": round(res_upd.det_metrics_reference.recall, 4),
        "orig_f1": round(res_upd.det_metrics_reference.f1, 4),
        "orig_hr_bpm": round(res_upd.hr_reference.avg_hr_bpm, 2),
        "orig_hr_abs_err_bpm": round(res_upd.hr_cmp_reference.hr_abs_error_bpm, 2),
        "noisy_tp": res_upd.det_metrics_noisy.tp,
        "noisy_fp": res_upd.det_metrics_noisy.fp,
        "noisy_fn": res_upd.det_metrics_noisy.fn,
        "noisy_f1": round(res_upd.det_metrics_noisy.f1, 4),
        "noisy_hr_abs_err_bpm": round(res_upd.hr_cmp_noisy.hr_abs_error_bpm, 2),
        "filt_tp": res_upd.det_metrics_filtered.tp,
        "filt_fp": res_upd.det_metrics_filtered.fp,
        "filt_fn": res_upd.det_metrics_filtered.fn,
        "filt_precision": round(res_upd.det_metrics_filtered.precision, 4),
        "filt_recall": round(res_upd.det_metrics_filtered.recall, 4),
        "filt_f1": round(res_upd.det_metrics_filtered.f1, 4),
        "filt_hr_bpm": round(res_upd.hr_filtered.avg_hr_bpm, 2),
        "filt_hr_abs_err_bpm": round(res_upd.hr_cmp_filtered.hr_abs_error_bpm, 2),
        "snr_improvement_db": round(res_upd.denoising_metrics.snr_improvement_db, 2),
        "polarity_detected": res_upd.rpeak_filtered.polarity,
        "note": seg.note,
    }
    return row, res_base, res_upd


def _summarize_subset(sub_df: pd.DataFrame) -> dict:
    return {
        "n_records": int(len(sub_df)),
        "base_filt_f1_mean": round(float(sub_df["base_filt_f1"].mean()), 4),
        "base_filt_hr_mae_bpm": round(float(sub_df["base_filt_hr_abs_err_bpm"].mean()), 3),
        "upd_orig_f1_mean": round(float(sub_df["orig_f1"].mean()), 4),
        "upd_noisy_f1_mean": round(float(sub_df["noisy_f1"].mean()), 4),
        "upd_filt_f1_mean": round(float(sub_df["filt_f1"].mean()), 4),
        "upd_filt_hr_mae_bpm": round(float(sub_df["filt_hr_abs_err_bpm"].mean()), 3),
    }


def run_exp4(
    snr_db: float = 5.0,
    tables_dir: Path = TABLES_DIR,
    figures_dir: Path = FIGURES_DIR,
) -> pd.DataFrame:
    """Evaluate baseline vs width-constrained R-peak detection across Dev, Test, and Confirmation splits."""
    apply_style()
    tables_dir.mkdir(parents=True, exist_ok=True)

    noise_cfg = NoiseConfig(enable_bw=True, enable_pli=True, enable_hf=True, target_snr_db=snr_db, seed=DEFAULT_SEED)
    filter_cfg = FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True)
    base_det_cfg = DetectorConfig(max_peak_width_ms=None)
    upd_det_cfg = DetectorConfig(max_peak_width_ms=DEFAULT_MAX_PEAK_WIDTH_MS)

    rows = []
    rec100_res = None
    rec113_pair = None
    rec106_pair = None
    for rec_id in ALL_RECORDS:
        row, res_base, res_upd = _evaluate_record(
            rec_id, DEFAULT_START_SEC, DEFAULT_DURATION_SEC, noise_cfg, filter_cfg, base_det_cfg, upd_det_cfg
        )
        rows.append(row)
        if rec_id == "100":
            rec100_res = res_upd
        elif rec_id == "113":
            rec113_pair = (res_base, res_upd)
        elif rec_id == "106":
            rec106_pair = (res_base, res_upd)

    df = pd.DataFrame(rows)
    df.to_csv(tables_dir / "exp4_rpeak_and_hr.csv", index=False)

    # Offline temporal-holdout confirmation on untouched later 60 s windows (600-660 s, 1200-1260 s)
    temp_rows = []
    for win_start in CONFIRM_WINDOWS_SEC:
        for rec_id in ALL_RECORDS:
            row_t, _, _ = _evaluate_record(
                rec_id, win_start, 60.0, noise_cfg, filter_cfg, base_det_cfg, upd_det_cfg
            )
            temp_rows.append(row_t)
    temp_df = pd.DataFrame(temp_rows)
    temp_df.to_csv(tables_dir / "exp4_temporal_confirmation.csv", index=False)

    temp_summary = {}
    for win_start in CONFIRM_WINDOWS_SEC:
        win_label = f"{win_start:.0f}-{win_start + 60.0:.0f}s"
        w_df = temp_df[temp_df["segment"] == win_label]
        temp_summary[win_label] = {
            "dev_3": _summarize_subset(w_df[w_df["split"] == "dev"]),
            "test_7": _summarize_subset(w_df[w_df["split"] == "test"]),
            "all_10": _summarize_subset(w_df),
        }

    # Optional local-only new-record confirmation (never triggers PhysioNet download if offline)
    local_confirm_available = [r for r in CONFIRM_RECORDS if _record_files_present(r, RAW_DATA_DIR)]
    if len(local_confirm_available) == len(CONFIRM_RECORDS):
        conf_rows = []
        for rec_id in CONFIRM_RECORDS:
            row, _, _ = _evaluate_record(
                rec_id, DEFAULT_START_SEC, DEFAULT_DURATION_SEC, noise_cfg, filter_cfg, base_det_cfg, upd_det_cfg
            )
            conf_rows.append(row)
        conf_df = pd.DataFrame(conf_rows)
        conf_df.to_csv(tables_dir / "exp4_confirmation_records.csv", index=False)
        online_confirm_block: dict = {
            "status": "completed_from_local_files",
            "summary": _summarize_subset(conf_df),
            "records": conf_rows,
        }
    else:
        online_confirm_block = {
            "status": "unavailable_offline_physionet_tls",
            "records_planned": list(CONFIRM_RECORDS),
            "records_present_locally": local_confirm_available,
        }

    # Record 106 PVC-active windows diagnostic (60-120 s and 120-180 s)
    pvc_checks = []
    for s_sec in (60.0, 120.0):
        row_pvc, _, _ = _evaluate_record(
            "106", s_sec, 60.0, noise_cfg, filter_cfg, base_det_cfg, upd_det_cfg
        )
        pvc_checks.append(row_pvc)

    summary = {
        "snr_db": snr_db,
        "max_peak_width_ms": DEFAULT_MAX_PEAK_WIDTH_MS,
        "dev_3": _summarize_subset(df[df["split"] == "dev"]),
        "test_7_previously_inspected": _summarize_subset(df[df["split"] == "test"]),
        "all_10": _summarize_subset(df),
        "temporal_holdout_confirmation": temp_summary,
        "online_new_records_confirmation": online_confirm_block,
        "record_106_pvc_segment_check": pvc_checks,
        "records": rows,
    }
    (tables_dir / "exp4_rpeak_and_hr.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Fig 06: R-peak detection & expert annotation comparison (Record 100, 0-12 s)
    assert rec100_res is not None
    seg100 = rec100_res.segment
    t = seg100.time_s
    m_t = t <= 12.0
    ref_t = seg100.beat_samples / seg100.fs
    ref_mask = ref_t <= 12.0

    fig6, axes6 = plt.subplots(3, 1, figsize=(12, 7.6), sharex=True)
    stage_data = [
        (
            f"Original Reference ECG (F1 = {rec100_res.det_metrics_reference.f1:.3f}, TP={rec100_res.det_metrics_reference.tp}, FP={rec100_res.det_metrics_reference.fp}, FN={rec100_res.det_metrics_reference.fn})",
            seg100.reference_ecg,
            rec100_res.match_reference,
            PALETTE["ref"],
        ),
        (
            f"Noisy ECG at 5 dB SNR (F1 = {rec100_res.det_metrics_noisy.f1:.3f}, TP={rec100_res.det_metrics_noisy.tp}, FP={rec100_res.det_metrics_noisy.fp}, FN={rec100_res.det_metrics_noisy.fn})",
            rec100_res.noise_result.noisy_ecg,
            rec100_res.match_noisy,
            PALETTE["noisy"],
        ),
        (
            f"Filtered ECG (F1 = {rec100_res.det_metrics_filtered.f1:.3f}, TP={rec100_res.det_metrics_filtered.tp}, FP={rec100_res.det_metrics_filtered.fp}, FN={rec100_res.det_metrics_filtered.fn})",
            rec100_res.filtered_ecg,
            rec100_res.match_filtered,
            PALETTE["filtered"],
        ),
    ]

    for ax, (title, sig, m_res, col) in zip(axes6, stage_data):
        ax.plot(t[m_t], sig[m_t], color=col, linewidth=1.1, label="ECG Waveform")
        ax.scatter(ref_t[ref_mask], sig[seg100.beat_samples[ref_mask]], marker="o", facecolors="none", edgecolors=PALETTE["gray"], s=58, linewidths=1.3, label="Expert Beat Annotation", zorder=4)
        tp_mask = (m_res.matched_det / seg100.fs) <= 12.0
        if np.any(tp_mask):
            tp_idx = m_res.matched_det[tp_mask]
            ax.scatter(tp_idx / seg100.fs, sig[tp_idx], marker="^", color=PALETTE["filtered"], s=45, label="Matched R-Peak (TP)", zorder=5)
        fp_mask = (m_res.fp_peaks / seg100.fs) <= 12.0
        if np.any(fp_mask):
            fp_idx = m_res.fp_peaks[fp_mask]
            ax.scatter(fp_idx / seg100.fs, sig[fp_idx], marker="x", color=PALETTE["accent"], s=55, linewidths=1.6, label="False Positive (FP)", zorder=6)
        ax.set_title(title, loc="left")
        ax.set_ylabel("Amplitude (mV)")
        ax.legend(loc="upper right", ncol=4, fontsize=8)
    axes6[-1].set_xlabel("Time (s)")
    fig6.suptitle("R-Peak Detection vs. MIT-BIH Expert Annotations (Record 100, Mixed 5 dB)", fontsize=13, fontweight="bold", y=0.995)
    fig6.tight_layout()
    save_figure(fig6, "fig06_rpeak_detection_comparison", figures_dir)

    # Fig 07: Instantaneous Heart Rate Trajectory over 60 s (Record 100)
    fig7, ax7 = plt.subplots(figsize=(11.5, 4.6))
    ax7.plot(rec100_res.hr_annotation.hr_times_s, rec100_res.hr_annotation.inst_hr_bpm, color=PALETTE["gray"], linestyle="--", marker="o", markersize=3.5, label=f"Expert Reference HR (Avg = {rec100_res.hr_annotation.avg_hr_bpm:.2f} BPM)")
    ax7.plot(rec100_res.hr_noisy.hr_times_s, rec100_res.hr_noisy.inst_hr_bpm, color=PALETTE["noisy"], alpha=0.65, linewidth=1.1, label=f"Noisy ECG HR (Avg = {rec100_res.hr_noisy.avg_hr_bpm:.2f} BPM)")
    ax7.plot(rec100_res.hr_filtered.hr_times_s, rec100_res.hr_filtered.inst_hr_bpm, color=PALETTE["filtered"], marker="^", markersize=3.8, linewidth=1.4, label=f"Filtered ECG HR (Avg = {rec100_res.hr_filtered.avg_hr_bpm:.2f} BPM)")
    ax7.axhline(rec100_res.hr_annotation.avg_hr_bpm, color=PALETTE["ref"], linestyle=":", linewidth=1.1, label="Reference Mean HR")
    ax7.set_title("Instantaneous Heart Rate Over Time (Record 100, Mixed Noise 5 dB)", loc="left")
    ax7.set_xlabel("Time (s)")
    ax7.set_ylabel("Heart Rate (BPM)")
    ax7.legend(loc="best", fontsize=8.5)
    fig7.tight_layout()
    save_figure(fig7, "fig07_instantaneous_heart_rate", figures_dir)

    # Fig 13: Challenging Records 113 & 106 (Baseline vs Width-Constrained 100 ms)
    assert rec113_pair is not None and rec106_pair is not None
    fig13, axes13 = plt.subplots(2, 2, figsize=(13.0, 6.8), sharex=True)
    panel_specs = [
        (0, 0, "Rec 113 — Baseline (No Width Guard)", rec113_pair[0]),
        (0, 1, "Rec 113 — With 100 ms Peak Width Guard", rec113_pair[1]),
        (1, 0, "Rec 106 — Baseline (No Width Guard)", rec106_pair[0]),
        (1, 1, "Rec 106 — With 100 ms Peak Width Guard", rec106_pair[1]),
    ]
    for r_idx, c_idx, label, res_item in panel_specs:
        ax = axes13[r_idx, c_idx]
        s = res_item.segment
        t_s = s.time_s
        m10 = t_s <= 10.0
        sig_f = res_item.filtered_ecg
        m_res = res_item.match_filtered
        dm = res_item.det_metrics_filtered
        ax.plot(t_s[m10], sig_f[m10], color=PALETTE["filtered"], linewidth=1.15, label="Filtered ECG")
        ref_t10 = s.beat_samples[s.beat_samples / s.fs <= 10.0]
        ax.scatter(ref_t10 / s.fs, sig_f[ref_t10], marker="o", facecolors="none", edgecolors=PALETTE["gray"], s=52, linewidths=1.2, label="Ref Beat", zorder=4)
        tp10 = m_res.matched_det[(m_res.matched_det / s.fs) <= 10.0]
        if len(tp10) > 0:
            ax.scatter(tp10 / s.fs, sig_f[tp10], marker="^", color=PALETTE["ref"], s=42, label="TP", zorder=5)
        fp10 = m_res.fp_peaks[(m_res.fp_peaks / s.fs) <= 10.0]
        if len(fp10) > 0:
            ax.scatter(fp10 / s.fs, sig_f[fp10], marker="x", color=PALETTE["accent"], s=58, linewidths=1.7, label="FP (T-wave)", zorder=6)
        ax.set_title(f"{label}\n(60 s: F1={dm.f1:.4f}, TP={dm.tp}, FP={dm.fp}, FN={dm.fn})", loc="left", fontsize=10)
        ax.set_ylabel("Amplitude (mV)")
        if r_idx == 1:
            ax.set_xlabel("Time (s)")
        ax.legend(loc="upper right", ncol=2, fontsize=7.5)

    fig13.suptitle("T-Wave False Positive Suppression via Simple 100 ms Peak-Width Constraint (Mixed 5 dB)", fontsize=12.5, fontweight="bold", y=0.995)
    fig13.tight_layout()
    save_figure(fig13, "fig13_rpeak_challenging_records", figures_dir)
    return df


if __name__ == "__main__":
    df_out = run_exp4()
    print(df_out[["record_id", "split", "base_filt_f1", "filt_f1", "base_filt_fp", "filt_fp", "filt_hr_abs_err_bpm"]].to_string(index=False))
