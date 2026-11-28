"""Preset demonstration scenarios for the interactive ECG DSP GUI."""

from __future__ import annotations

from dataclasses import dataclass

from src.filters import FilterConfig
from src.noise import NoiseConfig
from src.rpeak_detector import DetectorConfig


@dataclass(frozen=True)
class DemoPreset:
    """Named preset mapping directly to real DSP configurations."""

    name: str
    description: str
    noise_config: NoiseConfig
    filter_config: FilterConfig
    detector_config: DetectorConfig
    use_target_snr: bool


DEMO_PRESETS: dict[str, DemoPreset] = {
    "Clean Reference ECG": DemoPreset(
        name="Clean Reference ECG",
        description="Original MIT-BIH reference signal with no synthetic noise added.",
        noise_config=NoiseConfig(
            enable_bw=False, enable_pli=False, enable_hf=False,
            bw_amp=0.30, pli_amp=0.15, hf_amp=0.10, target_snr_db=None, seed=42,
        ),
        filter_config=FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True),
        detector_config=DetectorConfig(),
        use_target_snr=False,
    ),
    "Baseline Wander": DemoPreset(
        name="Baseline Wander",
        description="0.25 Hz sinusoidal baseline drift (SNR = 10 dB) removed by High-Pass filter.",
        noise_config=NoiseConfig(
            enable_bw=True, enable_pli=False, enable_hf=False,
            bw_amp=0.40, pli_amp=0.15, hf_amp=0.10, target_snr_db=10.0, seed=42,
        ),
        filter_config=FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True),
        detector_config=DetectorConfig(),
        use_target_snr=True,
    ),
    "Power-line Interference": DemoPreset(
        name="Power-line Interference",
        description="50 Hz sinusoidal interference (SNR = 10 dB) attenuated by Band-Stop / Low-Pass.",
        noise_config=NoiseConfig(
            enable_bw=False, enable_pli=True, enable_hf=False,
            bw_amp=0.30, pli_amp=0.25, hf_amp=0.10, target_snr_db=10.0, seed=42,
        ),
        filter_config=FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True),
        detector_config=DetectorConfig(),
        use_target_snr=True,
    ),
    "High-frequency Noise": DemoPreset(
        name="High-frequency Noise",
        description="60–150 Hz band-limited random noise (SNR = 10 dB) suppressed by Low-Pass filter.",
        noise_config=NoiseConfig(
            enable_bw=False, enable_pli=False, enable_hf=True,
            bw_amp=0.30, pli_amp=0.15, hf_amp=0.20, target_snr_db=10.0, seed=42,
        ),
        filter_config=FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True),
        detector_config=DetectorConfig(),
        use_target_snr=True,
    ),
    "Mixed Noise": DemoPreset(
        name="Mixed Noise",
        description="Combined BW + 50 Hz PLI + HF noise at 10 dB input SNR.",
        noise_config=NoiseConfig(
            enable_bw=True, enable_pli=True, enable_hf=True,
            bw_amp=0.30, pli_amp=0.15, hf_amp=0.10, target_snr_db=10.0, seed=42,
        ),
        filter_config=FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True),
        detector_config=DetectorConfig(),
        use_target_snr=True,
    ),
    "Severe Noise": DemoPreset(
        name="Severe Noise",
        description="Heavy combined BW + 50 Hz PLI + HF noise at 0 dB input SNR.",
        noise_config=NoiseConfig(
            enable_bw=True, enable_pli=True, enable_hf=True,
            bw_amp=0.30, pli_amp=0.15, hf_amp=0.10, target_snr_db=0.0, seed=42,
        ),
        filter_config=FilterConfig(family="fir", enable_hp=True, enable_lp=True, enable_bs=True),
        detector_config=DetectorConfig(),
        use_target_snr=True,
    ),
}
