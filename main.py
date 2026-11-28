"""Standalone Windows & source entry point for ECG Signal Processing Lab."""

from __future__ import annotations

import multiprocessing

from run_demo import main as run_demo_main


if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(run_demo_main())
