"""Windowed single-sided FFT spectral analysis for ECG signals and noise."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy import signal


@dataclass
class SpectrumResult:
    """Single-sided amplitude spectrum of a real discrete-time signal."""

    freqs_hz: np.ndarray
    magnitude: np.ndarray
    magnitude_db: np.ndarray
    window_name: str
    coherent_gain: float
    nfft: int


def compute_fft_spectrum(
    x: np.ndarray,
    fs: float,
    window: str = "hann",
    remove_mean: bool = False,
    nfft: Optional[int] = None,
) -> SpectrumResult:
    """Compute amplitude-normalized single-sided FFT spectrum with windowing.

    Normalization divides by (N * coherent_gain) and doubles non-DC/non-Nyquist bins
    so a sine wave of amplitude A produces a spectral peak close to A.
    """
    x_arr = np.asarray(x, dtype=np.float64)
    n = len(x_arr)
    if n == 0:
        raise ValueError("Cannot compute FFT spectrum of an empty signal.")
    if remove_mean:
        x_arr = x_arr - np.mean(x_arr)

    if window in ("rect", "rectangular", "boxcar"):
        win = np.ones(n, dtype=np.float64)
        win_name = "boxcar"
    else:
        win = signal.get_window(window, n, fftbins=True)
        win_name = window

    coherent_gain = float(np.mean(win))
    x_win = x_arr * win
    n_fft = int(nfft) if nfft is not None else n
    if n_fft < n:
        raise ValueError(f"nfft ({n_fft}) must be >= signal length ({n}).")

    spec = np.fft.rfft(x_win, n=n_fft)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / fs)
    mag = np.abs(spec) / (n * coherent_gain)
    if n_fft % 2 == 0:
        if len(mag) > 2:
            mag[1:-1] *= 2.0
    else:
        if len(mag) > 1:
            mag[1:] *= 2.0

    mag_db = 20.0 * np.log10(np.maximum(mag, 1e-12))
    return SpectrumResult(
        freqs_hz=freqs,
        magnitude=mag,
        magnitude_db=mag_db,
        window_name=win_name,
        coherent_gain=coherent_gain,
        nfft=n_fft,
    )


def extract_band(
    spectrum: SpectrumResult,
    f_low: float,
    f_high: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Return frequencies and linear magnitudes inside [f_low, f_high]."""
    mask = (spectrum.freqs_hz >= f_low) & (spectrum.freqs_hz <= f_high)
    return spectrum.freqs_hz[mask], spectrum.magnitude[mask]


def compute_band_energy(
    spectrum: SpectrumResult,
    f_low: float,
    f_high: float,
) -> float:
    """Compute sum of squared coherent-gain-normalized single-sided amplitude bins in [f_low, f_high] Hz (mV^2)."""
    _, mag = extract_band(spectrum, f_low, f_high)
    return float(np.sum(mag ** 2))
