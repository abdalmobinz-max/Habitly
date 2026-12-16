#!/usr/bin/env python3
"""Generate Habitly Pro ecosystem icon (assets/habitly.png & multi-res assets/habitly.ico)."""

from __future__ import annotations

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
PNG_PATH = ASSETS_DIR / "habitly.png"
ICO_PATH = ASSETS_DIR / "habitly.ico"

ICO_SIZES = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int, int]:
    r = int(round(c1[0] + (c2[0] - c1[0]) * t))
    g = int(round(c1[1] + (c2[1] - c1[1]) * t))
    b = int(round(c1[2] + (c2[2] - c1[2]) * t))
    return (r, g, b, 255)


def _draw_thick_round_segment(
    draw: ImageDraw.ImageDraw,
    p1: tuple[float, float],
    p2: tuple[float, float],
    width: float,
    color: tuple[int, int, int, int],
) -> None:
    draw.line([p1, p2], fill=color, width=int(round(width)))
    r = width / 2.0
    for px, py in (p1, p2):
        draw.ellipse([px - r, py - r, px + r, py + r], fill=color)


def render_habitly_icon(size: int = 1024) -> Image.Image:
    """Render high-res Habitly Pro squircle + lime checkmark + companion status dot."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    # Leave slight margin so the bottom-right status badge sits cleanly without clipping
    pad = int(round(size * 0.06))
    box_size = size - pad * 2
    radius = int(round(box_size * 0.28))

    # 1. Diagonal gradient background (#173e2f -> #255d46) clipped to rounded squircle
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad_px = grad.load()
    c_top = (0x17, 0x3E, 0x2F)
    c_bot = (0x25, 0x5D, 0x46)
    denom = max(1, (size - 1) * 2)
    for y in range(size):
        for x in range(size):
            t = (x + y) / denom
            grad_px[x, y] = _lerp_color(c_top, c_bot, t)

    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        fill=255,
    )

    squircle = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    squircle.paste(grad, (0, 0), mask)

    # Subtle outer/inner rim highlight for crisp separation on dark or light backgrounds
    rim = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    rim_draw = ImageDraw.Draw(rim)
    rim_draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        outline=(223, 242, 180, 52),
        width=max(2, int(round(size * 0.016))),
    )
    img = Image.alpha_composite(img, squircle)
    img = Image.alpha_composite(img, rim)

    # 2. Bold geometric checkmark in Habitly lime (#dff2b4)
    draw = ImageDraw.Draw(img)
    lime = (0xDF, 0xF2, 0xB4, 255)
    stroke_w = size * 0.115
    p_start = (size * 0.285, size * 0.515)
    p_mid = (size * 0.435, size * 0.665)
    p_end = (size * 0.725, size * 0.345)
    _draw_thick_round_segment(draw, p_start, p_mid, stroke_w, lime)
    _draw_thick_round_segment(draw, p_mid, p_end, stroke_w, lime)

    # 3. Bottom-right live ecosystem status dot (#34a853 with #9fe3b7 inner glow and #173e2f ring)
    dot_cx = size * 0.805
    dot_cy = size * 0.805
    outer_r = size * 0.145
    inner_r = size * 0.102
    highlight_r = size * 0.088

    # Deep forest ring matching #173e2f
    draw.ellipse(
        [dot_cx - outer_r, dot_cy - outer_r, dot_cx + outer_r, dot_cy + outer_r],
        fill=(0x17, 0x3E, 0x2F, 255),
    )
    # Emerald live dot (#34a853)
    draw.ellipse(
        [dot_cx - inner_r, dot_cy - inner_r, dot_cx + inner_r, dot_cy + inner_r],
        fill=(0x34, 0xA8, 0x53, 255),
    )
    # Subtle mint sheen (#9fe3b7) inside top-left of status dot
    draw.ellipse(
        [
            dot_cx - highlight_r * 0.78,
            dot_cy - highlight_r * 0.78,
            dot_cx + highlight_r * 0.52,
            dot_cy + highlight_r * 0.52,
        ],
        fill=(0x9F, 0xE3, 0xB7, 90),
    )

    return img


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    master = render_habitly_icon(1024)

    png_256 = master.resize((256, 256), Image.Resampling.LANCZOS)
    png_256.save(PNG_PATH, format="PNG")

    master.save(ICO_PATH, format="ICO", sizes=ICO_SIZES)
    print(f"Generated {PNG_PATH.relative_to(ROOT)} and {ICO_PATH.relative_to(ROOT)} with sizes {ICO_SIZES}")


if __name__ == "__main__":
    main()
