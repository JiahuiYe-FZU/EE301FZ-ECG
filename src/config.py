"""Central configuration, constants, and unified default parameters for EE301FZ_ECG."""

from __future__ import annotations

from pathlib import Path
import sys


def get_resource_root() -> Path:
    """Resolve resource root for both source execution and PyInstaller frozen builds."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent.parent


PROJECT_ROOT = get_resource_root()
ASSETS_DIR = PROJECT_ROOT / "assets"
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
RESULTS_DIR = PROJECT_ROOT / "results"
FIGURES_DIR = RESULTS_DIR / "figures"
TABLES_DIR = RESULTS_DIR / "tables"
LOGS_DIR = RESULTS_DIR / "logs"

# Dataset metadata (PhysioNet MIT-BIH Arrhythmia Database v1.0.0)
MITDB_PN_DIR = "mitdb"
FS = 360.0
DEFAULT_LEAD = "MLII"
DEFAULT_START_SEC = 0.0
DEFAULT_DURATION_SEC = 60.0

# Strict Dev vs. Held-out Test vs. Offline Temporal Confirmation separation.
DEV_RECORDS = ["100", "101", "105"]
TEST_RECORDS = ["103", "106", "108", "113", "115", "119", "234"]
CONFIRM_RECORDS = ["112", "117", "123", "209"]
CONFIRM_WINDOWS_SEC = [600.0, 1200.0]
ALL_RECORDS = DEV_RECORDS + TEST_RECORDS

RECORD_NOTES = {
    "100": "Dev | Normal sinus rhythm with occasional APCs (primary benchmark)",
    "101": "Dev | Normal sinus rhythm with mild baseline drift and artifacts",
    "105": "Dev | Normal rhythm with pronounced noise and PVC episodes",
    "103": "Test | Normal sinus rhythm with clean high-amplitude R-peaks",
    "106": "Test | Normal beats with prominent T-waves in 0-60 s; frequent PVCs occur after 60 s",
    "108": "Test | Challenging low-amplitude / inverted-morphology QRS with baseline shift",
    "113": "Test | Normal sinus rhythm with pronounced T-waves (~60 BPM)",
    "115": "Test | Normal sinus rhythm with stable QRS morphology",
    "119": "Test | Normal sinus rhythm with frequent PVCs (trigeminy/bigeminy)",
    "234": "Test | Higher-rate normal rhythm (~90+ BPM)",
    "112": "Confirm | Independent MIT-BIH MLII confirmation record (normal sinus rhythm)",
    "117": "Confirm | Independent MIT-BIH MLII confirmation record (normal sinus rhythm)",
    "123": "Confirm | Independent MIT-BIH MLII confirmation record (normal sinus rhythm with occasional PVCs)",
    "209": "Confirm | Independent MIT-BIH MLII confirmation record (normal sinus rhythm with APCs)",
}

# Official 18 MIT-BIH beat annotation symbols.
# Excludes non-beat markers ('+', '~', '|', 'x', etc.) and '?' (WFDB Learning marker, code 30).
BEAT_SYMBOLS = frozenset({
    "N", "L", "R", "B",
    "A", "a", "J", "S",
    "V", "r", "F",
    "e", "j", "n", "E",
    "/", "f", "Q",
})

# Default noise simulation parameters
DEFAULT_BW_FREQ_HZ = 0.25
DEFAULT_PLI_FREQ_HZ = 50.0
DEFAULT_HF_BAND_HZ = (60.0, 150.0)
DEFAULT_BW_AMP_MV = 0.30
DEFAULT_PLI_AMP_MV = 0.15
DEFAULT_HF_AMP_MV = 0.10
DEFAULT_SEED = 42

# Default classical filter parameters (verified at fs = 360 Hz)
DEFAULT_HP_CUTOFF_HZ = 0.5
DEFAULT_LP_CUTOFF_HZ = 40.0
DEFAULT_BS_CENTER_HZ = 50.0
DEFAULT_BS_HALF_BW_HZ = 3.0

# Tap count M vs. filter order N = M - 1 (odd M gives even order N and integer delay N/2):
DEFAULT_FIR_HP_TAPS = 1441  # 1441 taps / order 1440 (group delay = 720 samples)
DEFAULT_FIR_LP_TAPS = 101   # 101 taps / order 100 (group delay = 50 samples)
DEFAULT_FIR_BS_TAPS = 301   # 301 taps / order 300 (group delay = 150 samples)
DEFAULT_FIR_WINDOW = "hamming"

DEFAULT_IIR_HP_ORDER = 2
DEFAULT_IIR_LP_ORDER = 3
DEFAULT_IIR_BS_ORDER = 2
DEFAULT_IIR_BS_HALF_BW_HZ = 2.0

# Default R-peak detection & evaluation parameters (single physical rule across all records)
DEFAULT_THRESHOLD_FACTOR = 0.45
DEFAULT_PROMINENCE_RATIO = 0.75
DEFAULT_REFRACTORY_MS = 250.0
# Dev beats have FWHM 19.4-46.0 ms; 100 ms provides >2x safety margin while rejecting broad T-waves (95-150 ms).
DEFAULT_MAX_PEAK_WIDTH_MS = 100.0
DEFAULT_MATCH_TOLERANCE_MS = 100.0
MIN_RR_SEC = 0.25
MAX_RR_SEC = 2.50

# Experiment parameter grids
EXP5_SNR_LEVELS_DB = [20.0, 10.0, 5.0, 0.0]
EXP5_SEEDS = [42, 43, 44]
