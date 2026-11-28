"""Quantitative evaluation metrics for ECG denoising, R-peak detection, and heart rate."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class DenoisingMetrics:
    """Waveform denoising metrics computed against the practical reference ECG."""

    input_snr_db: float
    output_snr_db: float
    snr_improvement_db: float
    rmse_noisy: float
    rmse_filtered: float


@dataclass
class DetectionMetrics:
    """Beat detection classification metrics."""

    tp: int
    fp: int
    fn: int
    precision: float
    recall: float
    f1: float


def compute_snr_db(reference: np.ndarray, test_signal: np.ndarray) -> float:
    """Compute Signal-to-Noise Ratio in dB relative to ``reference``."""
    ref = np.asarray(reference, dtype=np.float64)
    sig = np.asarray(test_signal, dtype=np.float64)
    err = sig - ref
    p_sig = float(np.mean(ref ** 2))
    p_err = float(np.mean(err ** 2))
    if p_err <= 0.0:
        return float("inf")
    if p_sig <= 0.0:
        return float("-inf")
    return 10.0 * float(np.log10(p_sig / p_err))


def compute_rmse(reference: np.ndarray, test_signal: np.ndarray) -> float:
    """Compute Root Mean Squared Error between ``test_signal`` and ``reference``."""
    ref = np.asarray(reference, dtype=np.float64)
    sig = np.asarray(test_signal, dtype=np.float64)
    return float(np.sqrt(np.mean((sig - ref) ** 2)))


def compute_denoising_metrics(
    reference: np.ndarray,
    noisy: np.ndarray,
    filtered: np.ndarray,
) -> DenoisingMetrics:
    """Compute Input SNR, Output SNR, SNR Improvement, and RMSE before/after filtering."""
    in_snr = compute_snr_db(reference, noisy)
    out_snr = compute_snr_db(reference, filtered)
    if np.isfinite(in_snr) and np.isfinite(out_snr):
        snr_imp = out_snr - in_snr
    elif np.isinf(in_snr) and np.isfinite(out_snr):
        # Clean input reference passed through filter: report negative change relative to inf cleanly as NaN
        snr_imp = float("nan")
    else:
        snr_imp = float("nan")

    return DenoisingMetrics(
        input_snr_db=in_snr,
        output_snr_db=out_snr,
        snr_improvement_db=snr_imp,
        rmse_noisy=compute_rmse(reference, noisy),
        rmse_filtered=compute_rmse(reference, filtered),
    )


def compute_detection_metrics(tp: int, fp: int, fn: int) -> DetectionMetrics:
    """Compute Precision, Recall (Sensitivity), and F1-score safely."""
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0.0 else 0.0
    return DetectionMetrics(
        tp=int(tp),
        fp=int(fp),
        fn=int(fn),
        precision=float(precision),
        recall=float(recall),
        f1=float(f1),
    )


def compute_mae(errors: np.ndarray | list[float]) -> float:
    """Compute Mean Absolute Error over finite entries."""
    arr = np.asarray(errors, dtype=np.float64)
    finite = arr[np.isfinite(arr)]
    if len(finite) == 0:
        return float("nan")
    return float(np.mean(np.abs(finite)))
