"""Geometry + texture recipes for the three v0.00.0.15 fighters (zaelith, marazel, caelithe).

Plugged into tools/build_characters.py (hair / skirt / accessories) and tools/char_textures.py
(texture set) so the normal pipeline - build_characters.py, rebuild_models.py - covers every
fighter in engine.roster.CHARACTER_IDS.  Everything here is deterministic and procedural.

  zaelith  - dark-elf blade dancer: ebony-violet skin, silver hair with long face locks, long pointed
             ears, gold circlet, asymmetric high-slit dance skirt with a back train, cross-body sash,
             hanging hip panels.
  marazel  - willow sorceress: copper wavy hair, tilted wide-brim hat with leather band, leaf-scalloped
             mantle, long front-split robe, hip pouch.
  caelithe - elven spear paladin: gold high ponytail with temple locks, long ears, laurel circlet,
             asymmetric lamed pauldrons, white-teal tabard, gorget.
"""
import math
import os

import numpy as np

EXT_IDS = ("zaelith", "marazel", "caelithe")

ARCHETYPES = {
    "zaelith": dict(face_width=0.090, cheek_full=0.92, chin_taper=1.14, eye_scale_y=0.86, eye_slant=0.0064, eye_theta=0.45,
                    bust_size=0.98, waist_slim=0.89, hip_curve=1.05, thigh_full=1.00, sleeve_style="fitted_cuff", boot_height=0.50),
    "marazel": dict(face_width=0.097, cheek_full=1.10, chin_taper=0.95, eye_scale_y=1.10, eye_slant=-0.0010, eye_theta=0.46,
                    bust_size=1.20, waist_slim=0.93, hip_curve=1.10, thigh_full=1.08, sleeve_style="kimono", boot_height=0.40),
    "caelithe": dict(face_width=0.093, cheek_full=0.98, chin_taper=1.05, eye_scale_y=1.00, eye_slant=0.0030, eye_theta=0.45,
                     bust_size=1.10, waist_slim=0.94, hip_curve=1.04, thigh_full=1.06, sleeve_style="paladin_plate", boot_height=0.50),
}
ANATOMY = {
    "zaelith": dict(arm_tone=0.85, calf=0.95, shoulder=0.96, hand_k=1.25, trap=0.90, ab=1.10),
    "marazel": dict(arm_tone=0.80, calf=1.00, shoulder=0.98, hand_k=1.20, trap=0.95, ab=0.80),
    "caelithe": dict(arm_tone=1.20, calf=1.10, shoulder=1.03, hand_k=1.22, trap=1.00, ab=1.20),
}
PROPORTIONS = {"zaelith": (1.06, 0.95, 1.02), "marazel": (0.98, 1.00, 1.08), "caelithe": (1.08, 0.99, 1.00)}


def register(anime_sculpt, build_characters):
    anime_sculpt.ANIME_ARCHETYPES.update(ARCHETYPES)
    anime_sculpt.ANATOMY.update(ANATOMY)
    build_characters.CHAR_PROPORTIONS.update(PROPORTIONS)


# ----------------------------------------------------------------------------------------- hair
def _hair_chain(ts, pt1, pt2, pt3, pt4, head_i):
    if ts < 0.22:
        return (pt1, head_i, ts / 0.22, 1.0 - ts / 0.22)
    if ts < 0.55:
        return (pt2, pt1, (ts - 0.22) / 0.33, 1.0 - (ts - 0.22) / 0.33)
    if ts < 0.82:
        return (pt3, pt2, (ts - 0.55) / 0.27, 1.0 - (ts - 0.55) / 0.27)
    return (pt4, pt3, (ts - 0.82) / 0.18, 1.0 - (ts - 0.82) / 0.18)


