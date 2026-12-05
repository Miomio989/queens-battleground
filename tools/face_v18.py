"""v0.00.0.18 face finishing layer: a more expressive, hand-inked anime face for every fighter.

The head atlas (tools/char_textures.py::paint_anime_head_texture) paints very soft skin, a weak blush and hair-thin brows.
This overlay - applied once per texture (SHA-1 manifest data/textures/.face_v18.json, idempotent) - adds, only in the
face area of the atlas (v < 0.78; the eye / lash / brow / mouth canvases below it are untouched):

  * eye make-up    - a coloured upper-lid eyeshadow wing (tinted from each fighter's own blush colour, pushed more
                     saturated) and a crisp dark upper-lid liner with a small outward flick
  * lower lashes   - a short, soft lower-lash line under each eye
  * brows          - the existing hair-thin brow stroke is thickened and darkened along its own shape
  * blush hatching - three short diagonal anime blush strokes on each cheek, over the soft cloud
  * highlights     - a cel forehead highlight and nose-bridge sheen
  * lips           - a slightly stronger, glossier lip tint
Colours are derived from the texture itself (skin / blush samples), so pale, copper and dark-elf skins each get a fitting result.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[1]
TEX = ROOT / "data" / "textures"
MAN = TEX / ".face_v18.json"
IDS = ("mireille", "lisette", "isolde", "akane", "seraphine", "nyx", "vesper", "zaelith", "marazel", "caelithe")


def _g(sz=512):
    a = (np.arange(sz, dtype=np.float32) + 0.5) / sz
    return np.broadcast_to(a[None, :], (sz, sz)), np.broadcast_to(a[:, None], (sz, sz))


def _mix(img, col, w):
    return img * (1 - w[..., None]) + col[None, None, :] * w[..., None]


def _seg(u, v, p0, p1, half_w, soft=0.6):
    """Anti-aliased capsule mask between two uv points."""
    d = np.array(p1, np.float32) - np.array(p0, np.float32)
    L2 = float(d @ d) + 1e-9
    t = np.clip(((u - p0[0]) * d[0] + (v - p0[1]) * d[1]) / L2, 0, 1)
    dist = np.sqrt((u - (p0[0] + t * d[0])) ** 2 + (v - (p0[1] + t * d[1])) ** 2)
    return np.clip((half_w - dist) / (half_w * soft + 1e-9), 0, 1)


def apply(path):
    im = Image.open(path).convert("RGB")
    img = np.asarray(im, np.float32) / 255.0
    sz = img.shape[0]
    u, v = _g(sz)
    skin = img[int(0.30 * sz):int(0.34 * sz), int(0.48 * sz):int(0.52 * sz)].reshape(-1, 3).mean(0)
    blush = img[int(0.458 * sz):int(0.466 * sz), int(0.366 * sz):int(0.378 * sz)].reshape(-1, 3).mean(0)
    lum = float(skin @ np.array([0.3, 0.59, 0.11]))
    sat_b = np.clip(blush + (blush - blush.mean()) * 1.6, 0, 1)             # saturated blush tint
    liner = np.clip(skin * 0.18 + np.array([0.02, 0.01, 0.03]), 0, 1)       # warm near-black ink
    brow_ink = np.clip(skin * 0.30, 0, 1)
    face = (v < 0.78).astype(np.float32)

    # brows: thicken the existing thin dark stroke (v 0.22..0.33) along its own shape
    bl = ndi.gaussian_filter(img @ np.array([0.3, 0.59, 0.11], np.float32), 3.0)
    bm = np.clip((bl - img @ np.array([0.3, 0.59, 0.11], np.float32)) * 14.0, 0, 1)
    bm = bm * ((v > 0.22) & (v < 0.33)).astype(np.float32) * ((u > 0.30) & (u < 0.70))
    bm = np.clip(ndi.grey_dilation(bm, size=(3, 3)) * 1.1, 0, 1)
    bm = ndi.gaussian_filter(bm, 0.7)
    img = _mix(img, brow_ink, bm * 0.80 * face)

    for sgn, cx in ((-1, 0.405), (1, 0.595)):          # sgn -1: texture-left eye
        out = -sgn                                       # outward direction in u (away from the nose)
        # eyeshadow wing above the eye, fading toward the temple
        ed = ((u - (cx + out * 0.012)) / 0.066) ** 2 + ((v - 0.318) / 0.020) ** 2
        img = _mix(img, sat_b, np.exp(-ed * 1.2) * 0.42 * face)
        # upper-lid liner with a small outward flick
        a = (cx - out * 0.050, 0.343)
        b = (cx + out * 0.002, 0.331)
        c = (cx + out * 0.058, 0.338)
        d = (cx + out * 0.074, 0.326)
        ink = np.maximum(_seg(u, v, a, b, 0.0050), _seg(u, v, b, c, 0.0054))
        ink = np.maximum(ink, _seg(u, v, c, d, 0.0034))
        img = _mix(img, liner, ink * 0.88 * face)
        # soft lower-lash line
        low = _seg(u, v, (cx - out * 0.040, 0.372), (cx + out * 0.050, 0.370), 0.0030)
        img = _mix(img, np.clip(liner + 0.10, 0, 1), low * 0.46 * face)
        # blush hatch strokes
        bx = 0.372 if out < 0 else 0.628
        for k in range(3):
            x0 = bx - 0.030 + k * 0.026
            hs = _seg(u, v, (x0, 0.474), (x0 + 0.014, 0.446), 0.0032)
            img = _mix(img, np.clip(sat_b * 1.04, 0, 1), hs * 0.42 * face)

    # cel highlights: forehead and nose bridge
    fh = np.exp(-(((u - 0.47) / 0.060) ** 2 + ((v - 0.205) / 0.020) ** 2)) * 0.13
    img = np.clip(img + fh[..., None] * np.array([1.0, 0.97, 0.94], np.float32) * face[..., None], 0, 1)
    nb = np.exp(-(((u - 0.495) / 0.006) ** 2 + ((v - 0.385) / 0.028) ** 2)) * 0.07
    img = np.clip(img + nb[..., None] * face[..., None], 0, 1)
    # lips: a little more colour + gloss
    lp = np.clip(sat_b * 0.85 + np.array([0.18, 0.00, 0.05], np.float32) * (1.2 - lum), 0, 1)
    img = _mix(img, lp, np.exp(-(((u - 0.50) / 0.030) ** 2 + ((v - 0.492) / 0.0085) ** 2)) * 0.34 * face)
    return Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")


def main():
    ids = sys.argv[1].split(",") if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else IDS
    force = "--force" in sys.argv
    man = json.loads(MAN.read_text()) if MAN.exists() else {}
    for cid in ids:
        p = TEX / f"{cid}_head.png"
        sha = hashlib.sha1(p.read_bytes()).hexdigest()
        if man.get(p.name) == sha and not force:
            print("skip (already v18)", cid)
            continue
        apply(p).save(p, optimize=True)
        man[p.name] = hashlib.sha1(p.read_bytes()).hexdigest()
        print("face", cid)
    MAN.write_text(json.dumps(man, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
