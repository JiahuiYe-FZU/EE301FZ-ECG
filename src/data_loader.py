"""MIT-BIH Arrhythmia Database acquisition, validation, and segment loading.

Note on reference signals:
    Raw MIT-BIH recordings are real physiological recordings that already contain
    minor acquisition noise or baseline drift; throughout this project they are
    treated as the *original reference ECG* rather than an idealized noiseless signal.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Iterable, Optional

import numpy as np
import pandas as pd
import wfdb

from .config import (
    ALL_RECORDS,
    BEAT_SYMBOLS,
    CONFIRM_RECORDS,
    DEFAULT_DURATION_SEC,
    DEFAULT_LEAD,
    DEFAULT_START_SEC,
    DEV_RECORDS,
    MITDB_PN_DIR,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    RECORD_NOTES,
    TEST_RECORDS,
)


@dataclass
class ECGSegment:
    """Loaded ECG segment and filtered expert beat annotations."""

    record_id: str
    split: str
    lead: str
    fs: float
    start_sec: float
    duration_sec: float
    start_sample: int
    end_sample: int
    time_s: np.ndarray
    raw_signal_mv: np.ndarray
    reference_ecg: np.ndarray
    dc_offset_mv: float
    beat_samples: np.ndarray
    beat_symbols: list[str]
    excluded_nonbeat_count: int
    excluded_symbols_counts: dict[str, int]
    available_leads: list[str]
    total_record_samples: int
    note: str


def _record_files_present(record_id: str, raw_dir: Path) -> bool:
    """Check whether header, signal, and annotation files exist locally."""
    return all((raw_dir / f"{record_id}.{ext}").is_file() for ext in ("hea", "dat", "atr"))


def download_mitbih_records(
    records: Iterable[str] = ALL_RECORDS,
    raw_dir: Path = RAW_DATA_DIR,
    overwrite: bool = False,
) -> list[str]:
    """Download required MIT-BIH records (.hea, .dat, .atr) from PhysioNet if missing."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    record_list = [str(r) for r in records]
    missing = [r for r in record_list if overwrite or not _record_files_present(r, raw_dir)]

    if missing:
        wfdb.dl_database(MITDB_PN_DIR, dl_dir=str(raw_dir), records=missing)

    still_missing = [r for r in record_list if not _record_files_present(r, raw_dir)]
    if still_missing:
        raise FileNotFoundError(
            f"Failed to download complete MIT-BIH files for records: {still_missing}"
        )
    return record_list


def ensure_record_available(record_id: str, raw_dir: Path = RAW_DATA_DIR) -> Path:
    """Ensure a single record is available locally and return its base path."""
    raw_dir = Path(raw_dir)
    if not _record_files_present(record_id, raw_dir):
        download_mitbih_records([record_id], raw_dir=raw_dir)
    return raw_dir / record_id


def load_ecg_segment(
    record_id: str,
    start_sec: float = DEFAULT_START_SEC,
    duration_sec: float = DEFAULT_DURATION_SEC,
    lead: str = DEFAULT_LEAD,
    remove_dc: bool = True,
    raw_dir: Path = RAW_DATA_DIR,
) -> ECGSegment:
    """Load an ECG segment and its expert beat-only annotations.

    Non-beat MIT-BIH annotations (e.g., rhythm '+', noise '~', artifacts '|') are
    excluded from reference R-peak positions and logged in ``excluded_symbols_counts``.
    """
    record_id = str(record_id)
    base_path = ensure_record_available(record_id, raw_dir=raw_dir)
    header = wfdb.rdheader(str(base_path))
    fs = float(header.fs)
    total_len = int(header.sig_len)

    if lead not in header.sig_name:
        raise ValueError(
            f"Lead '{lead}' not found in record {record_id}. Available: {header.sig_name}"
        )
    lead_idx = header.sig_name.index(lead)

    start_sample = max(0, int(round(start_sec * fs)))
    if duration_sec <= 0:
        raise ValueError(f"duration_sec must be positive, got {duration_sec}")
    end_sample = min(total_len, start_sample + int(round(duration_sec * fs)))
    if end_sample <= start_sample:
        raise ValueError(
            f"Empty sample range [{start_sample}, {end_sample}) for record {record_id}"
        )

    rec = wfdb.rdrecord(
        str(base_path),
        sampfrom=start_sample,
        sampto=end_sample,
        channels=[lead_idx],
    )
    raw_sig = np.asarray(rec.p_signal[:, 0], dtype=np.float64)
    if not np.all(np.isfinite(raw_sig)):
        raise ValueError(f"Non-finite values encountered in record {record_id}")

    dc_offset = float(np.mean(raw_sig))
    ref_sig = raw_sig - dc_offset if remove_dc else raw_sig.copy()
    time_s = np.arange(len(raw_sig), dtype=np.float64) / fs + (start_sample / fs)

    ann = wfdb.rdann(str(base_path), "atr", sampfrom=start_sample, sampto=end_sample)
    beat_samples_list: list[int] = []
    beat_symbols_list: list[str] = []
    excluded_counter: Counter[str] = Counter()

    for samp, sym in zip(ann.sample, ann.symbol):
        rel_samp = int(samp) - start_sample
        if 0 <= rel_samp < len(raw_sig):
            if sym in BEAT_SYMBOLS:
                beat_samples_list.append(rel_samp)
                beat_symbols_list.append(str(sym))
            else:
                excluded_counter[str(sym)] += 1

    if record_id in DEV_RECORDS:
        split = "dev"
    elif record_id in TEST_RECORDS:
        split = "test"
    elif record_id in CONFIRM_RECORDS:
        split = "confirm"
    else:
        split = "other"
    return ECGSegment(
        record_id=record_id,
        split=split,
        lead=lead,
        fs=fs,
        start_sec=start_sample / fs,
        duration_sec=len(raw_sig) / fs,
        start_sample=start_sample,
        end_sample=end_sample,
        time_s=time_s,
        raw_signal_mv=raw_sig,
        reference_ecg=ref_sig,
        dc_offset_mv=dc_offset,
        beat_samples=np.asarray(beat_samples_list, dtype=np.int64),
        beat_symbols=beat_symbols_list,
        excluded_nonbeat_count=int(sum(excluded_counter.values())),
        excluded_symbols_counts=dict(excluded_counter),
        available_leads=list(header.sig_name),
        total_record_samples=total_len,
        note=RECORD_NOTES.get(record_id, "MIT-BIH record"),
    )


