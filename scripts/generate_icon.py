"""Generate multi-resolution Windows ICO and PNG application icons for ECG Signal Processing Lab."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from src.config import ASSETS_DIR


def build_icon_image(size: int = 256) -> Image.Image:
    """Render a crisp ECG waveform badge icon at the requested square resolution."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = max(2, int(round(size * 0.05)))
    radius = max(4, int(round(size * 0.18)))
    draw.rounded_rectangle(
        [pad, pad, size - pad - 1, size - pad - 1],
        radius=radius,
        fill=(31, 78, 121, 255),       # #1F4E79 deep navy
        outline=(203, 213, 225, 255),  # #CBD5E1 crisp light border
        width=max(1, int(round(size * 0.025))),
    )

    # Subtle baseline grid line
    mid_y = int(round(size * 0.56))
    grid_w = max(1, int(round(size * 0.012)))
    draw.line(
        [(int(size * 0.14), mid_y), (int(size * 0.86), mid_y)],
        fill=(71, 85, 105, 140),
        width=grid_w,
    )

    # Classic P-QRS-T waveform points normalized to [0, 1]
    pts_norm = [
        (0.12, 0.56),
        (0.24, 0.56),
        (0.29, 0.49),
        (0.34, 0.56),
        (0.41, 0.56),
        (0.45, 0.67),
        (0.51, 0.21),  # sharp R-peak
        (0.57, 0.77),  # S-valley
        (0.62, 0.56),
        (0.69, 0.56),
        (0.75, 0.44),  # T-wave
        (0.81, 0.56),
        (0.88, 0.56),
    ]
    pts = [(int(round(x * size)), int(round(y * size))) for x, y in pts_norm]
    stroke_w = max(2, int(round(size * 0.055)))
    draw.line(pts, fill=(16, 185, 129, 255), width=stroke_w, joint="curve")

    # Highlight R-peak apex
    rx, ry = pts[6]
    dot_r = max(2, int(round(size * 0.032)))
    draw.ellipse(
        [rx - dot_r, ry - dot_r, rx + dot_r, ry + dot_r],
        fill=(248, 250, 252, 255),
    )
    return img


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    master = build_icon_image(256)
    png_path = ASSETS_DIR / "ecg_lab.png"
    ico_path = ASSETS_DIR / "ecg_lab.ico"
    master.save(png_path, format="PNG")
    master.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Generated {png_path} and {ico_path}")


if __name__ == "__main__":
    main()
