# ECG Denoising and Heart Rate Detection Using Digital Signal Processing

**EE301FZ — Signals and Systems Group Project**

## Project Overview

Baseline wander, power-line interference, and high-frequency noise can obscure the shape and timing of ECG beats. This project adds controlled synthetic noise to recorded ECG segments, compares classical digital filters, and measures how filtering affects R-peak detection and heart rate estimation. The interactive application lets users explore the same processing pipeline on bundled recordings.

## Signal Processing Methodology

**Original ECG → Noise Injection → Digital Filtering → R-Peak Detection → Heart Rate Estimation**

The noise models cover baseline wander, power-line interference, and band-limited high-frequency noise. Their combined amplitude can be scaled to a target signal-to-noise ratio (SNR). Cascaded high-pass, low-pass, and band-stop stages are implemented as either Hamming-windowed FIR filters with group delay compensation or Butterworth IIR filters applied forward and backward for zero phase. Direct convolution and zero-padded FFT convolution are two ways to apply the FIR filters. A separate Hann-windowed FFT shows how the ECG spectrum changes, and the filter magnitude response shows which frequencies each cascade attenuates.

The R-peak detector uses amplitude and prominence thresholds, a refractory period, and a peak-width constraint to suppress detections on broad T waves. Consecutive R peaks define the RR intervals used to estimate average and instantaneous heart rate. Detection scores are based on one-to-one matching against the database beat annotations within ±100 ms.

## Dataset

