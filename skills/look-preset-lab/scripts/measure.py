#!/usr/bin/env python3
"""Acceptance metrics for a look preset.

Two jobs:

1. `signature` — describe what a preset or .cube actually does, independent of
   any photo: tone transfer on a neutral ramp, neutral drift, chroma gain and
   hue rotation at six hue anchors, gamut clip fraction.
2. `images` / `check` — measure finished photos with the five indicators the
   preset was designed against (black level, white point, midtone, mean chroma,
   shadow / highlight cast, green hue).

Usage:
    python3 measure.py signature presets/<id>/canon-neutral-33.cube
    python3 measure.py images ./shots/after
    python3 measure.py check ./shots/before ./shots/after
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from look_engine import Look, apply_cube, lab_to_rgb, load_cube, rgb_to_lab  # noqa: E402

IMG_EXT = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp", ".heic", ".heif"}


def _read_image(path):
    from PIL import Image

    im = Image.open(path).convert("RGB")
    return np.asarray(im, dtype=np.float64) / 255.0


def _luma(rgb):
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def image_metrics(rgb):
    """The five acceptance indicators, plus green hue."""
    luma = _luma(rgb) * 255.0
    lab = rgb_to_lab(rgb)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    C = np.hypot(a, b)

    # HSV hue for the green family (matches how the reference was measured)
    mx = rgb.max(axis=-1)
    mn = rgb.min(axis=-1)
    diff = mx - mn
    safe = np.maximum(diff, 1e-9)
    r, g, bl = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    h = np.zeros_like(mx)
    m = (mx == r) & (diff > 1e-6)
    h[m] = ((g[m] - bl[m]) / safe[m]) % 6
    m = (mx == g) & (diff > 1e-6)
    h[m] = ((bl[m] - r[m]) / safe[m]) + 2
    m = (mx == bl) & (diff > 1e-6)
    h[m] = ((r[m] - g[m]) / safe[m]) + 4
    hsv_h = (h * 60) % 360
    sat = np.where(mx > 0, diff / np.maximum(mx, 1e-9), 0)

    green = (hsv_h >= 60) & (hsv_h < 170) & (sat > 0.2) & (mx > 0.15)
    shadow = L < 30
    highlight = L > 80

    return {
        "luma_p1": float(np.percentile(luma, 1)),
        "luma_p5": float(np.percentile(luma, 5)),
        "luma_p50": float(np.percentile(luma, 50)),
        "luma_p95": float(np.percentile(luma, 95)),
        "luma_p99": float(np.percentile(luma, 99)),
        "mean_chroma_lab": float(C.mean()),
        "green_share": float(green.mean()),
        "shadow_a": float(a[shadow].mean()) if shadow.any() else 0.0,
        "shadow_b": float(b[shadow].mean()) if shadow.any() else 0.0,
        "highlight_a": float(a[highlight].mean()) if highlight.any() else 0.0,
        "highlight_b": float(b[highlight].mean()) if highlight.any() else 0.0,
        "green_hue_hsv": float(hsv_h[green].mean()) if green.any() else float("nan"),
    }


def signature_from_look(look: Look, size: int = 65):
    axis = np.linspace(0, 1, size)
    r, g, b = np.meshgrid(axis, axis, axis, indexing="ij")
    grid = np.stack([r, g, b], -1).reshape(-1, 3)
    out = look.apply(grid)
    clipped = np.mean((out <= 1e-6) | (out >= 1 - 1e-6))

    ramp = np.linspace(0, 1, 21)
    neutral = np.stack([ramp, ramp, ramp], -1)
    lab_in = rgb_to_lab(neutral)
    lab_out = rgb_to_lab(look.apply(neutral))
    tone = [
        {
            "in_srgb": round(float(ramp[i] * 255), 1),
            "out_srgb": round(float(look.apply(neutral)[i, 0] * 255), 1),
            "L_in": round(float(lab_in[i, 0]), 1),
            "L_out": round(float(lab_out[i, 0]), 1),
            "a_drift": round(float(lab_out[i, 1]), 2),
            "b_drift": round(float(lab_out[i, 2]), 2),
        }
        for i in range(0, 21, 2)
    ]

    anchors = {
        "red": 30,
        "yellow": 95,
        "green": 135,
        "cyan": 205,
        "blue": 290,
        "magenta": 330,
    }
    rows = []
    for name, hue in anchors.items():
        L0, C0 = 55.0, 24.0
        a0 = C0 * np.cos(np.radians(hue))
        b0 = C0 * np.sin(np.radians(hue))
        rgb = lab_to_rgb(np.array([[L0, a0, b0]]))
        lab1 = rgb_to_lab(rgb)
        # transform the patch itself (gamut-clipped), then measure the delta
        out_rgb = look.apply(rgb)
        lab2 = rgb_to_lab(out_rgb)
        C1 = float(np.hypot(lab2[0, 1], lab2[0, 2]))
        h1 = float(np.degrees(np.arctan2(lab2[0, 2], lab2[0, 1])) % 360)
        Cin = float(np.hypot(lab1[0, 1], lab1[0, 2]))
        hin = float(np.degrees(np.arctan2(lab1[0, 2], lab1[0, 1])) % 360)
        d = (h1 - hin + 180) % 360 - 180
        rows.append(
            {
                "family": name,
                "chroma_in": round(Cin, 1),
                "chroma_out": round(C1, 1),
                "gain": round(C1 / Cin, 3) if Cin > 0.2 else None,
                "hue_in": round(hin, 1),
                "hue_out": round(h1, 1),
                "hue_shift": round(d, 1),
            }
        )
    return {"clip_fraction": round(float(clipped), 4), "tone": tone, "hue_anchors": rows}


def signature_from_cube(path, size: int = 33):
    axis = np.linspace(0, 1, size)
    r, g, b = np.meshgrid(axis, axis, axis, indexing="ij")
    grid = np.stack([r, g, b], -1).reshape(-1, 3)
    out = apply_cube(grid, path)
    clipped = np.mean((out <= 1e-6) | (out >= 1 - 1e-6))

    ramp = np.linspace(0, 1, 21)
    neutral = np.stack([ramp, ramp, ramp], -1)
    applied = apply_cube(neutral, path)
    lab_in = rgb_to_lab(neutral)
    lab_out = rgb_to_lab(applied)
    tone = [
        {
            "in_srgb": round(float(ramp[i] * 255), 1),
            "out_srgb": round(float(applied[i, 0] * 255), 1),
            "L_in": round(float(lab_in[i, 0]), 1),
            "L_out": round(float(lab_out[i, 0]), 1),
            "a_drift": round(float(lab_out[i, 1]), 2),
            "b_drift": round(float(lab_out[i, 2]), 2),
        }
        for i in range(0, 21, 2)
    ]

    anchors = {"red": 30, "yellow": 95, "green": 135, "cyan": 205, "blue": 290, "magenta": 330}
    rows = []
    for name, hue in anchors.items():
        L0, C0 = 55.0, 24.0
        a0 = C0 * np.cos(np.radians(hue))
        b0 = C0 * np.sin(np.radians(hue))
        rgb = np.clip(lab_to_rgb(np.array([[L0, a0, b0]])), 0, 1)
        lab1 = rgb_to_lab(rgb)
        lab2 = rgb_to_lab(apply_cube(rgb, path))
        Cin = float(np.hypot(lab1[0, 1], lab1[0, 2]))
        hin = float(np.degrees(np.arctan2(lab1[0, 2], lab1[0, 1])) % 360)
        C1 = float(np.hypot(lab2[0, 1], lab2[0, 2]))
        h1 = float(np.degrees(np.arctan2(lab2[0, 2], lab2[0, 1])) % 360)
        d = (h1 - hin + 180) % 360 - 180
        rows.append(
            {
                "family": name,
                "chroma_in": round(Cin, 1),
                "chroma_out": round(C1, 1),
                "gain": round(C1 / Cin, 3) if Cin > 0.2 else None,
                "hue_in": round(hin, 1),
                "hue_out": round(h1, 1),
                "hue_shift": round(d, 1),
            }
        )
    return {"clip_fraction": round(float(clipped), 4), "tone": tone, "hue_anchors": rows}


def _print_signature(sig):
    print(f"gamut clip fraction: {sig['clip_fraction'] * 100:.2f}%")
    print("\nneutral ramp (sRGB 0-255):  in -> out      L* in -> out    neutral drift a*/b*")
    for row in sig["tone"]:
        print(
            f"  {row['in_srgb']:6.1f} -> {row['out_srgb']:6.1f}   "
            f"{row['L_in']:5.1f} -> {row['L_out']:5.1f}   "
            f"a {row['a_drift']:+.2f}  b {row['b_drift']:+.2f}"
        )
    print("\nhue anchors at L*55 / C*24:")
    print("  family    C in -> out   gain    hue in -> out   shift")
    for row in sig["hue_anchors"]:
        gain = f"{row['gain']:.3f}" if row["gain"] is not None else "  n/a"
        print(
            f"  {row['family']:<8} {row['chroma_in']:5.1f} -> {row['chroma_out']:5.1f}   {gain}   "
            f"{row['hue_in']:6.1f} -> {row['hue_out']:6.1f}   {row['hue_shift']:+.1f}"
        )


def _iter_images(root: Path):
    if root.is_file():
        yield root
        return
    for p in sorted(root.rglob("*")):
        if p.suffix.lower() in IMG_EXT:
            yield p


def _print_images(paths):
    keys = [
        "luma_p1",
        "luma_p5",
        "luma_p50",
        "luma_p95",
        "luma_p99",
        "mean_chroma_lab",
        "shadow_a",
        "shadow_b",
        "highlight_a",
        "highlight_b",
        "green_hue_hsv",
    ]
    header = f"{'file':<22}" + "".join(f"{k.replace('luma_', 'p').replace('mean_chroma_lab', 'C*').replace('green_hue_hsv', 'gHue'):>8}" for k in keys)
    print(header)
    acc = []
    for p in paths:
        m = image_metrics(_read_image(p))
        print(f"{p.name[:21]:<22}" + "".join(f"{m[k]:8.1f}" for k in keys))
        acc.append([m[k] for k in keys])
    if acc:
        arr = np.array(acc)
        print(f"{'MEAN':<22}" + "".join(f"{v:8.1f}" for v in arr.mean(axis=0)))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "signature":
        target = sys.argv[2]
        if target.endswith(".cube"):
            sig = signature_from_cube(target)
        else:
            params = json.loads(Path(target).read_text(encoding="utf-8"))
            sig = signature_from_look(Look(params))
        _print_signature(sig)
    elif cmd == "images":
        _print_images(list(_iter_images(Path(sys.argv[2]))))
    elif cmd == "check":
        before = list(_iter_images(Path(sys.argv[2])))
        after = list(_iter_images(Path(sys.argv[3])))
        print("=== BEFORE ===")
        _print_images(before)
        print("\n=== AFTER ===")
        _print_images(after)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
