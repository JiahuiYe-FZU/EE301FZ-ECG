"""Automated offscreen tests verifying the classic 3-column GUI, controls, and real DSP coupling."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtWidgets

from gui.app import ECGDemoWindow, run_gui_self_test
from gui.presets import DEMO_PRESETS
from src.config import ASSETS_DIR, LOGS_DIR
from src.pipeline import run_ecg_pipeline


def _get_app() -> QtWidgets.QApplication:
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_gui_presets_and_real_pipeline_consistency():
    app = _get_app()
    win = ECGDemoWindow(initial_record="100", initial_preset="Mixed Noise")
    win.show()
    app.processEvents()

    for preset_name in DEMO_PRESETS:
        win.preset_combo.setCurrentText(preset_name)
        app.processEvents()
        assert win.current_result is not None
        noise_cfg, filter_cfg, det_cfg = win.build_configs()
        direct = run_ecg_pipeline(win.current_segment, noise_cfg, filter_cfg, det_cfg)
        assert abs(win.current_result.det_metrics_filtered.f1 - direct.det_metrics_filtered.f1) < 1e-12
        assert f"{direct.det_metrics_filtered.f1:.4f}" in win.metric_labels["f1_score"].text()
        assert f"{direct.hr_filtered.avg_hr_bpm:.2f}" in win.metric_labels["avg_hr"].text()

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    win.preset_combo.setCurrentText("Mixed Noise")
    app.processEvents()
    pixmap = win.grab()
    pixmap.save(str(LOGS_DIR / "gui_offscreen_preview.png"))
    pixmap.save(str(ASSETS_DIR / "gui_preview.png"))
    win.close()


def test_gui_controls_playback_resize_and_width_guard():
    app = _get_app()
    win = ECGDemoWindow(initial_record="100", initial_preset="Mixed Noise")
    win.show()
    app.processEvents()

    # Toggle filters, SNR, and width guard
    win.snr_slider.setValue(0)
    win.lp_fc_slider.setValue(30)
    win.thr_slider.setValue(50)
    win.width_slider.setValue(120)
    win.hp_check.setChecked(False)
    app.processEvents()

    noise_cfg, filter_cfg, det_cfg = win.build_configs()
    assert noise_cfg.target_snr_db == 0.0
    assert filter_cfg.lp_cutoff_hz == 30.0
    assert filter_cfg.enable_hp is False
    assert abs(det_cfg.threshold_factor - 0.50) < 1e-6
    assert det_cfg.max_peak_width_ms == 120.0

    # Extreme severe noise & threshold -> no crash
    win.snr_slider.setValue(-5)
    win.thr_slider.setValue(85)
    win.width_guard_check.setChecked(False)
    app.processEvents()
    assert win.build_configs()[2].max_peak_width_ms is None
    assert win.current_result is not None

    # Restore valid preset & verify Start / Tick / Pause / Reset playback
    win._apply_preset("Mixed Noise")
    app.processEvents()
    start_pos = win._playback_pos_s
    win.start_playback()
    assert win._playback_timer.isActive()
    win._on_playback_tick()
    assert win._playback_pos_s > start_pos
    win.pause_playback()
    assert not win._playback_timer.isActive()
    win.reset_playback()
    assert win._playback_pos_s == win.current_segment.start_sec

    # Verify resize safety
    win.resize(1280, 760)
    app.processEvents()
    win.resize(1520, 920)
    app.processEvents()

    # Verify switching Filter Family to IIR then applying Mixed Noise resets back to FIR FFT
    win.family_combo.setCurrentIndex(win.family_combo.findData("iir:fft"))
    app.processEvents()
    assert win.build_configs()[1].family == "iir"
    win._apply_preset("Mixed Noise")
    app.processEvents()
    assert win.build_configs()[1].family == "fir"
    assert win.build_configs()[1].conv_method == "fft"

    # Run comprehensive built-in self-test (all 10 records, Rec 113 width guard, FIR FFT vs Time, etc.)
    report = run_gui_self_test(win, app)
    assert report["all_passed"] is True
    assert report["checks"]["filters_and_convolution"]["fir_fft_vs_time_max_diff_mv"] < 1e-11
    assert report["checks"]["rpeak_and_width_guard_rec113"]["f1_guard_on"] > 0.97
    win.close()
