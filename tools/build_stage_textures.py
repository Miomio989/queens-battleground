"""Deterministic Procedural PBR-Baked Stage Texture & Panoramic Skybox Studio.

Generates crisp, low-footprint Power-of-Two stage textures (512x512 floor/wall PNGs,
256x256 trim PNGs, and 1024x512 panoramic skybox JPEGs) for all 9 new stages in
concept/new-stages.zip while preserving OpenGL 1.1 trilinear mipmap compatibility.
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


def _fbm(h, w, freqs=(2, 4, 8, 16, 32), weights=(0.42, 0.26, 0.16, 0.10, 0.06), seed=42):
    """Fast tileable multi-octave sinusoidal + random-phase fBm noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / float(w)
    v = vv = yy / float(h)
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


def _save_png(arr, name, quantize_colors=256):
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    if quantize_colors:
        im = im.quantize(colors=quantize_colors, method=Image.Quantize.MEDIANCUT).convert("RGB")
    out = TEX_DIR / name
    im.save(out, format="PNG", optimize=True)
    print(f"Built {name:28s} {im.size} {out.stat().st_size // 1024:4d} KB")


def _save_jpg(arr, name, quality=86):
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    out = TEX_DIR / name
    im.save(out, format="JPEG", quality=quality, optimize=True)
    print(f"Built {name:28s} {im.size} {out.stat().st_size // 1024:4d} KB")


