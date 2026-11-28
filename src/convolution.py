"""Explicit time-domain direct convolution and zero-padded FFT frequency-domain convolution."""

from __future__ import annotations

from dataclasses import dataclass
import time

import numpy as np


@dataclass
class ConvolutionComparison:
    """Comparison summary between time-domain and frequency-domain linear convolution."""

    y_time: np.ndarray
    y_freq: np.ndarray
    error: np.ndarray
    max_abs_error: float
    mse: float
    time_domain_ms: float
    freq_domain_ms: float
    speedup: float
    delay_samples: int
    nfft: int
    mode: str


def _slice_output(y_full: np.ndarray, n_sig: int, n_kernel: int, mode: str) -> np.ndarray:
    """Align and slice full linear convolution output consistently across domains."""
    if mode == "full":
        return y_full
    if mode == "causal":
        return y_full[:n_sig]
    if mode == "same":
        delay = (n_kernel - 1) // 2
        return y_full[delay : delay + n_sig]
    raise ValueError(f"Unsupported convolution mode '{mode}'. Use 'full', 'causal', or 'same'.")


def convolve_time_domain(x: np.ndarray, h: np.ndarray, mode: str = "same") -> np.ndarray:
    """Compute exact 1D linear convolution directly in the time domain.

    Implements y_full[n] = sum_{m=0}^{M-1} h[m] * x[n - m] with explicit zero-boundary
    assumptions outside x[0..N-1].
    """
    x_arr = np.asarray(x, dtype=np.float64)
    h_arr = np.asarray(h, dtype=np.float64)
    n_sig = len(x_arr)
    n_kernel = len(h_arr)
    if n_sig == 0 or n_kernel == 0:
        raise ValueError("Input signal and impulse response must be non-empty.")

    full_len = n_sig + n_kernel - 1
    y_full = np.zeros(full_len, dtype=np.float64)
    for m in range(n_kernel):
        if h_arr[m] != 0.0:
            y_full[m : m + n_sig] += h_arr[m] * x_arr
    return _slice_output(y_full, n_sig, n_kernel, mode)


def convolve_freq_domain(
    x: np.ndarray,
    h: np.ndarray,
    mode: str = "same",
    use_power_of_two: bool = True,
) -> np.ndarray:
    """Compute exact 1D linear convolution via zero-padded FFT multiplication.

    Pads both x and h to nfft >= len(x) + len(h) - 1 so circular convolution
    equals linear convolution with zero time-domain aliasing.
    """
    x_arr = np.asarray(x, dtype=np.float64)
    h_arr = np.asarray(h, dtype=np.float64)
    n_sig = len(x_arr)
    n_kernel = len(h_arr)
    if n_sig == 0 or n_kernel == 0:
        raise ValueError("Input signal and impulse response must be non-empty.")

    full_len = n_sig + n_kernel - 1
    if use_power_of_two:
        nfft = 1 << int(np.ceil(np.log2(full_len)))
    else:
        nfft = full_len

    X = np.fft.rfft(x_arr, n=nfft)
    H = np.fft.rfft(h_arr, n=nfft)
    y_full = np.fft.irfft(X * H, n=nfft)[:full_len]
    return _slice_output(y_full, n_sig, n_kernel, mode)


def convolve_circular_unpadded(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    """Compute unpadded N-point circular convolution to illustrate wrap-around aliasing."""
    x_arr = np.asarray(x, dtype=np.float64)
    h_arr = np.asarray(h, dtype=np.float64)
    n_sig = len(x_arr)
    if len(h_arr) > n_sig:
        raise ValueError("Signal length must be >= filter length for N-point circular convolution.")
    h_pad = np.zeros(n_sig, dtype=np.float64)
    h_pad[: len(h_arr)] = h_arr
    return np.fft.irfft(np.fft.rfft(x_arr, n=n_sig) * np.fft.rfft(h_pad, n=n_sig), n=n_sig)


def compare_time_freq_convolution(
    x: np.ndarray,
    h: np.ndarray,
    mode: str = "same",
    n_repeats: int = 5,
    use_power_of_two: bool = True,
) -> ConvolutionComparison:
    """Verify numerical equivalence and benchmark runtime of time vs. FFT convolution."""
    x_arr = np.asarray(x, dtype=np.float64)
    h_arr = np.asarray(h, dtype=np.float64)
    full_len = len(x_arr) + len(h_arr) - 1
    nfft = (1 << int(np.ceil(np.log2(full_len)))) if use_power_of_two else full_len

    # Warm-up run
    y_time = convolve_time_domain(x_arr, h_arr, mode=mode)
    y_freq = convolve_freq_domain(x_arr, h_arr, mode=mode, use_power_of_two=use_power_of_two)

    t0 = time.perf_counter()
    for _ in range(n_repeats):
        y_time = convolve_time_domain(x_arr, h_arr, mode=mode)
    time_ms = (time.perf_counter() - t0) * 1000.0 / n_repeats

    t1 = time.perf_counter()
    for _ in range(n_repeats):
        y_freq = convolve_freq_domain(x_arr, h_arr, mode=mode, use_power_of_two=use_power_of_two)
    freq_ms = (time.perf_counter() - t1) * 1000.0 / n_repeats

    err = y_time - y_freq
    max_abs = float(np.max(np.abs(err)))
    mse = float(np.mean(err ** 2))
    speedup = time_ms / freq_ms if freq_ms > 0.0 else float("inf")
    delay_samples = (len(h_arr) - 1) // 2

    return ConvolutionComparison(
        y_time=y_time,
        y_freq=y_freq,
        error=err,
        max_abs_error=max_abs,
        mse=mse,
        time_domain_ms=time_ms,
        freq_domain_ms=freq_ms,
        speedup=speedup,
        delay_samples=delay_samples,
        nfft=nfft,
        mode=mode,
    )
