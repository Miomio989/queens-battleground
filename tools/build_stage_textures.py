"""Deterministic Procedural PBR-Baked Stage Texture & Panoramic Skybox Studio.

Cinematic grade (v0.00.0.10): filmic S-curve, split-tone skies, deepened vignette.

Generates crisp, ultra-compact Power-of-Two stage textures (256x256 floor/wall PNGs,
128x128 trim PNGs, and 512x256 panoramic skybox JPEGs) for all 9 new stages in
concept/new-stages.zip while preserving OpenGL 1.1 trilinear mipmap compatibility
and keeping the total 36-texture footprint under ~150 KB for the 10 MB portable budget.
"""
import math
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TEX_DIR = ROOT / "data" / "textures"

# --- Cinematic filmic grade (v0.00.0.10): deeper contrast, richer inlays, 480p readability ---
def _filmic_curve(x, contrast=1.14, pivot=0.46):
    """S-curve contrast around pivot (x in 0..255)."""
    xn = x / 255.0
    # smooth S-curve: lift shadows slightly, deepen mids, protect highlights
    y = (xn - pivot) * contrast + pivot
    # soft shoulder rolloff to avoid clipping
    y = y / (1.0 + 0.08 * abs(y - pivot))
    return y * 255.0

def _saturate(arr, sat=1.16):
    """Boost saturation via luma mix (arr HxWx3 float)."""
    luma = arr[..., 0] * 0.299 + arr[..., 1] * 0.587 + arr[..., 2] * 0.114
    luma = luma[..., None]
    return luma + (arr - luma) * sat

def _cinema_grade_floor(arr):
    a = _filmic_curve(arr, contrast=1.16, pivot=0.44)
    a = _saturate(a, sat=1.18)
    return a

def _cinema_grade_wall(arr):
    a = _filmic_curve(arr, contrast=1.13, pivot=0.45)
    a = _saturate(a, sat=1.22)
    return a

def _cinema_grade_trim(arr):
    a = _filmic_curve(arr, contrast=1.10, pivot=0.46)
    a = _saturate(a, sat=1.12)
    return a

def _cinema_grade_sky(arr):
    # skies: stronger contrast + teal-shadow / warm-highlight split-tone
    a = _filmic_curve(arr, contrast=1.20, pivot=0.42)
    a = _saturate(a, sat=1.24)
    # subtle split-tone: cool shadows, warm highlights
    luma = (a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114) / 255.0
    shadow_w = (1.0 - luma) ** 2.0
    hi_w = luma ** 2.0
    a[..., 0] = a[..., 0] - shadow_w * 6.0 + hi_w * 7.0
    a[..., 1] = a[..., 1] - shadow_w * 2.0 + hi_w * 3.0
    a[..., 2] = a[..., 2] + shadow_w * 8.0 - hi_w * 4.0
    return a