def build_floor_texture(stage_id, short_key, seed):
    S = 512
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    u = (xx + 0.5) / S - 0.5
    v = (yy + 0.5) / S - 0.5
    r = np.hypot(u, v) * 2.0  # 0 at center, 1 at inscribed circle
    ang = np.arctan2(v, u)
    n1 = _fbm(S, S, seed=seed)
    n2 = _fbm(S, S, freqs=(6, 12, 24, 48), weights=(0.4, 0.3, 0.2, 0.1), seed=seed + 7)

    # Radial masonry joints & concentric rings
    ring_f = np.abs(np.sin(r * math.pi * 8.0))
    spoke_n = 24.0
    spoke_f = np.abs(np.sin(ang * spoke_n + np.floor(r * 8.0) * 0.45))
    mortar = np.minimum(
        np.clip((ring_f - 0.08) / 0.12, 0.0, 1.0),
        np.clip((spoke_f - 0.06) / 0.12, 0.0, 1.0),
    )
    star8 = np.cos(ang * 8.0) * 0.5 + 0.5
    star_inlay = (r < 0.44 + 0.10 * star8) & (r > 0.10)
    ring_rim = ((r > 0.88) & (r < 0.95)) | ((r > 0.42) & (r < 0.46)) | ((r > 0.18) & (r < 0.22))

    rgb = np.zeros((S, S, 3), dtype=np.float32)

    if stage_id == "ossuary_catacombs":
        # Dark sepia-obsidian crypt stone + ornate golden-ivory occult sigil medallion
        base = (0.55 + 0.45 * n1) * (0.4 + 0.6 * mortar)
        rgb[..., 0] = 44 * base + 14 * n2
        rgb[..., 1] = 34 * base + 10 * n2
        rgb[..., 2] = 26 * base + 8 * n2
        sigil = (
            ring_rim
            | ((np.abs(np.sin(r * 22.0 + np.cos(ang * 6.0) * 1.8)) < 0.14) & (r < 0.82))
            | ((np.abs(np.sin(ang * 8.0)) < 0.09) & (r < 0.86))
        )
        rgb[sigil, 0] = 198 * (0.75 + 0.25 * n1[sigil])
        rgb[sigil, 1] = 158 * (0.75 + 0.25 * n1[sigil])
        rgb[sigil, 2] = 94 * (0.75 + 0.25 * n1[sigil])

    elif stage_id == "maelstrom_brigantine":
        # Weather-beaten oak ship deck planks + central recessed iron cargo grate
        plank_u = (xx / 24.0) % 1.0
        seam_x = np.clip(np.minimum(plank_u, 1.0 - plank_u) * 14.0, 0.25, 1.0)
        butt_y = np.clip(np.abs(np.sin(yy / 96.0 * math.pi + np.floor(xx / 24.0) * 1.1)) * 12.0, 0.35, 1.0)
        grain = 0.72 + 0.28 * np.sin(yy * 0.35 + n1 * 8.0)
        wood = grain * seam_x * butt_y * (0.75 + 0.25 * n2)
        rgb[..., 0] = 112 * wood
        rgb[..., 1] = 82 * wood
        rgb[..., 2] = 54 * wood
        # Central square cargo hatch grate
        grate = (np.abs(u) < 0.14) & (np.abs(v) < 0.14)
        bars = (np.abs(np.sin(xx * 0.35)) < 0.38) | (np.abs(np.sin(yy * 0.35)) < 0.38)
        rgb[grate] = np.where(bars[grate, None], np.array([58, 62, 66]), np.array([18, 22, 26]))
        rgb[ring_rim] = np.array([148, 122, 74]) * (0.8 + 0.2 * n1[ring_rim, None])

    elif stage_id == "weeping_necropolis":
        # Dark mossy cemetery turf/stone bisected by royal-crimson velvet carpet runner
        moss = 0.5 + 0.5 * n1
        stone = mortar * (0.6 + 0.4 * n2)
        rgb[..., 0] = 34 * stone + 12 * moss
        rgb[..., 1] = 48 * moss + 26 * stone
        rgb[..., 2] = 38 * stone + 18 * moss
        # Velvet crimson carpet along V-axis (Z-axis in world!)
        carpet = np.abs(u) < 0.165
        gold_trim = (np.abs(u) >= 0.145) & (np.abs(u) < 0.168)
        brocade = 0.78 + 0.22 * np.sin(yy * 0.28) * np.cos(xx * 0.28) + 0.18 * n2
        rgb[carpet, 0] = 156 * brocade[carpet]
        rgb[carpet, 1] = 22 * brocade[carpet]
        rgb[carpet, 2] = 38 * brocade[carpet]
        rgb[gold_trim] = np.array([196, 162, 92]) * (0.8 + 0.2 * n1[gold_trim, None])

    elif stage_id == "astral_bastion":
        # Pale weathered limestone slabs + silver-violet cosmic cracks & eclipse rings
        slab = (0.72 + 0.28 * n1) * (0.48 + 0.52 * mortar)
        crack = np.abs(n2 - 0.5) < 0.018
        rgb[..., 0] = 168 * slab
        rgb[..., 1] = 164 * slab
        rgb[..., 2] = 174 * slab
        rgb[crack] *= 0.35
        rgb[ring_rim | star_inlay, 0] = 132 * (0.8 + 0.2 * n1[ring_rim | star_inlay])
        rgb[ring_rim | star_inlay, 1] = 124 * (0.8 + 0.2 * n1[ring_rim | star_inlay])
        rgb[ring_rim | star_inlay, 2] = 186 * (0.8 + 0.2 * n1[ring_rim | star_inlay])

    elif stage_id == "boreal_abbey":
        # Snow-blanketed glacial slate flagstones with frost drifts & aurora ice sheen
        snow_mask = np.clip((n1 * 0.7 + n2 * 0.3 - 0.28) * 2.2, 0.0, 1.0)
        slate = (0.55 + 0.45 * n2) * (0.45 + 0.55 * mortar)
        st_r, st_g, st_b = 58 * slate, 74 * slate, 96 * slate
        sn_r, sn_g, sn_b = 188 + 44 * n1, 208 + 38 * n1, 232 + 22 * n1
        rgb[..., 0] = st_r * (1.0 - snow_mask) + sn_r * snow_mask
        rgb[..., 1] = st_g * (1.0 - snow_mask) + sn_g * snow_mask
        rgb[..., 2] = st_b * (1.0 - snow_mask) + sn_b * snow_mask
        rgb[ring_rim, 0] = 96
        rgb[ring_rim, 1] = 188
        rgb[ring_rim, 2] = 196

    elif stage_id == "celestial_throne":
        # Cracked white Carrara marble platform + golden sovereign inlays
        vein = np.abs(np.sin(xx * 0.045 + yy * 0.035 + n1 * 5.5))
        crack = vein < 0.065
        m_val = (0.80 + 0.20 * n1) * (0.58 + 0.42 * mortar)
        rgb[..., 0] = 202 * m_val
        rgb[..., 1] = 206 * m_val
        rgb[..., 2] = 216 * m_val
        rgb[crack] = np.array([54, 58, 68])
        rgb[ring_rim | star_inlay, 0] = 214 * (0.82 + 0.18 * n2[ring_rim | star_inlay])
        rgb[ring_rim | star_inlay, 1] = 176 * (0.82 + 0.18 * n2[ring_rim | star_inlay])
        rgb[ring_rim | star_inlay, 2] = 92 * (0.82 + 0.18 * n2[ring_rim | star_inlay])

    elif stage_id == "sylvan_nave":
        # Moss-overgrown cathedral flagstones with lush emerald moss in mortar crevices
        stone = 0.65 + 0.35 * n1
        moss_crevice = (1.0 - mortar) ** 0.7 + np.clip((n2 - 0.52) * 2.5, 0.0, 0.85)
        moss_w = np.clip(moss_crevice, 0.0, 1.0)
        rgb[..., 0] = (92 * stone) * (1.0 - moss_w) + (42 + 34 * n1) * moss_w
        rgb[..., 1] = (96 * stone) * (1.0 - moss_w) + (104 + 52 * n1) * moss_w
        rgb[..., 2] = (88 * stone) * (1.0 - moss_w) + (44 + 24 * n1) * moss_w
        rgb[ring_rim, 0] = 148
        rgb[ring_rim, 1] = 126
        rgb[ring_rim, 2] = 78

    elif stage_id == "obsidian_orangerie":
        # Cracked conservatory flagstones with dark moss seams & velvet black-rose inlay
        stone = (0.62 + 0.38 * n1) * (0.45 + 0.55 * mortar)
        moss_w = np.clip((1.0 - mortar) * 0.85 + (n2 - 0.58) * 1.8, 0.0, 1.0)
        rgb[..., 0] = (86 * stone) * (1.0 - moss_w) + 32 * moss_w
        rgb[..., 1] = (94 * stone) * (1.0 - moss_w) + 68 * moss_w
        rgb[..., 2] = (102 * stone) * (1.0 - moss_w) + 46 * moss_w
        rgb[star_inlay | ring_rim, 0] = 68
        rgb[star_inlay | ring_rim, 1] = 36
        rgb[star_inlay | ring_rim, 2] = 78

    elif stage_id == "tidewater_pier":
        # Salt-weathered coastal timber pier planking + wet dark gaps & brass compass
        plank = (yy / 22.0) % 1.0
        seam = np.clip(np.minimum(plank, 1.0 - plank) * 13.0, 0.18, 1.0)
        grain = 0.70 + 0.30 * np.sin(xx * 0.32 + n1 * 7.5)
        w_val = grain * seam * (0.72 + 0.28 * n2)
        moss_edge = np.clip((r - 0.65) * 1.8 * n1, 0.0, 0.55)
        rgb[..., 0] = 96 * w_val * (1.0 - moss_edge) + 38 * moss_edge
        rgb[..., 1] = 84 * w_val * (1.0 - moss_edge) + 74 * moss_edge
        rgb[..., 2] = 72 * w_val * (1.0 - moss_edge) + 62 * moss_edge
        rgb[ring_rim, 0] = 152
        rgb[ring_rim, 1] = 124
        rgb[ring_rim, 2] = 76

    # Soft radial dark vignette at outer curb for crisp 3D Ring-Out readability
    vig = np.clip(1.08 - 0.32 * (r ** 1.6), 0.52, 1.04)[..., None]
    rgb *= vig
    _save_png(rgb, f"stage_{short_key}_floor.png")


