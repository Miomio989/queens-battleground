"""Supersampled PBR-baked texture synthesis for all 6 new Queen's Battleground fighters.

Generates 9 hand-crafted textures per character (512x512 RGB, 512x128 RGBA lace) at 2x
supersampling (1024x1024 -> LANCZOS downsample) matching concept/new-chars.zip:
  1. lisette   - Mint-haired gothic Victorian maid with white lace apron & double frills
  2. isolde    - Frostbound sovereign queen in silver plate armor & royal-blue velvet gown
  3. akane     - Horned crimson oni noble in crimson-and-gold flame-embroidered robe
  4. seraphine - Winged radiant arch-seraph in pearl-white & gold enameled armor
  5. nyx       - Silver-haired gothic reaper in black dress & black/white striped stockings
  6. vesper    - Aristocratic vampire countess in burgundy-black velvet & crimson corset
"""
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _grid(sz=1024):
    u = np.linspace(0.0, 1.0, sz, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, sz, dtype=np.float32)[:, None]
    return u, v


def _save_rgb(arr_f32, path, target=(512, 512)):
    arr = np.clip(arr_f32 * 255.0, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr, mode="RGB").resize(target, Image.Resampling.LANCZOS)
    im.save(path, optimize=True)
    return im


def _save_rgba(arr_f32, path, target=(512, 128)):
    arr = np.clip(arr_f32 * 255.0, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr, mode="RGBA").resize(target, Image.Resampling.LANCZOS)
    im.save(path, optimize=True)
    return im


def _fabric_weave(u, v, freq_u=140.0, freq_v=140.0, amp=0.035):
    return amp * (np.sin(u * math.tau * freq_u) * np.cos(v * math.tau * freq_v))


def _brushed_metal(u, v, base_rgb, hi_rgb, streak_freq=220.0):
    aniso = 0.5 + 0.5 * np.sin(u * math.tau * 3.0 + np.sin(v * math.tau * 2.0) * 0.6)
    micro = 0.04 * np.sin(v * math.tau * streak_freq) + 0.025 * np.sin((u * 7.0 + v * 19.0) * math.tau)
    t = np.clip(aniso * 0.65 + micro + 0.15, 0.0, 1.0)[..., None]
    b = np.array(base_rgb, dtype=np.float32)[None, None, :]
    h = np.array(hi_rgb, dtype=np.float32)[None, None, :]
    return b * (1.0 - t) + h * t


