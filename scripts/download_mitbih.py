"""CLI helper to download and verify the MIT-BIH Arrhythmia Database subset."""

from __future__ import annotations

from src.data_loader import build_dataset_manifest


def main() -> int:
    df = build_dataset_manifest()
    print(
        df[
            [
                "record_id",
                "split",
                "lead",
                "fs_hz",
                "segment_samples",
                "num_beats",
                "excluded_nonbeat_count",
                "is_finite",
            ]
        ].to_string(index=False)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
