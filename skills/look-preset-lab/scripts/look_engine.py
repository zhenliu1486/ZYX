#!/usr/bin/env python3
"""Look engine: parametric film-look transform + .cube writer.

The transform is defined in CIE Lab (D65) so that tone and chroma can be
adjusted independently:

    sRGB -> linear -> XYZ -> Lab
        L  -> tone curve (monotone cubic through control points)
        C  -> chroma gain per hue family
        h  -> hue rotation per hue family
        a,b -> split-tone offset as a function of L
    Lab -> XYZ -> linear -> sRGB -> clip

Every preset is a JSON parameter file; nothing is hard-coded here.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------- colour space

_M_RGB2XYZ = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ]
)
_M_XYZ2RGB = np.linalg.inv(_M_RGB2XYZ)
_WHITE = np.array([0.95047, 1.00000, 1.08883])


def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def rgb_to_lab(rgb):
    """rgb: (...,3) sRGB encoded 0-1 -> Lab."""
    lin = srgb_to_linear(rgb)
    xyz = lin @ _M_RGB2XYZ.T
    t = xyz / _WHITE

    def f(v):
        return np.where(v > 216 / 24389, np.cbrt(v), (24389 / 27 * v + 16) / 116)

    fx, fy, fz = f(t[..., 0]), f(t[..., 1]), f(t[..., 2])
    L = 116 * fy - 16
    a = 500 * (fx - fy)
    b = 200 * (fy - fz)
    return np.stack([L, a, b], axis=-1)


def lab_to_rgb(lab):
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    fy = (L + 16) / 116
    fx = fy + a / 500
    fz = fy - b / 200

    def finv(v):
        v3 = v**3
        return np.where(v3 > 216 / 24389, v3, (116 * v - 16) * 27 / 24389)

    xyz = np.stack([finv(fx), finv(fy), finv(fz)], axis=-1) * _WHITE
    lin = np.clip(xyz @ _M_XYZ2RGB.T, 0.0, 1.0)
    return linear_to_srgb(lin)


# ------------------------------------------------------------ monotone cubic


def pchip(xk, yk, x):
    """Fritsch-Carlson monotone cubic interpolation (no overshoot)."""
    xk = np.asarray(xk, dtype=np.float64)
    yk = np.asarray(yk, dtype=np.float64)
    x = np.asarray(x, dtype=np.float64)

    h = np.diff(xk)
    delta = np.diff(yk) / h
    n = len(xk)
    d = np.zeros(n)

    d[0] = delta[0]
    d[-1] = delta[-1]
    for i in range(1, n - 1):
        if delta[i - 1] * delta[i] <= 0:
            d[i] = 0.0
        else:
            w1 = 2 * h[i] + h[i - 1]
            w2 = h[i] + 2 * h[i - 1]
            d[i] = (w1 + w2) / (w1 / delta[i - 1] + w2 / delta[i])

    idx = np.clip(np.searchsorted(xk, x) - 1, 0, n - 2)
    t = (x - xk[idx]) / h[idx]
    h00 = 2 * t**3 - 3 * t**2 + 1
    h10 = t**3 - 2 * t**2 + t
    h01 = -2 * t**3 + 3 * t**2
    h11 = t**3 - t**2
    out = (
        h00 * yk[idx]
        + h10 * h[idx] * d[idx]
        + h01 * yk[idx + 1]
        + h11 * h[idx] * d[idx + 1]
    )
    # keep the curve inside the data range (monotone by construction)
    return np.clip(out, min(yk[0], yk[-1]), max(yk[0], yk[-1]))


# ------------------------------------------------------------------ the look


def _smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0 + 1e-9), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _hue_weight(h_deg, center, width):
    """Raised-cosine weight over hue angle, wrap-around aware."""
    d = np.abs((h_deg - center + 180.0) % 360.0 - 180.0)
    w = np.clip(1.0 - d / width, 0.0, 1.0)
    return w * w * (3 - 2 * w)


class Look:
    """Parametric look defined by a preset dict."""

    def __init__(self, params: dict, strength: float | None = None):
        self.p = params
        tone = params["tone"]["points"]
        self._tx = [float(a) for a, _ in tone]
        self._ty = [float(b) for _, b in tone]
        # strength blends between identity (0) and the full look (1) in Lab,
        # so "轻微仿" does not require re-tuning every number.
        self.strength = float(params.get("strength", 1.0) if strength is None else strength)

    # -- individual steps -------------------------------------------------
    def tone(self, L):
        return pchip(self._tx, self._ty, np.clip(L, 0.0, 100.0))

    def chroma_gain(self, h_deg):
        """Per-hue chroma multiplier, built from family weights."""
        gain = np.ones_like(h_deg)
        for fam in self.p["chroma"]:
            w = _hue_weight(h_deg, fam["hue"], fam["width"])
            gain = gain + (fam["gain"] - 1.0) * w
        return gain

    def hue_shift(self, h_deg):
        shift = np.zeros_like(h_deg)
        for fam in self.p["hue"]:
            w = _hue_weight(h_deg, fam["hue"], fam["width"])
            shift = shift + fam["shift"] * w
        return shift

    def split_tone(self, L):
        s = self.p["split"]
        sh_a, sh_b = s["shadow"]
        hi_a, hi_b = s["highlight"]
        w_sh = 1.0 - _smoothstep(s["shadow_start"], s["shadow_end"], L)
        w_hi = _smoothstep(s["highlight_start"], s["highlight_end"], L)
        a_off = sh_a * w_sh + hi_a * w_hi
        b_off = sh_b * w_sh + hi_b * w_hi
        return a_off, b_off

    def gamma_drift(self, L):
        """Global slight desaturation in deep shadows and highlights."""
        g = self.p.get("extremes_chroma", {})
        out = np.ones_like(L)
        if g:
            out = out * (1.0 + (g.get("shadow", 1.0) - 1.0) * (1 - _smoothstep(0, 30, L)))
            out = out * (1.0 + (g.get("highlight", 1.0) - 1.0) * _smoothstep(78, 100, L))
        return out

    # -- full transform ---------------------------------------------------
    def apply(self, rgb):
        rgb = np.clip(np.asarray(rgb, dtype=np.float64), 0.0, 1.0)
        shape = rgb.shape
        flat = rgb.reshape(-1, 3)
        lab = rgb_to_lab(flat)
        L, a, b = lab[:, 0], lab[:, 1], lab[:, 2]

        L2 = self.tone(L)

        C = np.hypot(a, b)
        h = np.degrees(np.arctan2(b, a)) % 360.0

        C2 = C * self.chroma_gain(h) * self.gamma_drift(L2)
        h2 = (h + self.hue_shift(h)) % 360.0

        a2 = C2 * np.cos(np.radians(h2))
        b2 = C2 * np.sin(np.radians(h2))

        a_off, b_off = self.split_tone(L2)
        a2 = a2 + a_off
        b2 = b2 + b_off

        if self.strength != 1.0:
            s = self.strength
            L2 = L + (L2 - L) * s
            a2 = a + (a2 - a) * s
            b2 = b + (b2 - b) * s

        out = lab_to_rgb(np.stack([L2, a2, b2], axis=-1))
        return out.reshape(shape)


# ------------------------------------------------------------------ .cube I/O


def write_cube(path, look: Look, size: int = 33, title: str | None = None):
    """Write a .cube 3D LUT. Input/output are sRGB-encoded 0-1 (Rec.709 display)."""
    axis = np.linspace(0.0, 1.0, size)
    # .cube order: red changes fastest, then green, then blue
    r, g, b = np.meshgrid(axis, axis, axis, indexing="ij")
    grid = np.stack([r, g, b], axis=-1).reshape(-1, 3)
    # meshgrid with indexing='ij' gives R slowest; .cube wants R fastest,
    # so we transpose the ordering afterwards.
    grid = grid.reshape(size, size, size, 3)
    grid = np.transpose(grid, (2, 1, 0, 3)).reshape(-1, 3)

    out = look.apply(grid)

    lines = []
    lines.append(f'TITLE "{title or Path(path).stem}"')
    lines.append(f"LUT_3D_SIZE {size}")
    lines.append("DOMAIN_MIN 0.0 0.0 0.0")
    lines.append("DOMAIN_MAX 1.0 1.0 1.0")
    for px in out:
        lines.append(f"{px[0]:.6f} {px[1]:.6f} {px[2]:.6f}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return Path(path)


def load_cube(path):
    """Read a .cube LUT and return (size, table) with table shaped (N,N,N,3)."""
    size = None
    vals = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.upper().startswith("LUT_3D_SIZE"):
            size = int(line.split()[1])
        elif line.upper().startswith(("TITLE", "DOMAIN_MIN", "DOMAIN_MAX")):
            continue
        else:
            parts = line.split()
            if len(parts) == 3:
                try:
                    vals.append([float(v) for v in parts])
                except ValueError:
                    continue
    table = np.array(vals, dtype=np.float64)
    if size is None:
        size = round(len(table) ** (1 / 3))
    table = table.reshape(size, size, size, 3)
    table = np.transpose(table, (2, 1, 0, 3))
    return size, table


def apply_cube(image, cube_path):
    """Apply a .cube to an sRGB float image (H,W,3) with trilinear interpolation."""
    size, table = load_cube(cube_path)
    img = np.clip(np.asarray(image, dtype=np.float64), 0.0, 1.0)
    coords = img * (size - 1)
    i0 = np.floor(coords).astype(int)
    i1 = np.clip(i0 + 1, 0, size - 1)
    f = coords - i0
    i0 = np.clip(i0, 0, size - 1)

    r0, g0, b0 = i0[..., 0], i0[..., 1], i0[..., 2]
    r1, g1, b1 = i1[..., 0], i1[..., 1], i1[..., 2]
    fr, fg, fb = f[..., 0], f[..., 1], f[..., 2]

    def c(r, g, b):
        return table[r, g, b]

    c000, c001 = c(r0, g0, b0), c(r0, g0, b1)
    c010, c011 = c(r0, g1, b0), c(r0, g1, b1)
    c100, c101 = c(r1, g0, b0), c(r1, g0, b1)
    c110, c111 = c(r1, g1, b0), c(r1, g1, b1)

    c00 = c000 * (1 - fb)[..., None] + c001 * fb[..., None]
    c01 = c010 * (1 - fb)[..., None] + c011 * fb[..., None]
    c10 = c100 * (1 - fb)[..., None] + c101 * fb[..., None]
    c11 = c110 * (1 - fb)[..., None] + c111 * fb[..., None]

    c0 = c00 * (1 - fg)[..., None] + c01 * fg[..., None]
    c1 = c10 * (1 - fg)[..., None] + c11 * fg[..., None]

    return c0 * (1 - fr)[..., None] + c1 * fr[..., None]


def main():
    import argparse

    ap = argparse.ArgumentParser(description="Build a .cube from a preset JSON")
    ap.add_argument("preset", help="path to preset.json")
    ap.add_argument("--size", type=int, default=33)
    ap.add_argument("--strength", type=float, default=None, help="0-1, overrides preset strength")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    params = json.loads(Path(args.preset).read_text(encoding="utf-8"))
    look = Look(params, strength=args.strength)
    path = write_cube(args.out, look, size=args.size, title=params.get("name"))
    print(f"wrote {path} ({args.size}^3, strength {look.strength:g})")


if __name__ == "__main__":
    main()
