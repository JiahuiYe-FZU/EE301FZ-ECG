"""Tests for HP, LP, BS FIR/IIR filter frequency responses, cascades, and causal delay."""

from __future__ import annotations

import numpy as np

from src.filters import (
    FilterConfig,
    apply_filter_cascade,
    apply_iir_filter,
    compute_cascade_frequency_response,
    design_fir_lowpass,
    design_iir_lowpass,
)
from src.convolution import convolve_time_domain


def _nearest_db(freqs: np.ndarray, mag_db: np.ndarray, target_hz: float) -> float:
    idx = int(np.argmin(np.abs(freqs - target_hz)))
    return float(mag_db[idx])


def test_fir_and_iir_frequency_responses():
    fs = 360.0
    for family in ("fir", "iir"):
        cfg = FilterConfig(family=family, enable_hp=True, enable_lp=True, enable_bs=True)
        resp = compute_cascade_frequency_response(fs, cfg, worN=4096)

        assert _nearest_db(resp.freqs_hz, resp.hp_mag_db, 0.20) < -15.0
        assert _nearest_db(resp.freqs_hz, resp.hp_mag_db, 10.0) > -0.5

        assert _nearest_db(resp.freqs_hz, resp.lp_mag_db, 10.0) > -0.5
        assert _nearest_db(resp.freqs_hz, resp.lp_mag_db, 80.0) < -25.0

        assert _nearest_db(resp.freqs_hz, resp.bs_mag_db, 50.0) < -35.0
        assert _nearest_db(resp.freqs_hz, resp.bs_mag_db, 10.0) > -0.5
        assert _nearest_db(resp.freqs_hz, resp.bs_mag_db, 70.0) > -0.5

        assert _nearest_db(resp.freqs_hz, resp.cascade_mag_db, 10.0) > -0.5
        assert _nearest_db(resp.freqs_hz, resp.cascade_mag_db, 50.0) < -40.0


def test_single_and_cascade_filtering_outputs():
    fs = 360.0
    t = np.arange(int(fs * 10)) / fs
    x = 1.0 * np.sin(2.0 * np.pi * 10.0 * t) + 0.5 * np.sin(2.0 * np.pi * 0.2 * t) + 0.4 * np.sin(2.0 * np.pi * 50.0 * t)

    for kwargs in (
        {"enable_hp": True, "enable_lp": False, "enable_bs": False},
        {"enable_hp": False, "enable_lp": True, "enable_bs": False},
        {"enable_hp": False, "enable_lp": False, "enable_bs": True},
        {"enable_hp": True, "enable_lp": True, "enable_bs": True},
    ):
        y, _ = apply_filter_cascade(x, fs, FilterConfig(family="fir", **kwargs))
        assert len(y) == len(x)
        assert np.all(np.isfinite(y))


def test_causal_fir_exhibits_expected_group_delay():
    fs = 360.0
    x = np.zeros(1000)
    x[300] = 1.0
    h = design_fir_lowpass(fs=fs, cutoff_hz=40.0, numtaps=101)
    y_causal = convolve_time_domain(x, h, mode="causal")
    y_aligned = convolve_time_domain(x, h, mode="same")
    assert int(np.argmax(y_causal)) == 300 + 50
    assert int(np.argmax(y_aligned)) == 300


def test_zero_phase_iir_actual_response_matches_displayed():
    import pytest

    fs = 360.0
    cfg = FilterConfig(family="iir", enable_hp=True, enable_lp=True, enable_bs=True, causal=False)
    resp = compute_cascade_frequency_response(fs, cfg, worN=8192)
    t = np.arange(int(fs * 20)) / fs
    for f0 in (0.5, 10.0, 40.0, 80.0):
        x = np.sin(2.0 * np.pi * f0 * t)
        y, _ = apply_filter_cascade(x, fs, cfg)
        steady = slice(int(fs * 5), int(fs * 15))
        gain_actual_db = 20.0 * np.log10(
            max(np.sqrt(np.mean(y[steady] ** 2)) / np.sqrt(np.mean(x[steady] ** 2)), 1e-12)
        )
        gain_disp_db = _nearest_db(resp.freqs_hz, resp.cascade_mag_db, f0)
        assert abs(gain_actual_db - gain_disp_db) < 0.5

    sos = design_iir_lowpass(fs, cutoff_hz=40.0, order=3)
    with pytest.raises(ValueError, match="sosfiltfilt"):
        apply_iir_filter(np.zeros(10), sos, zero_phase=True)
