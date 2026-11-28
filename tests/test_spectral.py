"""Tests for windowed FFT spectral estimation and amplitude normalization."""

from __future__ import annotations

import numpy as np

from src.spectral import compute_band_energy, compute_fft_spectrum


def test_fft_frequency_and_amplitude_accuracy():
    fs = 360.0
    n = int(fs * 10)
    t = np.arange(n) / fs
    x = 0.5 * np.sin(2.0 * np.pi * 50.0 * t) + 0.25 * np.sin(2.0 * np.pi * 12.0 * t)

    spec = compute_fft_spectrum(x, fs, window="hann")
    peak_idx = int(np.argmax(spec.magnitude))
    assert abs(spec.freqs_hz[peak_idx] - 50.0) < 0.05
    assert abs(spec.magnitude[peak_idx] - 0.5) < 0.02

    e_50 = compute_band_energy(spec, 49.0, 51.0)
    e_12 = compute_band_energy(spec, 11.0, 13.0)
    e_empty = compute_band_energy(spec, 80.0, 90.0)
    assert e_50 > e_12 > e_empty
    assert e_empty < 1e-6