def ext_hair(bc, char_id, bi, lod, base_builder):
    """Long flowing hair for zaelith / marazel, ponytail (+ temple locks) for caelithe."""
    head_i, hl_i, hr_i = bi["Head"], bi["Hair_L"], bi["Hair_R"]
    pt1, pt2, pt3, pt4 = bi["Ponytail_1"], bi["Ponytail_2"], bi["Ponytail_3"], bi["Ponytail_4"]
    if char_id == "caelithe":
        mb = base_builder("mireille", bi, lod)
        # braided temple locks that frame the face
        for sgn, hj in ((1.0, hl_i), (-1.0, hr_i)):
            pts, rads, wg = [], [], []
            n = 7 if lod == 0 else 4
            for s in range(n):
                t = s / (n - 1)
                pts.append((sgn * (0.092 + 0.020 * math.sin(t * 3.1)), 1.575 - 0.42 * t, 0.060 - 0.050 * t + 0.012 * math.sin(t * 9.0)))
                rads.append(0.017 * (1.0 - 0.6 * t))
                wg.append((hj, head_i, min(1.0, t * 1.4), 1.0 - min(1.0, t * 1.4)))
            mb.add_tube(pts, rads, 6, uv_v_span=(0.1, 0.9), weights=wg, cap_end=True)
        return mb
    mb = bc.MeshBuilder()
    if char_id == "zaelith":
        bc._build_anime_skullcap_and_bangs(mb, bi, lod, bang_style="parted", cheek_len=0.27)
        length, flare, swirl_k, n_str = 0.80, 0.17, 0.010, 11
    else:
        bc._build_anime_skullcap_and_bangs(mb, bi, lod, bang_style="swept", cheek_len=0.24)
        length, flare, swirl_k, n_str = 0.82, 0.27, 0.036, 12
    n_strands = n_str if lod == 0 else 6
    steps = 12 if lod == 0 else 6
    for k in range(n_strands):
        frac = (k / float(max(1, n_strands - 1))) * 2.0 - 1.0
        ang = math.pi + frac * 1.18
        pts, wids, wgts = [], [], []
        for s in range(steps):
            ts = s / float(steps - 1)
            swirl = swirl_k * math.sin(ts * math.pi * 2.6 + frac * 1.7)
            drape = 0.098 + flare * 0.66 * (ts ** 1.15) * math.sin(min(1.0, ts * 1.10) * math.pi * 0.65)
            px = math.sin(ang) * drape + swirl
            py = 1.608 - length * (ts * (1.0 - 0.09 * abs(frac)))
            pz = -0.018 + math.cos(ang) * 0.114 - 0.074 * math.sin(ts * math.pi * 0.75) - 0.040 * ts
            pts.append((px, py, pz))
            wids.append(0.045 * (0.90 + 0.22 * math.sin(ts * math.pi)) * (1.0 - 0.82 * (ts ** 1.7)))
            wgts.append(_hair_chain(ts, pt1, pt2, pt3, pt4, head_i))
        mb.add_ribbon(pts, wids, thick=0.011, uv_u=(0.0, 1.0), uv_v=(0.05, 0.96), weights=wgts, normal_hint=(0.0, 0.0, -1.0))
    # long face-framing locks falling over the chest
    for sgn, hj in ((1.0, hl_i), (-1.0, hr_i)):
        pts, wids, wgts = [], [], []
        n = 8 if lod == 0 else 4
        for s in range(n):
            t = s / (n - 1)
            pts.append((sgn * (0.104 + 0.014 * math.sin(t * math.pi)), 1.560 - 0.50 * t, 0.082 + 0.030 * math.sin(t * math.pi * 0.9)))
            wids.append(0.026 * (1.0 - 0.80 * t ** 1.4))
            wgts.append((hj, head_i, min(1.0, t * 1.5), 1.0 - min(1.0, t * 1.5)))
        mb.add_ribbon(pts, wids, thick=0.010, uv_u=(0.0, 1.0), uv_v=(0.05, 0.96), weights=wgts, normal_hint=(0.0, 0.0, 1.0))
    return mb


