# EE301FZ-ECG — ECG Signal Processing Lab

**ECG Denoising and Heart Rate Detection Using Classical Digital Signal Processing Techniques**  
*EE301FZ Signals and Systems Group Project (Topic 5)*

> **Educational Use Disclaimer**: This software and repository are designed strictly for **undergraduate Signals and Systems coursework and educational demonstration** using **pre-recorded MIT-BIH Arrhythmia Database playback**. It is **NOT** a real-time human ECG acquisition system and **NOT** intended for medical, clinical, or diagnostic use.

---

## Download and Run (Windows x64 Standalone)

No Python installation, external libraries, environment variables, or internet connection are required to run the desktop application.

- **Latest Release**: [**ECG Signal Processing Lab v1.0.0**](https://github.com/JiahuiYe-FZU/EE301FZ-ECG/releases/tag/v1.0.0)
- **Download Archive**: `EE301FZ_ECG_Windows_x64_v1.0.0.zip` (available in the [v1.0.0 Release Assets](https://github.com/JiahuiYe-FZU/EE301FZ-ECG/releases/tag/v1.0.0))

### Quick Start
1. Download `EE301FZ_ECG_Windows_x64_v1.0.0.zip` from the Releases page and extract the full archive to any directory.
2. Open the extracted `ECG_Signal_Processing_Lab\` folder (keep `ECG_Signal_Processing_Lab.exe` alongside its `_internal\` directory).
3. Double-click **`ECG_Signal_Processing_Lab.exe`** to launch the GUI immediately.

---

## GUI Preview

![ECG Signal Processing Lab GUI](assets/gui_preview.png)

*Classic three-column interactive workspace: parameter & playback controls (left), synchronized original / noisy / filtered ECG waveforms with detected R-peaks and MIT-BIH reference beat markers (center), and single-sided Hann-windowed FFT spectrum, cascade frequency response, and real-time DSP metrics (right).*

---

## Project Overview

Real-world electrocardiogram (ECG) recordings are frequently corrupted by low-frequency baseline wander, 50/60 Hz power-line interference, and broadband high-frequency muscle/electromyographic noise. This project implements a transparent, reproducible, classical Digital Signal Processing (DSP) pipeline in Python—without black-box machine learning—covering synthetic noise injection, linear-phase FIR and Butterworth IIR filtering, explicit time-domain vs. zero-padded FFT convolution, spectral analysis, R-peak detection, and heart rate estimation.

---

## Main Features

- **Offline MIT-BIH Playback**: Bundled playback of 10 MIT-BIH Arrhythmia Database records (`MLII` lead, `360 Hz`) with interactive viewport scrolling (`Start` / `Pause` / `Reset`) and segment selection (`0–30 s`, `0–60 s`, `30–90 s`, `60–120 s`, `120–180 s`).
- **Three Controllable Noise Models**:
  - Baseline Wander (`0.25 Hz` sinusoidal drift)
  - Power-line Interference (`50 Hz` or `60 Hz` sinusoid)
  - Band-limited High-Frequency Noise (`60–150 Hz`)
  - Exact Target SNR scaling (`-5` to `30 dB`) or unscaled additive amplitudes.
- **FIR & IIR Digital Filter Cascades**:
  - Type-I linear-phase Hamming-windowed FIR filters (`HP 1441 taps / order 1440`, `LP 101 taps / order 100`, `BS 301 taps / order 300`) with exact integer group-delay alignment and selectable **FFT** or **Time-Domain** convolution.
  - Zero-phase Butterworth IIR cascades (`sosfiltfilt`, squared magnitude response `|H(f)|^2`).
- **Frequency-Domain Analysis**: Coherent-gain-normalized single-sided Hann-windowed FFT spectra (full `0–180 Hz`, `0–5 Hz` baseline zoom, `45–65 Hz` power-line zoom) and filter cascade magnitude response (`dB`).
- **R-Peak Detection & Heart Rate Estimation**: Amplitude threshold, prominence ratio, refractory period (`250 ms`), automatic QRS polarity check, and a toggleable **`100 ms` Max Peak Width Guard (FWHM)** to reject broad T-waves, plus Average & Instantaneous Heart Rate (`BPM`), Precision, Recall, and F1-score against expert beat annotations.
- **Six One-Click Demo Presets**: `Clean Reference ECG`, `Baseline Wander`, `Power-line Interference`, `High-frequency Noise`, `Mixed Noise`, and `Severe Noise`.

---

## Signal Processing Pipeline

```text
MIT-BIH Recorded ECG (MLII, fs = 360 Hz, DC-centered)
   │
   ▼  Synthetic Noise Injection (BW + PLI + HF, optional Target SNR scaling)
Noisy ECG
   │
   ▼  Digital Filter Cascade (HP -> LP -> BS; Zero-Delay FIR Conv or Zero-Phase IIR)
Filtered ECG ──► Hann-Windowed FFT Spectrum & Cascade Frequency Response
   │
   ▼  R-Peak Detector (Threshold + Prominence + Refractory + 100 ms FWHM Width Guard)
Detected R-Peaks ──► One-to-One Matching (±100 ms) & RR-Interval Heart Rate (BPM)
```

---

## Dataset

- **Source**: PhysioNet [MIT-BIH Arrhythmia Database v1.0.0](https://physionet.org/content/mitdb/1.0.0/) (DOI: `10.13026/C2F305`), `MLII` lead at `fs = 360 Hz`.
- **Bundled 10-Record Subset**:
  - **Development Set (3 records)**: `100`, `101`, `105`
  - **Held-out Test Set (7 records)**: `103`, `106`, `108`, `113`, `115`, `119`, `234`
- **Beat Annotation Whitelist**: Strictly retains the 18 official MIT-BIH beat symbols (`N, L, R, B, A, a, J, S, V, r, F, e, j, n, E, /, f, Q`), excluding rhythm/noise/learning markers (`+`, `~`, `|`, `x`, `?`, etc.).
- **Note on Reference Signals**: Original MIT-BIH recordings are real physiological recordings containing natural baseline drift and acquisition artifacts; they are treated as practical reference signals rather than noiseless ground truth.
- **Dataset Attribution**: The bundled MIT-BIH files are redistributed under **ODC-By 1.0**. See [data/DATA_LICENSE_AND_ATTRIBUTION.md](data/DATA_LICENSE_AND_ATTRIBUTION.md) for required citations and terms.

---

## Core Algorithms

| Stage | Method & Key Parameters | Implementation |
|---|---|---|
| **Noise Simulation** | Additive `0.25 Hz` BW + `50/60 Hz` PLI + `60–150 Hz` bandpass noise; exact `alpha` scaling to Target SNR | [src/noise.py](src/noise.py) |
| **Convolution** | Direct time-domain convolution vs. zero-padded FFT convolution (`N_fft = 2^ceil(log2(N+M-1))`) | [src/convolution.py](src/convolution.py) |
| **FIR Filtering** | Hamming-windowed Type-I FIR (`HP 0.5 Hz / 1441 taps`, `LP 40 Hz / 101 taps`, `BS 50±3 Hz / 301 taps`), symmetric reflect padding + exact group-delay alignment | [src/filters.py](src/filters.py) |
| **IIR Filtering** | Zero-phase SOS Butterworth (`HP order 2`, `LP order 3`, `BS order 2`) via `sosfiltfilt` | [src/filters.py](src/filters.py) |
| **Spectral Analysis** | Hann-windowed single-sided FFT (`rfft`) normalized by `N * coherent_gain` | [src/spectral.py](src/spectral.py) |
| **R-Peak Detection** | `scipy.signal.find_peaks` with `0.45 * P99` height, `0.75 * height` prominence, `250 ms` refractory period, auto-polarity, and `100 ms` FWHM width guard | [src/rpeak_detector.py](src/rpeak_detector.py) |
| **Heart Rate & Metrics** | RR intervals filtered to `[0.25, 2.50] s` (`24–240 BPM`), one-to-one beat matching within `±100 ms`, SNR, RMSE, Precision, Recall, F1, MAE | [src/heart_rate.py](src/heart_rate.py), [src/metrics.py](src/metrics.py) |

---

## Experimental Results

All tables and figures in `results/` are reproducible directly from `python run_experiments.py` (Experiments 1–7).

### 1. Time-Domain vs. Frequency-Domain Convolution (`Exp 3`, Record 100)
- Maximum absolute numerical difference across `3–180 s` segments (`101-tap` & `301-tap` FIR): **$4.44 \times 10^{-16}$ to $2.66 \times 10^{-15}\text{ mV}$** (machine precision equivalence).
- Speedup with `301-tap` (`order 300`) Band-Stop FIR: **$3.14\times$–$12.82\times$** faster via zero-padded FFT convolution.

### 2. Filter Method Comparison (`Exp 2`, Record 100, Mixed 10 dB Noise)

| Method | Output SNR (dB) | SNR Gain (dB) | 50 Hz Residual Energy | 50 Hz Suppression (dB) | F1-score | Filter Time (ms) |
|---|---|---|---|---|---|---|
| `FIR HP + LP + BS` (Zero-Delay) | `11.2293` | `+1.2293` | `1.9637e-15` | `119.24` | `1.0000` | `3.148` |
| `IIR HP + LP + BS` (Zero-Phase) | `11.1992` | `+1.1992` | `1.1241e-09` | `61.66` | `1.0000` | `2.102` |
| `Causal FIR HP + LP + BS` | `-2.6888` | `-12.6888` | `1.9714e-15` | `119.22` | `0.3862` | `2.660` |

### 3. Noise Robustness (`Exp 5`, Dev-3 vs. Test-7 Separated)

| Subset | Input SNR | Noisy F1 Mean | Filtered F1 Mean | Noisy HR MAE (BPM) | Filtered HR MAE (BPM) |
|---|---|---|---|---|---|
| **Dev-3** (`100, 101, 105`) | `10.0 dB` | `0.9977` | `1.0000` | `0.336` | `0.001` |
| **Dev-3** (`100, 101, 105`) | `0.0 dB` | `0.9113` | `1.0000` | `15.260` | `0.001` |
| **Test-7** (`103..234`) | `10.0 dB` | `0.9677` | `0.9906` | `3.559` | `0.740` |
| **Test-7** (`103..234`) | `0.0 dB` | `0.7995` | `0.9916` | `30.165` | `0.730` |

### 4. T-Wave Rejection & Known Limitations (`Exp 4` & `Exp 7`)
- Enabling the Dev-derived `100 ms` FWHM peak-width guard reduces T-wave false positives on `Rec 113 [0–60 s]` from `FP = 56` (`F1 = 0.6744`) to `FP = 3` (`F1 = 0.9748`), and achieves `F1 = 0.9964` across held-out `600–660 s` segments of `Test-7`.
- **Known Limitations**:
  - At high input SNR (`20 dB`), relative SNR gain against the un-highpassed raw MIT-BIH reference is negative (`-8.14 dB` Dev / `-10.28 dB` Test) because the `0.5 Hz` high-pass filter removes natural low-frequency drift already present in the original recording (`Exp 7` confirms `+22.94 dB` true attenuation of synthetic noise).
  - Severe motion/EMG bursts or unusually wide/low-amplitude beats (e.g., `105 [1200–1260 s]`, `108 [1200–1260 s]`) can still cause missed beats under fixed-threshold detection.
  - Four additional online MIT-BIH records (`112, 117, 123, 209`) were defined in config for cross-patient confirmation but were not downloaded due to offline TLS restrictions during development.

---

## Installation from Source

Requires Python `3.10+` (verified on Python `3.13.6`, Windows x64).

```bash
git clone https://github.com/JiahuiYe-FZU/EE301FZ-ECG.git
cd EE301FZ-ECG
pip install -r requirements.txt
```

### Run from Source

```bash
# Launch the interactive GUI
python main.py

# Or with specific startup options
python run_demo.py --record 100 --preset "Mixed Noise"

# Reproduce all 7 experiments (tables + figures)
python run_experiments.py

# Run the automated test suite
pytest tests -v

# Build the standalone Windows x64 executable & release ZIP
build_windows.bat
```

---

## Project Structure

```text
EE301FZ-ECG/
├── assets/                          # Application icons (.ico/.png) & GUI preview screenshot
├── data/
│   ├── raw/                         # Bundled MIT-BIH .hea/.dat/.atr records (ODC-By 1.0)
│   ├── processed/                   # Verified dataset manifest (CSV/JSON)
│   └── DATA_LICENSE_AND_ATTRIBUTION.md
├── docs/
│   ├── ALGORITHM_THEORY_AND_PARAMS.md
│   └── WINDOWS_QUICKSTART.txt
├── experiments/                     # 7 reproducible DSP experiment scripts (exp1..exp7)
├── gui/
│   ├── app.py                       # Classic 3-column PySide6 + PyQtGraph GUI
│   └── presets.py                   # 6 named DSP demonstration presets
├── results/
│   ├── figures/                     # 13 publication-quality figures (PNG 300 DPI + SVG)
│   ├── tables/                      # Experimental CSV & JSON tables
│   └── logs/                        # Verification & test execution logs
├── scripts/
│   ├── download_mitbih.py           # Dataset download & manifest verification CLI
│   └── generate_icon.py             # Multi-resolution icon generator
├── src/                             # Core DSP library (data, noise, conv, filters, FFT, R-peaks, HR, metrics)
├── tests/                           # 31 automated unit, DSP, and GUI tests
├── build_windows.bat                # Reproducible Windows PyInstaller build script
├── ECG_Signal_Processing_Lab.spec   # PyInstaller onedir specification
├── main.py                          # Standalone Windows & source launcher
├── run_demo.py                      # CLI argument launcher for GUI
├── run_experiments.py               # Entry point for running all 7 experiments
├── requirements.txt
└── README.md
```

---

## Reproducibility

1. All random noise synthesis uses deterministic seeds (`seed=42` by default; `[42, 43, 44]` in `Exp 5`).
2. `src/pipeline.py` is shared identically between `experiments/` and `gui/app.py`, ensuring zero discrepancy between reported experimental metrics and live GUI outputs.
3. Run `pytest tests -v` (`31 passed`) and `python run_experiments.py` to regenerate and verify every table and figure from `data/raw/`.
