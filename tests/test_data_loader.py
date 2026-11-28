"""Tests for MIT-BIH dataset downloading, metadata validation, and beat annotation filtering."""

from __future__ import annotations

import json

import numpy as np

from src.config import ALL_RECORDS, BEAT_SYMBOLS, PROCESSED_DATA_DIR
from src.data_loader import load_ecg_segment


def test_all_selected_records_load_cleanly():
    for rec_id in ALL_RECORDS:
        seg = load_ecg_segment(rec_id, start_sec=0.0, duration_sec=60.0)
        assert seg.fs == 360.0
        assert seg.lead == "MLII"
        assert "MLII" in seg.available_leads
        assert len(seg.reference_ecg) == 360 * 60
        assert np.all(np.isfinite(seg.reference_ecg))
        assert len(seg.beat_samples) > 30
        assert all(sym in BEAT_SYMBOLS for sym in seg.beat_symbols)


def test_nonbeat_annotations_are_excluded_for_record_100():
    seg = load_ecg_segment("100", start_sec=0.0, duration_sec=60.0)
    assert seg.excluded_nonbeat_count >= 1
    assert "+" in seg.excluded_symbols_counts
    assert "+" not in seg.beat_symbols


def test_beat_symbols_whitelist_excludes_question_mark():
    assert "?" not in BEAT_SYMBOLS
    assert len(BEAT_SYMBOLS) == 18


def test_dataset_manifest_exists_and_valid():
    csv_path = PROCESSED_DATA_DIR / "dataset_manifest.csv"
    json_path = PROCESSED_DATA_DIR / "dataset_manifest.json"
    assert csv_path.is_file()
    assert json_path.is_file()
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(payload["records"]) == len(ALL_RECORDS)
    assert "reference" in payload["reference_signal_disclaimer"].lower()
