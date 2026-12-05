"""v0.00.0.18 hair repaint: clean cel-shaded anime hair for every fighter (replaces the grainy v16 hair textures).

Why: the old hair maps carried fine noise stretched ACROSS the strand direction (horizontal streaks on vertical
strands), which read as crinkled fabric at game camera distance and in the HUD portraits.  This tool paints, per
fighter, a periodic 1024 px map (stored at 512 px) and a smooth 256 px normal map:

  * clumped locks   - 9-15 locks (per fighter) with warped, drifting borders; each lock is shaded like a rounded
                      cylinder and quantised into three cel tones (shadow / base / light) with narrow soft edges
  * gap lines       - a thin darker seam between locks for the hand-drawn 'strand clump' read
  * ombre           - scalp root -> mid -> dyed tip colour, a different tip hue per fighter (ember tips for Akane,
                      lilac for Nyx, amber for Marazel, ...)
  * angel ring      - a crisp, wavy, per-lock-broken highlight band near the crown plus a thinner second ring
  * normal map      - smooth lock relief only (no high-frequency noise); strength is low so the cel read stays clean

Fighters keep their palette (colours measured from the previous textures), only the finish changes.
Run:  python tools/hair_v18.py [id,id,...]      (idempotent: always repaints from the palette table below)
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[1]
TEX = ROOT / "data" / "textures"
MANIFEST = TEX / ".char_grade.json"

# root / mid / tip / sheen colours (0-255), locks, ring centre, ring half-width
STYLE = {
    "mireille": dict(root=(14, 8, 58), mid=(44, 26, 112), tip=(120, 52, 170), sheen=(176, 150, 255), locks=11, ring=0.27, rw=0.050),
    "lisette": dict(root=(34, 128, 96), mid=(84, 190, 148), tip=(170, 236, 214), sheen=(214, 255, 240), locks=13, ring=0.26, rw=0.052),
    "isolde": dict(root=(44, 104, 178), mid=(98, 168, 222), tip=(206, 236, 255), sheen=(232, 252, 255), locks=10, ring=0.28, rw=0.050),
    "akane": dict(root=(150, 126, 110), mid=(206, 188, 168), tip=(255, 138, 64), sheen=(255, 246, 228), locks=9, ring=0.27, rw=0.054),
    "seraphine": dict(root=(150, 96, 12), mid=(222, 170, 44), tip=(255, 236, 140), sheen=(255, 247, 190), locks=12, ring=0.26, rw=0.052),
    "nyx": dict(root=(130, 128, 168), mid=(196, 196, 222), tip=(238, 170, 226), sheen=(255, 255, 255), locks=14, ring=0.27, rw=0.048),
    "vesper": dict(root=(12, 6, 36), mid=(40, 22, 84), tip=(102, 40, 140), sheen=(150, 120, 230), locks=15, ring=0.26, rw=0.046),
    "zaelith": dict(root=(104, 104, 150), mid=(190, 194, 226), tip=(214, 190, 255), sheen=(240, 240, 255), locks=10, ring=0.27, rw=0.050),
    "marazel": dict(root=(104, 20, 2), mid=(180, 62, 6), tip=(255, 160, 40), sheen=(255, 190, 90), locks=12, ring=0.28, rw=0.052),
    "caelithe": dict(root=(150, 104, 20), mid=(222, 176, 62), tip=(255, 232, 150), sheen=(255, 244, 190), locks=9, ring=0.26, rw=0.054),
}

SZ = 1024


def _sm(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0 + 1e-9), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _col(rgb):
    return np.array(rgb, np.float32)[None, None, :] / 255.0


def paint(cid, seed):
    st = STYLE[cid]
    rng = np.random.default_rng(seed)
    n = max(5, int(round(st["locks"] * 0.7)))
    u = np.broadcast_to((np.arange(SZ, dtype=np.float32) + 0.5)[None, :] / SZ, (SZ, SZ))
    v = np.broadcast_to((np.arange(SZ, dtype=np.float32) + 0.5)[:, None] / SZ, (SZ, SZ))

    # --- locks: warped periodic cells (integer u frequencies keep the map seamless in u) ----------------
    ph = rng.uniform(0, math.tau, 3).astype(np.float32)
    warp = (0.010 * np.sin(math.tau * (2.0 * u) + 3.1 * v + ph[0]) +
            0.007 * np.sin(math.tau * (5.0 * u) - 4.3 * v + ph[1]) +
            0.012 * (v - 0.2) * np.sin(math.tau * (3.0 * u) + ph[2]))
    uw = (u + warp) * n
    k = np.floor(uw).astype(np.int32) % n
    f = uw - np.floor(uw)
    tone_k = rng.uniform(0.0, 1.0, n).astype(np.float32)
    width_k = rng.uniform(0.0, 1.0, n).astype(np.float32)
    tk = tone_k[k]
    prof = np.clip(np.sin(math.pi * np.clip(f * (0.92 + 0.16 * width_k[k]) + 0.04, 0, 1)), 0.0, 1.0) ** 0.8
    shade = 0.50 * prof + 0.50 * tk - 0.18 * _sm(0.55, 1.0, f)
    cel = 0.74 + 0.26 * _sm(0.30, 0.36, shade) + 0.14 * _sm(0.62, 0.67, shade)   # 0.74 / 1.00 / 1.14
    gap = 0.84 + 0.16 * _sm(0.0, 0.08, f) * _sm(1.0, 0.92, f)

    # --- ombre -------------------------------------------------------------------------------------------
    root, mid, tip, sheen = _col(st["root"]), _col(st["mid"]), _col(st["tip"]), _col(st["sheen"])
    t1 = _sm(0.0, 0.36, v)[..., None]
    t2 = _sm(0.50, 0.98, v)[..., None]
    base = root * (1 - t1) + mid * t1
    base = base * (1 - t2) + tip * t2
    shaded = (cel * gap)[..., None]
    img = base * shaded
    streak = (((k % 3) == 1).astype(np.float32) * _sm(0.35, 0.9, v) * 0.28)[..., None]
    img = img * (1 - streak) + (tip * shaded) * streak

    # --- angel ring --------------------------------------------------------------------------------------
    wave = 0.020 * np.sin(math.tau * (4.0 * u) + ph[0]) + 0.010 * np.sin(math.tau * (9.0 * u) + ph[1])
    d = np.abs(v - st["ring"] - wave)
    ring1 = _sm(st["rw"], st["rw"] * 0.55, d)
    d2 = np.abs(v - 0.60 - wave * 0.8)
    ring2 = _sm(st["rw"] * 0.62, st["rw"] * 0.30, d2) * 0.48
    broken = _sm(0.18, 0.30, prof * (0.55 + 0.45 * tk))
    gloss = (np.clip((ring1 + ring2) * broken, 0, 1) * 0.80)[..., None]
    img = img * (1 - gloss) + sheen * gloss

    # --- fine strand lines (>=10 px period: no moire) + scalp shadow ----------------------------------------
    fine = np.sin(math.tau * (56.0 * u) + 2.0 * np.sin(math.tau * 2.0 * v + ph[2]))
    img = img * (0.985 + 0.015 * fine)[..., None]
    img = img * (0.62 + 0.38 * _sm(0.0, 0.10, v))[..., None]
    img = np.clip(img, 0.0, 1.0)

    hh = 0.80 * prof * gap + 0.12 * (0.5 + 0.5 * fine)
    hh = ndi.gaussian_filter(hh, 1.2, mode="wrap")
    return img, hh


def height_to_normal(h, strength):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    s = strength * h.shape[1] / 64.0
    nx, ny, nz = -gx * s, gy * s, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([nx / ln, ny / ln, nz / ln], -1)
    return np.clip((nrm * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8)


def main():
    ids = sys.argv[1].split(",") if len(sys.argv) > 1 else list(STYLE)
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    for ci, cid in enumerate(STYLE):
        if cid not in ids:
            continue
        img, hh = paint(cid, 1800 + ci * 31)
        out = Image.fromarray((img * 255 + 0.5).astype(np.uint8), "RGB").resize((512, 512), Image.Resampling.LANCZOS)
        p = TEX / f"{cid}_hair.png"
        out.save(p, optimize=True)
        nm = Image.fromarray(height_to_normal(hh, 0.55), "RGB").resize((256, 256), Image.Resampling.LANCZOS)
        nm.save(TEX / f"{cid}_hair_n.png", optimize=True)
        manifest[p.name] = hashlib.sha1(p.read_bytes()).hexdigest()   # final: the v16 grade must not re-run on it
        print("hair", cid)
    MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