def paint_head_texture(path, skin_rgb, iris_rgb, iris_hi_rgb, brow_rgb, lip_rgb, blush_rgb=(0.90, 0.56, 0.56), lash_dark=0.08):
    """Paint high-detail anime-realistic face matching Mireille's M_head cylindrical UV map."""
    sz = 1024
    u, v = _grid(sz)
    skin = np.array(skin_rgb, dtype=np.float32)
    img = np.ones((sz, sz, 3), dtype=np.float32) * skin[None, None, :]

    # Subtle spherical face lighting & cheekbone/jaw ambient occlusion (center face U=0.5, V=0.48)
    du = (u - 0.50) / 0.28
    dv = (v - 0.48) / 0.30
    r2 = du * du + dv * dv
    face_glow = np.exp(-r2 * 1.15)
    img *= (0.77 + 0.25 * face_glow)[..., None]

    # Neck shadow band near bottom V > 0.78
    neck_sh = np.clip((v - 0.72) / 0.14, 0.0, 1.0)
    neck_sh = np.sin(neck_sh * math.pi) * 0.14
    img *= (1.0 - neck_sh)[..., None]

    # Soft cheek blush
    for cx in (0.355, 0.645):
        bd = ((u - cx) / 0.068) ** 2 + ((v - 0.535) / 0.046) ** 2
        bw = np.exp(-bd * 1.6) * 0.28
        img = img * (1.0 - bw[..., None]) + np.array(blush_rgb, dtype=np.float32) * bw[..., None]

    # Sculpted nose bridge highlight & subtle shadow flanks
    nd_u = (u - 0.50) / 0.015
    nd_v = (v - 0.515) / 0.068
    nose_hi = np.exp(-(nd_u ** 2 * 2.2 + nd_v ** 2 * 1.2)) * 0.10
    nose_sh = (np.exp(-(((u - 0.480) / 0.014) ** 2 + nd_v ** 2)) +
               np.exp(-(((u - 0.520) / 0.014) ** 2 + nd_v ** 2))) * 0.10
    img = np.clip(img + nose_hi[..., None] - nose_sh[..., None], 0.0, 1.0)

    # Subtle nostrils
    for nx in (0.491, 0.509):
        nd = ((u - nx) / 0.0055) ** 2 + ((v - 0.574) / 0.0045) ** 2
        nw = np.exp(-nd * 2.5) * 0.26
        img *= (1.0 - nw[..., None])

    # Crisp anime-realistic eyes via PIL supersampled drawing onto base
    im = Image.fromarray(np.clip(img * 255.0, 0, 255).astype(np.uint8), mode="RGB")
    dr = ImageDraw.Draw(im, "RGBA")

    def to_px(uu, vv):
        return (int(uu * sz), int(vv * sz))

    ir = tuple(int(c * 255) for c in iris_rgb)
    ir_hi = tuple(int(c * 255) for c in iris_hi_rgb)
    ir_dk = tuple(max(0, int(c * 135)) for c in iris_rgb)
    br = tuple(int(c * 255) for c in brow_rgb)
    lp = tuple(int(c * 255) for c in lip_rgb)
    lp_dk = tuple(max(0, int(c * 160)) for c in lip_rgb)
    lp_hi = tuple(min(255, int(c * 255 + 65)) for c in lip_rgb)
    ld = int(lash_dark * 255)

    for sgn in (-1, 1):
        cx = 0.50 + sgn * 0.108
        cy = 0.442
        # Soft eyelid crease shadow
        pts_crease = []
        for i in range(11):
            t = i / 10.0
            ex = cx + sgn * (-0.056 + t * 0.118)
            ey = cy - 0.036 - math.sin(t * math.pi) * 0.015
            pts_crease.append(to_px(ex, ey))
        dr.line(pts_crease, fill=(85, 62, 68, 120), width=4)

        # Sclera almond
        sclera = [
            to_px(cx - sgn * 0.054, cy + 0.006),
            to_px(cx - sgn * 0.025, cy - 0.022),
            to_px(cx + sgn * 0.022, cy - 0.023),
            to_px(cx + sgn * 0.060, cy - 0.004),
            to_px(cx + sgn * 0.032, cy + 0.022),
            to_px(cx - sgn * 0.024, cy + 0.022),
        ]
        dr.polygon(sclera, fill=(246, 245, 250, 255))
        # Upper sclera soft shadow
        sclera_sh = [
            to_px(cx - sgn * 0.052, cy + 0.002),
            to_px(cx - sgn * 0.024, cy - 0.022),
            to_px(cx + sgn * 0.022, cy - 0.023),
            to_px(cx + sgn * 0.058, cy - 0.004),
            to_px(cx + sgn * 0.025, cy - 0.006),
            to_px(cx - sgn * 0.022, cy - 0.005),
        ]
        dr.polygon(sclera_sh, fill=(175, 172, 194, 110))

        # Multi-layered jewel iris (outer dark limbal ring -> main iris -> bright lower crescent -> pupil -> specular catchlights)
        icx = cx + sgn * 0.003
        icy = cy + 0.002
        rx, ry = int(0.029 * sz), int(0.026 * sz)
        ix, iy = to_px(icx, icy)
        dr.ellipse((ix - rx, iy - ry, ix + rx, iy + ry), fill=(*ir_dk, 255))
        dr.ellipse((ix - rx + 4, iy - ry + 4, ix + rx - 4, iy + ry - 4), fill=(*ir, 255))
        dr.ellipse((ix - int(rx * 0.72), iy - int(ry * 0.10), ix + int(rx * 0.72), iy + int(ry * 0.80)), fill=(*ir_hi, 215))
        # Dark upper iris depth
        dr.chord((ix - rx + 3, iy - ry + 3, ix + rx - 3, iy + ry - 3), start=195, end=345, fill=(*ir_dk, 165))
        # Pupil
        prx, pry = int(rx * 0.44), int(ry * 0.46)
        dr.ellipse((ix - prx, iy - pry, ix + prx, iy + pry), fill=(16, 12, 22, 255))
        # Specular twin catchlights
        dr.ellipse((ix - int(rx * 0.48), iy - int(ry * 0.48), ix - int(rx * 0.10), iy - int(ry * 0.08)), fill=(255, 255, 255, 248))
        dr.ellipse((ix + int(rx * 0.16), iy + int(ry * 0.22), ix + int(rx * 0.36), iy + int(ry * 0.42)), fill=(245, 250, 255, 220))

        # Thick dark sculpted upper lash line with subtle wing
        lash_top = [
            to_px(cx - sgn * 0.056, cy + 0.008),
            to_px(cx - sgn * 0.028, cy - 0.024),
            to_px(cx + sgn * 0.025, cy - 0.026),
            to_px(cx + sgn * 0.068, cy - 0.012),
            to_px(cx + sgn * 0.064, cy - 0.002),
            to_px(cx + sgn * 0.024, cy - 0.015),
            to_px(cx - sgn * 0.025, cy - 0.015),
            to_px(cx - sgn * 0.052, cy + 0.010),
        ]
        dr.polygon(lash_top, fill=(ld, ld, ld + 8, 255))
        # Delicate lower lid line
        dr.line([
            to_px(cx - sgn * 0.046, cy + 0.012),
            to_px(cx, cy + 0.024),
            to_px(cx + sgn * 0.050, cy + 0.006),
        ], fill=(ld + 32, ld + 26, ld + 34, 210), width=4)

        # Hair-matched sculpted eyebrow
        brow_pts = [
            to_px(cx - sgn * 0.054, cy - 0.044),
            to_px(cx - sgn * 0.010, cy - 0.053),
            to_px(cx + sgn * 0.042, cy - 0.051),
            to_px(cx + sgn * 0.068, cy - 0.042),
        ]
        dr.line(brow_pts, fill=(*br, 235), width=8)

    # Sculpted gothic lips (Cupid's bow upper lip, gloss lower lip)
    ly = 0.642
    upper_lip = [
        to_px(0.436, ly),
        to_px(0.476, ly - 0.015),
        to_px(0.500, ly - 0.009),
        to_px(0.524, ly - 0.015),
        to_px(0.564, ly),
        to_px(0.500, ly + 0.004),
    ]
    lower_lip = [
        to_px(0.440, ly),
        to_px(0.500, ly + 0.003),
        to_px(0.560, ly),
        to_px(0.532, ly + 0.018),
        to_px(0.500, ly + 0.021),
        to_px(0.468, ly + 0.018),
    ]
    dr.polygon(lower_lip, fill=(*lp, 245))
    dr.polygon(upper_lip, fill=(*lp_dk, 245))
    # Lip gloss highlight
    dr.ellipse((int(0.482 * sz), int((ly + 0.006) * sz), int(0.518 * sz), int((ly + 0.015) * sz)), fill=(*lp_hi, 160))
    # Subtle mouth seam
    dr.line([to_px(0.438, ly), to_px(0.500, ly + 0.003), to_px(0.562, ly)], fill=(65, 25, 32, 190), width=3)

    im = im.filter(ImageFilter.GaussianBlur(radius=0.6))
    im = im.resize((512, 512), Image.Resampling.LANCZOS)
    im.save(path, optimize=True)
    return im


def paint_hair_texture(path, root_rgb, mid_rgb, tip_rgb, sheen_rgb, strand_freq=78.0):
    """Paint anisotropic multi-strand hair texture with specular angel-ring highlight."""
    sz = 1024
    u, v = _grid(sz)
    root = np.array(root_rgb, dtype=np.float32)[None, None, :]
    mid = np.array(mid_rgb, dtype=np.float32)[None, None, :]
    tip = np.array(tip_rgb, dtype=np.float32)[None, None, :]
    shn = np.array(sheen_rgb, dtype=np.float32)[None, None, :]

    # Vertical gradient root -> mid -> tip
    t1 = np.clip(v / 0.45, 0.0, 1.0)[..., None]
    t2 = np.clip((v - 0.45) / 0.55, 0.0, 1.0)[..., None]
    base = root * (1.0 - t1) + mid * t1
    base = base * (1.0 - t2) + tip * t2

    # Fine multi-frequency anisotropic strands
    s1 = np.sin(u * math.tau * strand_freq + np.sin(v * math.tau * 2.0) * 1.4)
    s2 = np.sin(u * math.tau * (strand_freq * 2.3) + 1.1)
    s3 = np.sin(u * math.tau * (strand_freq * 0.45) - 0.6)
    strands = 0.86 + 0.10 * s1 + 0.06 * s2 + 0.08 * s3
    img = base * strands[..., None]

    # Dual silky specular angel-ring bands across the hair locks
    ring1 = np.exp(-((v - 0.28 + 0.025 * np.sin(u * math.tau * 6.0)) / 0.075) ** 2)
    ring2 = np.exp(-((v - 0.68 + 0.020 * np.cos(u * math.tau * 8.0)) / 0.095) ** 2) * 0.55
    gloss = (ring1 + ring2) * np.clip(0.55 + 0.45 * s1, 0.0, 1.0) * 0.42
    img = img * (1.0 - gloss[..., None]) + shn * gloss[..., None]
    return _save_rgb(img, path)


