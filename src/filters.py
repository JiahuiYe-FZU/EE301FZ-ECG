"""Classical digital filters (FIR via convolution and Butterworth IIR) for ECG denoising."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from scipy import signal

from .config import (
    DEFAULT_BS_CENTER_HZ,
    DEFAULT_BS_HALF_BW_HZ,
    DEFAULT_FIR_BS_TAPS,
    DEFAULT_FIR_HP_TAPS,
    DEFAULT_FIR_LP_TAPS,
    DEFAULT_FIR_WINDOW,
    DEFAULT_HP_CUTOFF_HZ,
    DEFAULT_IIR_BS_HALF_BW_HZ,
    DEFAULT_IIR_BS_ORDER,
    DEFAULT_IIR_HP_ORDER,
    DEFAULT_IIR_LP_ORDER,
    DEFAULT_LP_CUTOFF_HZ,
)
from .convolution import convolve_freq_domain, convolve_time_domain

FilterFamily = Literal["fir", "iir"]
ConvMethod = Literal["fft", "time"]


@dataclass
class FilterConfig:
    """Configuration for individual and cascaded ECG filters."""

    family: FilterFamily = "fir"
    enable_hp: bool = True
    enable_lp: bool = True
    enable_bs: bool = True
    hp_cutoff_hz: float = DEFAULT_HP_CUTOFF_HZ
    lp_cutoff_hz: float = DEFAULT_LP_CUTOFF_HZ
    bs_center_hz: float = DEFAULT_BS_CENTER_HZ
    bs_half_bw_hz: float = DEFAULT_BS_HALF_BW_HZ
    hp_taps: int = DEFAULT_FIR_HP_TAPS
    lp_taps: int = DEFAULT_FIR_LP_TAPS
    bs_taps: int = DEFAULT_FIR_BS_TAPS
    fir_window: str = DEFAULT_FIR_WINDOW
    iir_hp_order: int = DEFAULT_IIR_HP_ORDER
    iir_lp_order: int = DEFAULT_IIR_LP_ORDER
    iir_bs_order: int = DEFAULT_IIR_BS_ORDER
    iir_bs_half_bw_hz: float = DEFAULT_IIR_BS_HALF_BW_HZ
    conv_method: ConvMethod = "fft"
    causal: bool = False


@dataclass
class FrequencyResponse:
    """Frequency response container for individual and cascaded filters."""

    freqs_hz: np.ndarray
    hp_mag_db: np.ndarray | None
    lp_mag_db: np.ndarray | None
    bs_mag_db: np.ndarray | None
    cascade_mag_db: np.ndarray
    cascade_phase_rad: np.ndarray


def _ensure_odd_taps(numtaps: int) -> int:
    taps = max(3, int(numtaps))
    return taps if taps % 2 == 1 else taps + 1


def design_fir_highpass(
    fs: float,
    cutoff_hz: float = DEFAULT_HP_CUTOFF_HZ,
    numtaps: int = DEFAULT_FIR_HP_TAPS,
    window: str = DEFAULT_FIR_WINDOW,
) -> np.ndarray:
    """Design a Type-I linear-phase FIR high-pass filter (taps M, even order N = M - 1)."""
    if not (0.0 < cutoff_hz < fs / 2.0):
        raise ValueError(f"HP cutoff {cutoff_hz} Hz must be in (0, {fs / 2.0})")
    taps = _ensure_odd_taps(numtaps)
    return signal.firwin(taps, cutoff_hz, pass_zero="highpass", fs=fs, window=window)


def design_fir_lowpass(
    fs: float,
    cutoff_hz: float = DEFAULT_LP_CUTOFF_HZ,
    numtaps: int = DEFAULT_FIR_LP_TAPS,
    window: str = DEFAULT_FIR_WINDOW,
) -> np.ndarray:
    """Design a Type-I linear-phase FIR low-pass filter (taps M, even order N = M - 1)."""
    if not (0.0 < cutoff_hz < fs / 2.0):
        raise ValueError(f"LP cutoff {cutoff_hz} Hz must be in (0, {fs / 2.0})")
    taps = _ensure_odd_taps(numtaps)
    return signal.firwin(taps, cutoff_hz, pass_zero="lowpass", fs=fs, window=window)


def design_fir_bandstop(
    fs: float,
    center_hz: float = DEFAULT_BS_CENTER_HZ,
    half_bw_hz: float = DEFAULT_BS_HALF_BW_HZ,
    numtaps: int = DEFAULT_FIR_BS_TAPS,
    window: str = DEFAULT_FIR_WINDOW,
) -> np.ndarray:
    """Design a Type-I linear-phase FIR band-stop filter (taps M, even order N = M - 1)."""
    f1 = center_hz - half_bw_hz
    f2 = center_hz + half_bw_hz
    if not (0.0 < f1 < f2 < fs / 2.0):
        raise ValueError(f"Band-stop edges [{f1}, {f2}] Hz must be in (0, {fs / 2.0})")
    taps = _ensure_odd_taps(numtaps)
    return signal.firwin(taps, [f1, f2], pass_zero="bandstop", fs=fs, window=window)


def design_iir_highpass(
    fs: float,
    cutoff_hz: float = DEFAULT_HP_CUTOFF_HZ,
    order: int = DEFAULT_IIR_HP_ORDER,
) -> np.ndarray:
    """Design a Butterworth IIR high-pass filter in second-order sections (SOS)."""
    if not (0.0 < cutoff_hz < fs / 2.0):
        raise ValueError(f"HP cutoff {cutoff_hz} Hz must be in (0, {fs / 2.0})")
    return signal.butter(order, cutoff_hz, btype="highpass", fs=fs, output="sos")


def design_iir_lowpass(
    fs: float,
    cutoff_hz: float = DEFAULT_LP_CUTOFF_HZ,
    order: int = DEFAULT_IIR_LP_ORDER,
) -> np.ndarray:
    """Design a Butterworth IIR low-pass filter in second-order sections (SOS)."""
    if not (0.0 < cutoff_hz < fs / 2.0):
        raise ValueError(f"LP cutoff {cutoff_hz} Hz must be in (0, {fs / 2.0})")
    return signal.butter(order, cutoff_hz, btype="lowpass", fs=fs, output="sos")


def design_iir_bandstop(
    fs: float,
    center_hz: float = DEFAULT_BS_CENTER_HZ,
    half_bw_hz: float = DEFAULT_IIR_BS_HALF_BW_HZ,
    order: int = DEFAULT_IIR_BS_ORDER,
) -> np.ndarray:
    """Design a Butterworth IIR band-stop filter in second-order sections (SOS)."""
    f1 = center_hz - half_bw_hz
    f2 = center_hz + half_bw_hz
    if not (0.0 < f1 < f2 < fs / 2.0):
        raise ValueError(f"Band-stop edges [{f1}, {f2}] Hz must be in (0, {fs / 2.0})")
    return signal.butter(order, [f1, f2], btype="bandstop", fs=fs, output="sos")


def apply_fir_filter(
    x: np.ndarray,
    h: np.ndarray,
    method: ConvMethod = "fft",
    causal: bool = False,
) -> np.ndarray:
    """Filter signal x with FIR impulse response h using explicit convolution.

    When ``causal=False`` (default), symmetric reflect padding removes edge transients
    and linear-phase group delay is aligned using ``mode='same'``. When ``causal=True``,
    zero-initial causal convolution is computed so filter delay is directly observable.
    """
    x_arr = np.asarray(x, dtype=np.float64)
    h_arr = np.asarray(h, dtype=np.float64)
    conv_fn = convolve_freq_domain if method == "fft" else convolve_time_domain

    if causal:
        return conv_fn(x_arr, h_arr, mode="causal")

    pad = min((len(h_arr) - 1) // 2, max(0, len(x_arr) - 1))
    if pad > 0:
        x_pad = np.pad(x_arr, pad_width=pad, mode="reflect")
        y_pad = conv_fn(x_pad, h_arr, mode="same")
        return y_pad[pad : pad + len(x_arr)]
    return conv_fn(x_arr, h_arr, mode="same")


def apply_iir_filter(x: np.ndarray, sos: np.ndarray, zero_phase: bool = True) -> np.ndarray:
    """Filter signal x with Butterworth IIR SOS coefficients.

    When ``zero_phase=True``, ``scipy.signal.sosfiltfilt`` applies forward-backward
    filtering, yielding zero phase distortion and effective magnitude ``|H(f)|^2``
    (-6.02 dB at -3 dB single-pass cutoffs).
    """
    x_arr = np.asarray(x, dtype=np.float64)
    if zero_phase:
        min_pad_len = 3 * (2 * sos.shape[0] + 1)
        if len(x_arr) <= min_pad_len:
            raise ValueError(
                f"Signal length ({len(x_arr)}) must be > {min_pad_len} samples for zero-phase sosfiltfilt."
            )
        return signal.sosfiltfilt(sos, x_arr)
    return signal.sosfilt(sos, x_arr)


def apply_filter_cascade(
    x: np.ndarray,
    fs: float,
    config: FilterConfig | None = None,
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Apply enabled HP, LP, and BS filters in cascade and return filtered signal + stages."""
    if config is None:
        config = FilterConfig()
    y = np.asarray(x, dtype=np.float64).copy()
    stages: dict[str, np.ndarray] = {}

    if config.family == "fir":
        if config.enable_hp:
            h_hp = design_fir_highpass(fs, config.hp_cutoff_hz, config.hp_taps, config.fir_window)
            stages["hp"] = h_hp
            y = apply_fir_filter(y, h_hp, method=config.conv_method, causal=config.causal)
        if config.enable_lp:
            h_lp = design_fir_lowpass(fs, config.lp_cutoff_hz, config.lp_taps, config.fir_window)
            stages["lp"] = h_lp
            y = apply_fir_filter(y, h_lp, method=config.conv_method, causal=config.causal)
        if config.enable_bs:
            h_bs = design_fir_bandstop(
                fs, config.bs_center_hz, config.bs_half_bw_hz, config.bs_taps, config.fir_window
            )
            stages["bs"] = h_bs
            y = apply_fir_filter(y, h_bs, method=config.conv_method, causal=config.causal)
    elif config.family == "iir":
        zero_phase = not config.causal
        if config.enable_hp:
            sos_hp = design_iir_highpass(fs, config.hp_cutoff_hz, config.iir_hp_order)
            stages["hp"] = sos_hp
            y = apply_iir_filter(y, sos_hp, zero_phase=zero_phase)
        if config.enable_lp:
            sos_lp = design_iir_lowpass(fs, config.lp_cutoff_hz, config.iir_lp_order)
            stages["lp"] = sos_lp
            y = apply_iir_filter(y, sos_lp, zero_phase=zero_phase)
        if config.enable_bs:
            sos_bs = design_iir_bandstop(
                fs, config.bs_center_hz, config.iir_bs_half_bw_hz, config.iir_bs_order
            )
            stages["bs"] = sos_bs
            y = apply_iir_filter(y, sos_bs, zero_phase=zero_phase)
    else:
        raise ValueError(f"Unknown filter family '{config.family}'. Expected 'fir' or 'iir'.")

    return y, stages


