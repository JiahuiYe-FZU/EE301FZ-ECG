# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for ECG Signal Processing Lab (Windows x64 onedir)."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

block_cipher = None

project_root = Path(SPECPATH)

datas = [
    (str(project_root / "data" / "raw"), "data/raw"),
    (str(project_root / "data" / "DATA_LICENSE_AND_ATTRIBUTION.md"), "data"),
    (str(project_root / "assets" / "ecg_lab.ico"), "assets"),
    (str(project_root / "assets" / "ecg_lab.png"), "assets"),
]

hiddenimports = (
    collect_submodules("scipy.signal")
    + collect_submodules("scipy.fft")
    + [
        "scipy.special._cdflib",
        "wfdb",
        "wfdb.io",
        "pyqtgraph",
        "PySide6.QtSvg",
    ]
)

excludes = [
    "matplotlib",
    "PyQt5",
    "PyQt6",
    "tkinter",
    "torch",
    "tensorflow",
    "cv2",
    "sklearn",
    "pytest",
    "IPython",
    "jupyter",
    "notebook",
    "scipy.tests",
    "numpy.tests",
    "pyarrow",
    "numba",
    "llvmlite",
]

a = Analysis(
    [str(project_root / "main.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ECG_Signal_Processing_Lab",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(project_root / "assets" / "ecg_lab.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="ECG_Signal_Processing_Lab",
)