# ----------------------------------------------------------------------------------------- skirts
def ext_skirt(char_id, skirt_mb, add_pleated_cone, add_lace_band):
    tau = math.tau
    if char_id == "zaelith":
        add_pleated_cone(skirt_mb, 0.955, 0.600, 0.130, 0.106, 0.300, 0.268, pleat_freq=11, pleat_amp=0.018,
                         ang_start=0.10, ang_end=tau - 0.85, bell_pow=0.90)
        add_pleated_cone(skirt_mb, 0.950, 0.220, 0.138, 0.112, 0.250, 0.330, pleat_freq=7, pleat_amp=0.014,
                         ang_start=math.pi - 0.95, ang_end=math.pi + 0.95, uv_u_rep=0.7, bell_pow=0.95)
        add_lace_band(0.616, 0.560, 0.292, 0.262, 0.312, 0.280, ang_start=0.10, ang_end=tau - 0.85, uv_rep=7.0)
    elif char_id == "marazel":
        add_pleated_cone(skirt_mb, 0.955, 0.165, 0.138, 0.112, 0.405, 0.372, pleat_freq=13, pleat_amp=0.020,
                         ang_start=0.42, ang_end=tau - 0.42, bell_pow=0.88)
        add_pleated_cone(skirt_mb, 0.950, 0.560, 0.142, 0.118, 0.248, 0.232, pleat_freq=9, pleat_amp=0.012,
                         ang_start=-0.62, ang_end=0.62, uv_u_rep=0.45, bell_pow=0.92)
        add_lace_band(0.182, 0.128, 0.392, 0.362, 0.418, 0.388, ang_start=0.42, ang_end=tau - 0.42, uv_rep=7.0)
    elif char_id == "caelithe":
        add_pleated_cone(skirt_mb, 0.955, 0.420, 0.136, 0.110, 0.335, 0.300, pleat_freq=10, pleat_amp=0.014,
                         ang_start=0.46, ang_end=tau - 0.46, bell_pow=0.90)
        add_lace_band(0.436, 0.386, 0.326, 0.292, 0.346, 0.310, ang_start=0.46, ang_end=tau - 0.46, uv_rep=6.0)


# ----------------------------------------------------------------------------------------- accessories
# Accessory texture bands (v): 0.00-0.25 skin, 0.25-0.50 gold, 0.50-0.75 primary cloth, 0.75-1.00 secondary
V_SKIN, V_GOLD, V_MAIN, V_ALT = (0.04, 0.22), (0.29, 0.46), (0.54, 0.71), (0.79, 0.96)


def _ears(mb, bi, lod, length, tilt, droop=0.0):
    head_i = bi["Head"]
    for sgn in (1.0, -1.0):
        pts = [(sgn * 0.084, 1.545, -0.004),
               (sgn * (0.108 + 0.040 * length), 1.552 + 0.012 * tilt, -0.014 - 0.012 * length),
               (sgn * (0.140 + 0.095 * length), 1.572 + 0.050 * tilt - droop, -0.026 - 0.030 * length),
               (sgn * (0.168 + 0.140 * length), 1.600 + 0.092 * tilt - droop, -0.040 - 0.052 * length)]
        rads = [0.026, 0.024, 0.017, 0.0045]
        mb.add_tube(pts, rads, 8 if lod == 0 else 5, uv_v_span=V_SKIN, weights=[(head_i, head_i, 1.0, 0.0)] * 4,
                    rx_scale=0.52, rz_scale=1.0, cap_end=True)


def _double_sided(mb, rings):
    mb.add_grid(rings, wrap_u=False, flip=False)
    mb.add_grid(rings, wrap_u=False, flip=True)


def _panel(mb, bi, bc, x0, x1, y_top, y_bot, z_top, z_bot, ang, v_span, lod, sway=0.0):
    """Hanging cloth panel (double sided) weighted to the skirt ring bones."""
    nu = 5 if lod == 0 else 3
    nv = 6 if lod == 0 else 3
    rings = []
    for iv in range(nv + 1):
        tv = iv / nv
        y = y_top + (y_bot - y_top) * tv
        z = z_top + (z_bot - z_top) * tv
        row = []
        for iu in range(nu + 1):
            tu = iu / nu
            x = x0 + (x1 - x0) * tu + sway * tv * tv
            j0, j1, w0, w1 = bc._skirt_bone_weight(ang, tv * 0.9, bi)
            row.append(((x, y + 0.012 * math.sin(tu * math.pi * 2) * tv, z + 0.008 * math.sin(tu * math.pi * 3) * tv),
                        (tu, v_span[0] + (v_span[1] - v_span[0]) * tv), j0, j1, w0, w1))
        rings.append(row)
    _double_sided(mb, rings)