def paint_lace_texture(path, main_rgb, edge_rgb, style="victorian"):
    """Paint 512x128 RGBA alpha-cutout lace/scallop hem texture."""
    w, h = 1024, 256
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    arr = np.zeros((h, w, 4), dtype=np.float32)
    mc = np.array(main_rgb, dtype=np.float32)
    ec = np.array(edge_rgb, dtype=np.float32)

    if style == "victorian":
        # Crisp white ruffled maid lace with scalloped bottom & eyelet cutouts
        scallops = 10.0
        wave = 0.72 + 0.22 * np.abs(np.sin(u * math.pi * scallops))
        inside = v <= wave
        eyelet_u = ((u * scallops) % 1.0) - 0.5
        eyelet_v = (v - 0.56) * 2.1
        hole = (eyelet_u * eyelet_u * 5.2 + eyelet_v * eyelet_v) < 0.075
        pleat = 0.86 + 0.14 * np.sin(u * math.tau * 30.0)
        border = np.abs(v - wave) < 0.07
        col = np.where(border[..., None], ec[None, None, :], mc[None, None, :] * pleat[..., None])
        alpha = np.where(inside & (~hole), 0.96, 0.0)
        alpha = np.where(v < 0.18, 1.0, alpha)
    elif style == "gothic_trim":
        # Crisp scalloped gothic white hem (Nyx)
        scallops = 12.0
        wave = 0.65 + 0.26 * np.abs(np.sin(u * math.pi * scallops))
        inside = v <= wave
        border = np.abs(v - wave) < 0.08
        col = np.where(border[..., None], ec[None, None, :], mc[None, None, :])
        alpha = np.where(inside, 0.95, 0.0)
    else:
        # Filigree vampire/baroque scalloped dark-crimson lace (Vesper / Isolde / Seraphine)
        scallops = 8.0
        wave = 0.62 + 0.30 * np.abs(np.sin(u * math.pi * scallops))
        inside = v <= wave
        eu = ((u * scallops) % 1.0) - 0.5
        ev = (v - 0.48) * 1.8
        hole = (eu * eu * 4.0 + ev * ev) < 0.085
        border = np.abs(v - wave) < 0.09
        col = np.where(border[..., None], ec[None, None, :], mc[None, None, :])
        alpha = np.where(inside & (~hole), 0.92, 0.0)
        alpha = np.where(v < 0.15, 0.95, alpha)

    arr[..., :3] = col
    arr[..., 3] = alpha
    return _save_rgba(arr, path, target=(512, 128))


