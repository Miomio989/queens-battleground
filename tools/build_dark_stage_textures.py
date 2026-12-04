"""Dark-cinematic stage texture builder (v0.00.0.13).

Replaces the 128px palette-quantised stage textures with 256-512px tileable PBR-style
materials (albedo + tangent-space normal map) and 1024x512 layered skies.

  python tools/build_dark_stage_textures.py            # all stages
  python tools/build_dark_stage_textures.py pier       # selected short keys

Outputs into data/textures:
  stage_<key>_{floor,wall,trim}.png     albedo
  stage_<key>_{floor,wall,trim}_n.png   normal map (OpenGL-style tangent space)
  stage_<key>_sky.jpg                   panoramic backdrop
The Belfry keeps its hand-painted albedo; only normal maps are derived for it.
Build-time dependencies only: numpy, scipy, Pillow.
"""
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TEX = ROOT / "data" / "textures"

from tools import dark_materials as dm  # noqa: E402

# Colour stops are dark -> light, deliberately low-key (Souls-like) with one saturated accent per stage.
STAGES = {
    "ossuary": dict(
        seed=101,
        floor=dict(kind="flag", glow=(255, 150, 48), sigil="star8",
                   pal=dict(stone=[(10, 7, 5), (34, 24, 17), (66, 48, 32), (104, 80, 54)], mortar=(6, 4, 3))),
        wall=dict(kind="brick", cols=4, rows=8,
                  pal=dict(stone=[(12, 9, 7), (40, 30, 22), (78, 60, 42), (118, 94, 66)], mortar=(7, 5, 4))),
        trim=dict(kind="metal", pal=dict(stone=[(18, 12, 6), (74, 52, 24), (150, 112, 52), (224, 178, 88)], moss=(34, 70, 56))),
        sky=dict(top=(4, 3, 6), mid=(22, 12, 10), horizon=(120, 54, 18), cloud=(110, 60, 30),
                 moon=(0.5, 0.30, 0.055), moon_color=(255, 214, 150), glow_color=(255, 130, 40), moon_glow=0.6,
                 stars=0.15, exposure=0.85, sat=1.15, fog_band=0.5,
                 layers=[dict(windows=(255,150,60), kind="ruins", color=(26, 14, 10), scale=1.1, haze=0.6, drop=0.0, rim=(255, 120, 40), rim_k=0.4),
                         dict(kind="ruins", color=(10, 6, 5), scale=1.5, drop=0.06, haze=0.15)]),
    ),
    "brigantine": dict(
        seed=202,
        floor=dict(kind="planks", glow=(60, 255, 176), sigil="hex",
                   pal=dict(stone=[(5, 8, 10), (22, 28, 30), (52, 60, 58), (88, 98, 92)], mortar=(2, 4, 5), metal=(80, 100, 104))),
        wall=dict(kind="planks", n=8, horizontal=True,
                  pal=dict(stone=[(6, 9, 11), (28, 34, 36), (60, 70, 66), (96, 108, 100)], mortar=(3, 4, 5))),
        trim=dict(kind="metal", pal=dict(stone=[(8, 12, 14), (34, 56, 56), (84, 130, 118), (160, 220, 190)], moss=(30, 120, 90))),
        sky=dict(top=(2, 6, 10), mid=(6, 28, 40), horizon=(30, 120, 112), cloud=(40, 120, 120),
                 moon=(0.72, 0.26, 0.05), moon_color=(190, 255, 235), glow_color=(60, 240, 190), moon_glow=0.7,
                 stars=0.1, exposure=0.8, sat=1.3, fog_band=0.55, horizon_y=0.68,
                 layers=[dict(kind="masts", color=(4, 12, 14), scale=1.2, haze=0.5, drop=0.02),
                         dict(kind="sea", color=(3, 14, 18), drop=0.05, haze=0.3, soft=2.0)]),
    ),
    "necropolis": dict(
        seed=303,
        floor=dict(kind="flag", glow=(255, 60, 90), sigil="hex",
                   pal=dict(stone=[(6, 9, 8), (24, 32, 28), (50, 62, 54), (84, 98, 86)], mortar=(3, 5, 4), moss=(30, 78, 44)),
                   carpet=dict(color=(120, 14, 34), trim=(190, 150, 70), half=0.15)),
        wall=dict(kind="brick", cols=4, rows=8,
                  pal=dict(stone=[(8, 10, 12), (32, 38, 42), (66, 76, 80), (104, 116, 118)], mortar=(4, 5, 6), moss=(30, 80, 50))),
        trim=dict(kind="metal", pal=dict(stone=[(8, 8, 12), (36, 34, 48), (88, 82, 104), (166, 160, 186)], moss=(40, 90, 66))),
        sky=dict(top=(3, 3, 12), mid=(14, 12, 40), horizon=(70, 40, 90), cloud=(80, 60, 130),
                 moon=(0.38, 0.30, 0.06), moon_color=(236, 232, 255), glow_color=(130, 120, 255), moon_glow=0.6,
                 stars=0.22, exposure=0.8, sat=1.25, fog_band=0.5,
                 layers=[dict(windows=(255,90,110), kind="gothic", color=(18, 12, 30), scale=1.0, haze=0.65, drop=0.0, rim=(160, 120, 255), rim_k=0.35),
                         dict(kind="spires", color=(6, 4, 12), scale=1.35, haze=0.2, drop=0.05)]),
    ),
    "astral": dict(
        seed=404,
        floor=dict(kind="marble", glow=(150, 120, 255), sigil="star8",
                   pal=dict(stone=[(6, 5, 12), (24, 20, 44), (54, 48, 88), (98, 92, 136)], mortar=(3, 2, 8))),
        wall=dict(kind="brick", cols=3, rows=6,
                  pal=dict(stone=[(8, 7, 16), (32, 28, 54), (70, 64, 106), (116, 108, 154)], mortar=(4, 3, 9))),
        trim=dict(kind="metal", pal=dict(stone=[(10, 10, 20), (56, 58, 84), (130, 134, 170), (210, 216, 244)], moss=(90, 70, 190))),
        sky=dict(top=(2, 1, 10), mid=(18, 8, 44), horizon=(80, 36, 120), cloud=(90, 50, 150),
                 moon=(0.30, 0.28, 0.07), moon_color=(230, 224, 255), glow_color=(160, 110, 255), moon_glow=0.7,
                 stars=0.55, exposure=0.8, sat=1.35, fog_band=0.4, eclipse=True, eclipse_color=(3, 1, 8),
                 layers=[dict(windows=(190,150,255), kind="spires", color=(14, 8, 28), scale=0.8, haze=0.6, drop=0.02, rim=(170, 120, 255), rim_k=0.3)]),
    ),
    "boreal": dict(
        seed=505,
        floor=dict(kind="flag", glow=(70, 230, 255), sigil="hex",
                   pal=dict(stone=[(6, 10, 16), (26, 40, 56), (60, 86, 110), (136, 172, 196)], mortar=(3, 6, 10))),
        wall=dict(kind="brick", cols=4, rows=8,
                  pal=dict(stone=[(8, 14, 22), (34, 54, 74), (78, 112, 138), (150, 190, 212)], mortar=(4, 8, 12))),
        trim=dict(kind="metal", pal=dict(stone=[(10, 16, 24), (50, 78, 100), (112, 160, 184), (214, 240, 250)], moss=(120, 220, 240))),
        sky=dict(top=(2, 6, 14), mid=(10, 34, 60), horizon=(40, 130, 150), cloud=(60, 160, 190),
                 moon=(0.64, 0.24, 0.045), moon_color=(220, 248, 255), glow_color=(90, 230, 255), moon_glow=0.6,
                 stars=0.4, exposure=0.82, sat=1.3, fog_band=0.55,
                 layers=[dict(kind="mountains", color=(14, 28, 42), scale=1.2, haze=0.7, drop=0.0, rim=(120, 230, 255), rim_k=0.2),
                         dict(kind="ruins", color=(5, 10, 16), scale=1.2, haze=0.2, drop=0.05)]),
    ),
    "throne": dict(
        seed=606,
        floor=dict(kind="marble", glow=(255, 190, 70), sigil="star8",
                   pal=dict(stone=[(4, 4, 6), (18, 18, 24), (44, 44, 56), (92, 92, 108)], mortar=(2, 2, 3))),
        wall=dict(kind="marble", slabs=3,
                  pal=dict(stone=[(10, 10, 14), (46, 46, 58), (100, 100, 118), (170, 170, 190)], mortar=(4, 4, 6))),
        trim=dict(kind="metal", pal=dict(stone=[(20, 12, 4), (90, 60, 20), (190, 140, 50), (255, 224, 130)], moss=(80, 60, 30))),
        sky=dict(top=(2, 4, 14), mid=(18, 20, 52), horizon=(120, 80, 70), cloud=(130, 100, 120),
                 moon=(0.30, 0.34, 0.075), moon_color=(255, 244, 220), glow_color=(255, 180, 90), moon_glow=0.7,
                 stars=0.3, exposure=0.85, sat=1.2, fog_band=0.5, horizon_y=0.7,
                 layers=[dict(windows=(255,200,120), kind="spires", color=(14, 12, 26), scale=1.0, haze=0.6, drop=0.0, rim=(255,190,100), rim_k=0.3),
                         dict(kind="sea", color=(8, 12, 28), drop=0.04, haze=0.4, soft=2.0)]),
    ),
    "sylvan": dict(
        seed=707,
        floor=dict(kind="flag", glow=(120, 255, 90), sigil="hex",
                   pal=dict(stone=[(5, 9, 5), (22, 34, 20), (50, 70, 40), (88, 110, 66)], mortar=(3, 5, 3), moss=(40, 110, 40))),
        wall=dict(kind="bark",
                  pal=dict(stone=[(8, 6, 4), (36, 24, 14), (74, 52, 30), (116, 86, 52)], moss=(40, 100, 40))),
        trim=dict(kind="bark",
                  pal=dict(stone=[(10, 8, 5), (46, 32, 18), (92, 66, 36), (140, 104, 60)], moss=(60, 130, 50))),
        sky=dict(top=(1, 6, 4), mid=(8, 30, 20), horizon=(50, 140, 70), cloud=(40, 120, 70),
                 moon=(0.5, 0.22, 0.05), moon_color=(214, 255, 200), glow_color=(110, 255, 110), moon_glow=0.6,
                 stars=0.12, exposure=0.8, sat=1.3, fog_band=0.6,
                 layers=[dict(kind="trees", color=(8, 22, 14), scale=1.0, haze=0.6, drop=0.02, rim=(110, 255, 110), rim_k=0.25),
                         dict(kind="trees", color=(2, 8, 5), scale=1.5, haze=0.1, drop=0.07)]),
    ),
    "orangerie": dict(
        seed=808,
        floor=dict(kind="marble", glow=(220, 90, 255), sigil="star8",
                   pal=dict(stone=[(3, 3, 6), (14, 12, 22), (34, 28, 52), (72, 60, 98)], mortar=(1, 1, 3))),
        wall=dict(kind="brick", cols=4, rows=8,
                  pal=dict(stone=[(6, 6, 10), (24, 22, 36), (52, 46, 70), (92, 84, 112)], mortar=(3, 2, 5), moss=(40, 90, 70))),
        trim=dict(kind="metal", pal=dict(stone=[(4, 4, 8), (26, 24, 40), (64, 60, 92), (140, 130, 176)], moss=(70, 160, 120))),
        sky=dict(top=(2, 2, 10), mid=(18, 10, 40), horizon=(100, 40, 110), cloud=(90, 50, 130),
                 moon=(0.45, 0.28, 0.06), moon_color=(250, 230, 255), glow_color=(210, 100, 255), moon_glow=0.65,
                 stars=0.3, exposure=0.8, sat=1.35, fog_band=0.5,
                 layers=[dict(windows=(230,130,255), kind="gothic", color=(14, 8, 26), scale=0.9, haze=0.55, drop=0.0, rim=(210, 110, 255), rim_k=0.3),
                         dict(kind="trees", color=(4, 3, 9), scale=0.8, haze=0.1, drop=0.06)]),
    ),
    "pier": dict(
        seed=909,
        floor=dict(kind="planks", glow=(255, 160, 60), sigil="star8",
                   pal=dict(stone=[(6, 6, 7), (28, 24, 22), (62, 54, 46), (100, 90, 76)], mortar=(2, 2, 3), metal=(100, 90, 80))),
        wall=dict(kind="brick", cols=4, rows=8,
                  pal=dict(stone=[(6, 8, 10), (28, 34, 40), (60, 70, 80), (98, 112, 122)], mortar=(3, 4, 5), moss=(30, 80, 70))),
        trim=dict(kind="metal", pal=dict(stone=[(8, 8, 10), (44, 40, 38), (100, 88, 72), (196, 168, 120)], moss=(34, 90, 80))),
        sky=dict(top=(2, 4, 9), mid=(10, 20, 36), horizon=(70, 90, 110), cloud=(60, 80, 110),
                 moon=(0.5, 0.30, 0.06), moon_color=(255, 244, 214), glow_color=(200, 220, 255), moon_glow=0.6,
                 stars=0.2, exposure=0.82, sat=1.2, fog_band=0.6, horizon_y=0.7,
                 layers=[dict(windows=(255,190,100), kind="gothic", color=(10, 14, 22), scale=0.7, haze=0.7, drop=0.01),
                         dict(kind="sea", color=(4, 8, 14), drop=0.05, haze=0.3, soft=2.0)]),
    ),
}