def _cone_panel(mb, bi, bc, ang, half_ang, y_top, y_bot, taper, v_span, lod, sway=0.0, r_top=0.140, r_hem=0.312, y_hem=0.600):
    """v0.00.0.16: swallowtail cloth tassel that hugs the skirt cone (instead of a flat slab standing off the hip).

    Radius follows the skirt bell down to its hem, then falls almost vertically; the angular width tapers to a point and
    the strip bows outwards slightly, so the silhouette reads as hanging cloth from every side.  Double sided, weighted
    to the skirt ring bones like the skirt itself.
    """
    nu = 4 if lod == 0 else 2
    nv = 9 if lod == 0 else 4
    rings = []
    for iv in range(nv + 1):
        tv = iv / nv
        y = y_top + (y_bot - y_top) * tv
        if y >= y_hem:
            k = (y_top - y) / max(1e-4, y_top - y_hem)
            r = r_top + (r_hem - r_top) * (k ** 0.90) + 0.018
        else:
            r = r_hem + 0.018 + 0.030 * (y_hem - y) + sway * tv * tv
        ha = half_ang * (1.0 - 0.88 * tv ** 1.35)
        bow = 0.010 * math.sin(tv * math.pi)
        row = []
        for iu in range(nu + 1):
            tu = iu / nu
            a = ang + (tu * 2.0 - 1.0) * ha
            edge = 1.0 - abs(tu * 2.0 - 1.0)             # centre of the strip stands a little proud of the edges
            rr = r + bow + 0.006 * edge
            j0, j1, w0, w1 = bc._skirt_bone_weight(ang, min(0.9, tv * 0.9 + (0.0 if y >= y_hem else 0.1)), bi)
            row.append(((math.sin(a) * rr, y, math.cos(a) * rr), (tu, v_span[0] + (v_span[1] - v_span[0]) * tv), j0, j1, w0, w1))
        rings.append(row)
    _double_sided(mb, rings)