def build_wall_and_trim_textures(stage_id, short_key, seed):
    S = 512
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    n1 = _fbm(S, S, seed=seed + 101)
    n2 = _fbm(S, S, freqs=(8, 16, 32, 64), weights=(0.4, 0.3, 0.2, 0.1), seed=seed + 109)

    # Left half (0..256): Masonry / Carved Reliefs / Wood / Marble
    # Right half (256..512): Luminous Stained Glass Lancet / Rose Window / Reliquary
    wall = np.zeros((S, S, 3), dtype=np.float32)

    # Brick / ashlar pattern for left half
    by = (yy / 42.0) % 1.0
    row = np.floor(yy / 42.0)
    bx = ((xx + (row % 2) * 32.0) / 64.0) % 1.0
    ashlar = np.clip(np.minimum(bx, 1.0 - bx) * 16.0, 0.25, 1.0) * np.clip(np.minimum(by, 1.0 - by) * 14.0, 0.25, 1.0)
    frieze = 0.65 + 0.35 * np.sin(xx * 0.24) * np.cos(yy * 0.32)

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

    # Left half: stone/wood masonry + carved gothic frieze on lower half
    is_lower = yy >= 256
    shade_l = ashlar * (0.68 + 0.32 * n1)
    shade_f = (0.58 + 0.42 * frieze) * (0.72 + 0.28 * n2)
    sh = np.where(is_lower, shade_f, shade_l)
    for c in range(3):
        wall[:, :256, c] = st_col[c] * sh[:, :256]

    # Right half: Pointed Gothic Stained Glass Lancet with lead cames & jewel rose
    gx = (xx[:, 256:] - 384.0) / 118.0
    gy = (yy[:, 256:] - 256.0) / 240.0
    r_rose = np.hypot(gx, gy + 0.38)
    ang_r = np.arctan2(gy + 0.38, gx)
    lead = (
        (np.abs(np.sin(gx * 9.0)) < 0.11)
        | (np.abs(np.sin(gy * 12.0)) < 0.09)
        | (np.abs(r_rose - 0.48) < 0.045)
        | (np.abs(r_rose - 0.24) < 0.04)
        | ((r_rose < 0.50) & (np.abs(np.sin(ang_r * 6.0)) < 0.12))
    )
    cell_var = 0.65 + 0.35 * np.sin(gx * 14.0 + n2[:, 256:] * 4.0) * np.cos(gy * 16.0)
    alt_hue = (np.sin(gx * 7.0) * np.cos(gy * 9.0)) > 0.15
    w_right = wall[:, 256:]
    for c in range(3):
        c_main = gl_col[c] * cell_var
        c_sec = gl_col[(c + 1) % 3] * 0.75 * cell_var + 45.0
        w_right[..., c] = np.where(lead, st_col[c] * 0.32, np.where(alt_hue, c_sec, c_main))

    _save_png(wall, f"stage_{short_key}_wall.png")

    # 256x256 Trim texture for sculpted landmark props (bell_tris)
    T = 256
    ty, tx = np.mgrid[0:T, 0:T].astype(np.float32)
    nt = _fbm(T, T, seed=seed + 211)
    bands = 0.76 + 0.24 * np.sin(ty / float(T) * math.tau * 4.0 + np.sin(tx / float(T) * math.tau * 8.0) * 0.6)
    trim = np.zeros((T, T, 3), dtype=np.float32)
    for c in range(3):
        trim[..., c] = tr_col[c] * bands * (0.74 + 0.26 * nt)
    _save_png(trim, f"stage_{short_key}_trim.png", quantize_colors=128)


