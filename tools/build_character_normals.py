"""Character texture pass (v0.00.0.13): dark-vibrant grade + normal maps.

  python tools/build_character_normals.py

1. GRADE   - deeper shadows, filmic S-curve, boosted saturation, cool-violet shadow tint and a
             height-derived cavity darkening (folds, seams, lace holes).  Faces are only given a
             gentle contrast lift so the anime read stays clean.  Idempotent: a manifest of the
             graded files' hashes (data/textures/.char_grade.json) prevents double grading.
2. NORMALS - <char>_<part>_n.png (256px, 256x64 for lace), tangent space, OpenGL convention.
             Per-material height recipes: woven cloth, pleats, engraved metal, hair strand flow,
             boot leather.  Consumed by engine/normalmap.py.
Build-time dependencies only: numpy, scipy, Pillow.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import dark_materials as dm  # noqa: E402
from engine.roster import CHARACTER_IDS  # noqa: E402

TEX = ROOT / "data" / "textures"
MANIFEST = TEX / ".char_grade.json"
PARTS = ("arm", "body", "skirt", "legs", "boots", "accessories", "hair", "lace", "head")

# per-part: (normal strength, weave amplitude, grade contrast, saturation, darkness)
RECIPE = {
    "arm": (1.1, 0.025, 1.12, 1.18, 0.90),
    "body": (1.1, 0.03, 1.14, 1.20, 0.90),
    "skirt": (1.6, 0.02, 1.14, 1.22, 0.88),
    "legs": (0.9, 0.035, 1.10, 1.15, 0.90),
    "boots": (1.4, 0.015, 1.16, 1.15, 0.88),
    "accessories": (2.2, 0.0, 1.12, 1.15, 0.94),
    "hair": (0.7, 0.0, 1.10, 1.22, 0.92),
    "lace": (2.2, 0.0, 1.05, 1.05, 0.95),
    "head": (0.0, 0.0, 1.06, 1.04, 0.97),
}


def sha(path):
    return hashlib.sha1(path.read_bytes()).hexdigest()


def weave(h, w, amp, seed):
    """Fine woven-cloth micro height (periodic)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    f = max(h, w) / 6.0
    t = np.sin(xx / w * f * np.pi * 2) * np.sin(yy / h * f * np.pi * 2)
    return amp * (0.5 + 0.5 * t) + amp * 0.5 * dm.pnoise(h, w, 0.6, seed)


def height_for(part, rgb, seed):
    h, w = rgb.shape[:2]
    base = dm.luminance_height(rgb, 1.4 if part in ('hair', 'body', 'arm', 'legs') else 0.9)
    amp = RECIPE[part][1]
    hh = base + weave(h, w, amp, seed) if amp else base
    if part == "hair":
        # strand flow: stretched noise along the texture's v axis
        hh = hh * 0.6 + dm.pnoise(h, w, 1.4, seed + 3, aniso=(1 / 12.0, 1.0)) * 0.22
    if part == "boots":
        hh = hh * 0.7 + dm.pnoise(h, w, 1.3, seed + 4) * 0.35
    return np.clip(hh, 0, 1)


def grade(rgb, part, height):
    _, _, contrast, sat, dark = RECIPE[part]
    a = rgb.astype(np.float32) / 255.0
    a = np.power(a, 1.0 / dark) if dark > 1 else np.power(a, 1.0 / dark)  # dark<1 -> darker mids
    a = (a - 0.45) * contrast + 0.45
    lum = (a[..., 0] * 0.3 + a[..., 1] * 0.59 + a[..., 2] * 0.11)[..., None]
    a = lum + (a - lum) * sat
    shadow_w = np.clip(1.0 - lum * 2.2, 0, 1)
    a = a + shadow_w * np.array([0.012, 0.004, 0.035], np.float32)    # cool violet shadow tint
    cavity = np.clip(0.80 + 0.45 * (height - ndi.gaussian_filter(height, 3.0)) * 4.0, 0.62, 1.12)
    if part not in ("head", "lace"):
        a = a * cavity[..., None]
    return np.clip(a, 0, 1)


def main():
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    for ci, cid in enumerate(CHARACTER_IDS):
        for pi, part in enumerate(PARTS):
            p = TEX / f"{cid}_{part}.png"
            if not p.exists():
                continue
            im = Image.open(p)
            has_alpha = im.mode == "RGBA"
            rgba = np.asarray(im.convert("RGBA"))
            rgb = rgba[..., :3]
            seed = 1000 + ci * 37 + pi
            hh = height_for(part, rgb, seed)
            if part == "lace":                       # lace relief comes from its cut-out alpha
                hh = np.clip(ndi.gaussian_filter(rgba[..., 3].astype(np.float32) / 255.0, 1.0) * 0.8 + hh * 0.2, 0, 1)
            key = p.name
            if manifest.get(key) == sha(p):
                pass                                  # already graded
            else:
                g = grade(rgb, part, hh)
                out = (g * 255 + 0.5).astype(np.uint8)
                if has_alpha:
                    out = np.dstack([out, rgba[..., 3]])
                Image.fromarray(out, "RGBA" if has_alpha else "RGB").save(p, optimize=True)
                manifest[key] = sha(p)
            strength = RECIPE[part][0]
            if strength > 0:
                n = dm.height_to_normal(hh, strength, wrap=True)
                nim = Image.fromarray(n, "RGB")
                tw, th = (256, 256) if part != "lace" else (256, 64)
                nim.resize((tw, th), Image.Resampling.LANCZOS).save(TEX / f"{cid}_{part}_n.png", optimize=True)
        print("processed", cid)
    MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