def _stage_freq_response(
    fs: float,
    coeffs: np.ndarray,
    family: FilterFamily,
    worN: int,
    iir_zero_phase: bool,
) -> tuple[np.ndarray, np.ndarray]:
    if family == "fir":
        freqs, h_resp = signal.freqz(coeffs, 1.0, worN=worN, fs=fs)
        return freqs, h_resp
    freqs, h_resp = signal.sosfreqz(coeffs, worN=worN, fs=fs)
    if iir_zero_phase:
        # sosfiltfilt applies H(z) forward and backward => effective response is |H(f)|^2
        h_resp = np.abs(h_resp) ** 2 + 0j
    return freqs, h_resp


def _to_db(h_resp: np.ndarray) -> np.ndarray:
    return 20.0 * np.log10(np.maximum(np.abs(h_resp), 1e-12))


def compute_cascade_frequency_response(
    fs: float,
    config: FilterConfig | None = None,
    worN: int = 8192,
) -> FrequencyResponse:
    """Compute magnitude (dB) and phase responses for active stages and cascade.

    For zero-phase IIR (``sosfiltfilt``), each stage response reflects ``|H(f)|^2``
    to match the actual bidirectional filtering magnitude.
    """
    if config is None:
        config = FilterConfig()
    freqs = np.linspace(0.0, fs / 2.0, worN, endpoint=False)
    iir_zp = (config.family == "iir") and (not config.causal)

    cascade_h = np.ones(worN, dtype=np.complex128)
    hp_db = None
    lp_db = None
    bs_db = None

    if config.enable_hp:
        c = (
            design_fir_highpass(fs, config.hp_cutoff_hz, config.hp_taps, config.fir_window)
            if config.family == "fir"
            else design_iir_highpass(fs, config.hp_cutoff_hz, config.iir_hp_order)
        )
        freqs, h = _stage_freq_response(fs, c, config.family, worN, iir_zp)
        hp_db = _to_db(h)
        cascade_h *= h

    if config.enable_lp:
        c = (
            design_fir_lowpass(fs, config.lp_cutoff_hz, config.lp_taps, config.fir_window)
            if config.family == "fir"
            else design_iir_lowpass(fs, config.lp_cutoff_hz, config.iir_lp_order)
        )
        freqs, h = _stage_freq_response(fs, c, config.family, worN, iir_zp)
        lp_db = _to_db(h)
        cascade_h *= h

    if config.enable_bs:
        c = (
            design_fir_bandstop(
                fs, config.bs_center_hz, config.bs_half_bw_hz, config.bs_taps, config.fir_window
            )
            if config.family == "fir"
            else design_iir_bandstop(
                fs, config.bs_center_hz, config.iir_bs_half_bw_hz, config.iir_bs_order
            )
        )
        freqs, h = _stage_freq_response(fs, c, config.family, worN, iir_zp)
        bs_db = _to_db(h)
        cascade_h *= h

    return FrequencyResponse(
        freqs_hz=freqs,
        hp_mag_db=hp_db,
        lp_mag_db=lp_db,
        bs_mag_db=bs_db,
        cascade_mag_db=_to_db(cascade_h),
        cascade_phase_rad=np.unwrap(np.angle(cascade_h)),
    )
