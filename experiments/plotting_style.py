"""Unified publication-quality Matplotlib plotting style and figure export utilities."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.config import FIGURES_DIR

PALETTE = {
    "ref": "#1F4E79",       # Deep Navy
    "noisy": "#D95F02",     # Warm Orange
    "filtered": "#1B9E77",  # Teal Green
    "accent": "#C0392B",    # Crimson (FP / Error)
    "purple": "#7570B3",    # Muted Violet (Band-stop / Secondary)
    "gray": "#4B5563",      # Slate Gray (Reference markers)
    "light_gray": "#CBD5E1",
}


def apply_style() -> None:
    """Apply clean, consistent, colorblind-safe Matplotlib styling."""
    plt.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "#334155",
        "axes.linewidth": 0.9,
        "axes.grid": True,
        "grid.color": "#E2E8F0",
        "grid.linestyle": "--",
        "grid.linewidth": 0.7,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
        "font.size": 10,
        "axes.titlesize": 11.5,
        "axes.titleweight": "semibold",
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 9,
        "legend.frameon": True,
        "legend.facecolor": "white",
        "legend.edgecolor": "#CBD5E1",
        "legend.framealpha": 0.92,
        "lines.linewidth": 1.35,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
    })


def save_figure(fig: plt.Figure, basename: str, figures_dir: Path = FIGURES_DIR) -> tuple[Path, Path]:
    """Save figure in both high-resolution PNG (300 DPI) and editable SVG vector format."""
    out_dir = Path(figures_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    png_path = out_dir / f"{basename}.png"
    svg_path = out_dir / f"{basename}.svg"
    fig.savefig(png_path, dpi=300, bbox_inches="tight")
    fig.savefig(svg_path, bbox_inches="tight")
    plt.close(fig)
    return png_path, svg_path