def build_dataset_manifest(
    records: Iterable[str] = ALL_RECORDS,
    start_sec: float = DEFAULT_START_SEC,
    duration_sec: float = DEFAULT_DURATION_SEC,
    lead: str = DEFAULT_LEAD,
    raw_dir: Path = RAW_DATA_DIR,
    out_dir: Path = PROCESSED_DATA_DIR,
) -> pd.DataFrame:
    """Download, verify integrity, filter beat annotations, and save dataset manifest."""
    record_list = download_mitbih_records(records, raw_dir=raw_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for rec_id in record_list:
        seg = load_ecg_segment(
            rec_id,
            start_sec=start_sec,
            duration_sec=duration_sec,
            lead=lead,
            raw_dir=raw_dir,
        )
        sym_counts = dict(Counter(seg.beat_symbols))
        rows.append({
            "record_id": seg.record_id,
            "split": seg.split,
            "source": "PhysioNet MIT-BIH Arrhythmia Database v1.0.0",
            "lead": seg.lead,
            "available_leads": ",".join(seg.available_leads),
            "fs_hz": seg.fs,
            "total_record_samples": seg.total_record_samples,
            "total_record_duration_s": round(seg.total_record_samples / seg.fs, 2),
            "segment_start_s": seg.start_sec,
            "segment_duration_s": seg.duration_sec,
            "segment_samples": len(seg.reference_ecg),
            "dc_offset_mv": round(seg.dc_offset_mv, 6),
            "ref_std_mv": round(float(np.std(seg.reference_ecg)), 6),
            "num_beats": int(len(seg.beat_samples)),
            "beat_symbol_counts": json.dumps(sym_counts, ensure_ascii=False),
            "excluded_nonbeat_count": seg.excluded_nonbeat_count,
            "excluded_symbols_counts": json.dumps(seg.excluded_symbols_counts, ensure_ascii=False),
            "is_finite": bool(np.all(np.isfinite(seg.reference_ecg))),
            "note": seg.note,
        })

    df = pd.DataFrame(rows)
    df.to_csv(out_dir / "dataset_manifest.csv", index=False)
    manifest_json = {
        "database": "MIT-BIH Arrhythmia Database v1.0.0",
        "url": "https://physionet.org/content/mitdb/1.0.0/",
        "reference_signal_disclaimer": (
            "Original MIT-BIH recordings are real physiological signals used as "
            "practical reference signals, not idealized noiseless ground truth."
        ),
        "records": rows,
    }
    (out_dir / "dataset_manifest.json").write_text(
        json.dumps(manifest_json, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return df


if __name__ == "__main__":
    manifest_df = build_dataset_manifest()
    print(manifest_df[["record_id", "split", "lead", "fs_hz", "segment_samples", "num_beats", "excluded_nonbeat_count", "is_finite"]].to_string(index=False))