def _fbm(h, w, freqs=(2, 4, 8, 16), weights=(0.48, 0.28, 0.16, 0.08), seed=42):
    """Fast tileable multi-octave sinusoidal fBm noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / float(w)
    v = yy / float(h)
    acc = np.zeros((h, w), dtype=np.float32)
    for f, wt in zip(freqs, weights):
        p1, p2, p3, p4 = rng.uniform(0, math.tau, 4)
        n = (
            np.sin(u * f * math.tau + p1) * np.cos(v * f * math.tau + p2)
            + 0.6 * np.sin((u + v) * f * math.tau + p3)
            + 0.5 * np.cos((u - v) * f * math.tau + p4)
        )
        acc += wt * n
    mn, mx = float(acc.min()), float(acc.max())
    return (acc - mn) / max(1e-6, mx - mn)


def _save_png(arr, name, size=256, colors=32):
    try:
        if "_floor" in name:
            arr = _cinema_grade_floor(np.asarray(arr, dtype=np.float32))
        elif "_wall" in name:
            arr = _cinema_grade_wall(np.asarray(arr, dtype=np.float32))
        elif "_trim" in name:
            arr = _cinema_grade_trim(np.asarray(arr, dtype=np.float32))
    except Exception:
        pass
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    im = im.filter(ImageFilter.SMOOTH_MORE)
    im = im.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    out = TEX_DIR / name
    im.save(out, format="PNG", optimize=True, compress_level=9)
    print(f"Built {name:28s} {im.size} {out.stat().st_size:6d} B")


def _save_jpg(arr, name, w=512, h=256, quality=54):
    try:
        arr = _cinema_grade_sky(np.asarray(arr, dtype=np.float32))
    except Exception:
        pass
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    if im.size != (w, h):
        im = im.resize((w, h), Image.Resampling.LANCZOS)
    out = TEX_DIR / name
    im.save(out, format="JPEG", quality=quality, optimize=True, progressive=True)
    print(f"Built {name:28s} {im.size} {out.stat().st_size:6d} B")


def build_floor_texture(stage_id, short_key, seed):
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    u = (xx + 0.5) / S - 0.5
    v = (yy + 0.5) / S - 0.5
    r = np.hypot(u, v) * 2.0
    ang = np.arctan2(v, u)
    n1 = _fbm(S, S, seed=seed)
    n2 = _fbm(S, S, freqs=(4, 8, 16), weights=(0.5, 0.3, 0.2), seed=seed + 7)

    ring_f = np.abs(np.sin(r * math.pi * 8.0))
    spoke_n = 24.0
    spoke_f = np.abs(np.sin(ang * spoke_n + np.floor(r * 8.0) * 0.45))
    mortar = np.minimum(
        np.clip((ring_f - 0.08) / 0.14, 0.0, 1.0),
        np.clip((spoke_f - 0.06) / 0.14, 0.0, 1.0),
    )
    star8 = np.cos(ang * 8.0) * 0.5 + 0.5
    star_inlay = (r < 0.44 + 0.10 * star8) & (r > 0.10)
    ring_rim = ((r > 0.88) & (r < 0.95)) | ((r > 0.42) & (r < 0.46)) | ((r > 0.18) & (r < 0.22))

    rgb = np.zeros((S, S, 3), dtype=np.float32)

    if stage_id == "ossuary_catacombs":
        base = (0.58 + 0.42 * n1) * (0.45 + 0.55 * mortar)
        rgb[..., 0] = 48 * base + 12 * n2
        rgb[..., 1] = 36 * base + 9 * n2
        rgb[..., 2] = 28 * base + 7 * n2
        sigil = (
            ring_rim
            | ((np.abs(np.sin(r * 22.0 + np.cos(ang * 6.0) * 1.8)) < 0.14) & (r < 0.82))
            | ((np.abs(np.sin(ang * 8.0)) < 0.09) & (r < 0.86))
        )
        rgb[sigil, 0] = 204 * (0.78 + 0.22 * n1[sigil])
        rgb[sigil, 1] = 162 * (0.78 + 0.22 * n1[sigil])
        rgb[sigil, 2] = 96 * (0.78 + 0.22 * n1[sigil])

    elif stage_id == "maelstrom_brigantine":
        plank_u = (xx / 12.0) % 1.0
        seam_x = np.clip(np.minimum(plank_u, 1.0 - plank_u) * 12.0, 0.28, 1.0)
        butt_y = np.clip(np.abs(np.sin(yy / 48.0 * math.pi + np.floor(xx / 12.0) * 1.1)) * 10.0, 0.38, 1.0)
        grain = 0.74 + 0.26 * np.sin(yy * 0.45 + n1 * 6.0)
        wood = grain * seam_x * butt_y * (0.78 + 0.22 * n2)
        rgb[..., 0] = 114 * wood
        rgb[..., 1] = 84 * wood
        rgb[..., 2] = 56 * wood
        grate = (np.abs(u) < 0.14) & (np.abs(v) < 0.14)
        bars = (np.abs(np.sin(xx * 0.65)) < 0.38) | (np.abs(np.sin(yy * 0.65)) < 0.38)
        rgb[grate] = np.where(bars[grate, None], np.array([62, 66, 70]), np.array([18, 22, 26]))
        rgb[ring_rim] = np.array([152, 126, 78])

    elif stage_id == "weeping_necropolis":
        moss = 0.52 + 0.48 * n1
        stone = mortar * (0.62 + 0.38 * n2)
        rgb[..., 0] = 36 * stone + 12 * moss
        rgb[..., 1] = 52 * moss + 26 * stone
        rgb[..., 2] = 40 * stone + 18 * moss
        carpet = np.abs(u) < 0.165
        gold_trim = (np.abs(u) >= 0.145) & (np.abs(u) < 0.168)
        brocade = 0.80 + 0.20 * np.sin(yy * 0.45) * np.cos(xx * 0.45)
        rgb[carpet, 0] = 162 * brocade[carpet]
        rgb[carpet, 1] = 24 * brocade[carpet]
        rgb[carpet, 2] = 40 * brocade[carpet]
        rgb[gold_trim] = np.array([202, 166, 96])

    elif stage_id == "astral_bastion":
        slab = (0.74 + 0.26 * n1) * (0.50 + 0.50 * mortar)
        crack = np.abs(n2 - 0.5) < 0.020
        rgb[..., 0] = 172 * slab
        rgb[..., 1] = 168 * slab
        rgb[..., 2] = 180 * slab
        rgb[crack] *= 0.38
        rgb[ring_rim | star_inlay] = np.array([138, 130, 194])

    elif stage_id == "boreal_abbey":
        snow_mask = np.clip((n1 * 0.7 + n2 * 0.3 - 0.28) * 2.2, 0.0, 1.0)
        slate = (0.58 + 0.42 * n2) * (0.48 + 0.52 * mortar)
        st_r, st_g, st_b = 58 * slate, 74 * slate, 96 * slate
        sn_r, sn_g, sn_b = 192 + 40 * n1, 212 + 34 * n1, 234 + 20 * n1
        rgb[..., 0] = st_r * (1.0 - snow_mask) + sn_r * snow_mask
        rgb[..., 1] = st_g * (1.0 - snow_mask) + sn_g * snow_mask
        rgb[..., 2] = st_b * (1.0 - snow_mask) + sn_b * snow_mask
        rgb[ring_rim] = np.array([96, 192, 202])

    elif stage_id == "celestial_throne":
        vein = np.abs(np.sin(xx * 0.08 + yy * 0.06 + n1 * 5.0))
        crack = vein < 0.065
        m_val = (0.82 + 0.18 * n1) * (0.60 + 0.40 * mortar)
        rgb[..., 0] = 206 * m_val
        rgb[..., 1] = 210 * m_val
        rgb[..., 2] = 220 * m_val
        rgb[crack] = np.array([56, 60, 72])
        rgb[ring_rim | star_inlay] = np.array([218, 180, 94])

    elif stage_id == "sylvan_nave":
        stone = 0.68 + 0.32 * n1
        moss_crevice = (1.0 - mortar) ** 0.7 + np.clip((n2 - 0.52) * 2.4, 0.0, 0.85)
        moss_w = np.clip(moss_crevice, 0.0, 1.0)
        rgb[..., 0] = (94 * stone) * (1.0 - moss_w) + (44 + 32 * n1) * moss_w
        rgb[..., 1] = (98 * stone) * (1.0 - moss_w) + (108 + 48 * n1) * moss_w
        rgb[..., 2] = (90 * stone) * (1.0 - moss_w) + (46 + 22 * n1) * moss_w
        rgb[ring_rim] = np.array([152, 130, 82])

    elif stage_id == "obsidian_orangerie":
        stone = (0.64 + 0.36 * n1) * (0.48 + 0.52 * mortar)
        moss_w = np.clip((1.0 - mortar) * 0.85 + (n2 - 0.58) * 1.8, 0.0, 1.0)
        rgb[..., 0] = (88 * stone) * (1.0 - moss_w) + 34 * moss_w
        rgb[..., 1] = (96 * stone) * (1.0 - moss_w) + 70 * moss_w
        rgb[..., 2] = (104 * stone) * (1.0 - moss_w) + 48 * moss_w
        rgb[star_inlay | ring_rim] = np.array([72, 38, 84])

    elif stage_id == "tidewater_pier":
        plank = (yy / 11.0) % 1.0
        seam = np.clip(np.minimum(plank, 1.0 - plank) * 11.0, 0.22, 1.0)
        grain = 0.72 + 0.28 * np.sin(xx * 0.55 + n1 * 6.5)
        w_val = grain * seam * (0.76 + 0.24 * n2)
        moss_edge = np.clip((r - 0.65) * 1.8 * n1, 0.0, 0.55)
        rgb[..., 0] = 98 * w_val * (1.0 - moss_edge) + 38 * moss_edge
        rgb[..., 1] = 86 * w_val * (1.0 - moss_edge) + 76 * moss_edge
        rgb[..., 2] = 74 * w_val * (1.0 - moss_edge) + 64 * moss_edge
        rgb[ring_rim] = np.array([156, 128, 80])

    vig = np.clip(1.10 - 0.40 * (r ** 1.55), 0.44, 1.06)[..., None]
    rgb *= vig
    _save_png(rgb, f"stage_{short_key}_floor.png", size=128, colors=24)


def build_wall_and_trim_textures(stage_id, short_key, seed):
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    n1 = _fbm(S, S, seed=seed + 101)
    n2 = _fbm(S, S, freqs=(4, 8, 16), weights=(0.5, 0.3, 0.2), seed=seed + 109)

    wall = np.zeros((S, S, 3), dtype=np.float32)
    by = (yy / 21.0) % 1.0
    row = np.floor(yy / 21.0)
    bx = ((xx + (row % 2) * 16.0) / 32.0) % 1.0
    ashlar = np.clip(np.minimum(bx, 1.0 - bx) * 14.0, 0.28, 1.0) * np.clip(np.minimum(by, 1.0 - by) * 12.0, 0.28, 1.0)
    frieze = 0.68 + 0.32 * np.sin(xx * 0.48) * np.cos(yy * 0.64)

    palettes = {
        "ossuary":    ((88, 72, 54),   (232, 176, 84), (196, 178, 146)),
        "brigantine": ((96, 68, 44),   (48, 224, 138), (168, 146, 112)),
        "necropolis": ((84, 90, 104),  (212, 48, 78),  (178, 184, 198)),
        "astral":     ((156, 152, 168),(148, 122, 238),(186, 180, 212)),
        "boreal":     ((92, 112, 136), (72, 236, 188), (176, 216, 232)),
        "throne":     ((194, 198, 210),(242, 196, 82), (228, 184, 72)),
        "sylvan":     ((88, 96, 82),   (118, 218, 96), (112, 82, 52)),
        "orangerie":  ((54, 64, 72),   (168, 92, 218), (64, 34, 72)),
        "pier":       ((86, 78, 70),   (238, 168, 72), (124, 96, 68)),
    }
    st_col, gl_col, tr_col = palettes[short_key]

    is_lower = yy >= 128
    shade_l = ashlar * (0.72 + 0.28 * n1)
    shade_f = (0.62 + 0.38 * frieze) * (0.76 + 0.24 * n2)
    sh = np.where(is_lower, shade_f, shade_l)
    for c in range(3):
        wall[:, :128, c] = st_col[c] * sh[:, :128]

    gx = (xx[:, 128:] - 192.0) / 59.0
    gy = (yy[:, 128:] - 128.0) / 120.0
    r_rose = np.hypot(gx, gy + 0.38)
    ang_r = np.arctan2(gy + 0.38, gx)
    lead = (
        (np.abs(np.sin(gx * 9.0)) < 0.12)
        | (np.abs(np.sin(gy * 12.0)) < 0.10)
        | (np.abs(r_rose - 0.48) < 0.05)
        | (np.abs(r_rose - 0.24) < 0.045)
        | ((r_rose < 0.50) & (np.abs(np.sin(ang_r * 6.0)) < 0.13))
    )
    cell_var = 0.68 + 0.32 * np.sin(gx * 12.0) * np.cos(gy * 14.0)
    alt_hue = (np.sin(gx * 7.0) * np.cos(gy * 9.0)) > 0.15
    w_right = wall[:, 128:]
    for c in range(3):
        c_main = gl_col[c] * cell_var
        c_sec = gl_col[(c + 1) % 3] * 0.75 * cell_var + 45.0
        w_right[..., c] = np.where(lead, st_col[c] * 0.32, np.where(alt_hue, c_sec, c_main))

    _save_png(wall, f"stage_{short_key}_wall.png", size=128, colors=24)

    T = 128
    ty, tx = np.mgrid[0:T, 0:T].astype(np.float32)
    nt = _fbm(T, T, seed=seed + 211)
    bands = 0.78 + 0.22 * np.sin(ty / float(T) * math.tau * 4.0 + np.sin(tx / float(T) * math.tau * 8.0) * 0.5)
    trim = np.zeros((T, T, 3), dtype=np.float32)
    for c in range(3):
        trim[..., c] = tr_col[c] * bands * (0.78 + 0.22 * nt)
    _save_png(trim, f"stage_{short_key}_trim.png", size=128, colors=20)


def build_skybox_texture(stage_id, short_key, seed):
    W, H = 512, 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / float(W)
    v = yy / float(H)
    clouds = _fbm(H, W, freqs=(2, 4, 8), weights=(0.50, 0.32, 0.18), seed=seed + 303)
    detail = _fbm(H, W, freqs=(4, 8, 16), weights=(0.5, 0.3, 0.2), seed=seed + 317)

    sky = np.zeros((H, W, 3), dtype=np.float32)

    if short_key == "ossuary":
        glow = np.exp(-((v - 0.62) ** 2) / 0.08) * (0.6 + 0.4 * clouds)
        arch_rib = np.abs(np.sin(u * math.pi * 8.0 + (v - 0.5) * 2.2)) < 0.08
        sky[..., 0] = 18 + 115 * glow + 24 * clouds
        sky[..., 1] = 12 + 78 * glow + 16 * clouds
        sky[..., 2] = 8 + 38 * glow + 10 * clouds
        sky[arch_rib] *= 0.62

    elif short_key == "brigantine":
        sky[..., 0] = 12 + 28 * clouds + 16 * (1.0 - v)
        sky[..., 1] = 28 + 48 * clouds + 24 * (1.0 - v)
        sky[..., 2] = 38 + 64 * clouds + 32 * (1.0 - v)
        dx, dy = (u - 0.66) * 1.8, (v - 0.46) * 1.2
        mr = np.hypot(dx, dy)
        mang = np.arctan2(dy, dx)
        swirl = np.sin(mang * 4.0 + 14.0 / (mr + 0.08) + detail * 2.5) * 0.5 + 0.5
        vortex_w = np.exp(-(mr ** 2) / 0.14)
        eye_dark = np.exp(-(mr ** 2) / 0.006)
        sky[..., 0] = sky[..., 0] * (1.0 - vortex_w) + (42 + 88 * swirl) * vortex_w * (1.0 - eye_dark)
        sky[..., 1] = sky[..., 1] * (1.0 - vortex_w) + (82 + 124 * swirl) * vortex_w * (1.0 - eye_dark)
        sky[..., 2] = sky[..., 2] * (1.0 - vortex_w) + (98 + 136 * swirl) * vortex_w * (1.0 - eye_dark)

    elif short_key == "necropolis":
        sky[..., 0] = 14 + 34 * clouds * (1.0 - v * 0.5)
        sky[..., 1] = 20 + 46 * clouds * (1.0 - v * 0.4)
        sky[..., 2] = 38 + 78 * clouds * (1.0 - v * 0.3)
        dx, dy = (u - 0.50) * 2.0, v - 0.30
        mr = np.hypot(dx, dy)
        halo = np.exp(-(mr ** 2) / 0.045)
        disc = mr < 0.155
        crater = 0.80 + 0.20 * detail
        sky[..., 0] += 95 * halo
        sky[..., 1] += 110 * halo
        sky[..., 2] += 145 * halo
        sky[disc, 0] = 232 * crater[disc]
        sky[disc, 1] = 238 * crater[disc]
        sky[disc, 2] = 248 * crater[disc]

    elif short_key == "astral":
        sky[..., 0] = 10 + 28 * clouds
        sky[..., 1] = 12 + 26 * clouds
        sky[..., 2] = 24 + 54 * clouds
        rng = np.random.default_rng(seed + 99)
        for _ in range(180):
            sx, sy = int(rng.integers(0, W)), int(rng.integers(0, int(H * 0.72)))
            sky[sy, sx] = [235, 240, 255]
        dx, dy = (u - 0.44) * 2.0, v - 0.34
        mr = np.hypot(dx, dy)
        disc = mr < 0.185
        fissure = (np.abs(detail - 0.48) < 0.018) & (mr < 0.16)
        crater = 0.76 + 0.24 * clouds
        sky[disc, 0] = 212 * crater[disc]
        sky[disc, 1] = 216 * crater[disc]
        sky[disc, 2] = 228 * crater[disc]
        sky[fissure] = [28, 24, 38]
        ex, ey = (u - 0.76) * 2.0, v - 0.22
        er = np.hypot(ex, ey)
        ring = np.exp(-((er - 0.085) ** 2) / 0.0005)
        void_core = er < 0.082
        sky[..., 0] += 185 * ring
        sky[..., 1] += 165 * ring
        sky[..., 2] += 245 * ring
        sky[void_core] = [6, 5, 12]

    elif short_key == "boreal":
        sky[..., 0] = 12 + 22 * clouds
        sky[..., 1] = 22 + 38 * clouds
        sky[..., 2] = 38 + 64 * clouds
        curtain = np.sin(u * math.tau * 3.5 + detail * 3.0) * 0.5 + 0.5
        aur_band = np.exp(-((v - 0.28 - 0.07 * np.sin(u * math.tau * 2.0)) ** 2) / 0.028) * curtain
        purp_band = np.exp(-((v - 0.18 - 0.06 * np.cos(u * math.tau * 2.0)) ** 2) / 0.024) * curtain
        sky[..., 0] += 155 * purp_band + 28 * aur_band
        sky[..., 1] += 225 * aur_band + 42 * purp_band
        sky[..., 2] += 145 * aur_band + 195 * purp_band
        mtn_h = 0.66 + 0.08 * np.sin(u * math.tau * 4.0) + 0.04 * detail[128, :][None, :]
        mtn = v > mtn_h
        sky[mtn, 0] = 36 + 48 * detail[mtn]
        sky[mtn, 1] = 52 + 64 * detail[mtn]
        sky[mtn, 2] = 78 + 82 * detail[mtn]

    elif short_key == "throne":
        sky[..., 0] = 34 + 65 * (1.0 - v) + 85 * clouds * (v > 0.45)
        sky[..., 1] = 52 + 88 * (1.0 - v) + 92 * clouds * (v > 0.45)
        sky[..., 2] = 86 + 115 * (1.0 - v) + 102 * clouds * (v > 0.45)
        dx, dy = (u - 0.50) * 2.0, v - 0.28
        mr = np.hypot(dx, dy)
        halo = np.exp(-(mr ** 2) / 0.06)
        disc = mr < 0.175
        sky[..., 0] += 95 * halo
        sky[..., 1] += 102 * halo
        sky[..., 2] += 118 * halo
        sky[disc, 0] = 236 * (0.85 + 0.15 * detail[disc])
        sky[disc, 1] = 240 * (0.85 + 0.15 * detail[disc])
        sky[disc, 2] = 250 * (0.85 + 0.15 * detail[disc])

    elif short_key == "sylvan":
        canopy = clouds * (1.0 - v * 0.6)
        rays = np.clip(np.sin((u - 0.5) * 18.0 + v * 6.0) * 0.5 + 0.5, 0.0, 1.0) * np.exp(-((u - 0.5) ** 2) / 0.12) * (1.0 - v * 0.5)
        sky[..., 0] = 18 + 38 * canopy + 135 * rays
        sky[..., 1] = 34 + 78 * canopy + 165 * rays
        sky[..., 2] = 24 + 46 * canopy + 95 * rays

    elif short_key == "orangerie":
        sky[..., 0] = 18 + 38 * clouds
        sky[..., 1] = 26 + 48 * clouds
        sky[..., 2] = 38 + 66 * clouds
        dx, dy = (u - 0.54) * 2.0, v - 0.26
        mr = np.hypot(dx, dy)
        halo = np.exp(-(mr ** 2) / 0.05)
        disc = mr < 0.135
        sky[..., 0] += 88 * halo
        sky[..., 1] += 102 * halo
        sky[..., 2] += 118 * halo
        sky[disc] = [232, 240, 246]

    elif short_key == "pier":
        is_sea = v > 0.58
        sky[..., 0] = 22 + 44 * clouds
        sky[..., 1] = 26 + 48 * clouds
        sky[..., 2] = 36 + 58 * clouds
        dx, dy = (u - 0.52) * 2.0, v - 0.28
        mr = np.hypot(dx, dy)
        halo = np.exp(-(mr ** 2) / 0.05)
        disc = mr < 0.155
        sky[..., 0] += 112 * halo
        sky[..., 1] += 96 * halo
        sky[..., 2] += 64 * halo
        sky[disc, 0] = 246 * (0.82 + 0.18 * detail[disc])
        sky[disc, 1] = 232 * (0.82 + 0.18 * detail[disc])
        sky[disc, 2] = 192 * (0.82 + 0.18 * detail[disc])
        wave = np.sin(v * 90.0 + detail * 6.0) * 0.5 + 0.5
        glint = np.exp(-((u - 0.52) ** 2) / 0.018) * wave
        sky[is_sea, 0] = 16 + 22 * wave[is_sea] + 185 * glint[is_sea]
        sky[is_sea, 1] = 24 + 30 * wave[is_sea] + 158 * glint[is_sea]
        sky[is_sea, 2] = 36 + 42 * wave[is_sea] + 104 * glint[is_sea]

    abyss = np.clip((0.92 - v) / 0.24, 0.12, 1.0)[..., None]
    sky *= abyss
    _save_jpg(sky, f"stage_{short_key}_sky.jpg", w=512, h=256, quality=54)


def build_all_stage_textures():
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        ("ossuary_catacombs",    "ossuary",    101),
        ("maelstrom_brigantine", "brigantine", 202),
        ("weeping_necropolis",   "necropolis", 303),
        ("astral_bastion",       "astral",     404),
        ("boreal_abbey",         "boreal",     505),
        ("celestial_throne",     "throne",     606),
        ("sylvan_nave",          "sylvan",     707),
        ("obsidian_orangerie",   "orangerie",  808),
        ("tidewater_pier",       "pier",       909),
    ]
    for stage_id, short_key, seed in specs:
        build_floor_texture(stage_id, short_key, seed)
        build_wall_and_trim_textures(stage_id, short_key, seed)
        build_skybox_texture(stage_id, short_key, seed)


if __name__ == "__main__":
    build_all_stage_textures()
