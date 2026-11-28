"""Interactive ECG Denoising and Heart Rate Detection GUI (PySide6 + PyQtGraph).

All waveforms, spectra, filter frequency responses, beat detections, and evaluation
metrics are computed live by ``src.pipeline.run_ecg_pipeline``. Playback scrolls
through recorded MIT-BIH data for educational DSP demonstration only.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets

from gui.presets import DEMO_PRESETS
from src.config import ALL_RECORDS, ASSETS_DIR, RECORD_NOTES
from src.data_loader import ECGSegment, load_ecg_segment
from src.filters import FilterConfig
from src.noise import NoiseConfig
from src.pipeline import PipelineResult, run_ecg_pipeline
from src.rpeak_detector import DetectorConfig

SEGMENT_CHOICES: list[tuple[str, float, float]] = [
    ("0–30 s", 0.0, 30.0),
    ("0–60 s", 0.0, 60.0),
    ("30–90 s", 30.0, 60.0),
    ("60–120 s", 60.0, 60.0),
    ("120–180 s", 120.0, 60.0),
]


def _configure_application_font(app: QtWidgets.QApplication | None) -> None:
    """Register standard Windows sans-serif fonts so offscreen and desktop UI render cleanly."""
    if app is None:
        return
    if getattr(app, "_ecg_font_configured", False):
        return
    candidates = [
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf"),
        Path("C:/Windows/Fonts/seguisb.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
    ]
    loaded: list[str] = []
    for font_path in candidates:
        if font_path.is_file():
            fid = QtGui.QFontDatabase.addApplicationFont(str(font_path))
            if fid >= 0:
                loaded.extend(QtGui.QFontDatabase.applicationFontFamilies(fid))
    available = set(QtGui.QFontDatabase.families())
    chosen = "Segoe UI"
    for preferred in ("Segoe UI", "Arial", "DejaVu Sans"):
        if preferred in available or preferred in loaded:
            chosen = preferred
            break
    font = QtGui.QFont(chosen, 9)
    font.setStyleStrategy(QtGui.QFont.StyleStrategy.PreferAntialias)
    app.setFont(font)
    setattr(app, "_ecg_font_configured", True)


class ECGDemoWindow(QtWidgets.QMainWindow):
    """Main interactive demonstration window for ECG Signal Processing Lab."""

    def __init__(self, initial_record: str = "100", initial_preset: str = "Mixed Noise") -> None:
        super().__init__()
        _configure_application_font(QtWidgets.QApplication.instance())
        self.setWindowTitle("ECG Signal Processing Lab")
        self.resize(1520, 920)
        for icon_name in ("ecg_lab.ico", "ecg_lab.png"):
            icon_path = ASSETS_DIR / icon_name
            if icon_path.is_file():
                self.setWindowIcon(QtGui.QIcon(str(icon_path)))
                break

        pg.setConfigOptions(antialias=True, background="w", foreground="#1E293B")

        self._segment_cache: dict[tuple[str, float, float], ECGSegment] = {}
        self.current_segment: Optional[ECGSegment] = None
        self.current_result: Optional[PipelineResult] = None

        self._playback_pos_s: float = 0.0
        self._is_playing: bool = False
        self._playback_timer = QtCore.QTimer(self)
        self._playback_timer.setInterval(50)  # 20 FPS smooth scrolling
        self._playback_timer.timeout.connect(self._on_playback_tick)

        self._build_ui()
        self._connect_signals()

        # Set initial record & preset
        rec_idx = self.record_combo.findData(initial_record)
        if rec_idx >= 0:
            self.record_combo.setCurrentIndex(rec_idx)
        if initial_preset in DEMO_PRESETS:
            self.preset_combo.setCurrentText(initial_preset)
            self._apply_preset(initial_preset)
        else:
            self._recompute_all()

    def _build_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        root_layout = QtWidgets.QVBoxLayout(central)
        root_layout.setContentsMargins(10, 8, 10, 8)
        root_layout.setSpacing(8)

        # Top header bar
        header_frame = QtWidgets.QFrame()
        header_frame.setStyleSheet(
            "QFrame { background-color: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 6px; }"
        )
        header_layout = QtWidgets.QHBoxLayout(header_frame)
        header_layout.setContentsMargins(12, 8, 12, 8)

        title_lbl = QtWidgets.QLabel(
            "<b>ECG Signal Processing Lab</b> — EE301FZ Classical DSP for ECG Denoising &amp; Heart Rate Detection"
        )
        title_lbl.setStyleSheet("font-size: 14px; color: #0F172A; border: none;")
        header_layout.addWidget(title_lbl)

        header_layout.addStretch(1)

        preset_lbl = QtWidgets.QLabel("Demo Preset:")
        preset_lbl.setStyleSheet("border: none; font-weight: bold; color: #334155;")
        self.preset_combo = QtWidgets.QComboBox()
        self.preset_combo.addItems(list(DEMO_PRESETS.keys()))
        self.preset_combo.setMinimumWidth(190)
        header_layout.addWidget(preset_lbl)
        header_layout.addWidget(self.preset_combo)

        disclaimer_lbl = QtWidgets.QLabel(
            "Recorded MIT-BIH Playback • Educational DSP Demo Only (Not Medical Diagnosis)"
        )
        disclaimer_lbl.setStyleSheet(
            "background-color: #EFF6FF; color: #1E3A8A; border: 1px solid #BFDBFE; "
            "border-radius: 4px; padding: 4px 8px; font-size: 11px;"
        )
        header_layout.addWidget(disclaimer_lbl)
        root_layout.addWidget(header_frame)

        # Three-column main splitter
        splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        root_layout.addWidget(splitter, stretch=1)

        # LEFT PANEL: Scrollable controls
        left_scroll = QtWidgets.QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setMinimumWidth(315)
        left_scroll.setMaximumWidth(370)
        left_widget = QtWidgets.QWidget()
        left_layout = QtWidgets.QVBoxLayout(left_widget)
        left_layout.setSpacing(8)
        left_scroll.setWidget(left_widget)

        # 1. Data & Playback group
        data_grp = QtWidgets.QGroupBox("1. Dataset && Playback Control")
        data_form = QtWidgets.QFormLayout(data_grp)
        self.record_combo = QtWidgets.QComboBox()
        for r in ALL_RECORDS:
            tag = RECORD_NOTES.get(r, "")
            self.record_combo.addItem(f"Rec {r} ({tag.split('|')[0].strip()})", userData=r)
        self.segment_combo = QtWidgets.QComboBox()
        for label, s_sec, d_sec in SEGMENT_CHOICES:
            self.segment_combo.addItem(label, userData=(s_sec, d_sec))
        self.segment_combo.setCurrentIndex(1)  # 0-60 s default

        self.window_spin = QtWidgets.QDoubleSpinBox()
        self.window_spin.setRange(3.0, 30.0)
        self.window_spin.setValue(8.0)
        self.window_spin.setSingleStep(1.0)
        self.window_spin.setSuffix(" s")

        btn_row = QtWidgets.QHBoxLayout()
        self.btn_start = QtWidgets.QPushButton("Start")
        self.btn_pause = QtWidgets.QPushButton("Pause")
        self.btn_reset = QtWidgets.QPushButton("Reset")
        self.btn_pause.setEnabled(False)
        btn_row.addWidget(self.btn_start)
        btn_row.addWidget(self.btn_pause)
        btn_row.addWidget(self.btn_reset)

        self.record_note_lbl = QtWidgets.QLabel("")
        self.record_note_lbl.setWordWrap(True)
        self.record_note_lbl.setStyleSheet("color: #475569; font-size: 11px;")

        data_form.addRow("ECG Record:", self.record_combo)
        data_form.addRow("Segment:", self.segment_combo)
        data_form.addRow("Viewport Width:", self.window_spin)
        data_form.addRow(btn_row)
        data_form.addRow(self.record_note_lbl)
        left_layout.addWidget(data_grp)

        # 2. Noise Simulation group
        noise_grp = QtWidgets.QGroupBox("2. Noise Simulation Controls")
        noise_layout = QtWidgets.QVBoxLayout(noise_grp)

        self.bw_check = QtWidgets.QCheckBox("Baseline Wander (0.25 Hz)")
        self.bw_check.setChecked(True)
        self.bw_amp_slider, self.bw_amp_lbl = self._make_slider(1, 100, 30, scale=0.01, unit=" mV")
        noise_layout.addWidget(self.bw_check)
        noise_layout.addLayout(self._slider_row("BW Amplitude:", self.bw_amp_slider, self.bw_amp_lbl))

        self.pli_check = QtWidgets.QCheckBox("Power-line Interference")
        self.pli_check.setChecked(True)
        self.pli_freq_combo = QtWidgets.QComboBox()
        self.pli_freq_combo.addItem("50 Hz", userData=50.0)
        self.pli_freq_combo.addItem("60 Hz", userData=60.0)
        pli_top = QtWidgets.QHBoxLayout()
        pli_top.addWidget(self.pli_check)
        pli_top.addWidget(self.pli_freq_combo)
        noise_layout.addLayout(pli_top)
        self.pli_amp_slider, self.pli_amp_lbl = self._make_slider(1, 80, 15, scale=0.01, unit=" mV")
        noise_layout.addLayout(self._slider_row("PLI Amplitude:", self.pli_amp_slider, self.pli_amp_lbl))

        self.hf_check = QtWidgets.QCheckBox("High-Frequency Noise (60–150 Hz)")
        self.hf_check.setChecked(True)
        self.hf_amp_slider, self.hf_amp_lbl = self._make_slider(1, 60, 10, scale=0.01, unit=" mV")
        noise_layout.addWidget(self.hf_check)
        noise_layout.addLayout(self._slider_row("HF RMS Amp:", self.hf_amp_slider, self.hf_amp_lbl))

        self.use_snr_check = QtWidgets.QCheckBox("Scale Active Noise to Target SNR")
        self.use_snr_check.setChecked(True)
        self.snr_slider, self.snr_lbl = self._make_slider(-5, 30, 10, scale=1.0, unit=" dB")
        noise_layout.addWidget(self.use_snr_check)
        noise_layout.addLayout(self._slider_row("Target SNR:", self.snr_slider, self.snr_lbl))
        left_layout.addWidget(noise_grp)

        # 3. Digital Filter Controls
        filt_grp = QtWidgets.QGroupBox("3. Digital Filter Controls")
        filt_layout = QtWidgets.QVBoxLayout(filt_grp)

        fam_row = QtWidgets.QHBoxLayout()
        fam_row.addWidget(QtWidgets.QLabel("Filter Family:"))
        self.family_combo = QtWidgets.QComboBox()
        self.family_combo.addItem("FIR (FFT Zero-Delay Conv)", userData="fir:fft")
        self.family_combo.addItem("FIR (Time-Domain Conv)", userData="fir:time")
        self.family_combo.addItem("Butterworth IIR (Zero-Phase)", userData="iir:fft")
        fam_row.addWidget(self.family_combo)
        filt_layout.addLayout(fam_row)

        self.hp_check = QtWidgets.QCheckBox("High-Pass Filter (Baseline Wander)")
        self.hp_check.setChecked(True)
        self.hp_fc_slider, self.hp_fc_lbl = self._make_slider(1, 20, 5, scale=0.1, unit=" Hz")
        filt_layout.addWidget(self.hp_check)
        filt_layout.addLayout(self._slider_row("HP Cutoff:", self.hp_fc_slider, self.hp_fc_lbl))

        self.lp_check = QtWidgets.QCheckBox("Low-Pass Filter (High-Freq Noise)")
        self.lp_check.setChecked(True)
        self.lp_fc_slider, self.lp_fc_lbl = self._make_slider(15, 100, 40, scale=1.0, unit=" Hz")
        filt_layout.addWidget(self.lp_check)
        filt_layout.addLayout(self._slider_row("LP Cutoff:", self.lp_fc_slider, self.lp_fc_lbl))

        self.bs_check = QtWidgets.QCheckBox("Band-Stop Filter (Power-line)")
        self.bs_check.setChecked(True)
        self.bs_fc_slider, self.bs_fc_lbl = self._make_slider(45, 65, 50, scale=1.0, unit=" Hz")
        filt_layout.addWidget(self.bs_check)
        filt_layout.addLayout(self._slider_row("BS Center:", self.bs_fc_slider, self.bs_fc_lbl))
        left_layout.addWidget(filt_grp)

        # 4. R-Peak Detector Controls
        det_grp = QtWidgets.QGroupBox("4. R-Peak Detection Parameters")
        det_layout = QtWidgets.QVBoxLayout(det_grp)
        self.thr_slider, self.thr_lbl = self._make_slider(15, 85, 45, scale=0.01, unit="")
        self.ref_slider, self.ref_lbl = self._make_slider(150, 450, 250, scale=1.0, unit=" ms")
        self.width_guard_check = QtWidgets.QCheckBox("Max Peak Width Guard (T-wave Filter)")
        self.width_guard_check.setChecked(True)
        self.width_slider, self.width_lbl = self._make_slider(40, 200, 100, scale=1.0, unit=" ms")
        det_layout.addLayout(self._slider_row("Threshold Factor:", self.thr_slider, self.thr_lbl))
        det_layout.addLayout(self._slider_row("Refractory Period:", self.ref_slider, self.ref_lbl))
        det_layout.addWidget(self.width_guard_check)
        det_layout.addLayout(self._slider_row("Max Peak Width:", self.width_slider, self.width_lbl))
        left_layout.addWidget(det_grp)
        left_layout.addStretch(1)

        splitter.addWidget(left_scroll)

        # CENTER PANEL: 3 Synchronized ECG Waveform Plots
        center_widget = QtWidgets.QWidget()
        center_layout = QtWidgets.QVBoxLayout(center_widget)
        center_layout.setContentsMargins(4, 0, 4, 0)
        center_layout.setSpacing(6)

        self.plot_orig = pg.PlotWidget(title="Original Reference ECG + MIT-BIH Beat Annotations")
        self.plot_noisy = pg.PlotWidget(title="Noisy ECG (Simulated Artifacts)")
        self.plot_filt = pg.PlotWidget(title="Filtered ECG + Detected R-Peaks (Green ▲) & Reference Beats (Gray ○)")

        for plt_w in (self.plot_orig, self.plot_noisy, self.plot_filt):
            plt_w.showGrid(x=True, y=True, alpha=0.25)
            plt_w.setLabel("left", "Amplitude (mV)")
            plt_w.getAxis("bottom").setStyle(tickTextOffset=4)
        self.plot_filt.setLabel("bottom", "Time (s)")
        self.plot_noisy.setXLink(self.plot_orig)
        self.plot_filt.setXLink(self.plot_orig)

        self.curve_orig = self.plot_orig.plot(pen=pg.mkPen("#1F4E79", width=1.6))
        self.scatter_orig_ref = pg.ScatterPlotItem(size=8, pen=pg.mkPen("#475569", width=1.4), brush=None, symbol="o")
        self.plot_orig.addItem(self.scatter_orig_ref)

        self.curve_noisy = self.plot_noisy.plot(pen=pg.mkPen("#D95F02", width=1.4))

        self.curve_filt = self.plot_filt.plot(pen=pg.mkPen("#1B9E77", width=1.7))
        self.scatter_filt_ref = pg.ScatterPlotItem(size=9, pen=pg.mkPen("#475569", width=1.4), brush=None, symbol="o")
        self.scatter_filt_det = pg.ScatterPlotItem(size=9, pen=pg.mkPen("#065F46", width=1.0), brush=pg.mkBrush("#10B981"), symbol="t1")
        self.plot_filt.addItem(self.scatter_filt_ref)
        self.plot_filt.addItem(self.scatter_filt_det)

        center_layout.addWidget(self.plot_orig)
        center_layout.addWidget(self.plot_noisy)
        center_layout.addWidget(self.plot_filt)
        splitter.addWidget(center_widget)

        # RIGHT PANEL: Spectrum, Filter Response, & Real-Time Metrics
        right_widget = QtWidgets.QWidget()
        right_widget.setMinimumWidth(420)
        right_layout = QtWidgets.QVBoxLayout(right_widget)
        right_layout.setContentsMargins(4, 0, 0, 0)
        right_layout.setSpacing(6)

        spec_hdr = QtWidgets.QHBoxLayout()
        spec_hdr.addWidget(QtWidgets.QLabel("<b>FFT Spectrum View:</b>"))
        self.spec_view_combo = QtWidgets.QComboBox()
        self.spec_view_combo.addItems(["Full (0–180 Hz)", "Baseline Zoom (0–5 Hz)", "Power-line Zoom (45–65 Hz)"])
        spec_hdr.addWidget(self.spec_view_combo)
        right_layout.addLayout(spec_hdr)

        self.plot_fft = pg.PlotWidget(title="Windowed Single-Sided FFT Spectrum")
        self.plot_fft.showGrid(x=True, y=True, alpha=0.25)
        self.plot_fft.setLabel("left", "Magnitude (mV)")
        self.plot_fft.setLabel("bottom", "Frequency (Hz)")
        self.plot_fft.addLegend(offset=(10, 10))
        self.curve_fft_noisy = self.plot_fft.plot(pen=pg.mkPen("#D95F02", width=1.2), name="Noisy")
        self.curve_fft_ref = self.plot_fft.plot(pen=pg.mkPen("#1F4E79", width=1.2), name="Reference")
        self.curve_fft_filt = self.plot_fft.plot(pen=pg.mkPen("#1B9E77", width=1.6), name="Filtered")
        right_layout.addWidget(self.plot_fft, stretch=2)

        self.plot_resp = pg.PlotWidget(title="Filter Cascade Frequency Response")
        self.plot_resp.showGrid(x=True, y=True, alpha=0.25)
        self.plot_resp.setLabel("left", "Magnitude (dB)")
        self.plot_resp.setLabel("bottom", "Frequency (Hz)")
        self.plot_resp.setYRange(-85, 5)
        self.curve_resp = self.plot_resp.plot(pen=pg.mkPen("#7570B3", width=1.8))
        right_layout.addWidget(self.plot_resp, stretch=2)

        # Live Metrics Card
        metrics_grp = QtWidgets.QGroupBox("Real-Time DSP && Evaluation Metrics")
        metrics_grid = QtWidgets.QGridLayout(metrics_grp)
        metrics_grid.setVerticalSpacing(5)
        metrics_grid.setHorizontalSpacing(6)

        self.metric_labels: dict[str, QtWidgets.QLabel] = {}
        metric_specs = [
            ("avg_hr", "Average Heart Rate:", 0, 0),
            ("inst_hr", "Instantaneous HR:", 0, 2),
            ("f1_score", "Detection F1-score:", 1, 0),
            ("hr_error", "Heart Rate Error:", 1, 2),
            ("snr_imp", "SNR Improvement:", 2, 0),
            ("proc_time", "Processing Time:", 2, 2),
            ("ref_hr", "Expert Reference HR:", 3, 0),
            ("counts", "Beat Counts (TP/FP/FN):", 3, 2),
        ]
        for key, caption, r, c in metric_specs:
            cap_lbl = QtWidgets.QLabel(caption)
            cap_lbl.setStyleSheet("color: #475569; font-size: 11px;")
            val_lbl = QtWidgets.QLabel("--")
            val_lbl.setStyleSheet("font-weight: bold; font-size: 11px; color: #0F172A;")
            metrics_grid.addWidget(cap_lbl, r, c)
            metrics_grid.addWidget(val_lbl, r, c + 1)
            self.metric_labels[key] = val_lbl

        right_layout.addWidget(metrics_grp, stretch=1)
        splitter.addWidget(right_widget)
        splitter.setSizes([330, 680, 510])

    @staticmethod
    def _make_slider(min_v: int, max_v: int, init_v: int, scale: float, unit: str):
        slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        slider.setRange(min_v, max_v)
        slider.setValue(init_v)
        lbl = QtWidgets.QLabel(f"{init_v * scale:.2f}{unit}" if scale < 1 else f"{int(init_v * scale)}{unit}")
        lbl.setMinimumWidth(58)
        lbl.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
        slider.setProperty("scale_factor", scale)
        slider.setProperty("unit_suffix", unit)
        return slider, lbl

    @staticmethod
    def _slider_row(name: str, slider: QtWidgets.QSlider, val_lbl: QtWidgets.QLabel) -> QtWidgets.QHBoxLayout:
        row = QtWidgets.QHBoxLayout()
        lbl = QtWidgets.QLabel(name)
        lbl.setMinimumWidth(105)
        row.addWidget(lbl)
        row.addWidget(slider, stretch=1)
        row.addWidget(val_lbl)
        return row

    @staticmethod
    def _update_slider_label(slider: QtWidgets.QSlider, lbl: QtWidgets.QLabel) -> None:
        scale = float(slider.property("scale_factor"))
        unit = str(slider.property("unit_suffix"))
        val = slider.value() * scale
        lbl.setText(f"{val:.2f}{unit}" if scale < 1.0 else f"{int(round(val))}{unit}")

    def _connect_signals(self) -> None:
        self.preset_combo.currentTextChanged.connect(self._apply_preset)
        self.record_combo.currentIndexChanged.connect(self._on_parameter_changed)
        self.segment_combo.currentIndexChanged.connect(self._on_segment_changed)
        self.window_spin.valueChanged.connect(self._apply_viewport)

        self.btn_start.clicked.connect(self.start_playback)
        self.btn_pause.clicked.connect(self.pause_playback)
        self.btn_reset.clicked.connect(self.reset_playback)

        for chk in (
            self.bw_check,
            self.pli_check,
            self.hf_check,
            self.use_snr_check,
            self.hp_check,
            self.lp_check,
            self.bs_check,
        ):
            chk.toggled.connect(self._on_parameter_changed)

        self.width_guard_check.toggled.connect(self._on_width_guard_toggled)

        self.pli_freq_combo.currentIndexChanged.connect(self._on_parameter_changed)
        self.family_combo.currentIndexChanged.connect(self._on_parameter_changed)
        self.spec_view_combo.currentIndexChanged.connect(self._update_spectrum_plots)

        slider_pairs = [
            (self.bw_amp_slider, self.bw_amp_lbl),
            (self.pli_amp_slider, self.pli_amp_lbl),
            (self.hf_amp_slider, self.hf_amp_lbl),
            (self.snr_slider, self.snr_lbl),
            (self.hp_fc_slider, self.hp_fc_lbl),
            (self.lp_fc_slider, self.lp_fc_lbl),
            (self.bs_fc_slider, self.bs_fc_lbl),
            (self.thr_slider, self.thr_lbl),
            (self.ref_slider, self.ref_lbl),
            (self.width_slider, self.width_lbl),
        ]
        for sld, lbl in slider_pairs:
            sld.valueChanged.connect(lambda _v, s=sld, l=lbl: self._on_slider_changed(s, l))

    def _on_width_guard_toggled(self, checked: bool) -> None:
        self.width_slider.setEnabled(checked)
        self._on_parameter_changed()

    def _on_slider_changed(self, slider: QtWidgets.QSlider, lbl: QtWidgets.QLabel) -> None:
        self._update_slider_label(slider, lbl)
        self._on_parameter_changed()

    def _on_segment_changed(self) -> None:
        s_sec, _ = self.segment_combo.currentData()
        self._playback_pos_s = float(s_sec)
        self._recompute_all()

    def _on_parameter_changed(self) -> None:
        self._recompute_all()

    def _apply_preset(self, preset_name: str) -> None:
        preset = DEMO_PRESETS.get(preset_name)
        if preset is None:
            return
        widgets = [
            self.bw_check, self.pli_check, self.hf_check, self.use_snr_check,
            self.bw_amp_slider, self.pli_amp_slider, self.hf_amp_slider, self.snr_slider,
            self.pli_freq_combo, self.family_combo,
            self.hp_check, self.lp_check, self.bs_check,
            self.hp_fc_slider, self.lp_fc_slider, self.bs_fc_slider,
            self.thr_slider, self.ref_slider, self.width_guard_check, self.width_slider,
        ]
        blockers = [QtCore.QSignalBlocker(w) for w in widgets]
        try:
            nc = preset.noise_config
            fc = preset.filter_config
            dc = preset.detector_config

            self.bw_check.setChecked(nc.enable_bw)
            self.pli_check.setChecked(nc.enable_pli)
            self.hf_check.setChecked(nc.enable_hf)
            self.use_snr_check.setChecked(preset.use_target_snr)
            self.bw_amp_slider.setValue(int(round(nc.bw_amp * 100)))
            self.pli_amp_slider.setValue(int(round(nc.pli_amp * 100)))
            self.hf_amp_slider.setValue(int(round(nc.hf_amp * 100)))
            if nc.target_snr_db is not None:
                self.snr_slider.setValue(int(round(nc.target_snr_db)))
            pli_idx = self.pli_freq_combo.findData(nc.pli_freq_hz)
            if pli_idx >= 0:
                self.pli_freq_combo.setCurrentIndex(pli_idx)

            target_family_data = "iir:fft" if fc.family == "iir" else f"fir:{fc.conv_method}"
            fam_idx = self.family_combo.findData(target_family_data)
            if fam_idx >= 0:
                self.family_combo.setCurrentIndex(fam_idx)
            self.hp_check.setChecked(fc.enable_hp)
            self.lp_check.setChecked(fc.enable_lp)
            self.bs_check.setChecked(fc.enable_bs)
            self.hp_fc_slider.setValue(int(round(fc.hp_cutoff_hz * 10)))
            self.lp_fc_slider.setValue(int(round(fc.lp_cutoff_hz)))
            self.bs_fc_slider.setValue(int(round(fc.bs_center_hz)))

            self.thr_slider.setValue(int(round(dc.threshold_factor * 100)))
            self.ref_slider.setValue(int(round(dc.refractory_ms)))
            width_enabled = dc.max_peak_width_ms is not None and dc.max_peak_width_ms > 0.0
            self.width_guard_check.setChecked(width_enabled)
            self.width_slider.setEnabled(width_enabled)
            if width_enabled:
                self.width_slider.setValue(int(round(dc.max_peak_width_ms)))

            for sld, lbl in [
                (self.bw_amp_slider, self.bw_amp_lbl),
                (self.pli_amp_slider, self.pli_amp_lbl),
                (self.hf_amp_slider, self.hf_amp_lbl),
                (self.snr_slider, self.snr_lbl),
                (self.hp_fc_slider, self.hp_fc_lbl),
                (self.lp_fc_slider, self.lp_fc_lbl),
                (self.bs_fc_slider, self.bs_fc_lbl),
                (self.thr_slider, self.thr_lbl),
                (self.ref_slider, self.ref_lbl),
                (self.width_slider, self.width_lbl),
            ]:
                self._update_slider_label(sld, lbl)
        finally:
            del blockers

        self._recompute_all()

    def build_configs(self) -> tuple[NoiseConfig, FilterConfig, DetectorConfig]:
        """Build real DSP configuration dataclasses from current UI control values."""
        target_snr = float(self.snr_slider.value()) if self.use_snr_check.isChecked() else None
        noise_cfg = NoiseConfig(
            enable_bw=self.bw_check.isChecked(),
            enable_pli=self.pli_check.isChecked(),
            enable_hf=self.hf_check.isChecked(),
            bw_amp=self.bw_amp_slider.value() * 0.01,
            pli_amp=self.pli_amp_slider.value() * 0.01,
            hf_amp=self.hf_amp_slider.value() * 0.01,
            pli_freq_hz=float(self.pli_freq_combo.currentData()),
            target_snr_db=target_snr,
            seed=42,
        )
        family, conv_method = str(self.family_combo.currentData()).split(":", 1)
        filter_cfg = FilterConfig(
            family=str(family),
            enable_hp=self.hp_check.isChecked(),
            enable_lp=self.lp_check.isChecked(),
            enable_bs=self.bs_check.isChecked(),
            hp_cutoff_hz=self.hp_fc_slider.value() * 0.1,
            lp_cutoff_hz=float(self.lp_fc_slider.value()),
            bs_center_hz=float(self.bs_fc_slider.value()),
            conv_method=str(conv_method),
        )
        max_width_ms = float(self.width_slider.value()) if self.width_guard_check.isChecked() else None
        det_cfg = DetectorConfig(
            threshold_factor=self.thr_slider.value() * 0.01,
            refractory_ms=float(self.ref_slider.value()),
            max_peak_width_ms=max_width_ms,
        )
        return noise_cfg, filter_cfg, det_cfg

    def _get_current_segment(self) -> ECGSegment:
        rec_id = str(self.record_combo.currentData())
        start_sec, duration_sec = self.segment_combo.currentData()
        key = (rec_id, float(start_sec), float(duration_sec))
        if key not in self._segment_cache:
            self._segment_cache[key] = load_ecg_segment(
                rec_id, start_sec=float(start_sec), duration_sec=float(duration_sec)
            )
        return self._segment_cache[key]

    def _recompute_all(self) -> None:
        seg = self._get_current_segment()
        self.current_segment = seg
        self.record_note_lbl.setText(seg.note)
        if self._playback_pos_s < seg.start_sec or self._playback_pos_s >= seg.start_sec + seg.duration_sec:
            self._playback_pos_s = seg.start_sec

        noise_cfg, filter_cfg, det_cfg = self.build_configs()
        res = run_ecg_pipeline(seg, noise_cfg, filter_cfg, det_cfg)
        self.current_result = res

        t = seg.time_s
        ref = seg.reference_ecg
        noisy = res.noise_result.noisy_ecg
        filt = res.filtered_ecg

        self.curve_orig.setData(t, ref)
        ref_t = t[seg.beat_samples]
        self.scatter_orig_ref.setData(ref_t, ref[seg.beat_samples])

        self.curve_noisy.setData(t, noisy)

        self.curve_filt.setData(t, filt)
        self.scatter_filt_ref.setData(ref_t, filt[seg.beat_samples])
        det_idx = res.rpeak_filtered.peaks
        if len(det_idx) > 0:
            self.scatter_filt_det.setData(t[det_idx], filt[det_idx])
        else:
            self.scatter_filt_det.setData([], [])

        self._apply_viewport()
        self._update_spectrum_plots()
        self._update_response_plot()
        self._update_metric_labels()

    def _apply_viewport(self) -> None:
        if self.current_segment is None:
            return
        seg = self.current_segment
        win_w = min(float(self.window_spin.value()), seg.duration_sec)
        t_start = max(seg.start_sec, min(self._playback_pos_s, seg.start_sec + seg.duration_sec - win_w))
        t_end = t_start + win_w
        self.plot_orig.setXRange(t_start, t_end, padding=0.0)

    def _update_spectrum_plots(self) -> None:
        if self.current_result is None:
            return
        res = self.current_result
        self.curve_fft_noisy.setData(res.spec_noisy.freqs_hz, res.spec_noisy.magnitude)
        self.curve_fft_ref.setData(res.spec_reference.freqs_hz, res.spec_reference.magnitude)
        self.curve_fft_filt.setData(res.spec_filtered.freqs_hz, res.spec_filtered.magnitude)

        view_mode = self.spec_view_combo.currentText()
        if view_mode.startswith("Baseline"):
            self.plot_fft.setXRange(0.0, 5.0, padding=0.02)
        elif view_mode.startswith("Power-line"):
            self.plot_fft.setXRange(45.0, 65.0, padding=0.02)
        else:
            self.plot_fft.setXRange(0.0, res.segment.fs / 2.0, padding=0.02)

    def _update_response_plot(self) -> None:
        if self.current_result is None:
            return
        fr = self.current_result.freq_response
        self.curve_resp.setData(fr.freqs_hz, fr.cascade_mag_db)
        self.plot_resp.setXRange(0.0, self.current_segment.fs / 2.0, padding=0.01)

    def _update_metric_labels(self) -> None:
        if self.current_result is None:
            return
        res = self.current_result
        hr_f = res.hr_filtered
        hr_a = res.hr_annotation
        dm = res.det_metrics_filtered
        hc = res.hr_cmp_filtered
        den = res.denoising_metrics

        self.metric_labels["avg_hr"].setText(
            f"{hr_f.avg_hr_bpm:.2f} BPM" if hr_f.valid else "N/A (<2 peaks)"
        )
        if hr_f.valid and len(hr_f.inst_hr_bpm) > 0:
            self.metric_labels["inst_hr"].setText(
                f"{hr_f.inst_hr_bpm[-1]:.1f} BPM (SD {hr_f.std_inst_hr_bpm:.1f})"
            )
        else:
            self.metric_labels["inst_hr"].setText("N/A")

        self.metric_labels["f1_score"].setText(f"{dm.f1:.4f} (P={dm.precision:.2f}, R={dm.recall:.2f})")
        self.metric_labels["hr_error"].setText(
            f"{hc.hr_abs_error_bpm:.2f} BPM" if hc.valid else "N/A"
        )
        if np.isfinite(den.snr_improvement_db):
            self.metric_labels["snr_imp"].setText(
                f"{den.snr_improvement_db:+.2f} dB ({den.input_snr_db:.1f}→{den.output_snr_db:.1f})"
            )
        else:
            self.metric_labels["snr_imp"].setText(f"Clean → Out {den.output_snr_db:.1f} dB")

        self.metric_labels["proc_time"].setText(f"{res.processing_time_ms:.2f} ms")
        self.metric_labels["ref_hr"].setText(
            f"{hr_a.avg_hr_bpm:.2f} BPM" if hr_a.valid else "N/A"
        )
        self.metric_labels["counts"].setText(f"TP={dm.tp} / FP={dm.fp} / FN={dm.fn}")

    def start_playback(self) -> None:
        self._is_playing = True
        self.btn_start.setEnabled(False)
        self.btn_pause.setEnabled(True)
        self._playback_timer.start()

    def pause_playback(self) -> None:
        self._is_playing = False
        self._playback_timer.stop()
        self.btn_start.setEnabled(True)
        self.btn_pause.setEnabled(False)

    def reset_playback(self) -> None:
        self.pause_playback()
        if self.current_segment is not None:
            self._playback_pos_s = self.current_segment.start_sec
            self._apply_viewport()

    def _on_playback_tick(self) -> None:
        if self.current_segment is None:
            return
        seg = self.current_segment
        win_w = min(float(self.window_spin.value()), seg.duration_sec)
        max_start = seg.start_sec + seg.duration_sec - win_w
        self._playback_pos_s += 0.10  # 2x real-time gentle scroll per 50 ms tick
        if self._playback_pos_s > max_start:
            self._playback_pos_s = seg.start_sec
        self._apply_viewport()


def run_gui_self_test(window: ECGDemoWindow, app: QtWidgets.QApplication) -> dict[str, Any]:
    """Exercise all interactive GUI features against the live bundled pipeline."""
    report: dict[str, Any] = {"checks": {}}

    # 1. Load all bundled MIT-BIH records
    loaded_records: list[str] = []
    for idx in range(window.record_combo.count()):
        window.record_combo.setCurrentIndex(idx)
        app.processEvents()
        assert window.current_segment is not None
        assert window.current_result is not None
        loaded_records.append(window.current_segment.record_id)
    report["checks"]["all_records_loaded"] = {
        "passed": loaded_records == list(ALL_RECORDS),
        "records": loaded_records,
    }

    # Return to Record 100, 0-60 s, Mixed Noise
    window.record_combo.setCurrentIndex(window.record_combo.findData("100"))
    window.segment_combo.setCurrentIndex(1)
    window._apply_preset("Mixed Noise")
    app.processEvents()

    # 2. Playback Start / Tick / Pause / Reset
    start_pos = window._playback_pos_s
    window.start_playback()
    active_after_start = window._playback_timer.isActive()
    window._on_playback_tick()
    pos_after_tick = window._playback_pos_s
    window.pause_playback()
    active_after_pause = window._playback_timer.isActive()
    window.reset_playback()
    pos_after_reset = window._playback_pos_s
    report["checks"]["playback"] = {
        "passed": bool(
            active_after_start
            and pos_after_tick > start_pos
            and (not active_after_pause)
            and pos_after_reset == window.current_segment.start_sec
        ),
        "start_pos": start_pos,
        "after_tick": pos_after_tick,
        "after_reset": pos_after_reset,
    }

    # 3. Individual and combined noise generation
    noise_cases: dict[str, float] = {}
    for label, bw, pli, pli_hz, hf in [
        ("bw_only", True, False, 50.0, False),
        ("pli_50_only", False, True, 50.0, False),
        ("pli_60_only", False, True, 60.0, False),
        ("hf_only", False, False, 50.0, True),
    ]:
        window.bw_check.setChecked(bw)
        window.pli_check.setChecked(pli)
        window.pli_freq_combo.setCurrentIndex(window.pli_freq_combo.findData(pli_hz))
        window.hf_check.setChecked(hf)
        app.processEvents()
        noise_std = float(np.std(window.current_result.noise_result.total_noise))
        noise_cases[label] = noise_std
    report["checks"]["noise_types"] = {
        "passed": all(v > 0.0 for v in noise_cases.values()),
        "noise_std_mv": noise_cases,
    }

    # 4. SNR slider verification
    window._apply_preset("Mixed Noise")
    app.processEvents()
    snr_vals: dict[int, float] = {}
    for snr_db in (20, 10, 5, 0):
        window.snr_slider.setValue(snr_db)
        app.processEvents()
        snr_vals[snr_db] = float(window.current_result.denoising_metrics.input_snr_db)
    snr_ok = all(abs(snr_vals[k] - float(k)) < 1e-4 for k in snr_vals)
    report["checks"]["snr_slider"] = {"passed": snr_ok, "measured_input_snr_db": snr_vals}

    # 5. FIR FFT vs FIR Time vs Butterworth IIR + HP/LP/BS switching
    window._apply_preset("Mixed Noise")
    app.processEvents()
    window.family_combo.setCurrentIndex(window.family_combo.findData("fir:fft"))
    app.processEvents()
    y_fir_fft = window.current_result.filtered_ecg.copy()

    window.family_combo.setCurrentIndex(window.family_combo.findData("fir:time"))
    app.processEvents()
    y_fir_time = window.current_result.filtered_ecg.copy()
    fft_time_max_diff = float(np.max(np.abs(y_fir_fft - y_fir_time)))

    window.family_combo.setCurrentIndex(window.family_combo.findData("iir:fft"))
    app.processEvents()
    iir_f1 = float(window.current_result.det_metrics_filtered.f1)

    window.hp_check.setChecked(False)
    app.processEvents()
    hp_off_cfg = window.build_configs()[1]
    window.hp_check.setChecked(True)
    window.lp_check.setChecked(False)
    app.processEvents()
    lp_off_cfg = window.build_configs()[1]
    window.lp_check.setChecked(True)
    window.bs_check.setChecked(False)
    app.processEvents()
    bs_off_cfg = window.build_configs()[1]
    window.bs_check.setChecked(True)
    app.processEvents()

    report["checks"]["filters_and_convolution"] = {
        "passed": bool(
            fft_time_max_diff < 1e-11
            and iir_f1 > 0.95
            and not hp_off_cfg.enable_hp
            and not lp_off_cfg.enable_lp
            and not bs_off_cfg.enable_bs
        ),
        "fir_fft_vs_time_max_diff_mv": fft_time_max_diff,
        "iir_f1": iir_f1,
    }

    # 6. R-peak detection & 100 ms width guard toggle on Record 113
    window.record_combo.setCurrentIndex(window.record_combo.findData("113"))
    window.segment_combo.setCurrentIndex(1)
    window._apply_preset("Mixed Noise")
    window.snr_slider.setValue(5)
    window.width_guard_check.setChecked(False)
    app.processEvents()
    f1_guard_off = float(window.current_result.det_metrics_filtered.f1)
    fp_guard_off = int(window.current_result.det_metrics_filtered.fp)

    window.width_guard_check.setChecked(True)
    window.width_slider.setValue(100)
    app.processEvents()
    f1_guard_on = float(window.current_result.det_metrics_filtered.f1)
    fp_guard_on = int(window.current_result.det_metrics_filtered.fp)
    avg_hr_113 = float(window.current_result.hr_filtered.avg_hr_bpm)
    inst_hr_valid = bool(
        window.current_result.hr_filtered.valid
        and len(window.current_result.hr_filtered.inst_hr_bpm) > 0
    )

    report["checks"]["rpeak_and_width_guard_rec113"] = {
        "passed": bool(
            f1_guard_on > f1_guard_off
            and fp_guard_on < fp_guard_off
            and np.isfinite(avg_hr_113)
            and inst_hr_valid
        ),
        "f1_guard_off": f1_guard_off,
        "fp_guard_off": fp_guard_off,
        "f1_guard_on": f1_guard_on,
        "fp_guard_on": fp_guard_on,
        "avg_hr_bpm": avg_hr_113,
    }

    # 7. FFT spectrum views & filter response data
    window.record_combo.setCurrentIndex(window.record_combo.findData("100"))
    fft_ranges: dict[str, list[float]] = {}
    for idx in range(window.spec_view_combo.count()):
        window.spec_view_combo.setCurrentIndex(idx)
        app.processEvents()
        x_range = window.plot_fft.viewRange()[0]
        fft_ranges[window.spec_view_combo.currentText()] = [float(x_range[0]), float(x_range[1])]
    window.spec_view_combo.setCurrentIndex(0)
    app.processEvents()
    fr = window.current_result.freq_response
    resp_ok = bool(len(fr.freqs_hz) > 100 and np.all(np.isfinite(fr.cascade_mag_db)))
    report["checks"]["fft_and_freq_response"] = {
        "passed": bool(len(fft_ranges) == 3 and resp_ok),
        "fft_ranges": fft_ranges,
        "freq_response_points": int(len(fr.freqs_hz)),
    }

    # 8. All 6 demo presets
    preset_f1: dict[str, float] = {}
    for preset_name in DEMO_PRESETS:
        window.preset_combo.setCurrentText(preset_name)
        app.processEvents()
        preset_f1[preset_name] = float(window.current_result.det_metrics_filtered.f1)
    report["checks"]["presets"] = {
        "passed": len(preset_f1) == len(DEMO_PRESETS) and all(v > 0.9 for v in preset_f1.values()),
        "preset_f1_rec100": preset_f1,
    }

    # Restore default Mixed Noise on Rec 100
    window.preset_combo.setCurrentText("Mixed Noise")
    window._apply_preset("Mixed Noise")
    app.processEvents()

    report["all_passed"] = all(c["passed"] for c in report["checks"].values())
    return report


def launch_gui(
    record_id: str = "100",
    preset: str = "Mixed Noise",
    offscreen_screenshot: str | None = None,
    self_test_output: str | None = None,
) -> int:
    """Launch the PySide6 interactive GUI, or run offscreen screenshot / self-test."""
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    _configure_application_font(app)
    window = ECGDemoWindow(initial_record=record_id, initial_preset=preset)
    window.show()
    app.processEvents()

    exit_code = 0
    if self_test_output:
        report = run_gui_self_test(window, app)
        out_path = Path(self_test_output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        if not report.get("all_passed", False):
            exit_code = 1

    if offscreen_screenshot:
        shot_path = Path(offscreen_screenshot)
        shot_path.parent.mkdir(parents=True, exist_ok=True)
        pixmap = window.grab()
        pixmap.save(str(shot_path))

    if self_test_output or offscreen_screenshot:
        window.close()
        return exit_code

    return app.exec()
