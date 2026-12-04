"""Supersampled 3D Anime Character Texture Synthesis for all 7 Queen's Battleground Fighters.

Art direction: Project Diva F, Phantasy Star Online 2, Idolmaster (Xbox 360),
Koikatsu, Persona 3 / Persona 4 (clean luminous anime skin, large jewel eyes with
triple catchlights, zero-moire silky angel-ring hair, vibrant stylized East-Asian
costumes with crisp baked anime AO):
  0. mireille  - Midnight-violet high ponytail, obsidian & carmine gothic sweetheart corset
  1. lisette   - Pastel mint twin drills, black & white Victorian maid dress & lace apron
  2. isolde    - Glacial azure flowing hair, silver knight cuirass & royal-blue frost gown
  3. akane     - Warm platinum-cream hair, crimson & gold flame kimono robe & structured obi
  4. seraphine - Sunlit golden paladin bob, pearl-white & gold armor & silky feathered wings
  5. nyx       - Silky silver-white doll hair, gothic lolita dress & striped stockings
  6. vesper    - Glossy obsidian bob, high crimson vampire collar, sweetheart corset & bustle gown
"""
import math
import sys
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _grid(sz=1024):
    u = np.linspace(0.0, 1.0, sz, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, sz, dtype=np.float32)[:, None]
    return u, v


def _save_rgb(arr, path, out_size=512):
    arr8 = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr8, mode="RGB")
    if im.size != (out_size, out_size):
        im = im.resize((out_size, out_size), Image.Resampling.LANCZOS)
    im.save(path, optimize=True)
    return im


def _save_rgba(arr, path, out_w=512, out_h=128):
    arr8 = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr8, mode="RGBA")
    if im.size != (out_w, out_h):
        im = im.resize((out_w, out_h), Image.Resampling.LANCZOS)
    im.save(path, optimize=True)
    return im


def _mix(a, b, w):
    return a * (1.0 - w[..., None]) + b * w[..., None]


