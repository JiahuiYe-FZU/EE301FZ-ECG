"""Heart rate estimation from RR intervals (HR = 60 / RR) and reference comparison.

Note: Calculated heart rate values are strictly for educational signal-processing
analysis and must NOT be used for medical diagnosis.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .config import MAX_RR_SEC, MIN_RR_SEC


@dataclass
class HeartRateResult:
    """RR-interval and heart rate summary from R-peak sample indices."""

    valid: bool
    num_peaks: int
    rr_intervals_s: np.ndarray
    inst_hr_bpm: np.ndarray
    hr_times_s: np.ndarray
    avg_hr_bpm: float
    mean_inst_hr_bpm: float
    std_inst_hr_bpm: float
    n_anomalous_rr: int
    warning_msg: str


@dataclass
class HeartRateComparison:
    """Comparison between detected heart rate and annotation-based reference heart rate."""

    valid: bool
    detected_avg_hr_bpm: float
    reference_avg_hr_bpm: float
    hr_error_bpm: float
    hr_abs_error_bpm: float
    inst_hr_mae_bpm: float


def compute_heart_rate(
    peaks: np.ndarray,
    fs: float,
    min_rr_s: float = MIN_RR_SEC,
    max_rr_s: float = MAX_RR_SEC,
) -> HeartRateResult:
    """Compute RR intervals, instantaneous heart rate, and average heart rate."""
    peak_arr = np.sort(np.asarray(peaks, dtype=np.int64))
    n_peaks = len(peak_arr)
    if n_peaks < 2:
        return HeartRateResult(
            valid=False,
            num_peaks=n_peaks,
            rr_intervals_s=np.empty(0, dtype=np.float64),
            inst_hr_bpm=np.empty(0, dtype=np.float64),
            hr_times_s=np.empty(0, dtype=np.float64),
            avg_hr_bpm=float("nan"),
            mean_inst_hr_bpm=float("nan"),
            std_inst_hr_bpm=float("nan"),
            n_anomalous_rr=0,
            warning_msg="Insufficient peaks (< 2) to compute RR intervals.",
        )

    rr_s = np.diff(peak_arr).astype(np.float64) / float(fs)
    valid_mask = rr_s > 0.0
    if not np.all(valid_mask):
        rr_s = rr_s[valid_mask]
        if len(rr_s) == 0:
            return HeartRateResult(
                valid=False,
                num_peaks=n_peaks,
                rr_intervals_s=np.empty(0, dtype=np.float64),
                inst_hr_bpm=np.empty(0, dtype=np.float64),
                hr_times_s=np.empty(0, dtype=np.float64),
                avg_hr_bpm=float("nan"),
                mean_inst_hr_bpm=float("nan"),
                std_inst_hr_bpm=float("nan"),
                n_anomalous_rr=0,
                warning_msg="All RR intervals are non-positive.",
            )

    inst_hr = 60.0 / rr_s
    hr_times = ((peak_arr[:-1] + peak_arr[1:]) / (2.0 * float(fs)))[valid_mask]
    anomalous_mask = (rr_s < min_rr_s) | (rr_s > max_rr_s)
    n_anomalous = int(np.sum(anomalous_mask))

    mean_rr = float(np.mean(rr_s))
    avg_hr = 60.0 / mean_rr if mean_rr > 0.0 else float("nan")
    mean_inst = float(np.mean(inst_hr))
    std_inst = float(np.std(inst_hr))

    warning_msg = ""
    if n_anomalous > 0:
        warning_msg = (
            f"{n_anomalous} RR interval(s) outside [{min_rr_s:.2f}, {max_rr_s:.2f}] s."
        )

    return HeartRateResult(
        valid=True,
        num_peaks=n_peaks,
        rr_intervals_s=rr_s,
        inst_hr_bpm=inst_hr,
        hr_times_s=hr_times,
        avg_hr_bpm=avg_hr,
        mean_inst_hr_bpm=mean_inst,
        std_inst_hr_bpm=std_inst,
        n_anomalous_rr=n_anomalous,
        warning_msg=warning_msg,
    )


def compare_heart_rate(
    detected_hr: HeartRateResult,
    reference_hr: HeartRateResult,
) -> HeartRateComparison:
    """Compare detected heart rate against expert-annotation reference heart rate."""
    if not (detected_hr.valid and reference_hr.valid):
        return HeartRateComparison(
            valid=False,
            detected_avg_hr_bpm=detected_hr.avg_hr_bpm,
            reference_avg_hr_bpm=reference_hr.avg_hr_bpm,
            hr_error_bpm=float("nan"),
            hr_abs_error_bpm=float("nan"),
            inst_hr_mae_bpm=float("nan"),
        )

    hr_err = detected_hr.avg_hr_bpm - reference_hr.avg_hr_bpm
    hr_abs_err = abs(hr_err)

    # Interpolate instantaneous HR onto reference beat-interval timestamps over overlapping span
    t_min = max(float(detected_hr.hr_times_s[0]), float(reference_hr.hr_times_s[0]))
    t_max = min(float(detected_hr.hr_times_s[-1]), float(reference_hr.hr_times_s[-1]))
    ref_mask = (reference_hr.hr_times_s >= t_min) & (reference_hr.hr_times_s <= t_max)
    if np.any(ref_mask) and len(detected_hr.hr_times_s) >= 1:
        interp_det = np.interp(
            reference_hr.hr_times_s[ref_mask],
            detected_hr.hr_times_s,
            detected_hr.inst_hr_bpm,
        )
        inst_mae = float(np.mean(np.abs(interp_det - reference_hr.inst_hr_bpm[ref_mask])))
    else:
        inst_mae = hr_abs_err

    return HeartRateComparison(
        valid=True,
        detected_avg_hr_bpm=detected_hr.avg_hr_bpm,
        reference_avg_hr_bpm=reference_hr.avg_hr_bpm,
        hr_error_bpm=hr_err,
        hr_abs_error_bpm=hr_abs_err,
        inst_hr_mae_bpm=inst_mae,
    )