def ext_accessories(bc, char_id, bi, lod):
    mb = bc.MeshBuilder()
    head_i, neck_i = bi["Head"], bi["Neck"]
    sp2_i, sp1_i, hips_i = bi["Spine2"], bi["Spine1"], bi["Hips"]
    segs = 16 if lod == 0 else 10
    if char_id == "zaelith":
        _ears(mb, bi, lod, length=1.0, tilt=1.0)
        mb.add_torus((0.0, 1.640, -0.004), 0.123, 0.0055, segs + 6, 5, head_i, uv_v_span=V_GOLD)   # circlet
        mb.add_tube([(0.0, 1.640, 0.120), (0.0, 1.598, 0.128), (0.0, 1.586, 0.130)], [0.0075, 0.012, 0.0045], 6,
                    uv_v_span=V_ALT, weights=[(head_i, head_i, 1.0, 0.0)] * 3, cap_end=True)       # drop gem
        mb.add_torus((0.0, 1.402, -0.005), 0.042, 0.0070, segs, 6, neck_i, uv_v_span=V_GOLD)        # collar
        # cross-body sash from left shoulder to right hip
        pts, wids, wg = [], [], []
        n = 9 if lod == 0 else 5
        for s in range(n):
            t = s / (n - 1)
            pts.append((0.085 - 0.215 * t, 1.325 - 0.340 * t, 0.136 - 0.012 * t))
            wids.append(0.020)
            wg.append((sp2_i, sp1_i, 1.0 - t, t) if t < 0.99 else (sp1_i, sp1_i, 1.0, 0.0))
        mb.add_ribbon(pts, wids, thick=0.012, uv_u=(0.0, 1.0), uv_v=V_GOLD, weights=wg, normal_hint=(0.0, 0.0, 1.0))
        # asymmetric swallowtail tassels: a long violet one on the left hip, a shorter ink one on the right
        _cone_panel(mb, bi, bc, 1.15, 0.20, 0.948, 0.300, 0.9, V_MAIN, lod, sway=0.010)
        _cone_panel(mb, bi, bc, -2.05, 0.17, 0.948, 0.470, 0.9, V_ALT, lod, sway=-0.008)
    elif char_id == "marazel":
        # tilted wide brim willow hat
        hat = []
        rings_n = 5 if lod == 0 else 3
        nu = 26 if lod == 0 else 14
        for ir in range(rings_n + 1):
            tr = ir / rings_n
            row = []
            for iu in range(nu + 1):
                a = iu / nu * math.tau
                rr = 0.100 + 0.215 * tr
                droop = 0.040 * tr ** 1.6 * (1.0 + 0.55 * math.cos(a - 0.9))
                wave = 0.008 * math.sin(a * 5.0) * tr
                y = 1.662 - droop + wave + 0.016 * math.cos(a + 0.4) * tr
                row.append(((math.sin(a) * rr * 1.04, y, -0.010 + math.cos(a) * rr * 0.98), (iu / nu, V_ALT[0] + (V_ALT[1] - V_ALT[0]) * tr),
                            head_i, head_i, 1.0, 0.0))
            hat.append(row)
        _double_sided(mb, hat)
        # crown cone with a gentle bend + leather band
        cp = [(0.0, 1.658, -0.010), (0.004, 1.704, -0.012), (0.014, 1.760, -0.018), (0.034, 1.822, -0.030), (0.062, 1.872, -0.046)]
        cr = [0.108, 0.098, 0.082, 0.056, 0.020]
        mb.add_tube(cp, cr, 14 if lod == 0 else 8, uv_v_span=V_ALT, weights=[(head_i, head_i, 1.0, 0.0)] * 5, cap_end=True)
        mb.add_torus((0.0, 1.690, -0.012), 0.103, 0.0085, 20 if lod == 0 else 12, 5, head_i, uv_v_span=V_GOLD)
        # leaf-scalloped mantle
        cu = 22 if lod == 0 else 12
        rings = []
        for iv in range(4):
            tv = iv / 3.0
            row = []
            for iu in range(cu + 1):
                tu = iu / cu
                ang = 0.50 + tu * (math.tau - 1.0)
                leaf = 0.030 * (1.0 - abs(math.sin(tu * math.pi * 7.0))) * tv
                rad_x = 0.108 + 0.120 * tv
                rad_z = 0.098 + 0.098 * tv
                row.append(((math.sin(ang) * rad_x, 1.352 - 0.070 * tv - leaf, -0.012 + math.cos(ang) * rad_z),
                            (tu, V_MAIN[0] + (V_MAIN[1] - V_MAIN[0]) * tv), sp2_i, neck_i, 0.78, 0.22))
            rings.append(row)
        _double_sided(mb, rings)
        # hip pouch on a cord
        mb.add_tube([(0.128, 0.985, 0.060), (0.136, 0.930, 0.066), (0.140, 0.860, 0.070), (0.138, 0.808, 0.068)], [0.006, 0.020, 0.036, 0.028], 8,
                    uv_v_span=V_GOLD, weights=[(bi["Skirt_FL"], hips_i, 0.9, 0.1)] * 4, cap_end=True)
    elif char_id == "caelithe":
        _ears(mb, bi, lod, length=0.72, tilt=0.55, droop=0.004)
        mb.add_torus((0.0, 1.636, -0.004), 0.123, 0.0050, segs + 6, 5, head_i, uv_v_span=V_GOLD)   # laurel ring
        for sgn in (1.0, -1.0):
            for i in range(4):
                a = math.radians(24 + 17 * i)
                lx, lz = sgn * math.sin(a) * 0.126, -0.004 + math.cos(a) * 0.126
                mb.add_tube([(lx, 1.638, lz), (lx * 1.10, 1.668 + 0.004 * i, lz * 1.05 + 0.002)], [0.008, 0.002], 5,
                            uv_v_span=V_GOLD, weights=[(head_i, head_i, 1.0, 0.0)] * 2, cap_end=True)
        mb.add_torus((0.0, 1.398, -0.005), 0.046, 0.0085, segs, 6, neck_i, uv_v_span=V_GOLD)        # gorget
        # lamed pauldrons - large on the left (spear guard), compact on the right
        clav = {1.0: (bi["L_Clavicle"], bi["L_UpperArm"]), -1.0: (bi["R_Clavicle"], bi["R_UpperArm"])}
        for sgn, k in ((1.0, 1.0), (-1.0, 0.82)):
            cj, uj = clav[sgn]
            for i in range(3):
                x0, x1 = 0.118 + 0.026 * i, 0.176 + 0.030 * i
                r0 = (0.062 + 0.007 * i) * k
                pts = [(sgn * x0, 1.347 + 0.004 * i, -0.012), (sgn * x1, 1.343 + 0.004 * i, -0.013)]
                mb.add_tube(pts, [r0 * 0.94, r0], 14 if lod == 0 else 8, uv_v_span=V_GOLD if i == 2 else V_ALT,
                            weights=[(uj, cj, 0.6 + 0.2 * i, 0.4 - 0.2 * i)] * 2, rx_scale=0.80, rz_scale=1.0)
        # tabard front/back panels
        _panel(mb, bi, bc, -0.070, 0.070, 1.000, 0.340, 0.128, 0.150, 0.0, V_MAIN, lod, sway=0.0)
        _panel(mb, bi, bc, -0.074, 0.074, 1.000, 0.380, -0.140, -0.160, math.pi, V_MAIN, lod, sway=0.0)
    return mb


