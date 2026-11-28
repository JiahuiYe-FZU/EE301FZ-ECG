"""ECG noise simulation module: baseline wander, power-line interference, high-frequency noise."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

import numpy as np
from scipy import signal

from .config import (
    DEFAULT_BW_AMP_MV,
    DEFAULT_BW_FREQ_HZ,
    DEFAULT_HF_AMP_MV,
    DEFAULT_HF_BAND_HZ,
    DEFAULT_PLI_AMP_MV,
    DEFAULT_PLI_FREQ_HZ,
    DEFAULT_SEED,
)


@dataclass
class NoiseConfig:
    """Configuration for controllable synthetic ECG noise addition."""

    enable_bw: bool = True
    enable_pli: bool = True
    enable_hf: bool = True
    bw_amp: float = DEFAULT_BW_AMP_MV
    pli_amp: float = DEFAULT_PLI_AMP_MV
    hf_amp: float = DEFAULT_HF_AMP_MV
    bw_freq_hz: float = DEFAULT_BW_FREQ_HZ
    pli_freq_hz: float = DEFAULT_PLI_FREQ_HZ
    hf_band_hz: tuple[float, float] = DEFAULT_HF_BAND_HZ
    target_snr_db: Optional[float] = None
    seed: int = DEFAULT_SEED


@dataclass
class NoiseResult:
    """Decomposed noise components and resulting noisy ECG signal."""

    reference_ecg: np.ndarray
    bw_noise: np.ndarray
    pli_noise: np.ndarray
    hf_noise: np.ndarray
    total_noise: np.ndarray
    noisy_ecg: np.ndarray
    actual_input_snr_db: float
    seed: int
    config: NoiseConfig


def generate_baseline_wander(
    n_samples: int,
    fs: float,
    freq_hz: float = DEFAULT_BW_FREQ_HZ,
    amplitude: float = DEFAULT_BW_AMP_MV,
    phase_rad: float = 0.0,
) -> np.ndarray:
    """Generate low-frequency sinusoidal baseline wander."""
    if freq_hz <= 0.0 or freq_hz >= fs / 2.0:
        raise ValueError(f"Baseline wander frequency {freq_hz} Hz must be in (0, {fs / 2.0})")
    t = np.arange(n_samples, dtype=np.float64) / fs
    return float(amplitude) * np.sin(2.0 * np.pi * freq_hz * t + phase_rad)


def generate_powerline_interference(
    n_samples: int,
    fs: float,
    freq_hz: float = DEFAULT_PLI_FREQ_HZ,
    amplitude: float = DEFAULT_PLI_AMP_MV,
    phase_rad: float = 0.0,
) -> np.ndarray:
    """Generate sinusoidal power-line interference (50 Hz default, 60 Hz optional)."""
    if freq_hz <= 0.0 or freq_hz >= fs / 2.0:
        raise ValueError(f"Power-line frequency {freq_hz} Hz must be in (0, {fs / 2.0})")
    t = np.arange(n_samples, dtype=np.float64) / fs
    return float(amplitude) * np.sin(2.0 * np.pi * freq_hz * t + phase_rad)


def generate_high_freq_noise(
    n_samples: int,
    fs: float,
    band_hz: tuple[float, float] = DEFAULT_HF_BAND_HZ,
    amplitude: float = DEFAULT_HF_AMP_MV,
    rng: Optional[np.random.Generator] = None,
    seed: int = DEFAULT_SEED,
) -> np.ndarray:
    """Generate band-limited high-frequency random noise scaled to RMS ``amplitude``."""
    low_hz, high_hz = float(band_hz[0]), float(band_hz[1])
    nyq = fs / 2.0
    if not (0.0 < low_hz < high_hz < nyq):
        raise ValueError(
            f"High-frequency noise band {band_hz} Hz must satisfy 0 < low < high < {nyq} Hz"
        )
    if rng is None:
        rng = np.random.default_rng(seed)
    white = rng.standard_normal(n_samples)
    sos = signal.butter(4, [low_hz, high_hz], btype="bandpass", fs=fs, output="sos")
    hf = signal.sosfiltfilt(sos, white)
    rms = float(np.sqrt(np.mean(hf ** 2)))
    if rms > 0.0:
        hf = hf * (float(amplitude) / rms)
    return hf


def _compute_snr_db(reference: np.ndarray, noise: np.ndarray) -> float:
    p_sig = float(np.mean(reference ** 2))
    p_noise = float(np.mean(noise ** 2))
    if p_noise <= 0.0:
        return float("inf")
    if p_sig <= 0.0:
        return float("-inf")
    return 10.0 * float(np.log10(p_sig / p_noise))


def add_noise(
    reference_ecg: np.ndarray,
    fs: float,
    config: Optional[NoiseConfig] = None,
) -> NoiseResult:
    """Add individual or combined noise to a reference ECG signal.

    When ``config.target_snr_db`` is provided and at least one noise source is enabled
    with non-zero amplitude, all active noise components are scaled proportionally so
    that the resulting input SNR matches ``target_snr_db`` accurately.
    """
    if config is None:
        config = NoiseConfig()
    ref = np.asarray(reference_ecg, dtype=np.float64)
    n = len(ref)
    rng = np.random.default_rng(config.seed)

    bw = (
        generate_baseline_wander(n, fs, freq_hz=config.bw_freq_hz, amplitude=config.bw_amp)
        if config.enable_bw
        else np.zeros(n, dtype=np.float64)
    )
    pli = (
        generate_powerline_interference(n, fs, freq_hz=config.pli_freq_hz, amplitude=config.pli_amp)
        if config.enable_pli
        else np.zeros(n, dtype=np.float64)
    )
    hf = (
        generate_high_freq_noise(n, fs, band_hz=config.hf_band_hz, amplitude=config.hf_amp, rng=rng)
        if config.enable_hf
        else np.zeros(n, dtype=np.float64)
    )

    total = bw + pli + hf
    if config.target_snr_db is not None:
        p_noise = float(np.mean(total ** 2))
        p_sig = float(np.mean(ref ** 2))
        if p_noise > 0.0 and p_sig > 0.0:
            target_ratio = 10.0 ** (float(config.target_snr_db) / 10.0)
            scale = float(np.sqrt(p_sig / (p_noise * target_ratio)))
            bw = bw * scale
            pli = pli * scale
            hf = hf * scale
            total = bw + pli + hf

    noisy = ref + total
    actual_snr = _compute_snr_db(ref, total)
    return NoiseResult(
        reference_ecg=ref,
        bw_noise=bw,
        pli_noise=pli,
        hf_noise=hf,
        total_noise=total,
        noisy_ecg=noisy,
        actual_input_snr_db=actual_snr,
        seed=config.seed,
        config=config,
    )


def save_noise_bundle(path: str | Path, result: NoiseResult, fs: float) -> Path:
    """Save reference, individual noise components, and combined noisy signal as .npz."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        out_path,
        fs=np.array([fs], dtype=np.float64),
        reference_ecg=result.reference_ecg,
        bw_noise=result.bw_noise,
        pli_noise=result.pli_noise,
        hf_noise=result.hf_noise,
        total_noise=result.total_noise,
        noisy_ecg=result.noisy_ecg,
        actual_input_snr_db=np.array([result.actual_input_snr_db], dtype=np.float64),
        seed=np.array([result.seed], dtype=np.int64),
        config_json=np.array([str(asdict(result.config))]),
    )
    return out_path
