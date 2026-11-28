"""Simple, interpretable R-peak detection and one-to-one beat matching."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import signal

from .config import (
    DEFAULT_MATCH_TOLERANCE_MS,
    DEFAULT_MAX_PEAK_WIDTH_MS,
    DEFAULT_PROMINENCE_RATIO,
    DEFAULT_REFRACTORY_MS,
    DEFAULT_THRESHOLD_FACTOR,
)


@dataclass
class DetectorConfig:
    """Unified physical parameters for peak-based R-peak detection."""

    threshold_factor: float = DEFAULT_THRESHOLD_FACTOR
    prominence_ratio: float = DEFAULT_PROMINENCE_RATIO
    refractory_ms: float = DEFAULT_REFRACTORY_MS
    max_peak_width_ms: float | None = DEFAULT_MAX_PEAK_WIDTH_MS
    auto_polarity: bool = True
    match_tolerance_ms: float = DEFAULT_MATCH_TOLERANCE_MS


@dataclass
class RPeakResult:
    """Detected R-peak locations and diagnostic parameters."""

    peaks: np.ndarray
    peak_times_s: np.ndarray
    polarity: int
    height_threshold: float
    prominence_threshold: float
    min_distance_samples: int
    max_width_samples: float | None = None


@dataclass
class MatchResult:
    """One-to-one matching statistics against expert beat annotations."""

    tp: int
    fp: int
    fn: int
    matched_det: np.ndarray
    matched_ref: np.ndarray
    fp_peaks: np.ndarray
    fn_peaks: np.ndarray
    timing_errors_ms: np.ndarray


def detect_rpeaks(
    ecg: np.ndarray,
    fs: float,
    config: DetectorConfig | None = None,
) -> RPeakResult:
    """Detect R-peaks using threshold, prominence, polarity check, and refractory period."""
    if config is None:
        config = DetectorConfig()

    x = np.asarray(ecg, dtype=np.float64)
    if len(x) == 0:
        return RPeakResult(
            peaks=np.empty(0, dtype=np.int64),
            peak_times_s=np.empty(0, dtype=np.float64),
            polarity=1,
            height_threshold=0.0,
            prominence_threshold=0.0,
            min_distance_samples=1,
        )

    x_centered = x - np.median(x)
    polarity = 1
    if config.auto_polarity:
        pos_scale = float(np.percentile(x_centered, 99))
        neg_scale = abs(float(np.percentile(x_centered, 1)))
        if neg_scale > 1.2 * max(pos_scale, 0.0):
            polarity = -1

    x_work = x_centered * polarity
    scale = float(np.percentile(x_work, 99))
    min_dist = max(1, int(round(config.refractory_ms * fs / 1000.0)))
    max_width_samp: float | None = None
    if config.max_peak_width_ms is not None and config.max_peak_width_ms > 0.0:
        max_width_samp = float(config.max_peak_width_ms) * float(fs) / 1000.0

    if not np.isfinite(scale) or scale < 1e-6:
        return RPeakResult(
            peaks=np.empty(0, dtype=np.int64),
            peak_times_s=np.empty(0, dtype=np.float64),
            polarity=polarity,
            height_threshold=0.0,
            prominence_threshold=0.0,
            min_distance_samples=min_dist,
            max_width_samples=max_width_samp,
        )

    height_thr = float(config.threshold_factor) * scale
    prom_thr = float(config.prominence_ratio) * height_thr

    peak_kwargs: dict[str, object] = {
        "height": height_thr,
        "prominence": prom_thr,
        "distance": min_dist,
    }
    if max_width_samp is not None:
        peak_kwargs["width"] = (None, max_width_samp)
        peak_kwargs["rel_height"] = 0.5

    peaks, _ = signal.find_peaks(x_work, **peak_kwargs)
    peaks = np.asarray(peaks, dtype=np.int64)
    return RPeakResult(
        peaks=peaks,
        peak_times_s=peaks.astype(np.float64) / fs,
        polarity=polarity,
        height_threshold=height_thr,
        prominence_threshold=prom_thr,
        min_distance_samples=min_dist,
        max_width_samples=max_width_samp,
    )


def match_rpeaks(
    detected_peaks: np.ndarray,
    reference_peaks: np.ndarray,
    fs: float,
    tolerance_ms: float = DEFAULT_MATCH_TOLERANCE_MS,
) -> MatchResult:
    """Perform strict one-to-one nearest-neighbor matching within ``±tolerance_ms``."""
    det = np.sort(np.asarray(detected_peaks, dtype=np.int64))
    ref = np.sort(np.asarray(reference_peaks, dtype=np.int64))
    tol_samples = int(round(tolerance_ms * fs / 1000.0))

    candidates: list[tuple[int, int, int]] = []
    for i, d in enumerate(det):
        for j, r in enumerate(ref):
            diff = abs(int(d) - int(r))
            if diff <= tol_samples:
                candidates.append((diff, i, j))
    candidates.sort(key=lambda item: (item[0], item[1], item[2]))

    used_det: set[int] = set()
    used_ref: set[int] = set()
    matched_det_list: list[int] = []
    matched_ref_list: list[int] = []
    errors_ms_list: list[float] = []

    for _, i, j in candidates:
        if i not in used_det and j not in used_ref:
            used_det.add(i)
            used_ref.add(j)
            matched_det_list.append(int(det[i]))
            matched_ref_list.append(int(ref[j]))
            errors_ms_list.append((int(det[i]) - int(ref[j])) * 1000.0 / fs)

    fp_peaks = np.array([det[i] for i in range(len(det)) if i not in used_det], dtype=np.int64)
    fn_peaks = np.array([ref[j] for j in range(len(ref)) if j not in used_ref], dtype=np.int64)

    return MatchResult(
        tp=len(matched_det_list),
        fp=len(fp_peaks),
        fn=len(fn_peaks),
        matched_det=np.asarray(matched_det_list, dtype=np.int64),
        matched_ref=np.asarray(matched_ref_list, dtype=np.int64),
        fp_peaks=fp_peaks,
        fn_peaks=fn_peaks,
        timing_errors_ms=np.asarray(errors_ms_list, dtype=np.float64),
    )