# ----------------------------------------------------------------------------------------- textures
def ext_textures(ct, char_id, out_dir):
    sz = 1024
    u, v = ct._grid(sz)
    p = lambda s: os.path.join(out_dir, f"{char_id}_{s}.png")
    rgb = lambda r, g, b: np.array([r, g, b], dtype=np.float32)
    full = lambda c: np.ones((sz, sz, 3), dtype=np.float32) * c
    sel = lambda m, a, b: np.where(m[..., None], a, b)
    band = lambda lo, hi: (v >= lo) & (v < hi)
    shade = lambda k: (1.0 - k + k * np.cos((u - 0.5) * math.tau))[..., None]

    if char_id == "zaelith":
        SK, SH = (0.50, 0.37, 0.43), (0.32, 0.21, 0.30)
        ink, vio, gold = rgb(0.06, 0.05, 0.12), rgb(0.20, 0.17, 0.46), rgb(0.88, 0.68, 0.30)
        ct.paint_anime_head_texture(p("head"), skin_rgb=SK, skin_shadow_rgb=SH, blush_rgb=(0.70, 0.42, 0.56),
                                    iris_rgb=(0.42, 0.46, 1.00), iris_hi_rgb=(0.82, 0.88, 1.00), iris_deep_rgb=(0.12, 0.10, 0.50),
                                    brow_rgb=(0.84, 0.84, 0.94), lash_rgb=(0.82, 0.82, 0.92), lip_rgb=(0.52, 0.22, 0.42), eye_style="sharp")
        ct.paint_anime_hair_texture(p("hair"), root_rgb=(0.52, 0.52, 0.68), mid_rgb=(0.82, 0.83, 0.94), tip_rgb=(0.97, 0.97, 1.0),
                                    sheen_rgb=(0.78, 0.82, 1.0), strand_freq=13.0)
        body = ct._soft_skin_decollete(u, v, SK, SH)
        front = np.abs(u - 0.5) < 0.30
        halter = (v > 0.26 - 0.05 * np.cos(np.clip((u - 0.5) / 0.2, -1, 1) * math.pi)) | (~front & (v > 0.18))
        body = sel(halter, full(ink), body)
        body = sel(halter & (np.abs(((u - 0.5) * 9.0 + v * 7.0) % 1.0 - 0.5) < 0.06), full(vio), body)
        body = sel(np.abs(v - 0.62) < 0.012, full(gold), body)
        body = sel((~halter) & (np.abs(v - 0.085) < 0.010), full(gold), body)
        ct._save_rgb(body, p("body"))
        pl = 0.84 + 0.16 * np.cos(u * math.tau * 11.0)
        skirt = full(ink) * pl[..., None]
        skirt = sel(v > 0.5, full(vio) * pl[..., None] * 0.9 + full(ink) * 0.1, skirt)
        skirt = sel(v > 0.92, full(gold), skirt)
        ct._save_rgb(skirt, p("skirt"))
        ct.paint_lace_texture(p("lace"), (0.16, 0.14, 0.34), (0.88, 0.68, 0.30), style="frost")
        arm = full(ink)
        arm = sel(band(0.60, 0.68), full(gold), arm)
        arm = sel(band(0.68, 0.78), full(vio), arm)
        arm = sel(v >= 0.78, full(rgb(*SK)), arm)
        ct._save_rgb(arm, p("arm"))
        legs = full(ink) * shade(0.12)
        legs = sel(band(0.0, 0.05), full(gold), legs)
        legs = sel(band(0.12, 0.17), full(vio), legs)
        ct._save_rgb(legs, p("legs"))
        boots = full(rgb(0.09, 0.07, 0.15)) * shade(0.12)
        boots = sel(v < 0.07, full(gold), boots)
        boots = sel(band(0.66, 0.72), full(gold), boots)
        ct._save_rgb(boots, p("boots"))
        acc = sel(v < 0.25, full(rgb(*SK)), sel(v < 0.5, full(gold), sel(v < 0.75, full(vio), full(rgb(0.50, 0.55, 1.0)))))
        ct._save_rgb(acc, p("accessories"))

    elif char_id == "marazel":
        SK, SH = (0.82, 0.62, 0.50), (0.68, 0.44, 0.38)
        moss, deep, leather, cream, gold = rgb(0.16, 0.38, 0.22), rgb(0.07, 0.20, 0.15), rgb(0.40, 0.25, 0.14), rgb(0.90, 0.84, 0.66), rgb(0.88, 0.68, 0.30)
        ct.paint_anime_head_texture(p("head"), skin_rgb=SK, skin_shadow_rgb=SH, blush_rgb=(0.96, 0.58, 0.52),
                                    iris_rgb=(0.40, 0.84, 0.22), iris_hi_rgb=(0.86, 1.0, 0.60), iris_deep_rgb=(0.10, 0.36, 0.08),
                                    brow_rgb=(0.50, 0.22, 0.10), lash_rgb=(0.20, 0.09, 0.06), lip_rgb=(0.82, 0.38, 0.34), eye_style="bright")
        ct.paint_anime_hair_texture(p("hair"), root_rgb=(0.42, 0.14, 0.07), mid_rgb=(0.72, 0.30, 0.13), tip_rgb=(0.95, 0.56, 0.24),
                                    sheen_rgb=(1.0, 0.82, 0.55), strand_freq=12.0)
        body = ct._soft_skin_decollete(u, v, SK, SH)
        body = sel((v < 0.22) & (np.abs(u - 0.5) < 0.34), full(cream), body)
        vest = (v > 0.22) | (np.abs(u - 0.5) > 0.30)
        body = sel(vest, full(moss), body)
        body = sel(vest & (np.abs(u - 0.5) < 0.085) & (v > 0.24), full(deep), body)
        lace = (np.abs(((u - 0.5) * 10.0 + v * 9.0) % 1.0 - 0.5) < 0.07) | (np.abs((-(u - 0.5) * 10.0 + v * 9.0) % 1.0 - 0.5) < 0.07)
        body = sel(vest & (np.abs(u - 0.5) < 0.065) & (v > 0.26) & lace, full(leather), body)
        body = sel(vest & (np.abs(v - 0.24) < 0.008), full(gold), body)
        ct._save_rgb(body, p("body"))
        pl = 0.82 + 0.18 * np.cos(u * math.tau * 13.0)
        skirt = full(moss) * pl[..., None]
        skirt = sel(v > 0.55, full(deep) * pl[..., None] + full(moss) * 0.15, skirt)
        skirt = sel((v > 0.86) & (v < 0.92), full(gold), skirt)
        skirt = sel(v >= 0.92, full(leather), skirt)
        ct._save_rgb(skirt, p("skirt"))
        ct.paint_lace_texture(p("lace"), (0.34, 0.60, 0.26), (0.86, 0.66, 0.30), style="gothic")
        arm = full(cream)
        arm = sel(band(0.30, 0.66), full(moss), arm)
        arm = sel(band(0.66, 0.74), full(leather), arm)
        arm = sel(band(0.74, 0.78), full(gold), arm)
        arm = sel(v >= 0.78, full(rgb(*SK)), arm)
        ct._save_rgb(arm, p("arm"))
        ct._save_rgb(full(rgb(0.30, 0.20, 0.13)) * shade(0.12), p("legs"))
        boots = full(leather) * shade(0.12)
        boots = sel((v < 0.10) | band(0.70, 0.75), full(cream), boots)
        boots = sel(((u * 12.0) % 1.0 < 0.1) & band(0.15, 0.62), full(gold), boots)
        ct._save_rgb(boots, p("boots"))
        acc = sel(v < 0.25, full(rgb(*SK)), sel(v < 0.5, full(leather), sel(v < 0.75, full(moss), full(rgb(0.24, 0.16, 0.10)))))
        acc = sel(band(0.60, 0.64), full(gold), acc)
        ct._save_rgb(acc, p("accessories"))

    else:  # caelithe
        SK, SH = (0.88, 0.72, 0.62), (0.74, 0.54, 0.50)
        white, teal, gold, steel = rgb(0.92, 0.94, 0.92), rgb(0.08, 0.52, 0.58), rgb(0.92, 0.76, 0.36), rgb(0.72, 0.78, 0.82)
        ct.paint_anime_head_texture(p("head"), skin_rgb=SK, skin_shadow_rgb=SH, blush_rgb=(0.96, 0.62, 0.62),
                                    iris_rgb=(0.20, 0.84, 0.88), iris_hi_rgb=(0.78, 1.0, 1.0), iris_deep_rgb=(0.04, 0.30, 0.42),
                                    brow_rgb=(0.74, 0.58, 0.28), lash_rgb=(0.34, 0.24, 0.12), lip_rgb=(0.86, 0.46, 0.46), eye_style="balanced")
        ct.paint_anime_hair_texture(p("hair"), root_rgb=(0.66, 0.50, 0.20), mid_rgb=(0.92, 0.76, 0.38), tip_rgb=(1.0, 0.92, 0.62),
                                    sheen_rgb=(1.0, 0.97, 0.80), strand_freq=13.0)
        body = ct._soft_skin_decollete(u, v, SK, SH)
        plate = (v > 0.20) | (np.abs(u - 0.5) > 0.31)
        body = sel(plate, full(white), body)
        body = sel(plate & (v < 0.50), full(steel), body)
        body = sel(plate & (np.abs(v - 0.50) < 0.014), full(gold), body)
        body = sel(plate & (np.abs(u - 0.5) < 0.012) & (v > 0.5), full(teal), body)
        body = sel((v < 0.20) & (np.abs(v - 0.085) < 0.010), full(gold), body)
        ct._save_rgb(body, p("body"))
        pl = 0.88 + 0.12 * np.cos(u * math.tau * 10.0)
        skirt = full(white) * pl[..., None]
        skirt = sel(v > 0.78, full(teal) * pl[..., None], skirt)
        skirt = sel(band(0.74, 0.78), full(gold), skirt)
        ct._save_rgb(skirt, p("skirt"))
        ct.paint_lace_texture(p("lace"), (0.10, 0.46, 0.54), (0.92, 0.76, 0.36), style="gold_trim")
        arm = full(white)
        arm = sel(band(0.66, 0.72), full(gold), arm)
        arm = sel(band(0.72, 0.78), full(steel), arm)
        arm = sel(v >= 0.78, full(rgb(*SK)), arm)
        ct._save_rgb(arm, p("arm"))
        legs = full(rgb(0.86, 0.90, 0.90)) * shade(0.10)
        legs = sel(band(0.0, 0.06), full(teal), legs)
        ct._save_rgb(legs, p("legs"))
        boots = full(steel) * shade(0.12)
        boots = sel((v < 0.08) | band(0.66, 0.72), full(gold), boots)
        boots = sel(band(0.20, 0.60) & (np.abs(u - 0.5) < 0.02), full(teal), boots)
        ct._save_rgb(boots, p("boots"))
        acc = sel(v < 0.25, full(rgb(*SK)), sel(v < 0.5, full(gold), sel(v < 0.75, full(white), full(teal))))
        acc = sel((v >= 0.54) & (v < 0.71) & (np.abs(u - 0.5) < 0.09), full(teal), acc)
        acc = sel((v >= 0.54) & (v < 0.71) & (np.abs(np.abs(u - 0.5) - 0.12) < 0.012), full(gold), acc)
        ct._save_rgb(acc, p("accessories"))
