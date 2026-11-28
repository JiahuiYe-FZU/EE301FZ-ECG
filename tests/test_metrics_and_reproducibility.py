"""Tests for evaluation metrics and end-to-end pipeline reproducibility."""

from __future__ import annotations

import numpy as np

from src.data_loader import load_ecg_segment
from src.filters import FilterConfig
from src.metrics import compute_denoising_metrics, compute_detection_metrics, compute_mae
from src.noise import NoiseConfig
from src.pipeline import run_ecg_pipeline
from src.rpeak_detector import DetectorConfig


def test_metrics_formulas_exact():
    dm = compute_detection_metrics(tp=8, fp=2, fn=2)
    assert abs(dm.precision - 0.8) < 1e-12
    assert abs(dm.recall - 0.8) < 1e-12
    assert abs(dm.f1 - 0.8) < 1e-12

    dm_zero = compute_detection_metrics(tp=0, fp=0, fn=5)
    assert dm_zero.precision == 0.0 and dm_zero.recall == 0.0 and dm_zero.f1 == 0.0

    ref = np.ones(100)
    noisy = ref + 0.5
    filt = ref + 0.1
    m = compute_denoising_metrics(ref, noisy, filt)
    assert abs(m.rmse_noisy - 0.5) < 1e-12
    assert abs(m.rmse_filtered - 0.1) < 1e-12
    assert m.snr_improvement_db > 13.0

    assert abs(compute_mae([1.0, -3.0, np.nan]) - 2.0) < 1e-12


def test_pipeline_fixed_seed_reproducibility():
    seg = load_ecg_segment("100", start_sec=0.0, duration_sec=30.0)
    nc = NoiseConfig(target_snr_db=5.0, seed=42)
    fc = FilterConfig(family="fir")
    dc = DetectorConfig()

    r1 = run_ecg_pipeline(seg, nc, fc, dc)
    r2 = run_ecg_pipeline(seg, nc, fc, dc)

    assert np.array_equal(r1.noise_result.noisy_ecg, r2.noise_result.noisy_ecg)
    assert np.array_equal(r1.filtered_ecg, r2.filtered_ecg)
    assert np.array_equal(r1.rpeak_filtered.peaks, r2.rpeak_filtered.peaks)
    assert r1.det_metrics_filtered.f1 == r2.det_metrics_filtered.f1
    assert r1.denoising_metrics.output_snr_db == r2.denoising_metrics.output_snr_db