def build_skybox_texture(stage_id, short_key, seed):
    W, H = 1024, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / float(W)
    v = yy / float(H)
    clouds = _fbm(H, W, freqs=(2, 4, 8, 16), weights=(0.45, 0.30, 0.15, 0.10), seed=seed + 303)
    detail = _fbm(H, W, freqs=(6, 12, 24), weights=(0.5, 0.3, 0.2), seed=seed + 317)

    sky = np.zeros((H, W, 3), dtype=np.float32)

    if short_key == "ossuary":
        # Subterranean vaulted catacomb vista with warm amber candle glow at horizon
        glow = np.exp(-((v - 0.62) ** 2) / 0.08) * (0.6 + 0.4 * clouds)
        arch_rib = np.abs(np.sin(u * math.pi * 8.0 + (v - 0.5) * 2.2)) < 0.08
        sky[..., 0] = 18 + 115 * glow + 24 * clouds
        sky[..., 1] = 12 + 78 * glow + 16 * clouds
        sky[..., 2] = 8 + 38 * glow + 10 * clouds
        sky[arch_rib] *= 0.62

    elif short_key == "brigantine":
        # Stormy dark-teal ocean + colossal swirling Maelstrom vortex + forked lightning!
        sky[..., 0] = 12 + 28 * clouds + 16 * (1.0 - v)
        sky[..., 1] = 28 + 48 * clouds + 24 * (1.0 - v)
        sky[..., 2] = 38 + 64 * clouds + 32 * (1.0 - v)
        # Swirling Maelstrom vortex centered at (u=0.66, v=0.46)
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
        # Midnight indigo sky + giant luminous silver Full Moon at (u=0.50, v=0.30)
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
        # Deep starry cosmos + Giant Cracked Full Moon (u=0.44, v=0.34) + Black-Sun Eclipse (u=0.76, v=0.22)!
        sky[..., 0] = 10 + 28 * clouds
        sky[..., 1] = 12 + 26 * clouds
        sky[..., 2] = 24 + 54 * clouds
        # Stars
        rng = np.random.default_rng(seed + 99)
        for _ in range(420):
            sx, sy = int(rng.integers(0, W)), int(rng.integers(0, int(H * 0.72)))
            sky[sy, sx] = [235, 240, 255]
        # Cracked Moon
        dx, dy = (u - 0.44) * 2.0, v - 0.34
        mr = np.hypot(dx, dy)
        disc = mr < 0.185
        fissure = (np.abs(detail - 0.48) < 0.016) & (mr < 0.16)
        crater = 0.76 + 0.24 * clouds
        sky[disc, 0] = 212 * crater[disc]
        sky[disc, 1] = 216 * crater[disc]
        sky[disc, 2] = 228 * crater[disc]
        sky[fissure] = [28, 24, 38]
        # Black-Sun Void Eclipse at (u=0.76, v=0.22)
        ex, ey = (u - 0.76) * 2.0, v - 0.22
        er = np.hypot(ex, ey)
        ring = np.exp(-((er - 0.085) ** 2) / 0.00045)
        void_core = er < 0.082
        sky[..., 0] += 185 * ring
        sky[..., 1] += 165 * ring
        sky[..., 2] += 245 * ring
        sky[void_core] = [6, 5, 12]

    elif short_key == "boreal":
        # Arctic night sky + emerald & violet-magenta Aurora Borealis curtains + snowy mountain peaks!
        sky[..., 0] = 12 + 22 * clouds
        sky[..., 1] = 22 + 38 * clouds
        sky[..., 2] = 38 + 64 * clouds
        curtain = np.sin(u * math.tau * 3.5 + detail * 3.2) * 0.5 + 0.5
        aur_band = np.exp(-((v - 0.28 - 0.07 * np.sin(u * math.tau * 2.0)) ** 2) / 0.028) * curtain
        purp_band = np.exp(-((v - 0.18 - 0.06 * np.cos(u * math.tau * 2.0)) ** 2) / 0.024) * curtain
        sky[..., 0] += 155 * purp_band + 28 * aur_band
        sky[..., 1] += 225 * aur_band + 42 * purp_band
        sky[..., 2] += 145 * aur_band + 195 * purp_band
        # Distant snowy mountain ridge around v=0.68
        mtn_h = 0.66 + 0.08 * np.sin(u * math.tau * 4.0) + 0.04 * detail[256, :][None, :]
        mtn = v > mtn_h
        sky[mtn, 0] = 36 + 48 * detail[mtn]
        sky[mtn, 1] = 52 + 64 * detail[mtn]
        sky[mtn, 2] = 78 + 82 * detail[mtn]

    elif short_key == "throne":
        # Celestial azure & silver-moon sky above a luminous sea of billowy cumulus clouds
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
        # Overgrown cathedral canopy with emerald foliage & golden sunbeams streaming from above
        canopy = clouds * (1.0 - v * 0.6)
        rays = np.clip(np.sin((u - 0.5) * 18.0 + v * 6.0) * 0.5 + 0.5, 0.0, 1.0) * np.exp(-((u - 0.5) ** 2) / 0.12) * (1.0 - v * 0.5)
        sky[..., 0] = 18 + 38 * canopy + 135 * rays
        sky[..., 1] = 34 + 78 * canopy + 165 * rays
        sky[..., 2] = 24 + 46 * canopy + 95 * rays

    elif short_key == "orangerie":
        # Misty Victorian glasshouse night sky with pale full moon & ribbed glass dome silhouettes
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
        # Coastal storm clouds + giant warm-gold Full Moon + shimmering golden reflection on dark sea!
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
        # Shimmering moonlit water reflection below horizon (v > 0.58)
        wave = np.sin(v * 140.0 + detail * 8.0) * 0.5 + 0.5
        glint = np.exp(-((u - 0.52) ** 2) / 0.018) * wave
        sky[is_sea, 0] = 16 + 22 * wave[is_sea] + 185 * glint[is_sea]
        sky[is_sea, 1] = 24 + 30 * wave[is_sea] + 158 * glint[is_sea]
        sky[is_sea, 2] = 36 + 42 * wave[is_sea] + 104 * glint[is_sea]

    # Distant gothic spire silhouette band near horizon (v ~ 0.62..0.78) for depth
    if short_key in ("necropolis", "astral", "pier"):
        im = Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8), mode="RGB")
        dr = ImageDraw.Draw(im)
        rng = np.random.default_rng(seed + 505)
        base_y = int(H * 0.62)
        for sx in range(0, W, 22):
            if abs(sx - W // 2) < 90 and short_key == "necropolis":
                continue
            sh = int(rng.integers(18, 78))
            col = (10, 12, 20)
            dr.rectangle([sx, base_y - sh, sx + 16, base_y + 18], fill=col)
            dr.polygon([(sx - 2, base_y - sh), (sx + 8, base_y - sh - 28), (sx + 18, base_y - sh)], fill=col)
        sky = np.asarray(im, dtype=np.float32)

    # Dark lower abyss fade
    abyss = np.clip((0.92 - v) / 0.24, 0.12, 1.0)[..., None]
    sky *= abyss
    _save_jpg(sky, f"stage_{short_key}_sky.jpg")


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
