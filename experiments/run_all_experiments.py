"""Run all 6 ECG DSP experiments sequentially and log summary outputs."""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import LOGS_DIR
from src.data_loader import build_dataset_manifest
from experiments.exp1_denoising_basics import run_exp1
from experiments.exp2_filter_comparison import run_exp2
from experiments.exp3_convolution_validation import run_exp3
from experiments.exp4_rpeak_and_hr import run_exp4
from experiments.exp5_snr_robustness import run_exp5
from experiments.exp6_parameter_sensitivity import run_exp6
from experiments.exp7_snr_control_analysis import run_exp7


def run_all() -> None:
    """Ensure dataset manifest exists and run Experiments 1–7 with logging."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOGS_DIR / "experiments_run.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.FileHandler(log_path, mode="w", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    t_start = time.perf_counter()
    logging.info("Ensuring MIT-BIH dataset manifest...")
    manifest_df = build_dataset_manifest()
    logging.info("Dataset manifest ready: %d records", len(manifest_df))

    for name, fn in [
        ("Experiment 1: Basic Denoising", run_exp1),
        ("Experiment 2: Filter Comparison", run_exp2),
        ("Experiment 3: Dual-Domain Convolution", run_exp3),
        ("Experiment 4: R-Peak & Heart Rate (10 Core + 4 Confirm)", run_exp4),
        ("Experiment 5: SNR Robustness (20/10/5/0 dB)", run_exp5),
        ("Experiment 6: Parameter Sensitivity (Dev Split)", run_exp6),
        ("Experiment 7: Clean-Ref SNR Control & Decomposition", run_exp7),
    ]:
        t0 = time.perf_counter()
        logging.info("Starting %s ...", name)
        out = fn()
        elapsed = time.perf_counter() - t0
        logging.info("Completed %s in %.2f s", name, elapsed)
        if name.startswith("Experiment 4"):
            logging.info("Exp 4 per-record summary:\n%s", out[["record_id", "split", "base_filt_f1", "filt_f1", "base_filt_fp", "filt_fp", "filt_hr_abs_err_bpm"]].to_string(index=False))
        elif name.startswith("Experiment 5"):
            logging.info("Exp 5 summary:\n%s", out[1].to_string(index=False))
        elif name.startswith("Experiment 7"):
            logging.info("Exp 7 summary:\n%s", out[1].to_string(index=False))

    logging.info("All 7 experiments finished in %.2f s.", time.perf_counter() - t_start)


if __name__ == "__main__":
    run_all()
