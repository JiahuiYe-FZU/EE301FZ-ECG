"""Tests for ECG noise simulation, SNR calibration, and seed reproducibility."""

from __future__ import annotations

import numpy as np
import pytest

from src.metrics import compute_snr_db
from src.noise import (
    NoiseConfig,
    add_noise,
    generate_baseline_wander,
    generate_high_freq_noise,
    generate_powerline_interference,
)
from src.spectral import compute_fft_spectrum


def _dummy_ecg(n: int = 360 * 20, fs: float = 360.0) -> np.ndarray:
    t = np.arange(n) / fs
    return 0.6 * np.sin(2.0 * np.pi * 1.2 * t) + 0.3 * np.sin(2.0 * np.pi * 8.0 * t)


def test_individual_noise_spectral_peaks():
    fs = 360.0
    n = int(fs * 20)
    bw = generate_baseline_wander(n, fs, freq_hz=0.25, amplitude=0.4)
    pli50 = generate_powerline_interference(n, fs, freq_hz=50.0, amplitude=0.2)
    pli60 = generate_powerline_interference(n, fs, freq_hz=60.0, amplitude=0.2)
    hf = generate_high_freq_noise(n, fs, band_hz=(60.0, 150.0), amplitude=0.15, seed=42)

    s_bw = compute_fft_spectrum(bw, fs)
    s_50 = compute_fft_spectrum(pli50, fs)
    s_60 = compute_fft_spectrum(pli60, fs)
    s_hf = compute_fft_spectrum(hf, fs)

    assert abs(s_bw.freqs_hz[np.argmax(s_bw.magnitude)] - 0.25) < 0.1
    assert abs(s_50.freqs_hz[np.argmax(s_50.magnitude)] - 50.0) < 0.1
    assert abs(s_60.freqs_hz[np.argmax(s_60.magnitude)] - 60.0) < 0.1
    hf_peak_freq = s_hf.freqs_hz[np.argmax(s_hf.magnitude)]
    assert 60.0 <= hf_peak_freq <= 150.0


@pytest.mark.parametrize("target_snr", [20.0, 10.0, 5.0, 0.0])
def test_target_snr_accuracy(target_snr: float):
    fs = 360.0
    ref = _dummy_ecg()
    cfg = NoiseConfig(enable_bw=True, enable_pli=True, enable_hf=True, target_snr_db=target_snr, seed=42)
    res = add_noise(ref, fs, cfg)
    measured = compute_snr_db(ref, res.noisy_ecg)
    assert abs(res.actual_input_snr_db - target_snr) < 1e-6
    assert abs(measured - target_snr) < 1e-6


def test_noise_seed_reproducibility():
    fs = 360.0
    ref = _dummy_ecg()
    cfg1 = NoiseConfig(target_snr_db=5.0, seed=123)
    cfg2 = NoiseConfig(target_snr_db=5.0, seed=123)
    cfg3 = NoiseConfig(target_snr_db=5.0, seed=456)

    r1 = add_noise(ref, fs, cfg1)
    r2 = add_noise(ref, fs, cfg2)
    r3 = add_noise(ref, fs, cfg3)

    assert np.array_equal(r1.noisy_ecg, r2.noisy_ecg)
    assert not np.array_equal(r1.noisy_ecg, r3.noisy_ecg)


def test_no_noise_returns_clean_reference():
    fs = 360.0
    ref = _dummy_ecg()
    res = add_noise(ref, fs, NoiseConfig(enable_bw=False, enable_pli=False, enable_hf=False))
    assert np.array_equal(res.noisy_ecg, ref)
    assert np.isinf(res.actual_input_snr_db)