def paint_anime_head_texture(
    path,
    skin_rgb,
    skin_shadow_rgb,
    blush_rgb,
    iris_rgb,
    iris_hi_rgb,
    iris_deep_rgb,
    brow_rgb,
    lash_rgb,
    lip_rgb,
    eye_style="bright",
):
    """Paint 1024x1024 -> 512x512 Project Diva F / Koikatsu / PSO2 Anime Face & Eye Atlas.

    UV Layout matching tools/anime_sculpt.py::build_anime_head:
      - v in [0.00, 0.78]: Clean luminous anime head/face/neck skin with warm subsurface ramp,
        adorable rosy cheek blush + subtle highlight dots, dainty anime nose underside tint,
        delicate futae (double-eyelid) crease, and soft glossy anime lip contour.
      - v in [0.79, 1.00], u in [0.00, 0.45]: Dedicated ULTRA-CRISP Jewel Anime Eye Canvas
        (bright sclera, lavender upper shadow, dark limbal ring, layered jewel iris gradient
        with radial filaments, luminous lower crescent glow, dark pupil, triple catchlights!).
      - v in [0.79, 1.00], u in [0.46, 0.59]: 3D Sculpted Eyelash Ribbon Texture.
      - v in [0.79, 1.00], u in [0.60, 0.73]: 3D Sculpted Anime Eyebrow Ribbon Texture.
      - v in [0.79, 1.00], u in [0.74, 1.00]: 3D Recessed Mouth Interior (pearlescent upper
        teeth + rose-coral palate + soft tongue gradient).
    """
    sz = 1024
    u, v = _grid(sz)
    skin = np.array(skin_rgb, dtype=np.float32)
    shd = np.array(skin_shadow_rgb, dtype=np.float32)
    blush = np.array(blush_rgb, dtype=np.float32)

    img = np.ones((sz, sz, 3), dtype=np.float32) * skin[None, None, :]

    # 1. Warm translucent anime skin illumination (bright clean center face, warm peach outer falloff!)
    face_dist2 = ((u - 0.50) / 0.34) ** 2 + ((v - 0.37) / 0.28) ** 2
    warm_falloff = (1.0 - np.exp(-face_dist2 * 0.80)) * 0.22
    img = _mix(img, shd[None, None, :], np.clip(warm_falloff, 0.0, 0.26))

    # 2. Gentle warm scalp/hairline shadow at very top of forehead (v < 0.14)
    hair_sh = np.clip((0.15 - v) / 0.15, 0.0, 1.0) * 0.18
    img = _mix(img, shd[None, None, :], hair_sh)

    # 3. Clean warm peach-coral neck shadow right below jaw (v in 0.58..0.75)
    # Classic anime V-shaped under-chin shadow — warm peach-rose, NEVER muddy grey!
    neck_band = np.exp(-(((v - 0.655) / 0.055) ** 2)) * np.exp(-(((u - 0.50) / 0.22) ** 2)) * 0.42
    img = _mix(img, shd[None, None, :], neck_band)

    # 4. Adorable anime cheek blush clouds (below outer/lower eye corners: u ~ 0.365 & 0.635, v ~ 0.46)
    for cx in (0.372, 0.628):
        bd = ((u - cx) / 0.068) ** 2 + ((v - 0.462) / 0.036) ** 2
        bw = np.exp(-bd * 1.35) * 0.56
        img = _mix(img, blush[None, None, :], bw)
        # Soft luminous anime cheek specular highlight right on upper cheekbone!
        hi_d = ((u - (cx + (0.012 if cx > 0.5 else -0.012))) / 0.022) ** 2 + ((v - 0.448) / 0.014) ** 2
        hi_w = np.exp(-hi_d * 2.2) * 0.18
        img = np.clip(img + hi_w[..., None] * np.array([1.0, 0.97, 0.95], dtype=np.float32), 0.0, 1.0)

    # 5. Subtle warm eyelid crease & delicate anime nose underside tint (NO realistic grey nose!)
    # Nose tip sits near y=1.506 -> v ~ 0.423; mouth sits near y=1.477 -> v ~ 0.488
    nose_under = np.exp(-(((u - 0.50) / 0.013) ** 2 + ((v - 0.438) / 0.009) ** 2)) * 0.42
    img = _mix(img, shd[None, None, :], nose_under)
    # Tiny soft anime nose-tip glossy highlight dot
    nose_hi = np.exp(-(((u - 0.50) / 0.008) ** 2 + ((v - 0.422) / 0.010) ** 2)) * 0.16
    img = np.clip(img + nose_hi[..., None], 0.0, 1.0)

    # 6. Soft rosy lip tint halo on face skin surrounding the 3D articulated mouth!
    lip_c = np.array(lip_rgb, dtype=np.float32)
    lip_soft = np.exp(-(((u - 0.50) / 0.036) ** 2 + ((v - 0.492) / 0.014) ** 2)) * 0.42
    img = _mix(img, lip_c[None, None, :], lip_soft)
    # Delicate glossy lower-lip highlight
    lip_gloss = np.exp(-(((u - 0.50) / 0.018) ** 2 + ((v - 0.502) / 0.006) ** 2)) * 0.22
    img = np.clip(img + lip_gloss[..., None], 0.0, 1.0)

    # 7. Subtle warm eye-socket / upper-lid glow behind the 3D eye cornea & lid
    for cx in (0.405, 0.595):
        ed = ((u - cx) / 0.072) ** 2 + ((v - 0.345) / 0.048) ** 2
        ew = np.exp(-ed * 1.5) * 0.16
        img = _mix(img, shd[None, None, :], ew)

    # =========================================================================
    # BOTTOM ATLAS STRIP (v in [0.785, 1.00]): Crisp Dedicated Eye, Lash, Brow, Mouth
    # =========================================================================
    # Convert to PIL RGBA for ultra-crisp vector anime iris/catchlight/eyelash painting!
    im = Image.fromarray(np.clip(img * 255.0, 0, 255).astype(np.uint8), mode="RGB")
    dr = ImageDraw.Draw(im, "RGBA")

    def px(uu, vv):
        return (int(round(uu * sz)), int(round(vv * sz)))

    # Delicate anime double-eyelid crease (futae) arc above each eye on skin region
    shd_col = tuple(int(c * 210) for c in skin_shadow_rgb)
    for sgn in (-1, 1):
        cx_u = 0.50 + sgn * 0.095
        cy_v = 0.286
        pts = []
        for i in range(11):
            t = i / 10.0
            pts.append(px(cx_u + sgn * (-0.046 + t * 0.098), cy_v - 0.012 * math.sin(t * math.pi)))
        dr.line(pts, fill=(*shd_col, 155), width=3)

    # Tiny delicate anime cheek blush accent strokes (Project Diva / Koikatsu charm!)
    bl_str = tuple(int(c * 245) for c in blush_rgb)
    for sgn in (-1, 1):
        bx = 0.50 + sgn * 0.128
        for k in (-1, 0, 1):
            x0, y0 = px(bx + k * 0.011, 0.456)
            x1, y1 = px(bx + k * 0.011 - 0.005, 0.470)
            dr.line([(x0, y0), (x1, y1)], fill=(*bl_str, 75), width=2)

    # --- A. ULTRA-HIGH-RES JEWEL ANIME EYE CANVAS (u: 0.00..0.455, v: 0.785..1.00) ---
    ey_x0, ey_y0 = int(0.00 * sz), int(0.785 * sz)
    ey_x1, ey_y1 = int(0.455 * sz), sz
    # Clean luminous porcelain-white sclera background
    dr.rectangle((ey_x0, ey_y0, ey_x1, ey_y1), fill=(228, 227, 236, 255))

    # Smooth anime upper-sclera cool-lavender lash cast shadow gradient
    scl_h = int(0.068 * sz)
    for dy in range(scl_h):
        t = dy / float(max(1, scl_h))
        alpha = int(135 * ((1.0 - t) ** 1.55))
        dr.line([(ey_x0, ey_y0 + dy), (ey_x1, ey_y0 + dy)], fill=(142, 146, 188, alpha), width=1)

    # Large luminous elliptical anime iris centered in the eye canvas
    icx = int(0.228 * sz)
    icy = int(0.892 * sz)
    rx = int((0.138 if eye_style != "sharp" else 0.128) * sz)
    ry = int((0.098 if eye_style == "bright" else 0.094) * sz)

    ir_mid = tuple(int(c * 255) for c in iris_rgb)
    ir_hi = tuple(int(c * 255) for c in iris_hi_rgb)
    ir_dp = tuple(int(c * 255) for c in iris_deep_rgb)
    ir_rim = tuple(max(8, int(c * 88)) for c in iris_deep_rgb)

    # 1. Crisp dark outer limbal ring
    dr.ellipse((icx - rx, icy - ry, icx + rx, icy + ry), fill=(*ir_rim, 255))
    # 2. Rich main jewel iris body
    dr.ellipse((icx - rx + 9, icy - ry + 7, icx + rx - 9, icy + ry - 7), fill=(*ir_mid, 255))
    # 3. Deep saturated upper-half iris shade (iconic anime depth!)
    dr.chord((icx - rx + 8, icy - ry + 6, icx + rx - 8, icy + ry - 6), start=185, end=355, fill=(*ir_dp, 215))
    # 4. Luminous lower crescent jewel reflection glow! (Project Diva / Koikatsu signature!)
    cr_rx = int(rx * 0.78)
    cr_ry = int(ry * 0.56)
    dr.ellipse((icx - cr_rx, icy + int(ry * 0.02), icx + cr_rx, icy + int(ry * 0.88)), fill=(*ir_hi, 235))
    # Extra inner jewel bright core arc at bottom of iris
    dr.ellipse((icx - int(rx * 0.52), icy + int(ry * 0.28), icx + int(rx * 0.52), icy + int(ry * 0.78)), fill=(255, 255, 255, 130))

    # 5. Delicate radial anime crystalline iris filaments around pupil
    for k in range(28):
        ang = (k / 28.0) * math.tau
        r_in = 0.36
        r_out = 0.84 if (k % 2 == 0) else 0.72
        x_a = icx + int(math.cos(ang) * rx * r_in)
        y_a = icy + int(math.sin(ang) * ry * r_in)
        x_b = icx + int(math.cos(ang) * rx * r_out)
        y_b = icy + int(math.sin(ang) * ry * r_out)
        col = (*ir_hi, 110) if math.sin(ang) > 0.0 else (*ir_rim, 95)
        dr.line([(x_a, y_a), (x_b, y_b)], fill=col, width=3)

    # 6. Crisp dark elliptical anime pupil (deep lustrous dark jewel tone)
    prx = int(rx * 0.38)
    pry = int(ry * 0.42)
    dr.ellipse((icx - prx - 4, icy - pry - 4, icx + prx + 4, icy + pry + 4), fill=(*ir_dp, 210))
    dr.ellipse((icx - prx, icy - pry, icx + prx, icy + pry), fill=(18, 12, 26, 255))

    # 7. Crisp upper-iris shadow cast by upper eyelash
    dr.chord((icx - rx + 6, icy - ry + 4, icx + rx - 6, icy + int(ry * 0.28)), start=185, end=355, fill=(18, 14, 34, 125))

    # 8. TRIPLE CRISP ANIME SPECULAR CATCHLIGHTS!
    # Primary large glossy oval highlight (upper-left)
    hl1_x = icx - int(rx * 0.42)
    hl1_y = icy - int(ry * 0.34)
    dr.ellipse((hl1_x - 24, hl1_y - 18, hl1_x + 24, hl1_y + 18), fill=(255, 255, 255, 252))
    # Secondary bright sparkling catchlight (lower-right)
    hl2_x = icx + int(rx * 0.42)
    hl2_y = icy + int(ry * 0.34)
    dr.ellipse((hl2_x - 12, hl2_y - 10, hl2_x + 12, hl2_y + 10), fill=(250, 253, 255, 240))
    # Tertiary micro-sparkle (upper-right)
    hl3_x = icx + int(rx * 0.36)
    hl3_y = icy - int(ry * 0.36)
    dr.ellipse((hl3_x - 8, hl3_y - 7, hl3_x + 8, hl3_y + 7), fill=(255, 255, 255, 200))

    # --- B. 3D SCULPTED EYELASH STRIP (u: 0.46..0.59, v: 0.785..1.00) ---
    lx0, lx1 = int(0.460 * sz), int(0.592 * sz)
    lash_c = tuple(int(c * 255) for c in lash_rgb)
    lash_tip = tuple(min(255, int(c * 255 + 24)) for c in lash_rgb)
    dr.rectangle((lx0, ey_y0, lx1, ey_y1), fill=(*lash_c, 255))
    dr.rectangle((lx0, ey_y0, lx1, int(0.845 * sz)), fill=(*lash_tip, 255))

    # --- C. 3D SCULPTED EYEBROW STRIP (u: 0.595..0.732, v: 0.785..1.00) ---
    bx0, bx1 = int(0.595 * sz), int(0.732 * sz)
    brow_c = tuple(int(c * 255) for c in brow_rgb)
    brow_hi = tuple(min(255, int(c * 255 + 28)) for c in brow_rgb)
    dr.rectangle((bx0, ey_y0, bx1, ey_y1), fill=(*brow_c, 255))
    dr.rectangle((bx0, ey_y0, bx1, int(0.845 * sz)), fill=(*brow_hi, 255))

    # --- D. 3D MOUTH CAVITY, PEARLESCENT TEETH & GLOSSY LIP STRIP (u: 0.735..1.00, v: 0.785..1.00) ---
    mx0, mx1 = int(0.735 * sz), sz
    # Upper band: delicate warm rose lip line + pearlescent white upper teeth!
    dr.rectangle((mx0, ey_y0, mx1, int(0.836 * sz)), fill=(*tuple(int(c * 230) for c in lip_rgb), 255))
    dr.rectangle((mx0, int(0.836 * sz), mx1, int(0.876 * sz)), fill=(250, 246, 248, 255))
    # Middle band: rich coral-crimson anime interior palate!
    dr.rectangle((mx0, int(0.875 * sz), mx1, int(0.940 * sz)), fill=(162, 54, 72, 255))
    # Lower band: soft rosy anime tongue & lower lip gloss!
    dr.rectangle((mx0, int(0.940 * sz), mx1, sz), fill=(224, 118, 134, 255))
    dr.ellipse((int(0.79 * sz), int(0.925 * sz), int(0.945 * sz), int(0.985 * sz)), fill=(238, 140, 152, 220))

    # Gentle supersample anti-alias filter -> crisp 512x512 output!
    im = im.filter(ImageFilter.GaussianBlur(radius=0.45))
    im = im.resize((512, 512), Image.Resampling.LANCZOS)
    im.save(path, optimize=True)
    return im


