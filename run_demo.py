"""One-click entry point for the interactive ECG Signal Processing Lab GUI."""

from __future__ import annotations

import argparse
import os

from gui.app import launch_gui


def main() -> int:
    parser = argparse.ArgumentParser(description="Launch ECG Signal Processing Lab")
    parser.add_argument("--record", default="100", help="Initial MIT-BIH record ID (default: 100)")
    parser.add_argument("--preset", default="Mixed Noise", help="Initial demo preset name")
    parser.add_argument(
        "--offscreen-screenshot",
        "--screenshot",
        dest="offscreen_screenshot",
        default=None,
        help="Render GUI, save screenshot to path, and exit.",
    )
    parser.add_argument(
        "--self-test",
        default=None,
        help="Run end-to-end automated GUI/DSP self-test, write JSON report to path, and exit.",
    )
    args = parser.parse_args()
    if args.offscreen_screenshot or args.self_test:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return launch_gui(
        record_id=args.record,
        preset=args.preset,
        offscreen_screenshot=args.offscreen_screenshot,
        self_test_output=args.self_test,
    )


if __name__ == "__main__":
    raise SystemExit(main())
