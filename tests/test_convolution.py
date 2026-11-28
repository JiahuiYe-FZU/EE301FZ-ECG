"""Tests for time-domain direct convolution and zero-padded FFT frequency-domain convolution."""

from __future__ import annotations

import numpy as np
import pytest

from src.convolution import (
    compare_time_freq_convolution,
    convolve_circular_unpadded,
    convolve_freq_domain,
    convolve_time_domain,
)
from src.data_loader import load_ecg_segment
from src.filters import design_fir_lowpass


@pytest.mark.parametrize("mode", ["full", "causal", "same"])
def test_time_and_freq_convolution_equivalence_modes(mode: str):
    rng = np.random.default_rng(7)
    x = rng.standard_normal(512)
    h = design_fir_lowpass(fs=360.0, cutoff_hz=40.0, numtaps=101)

    y_time = convolve_time_domain(x, h, mode=mode)
    y_freq = convolve_freq_domain(x, h, mode=mode)
    assert len(y_time) == len(y_freq)
    assert np.max(np.abs(y_time - y_freq)) < 1e-11
    assert np.mean((y_time - y_freq) ** 2) < 1e-22

    if mode == "full":
        y_np = np.convolve(x, h, mode="full")
        assert np.max(np.abs(y_time - y_np)) < 1e-12


def test_time_vs_freq_convolution_on_real_ecg_record_100():
    seg = load_ecg_segment("100", start_sec=0.0, duration_sec=20.0)
    h = design_fir_lowpass(fs=seg.fs, cutoff_hz=40.0, numtaps=101)
    cmp_res = compare_time_freq_convolution(seg.reference_ecg, h, mode="same", n_repeats=2)
    assert cmp_res.max_abs_error < 1e-11
    assert cmp_res.mse < 1e-22
    assert cmp_res.delay_samples == 50
    assert cmp_res.nfft >= len(seg.reference_ecg) + len(h) - 1


def test_unpadded_circular_convolution_introduces_aliasing():
    x = np.zeros(256)
    x[-10:] = 1.0  # Energy near signal end wraps around without zero padding
    h = np.ones(31) / 31.0
    y_linear_causal = convolve_time_domain(x, h, mode="causal")
    y_circular = convolve_circular_unpadded(x, h)
    # Beginning samples should be zero in causal linear convolution, non-zero in unpadded circular
    assert np.max(np.abs(y_linear_causal[:20])) < 1e-12
    assert np.max(np.abs(y_circular[:20])) > 0.1