def paint_anime_hair_texture(path, root_rgb, mid_rgb, tip_rgb, sheen_rgb, strand_freq=14.0):
    """Paint silky zero-moire Japanese anime hair texture with iconic angel-ring specular halo!

    Uses clean low-to-mid frequency painted hair clusters (NEVER Nyquist-aliasing 78+ Hz noise!)
    plus a smooth arched anime angel-ring highlight band just like Project Diva F / PSO2 / Koikatsu!
    """
    sz = 1024
    u, v = _grid(sz)
    root = np.array(root_rgb, dtype=np.float32)[None, None, :]
    mid = np.array(mid_rgb, dtype=np.float32)[None, None, :]
    tip = np.array(tip_rgb, dtype=np.float32)[None, None, :]
    shn = np.array(sheen_rgb, dtype=np.float32)[None, None, :]

    # Smooth vertical anime gradient (richer shadow near scalp root -> vibrant mid -> silky bright tips)
    t1 = np.clip(v / 0.42, 0.0, 1.0)[..., None]
    t2 = np.clip((v - 0.42) / 0.58, 0.0, 1.0)[..., None]
    base = root * (1.0 - t1) + mid * t1
    base = base * (1.0 - t2) + tip * t2

    # Clean painterly anime hair lock shading (low frequency — ZERO zebra moire at 512px or 128px!)
    c1 = np.sin(u * math.tau * strand_freq + 0.4 * np.sin(v * math.pi * 2.0))
    c2 = np.sin(u * math.tau * (strand_freq * 0.5) - 0.8)
    c3 = np.cos(u * math.tau * (strand_freq * 2.0) + 0.5) * 0.35
    locks = 0.91 + 0.075 * c1 + 0.055 * c2 + 0.025 * c3
    img = base * locks[..., None]

    # Iconic Japanese Anime "Angel-Ring" Specular Halo (wavy luminous glossy ribbon across crown/mid locks!)
    wave1 = 0.022 * np.sin(u * math.tau * 5.0) + 0.012 * np.cos(u * math.tau * 10.0)
    ring1 = np.exp(-(((v - 0.27 + wave1) / 0.058) ** 2))
    ring2 = np.exp(-(((v - 0.64 - wave1 * 0.8) / 0.078) ** 2)) * 0.40
    # Crisp scalloped anime highlight modulation
    scallop = np.clip(0.58 + 0.42 * np.sin(u * math.tau * (strand_freq * 0.75)), 0.0, 1.0)
    gloss = (ring1 * 0.52 + ring2 * 0.32) * scallop
    img = img * (1.0 - gloss[..., None]) + shn * gloss[..., None]
    return _save_rgb(img, path)


def paint_lace_texture(path, main_rgb, edge_rgb, style="victorian"):
    """Paint 512x128 RGBA crisp scalloped anime lace/frill hem texture."""
    w, h = 1024, 256
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    arr = np.zeros((h, w, 4), dtype=np.float32)
    mc = np.array(main_rgb, dtype=np.float32)
    ec = np.array(edge_rgb, dtype=np.float32)

    if style == "cathedral":
        # Mireille's delicate gothic cathedral arch black/indigo lace!
        arches = 8.0
        wave = 0.70 + 0.24 * np.abs(np.sin(u * math.pi * arches))
        inside = v <= wave
        eu = ((u * arches) % 1.0) - 0.5
        ev = (v - 0.54) * 2.0
        cutout = (eu * eu + ev * ev) < 0.075
        border = (np.abs(v - wave) < 0.085) | (v < 0.14)
        alpha = np.where(inside & (~cutout), 0.92, 0.0)
        col = np.where(border[..., None], ec[None, None, :], mc[None, None, :])
    elif style == "victorian":
        scallops = 10.0
        wave = 0.72 + 0.22 * np.abs(np.sin(u * math.pi * scallops))
        inside = v <= wave
        eu = ((u * scallops) % 1.0) - 0.5
        ev = (v - 0.56) * 2.1
        eyelet = (eu * eu + ev * ev) < 0.045
        border = (np.abs(v - wave) < 0.075) | (v < 0.13)
        alpha = np.where(inside & (~eyelet), 0.96, 0.0)
        col = np.where(border[..., None], ec[None, None, :], mc[None, None, :])
    elif style == "frost":
        pts = 12.0
        tri = 0.68 + 0.26 * (1.0 - np.abs(((u * pts) % 1.0) * 2.0 - 1.0))
        inside = v <= tri
        border = (np.abs(v - tri) < 0.09) | (v < 0.14)
        alpha = np.where(inside, 0.94, 0.0)
        col = np.where(border[..., None], ec[None, None, :], mc[None, None, :])
    elif style == "gold_trim":
        scallops = 14.0
        wave = 0.76 + 0.18 * np.abs(np.sin(u * math.pi * scallops))
        inside = v <= wave
        border = (np.abs(v - wave) < 0.11) | (v < 0.15)
        alpha = np.where(inside, 0.97, 0.0)
        col = np.where(border[..., None], ec[None, None, :], mc[None, None, :])
    else:
        scallops = 9.0
        wave = 0.68 + 0.26 * np.abs(np.sin(u * math.pi * scallops))
        inside = v <= wave
        eu = ((u * scallops) % 1.0) - 0.5
        ev = (v - 0.55) * 1.9
        cutout = (eu * eu + ev * ev) < 0.065
        border = (np.abs(v - wave) < 0.085) | (v < 0.14)
        alpha = np.where(inside & (~cutout), 0.93, 0.0)
        col = np.where(border[..., None], ec[None, None, :], mc[None, None, :])

    arr[..., :3] = col
    arr[..., 3] = alpha
    return _save_rgba(arr, path)


def _soft_skin_decollete(u, v, skin_rgb, shadow_rgb):
    """Paint warm anime upper-chest skin with subtle collarbone & sternum contour (zero blown-out flat white!)."""
    sk = np.array(skin_rgb, dtype=np.float32)[None, None, :]
    sh = np.array(shadow_rgb, dtype=np.float32)[None, None, :]
    out = np.ones((u.shape[1], u.shape[1], 3), dtype=np.float32) * sk
    # Subtle soft neck-base and collarbone peach-shadow
    clav = (
        np.exp(-(((v - 0.09) / 0.032) ** 2)) * np.exp(-(((np.abs(u - 0.50) - 0.10) / 0.075) ** 2)) * 0.22
        + np.exp(-(((u - 0.50) / 0.032) ** 2 + ((v - 0.28) / 0.09) ** 2)) * 0.24
    )
    out = _mix(out, sh, np.clip(clav, 0.0, 0.35))
    return out