def save_albedo(arr, path, size=None, grade=1.0):
    a = np.clip(arr * grade, 0, 1)
    a = np.power(a, 1.0 / 1.0)
    im = Image.fromarray((a * 255 + 0.5).astype(np.uint8), "RGB")
    if size and im.size[0] != size:
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    # 256-colour error-diffused palette keeps the portable build small (dark, low-key images quantise very well)
    im.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).save(path, optimize=True)


def save_normal(height, path, strength, wrap=True, size=None):
    n = dm.height_to_normal(height, strength, wrap)
    im = Image.fromarray(n, "RGB")
    if size and im.size[0] != size:
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    im.save(path, optimize=True)


def build_stage(key, spec):
    seed = spec["seed"]
    # ---- floor (disc, 512)
    f = spec["floor"]
    alb, hh = dm.disc_floor(512, f["pal"], seed, f["kind"], f["glow"], f.get("sigil", "star8"), f.get("carpet"))
    save_albedo(alb, TEX / f"stage_{key}_floor.png")
    save_normal(hh, TEX / f"stage_{key}_floor_n.png", 3.2, wrap=False, size=256)
    # ---- wall & trim (tileable, 256)
    for role, size, strength in (("wall", 256, 3.6), ("trim", 256, 3.0)):
        m = spec[role]
        fn = dm.MATERIALS[m["kind"]]
        kw = {k: v for k, v in m.items() if k not in ("kind", "pal")}
        alb, hh = fn(size, m["pal"], seed + (11 if role == "wall" else 23), **kw)
        save_albedo(alb, TEX / f"stage_{key}_{role}.png")
        save_normal(hh, TEX / f"stage_{key}_{role}_n.png", strength)
    # ---- sky
    sspec = dict(spec["sky"])
    sspec["exposure"] = sspec.get("exposure", 1.0) * 0.50   # keep skies low-key so fighters and sigils pop
    sspec["fog_band"] = sspec.get("fog_band", 0.35) * 0.7
    sk = dm.sky(1024, 512, sspec, seed + 5)
    Image.fromarray((sk * 255 + 0.5).astype(np.uint8), "RGB").save(TEX / f"stage_{key}_sky.jpg", quality=84, optimize=True)
    print("built", key)


def build_belfry_normals():
    """The Belfry keeps its hand-painted albedo; derive relief normals from it."""
    for name, strength in (("arena_floor", 2.6), ("arena_gothic", 3.2), ("arena_bronze", 2.4)):
        rgb = np.asarray(Image.open(TEX / f"{name}.png").convert("RGB"))
        h = dm.luminance_height(rgb, 0.9, wrap=(name != "arena_floor"))
        save_normal(h, TEX / f"{name}_n.png", strength, wrap=(name != "arena_floor"), size=256)
    print("built belfry normals")


if __name__ == "__main__":
    keys = [a for a in sys.argv[1:] if not a.startswith("-")] or list(STAGES) + ["belfry"]
    for k in keys:
        if k == "belfry":
            build_belfry_normals()
        else:
            build_stage(k, STAGES[k])
