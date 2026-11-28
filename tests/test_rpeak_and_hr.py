"""Tests for R-peak detection, 1-to-1 matching, and HR = 60 / RR computation."""

from __future__ import annotations

import numpy as np

from src.data_loader import load_ecg_segment
from src.heart_rate import compare_heart_rate, compute_heart_rate
from src.metrics import compute_detection_metrics
from src.rpeak_detector import DetectorConfig, detect_rpeaks, match_rpeaks


def _synthetic_pulse_train(fs: float = 360.0, bpm: float = 75.0, duration_s: float = 20.0):
    n = int(round(fs * duration_s))
    t = np.arange(n) / fs
    rr_s = 60.0 / bpm
    peak_times = np.arange(0.5, duration_s - 0.5, rr_s)
    peak_samples = np.round(peak_times * fs).astype(np.int64)
    ecg = np.zeros(n, dtype=np.float64)
    for p in peak_samples:
        ecg += 1.2 * np.exp(-0.5 * ((t - p / fs) / 0.012) ** 2)
    return ecg, peak_samples


def test_synthetic_rpeak_and_exact_heart_rate():
    fs = 360.0
    ecg, true_peaks = _synthetic_pulse_train(fs=fs, bpm=75.0, duration_s=20.0)
    det = detect_rpeaks(ecg, fs, DetectorConfig())
    m = match_rpeaks(det.peaks, true_peaks, fs, tolerance_ms=100.0)
    assert m.tp == len(true_peaks)
    assert m.fp == 0
    assert m.fn == 0

    hr = compute_heart_rate(det.peaks, fs)
    assert hr.valid
    assert abs(hr.avg_hr_bpm - 75.0) < 0.2


def test_one_to_one_matching_prevents_double_counting():
    fs = 360.0
    ref = np.array([360, 720, 1080])
    # Two detected peaks near 360 (at 355 and 370), none near 1080
    det = np.array([355, 370, 722])
    m = match_rpeaks(det, ref, fs, tolerance_ms=100.0)
    assert m.tp == 2
    assert m.fp == 1
    assert m.fn == 1


def test_heart_rate_handles_insufficient_and_anomalous_peaks():
    fs = 360.0
    hr0 = compute_heart_rate(np.array([]), fs)
    hr1 = compute_heart_rate(np.array([100]), fs)
    assert not hr0.valid and np.isnan(hr0.avg_hr_bpm)
    assert not hr1.valid and np.isnan(hr1.avg_hr_bpm)

    # Include an anomalously short RR (0.1 s) and long RR (3.0 s)
    hr_anom = compute_heart_rate(np.array([100, 136, 1216]), fs)
    assert hr_anom.valid
    assert hr_anom.n_anomalous_rr == 2


def test_record_100_reference_detection_and_hr():
    seg = load_ecg_segment("100", start_sec=0.0, duration_sec=60.0)
    det = detect_rpeaks(seg.reference_ecg, seg.fs)
    m = match_rpeaks(det.peaks, seg.beat_samples, seg.fs, tolerance_ms=100.0)
    dm = compute_detection_metrics(m.tp, m.fp, m.fn)
    assert dm.f1 > 0.95

    hr_det = compute_heart_rate(det.peaks, seg.fs)
    hr_ref = compute_heart_rate(seg.beat_samples, seg.fs)
    cmp = compare_heart_rate(hr_det, hr_ref)
    assert cmp.valid
    assert cmp.hr_abs_error_bpm < 2.0


def test_peak_width_filter_rejects_broad_twave_preserves_sharp_rpeak():
    fs = 360.0
    n = int(round(fs * 10.0))
    t = np.arange(n) / fs
    ecg = np.zeros(n, dtype=np.float64)
    true_peaks = []
    for beat_t in np.arange(1.0, 9.5, 1.0):
        true_peaks.append(int(round(beat_t * fs)))
        # Sharp QRS (sigma = 10 ms -> FWHM ~ 23.5 ms) + broad tall T-wave at +330 ms (sigma = 52 ms -> FWHM ~ 122 ms)
        ecg += 1.5 * np.exp(-0.5 * ((t - beat_t) / 0.010) ** 2)
        ecg += 0.85 * np.exp(-0.5 * ((t - (beat_t + 0.33)) / 0.052) ** 2)
    true_peaks_arr = np.asarray(true_peaks, dtype=np.int64)

    det_base = detect_rpeaks(ecg, fs, DetectorConfig(max_peak_width_ms=None))
    det_guarded = detect_rpeaks(ecg, fs, DetectorConfig(max_peak_width_ms=100.0))
    m_base = match_rpeaks(det_base.peaks, true_peaks_arr, fs)
    m_guarded = match_rpeaks(det_guarded.peaks, true_peaks_arr, fs)

    assert m_base.fp >= len(true_peaks_arr) - 1
    assert m_guarded.tp == len(true_peaks_arr)
    assert m_guarded.fp == 0
    assert m_guarded.fn == 0


def test_detector_and_metrics_handle_flat_and_extreme_thresholds():
    fs = 360.0
    flat = np.zeros(int(fs * 5))
    det_flat = detect_rpeaks(flat, fs, DetectorConfig())
    assert len(det_flat.peaks) == 0
    hr_flat = compute_heart_rate(det_flat.peaks, fs)
    assert not hr_flat.valid and np.isnan(hr_flat.avg_hr_bpm)

    ecg, true_peaks = _synthetic_pulse_train(fs=fs, bpm=75.0, duration_s=10.0)
    det_ext = detect_rpeaks(ecg, fs, DetectorConfig(threshold_factor=1.5))
    assert len(det_ext.peaks) == 0
    m_ext = match_rpeaks(det_ext.peaks, true_peaks, fs)
    dm_ext = compute_detection_metrics(m_ext.tp, m_ext.fp, m_ext.fn)
    assert dm_ext.f1 == 0.0 and dm_ext.fn == len(true_peaks)