def _generate_base_textures(char_id, out_dir):
    """Generate all 9 supersampled 3D anime textures for any of the 7 Queen's Battleground fighters."""
    os.makedirs(out_dir, exist_ok=True)
    sz = 1024
    u, v = _grid(sz)
    p = lambda suffix: os.path.join(out_dir, f"{char_id}_{suffix}.png")

    # Warm translucent anime skin palettes (NEVER cool grey!)
    WARM_SKIN = (0.850, 0.715, 0.648)
    WARM_SHD  = (0.740, 0.548, 0.508)
    PORC_SKIN = (0.858, 0.758, 0.730)
    PORC_SHD  = (0.732, 0.588, 0.582)

    # =========================================================================
    # 0. MIREILLE — Midnight-violet gothic confessor (obsidian & carmine sweetheart corset)
    # =========================================================================
    if char_id == "mireille":
        paint_anime_head_texture(
            p("head"),
            skin_rgb=WARM_SKIN, skin_shadow_rgb=WARM_SHD, blush_rgb=(0.96, 0.64, 0.67),
            iris_rgb=(0.44, 0.42, 0.88), iris_hi_rgb=(0.74, 0.80, 1.00), iris_deep_rgb=(0.20, 0.18, 0.52),
            brow_rgb=(0.20, 0.16, 0.34), lash_rgb=(0.09, 0.07, 0.14), lip_rgb=(0.86, 0.48, 0.54),
            eye_style="balanced",
        )
        paint_anime_hair_texture(
            p("hair"),
            root_rgb=(0.11, 0.09, 0.24), mid_rgb=(0.22, 0.17, 0.42),
            tip_rgb=(0.30, 0.22, 0.52), sheen_rgb=(0.72, 0.68, 0.96), strand_freq=14.0,
        )
        # Body: Warm décolletage with glowing crimson stigmata cross + black & carmine sweetheart lace-up corset!
        body = _soft_skin_decollete(u, v, WARM_SKIN, WARM_SHD)
        front = np.abs(u - 0.50) < 0.30
        sweet = 0.235 - 0.048 * np.cos(np.clip((u - 0.50) / 0.18, -1.0, 1.0) * math.pi)
        corset_m = (v > sweet) | (~front & (v > 0.20))
        obsidian = np.array([0.13, 0.11, 0.16], dtype=np.float32)
        carmine = np.array([0.74, 0.12, 0.19], dtype=np.float32)
        gold = np.array([0.78, 0.66, 0.42], dtype=np.float32)
        # Subtle vertical corset boning seams
        boning = 0.90 + 0.10 * np.cos(u * math.tau * 18.0)
        body = np.where(corset_m[..., None], obsidian * boning[..., None], body)
        # Crimson gothic piping along bust seams & sweetheart neckline
        piping = (
            (np.abs(v - sweet) < 0.015) & front
            | (corset_m & (np.abs(np.abs(u - 0.50) - 0.072) < 0.010))
            | (corset_m & (np.abs(np.abs(u - 0.50) - 0.155) < 0.009))
        )
        body = np.where(piping[..., None], carmine, body)
        # Delicate black shoulder straps
        straps = (~corset_m) & (np.abs(np.abs(u - 0.50) - 0.122) < 0.015) & (v > 0.05)
        body = np.where(straps[..., None], obsidian, body)
        # Silver corset eyelets down center front
        eyelet_v = ((v * 26.0) % 1.0) - 0.5
        eyelets = corset_m & (v > 0.28) & (v < 0.84) & (np.abs(np.abs(u - 0.50) - 0.022) < 0.008) & (np.abs(eyelet_v) < 0.18)
        body = np.where(eyelets[..., None], np.array([0.82, 0.80, 0.90], dtype=np.float32), body)
        # Glowing carmine stigmata cross on upper sternum
        st_v = (np.abs(u - 0.50) < 0.007) & (v > 0.11) & (v < 0.20)
        st_h = (np.abs(v - 0.145) < 0.007) & (np.abs(u - 0.50) < 0.028)
        st_g = np.exp(-(((u - 0.50) / 0.032) ** 2 + ((v - 0.145) / 0.038) ** 2)) * 0.35 * (~corset_m)
        body = np.where((st_v | st_h)[..., None] & (~corset_m[..., None]), carmine * 1.15, body)
        body = np.clip(body + st_g[..., None] * carmine, 0.0, 1.0)
        _save_rgb(body, p("body"))

        # Skirt: Alternating 16-pleat crimson & obsidian gothic box pleats with ornate hem trim!
        pleats = np.sin(u * math.tau * 8.0)
        sk_col = np.where((pleats > 0.0)[..., None], carmine * (0.86 + 0.16 * pleats[..., None]), obsidian * (0.88 + 0.14 * np.abs(pleats[..., None])))
        hem = (v > 0.84) & (v < 0.94)
        scroll = np.abs(v - (0.89 + 0.025 * np.sin(u * math.tau * 16.0))) < 0.014
        sk_col = np.where((hem & scroll)[..., None], carmine * 1.08, np.where(hem[..., None], obsidian * 0.78, sk_col))
        sk_col *= (0.76 + 0.24 * v)[..., None]
        _save_rgb(sk_col, p("skirt"))
        paint_lace_texture(p("lace"), (0.12, 0.10, 0.16), (0.36, 0.14, 0.22), style="cathedral")

        # Arm: Crimson & obsidian striped puff shoulder (v<0.26), obsidian sleeve, red cuff (v~0.76), fingerless glove & warm skin fingers!
        arm = np.ones((sz, sz, 3), dtype=np.float32) * obsidian
        puff_stripe = (v < 0.27) & (np.sin(u * math.tau * 4.0) > 0.0)
        arm = np.where(puff_stripe[..., None], carmine, arm)
        cuff = (v > 0.72) & (v < 0.79)
        arm = np.where(cuff[..., None], carmine, arm)
        fingers = v > 0.87
        arm = np.where(fingers[..., None], np.array(WARM_SKIN, dtype=np.float32), arm)
        _save_rgb(arm, p("arm"))

        # Legs: Warm anime ivory thigh -> violet stocking cuff near knee!
        legs = np.ones((sz, sz, 3), dtype=np.float32) * np.array(WARM_SKIN, dtype=np.float32)
        thigh_ao = np.clip((0.18 - v) / 0.18, 0.0, 1.0) * 0.28
        legs = _mix(legs, np.array(WARM_SHD, dtype=np.float32)[None, None, :], thigh_ao)
        violet_top = v > 0.78
        legs = np.where(violet_top[..., None], np.array([0.36, 0.22, 0.56], dtype=np.float32), legs)
        _save_rgb(legs, p("legs"))

        # Boots: Deep charcoal-violet gothic leather platform boots + purple cuff & sole + silver buckle!
        boots = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.19, 0.17, 0.25], dtype=np.float32)
        boots = np.where((v < 0.10)[..., None], np.array([0.38, 0.24, 0.58], dtype=np.float32), boots)
        boots = np.where(((v > 0.68) & (v < 0.74))[..., None], np.array([0.74, 0.76, 0.86], dtype=np.float32), boots)
        boots = np.where((v > 0.90)[..., None], np.array([0.32, 0.18, 0.48], dtype=np.float32), boots)
        boots *= (0.86 + 0.14 * np.cos((u - 0.5) * math.tau))[..., None]
        _save_rgb(boots, p("boots"))

        # Accessories: Gothic beveled steel knee-guards, ruby choker & carmine ribbons!
        acc = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.52, 0.54, 0.66], dtype=np.float32)
        acc = np.where((v > 0.55)[..., None], carmine, acc)
        acc = np.where(((v > 0.42) & (v <= 0.55))[..., None], obsidian, acc)
        acc *= (0.86 + 0.18 * np.sin(u * math.tau * 3.0))[..., None]
        _save_rgb(acc, p("accessories"))

    # =========================================================================
    # 1. LISETTE — Mint-haired Victorian Gothic Maid (concept 1.png)
    # =========================================================================
    elif char_id == "lisette":
        paint_anime_head_texture(
            p("head"),
            skin_rgb=WARM_SKIN, skin_shadow_rgb=WARM_SHD, blush_rgb=(0.98, 0.64, 0.68),
            iris_rgb=(0.20, 0.74, 0.58), iris_hi_rgb=(0.68, 1.00, 0.88), iris_deep_rgb=(0.08, 0.36, 0.28),
            brow_rgb=(0.26, 0.56, 0.44), lash_rgb=(0.09, 0.10, 0.14), lip_rgb=(0.92, 0.54, 0.58),
            eye_style="bright",
        )
        paint_anime_hair_texture(
            p("hair"),
            root_rgb=(0.24, 0.58, 0.46), mid_rgb=(0.45, 0.82, 0.68),
            tip_rgb=(0.58, 0.90, 0.78), sheen_rgb=(0.88, 1.00, 0.95), strand_freq=14.0,
        )
        # Body: Warm anime ivory chest + black maid bodice + crisp ruffled white front pinafore straps!
        body = _soft_skin_decollete(u, v, WARM_SKIN, WARM_SHD)
        front = np.abs(u - 0.50) < 0.30
        bodice_m = (v > 0.20) | (~front & (v > 0.17))
        charcoal = np.array([0.11, 0.12, 0.16], dtype=np.float32)
        ivory = np.array([0.84, 0.84, 0.88], dtype=np.float32)
        body = np.where(bodice_m[..., None], charcoal, body)
        # Crisp white rectangular pinafore bib & twin ruffled shoulder straps matching 1.png!
        bib_outer = front & (v > 0.21) & (v < 0.78) & (np.abs(u - 0.50) < 0.145)
        bib_inner = front & (v > 0.36) & (v < 0.72) & (np.abs(u - 0.50) < 0.085)
        bib_white = bib_outer & (~bib_inner)
        straps = (v > 0.08) & (v <= 0.22) & (np.abs(np.abs(u - 0.50) - 0.115) < 0.022)
        waist_band = (v > 0.74) & (v < 0.83)
        body = np.where((bib_white | straps | waist_band)[..., None], ivory, body)
        # Soft cloth fold shading on white bib
        fold = 0.93 + 0.07 * np.cos(u * math.tau * 22.0)
        body = np.where(bib_white[..., None], body * fold[..., None], body)
        _save_rgb(body, p("body"))

        # Skirt: Black gothic pleated maid skirt with twin crisp white ribbon bands + white front apron panel!
        pleat = 0.84 + 0.16 * np.cos(u * math.tau * 18.0)
        sk = np.ones((sz, sz, 3), dtype=np.float32) * charcoal * pleat[..., None]
        w_band1 = (v > 0.76) & (v < 0.83)
        w_band2 = (v > 0.88) & (v < 0.96)
        sk = np.where((w_band1 | w_band2)[..., None], ivory * (0.92 + 0.08 * pleat[..., None]), sk)
        sk *= (0.80 + 0.20 * v)[..., None]
        _save_rgb(sk, p("skirt"))
        paint_lace_texture(p("lace"), (0.96, 0.96, 0.98), (0.80, 0.84, 0.90), style="victorian")

        # Arm: Black puff shoulder sleeve (v < 0.27), white ruffle trim, bare warm anime arm, crisp white cuff!
        arm = np.ones((sz, sz, 3), dtype=np.float32) * np.array(WARM_SKIN, dtype=np.float32)
        arm = np.where((v < 0.25)[..., None], charcoal, arm)
        arm = np.where(((v >= 0.25) & (v < 0.29))[..., None], ivory, arm)
        arm = np.where(((v > 0.72) & (v < 0.79))[..., None], ivory, arm)
        _save_rgb(arm, p("arm"))

        # Legs & Boots: Sleek dark-navy-black sheer anime stockings & glossy black Mary Janes!
        st_sh = 0.86 + 0.14 * np.cos((u - 0.5) * math.tau)
        legs = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.13, 0.13, 0.18], dtype=np.float32) * st_sh[..., None]
        _save_rgb(legs, p("legs"))
        boots = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.12, 0.12, 0.17], dtype=np.float32) * st_sh[..., None]
        boots = np.where((v > 0.74)[..., None], np.array([0.08, 0.08, 0.11], dtype=np.float32), boots)
        boots = np.where(((v > 0.73) & (v < 0.77))[..., None], np.array([0.66, 0.68, 0.76], dtype=np.float32), boots)
        _save_rgb(boots, p("boots"))

        # Accessories: Crisp white ruffled apron (v<0.55), black satin bow (0.55..0.80), gold hair clips (v>0.80)
        acc = np.ones((sz, sz, 3), dtype=np.float32) * ivory
        acc *= (0.92 + 0.08 * np.cos(u * math.tau * 14.0))[..., None]
        acc = np.where(((v >= 0.55) & (v < 0.80))[..., None], charcoal, acc)
        acc = np.where((v >= 0.80)[..., None], np.array([0.90, 0.74, 0.28], dtype=np.float32), acc)
        _save_rgb(acc, p("accessories"))

    # =========================================================================
    # 2. ISOLDE — Frost Sovereign Knight Queen (concept 2.png)
    # =========================================================================
    elif char_id == "isolde":
        paint_anime_head_texture(
            p("head"),
            skin_rgb=PORC_SKIN, skin_shadow_rgb=PORC_SHD, blush_rgb=(0.95, 0.68, 0.74),
            iris_rgb=(0.24, 0.58, 0.96), iris_hi_rgb=(0.74, 0.94, 1.00), iris_deep_rgb=(0.10, 0.26, 0.62),
            brow_rgb=(0.36, 0.56, 0.74), lash_rgb=(0.08, 0.10, 0.18), lip_rgb=(0.88, 0.54, 0.60),
            eye_style="sharp",
        )
        paint_anime_hair_texture(
            p("hair"),
            root_rgb=(0.34, 0.62, 0.86), mid_rgb=(0.56, 0.82, 0.96),
            tip_rgb=(0.74, 0.92, 1.00), sheen_rgb=(0.94, 0.99, 1.00), strand_freq=14.0,
        )
        # Body: Warm porcelain décolletage + sculpted articulated silver-plate anime cuirass + cobalt inset + sapphire gem!
        body = _soft_skin_decollete(u, v, PORC_SKIN, PORC_SHD)
        silver = np.array([0.78, 0.84, 0.92], dtype=np.float32)
        steel_dk = np.array([0.42, 0.49, 0.64], dtype=np.float32)
        cobalt = np.array([0.14, 0.36, 0.74], dtype=np.float32)
        ice_gem = np.array([0.38, 0.88, 1.00], dtype=np.float32)
        cuirass = v > 0.17
        sheen = 0.86 + 0.18 * np.cos((u - 0.5) * math.tau * 2.0) * np.sin(v * math.pi)
        body = np.where(cuirass[..., None], np.clip(silver * sheen[..., None], 0.0, 1.0), body)
        # Cobalt side waist gussets & filigree center panel
        side_blue = cuirass & (v > 0.45) & (np.abs(u - 0.50) > 0.13) & (np.abs(u - 0.50) < 0.30)
        body = np.where(side_blue[..., None], cobalt, body)
        # Armor plate trim ribs
        ribs = cuirass & ((np.abs(v - 0.44) < 0.015) | (np.abs(v - 0.68) < 0.014) | (np.abs(u - 0.50) < 0.016))
        body = np.where(ribs[..., None], steel_dk, body)
        # Glowing sapphire breastplate jewel
        gem = ((u - 0.50) / 0.036) ** 2 + ((v - 0.31) / 0.038) ** 2 < 1.0
        body = np.where(gem[..., None], ice_gem, body)
        _save_rgb(body, p("body"))

        # Skirt: Royal-blue frost velvet split gown with ornate silver gothic hem embroidery!
        fold = 0.82 + 0.20 * np.cos(u * math.tau * 12.0)
        sk = np.ones((sz, sz, 3), dtype=np.float32) * cobalt * fold[..., None]
        sk *= (0.78 + 0.24 * v)[..., None]
        fil_band = (v > 0.82) & (v < 0.94)
        fil_pat = np.abs(v - (0.88 + 0.026 * np.sin(u * math.tau * 12.0))) < 0.015
        sk = np.where((fil_band & fil_pat)[..., None], silver * 1.05, sk)
        sk = np.where(((np.abs(v - 0.82) < 0.014) | (np.abs(v - 0.94) < 0.014))[..., None], silver, sk)
        _save_rgb(sk, p("skirt"))
        paint_lace_texture(p("lace"), (0.80, 0.92, 1.00), (0.40, 0.72, 0.98), style="frost")

        # Arm: Articulated silver knight pauldrons & steel gauntlets with cobalt bands!
        arm_sh = 0.86 + 0.16 * np.cos(u * math.tau)
        arm = np.ones((sz, sz, 3), dtype=np.float32) * silver * arm_sh[..., None]
        arm = np.where(((v > 0.22) & (v < 0.26) | (v > 0.48) & (v < 0.52))[..., None], cobalt, arm)
        arm = np.where((v > 0.76)[..., None], steel_dk * 1.15, arm)
        _save_rgb(arm, p("arm"))

        # Legs & Boots: Cobalt under-tights + gleaming silver articulated plate greaves & sabatons!
        legs = np.ones((sz, sz, 3), dtype=np.float32) * cobalt * (0.85 + 0.15 * np.cos((u - 0.5) * math.tau))[..., None]
        _save_rgb(legs, p("legs"))
        boots = np.ones((sz, sz, 3), dtype=np.float32) * silver * (0.85 + 0.17 * np.cos((u - 0.5) * math.tau))[..., None]
        boots = np.where(((v > 0.10) & (v < 0.14) | (v > 0.62) & (v < 0.66))[..., None], steel_dk, boots)
        _save_rgb(boots, p("boots"))

        # Accessories: Articulated silver tasset plates (v<0.58) + multi-spire frost crown & crystal (v>=0.58)
        acc = np.ones((sz, sz, 3), dtype=np.float32) * silver
        t_lines = (v < 0.58) & (np.abs(((v * 14.0) % 1.0) - 0.5) < 0.09)
        acc = np.where(t_lines[..., None], steel_dk, acc)
        acc = np.where((v > 0.78)[..., None], ice_gem, acc)
        _save_rgb(acc, p("accessories"))

    # =========================================================================
    # 3. AKANE — Horned Ember Oni Noble (concept 3.png)
    # =========================================================================
    elif char_id == "akane":
        paint_anime_head_texture(
            p("head"),
            skin_rgb=WARM_SKIN, skin_shadow_rgb=WARM_SHD, blush_rgb=(0.98, 0.62, 0.60),
            iris_rgb=(0.88, 0.28, 0.18), iris_hi_rgb=(1.00, 0.78, 0.34), iris_deep_rgb=(0.44, 0.08, 0.06),
            brow_rgb=(0.64, 0.55, 0.50), lash_rgb=(0.12, 0.08, 0.10), lip_rgb=(0.90, 0.50, 0.48),
            eye_style="sharp",
        )
        paint_anime_hair_texture(
            p("hair"),
            root_rgb=(0.62, 0.54, 0.50), mid_rgb=(0.86, 0.80, 0.75),
            tip_rgb=(0.95, 0.90, 0.86), sheen_rgb=(1.00, 0.97, 0.94), strand_freq=14.0,
        )
        # Body: Warm ivory V-neckline + crimson brocade kimono bodice + gold V-collar + black/gold obi!
        body = _soft_skin_decollete(u, v, WARM_SKIN, WARM_SHD)
        crimson = np.array([0.66, 0.11, 0.15], dtype=np.float32)
        crim_dk = np.array([0.46, 0.06, 0.10], dtype=np.float32)
        gold = np.array([0.92, 0.74, 0.28], dtype=np.float32)
        obi_blk = np.array([0.11, 0.09, 0.12], dtype=np.float32)
        front = np.abs(u - 0.50) < 0.24
        # Traditional kimono V-neck opening cleanly revealing warm ivory décolletage!
        v_open = front & (v < 0.34) & (np.abs(u - 0.50) < np.maximum(0.0, (0.34 - v) * 0.32))
        v_gold = front & (v < 0.42) & (np.abs(np.abs(u - 0.50) - np.maximum(0.0, (0.34 - v) * 0.32)) < 0.028) & (~v_open)
        body = np.where((~v_open)[..., None], crimson, body)
        body = np.where(v_gold[..., None], gold, body)
        # Crisp structured black-and-gold brocade Obi sash at waist (v in 0.64..0.82)
        obi_m = (v > 0.64) & (v < 0.82)
        obi_trim = (np.abs(v - 0.65) < 0.016) | (np.abs(v - 0.81) < 0.016) | (obi_m & (np.abs(u - 0.50) < 0.05) & (np.abs(v - 0.73) < 0.03))
        body = np.where(obi_m[..., None], obi_blk, body)
        body = np.where(obi_trim[..., None], gold, body)
        _save_rgb(body, p("body"))

        # Skirt: Crimson pleated kimono hakama-robe with dramatic golden stylized flame wave border!
        pleat = 0.84 + 0.16 * np.cos(u * math.tau * 12.0)
        sk = np.ones((sz, sz, 3), dtype=np.float32) * crimson * pleat[..., None]
        # Gold vertical front trim bands
        v_str = (np.abs(u - 0.38) < 0.014) | (np.abs(u - 0.62) < 0.014)
        sk = np.where(v_str[..., None], gold, sk)
        # Golden stylized Japanese flame pattern along lower hem!
        flame_h = 0.78 - 0.09 * np.sin(u * math.tau * 8.0) - 0.05 * np.abs(np.sin(u * math.tau * 16.0))
        sk = np.where((v > flame_h)[..., None], gold * (0.90 + 0.12 * pleat[..., None]), sk)
        sk = np.where((v > 0.93)[..., None], crim_dk, sk)
        _save_rgb(sk, p("skirt"))
        paint_lace_texture(p("lace"), (0.92, 0.74, 0.28), (0.64, 0.12, 0.14), style="gold_trim")

        # Arm: Flowing crimson kimono sleeves with wide gold cuffs & warm anime hands!
        arm = np.ones((sz, sz, 3), dtype=np.float32) * crimson
        arm = np.where(((v > 0.66) & (v < 0.79))[..., None], gold, arm)
        arm = np.where((v >= 0.79)[..., None], np.array(WARM_SKIN, dtype=np.float32), arm)
        _save_rgb(arm, p("arm"))

        # Legs & Boots: Warm anime legs + white tabi socks + crimson sandal straps & dark lacquered wood!
        legs = np.ones((sz, sz, 3), dtype=np.float32) * np.array(WARM_SKIN, dtype=np.float32)
        _save_rgb(legs, p("legs"))
        boots = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.96, 0.94, 0.92], dtype=np.float32)
        boots = np.where(((v > 0.60) & (v < 0.74))[..., None], crimson, boots)
        boots = np.where((v > 0.84)[..., None], np.array([0.28, 0.14, 0.12], dtype=np.float32), boots)
        _save_rgb(boots, p("boots"))

        # Accessories: Curved crimson oni horns with subtle gradient (v<0.55) + gold/black obi cord & shoulder trim!
        horn_grad = np.clip(v / 0.52, 0.0, 1.0)[..., None]
        acc = (np.array([0.52, 0.07, 0.09], dtype=np.float32) * (1.0 - horn_grad)
               + np.array([0.92, 0.20, 0.18], dtype=np.float32) * horn_grad)
        acc = np.where(((v >= 0.55) & (v < 0.78))[..., None], obi_blk, acc)
        acc = np.where((v >= 0.78)[..., None], gold, acc)
        _save_rgb(acc, p("accessories"))

    # =========================================================================
    # 4. SERAPHINE — Radiant Winged Paladin Archangel (concept 4.png)
    # =========================================================================
    elif char_id == "seraphine":
        paint_anime_head_texture(
            p("head"),
            skin_rgb=WARM_SKIN, skin_shadow_rgb=WARM_SHD, blush_rgb=(0.98, 0.68, 0.66),
            iris_rgb=(0.90, 0.68, 0.20), iris_hi_rgb=(1.00, 0.96, 0.64), iris_deep_rgb=(0.50, 0.30, 0.06),
            brow_rgb=(0.66, 0.52, 0.24), lash_rgb=(0.14, 0.10, 0.08), lip_rgb=(0.92, 0.56, 0.54),
            eye_style="bright",
        )
        paint_anime_hair_texture(
            p("hair"),
            root_rgb=(0.66, 0.48, 0.18), mid_rgb=(0.90, 0.74, 0.34),
            tip_rgb=(0.98, 0.88, 0.52), sheen_rgb=(1.00, 0.98, 0.82), strand_freq=14.0,
        )
        # Body: Warm ivory collarbone + sculpted pearl-white & burnished-gold paladin cuirass!
        body = _soft_skin_decollete(u, v, WARM_SKIN, WARM_SHD)
        pearl = np.array([0.84, 0.83, 0.81], dtype=np.float32)
        pearl_sh = np.array([0.78, 0.79, 0.84], dtype=np.float32)
        gold = np.array([0.88, 0.68, 0.26], dtype=np.float32)
        cuirass = v > 0.15
        sh_f = 0.90 + 0.10 * np.cos((u - 0.5) * math.tau * 2.0)
        body = np.where(cuirass[..., None], _mix(pearl_sh[None, None, :], pearl[None, None, :], np.clip(sh_f, 0.0, 1.0)), body)
        # Ornate golden cross filigree, bust trim, & armored waist belt!
        g_trim = cuirass & (
            (np.abs(v - 0.18) < 0.018)
            | (np.abs(v - 0.45) < 0.016)
            | (np.abs(v - 0.74) < 0.028)
            | (np.abs(u - 0.50) < 0.022)
        )
        sun_gem = ((u - 0.50) / 0.042) ** 2 + ((v - 0.32) / 0.036) ** 2 < 1.0
        body = np.where((g_trim | sun_gem)[..., None], gold, body)
        _save_rgb(body, p("body"))

        # Skirt: Flowing pearl-white split paladin coat with golden flame-tipped celestial border!
        fold = 0.88 + 0.12 * np.cos(u * math.tau * 10.0)
        sk = np.ones((sz, sz, 3), dtype=np.float32) * pearl * fold[..., None]
        g_wave = 0.80 - 0.08 * np.abs(np.sin(u * math.tau * 7.0))
        sk = np.where((v > g_wave)[..., None], gold * (0.90 + 0.12 * fold[..., None]), sk)
        sk = np.where(((np.abs(u - 0.06) < 0.025) | (np.abs(u - 0.94) < 0.025))[..., None], gold, sk)
        _save_rgb(sk, p("skirt"))
        paint_lace_texture(p("lace"), (0.94, 0.76, 0.32), (0.98, 0.96, 0.88), style="gold_trim")

        # Arm: Pearl-white & gold archangel pauldrons & fluted vambraces!
        arm = np.ones((sz, sz, 3), dtype=np.float32) * pearl * (0.88 + 0.12 * np.cos(u * math.tau))[..., None]
        arm = np.where(((v < 0.24) | ((v > 0.44) & (v < 0.50)) | ((v > 0.72) & (v < 0.78)))[..., None], gold, arm)
        _save_rgb(arm, p("arm"))

        # Legs & Boots: Pearl-white fluted paladin thigh armor & gold-trimmed greaves!
        legs = np.ones((sz, sz, 3), dtype=np.float32) * pearl * (0.88 + 0.12 * np.cos((u - 0.5) * math.tau))[..., None]
        legs = np.where((np.abs(u - 0.50) < 0.045)[..., None], gold, legs)
        _save_rgb(legs, p("legs"))
        boots = np.ones((sz, sz, 3), dtype=np.float32) * pearl * (0.88 + 0.12 * np.cos((u - 0.5) * math.tau))[..., None]
        boots = np.where(((v < 0.14) | ((v > 0.58) & (v < 0.65)) | (v > 0.82))[..., None], gold, boots)
        _save_rgb(boots, p("boots"))

        # Accessories: SILKY PEARLESCENT ANGEL WING FEATHERS (v<0.68, ZERO ZEBRA MOIRE!) + Radiant Gold Halo (v>=0.68)!
        # Smooth painterly feather vane gradient from warm-silver quill base to luminous pearl-white tip!
        fv = np.clip(v / 0.66, 0.0, 1.0)
        vane_sh = 0.92 + 0.08 * np.cos(u * math.tau * 3.0)
        quill = np.exp(-(((u - 0.50) / 0.045) ** 2)) * 0.08
        wing = (
            np.array([0.82, 0.85, 0.94], dtype=np.float32)[None, None, :] * (1.0 - fv[..., None])
            + np.array([0.99, 0.99, 1.00], dtype=np.float32)[None, None, :] * fv[..., None]
        ) * vane_sh[..., None] + quill[..., None]
        halo = np.array([1.00, 0.86, 0.36], dtype=np.float32) * (0.90 + 0.12 * np.sin(u * math.tau * 4.0))[..., None]
        acc = np.where((v < 0.68)[..., None], np.clip(wing, 0.0, 1.0), np.clip(halo, 0.0, 1.0))
        _save_rgb(acc, p("accessories"))

    # =========================================================================
    # 5. NYX — Pale Silver-Haired Gothic Reaper (concept 5.png)
    # =========================================================================
    elif char_id == "nyx":
        paint_anime_head_texture(
            p("head"),
            skin_rgb=PORC_SKIN, skin_shadow_rgb=PORC_SHD, blush_rgb=(0.96, 0.66, 0.72),
            iris_rgb=(0.86, 0.14, 0.28), iris_hi_rgb=(1.00, 0.58, 0.68), iris_deep_rgb=(0.44, 0.04, 0.12),
            brow_rgb=(0.64, 0.62, 0.70), lash_rgb=(0.08, 0.08, 0.12), lip_rgb=(0.86, 0.46, 0.54),
            eye_style="bright",
        )
        paint_anime_hair_texture(
            p("hair"),
            root_rgb=(0.66, 0.66, 0.78), mid_rgb=(0.86, 0.86, 0.94),
            tip_rgb=(0.95, 0.95, 0.99), sheen_rgb=(1.00, 1.00, 1.00), strand_freq=14.0,
        )
        # Body: Delicate white Peter-Pan collar + sleek black gothic dress with subtle lavender piping!
        blk = np.array([0.11, 0.11, 0.16], dtype=np.float32)
        wht = np.array([0.85, 0.85, 0.90], dtype=np.float32)
        pip = np.array([0.28, 0.28, 0.42], dtype=np.float32)
        body = np.ones((sz, sz, 3), dtype=np.float32) * blk
        body = np.where((v < 0.16)[..., None], wht, body)
        seams = (v > 0.18) & (np.abs(np.abs(u - 0.50) - 0.068) < 0.011)
        body = np.where(seams[..., None], pip, body)
        _save_rgb(body, p("body"))

        # Skirt: Jet-black pleated gothic lolita skirt with crisp white ruffled hem band!
        pleat = 0.84 + 0.16 * np.cos(u * math.tau * 18.0)
        sk = np.ones((sz, sz, 3), dtype=np.float32) * blk * pleat[..., None]
        sk = np.where((v > 0.88)[..., None], wht, sk)
        _save_rgb(sk, p("skirt"))
        paint_lace_texture(p("lace"), (0.96, 0.96, 0.99), (0.76, 0.76, 0.86), style="victorian")

        # Arm: Sleek black gothic sleeves + crisp white wrist cuffs + porcelain anime hands!
        arm = np.ones((sz, sz, 3), dtype=np.float32) * blk
        arm = np.where(((v > 0.72) & (v < 0.79))[..., None], wht, arm)
        arm = np.where((v >= 0.79)[..., None], np.array(PORC_SKIN, dtype=np.float32), arm)
        _save_rgb(arm, p("arm"))

        # Legs & Boots: Iconic crisp black-and-white horizontal-striped stockings + dainty black Mary Janes!
        st_l = (np.sin(v * math.pi * 10.0) > 0.0)
        legs = np.where(st_l[..., None], wht, blk)
        # Brief porcelain upper-thigh band above stockings (v < 0.18) matching 5.png!
        legs = np.where((v < 0.16)[..., None], np.array(PORC_SKIN, dtype=np.float32), legs)
        _save_rgb(legs, p("legs"))

        st_b = (np.sin(v * math.pi * 14.0) > 0.0)
        boots = np.where(st_b[..., None], wht, blk)
        boots = np.where((v > 0.72)[..., None], np.array([0.09, 0.09, 0.13], dtype=np.float32), boots)
        _save_rgb(boots, p("boots"))

        # Accessories: Dark gothic beret (v<0.55) + royal-blue satin ribbon neck bow (v>=0.55)!
        acc = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.12, 0.11, 0.18], dtype=np.float32)
        acc = np.where((v >= 0.55)[..., None], np.array([0.22, 0.46, 0.76], dtype=np.float32), acc)
        _save_rgb(acc, p("accessories"))

    # =========================================================================
    # 6. VESPER — Aristocratic Crimson Vampire Countess (concept 6.png)
    # =========================================================================
    else:
        paint_anime_head_texture(
            p("head"),
            skin_rgb=PORC_SKIN, skin_shadow_rgb=PORC_SHD, blush_rgb=(0.94, 0.62, 0.68),
            iris_rgb=(0.82, 0.14, 0.30), iris_hi_rgb=(1.00, 0.52, 0.66), iris_deep_rgb=(0.38, 0.04, 0.14),
            brow_rgb=(0.18, 0.13, 0.24), lash_rgb=(0.07, 0.05, 0.10), lip_rgb=(0.82, 0.32, 0.42),
            eye_style="sharp",
        )
        paint_anime_hair_texture(
            p("hair"),
            root_rgb=(0.08, 0.07, 0.14), mid_rgb=(0.17, 0.14, 0.28),
            tip_rgb=(0.26, 0.18, 0.36), sheen_rgb=(0.66, 0.54, 0.82), strand_freq=14.0,
        )
        # Body: Porcelain décolletage with ruby choker + dramatic crimson velvet sweetheart bustier + crisscross lacing!
        body = _soft_skin_decollete(u, v, PORC_SKIN, PORC_SHD)
        burg = np.array([0.48, 0.07, 0.16], dtype=np.float32)
        crim = np.array([0.74, 0.12, 0.24], dtype=np.float32)
        obs = np.array([0.12, 0.09, 0.15], dtype=np.float32)
        rose = np.array([0.88, 0.52, 0.64], dtype=np.float32)
        front = np.abs(u - 0.50) < 0.30
        sweet = 0.28 - 0.060 * np.cos(np.clip((u - 0.50) / 0.19, -1.0, 1.0) * math.pi)
        bodice = (v > sweet) | (~front & (v > 0.20))
        body = np.where(bodice[..., None], burg, body)
        # Crimson bustier cups
        cups = bodice & (v < 0.48)
        body = np.where(cups[..., None], crim, body)
        # Obsidian central corset waist panel with delicate rose crisscross lacing!
        panel = front & (v > 0.44) & (v < 0.88) & (np.abs(u - 0.50) < 0.095)
        body = np.where(panel[..., None], obs, body)
        diag1 = np.abs(((u - 0.50) * 10.0 + (v - 0.45) * 9.0) % 1.0 - 0.5) < 0.075
        diag2 = np.abs((-(u - 0.50) * 10.0 + (v - 0.45) * 9.0) % 1.0 - 0.5) < 0.075
        lace_x = panel & (np.abs(u - 0.50) < 0.070) & (diag1 | diag2)
        body = np.where(lace_x[..., None], rose, body)
        # Delicate black ribbon choker & glowing ruby pendant on upper chest
        choker = (~bodice) & (np.abs(v - 0.085) < 0.012)
        ruby = ((u - 0.50) / 0.022) ** 2 + ((v - 0.145) / 0.026) ** 2 < 1.0
        body = np.where(choker[..., None], obs, body)
        body = np.where(ruby[..., None], np.array([0.96, 0.18, 0.34], dtype=np.float32), body)
        _save_rgb(body, p("body"))

        # Skirt: Deep burgundy-crimson pleated gothic bustle gown with velvet sheen & rose trim!
        pleat = 0.82 + 0.18 * np.cos(u * math.tau * 14.0)
        sk = np.ones((sz, sz, 3), dtype=np.float32) * burg * pleat[..., None]
        sk = np.where(((v > 0.86) & (v < 0.93))[..., None], crim * 1.05, sk)
        sk = np.where((v >= 0.93)[..., None], rose, sk)
        _save_rgb(sk, p("skirt"))
        paint_lace_texture(p("lace"), (0.76, 0.34, 0.48), (0.42, 0.08, 0.18), style="gothic")

        # Arm: Deep burgundy-obsidian aristocratic sleeves + crimson wrist cuffs + porcelain hands!
        arm = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.20, 0.08, 0.13], dtype=np.float32)
        arm = np.where(((v > 0.68) & (v < 0.78))[..., None], crim, arm)
        arm = np.where((v >= 0.78)[..., None], np.array(PORC_SKIN, dtype=np.float32), arm)
        _save_rgb(arm, p("arm"))

        # Legs & Boots: Sheer obsidian-plum stockings + glossy burgundy-black thigh-high boots!
        st_sh = 0.85 + 0.15 * np.cos((u - 0.5) * math.tau)
        legs = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.16, 0.11, 0.18], dtype=np.float32) * st_sh[..., None]
        _save_rgb(legs, p("legs"))
        boots = np.ones((sz, sz, 3), dtype=np.float32) * np.array([0.16, 0.09, 0.14], dtype=np.float32) * st_sh[..., None]
        boots = np.where(((v < 0.08) | ((v > 0.68) & (v < 0.74)))[..., None], crim, boots)
        _save_rgb(boots, p("boots"))

        # Accessories: Dramatic high standing vampire collar (burgundy-crimson inner + obsidian outer + rose rim!)
        acc = np.ones((sz, sz, 3), dtype=np.float32) * burg
        acc = np.where((v < 0.20)[..., None], rose, acc)
        acc = np.where((v > 0.78)[..., None], obs, acc)
        _save_rgb(acc, p("accessories"))


def generate_character_textures(char_id, out_dir):
    """Texture set for any fighter; zaelith / marazel / caelithe are painted in tools/fighters_ext.py."""
    from tools import fighters_ext
    if char_id in fighters_ext.EXT_IDS:
        os.makedirs(out_dir, exist_ok=True)
        return fighters_ext.ext_textures(sys.modules[__name__], char_id, out_dir)
    return _generate_base_textures(char_id, out_dir)
