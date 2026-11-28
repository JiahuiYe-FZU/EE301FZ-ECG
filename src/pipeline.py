"""Unified end-to-end ECG processing pipeline shared by experiments and GUI."""

from __future__ import annotations

from dataclasses import dataclass
import time

import numpy as np

from .data_loader import ECGSegment
from .filters import (
    FilterConfig,
    FrequencyResponse,
    apply_filter_cascade,
    compute_cascade_frequency_response,
)
from .heart_rate import (
    HeartRateComparison,
    HeartRateResult,
    compare_heart_rate,
    compute_heart_rate,
)
from .metrics import (
    DenoisingMetrics,
    DetectionMetrics,
    compute_denoising_metrics,
    compute_detection_metrics,
)
from .noise import NoiseConfig, NoiseResult, add_noise
from .rpeak_detector import DetectorConfig, MatchResult, RPeakResult, detect_rpeaks, match_rpeaks
from .spectral import SpectrumResult, compute_fft_spectrum


@dataclass
class PipelineResult:
    """Complete outputs, spectra, detections, heart rates, and metrics from one run."""

    segment: ECGSegment
    noise_result: NoiseResult
    filtered_ecg: np.ndarray
    filter_stages: dict[str, np.ndarray]
    freq_response: FrequencyResponse
    spec_reference: SpectrumResult
    spec_noisy: SpectrumResult
    spec_filtered: SpectrumResult
    rpeak_reference: RPeakResult
    rpeak_noisy: RPeakResult
    rpeak_filtered: RPeakResult
    match_reference: MatchResult
    match_noisy: MatchResult
    match_filtered: MatchResult
    det_metrics_reference: DetectionMetrics
    det_metrics_noisy: DetectionMetrics
    det_metrics_filtered: DetectionMetrics
    hr_annotation: HeartRateResult
    hr_reference: HeartRateResult
    hr_noisy: HeartRateResult
    hr_filtered: HeartRateResult
    hr_cmp_reference: HeartRateComparison
    hr_cmp_noisy: HeartRateComparison
    hr_cmp_filtered: HeartRateComparison
    denoising_metrics: DenoisingMetrics
    processing_time_ms: float
    filter_time_ms: float


def run_ecg_pipeline(
    segment: ECGSegment,
    noise_config: NoiseConfig | None = None,
    filter_config: FilterConfig | None = None,
    detector_config: DetectorConfig | None = None,
) -> PipelineResult:
    """Execute noise addition, filtering, R-peak detection, HR estimation, and evaluation."""
    if noise_config is None:
        noise_config = NoiseConfig()
    if filter_config is None:
        filter_config = FilterConfig()
    if detector_config is None:
        detector_config = DetectorConfig()

    fs = segment.fs
    ref_ecg = segment.reference_ecg
    noise_res = add_noise(ref_ecg, fs, noise_config)
    noisy_ecg = noise_res.noisy_ecg

    # Timed core processing path (filtering + R-peak detection + HR estimation)
    t0 = time.perf_counter()
    filtered_ecg, stages = apply_filter_cascade(noisy_ecg, fs, filter_config)
    t_filter = (time.perf_counter() - t0) * 1000.0
    rpeak_filt = detect_rpeaks(filtered_ecg, fs, detector_config)
    hr_filt = compute_heart_rate(rpeak_filt.peaks, fs)
    t_total = (time.perf_counter() - t0) * 1000.0

    # Baseline comparisons on original reference and noisy signals
    rpeak_ref = detect_rpeaks(ref_ecg, fs, detector_config)
    rpeak_noisy = detect_rpeaks(noisy_ecg, fs, detector_config)

    tol_ms = detector_config.match_tolerance_ms
    match_ref = match_rpeaks(rpeak_ref.peaks, segment.beat_samples, fs, tolerance_ms=tol_ms)
    match_noisy = match_rpeaks(rpeak_noisy.peaks, segment.beat_samples, fs, tolerance_ms=tol_ms)
    match_filt = match_rpeaks(rpeak_filt.peaks, segment.beat_samples, fs, tolerance_ms=tol_ms)

    det_ref = compute_detection_metrics(match_ref.tp, match_ref.fp, match_ref.fn)
    det_noisy = compute_detection_metrics(match_noisy.tp, match_noisy.fp, match_noisy.fn)
    det_filt = compute_detection_metrics(match_filt.tp, match_filt.fp, match_filt.fn)

    hr_ann = compute_heart_rate(segment.beat_samples, fs)
    hr_ref = compute_heart_rate(rpeak_ref.peaks, fs)
    hr_noisy = compute_heart_rate(rpeak_noisy.peaks, fs)

    hr_cmp_ref = compare_heart_rate(hr_ref, hr_ann)
    hr_cmp_noisy = compare_heart_rate(hr_noisy, hr_ann)
    hr_cmp_filt = compare_heart_rate(hr_filt, hr_ann)

    denoise_metrics = compute_denoising_metrics(ref_ecg, noisy_ecg, filtered_ecg)
    spec_ref = compute_fft_spectrum(ref_ecg, fs, window="hann")
    spec_noisy = compute_fft_spectrum(noisy_ecg, fs, window="hann")
    spec_filt = compute_fft_spectrum(filtered_ecg, fs, window="hann")
    freq_resp = compute_cascade_frequency_response(fs, filter_config)

    return PipelineResult(
        segment=segment,
        noise_result=noise_res,
        filtered_ecg=filtered_ecg,
        filter_stages=stages,
        freq_response=freq_resp,
        spec_reference=spec_ref,
        spec_noisy=spec_noisy,
        spec_filtered=spec_filt,
        rpeak_reference=rpeak_ref,
        rpeak_noisy=rpeak_noisy,
        rpeak_filtered=rpeak_filt,
        match_reference=match_ref,
        match_noisy=match_noisy,
        match_filtered=match_filt,
        det_metrics_reference=det_ref,
        det_metrics_noisy=det_noisy,
        det_metrics_filtered=det_filt,
        hr_annotation=hr_ann,
        hr_reference=hr_ref,
        hr_noisy=hr_noisy,
        hr_filtered=hr_filt,
        hr_cmp_reference=hr_cmp_ref,
        hr_cmp_noisy=hr_cmp_noisy,
        hr_cmp_filtered=hr_cmp_filt,
        denoising_metrics=denoise_metrics,
        processing_time_ms=t_total,
        filter_time_ms=t_filter,
    )
