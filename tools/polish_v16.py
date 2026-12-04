"""v0.00.0.16 texture polish: gives the near-black ink areas of Zaelith's costume real value structure.

    python tools/polish_v16.py [zaelith]

Zaelith's albedo set was authored as flat ink (RGB ~0.05) with a few gold bands, which read as a featureless black column
under the cel-banded lighting (no thigh/knee/skirt-fold read).  Only the *dark* pixels of each existing texture are
replaced (gold trims, skin and every other painted area are kept), using deterministic procedural materials:
    legs   - indigo stocking with a diamond-mesh lattice, side falloff and a front highlight
    skirt  - ink-to-violet gradient toward the hem, strong pleat folds, a gold-dotted star band
    body   - brocade halter in indigo with a violet weave
    arm    - indigo sleeve with a fine brocade
    boots  - dark violet leather with sheen and lacing rows
Normal maps are untouched.  The result is palettised (256 colours) so the repository does not grow.
Not idempotent-safe against a regenerated set: run it once after the texture build (it only touches dark pixels, so a
second run changes nothing visible).
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TEX = ROOT / "data" / "textures"


def _uv(n=512):
    u = (np.arange(n, dtype=np.float32) + 0.5)[None, :] / n
    v = (np.arange(n, dtype=np.float32) + 0.5)[:, None] / n
    return np.broadcast_to(u, (n, n)), np.broadcast_to(v, (n, n))


def _c(r, g, b):
    return np.array([r, g, b], dtype=np.float32)[None, None, :]


def _lattice(u, v, fu, fv, w):
    """Diamond mesh: 1 on the thread lines, 0 elsewhere."""
    a = np.abs(((u * fu + v * fv) % 1.0) - 0.5)
    b = np.abs(((u * fu - v * fv) % 1.0) - 0.5)
    return np.clip(1.0 - np.minimum(a, b) / w, 0.0, 1.0) ** 1.5


def _fill(kind, u, v):
    tau = math.tau
    if kind == "legs":
        base = _c(0.15, 0.12, 0.36)
        side = (0.74 + 0.26 * np.cos((u - 0.5) * tau))[..., None]
        long_hl = np.exp(-(((u - 0.5) / 0.10) ** 2))[..., None] * 0.55
        mesh = _lattice(u, v, 16.0, 14.0, 0.17)[..., None]
        out = base * side + long_hl * _c(0.22, 0.19, 0.52)
        out = out * (1.0 - 0.55 * mesh) + mesh * _c(0.42, 0.37, 0.86) * 0.9
        knee = np.exp(-(((v - 0.52) / 0.045) ** 2))[..., None]
        return out + knee * _c(0.07, 0.06, 0.16)
    if kind == "skirt":
        g = np.clip(v / 0.92, 0.0, 1.0) ** 1.25
        base = _c(0.09, 0.07, 0.24) * (1.0 - g)[..., None] + _c(0.36, 0.30, 0.78) * g[..., None]
        pleat = (0.66 + 0.34 * np.cos(u * tau * 11.0))[..., None]
        fold = np.exp(-((((u * 11.0) % 1.0) - 0.5) / 0.12) ** 2)[..., None] * 0.18 * g[..., None]
        out = base * pleat + fold * _c(0.5, 0.5, 1.0)
        band = (v > 0.78) & (v < 0.89)
        cell_u, cell_v = (u * 22.0) % 1.0 - 0.5, (v * 22.0) % 1.0 - 0.5
        dots = (np.hypot(cell_u, cell_v) < 0.17) & band
        star = ((np.abs(cell_u) + np.abs(cell_v)) < 0.34) & ((np.floor(u * 22.0) + np.floor(v * 22.0)) % 2 == 0) & band
        out = np.where(band[..., None], out * 0.78 + _c(0.05, 0.04, 0.16) * 0.22, out)
        out = np.where(star[..., None], _c(0.42, 0.36, 0.92), out)
        out = np.where(dots[..., None], _c(0.88, 0.68, 0.30), out)
        return out
    if kind == "body":
        base = _c(0.10, 0.09, 0.28) * (0.80 + 0.20 * np.cos((u - 0.5) * tau))[..., None]
        weave = _lattice(u, v, 12.0, 10.0, 0.14)[..., None]
        sheen = np.exp(-(((u - 0.38) / 0.12) ** 2))[..., None] * _c(0.10, 0.09, 0.26)
        return base * (1.0 - 0.4 * weave) + weave * _c(0.30, 0.27, 0.68) * 0.6 + sheen
    if kind == "arm":
        base = _c(0.12, 0.10, 0.32) * (0.72 + 0.28 * np.cos((u - 0.5) * tau))[..., None]
        weave = _lattice(u, v, 14.0, 22.0, 0.15)[..., None]
        hl = np.exp(-(((u - 0.5) / 0.12) ** 2))[..., None] * _c(0.08, 0.07, 0.20)
        return base * (1.0 - 0.4 * weave) + weave * _c(0.30, 0.27, 0.70) * 0.6 + hl
    if kind == "boots":
        base = _c(0.14, 0.10, 0.26) * (0.70 + 0.30 * np.cos((u - 0.5) * tau))[..., None]
        sheen = np.exp(-(((u - 0.5) / 0.09) ** 2))[..., None] * _c(0.26, 0.22, 0.46)
        lace = (np.abs(((v * 34.0) % 1.0) - 0.5) < 0.09) & (np.abs(u - 0.5) < 0.12) & (v > 0.12) & (v < 0.62)
        out = base + sheen * (0.4 + 0.6 * np.clip(1.0 - np.abs(v - 0.40) / 0.45, 0, 1))[..., None]
        return np.where(lace[..., None], _c(0.88, 0.68, 0.30) * 0.85, out)
    raise ValueError(kind)


def polish(cid, parts):
    u, v = _uv(512)
    for name, kind in parts:
        path = TEX / f"{cid}_{name}.png"
        src = np.asarray(Image.open(path).convert("RGB"), dtype=np.float32) / 255.0
        lum = src.max(axis=2)
        m = np.clip((0.20 - lum) / 0.08, 0.0, 1.0)[..., None]
        out = src * (1.0 - m) + _fill(kind, u, v).astype(np.float32) * m
        im = Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB")
        im = im.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        im.save(path, optimize=True)
        print("polished", path.name, path.stat().st_size)


PARTS = {
    "zaelith": (("legs", "legs"), ("skirt", "skirt"), ("body", "body"), ("arm", "arm"), ("boots", "boots")),
}

if __name__ == "__main__":
    for cid in (sys.argv[1].split(",") if len(sys.argv) > 1 else list(PARTS)):
        polish(cid, PARTS[cid])
