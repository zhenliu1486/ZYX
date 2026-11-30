#!/usr/bin/env python3
"""Render a signature card: what a .cube does to a neutral test chart.

The chart is synthetic on purpose - it contains no third-party photography, so
the card can ship with the repo and still show tone, hue and chroma behaviour.

    python3 make_demo.py --cube ../presets/lumix-flat-film-v1/canon-neutral-33.cube \
                         --out ../presets/lumix-flat-film-v1/signature-card.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from look_engine import apply_cube  # noqa: E402

CJK_FONTS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
]

PATCHES = [
    ("肤色", (224, 172, 146)),
    ("白墙", (235, 232, 225)),
    ("天空", (120, 170, 215)),
    ("植被", (86, 120, 62)),
    ("红砖", (150, 74, 52)),
    ("阴影", (28, 30, 32)),
    ("红", (196, 58, 52)),
    ("黄", (222, 182, 66)),
    ("绿", (72, 140, 76)),
    ("青", (72, 160, 180)),
    ("蓝", (52, 86, 170)),
    ("品红", (170, 76, 140)),
]


def _font(size: int):
    for p in CJK_FONTS:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def build_chart(w: int = 720) -> np.ndarray:
    """Gray wedge + 12 patches, float 0-1."""
    pad = 24
    wedge_h = 90
    rows, cols = 3, 4
    cell = (w - pad * (cols + 1)) // cols
    chart_h = pad + wedge_h + pad + rows * cell + pad

    img = np.ones((chart_h, w, 3), dtype=np.float64) * 0.12

    # gray wedge
    y0 = pad
    ramp = np.linspace(0, 1, w - pad * 2)
    img[y0 : y0 + wedge_h, pad : w - pad, :] = ramp[None, :, None]

    # patches
    y = pad + wedge_h + pad
    for i, (_, rgb) in enumerate(PATCHES):
        r, c = divmod(i, cols)
        x0 = pad + c * (cell + pad)
        yy0 = y + r * (cell + pad)
        img[yy0 : yy0 + cell, x0 : x0 + cell, :] = np.array(rgb, dtype=np.float64) / 255.0
    return img


def render(cube: Path, out: Path, title: str):
    before = build_chart()
    after = apply_cube(before, str(cube))

    h, w, _ = before.shape
    gap, margin, header, footer = 28, 32, 110, 190
    canvas_w = margin * 2 + w * 2 + gap
    canvas_h = header + h + footer

    canvas = Image.new("RGB", (canvas_w, canvas_h), (18, 18, 20))
    draw = ImageDraw.Draw(canvas)

    canvas.paste(Image.fromarray((before * 255).round().astype(np.uint8)), (margin, header))
    canvas.paste(Image.fromarray((after * 255).round().astype(np.uint8)), (margin + w + gap, header))

    f_title = _font(34)
    f_label = _font(26)
    f_small = _font(22)

    draw.text((margin, 26), title, font=f_title, fill=(240, 240, 240))
    draw.text((margin, header - 36), "原图（中性底）", font=f_label, fill=(190, 190, 195))
    draw.text((margin + w + gap, header - 36), "套用后", font=f_label, fill=(190, 190, 195))

    # patch captions: dark band behind the text so light patches stay readable
    cell = (w - 24 * 5) // 4
    y_base = header + 24 + 90 + 24
    for i, (name, _) in enumerate(PATCHES):
        r, c = divmod(i, 4)
        for x_off in (0, w + gap):
            x0 = margin + 24 + x_off + c * (cell + 24)
            yy = y_base + r * (cell + 24) + cell - 30
            draw.rectangle([x0, yy, x0 + 74, yy + 28], fill=(0, 0, 0))
            draw.text((x0 + 8, yy + 2), name, font=f_small, fill=(255, 255, 255))

    # footer numbers
    luma_b = before.mean(axis=2) * 255
    luma_a = after.mean(axis=2) * 255
    notes = [
        f"黑位 p0.1：{np.percentile(luma_b, 0.1):.0f} → {np.percentile(luma_a, 0.1):.0f}",
        f"中调 p50：{np.percentile(luma_b, 50):.0f} → {np.percentile(luma_a, 50):.0f}",
        f"白点 p99.9：{np.percentile(luma_b, 99.9):.0f} → {np.percentile(luma_a, 99.9):.0f}",
        "绿→黄、绿/蓝彩度下降、暗部微绿黄、高光微暖",
    ]
    y = header + h + 34
    for i, t in enumerate(notes):
        draw.text((margin + (i % 2) * (canvas_w // 2 - 60), y + (i // 2) * 40), t, font=f_small, fill=(200, 200, 205))

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    print(f"wrote {out}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cube", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Look 签名卡 · 中性底 → 套用后")
    args = ap.parse_args()
    render(Path(args.cube), Path(args.out), args.title)


if __name__ == "__main__":
    main()