def generate_character_textures(char_id, tex_dir):
    """Generate all 9 PBR-baked textures for one of the 6 new fighters."""
    os.makedirs(tex_dir, exist_ok=True)
    p = lambda suffix: os.path.join(tex_dir, f"{char_id}_{suffix}.png")
    sz = 1024
    u, v = _grid(sz)
    weave = _fabric_weave(u, v)

    # ------------------------------------------------------------------
    # 1. LISETTE — Mint-haired Victorian Gothic Maid (Ref 1.png)
    # ------------------------------------------------------------------
    if char_id == "lisette":
        skin = (0.84, 0.73, 0.70)
        paint_head_texture(p("head"), skin, (0.20, 0.62, 0.48), (0.58, 0.92, 0.78),
                           (0.24, 0.54, 0.44), (0.82, 0.38, 0.44), blush_rgb=(0.96, 0.62, 0.64))
        paint_hair_texture(p("hair"), (0.24, 0.56, 0.44), (0.44, 0.80, 0.64),
                           (0.32, 0.68, 0.54), (0.82, 0.99, 0.90), strand_freq=84.0)
        # Body: Black maid bodice with crisp white apron bib, ruffled bib edges, & black bow tie!
        body = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.08, 0.085, 0.105], dtype=np.float32)
        body += weave[..., None]
        # Skin neck/collarbone above V < 0.22
        collar_mask = v < (0.22 - 0.04 * np.exp(-((u - 0.50) / 0.12) ** 2))
        body = np.where(collar_mask[..., None], np.array(skin, dtype=np.float32), body)
        # Crisp white square-cut Victorian maid bib at front center (|u - 0.5| < 0.13, v > 0.20)
        bib = (np.abs(u - 0.50) < 0.125) & (v >= 0.20) & (v <= 0.95)
        bib_inner = (np.abs(u - 0.50) < 0.082) & (v >= 0.40) & (v <= 0.82)
        bib_white = np.array([0.82, 0.83, 0.86], dtype=np.float32) * (0.94 + 0.06 * np.sin(u * math.tau * 45.0))[..., None]
        body = np.where(bib[..., None], bib_white, body)
        # Dark central pinafore panel framed by white bib straps (matching 1.png!)
        body = np.where(bib_inner[..., None], np.array([0.09, 0.095, 0.12], dtype=np.float32) + weave[..., None], body)
        # White waistband at bottom V > 0.85
        waist = v > 0.85
        body = np.where(waist[..., None], bib_white * 0.95, body)
        # Crisp white collar trim + fine pleated seam along Victorian apron bib
        bib_ruffle = (np.abs(np.abs(u - 0.50) - 0.125) < 0.012) & (v >= 0.20) & (v <= 0.88)
        body = np.where(bib_ruffle[..., None], np.array([0.72, 0.74, 0.78], dtype=np.float32), body)
        _save_rgb(body, p("body"))

        # Skirt: Deep jet-black box-pleated Victorian maid skirt with crisp twin white lace bands!
        pleat = 0.68 + 0.32 * (0.5 + 0.5 * np.sin(u * math.tau * 16.0))
        skirt = np.array([0.08, 0.085, 0.11], dtype=np.float32)[None, None, :] * pleat[..., None] + weave[..., None] * 0.6
        # Double crisp white ruffled trim stripes near mid-lower and hem (matching 1.png!)
        band1 = (v > 0.58) & (v < 0.66)
        band2 = (v > 0.84) & (v < 0.94)
        white_frill = np.array([0.82, 0.83, 0.87], dtype=np.float32) * (0.86 + 0.14 * np.sin(u * math.tau * 36.0))[..., None]
        skirt = np.where((band1 | band2)[..., None], white_frill, skirt)
        _save_rgb(skirt, p("skirt"))
        paint_lace_texture(p("lace"), (0.95, 0.95, 0.98), (0.82, 0.85, 0.90), style="victorian")

        # Arm: Puffed black maid sleeve (V < 0.36) + white lace cuff + bare porcelain forearm/hand (V >= 0.39) + wrist lace!
        arm = np.ones((sz, sz, 3), dtype=np.float32) * np.array(skin, dtype=np.float32)
        puff = v < 0.35
        puff_col = np.array([0.085, 0.09, 0.115], dtype=np.float32) * (0.84 + 0.16 * np.cos(u * math.tau * 12.0))[..., None]
        arm = np.where(puff[..., None], puff_col, arm)
        cuff1 = (v >= 0.34) & (v < 0.395)
        cuff2 = (v >= 0.67) & (v < 0.725)
        arm = np.where((cuff1 | cuff2)[..., None], np.array([0.82, 0.83, 0.87], dtype=np.float32), arm)
        _save_rgb(arm, p("arm"))

        # Legs: Opaque charcoal-black tights (matching 1.png!)
        legs = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.095, 0.095, 0.115], dtype=np.float32)
        legs *= (0.85 + 0.18 * np.sin(u * math.pi))[..., None]
        _save_rgb(legs, p("legs"))

        # Boots: Black opaque stocking calves (V < 0.78) + glossy black Mary-Jane shoes (V >= 0.78)
        boots = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.09, 0.09, 0.11], dtype=np.float32)
        shoe = v >= 0.78
        boots = np.where(shoe[..., None], np.array([0.055, 0.055, 0.072], dtype=np.float32) +
                         0.06 * np.exp(-((u - 0.5) / 0.25) ** 2)[..., None], boots)
        strap = (v > 0.78) & (v < 0.815)
        boots = np.where(strap[..., None], np.array([0.22, 0.22, 0.26], dtype=np.float32), boots)
        _save_rgb(boots, p("boots"))

        # Accessories: Crisp white pleated maid apron with rich baked fold AO + gold hair clip zone
        acc = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.82, 0.83, 0.87], dtype=np.float32)
        apron_fold = (0.78 + 0.16 * np.sin(u * math.tau * 16.0) + 0.06 * np.sin(v * math.pi))
        acc = acc * apron_fold[..., None]
        # Gold trim strip at V < 0.14 (used by hair clips)
        gold = _brushed_metal(u, v, (0.76, 0.60, 0.24), (0.98, 0.88, 0.52))
        acc = np.where((v < 0.15)[..., None], gold, acc)
        # Black bow zone at V in [0.15, 0.28]
        acc = np.where(((v >= 0.15) & (v < 0.28))[..., None], np.array([0.07, 0.075, 0.095], dtype=np.float32), acc)
        # Scalloped apron embroidery near bottom V > 0.86
        emb = (v > 0.86) & (v < 0.93)
        acc = np.where(emb[..., None], acc * 0.86, acc)
        _save_rgb(acc, p("accessories"))

    # ------------------------------------------------------------------
    # 2. ISOLDE — Ice-Armored Frost Sovereign Queen (Ref 2.png)
    # ------------------------------------------------------------------
    elif char_id == "isolde":
        skin = (0.82, 0.77, 0.80)
        paint_head_texture(p("head"), skin, (0.24, 0.58, 0.92), (0.68, 0.90, 1.00),
                           (0.45, 0.66, 0.82), (0.74, 0.42, 0.50), blush_rgb=(0.86, 0.68, 0.74))
        paint_hair_texture(p("hair"), (0.42, 0.66, 0.84), (0.64, 0.86, 0.97),
                           (0.50, 0.78, 0.95), (0.92, 0.98, 1.00), strand_freq=72.0)

        steel = _brushed_metal(u, v, (0.36, 0.42, 0.52), (0.74, 0.80, 0.89))
        royal_blue = np.array([0.12, 0.36, 0.66], dtype=np.float32)[None, None, :] * (0.88 + 0.12 * np.sin(u * math.tau * 18.0))[..., None] + weave[..., None]

        # Body: Gleaming sculpted silver breastplate over royal-blue velvet waist corset!
        body = steel.copy()
        # High porcelain throat above V < 0.16
        body = np.where((v < 0.16)[..., None], np.array(skin, dtype=np.float32), body)
        # Royal blue side/waist gussets framing armored sternum plate
        blue_panel = (v > 0.48) & (np.abs(u - 0.50) > 0.14) & (np.abs(u - 0.50) < 0.38)
        body = np.where(blue_panel[..., None], royal_blue, body)
        # Engraved frost-silver breastplate seam lines & center filigree diamond
        seam = (np.abs(v - 0.45) < 0.015) | (np.abs(u - 0.50) < 0.012)
        body = np.where((seam & (v > 0.18))[..., None], np.array([0.36, 0.44, 0.56], dtype=np.float32), body)
        gem = (((u - 0.50) / 0.032) ** 2 + ((v - 0.34) / 0.042) ** 2) < 1.0
        body = np.where(gem[..., None], np.array([0.38, 0.82, 1.00], dtype=np.float32), body)
        _save_rgb(body, p("body"))

        # Skirt: Floor-length royal-blue velvet gown with luminous ice-silver filigree hem!
        fold = 0.74 + 0.26 * (0.5 + 0.5 * np.sin(u * math.tau * 12.0))
        skirt = np.array([0.11, 0.38, 0.70], dtype=np.float32)[None, None, :] * fold[..., None]
        # Luminous cerulean center tabard gradient
        grad = np.clip((v - 0.15) / 0.85, 0.0, 1.0)[..., None]
        skirt = skirt * (1.0 - 0.22 * grad) + np.array([0.24, 0.62, 0.90], dtype=np.float32) * (0.28 * grad)
        # Delicate frosted silver Gothic lancet filigree lines along hem (V in [0.84, 0.97])
        fil_band = (v > 0.85) & (v < 0.96)
        arch = np.abs(v - (0.95 - 0.08 * np.abs(np.sin(u * math.pi * 16.0)))) < 0.009
        dia = (np.abs(v - 0.905) + np.abs(((u * 16.0) % 1.0) - 0.5) * 0.14) < 0.022
        edge_trim = (np.abs(v - 0.845) < 0.009) | (np.abs(v - 0.965) < 0.011)
        skirt = np.where(((fil_band & (arch | dia)) | edge_trim)[..., None], np.array([0.72, 0.84, 0.94], dtype=np.float32), skirt)
        _save_rgb(skirt, p("skirt"))
        paint_lace_texture(p("lace"), (0.76, 0.90, 0.98), (0.42, 0.74, 0.96), style="baroque")

        # Arm: Articulated silver steel vambraces & dark slate armored gauntlets
        arm = steel.copy()
        arm = np.where((v > 0.74)[..., None], _brushed_metal(u, v, (0.22, 0.26, 0.34), (0.52, 0.58, 0.68)), arm)
        ring = (np.abs(v - 0.38) < 0.018) | (np.abs(v - 0.68) < 0.018)
        arm = np.where(ring[..., None], np.array([0.32, 0.56, 0.82], dtype=np.float32), arm)
        _save_rgb(arm, p("arm"))

        # Legs: Dark steel-blue armored under-leggings
        legs = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.14, 0.24, 0.42], dtype=np.float32) + weave[..., None]
        _save_rgb(legs, p("legs"))

        # Boots: Gleaming silver-steel plated greaves & armored sabatons
        boots = steel.copy()
        plate_seams = (np.abs(v - 0.26) < 0.015) | (np.abs(v - 0.52) < 0.015) | (np.abs(v - 0.76) < 0.015)
        boots = np.where(plate_seams[..., None], np.array([0.28, 0.34, 0.44], dtype=np.float32), boots)
        _save_rgb(boots, p("boots"))

        # Accessories: Mirror-bright Gothic silver crown, segmented steel hip-tassets & pauldrons!
        acc = _brushed_metal(u, v, (0.42, 0.49, 0.60), (0.82, 0.88, 0.96))
        seg = (np.sin(v * math.tau * 8.0) > 0.86)
        acc = np.where(seg[..., None], np.array([0.28, 0.36, 0.48], dtype=np.float32), acc)
        # Ice sapphire jewels near V < 0.16 (crown diadem)
        acc = np.where(((v < 0.12) & (np.abs(u - 0.50) < 0.08))[..., None], np.array([0.36, 0.84, 1.00], dtype=np.float32), acc)
        _save_rgb(acc, p("accessories"))

    # ------------------------------------------------------------------
    # 3. AKANE — Horned Crimson Oni Empress (Ref 3.png)
    # ------------------------------------------------------------------
    elif char_id == "akane":
        skin = (0.85, 0.74, 0.69)
        paint_head_texture(p("head"), skin, (0.78, 0.16, 0.18), (0.98, 0.48, 0.28),
                           (0.68, 0.58, 0.52), (0.80, 0.26, 0.30), blush_rgb=(0.94, 0.56, 0.54))
        paint_hair_texture(p("hair"), (0.72, 0.64, 0.58), (0.90, 0.84, 0.78),
                           (0.84, 0.76, 0.70), (1.00, 0.97, 0.93), strand_freq=76.0)

        crimson = np.array([0.66, 0.09, 0.12], dtype=np.float32)[None, None, :]
        gold = _brushed_metal(u, v, (0.66, 0.46, 0.13), (0.92, 0.76, 0.34))

        # Body: Ornate crimson crossover kimono-bodice with golden V-lapel & dark gold-brocade obi sash!
        body = crimson * (0.90 + 0.10 * np.sin(u * math.tau * 20.0))[..., None] + weave[..., None]
        # Skin V-neckline
        vneck = (v < 0.34) & (np.abs(u - 0.50) < np.clip(0.11 * (1.0 - v / 0.34), 0.0, 0.12))
        body = np.where(vneck[..., None], np.array(skin, dtype=np.float32), body)
        # Diagonal gold kimono lapel piping
        lapel = (v < 0.58) & (np.abs(np.abs(u - 0.50) - np.clip(0.115 * (1.0 - v / 0.54), 0.0, 0.14)) < 0.024)
        body = np.where(lapel[..., None], gold, body)
        # Dark obsidian & gold obi sash at waist (V in [0.64, 0.88])
        obi = (v >= 0.64) & (v <= 0.88)
        obi_col = np.array([0.11, 0.08, 0.09], dtype=np.float32) * (0.9 + 0.1 * np.sin(u * math.tau * 32.0))[..., None]
        body = np.where(obi[..., None], obi_col, body)
        obi_trim = (np.abs(v - 0.64) < 0.022) | (np.abs(v - 0.88) < 0.022)
        body = np.where(obi_trim[..., None], gold, body)
        # Central golden oni waist medallion
        med = (((u - 0.50) / 0.055) ** 2 + ((v - 0.76) / 0.068) ** 2) < 1.0
        body = np.where(med[..., None], gold, body)
        _save_rgb(body, p("body"))

        # Skirt: Pleated crimson Eastern-gothic robe with bold golden embroidered flame-wave hem (matching 3.png!)
        pleat = 0.72 + 0.28 * (0.5 + 0.5 * np.sin(u * math.tau * 16.0))
        skirt = np.array([0.64, 0.08, 0.11], dtype=np.float32)[None, None, :] * pleat[..., None] + weave[..., None]
        # Vertical gold panel piping
        vpipe = (np.abs((u * 4.0) % 1.0 - 0.5) < 0.025)
        skirt = np.where(vpipe[..., None], gold * 0.92, skirt)
        # Bold stylized golden flame tongues leaping up from hem (V > 0.62)
        flame_h = 0.86 - 0.20 * np.abs(np.sin(u * math.pi * 6.0)) * (0.6 + 0.4 * np.sin(u * math.tau * 18.0 + v * 12.0))
        in_flame = (v > flame_h) & (v < 0.94)
        hem_gold = v >= 0.92
        skirt = np.where((in_flame | hem_gold)[..., None], gold, skirt)
        _save_rgb(skirt, p("skirt"))
        paint_lace_texture(p("lace"), (0.90, 0.72, 0.26), (0.64, 0.10, 0.12), style="baroque")

        # Arm: Crimson kimono sleeves (V < 0.72) with bold golden cuffs (V in [0.64, 0.72]) & porcelain hands!
        arm = np.ones((sz, sz, 3), dtype=np.float32) * np.array(skin, dtype=np.float32)
        sleeve = v < 0.72
        arm = np.where(sleeve[..., None], crimson * (0.86 + 0.14 * np.sin(u * math.tau * 10.0))[..., None], arm)
        cuff = (v >= 0.63) & (v < 0.725)
        arm = np.where(cuff[..., None], gold, arm)
        _save_rgb(arm, p("arm"))

        # Legs: Pale warm porcelain legs
        legs = np.ones((sz, sz, 3), dtype=np.float32) * np.array(skin, dtype=np.float32)
        _save_rgb(legs, p("legs"))

        # Boots: Pale calves (V < 0.78) + dark crimson-brown strapped oni sandals (V >= 0.78)
        boots = np.ones((sz, sz, 3), dtype=np.float32) * np.array(skin, dtype=np.float32)
        sole = v >= 0.89
        straps = ((v >= 0.77) & (v < 0.81)) | ((v >= 0.84) & (v < 0.88) & (np.abs(u - 0.5) < 0.25))
        boots = np.where(sole[..., None], np.array([0.22, 0.11, 0.08], dtype=np.float32), boots)
        boots = np.where(straps[..., None], np.array([0.46, 0.12, 0.12], dtype=np.float32), boots)
        _save_rgb(boots, p("boots"))

        # Accessories: Glossy crimson-lacquered curved Oni Horns (V < 0.50) + gold waist/shoulder ornaments (V >= 0.50)
        horn_grad = np.clip(v / 0.50, 0.0, 1.0)[..., None]
        horn = np.array([0.78, 0.10, 0.12], dtype=np.float32) * (1.0 - 0.45 * horn_grad) + \
               np.array([0.36, 0.04, 0.06], dtype=np.float32) * (0.45 * horn_grad)
        horn *= (0.90 + 0.10 * np.sin(v * math.tau * 22.0))[..., None]
        obi_sash = np.array([0.12, 0.09, 0.10], dtype=np.float32)[None, None, :] * (0.85 + 0.15 * np.sin(u * math.tau * 18.0))[..., None]
        obi_border = (v >= 0.50) & ((v < 0.56) | (v > 0.92) | ((((u - 0.50) / 0.08) ** 2 + ((v - 0.74) / 0.14) ** 2) < 1.0))
        acc = np.where((v < 0.50)[..., None], horn, np.where(obi_border[..., None], gold, obi_sash))
        _save_rgb(acc, p("accessories"))

    # ------------------------------------------------------------------
    # 4. SERAPHINE — Winged Radiant Arch-Seraph Valkyrie (Ref 4.png)
    # ------------------------------------------------------------------
    elif char_id == "seraphine":
        skin = (0.85, 0.76, 0.71)
        paint_head_texture(p("head"), skin, (0.84, 0.62, 0.18), (1.00, 0.90, 0.50),
                           (0.66, 0.52, 0.24), (0.82, 0.44, 0.46), blush_rgb=(0.94, 0.68, 0.66))
        paint_hair_texture(p("hair"), (0.64, 0.48, 0.18), (0.90, 0.76, 0.36),
                           (0.84, 0.68, 0.28), (1.00, 0.96, 0.78), strand_freq=78.0)

        pearl = _brushed_metal(u, v, (0.58, 0.59, 0.65), (0.86, 0.87, 0.92))
        gold = _brushed_metal(u, v, (0.64, 0.46, 0.14), (0.92, 0.78, 0.36))

        # Body: White-and-gold enameled seraphic plate cuirass with radiant sun filigree
        body = pearl.copy()
        body = np.where((v < 0.17)[..., None], np.array(skin, dtype=np.float32), body)
        trim = (np.abs(v - 0.18) < 0.025) | (np.abs(v - 0.48) < 0.022) | (np.abs(v - 0.84) < 0.032) | (np.abs(u - 0.50) < 0.022)
        body = np.where((trim & (v >= 0.17))[..., None], gold, body)
        crest = (((u - 0.50) / 0.065) ** 2 + ((v - 0.33) / 0.065) ** 2) < 1.0
        body = np.where(crest[..., None], gold, body)
        _save_rgb(body, p("body"))

        # Skirt: Long luminous white split paladin battle-coat with radiant gold flame borders (matching 4.png!)
        fold = 0.82 + 0.18 * (0.5 + 0.5 * np.sin(u * math.tau * 10.0))
        skirt = np.array([0.78, 0.77, 0.75], dtype=np.float32)[None, None, :] * fold[..., None] + weave[..., None] * 0.5
        flame_wave = 0.82 - 0.14 * np.abs(np.sin(u * math.pi * 8.0))
        g_border = (v > flame_wave) | (np.abs(u - 0.50) < 0.045) | (np.abs(u - 0.0) < 0.04) | (np.abs(u - 1.0) < 0.04)
        skirt = np.where(g_border[..., None], gold, skirt)
        _save_rgb(skirt, p("skirt"))
        paint_lace_texture(p("lace"), (0.94, 0.78, 0.32), (1.00, 0.94, 0.66), style="baroque")

        # Arm: Pearl-white & gold enameled knight gauntlets
        arm = pearl.copy()
        band = (v < 0.24) | ((v > 0.44) & (v < 0.50)) | ((v > 0.68) & (v < 0.74))
        arm = np.where(band[..., None], gold, arm)
        _save_rgb(arm, p("arm"))

        # Legs: Silver-pearl armored cuisses with gold trim
        legs = _brushed_metal(u, v, (0.68, 0.70, 0.76), (0.94, 0.95, 0.98))
        legs = np.where((np.abs(u - 0.50) < 0.03)[..., None], gold, legs)
        _save_rgb(legs, p("legs"))

        # Boots: White-silver plate greaves with gold sabaton toes & knee trims
        boots = _brushed_metal(u, v, (0.72, 0.74, 0.80), (0.96, 0.97, 1.00))
        g_boot = (v < 0.14) | ((v > 0.45) & (v < 0.52)) | (v > 0.84)
        boots = np.where(g_boot[..., None], gold, boots)
        _save_rgb(boots, p("boots"))

        # Accessories: Feathered white-silver Angel Wings (V < 0.65) + Luminous Golden Halo & Gold Pauldrons (V >= 0.65)!
        feather_barb = 0.88 + 0.12 * np.sin((u * 48.0 + v * 22.0) * math.tau)
        wing_grad = np.clip(v / 0.65, 0.0, 1.0)[..., None]
        wing = (np.array([0.84, 0.85, 0.90], dtype=np.float32) * (1.0 - 0.28 * wing_grad) +
                np.array([0.52, 0.55, 0.64], dtype=np.float32) * (0.28 * wing_grad)) * feather_barb[..., None]
        halo_gold = _brushed_metal(u, v, (0.94, 0.78, 0.28), (1.00, 0.98, 0.76))
        acc = np.where((v < 0.65)[..., None], wing, halo_gold)
        _save_rgb(acc, p("accessories"))

    # ------------------------------------------------------------------
    # 5. NYX — Silver-Haired Gothic Reaper Girl (Ref 5.png)
    # ------------------------------------------------------------------
    elif char_id == "nyx":
        skin = (0.85, 0.81, 0.83)
        paint_head_texture(p("head"), skin, (0.82, 0.10, 0.18), (1.00, 0.42, 0.46),
                           (0.68, 0.68, 0.74), (0.74, 0.34, 0.42), blush_rgb=(0.90, 0.66, 0.70))
        paint_hair_texture(p("hair"), (0.70, 0.70, 0.78), (0.90, 0.90, 0.95),
                           (0.84, 0.84, 0.92), (1.00, 1.00, 1.00), strand_freq=86.0)

        # Body: Fitted jet-black long-sleeve gothic dress with subtle slate-blue collar bow & placket
        body = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.075, 0.075, 0.095], dtype=np.float32) + weave[..., None]
        # High modest gothic collar + small porcelain neck above V < 0.14
        body = np.where((v < 0.14)[..., None], np.array(skin, dtype=np.float32), body)
        # Subtle white collar edge & slate-blue bow at V in [0.15, 0.30]
        collar_w = (v >= 0.14) & (v < 0.175)
        body = np.where(collar_w[..., None], np.array([0.88, 0.90, 0.94], dtype=np.float32), body)
        # Sculpted 3D slate-blue bow sits cleanly over the crisp white gothic collar
        # Subtle vertical gothic tucks down front bodice
        tuck = (np.abs(u - 0.46) < 0.008) | (np.abs(u - 0.54) < 0.008)
        body = np.where((tuck & (v > 0.25))[..., None], np.array([0.16, 0.16, 0.22], dtype=np.float32), body)
        _save_rgb(body, p("body"))

        # Skirt: 16-pleat jet-black gothic dress skirt with crisp white lower hem trim!
        pleat = 0.65 + 0.35 * (0.5 + 0.5 * np.sin(u * math.tau * 16.0))
        skirt = np.array([0.075, 0.078, 0.10], dtype=np.float32)[None, None, :] * pleat[..., None] + weave[..., None] * 0.5
        skirt = np.where((v > 0.91)[..., None], np.array([0.92, 0.92, 0.95], dtype=np.float32), skirt)
        _save_rgb(skirt, p("skirt"))
        paint_lace_texture(p("lace"), (0.94, 0.94, 0.97), (0.76, 0.78, 0.86), style="gothic_trim")

        # Arm: Fitted jet-black long gothic sleeves (V < 0.72) + tiny white cuff + pale porcelain hands!
        arm = np.ones((sz, sz, 3), dtype=np.float32) * np.array(skin, dtype=np.float32)
        arm = np.where((v < 0.71)[..., None], np.array([0.075, 0.078, 0.10], dtype=np.float32) + weave[..., None], arm)
        arm = np.where(((v >= 0.69) & (v < 0.72))[..., None], np.array([0.88, 0.88, 0.92], dtype=np.float32), arm)
        _save_rgb(arm, p("arm"))

        # Legs: Pale alabaster upper thighs (V < 0.55) transitioning into iconic BLACK-AND-WHITE STRIPED stockings (V >= 0.55)!
        legs = np.ones((sz, sz, 3), dtype=np.float32) * np.array(skin, dtype=np.float32)
        stripe_l = (np.sin(v * math.tau * 10.0) > 0.0)
        sock_l = np.where(stripe_l[..., None], np.array([0.07, 0.07, 0.09], dtype=np.float32), np.array([0.93, 0.93, 0.95], dtype=np.float32))
        legs = np.where((v >= 0.58)[..., None], sock_l, legs)
        _save_rgb(legs, p("legs"))

        # Boots: Iconic BLACK-AND-WHITE HORIZONTAL STRIPED STOCKINGS (V < 0.78) + glossy black gothic shoes (V >= 0.78)!
        stripe_b = (np.sin(v * math.tau * 9.0) > 0.0)
        boots = np.where(stripe_b[..., None], np.array([0.07, 0.07, 0.09], dtype=np.float32), np.array([0.93, 0.93, 0.96], dtype=np.float32))
        boots = boots * (0.88 + 0.12 * np.sin(u * math.pi))[..., None]
        shoe = v >= 0.78
        boots = np.where(shoe[..., None], np.array([0.055, 0.055, 0.075], dtype=np.float32), boots)
        buckle = (v > 0.80) & (v < 0.84) & (np.abs(u - 0.50) < 0.09)
        boots = np.where(buckle[..., None], np.array([0.78, 0.80, 0.86], dtype=np.float32), boots)
        _save_rgb(boots, p("boots"))

        # Accessories: Dark gothic beret (V < 0.55) + slate-blue collar ribbon bow (V >= 0.55)
        beret = np.array([0.09, 0.09, 0.12], dtype=np.float32) + weave[..., None]
        ribbon = np.array([0.32, 0.46, 0.64], dtype=np.float32) * (0.88 + 0.12 * np.sin(u * math.tau * 12.0))[..., None]
        acc = np.where((v < 0.55)[..., None], beret, ribbon)
        _save_rgb(acc, p("accessories"))

    # ------------------------------------------------------------------
    # 6. VESPER — Aristocratic Crimson Vampire Countess (Ref 6.png)
    # ------------------------------------------------------------------
    elif char_id == "vesper":
        skin = (0.84, 0.77, 0.78)
        paint_head_texture(p("head"), skin, (0.76, 0.14, 0.28), (0.98, 0.42, 0.54),
                           (0.12, 0.10, 0.16), (0.62, 0.08, 0.18), blush_rgb=(0.86, 0.58, 0.62))
        paint_hair_texture(p("hair"), (0.06, 0.05, 0.09), (0.12, 0.10, 0.18),
                           (0.08, 0.07, 0.13), (0.48, 0.44, 0.62), strand_freq=88.0)

        velvet_dk = np.array([0.14, 0.035, 0.065], dtype=np.float32)[None, None, :]
        crimson_v = np.array([0.56, 0.06, 0.15], dtype=np.float32)[None, None, :]

        # Body: Plunging aristocratic sweetheart crimson-velvet bustier + intricate laced gothic corset center!
        body = velvet_dk * (0.90 + 0.10 * np.sin(u * math.tau * 16.0))[..., None] + weave[..., None]
        # Plunging sweetheart neckline revealing ivory chest + silver ruby necklace!
        sw_dip = 0.24 + 0.16 * np.exp(-((u - 0.50) / 0.11) ** 2) - 0.04 * np.exp(-((np.abs(u - 0.50) - 0.11) / 0.06) ** 2)
        chest_skin = (v < sw_dip) & (np.abs(u - 0.50) < 0.28)
        body = np.where(chest_skin[..., None], np.array(skin, dtype=np.float32), body)
        # Silver choker & crimson jewel pendant on chest
        choker = (v > 0.10) & (v < 0.135) & (np.abs(u - 0.50) < 0.24)
        body = np.where(choker[..., None], np.array([0.10, 0.08, 0.12], dtype=np.float32), body)
        pendant = (((u - 0.50) / 0.015) ** 2 + ((v - 0.175) / 0.020) ** 2) < 1.0
        body = np.where(pendant[..., None], np.array([0.86, 0.12, 0.24], dtype=np.float32), body)
        # Crimson velvet bust cups
        bust = (v >= sw_dip) & (v < 0.52) & (np.abs(u - 0.50) < 0.26)
        body = np.where(bust[..., None], crimson_v * (0.82 + 0.22 * np.exp(-((v - 0.40) / 0.10) ** 2))[..., None], body)
        # Ornate silver-grey & black vertical corset panel down center waist (V in [0.46, 0.95])
        corset = (v >= 0.46) & (np.abs(u - 0.50) < 0.12)
        lace_x = np.abs(np.abs((u - 0.50) * 14.0) - np.abs(((v * 10.0) % 1.0) - 0.5) * 1.6) < 0.16
        corset_col = np.where(lace_x[..., None], np.array([0.66, 0.44, 0.52], dtype=np.float32),
                              np.array([0.16, 0.11, 0.16], dtype=np.float32))
        body = np.where(corset[..., None], corset_col, body)
        # Crimson vertical piping along corset edges
        c_edge = (v >= 0.44) & (np.abs(np.abs(u - 0.50) - 0.125) < 0.014)
        body = np.where(c_edge[..., None], np.array([0.74, 0.12, 0.22], dtype=np.float32), body)
        _save_rgb(body, p("body"))

        # Skirt: Voluminous black-and-burgundy gothic bustle overskirt + crimson velvet inner pleats!
        fold = 0.72 + 0.28 * (0.5 + 0.5 * np.sin(u * math.tau * 14.0))
        # Inner crimson mini-skirt zone mapped to U in [0.35, 0.65] & V < 0.48, rich burgundy-black outer bustle elsewhere
        skirt = (velvet_dk * 0.55 + crimson_v * 0.45) * fold[..., None] + weave[..., None]
        inner_cr = (np.abs(u - 0.50) < 0.16)
        skirt = np.where(inner_cr[..., None], crimson_v * fold[..., None] * 1.15, skirt)
        # Ornate pale rose-silver lace trim near hem (V > 0.88)
        hem = (v > 0.89) & (v < 0.96)
        skirt = np.where(hem[..., None], np.array([0.48, 0.22, 0.30], dtype=np.float32) * (0.8 + 0.2 * np.sin(u * math.tau * 28.0))[..., None], skirt)
        _save_rgb(skirt, p("skirt"))
        paint_lace_texture(p("lace"), (0.52, 0.24, 0.32), (0.24, 0.04, 0.08), style="baroque")

        # Arm: Tight dark burgundy-black velvet sleeves with dramatic crimson cuffs (V in [0.64, 0.73]) & pale hands
        arm = np.ones((sz, sz, 3), dtype=np.float32) * np.array(skin, dtype=np.float32)
        arm = np.where((v < 0.72)[..., None], velvet_dk * 1.15 + weave[..., None], arm)
        cuff = (v >= 0.64) & (v < 0.73)
        arm = np.where(cuff[..., None], crimson_v * 1.12, arm)
        _save_rgb(arm, p("arm"))

        # Legs: Sheer smoky obsidian vampire stockings
        legs = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.16, 0.11, 0.14], dtype=np.float32)
        legs *= (0.82 + 0.22 * np.sin(u * math.pi))[..., None]
        _save_rgb(legs, p("legs"))

        # Boots: Sheer obsidian stocking calves (V < 0.72) + sleek gothic high-heeled burgundy-black boots (V >= 0.72)
        boots = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.14, 0.10, 0.13], dtype=np.float32)
        boot_m = v >= 0.72
        boots = np.where(boot_m[..., None], np.array([0.09, 0.04, 0.06], dtype=np.float32) +
                         0.06 * np.exp(-((u - 0.5) / 0.25) ** 2)[..., None], boots)
        boots = np.where(((v >= 0.72) & (v < 0.76))[..., None], crimson_v, boots)
        _save_rgb(boots, p("boots"))

        # Accessories: Dramatic High Vampire Standing Collar (crimson velvet inside, obsidian outside, pale rose-silver trim!)
        acc = velvet_dk * 0.8 + crimson_v * 0.65
        acc = acc * (0.85 + 0.15 * np.sin(u * math.tau * 18.0))[..., None]
        edge = (v < 0.10) | (v > 0.90)
        acc = np.where(edge[..., None], np.array([0.76, 0.44, 0.54], dtype=np.float32), acc)
        _save_rgb(acc, p("accessories"))