The [MIT-BIH Arrhythmia Database](https://physionet.org/content/mitdb/1.0.0/) subset contains the MLII lead sampled at 360 Hz. The development records are `100, 101, 105`. The evaluation records are `103, 106, 108, 113, 115, 119, 234`. The R-peak analysis also uses later windows from the same ten records for temporal confirmation. Results for the four additional records planned for independent confirmation are unavailable in the delivered results.

The recorded ECG provides a practical reference before synthetic noise is added. It already contains physiological variation and recording artifacts, including baseline drift. Data attribution and license terms are in the [dataset notice](data/DATA_LICENSE_AND_ATTRIBUTION.md).

## Experimental Results

| Experiment | What was evaluated | Key result |
| --- | --- | --- |
| 1. ECG Denoising and Noise Analysis | Baseline wander, power-line interference, and high-frequency noise on record 100 | For 10 dB mixed noise, the FIR cascade yielded 11.2293 dB output SNR against the recorded reference. [Results](results/tables/exp1_denoising_basics.csv) |
| 2. Filter Method Comparison | Individual stages, cascades, and the effect of delay on record 100 at 10 dB input SNR | The delay-compensated FIR, zero-phase IIR, and causal FIR cascades yielded output SNRs of 11.2293, 11.1992, and −2.6888 dB, respectively. The causal result is evaluated on the original sample grid, where the filter delay contributes to the error. [Results](results/tables/exp2_filter_comparison.csv) |
| 3. Time-Domain and Frequency-Domain Convolution | Numerical agreement and runtime for two FIR filters over 3–180 s segments | The maximum absolute difference across the comparisons was 2.66 × 10⁻¹⁵ mV. For the 301-tap filter, FFT convolution was 3.14–12.82 times as fast in the recorded benchmark. [Results](results/tables/exp3_convolution_validation.csv) |
| 4. R-Peak Detection and Heart Rate Estimation | Beat matching and heart rate error with and without the 100 ms peak-width constraint | On record 113 (0–60 s) with 5 dB mixed noise, the constraint reduced false positives from 56 to 3 and raised F1 from 0.6744 to 0.9748 on the filtered signal. [Results](results/tables/exp4_rpeak_and_hr.csv) · [Later windows](results/tables/exp4_temporal_confirmation.csv) |
| 5. Noise Robustness Analysis | Detection and heart rate error across four input SNR levels and three noise seeds | At 0 dB input SNR on the seven evaluation records, filtering raised mean F1 from 0.7995 to 0.9916 and reduced heart rate MAE from 30.165 to 0.730 bpm. [Results](results/tables/exp5_snr_robustness_summary.csv) |
| 6. Parameter Sensitivity Analysis | Low-pass cutoff, FIR tap count, detection threshold, and peak-width settings on the development records | At 5 dB input SNR, the 30 Hz and 40 Hz low-pass settings both yielded a mean F1 of 1.0000, with mean SNR gains of 5.946 and 6.730 dB. [Results](results/tables/exp6_parameter_sensitivity.csv) |
| 7. SNR Control and Reference Signal Analysis | Changes to the recorded reference and attenuation of the injected noise | At 20 dB input SNR, the mean gain measured against the recorded reference was −10.281 dB on the evaluation records. Decomposition measured 22.94 dB mean attenuation of the injected noise. [Results](results/tables/exp7_snr_control_summary.csv) |

High-pass filtering removes some drift already present in the recorded reference, which can reduce measured SNR gain even when the injected noise is attenuated. The detector also misses beats in some later windows, including noisy or low-amplitude segments of records 105 and 108. The performance figures apply to the selected MIT-BIH segments and the synthetic noise used in the experiments.

![Original, noisy, and filtered ECG waveforms](results/figures/fig01_ecg_waveform_comparison.png)

<details>
<summary>Noise models, filter responses, and FFT spectra</summary>

![Baseline wander, power-line interference, and high-frequency noise](results/figures/fig02_three_noise_types.png)

![Frequency responses of the digital filters](results/figures/fig03_filter_frequency_responses.png)

![FFT spectra of the original, noisy, and filtered ECG](results/figures/fig04_fft_spectrum_comparison.png)

</details>

<details>
<summary>Convolution comparison</summary>

![Agreement and runtime of time-domain and FFT convolution](results/figures/fig05_time_vs_freq_convolution.png)

</details>

<details>
<summary>R-peak detection and instantaneous heart rate</summary>

![Detected R peaks and reference beat annotations](results/figures/fig06_rpeak_detection_comparison.png)

![Instantaneous heart rate from consecutive beats](results/figures/fig07_instantaneous_heart_rate.png)

</details>

<details>
<summary>Performance across input noise levels</summary>

![R-peak detection F1 versus input SNR](results/figures/fig08_f1_vs_snr.png)

![Heart rate error versus input SNR](results/figures/fig09_hr_error_vs_snr.png)

</details>

All [figures](results/figures) are available as PNG and SVG files. The [result tables](results/tables) include the full CSV and JSON outputs.

## Interactive Visualization

The three-column application plays back recorded ECGs and lets users adjust the injected noise and filter settings. It shows synchronized original, noisy, and filtered waveforms, with detected R peaks and reference beat markers. The side panel displays the FFT spectrum, filter frequency response, heart rate, and signal quality metrics.

![Three-column ECG Signal Processing Lab interface](assets/gui_preview.png)

## Download and Run

**Windows x64.** Download the [standalone ZIP](https://github.com/JiahuiYe-FZU/EE301FZ-ECG/releases/download/v1.0.0/EE301FZ_ECG_Windows_x64_v1.0.0.zip) from [Release v1.0.0](https://github.com/JiahuiYe-FZU/EE301FZ-ECG/releases/tag/v1.0.0). Extract the entire archive, then open `ECG_Signal_Processing_Lab.exe` from the extracted folder. Keep the accompanying `_internal` folder next to the executable. The standalone app runs offline without a Python installation.

**Python source.** With Python 3.10 or later, run the following from a terminal.

```sh
git clone https://github.com/JiahuiYe-FZU/EE301FZ-ECG.git
cd EE301FZ-ECG
python -m pip install -r requirements.txt
python main.py
```

To open a particular record and preset, use `python run_demo.py --record 100 --preset "Mixed Noise"`. To reproduce the seven experiments from the bundled data, run `python run_experiments.py`. This regenerates the figures and tables under `results/`. Reported runtimes depend on the machine.

## Project Structure

```text
EE301FZ-ECG/
├── README.md                       Project overview and instructions
├── .gitignore                      Generated files excluded from Git
├── assets/                         GUI screenshot and application icons
├── data/
│   ├── raw/                        Bundled MIT-BIH records
│   └── processed/                  Dataset manifests
├── src/                            ECG loading and DSP implementation
├── experiments/                    Seven experiments and plotting code
├── results/
│   ├── figures/                    PNG and SVG figures
│   └── tables/                     CSV and JSON results
├── gui/                            Interactive application and presets
├── scripts/                        Data and icon utilities
├── main.py, run_demo.py            GUI launchers
├── run_experiments.py              Experiment runner
├── build_windows.bat               Windows build script
├── ECG_Signal_Processing_Lab.spec  PyInstaller configuration
└── requirements.txt                Python dependencies
```

## References and Data Attribution

- Moody, G. B., & Mark, R. G. (2005). *MIT-BIH Arrhythmia Database* (v1.0.0). PhysioNet. [Dataset DOI](https://doi.org/10.13026/C2F305)
- Moody, G. B., & Mark, R. G. (2001). The impact of the MIT-BIH arrhythmia database. *IEEE Engineering in Medicine and Biology Magazine, 20*(3), 45–50. [Publication](https://pubmed.ncbi.nlm.nih.gov/11446209/)
- Goldberger, A. L., et al. (2000). PhysioBank, PhysioToolkit, and PhysioNet. *Circulation, 101*(23), e215–e220. [Publication](https://pubmed.ncbi.nlm.nih.gov/10851218/)
- Pollard, T., et al. (2026). PhysioNet as a global platform for biomedical research. *Nature Health*. [Publication](https://pmc.ncbi.nlm.nih.gov/articles/PMC13641116/)

The bundled MIT-BIH database files are distributed under the [Open Data Commons Attribution License v1.0](https://opendatacommons.org/licenses/by/1-0/). See the [dataset notice](data/DATA_LICENSE_AND_ATTRIBUTION.md) for attribution and scope.
