"""Sculpted 3D Anime Character Builder (LOD0/LOD1 .qbm + 63 textures) for Queen's Battleground.

Rebuilds ALL 7 fighters following a cohesive Japanese/East-Asian 3D anime aesthetic
(Project Diva F, Phantasy Star Online 2, Idolmaster Xbox 360, Koikatsu, Persona 3/4):
  - mireille  (35 bones, midnight-violet high ponytail, gothic sweetheart corset & steel knee-guards)
  - lisette   (35 bones, twin spiral mint drill-ponytails, Victorian maid apron & double-tiered frills)
  - isolde    (35 bones, multi-spire silver ice-crown, cascading azure hair, pauldrons, tassets & frost gown)
  - akane     (35 bones, curved crimson oni horns, platinum-cream hair, kimono sleeves, structured obi & flame robe)
  - seraphine (37 bones w/ Wing_L & Wing_R, silky sculpted 3D feathered angel wings, golden halo & paladin coat)
  - nyx       (35 bones, silver-white gothic doll hair, tilted beret, pleated lolita dress & striped stockings)
  - vesper    (35 bones, glossy obsidian bob, high crimson vampire collar, sweetheart corset & open bustle gown)

Every fighter's M_head includes custom Anime Ellipsoid Normal Transfer, 8 quantized 3D facial
morph targets (blink, happy_eyes, brow_angry, brow_pain, mouth_open, mouth_smile, mouth_smirk,
mouth_wince), and tagged iris_verts for live 2D eye-gaze tracking.
"""
import copy
import json
import math
import os
import struct
import sys
import zlib
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.anime_sculpt import (
    AnimeMeshBuilder,
    build_anime_arms,
    build_anime_body,
    build_anime_head,
    build_anime_legs_and_boots,
)
from tools.char_textures import generate_character_textures
from tools import fighters_ext
from engine.roster import CHARACTER_IDS as ROSTER_IDS
import tools.anime_sculpt as _anime_sculpt

MODELS_DIR = os.path.join(ROOT, "data", "models")
TEXTURES_DIR = os.path.join(ROOT, "data", "textures")

# Canonical 35-bone fighting rig (exact compatibility with engine/animations.py & character_motion.py)
BASE_BONES_35 = [
    {"name": "Root",       "parent": -1, "head": [0.0, 0.0, 0.0]},
    {"name": "Hips",       "parent":  0, "head": [0.0, 0.915, 0.0]},
    {"name": "Spine",      "parent":  1, "head": [0.0, 1.025, -0.004]},
    {"name": "Spine1",     "parent":  2, "head": [0.0, 1.150, -0.008]},
    {"name": "Spine2",     "parent":  3, "head": [0.0, 1.285, -0.010]},
    {"name": "Neck",       "parent":  4, "head": [0.0, 1.380, -0.006]},
    {"name": "Head",       "parent":  5, "head": [0.0, 1.452, -0.002]},
    {"name": "Ponytail_1", "parent":  6, "head": [0.0, 1.635, -0.078]},
    {"name": "Ponytail_2", "parent":  7, "head": [0.0, 1.615, -0.205]},
    {"name": "Ponytail_3", "parent":  8, "head": [0.0, 1.240, -0.255]},
    {"name": "Ponytail_4", "parent":  9, "head": [0.0, 0.840, -0.220]},
    {"name": "L_Clavicle", "parent":  4, "head": [0.038, 1.342, -0.006]},
    {"name": "L_UpperArm", "parent": 11, "head": [0.142, 1.334, -0.012]},
    {"name": "L_LowerArm", "parent": 12, "head": [0.382, 1.330, -0.014]},
    {"name": "L_Hand",     "parent": 13, "head": [0.600, 1.328, -0.010]},
    {"name": "R_Clavicle", "parent":  4, "head": [-0.038, 1.342, -0.006]},
    {"name": "R_UpperArm", "parent": 15, "head": [-0.142, 1.334, -0.012]},
    {"name": "R_LowerArm", "parent": 16, "head": [-0.382, 1.330, -0.014]},
    {"name": "R_Hand",     "parent": 17, "head": [-0.600, 1.328, -0.010]},
    {"name": "L_UpperLeg", "parent":  1, "head": [0.078, 0.880, 0.002]},
    {"name": "L_LowerLeg", "parent": 19, "head": [0.084, 0.480, 0.008]},
    {"name": "L_Foot",     "parent": 20, "head": [0.084, 0.108, -0.012]},
    {"name": "R_UpperLeg", "parent":  1, "head": [-0.078, 0.880, 0.002]},
    {"name": "R_LowerLeg", "parent": 22, "head": [-0.084, 0.480, 0.008]},
    {"name": "R_Foot",     "parent": 23, "head": [-0.084, 0.108, -0.012]},
    {"name": "Hair_L",     "parent":  6, "head": [0.056, 1.495, 0.045]},
    {"name": "Hair_R",     "parent":  6, "head": [-0.056, 1.495, 0.045]},
    {"name": "Skirt_F",    "parent":  1, "head": [0.0, 0.905, 0.095]},
    {"name": "Skirt_FL",   "parent":  1, "head": [0.095, 0.905, 0.068]},
    {"name": "Skirt_FR",   "parent":  1, "head": [-0.095, 0.905, 0.068]},
    {"name": "Skirt_B",    "parent":  1, "head": [0.0, 0.905, -0.105]},
    {"name": "Skirt_BL",   "parent":  1, "head": [0.095, 0.905, -0.072]},
    {"name": "Skirt_BR",   "parent":  1, "head": [-0.095, 0.905, -0.072]},
    {"name": "Ribbon_L",   "parent":  2, "head": [0.016, 0.975, -0.098]},
    {"name": "Ribbon_R",   "parent":  2, "head": [-0.016, 0.975, -0.098]},
]


class MeshBuilder(AnimeMeshBuilder):
    """Extended builder adding volumetric sculpted hair ribbons & torus primitives."""

    def add_ribbon(self, centers, widths, thick=0.008, uv_u=(0.0, 1.0), uv_v=(0.0, 1.0),
                   weights=None, normal_hint=(0.0, 0.0, 1.0)):
        n = len(centers)
        rings = []
        hx, hy, hz = normal_hint
        for i in range(n):
            cx, cy, cz = centers[i]
            if i == 0:
                tx, ty, tz = centers[1][0] - cx, centers[1][1] - cy, centers[1][2] - cz
            elif i == n - 1:
                tx, ty, tz = cx - centers[i - 1][0], cy - centers[i - 1][1], cz - centers[i - 1][2]
            else:
                tx = centers[i + 1][0] - centers[i - 1][0]
                ty = centers[i + 1][1] - centers[i - 1][1]
                tz = centers[i + 1][2] - centers[i - 1][2]
            tl = max(1e-6, math.sqrt(tx * tx + ty * ty + tz * tz))
            tx, ty, tz = tx / tl, ty / tl, tz / tl
            sx = ty * hz - tz * hy
            sy = tz * hx - tx * hz
            sz = tx * hy - ty * hx
            sl = max(1e-6, math.sqrt(sx * sx + sy * sy + sz * sz))
            sx, sy, sz = sx / sl, sy / sl, sz / sl
            nx = sy * tz - sz * ty
            ny = sz * tx - sx * tz
            nz = sx * ty - sy * tx
            w = widths[i]
            th = thick * (0.4 + 0.6 * math.sin(math.pi * (i / max(1, n - 1))))
            vv = uv_v[0] + (uv_v[1] - uv_v[0]) * (i / max(1, n - 1))
            j0, j1, w0, w1 = weights[i] if weights else (6, 6, 1.0, 0.0)
            u0, u1 = uv_u
            um = 0.5 * (u0 + u1)
            row = [
                ((cx - sx * w, cy - sy * w, cz - sz * w), (u0, vv), j0, j1, w0, w1),
                ((cx + nx * th, cy + ny * th, cz + nz * th), (um, vv), j0, j1, w0, w1),
                ((cx + sx * w, cy + sy * w, cz + sz * w), (u1, vv), j0, j1, w0, w1),
                ((cx - nx * th * 0.62, cy - ny * th * 0.62, cz - nz * th * 0.62), (um, vv), j0, j1, w0, w1),
                ((cx - sx * w, cy - sy * w, cz - sz * w), (u0, vv), j0, j1, w0, w1),
            ]
            rings.append(row)
        self.add_grid(rings, wrap_u=False, flip=False)

    def add_torus(self, center, major_r, minor_r, seg_maj, seg_min, j0, uv_v_span=(0.72, 0.98)):
        cx, cy, cz = center
        rings = []
        for i in range(seg_maj + 1):
            a = (i / float(seg_maj)) * math.tau
            ca, sa = math.cos(a), math.sin(a)
            row = []
            for k in range(seg_min + 1):
                b = (k / float(seg_min)) * math.tau
                cb, sb = math.cos(b), math.sin(b)
                r = major_r + minor_r * cb
                px = cx + r * ca
                py = cy + minor_r * sb
                pz = cz + r * sa
                uu = i / float(seg_maj)
                vv = uv_v_span[0] + (uv_v_span[1] - uv_v_span[0]) * (k / float(seg_min))
                row.append(((px, py, pz), (uu, vv), j0, j0, 1.0, 0.0))
            rings.append(row)
        self.add_grid(rings, wrap_u=False, flip=False)


HEM_FLARE = 0.078        # v0.00.0.19: relative radial amplitude of the flowing hem
HEM_LIFT = 0.030         # v0.00.0.19: hem height undulation (metres)


def _hem_phase(char_id):
    """Stable per-fighter phase (radians) of the hem undulation, so every skirt has its own silhouette."""
    return (sum((i + 1) * ord(c) for i, c in enumerate(char_id)) % 628) / 100.0


def _hem_flow(ang, ph):
    """Shared hem undulation (-1..1) so skirts and their lace trims move together."""
    return math.sin(ang * 3.0 + ph) * 0.62 + math.sin(ang * 5.0 - ph * 1.7) * 0.38


def _skirt_bone_weight(angle_rad, t_down, bi):
    """Smooth 6-bone skirt panel skinning around Hips (matches ClothAndHairSolver!)."""
    cands = [
        (bi["Skirt_F"], 0.0),
        (bi["Skirt_FL"], math.radians(52.0)),
        (bi["Skirt_FR"], math.radians(-52.0)),
        (bi["Skirt_BL"], math.radians(128.0)),
        (bi["Skirt_BR"], math.radians(-128.0)),
        (bi["Skirt_B"], math.pi),
    ]
    scored = []
    for bidx, ba in cands:
        d = abs(((angle_rad - ba + math.pi) % math.tau) - math.pi)
        scored.append((d, bidx))
    scored.sort(key=lambda x: x[0])
    d0, b0 = scored[0]
    d1, b1 = scored[1]
    if t_down < 0.16:
        hips = bi["Hips"]
        w_sk = t_down / 0.16
        return b0, hips, w_sk, 1.0 - w_sk
    w0 = max(0.05, 1.0 - d0 / max(1e-4, d0 + d1))
    w1 = 1.0 - w0
    return b0, b1, w0, w1


def _build_anime_skullcap_and_bangs(mb, bi, lod, bang_style="swept", cheek_len=0.22):
    """Plush sculpted anime hair volume & airy layered bangs framing the anime eyes & 3D brows cleanly!"""
    head_i = bi["Head"]
    hl_i, hr_i = bi["Hair_L"], bi["Hair_R"]

    # Plush anime hair cranium cap sitting cleanly around the new anime head (y_crown ~ 1.685)
    nu = 24 if lod == 0 else 14
    nv = 9 if lod == 0 else 6
    rings = []
    for iv in range(nv + 1):
        tv = iv / float(nv)
        phi = 0.06 + tv * 2.02
        row = []
        for iu in range(nu + 1):
            tu = iu / float(nu)
            theta = (tu - 0.5) * math.tau
            front_w = max(0.0, math.cos(theta))
            # Lift front hairline nicely above eyebrows (y ~ 1.595) while curving full & plush at temples/back!
            local_phi = phi * (1.0 - 0.43 * (front_w ** 1.25))
            rx = 0.106 * math.sin(local_phi)
            rz = 0.114 * math.sin(local_phi)
            ry = 0.118 * math.cos(local_phi)
            px = rx * math.sin(theta)
            py = 1.584 + ry
            pz = -0.008 + rz * math.cos(theta)
            row.append(((px, py, pz), (tu * 1.5, tv * 0.62), head_i, head_i, 1.0, 0.0))
        rings.append(row)
    mb.add_grid(rings, wrap_u=False, flip=True)

    # Lush sculpted overlapping Japanese anime bang clusters curving naturally around the forehead dome!
    n_bangs = 11 if lod == 0 else 6
    for k in range(n_bangs):
        frac = (k / float(max(1, n_bangs - 1))) * 2.0 - 1.0  # -1..+1
        if bang_style == "parted" and abs(frac) < 0.14:
            continue
        ang = frac * 0.88 + ((0.09 if frac > 0 else -0.09) if bang_style == "parted" else 0.0)
        # Tuck root smoothly 6mm beneath crown dome so bangs emerge silkenly with zero dark root stripes!
        y0 = 1.678 - 0.010 * (frac * frac)
        x0 = math.sin(ang) * 0.028
        z0 = 0.002 + math.cos(ang) * 0.032
        # Soft side framing longer at temples, wispy arch above eyes & eyebrows!
        side_t = abs(frac)
        if bang_style == "straight":
            len_b = 0.104 + 0.032 * (side_t ** 1.8)
        elif bang_style == "parted":
            len_b = 0.096 + 0.052 * (side_t ** 1.4)
        else:
            len_b = 0.102 + 0.036 * (side_t ** 1.6) + (0.008 if k % 2 == 0 else -0.005)

        pts, wids, wgts = [], [], []
        for s in range(6):
            ts = s / 5.0
            # Wrap smoothly around the curved forehead dome!
            r_dome = 0.108 + 0.011 * math.sin(ts * math.pi * 0.85)
            ang_s = ang + ((0.09 * frac * ts) if bang_style in ("swept", "parted") else (0.03 * frac * ts))
            bx = x0 * (1.0 - ts) + math.sin(ang_s) * r_dome * ts
            by = y0 - len_b * (ts ** 1.05)
            bz = z0 * (1.0 - ts) + (-0.004 + math.cos(ang_s) * r_dome) * ts + 0.010 * math.sin(ts * math.pi)
            pts.append((bx, by, bz))
            # Wider lush overlapping anime locks tapering cleanly into soft V-tips!
            wids.append(0.028 * (0.45 + 0.72 * math.sin(min(1.0, ts * 1.15) * math.pi * 0.65)) * (1.0 - 0.86 * (ts ** 1.9)))
            wgts.append((head_i, head_i, 1.0, 0.0))
        mb.add_ribbon(pts, wids, thick=0.008, uv_u=(0.15, 0.55), uv_v=(0.00, 0.58), weights=wgts, normal_hint=(math.sin(ang) * 0.5, 0.0, math.cos(ang)))

    # Graceful face-framing anime cheek locks hugging cheekbones & tapering past chin (Hair_L / Hair_R)
    for sgn, hb in ((1.0, hl_i), (-1.0, hr_i)):
        lock_specs = ((0.028, 0.086, cheek_len), (-0.004, 0.096, cheek_len + 0.045))
        for oi, (dz_o, dx_o, length) in enumerate(lock_specs):
            if lod == 1 and oi > 0:
                continue
            pts, wids, wgts = [], [], []
            for s in range(6):
                ts = s / 5.0
                # Gentle anime inward curve hugging the jawline!
                inward = -0.018 * (ts ** 1.4) + 0.014 * math.sin(ts * math.pi)
                px = sgn * (dx_o + inward)
                py = 1.592 - length * ts
                pz = dz_o + 0.014 * math.sin(ts * math.pi) + 0.008 * ts
                pts.append((px, py, pz))
                wids.append(0.025 * (1.0 - 0.74 * (ts ** 1.6)))
                wgts.append((hb, head_i, min(1.0, ts * 1.35), max(0.0, 1.0 - ts * 1.35)))
            mb.add_ribbon(pts, wids, thick=0.008, uv_u=(0.2, 0.65), uv_v=(0.08, 0.88), weights=wgts, normal_hint=(sgn * 0.65, 0.0, 0.76))


def _build_hair_base(char_id, bi, lod):
    """Build iconic layered anime hair silhouettes for all 7 fighters (zero clipping, zero moire)."""
    mb = MeshBuilder()
    head_i = bi["Head"]
    hl_i, hr_i = bi["Hair_L"], bi["Hair_R"]
    pt1, pt2, pt3, pt4 = bi["Ponytail_1"], bi["Ponytail_2"], bi["Ponytail_3"], bi["Ponytail_4"]

    if char_id == "mireille":
        _build_anime_skullcap_and_bangs(mb, bi, lod, bang_style="swept", cheek_len=0.25)
        # Sculpted high gathered ponytail crown + lush multi-lock cascading midnight-violet ponytail!
        n_locks = 7 if lod == 0 else 4
        steps = 11 if lod == 0 else 6
        for k in range(n_locks):
            ang = (k / float(n_locks)) * math.tau
            fan_x = math.cos(ang) * 0.048
            fan_z = math.sin(ang) * 0.036
            pts, wids, wgts = [], [], []
            for s in range(steps):
                ts = s / float(steps - 1)
                # Dramatic high ponytail fountain arch -> cascading waist-length swing!
                arch_y = 1.655 + 0.055 * math.sin(min(1.0, ts * 2.2) * math.pi * 0.5) - 0.76 * (ts ** 1.18)
                arch_z = -0.095 - 0.145 * math.sin(min(1.0, ts * 1.5) * math.pi * 0.5) - 0.045 * ts
                spread = 0.25 + 0.95 * math.sin(ts * math.pi * 0.75)
                px = fan_x * spread
                py = arch_y
                pz = arch_z + fan_z * spread * 0.65
                pts.append((px, py, pz))
                wids.append(0.036 * (0.75 + 0.35 * math.sin(ts * math.pi)) * (1.0 - 0.78 * (ts ** 1.7)))
                if ts < 0.20:
                    wgts.append((pt1, head_i, ts / 0.20, 1.0 - ts / 0.20))
                elif ts < 0.48:
                    wgts.append((pt2, pt1, (ts - 0.20) / 0.28, 1.0 - (ts - 0.20) / 0.28))
                elif ts < 0.78:
                    wgts.append((pt3, pt2, (ts - 0.48) / 0.30, 1.0 - (ts - 0.48) / 0.30))
                else:
                    wgts.append((pt4, pt3, (ts - 0.78) / 0.22, 1.0 - (ts - 0.78) / 0.22))
            mb.add_ribbon(pts, wids, thick=0.011, uv_u=(0.0, 1.0), uv_v=(0.06, 0.96), weights=wgts, normal_hint=(0.0, 0.0, -1.0))

    elif char_id == "lisette":
        _build_anime_skullcap_and_bangs(mb, bi, lod, bang_style="swept", cheek_len=0.22)
        # Cute bouncy curved pastel-mint ahoge cowlick on crown matching 1.png!
        ahoge = [(0.0, 1.692, 0.010), (0.018, 1.748, 0.016), (0.060, 1.756, 0.022), (0.088, 1.724, 0.018)]
        mb.add_tube(ahoge, [0.009, 0.008, 0.006, 0.002], 6, weights=[(head_i, head_i, 1.0, 0.0)] * 4, cap_end=True)

        # Lush voluminous coiled pastel-mint twin drill-ponytails!
        n_locks = 4 if lod == 0 else 2
        segs_t = 14 if lod == 0 else 8
        rad_segs = 8 if lod == 0 else 5
        for sgn, hb in ((1.0, hl_i), (-1.0, hr_i)):
            for li in range(n_locks):
                phase = (li / float(n_locks)) * math.tau
                spread_x = 0.044 * math.cos(phase)
                spread_z = 0.040 * math.sin(phase)
                pts, rads, wgts = [], [], []
                for s in range(segs_t):
                    ts = s / float(segs_t - 1)
                    arch_x = sgn * (0.108 + 0.095 * math.sin(min(1.0, ts * 1.45) * math.pi * 0.5) + 0.045 * ts)
                    curl_r = 0.026 * (0.35 + 0.65 * math.sin(ts * math.pi))
                    curl_ang = ts * math.tau * 2.4 + phase
                    px = arch_x + spread_x * (0.35 + 0.65 * ts) + curl_r * math.cos(curl_ang)
                    py = 1.622 + 0.028 * math.sin(ts * math.pi * 0.55) - 0.54 * ts
                    pz = -0.045 - 0.065 * ts + spread_z * (0.35 + 0.65 * ts) + curl_r * math.sin(curl_ang)
                    pts.append((px, py, pz))
                    rads.append(0.036 * (0.68 + 0.52 * math.sin(ts * math.pi)) * (1.0 - 0.68 * ts * ts))
                    if ts < 0.25:
                        wgts.append((hb, head_i, ts * 4.0, 1.0 - ts * 4.0))
                    elif ts < 0.65:
                        wgts.append((pt2, hb, (ts - 0.25) / 0.40, 1.0 - (ts - 0.25) / 0.40))
                    else:
                        wgts.append((pt3, pt2, (ts - 0.65) / 0.35, 1.0 - (ts - 0.65) / 0.35))
                mb.add_tube(pts, rads, rad_segs, uv_u_span=(0.0, 1.0), uv_v_span=(0.0, 1.0), weights=wgts, cap_end=True)

    elif char_id in ("isolde", "akane", "nyx"):
        bstyle = "parted" if char_id == "isolde" else "straight"
        _build_anime_skullcap_and_bangs(mb, bi, lod, bang_style=bstyle, cheek_len=0.25)
        n_strands = 11 if lod == 0 else 6
        steps = 11 if lod == 0 else 6
        length = 0.72 if char_id == "isolde" else (0.66 if char_id == "akane" else 0.64)
        flare_x = 0.22 if char_id == "isolde" else (0.19 if char_id == "akane" else 0.19)
        for k in range(n_strands):
            frac = (k / float(max(1, n_strands - 1))) * 2.0 - 1.0
            ang = math.pi + frac * 1.15
            pts, wids, wgts = [], [], []
            for s in range(steps):
                ts = s / float(steps - 1)
                swirl = 0.022 * math.sin(ts * math.pi * 1.5 + frac * 1.4) if char_id == "isolde" else 0.0
                drape = 0.096 + flare_x * 0.66 * (ts ** 1.15) * math.sin(min(1.0, ts * 1.10) * math.pi * 0.65)
                px = math.sin(ang) * drape + swirl
                py = 1.608 - length * (ts * (1.0 - 0.07 * abs(frac)))
                pz = -0.018 + math.cos(ang) * 0.114 - 0.072 * math.sin(ts * math.pi * 0.75) - 0.040 * ts
                pts.append((px, py, pz))
                wids.append(0.044 * (0.90 + 0.22 * math.sin(ts * math.pi)) * (1.0 - 0.82 * (ts ** 1.7)))
                if ts < 0.22:
                    wgts.append((pt1, head_i, ts / 0.22, 1.0 - ts / 0.22))
                elif ts < 0.55:
                    wgts.append((pt2, pt1, (ts - 0.22) / 0.33, 1.0 - (ts - 0.22) / 0.33))
                elif ts < 0.82:
                    wgts.append((pt3, pt2, (ts - 0.55) / 0.27, 1.0 - (ts - 0.55) / 0.27))
                else:
                    wgts.append((pt4, pt3, (ts - 0.82) / 0.18, 1.0 - (ts - 0.82) / 0.18))
            mb.add_ribbon(pts, wids, thick=0.011, uv_u=(0.0, 1.0), uv_v=(0.05, 0.96), weights=wgts, normal_hint=(0.0, 0.0, -1.0))

    elif char_id == "seraphine":
        _build_anime_skullcap_and_bangs(mb, bi, lod, bang_style="swept", cheek_len=0.22)
        n_strands = 11 if lod == 0 else 6
        steps = 8 if lod == 0 else 5
        for k in range(n_strands):
            frac = (k / float(max(1, n_strands - 1))) * 2.0 - 1.0
            ang = math.pi + frac * 1.35
            pts, wids, wgts = [], [], []
            for s in range(steps):
                ts = s / float(steps - 1)
                flare = 0.042 * (ts ** 1.25) * math.sin(ts * math.pi * 0.82)
                px = math.sin(ang) * (0.098 + flare)
                py = 1.586 - 0.245 * ts
                pz = -0.014 + math.cos(ang) * (0.114 + flare * 0.70)
                pts.append((px, py, pz))
                wids.append(0.036 * (1.0 - 0.84 * (ts ** 1.6)))
                wgts.append((pt1, head_i, min(1.0, ts * 1.2), max(0.0, 1.0 - ts * 1.2)))
            mb.add_ribbon(pts, wids, thick=0.011, uv_u=(0.0, 1.0), uv_v=(0.05, 0.94), weights=wgts, normal_hint=(0.0, 0.0, -1.0))

    elif char_id == "vesper":
        _build_anime_skullcap_and_bangs(mb, bi, lod, bang_style="parted", cheek_len=0.19)
        n_strands = 11 if lod == 0 else 6
        steps = 7 if lod == 0 else 5
        for k in range(n_strands):
            frac = (k / float(max(1, n_strands - 1))) * 2.0 - 1.0
            ang = math.pi + frac * 1.46
            pts, wids, wgts = [], [], []
            for s in range(steps):
                ts = s / float(steps - 1)
                bulge = 0.024 * math.sin(ts * math.pi) - 0.018 * (ts ** 2)
                px = math.sin(ang) * (0.104 + bulge)
                py = 1.584 - 0.188 * ts
                pz = -0.012 + math.cos(ang) * (0.110 + bulge)
                pts.append((px, py, pz))
                wids.append(0.034 * (1.0 - 0.82 * (ts ** 1.5)))
                wgts.append((head_i, head_i, 1.0, 0.0))
            mb.add_ribbon(pts, wids, thick=0.010, uv_u=(0.0, 1.0), uv_v=(0.05, 0.92), weights=wgts, normal_hint=(0.0, 0.0, -1.0))

    return mb


def build_hair(char_id, bi, lod):
    """Hair for every fighter; the v0.00.0.15 additions live in tools/fighters_ext.py."""
    if char_id in fighters_ext.EXT_IDS:
        return fighters_ext.ext_hair(sys.modules[__name__], char_id, bi, lod, _build_hair_base)
    return _build_hair_base(char_id, bi, lod)


def build_skirt_and_lace(char_id, bi, lod):
    """Build bespoke sculpted 3D pleated skirts, split royal gowns, paladin surcoats, bustle overskirts & lace hems."""
    skirt_mb = MeshBuilder()
    lace_mb = MeshBuilder()
    n_u = 44 if lod == 0 else 22
    n_v = 9 if lod == 0 else 5

    def add_pleated_cone(mb, y_top, y_bot, r_top_x, r_top_z, r_bot_x, r_bot_z,
                         pleat_freq=14, pleat_amp=0.018, ang_start=-math.pi, ang_end=math.pi,
                         uv_u_rep=2.0, bell_pow=0.88):
        rings = []
        for iv in range(n_v + 1):
            tv = iv / float(n_v)
            y = y_top + (y_bot - y_top) * tv
            t_bell = tv ** bell_pow
            rx = r_top_x + (r_bot_x - r_top_x) * t_bell
            rz = r_top_z + (r_bot_z - r_top_z) * t_bell
            row = []
            for iu in range(n_u + 1):
                tu = iu / float(n_u)
                ang = ang_start + (ang_end - ang_start) * tu
                pleat = math.cos(ang * pleat_freq) * pleat_amp * (0.2 + 0.8 * tv)
                # v0.00.0.19 flowing hem: layered low-frequency undulation (radius flare + hem height), growing towards the
                # hem, different phase per fighter, asymmetric front/back - a lived-in cloth silhouette instead of a cone
                hv = tv ** 2.1
                ph = _hem_phase(char_id)
                flow = _hem_flow(ang, ph)
                flare = 1.0 + HEM_FLARE * hv * flow
                swing = 0.5 + 0.5 * math.cos(ang - 0.35)              # the rear hem trails a little longer
                px = math.sin(ang) * (rx * flare + pleat)
                pz = -0.008 + math.cos(ang) * (rz * flare + pleat) - 0.012 * hv * (1.0 - swing)
                y_w = y + HEM_LIFT * (tv ** 3.0) * flow
                j0, j1, w0, w1 = _skirt_bone_weight(ang, tv, bi)
                row.append(((px, y_w, pz), (tu * uv_u_rep, 0.02 + 0.96 * tv), j0, j1, w0, w1))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=False)

    def add_lace_band(y_top, y_bot, r_top_x, r_top_z, r_bot_x, r_bot_z,
                      ang_start=-math.pi, ang_end=math.pi, uv_rep=6.0):
        rings = []
        lu = 36 if lod == 0 else 18
        for iv in range(3):
            tv = iv / 2.0
            y = y_top + (y_bot - y_top) * tv
            rx = r_top_x + (r_bot_x - r_top_x) * tv
            rz = r_top_z + (r_bot_z - r_top_z) * tv
            row = []
            for iu in range(lu + 1):
                tu = iu / float(lu)
                ang = ang_start + (ang_end - ang_start) * tu
                fl = _hem_flow(ang, _hem_phase(char_id))
                fk = 1.0 + HEM_FLARE * 0.95 * fl
                swing = 0.5 + 0.5 * math.cos(ang - 0.35)
                px = math.sin(ang) * rx * fk
                pz = -0.008 + math.cos(ang) * rz * fk - 0.012 * 0.95 * (1.0 - swing)
                j0, j1, w0, w1 = _skirt_bone_weight(ang, 1.0, bi)
                row.append(((px, y + HEM_LIFT * 0.95 * fl, pz), (tu * uv_rep, 0.03 + 0.94 * tv), j0, j1, w0, w1))
            rings.append(row)
        lace_mb.add_grid(rings, wrap_u=False, flip=False)

    if char_id == "mireille":
        add_pleated_cone(skirt_mb, 0.955, 0.675, 0.132, 0.106, 0.305, 0.275, pleat_freq=16, pleat_amp=0.022, bell_pow=0.84)
        add_lace_band(0.688, 0.625, 0.295, 0.268, 0.322, 0.294, uv_rep=7.0)
    elif char_id == "lisette":
        add_pleated_cone(skirt_mb, 0.955, 0.560, 0.135, 0.110, 0.375, 0.345, pleat_freq=18, pleat_amp=0.022, bell_pow=0.80)
        add_lace_band(0.575, 0.505, 0.365, 0.335, 0.398, 0.365, uv_rep=8.0)
        add_lace_band(0.675, 0.620, 0.315, 0.290, 0.345, 0.315, uv_rep=7.0)
    elif char_id == "isolde":
        add_pleated_cone(skirt_mb, 0.950, 0.125, 0.140, 0.112, 0.375, 0.340,
                         pleat_freq=12, pleat_amp=0.016, ang_start=0.22, ang_end=math.tau - 0.22, bell_pow=0.92)
        add_pleated_cone(skirt_mb, 0.950, 0.112, 0.148, 0.128, 0.348, 0.342,
                         pleat_freq=3, pleat_amp=0.006, ang_start=-0.36, ang_end=0.36, uv_u_rep=0.35, bell_pow=0.92)
        add_lace_band(0.148, 0.088, 0.365, 0.335, 0.382, 0.350, ang_start=0.22, ang_end=math.tau - 0.22, uv_rep=6.0)
    elif char_id == "akane":
        add_pleated_cone(skirt_mb, 0.945, 0.215, 0.142, 0.115, 0.385, 0.355, pleat_freq=12, pleat_amp=0.020, bell_pow=0.90)
        add_lace_band(0.232, 0.182, 0.378, 0.348, 0.395, 0.365, uv_rep=7.0)
    elif char_id == "seraphine":
        add_pleated_cone(skirt_mb, 0.955, 0.255, 0.138, 0.114, 0.355, 0.320,
                         pleat_freq=8, pleat_amp=0.014, ang_start=0.52, ang_end=math.tau - 0.52, bell_pow=0.90)
        add_lace_band(0.275, 0.222, 0.348, 0.315, 0.362, 0.328, ang_start=0.52, ang_end=math.tau - 0.52, uv_rep=6.0)
    elif char_id == "nyx":
        add_pleated_cone(skirt_mb, 0.955, 0.560, 0.132, 0.108, 0.335, 0.305, pleat_freq=18, pleat_amp=0.021, bell_pow=0.84)
        add_lace_band(0.578, 0.520, 0.328, 0.298, 0.350, 0.318, uv_rep=7.0)
    elif char_id == "vesper":
        add_pleated_cone(skirt_mb, 0.955, 0.565, 0.132, 0.106, 0.285, 0.258, pleat_freq=14, pleat_amp=0.016, bell_pow=0.85)
        add_pleated_cone(skirt_mb, 0.960, 0.175, 0.146, 0.122, 0.435, 0.405,
                         pleat_freq=10, pleat_amp=0.022, ang_start=0.56, ang_end=math.tau - 0.56, bell_pow=0.90)
        add_lace_band(0.578, 0.522, 0.280, 0.252, 0.298, 0.268, uv_rep=6.0)
        add_lace_band(0.200, 0.135, 0.422, 0.392, 0.448, 0.418, ang_start=0.56, ang_end=math.tau - 0.56, uv_rep=6.0)
    elif char_id in fighters_ext.EXT_IDS:
        fighters_ext.ext_skirt(char_id, skirt_mb, add_pleated_cone, add_lace_band)

    return skirt_mb, lace_mb


def _build_accessories_base(char_id, bi, lod):
    """Build signature sculpted 3D accessories per character (zero rubber-tire belts, silky feathered wings!)."""
    mb = MeshBuilder()
    head_i = bi["Head"]
    neck_i = bi["Neck"]
    sp_i, sp1_i, sp2_i, hips_i = bi["Spine"], bi["Spine1"], bi["Spine2"], bi["Hips"]
    rl_i, rr_i = bi["Ribbon_L"], bi["Ribbon_R"]

    if char_id == "mireille":
        # 1. Gothic ruby choker around slender neck
        mb.add_torus((0.0, 1.404, -0.005), 0.043, 0.0065, 16 if lod == 0 else 10, 6, neck_i, uv_v_span=(0.43, 0.53))
        # 2. Twin trailing crimson back-corset ribbons weighted to Ribbon_L & Ribbon_R!
        for sgn, rb in ((1.0, rl_i), (-1.0, rr_i)):
            pts, wids, wgts = [], [], []
            for s in range(6):
                ts = s / 5.0
                px = sgn * (0.022 + 0.048 * ts)
                py = 0.985 - 0.34 * ts
                pz = -0.105 - 0.065 * ts - 0.020 * math.sin(ts * math.pi)
                pts.append((px, py, pz))
                wids.append(0.024 * (1.0 - 0.25 * ts))
                wgts.append((rb, sp_i, min(1.0, ts * 1.4), max(0.0, 1.0 - ts * 1.4)))
            mb.add_ribbon(pts, wids, thick=0.004, uv_u=(0.1, 0.9), uv_v=(0.60, 0.94), weights=wgts, normal_hint=(0.0, 0.0, -1.0))
        # 3. Sculpted beveled Gothic steel diamond knee-guards (L_LowerLeg / R_LowerLeg)!
        for sgn, llb in ((1.0, bi["L_LowerLeg"]), (-1.0, bi["R_LowerLeg"])):
            cx = sgn * 0.084
            # Diamond shield plate sitting cleanly over front knee
            r_top = [((cx - 0.014, 0.548, 0.055), (0.3, 0.08), llb, llb, 1.0, 0.0),
                     ((cx,         0.556, 0.062), (0.5, 0.05), llb, llb, 1.0, 0.0),
                     ((cx + 0.014, 0.548, 0.055), (0.7, 0.08), llb, llb, 1.0, 0.0)]
            r_mid = [((cx - 0.044, 0.478, 0.056), (0.1, 0.22), llb, llb, 1.0, 0.0),
                     ((cx,         0.480, 0.078), (0.5, 0.22), llb, llb, 1.0, 0.0),
                     ((cx + 0.044, 0.478, 0.056), (0.9, 0.22), llb, llb, 1.0, 0.0)]
            r_bot = [((cx - 0.016, 0.398, 0.048), (0.3, 0.36), llb, llb, 1.0, 0.0),
                     ((cx,         0.382, 0.058), (0.5, 0.38), llb, llb, 1.0, 0.0),
                     ((cx + 0.016, 0.398, 0.048), (0.7, 0.36), llb, llb, 1.0, 0.0)]
            mb.add_grid([r_top, r_mid, r_bot], wrap_u=False, flip=True)
        # 4. Crimson ponytail satin bow at crown base
        for sgn in (-1.0, 1.0):
            pts = [(0.0, 1.655, -0.095), (sgn * 0.042, 1.675, -0.112), (sgn * 0.062, 1.648, -0.118)]
            mb.add_ribbon(pts, [0.014, 0.024, 0.010], thick=0.006, uv_u=(0.1, 0.9), uv_v=(0.62, 0.90),
                          weights=[(head_i, head_i, 1.0, 0.0)] * 3, normal_hint=(0.0, 0.3, -0.95))

    elif char_id == "lisette":
        # 1. Sculpted white Victorian maid front apron curving cleanly over pleated skirt!
        au = 14 if lod == 0 else 8
        av = 8 if lod == 0 else 5
        rings = []
        for iv in range(av + 1):
            tv = iv / float(av)
            y = 0.952 - 0.355 * tv
            t_b = tv ** 0.85
            rx = 0.154 + 0.242 * t_b
            rz = 0.138 + 0.248 * t_b
            row = []
            for iu in range(au + 1):
                tu = iu / float(au)
                ang = (tu - 0.5) * 1.18
                arch = math.cos((tu - 0.5) * math.pi)
                y_l = y + (1.0 - arch) * 0.048 * tv
                px = math.sin(ang) * rx
                pz = -0.004 + math.cos(ang) * rz
                j0, j1, w0, w1 = _skirt_bone_weight(ang, tv, bi)
                row.append(((px, y_l, pz), (tu, 0.04 + 0.46 * tv), j0, j1, w0, w1))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=False)
        # 2. Cute black Victorian chest bow
        for sgn in (-1.0, 1.0):
            pts = [(0.0, 1.318, 0.098), (sgn * 0.032, 1.326, 0.106), (sgn * 0.048, 1.312, 0.104)]
            mb.add_ribbon(pts, [0.012, 0.020, 0.008], thick=0.006, uv_u=(0.1, 0.9), uv_v=(0.60, 0.76),
                          weights=[(sp2_i, sp2_i, 1.0, 0.0)] * 3, normal_hint=(0.0, 0.0, 1.0))
        # 3. Gold twin-tail hair clasps
        for sgn in (-1.0, 1.0):
            mb.add_torus((sgn * 0.102, 1.615, -0.036), 0.024, 0.006, 10, 5, head_i, uv_v_span=(0.82, 0.96))

    elif char_id == "isolde":
        # 1. Multi-spire sculpted gothic silver ice crown matching 2.png!
        c_u = 24 if lod == 0 else 14
        rings = []
        for iv in range(3):
            tv = iv / 2.0
            row = []
            for iu in range(c_u + 1):
                tu = iu / float(c_u)
                ang = (tu - 0.5) * math.tau
                spire = 0.0
                if tv > 0.5:
                    front_peak = max(0.0, math.cos(ang)) ** 5 * 0.098
                    side_peaks = max(0.0, math.cos(ang * 5.0)) ** 3 * 0.048
                    spire = max(front_peak, side_peaks)
                rad = 0.095 + 0.012 * tv
                px = math.sin(ang) * rad
                py = 1.652 + 0.026 * tv + spire
                pz = -0.004 + math.cos(ang) * rad
                row.append(((px, py, pz), (tu, 0.62 + 0.14 * tv), head_i, head_i, 1.0, 0.0))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=True)
        # Glowing sapphire crown diamond
        pts_c = [(0.0, 1.662, 0.104), (0.0, 1.710, 0.112), (0.0, 1.748, 0.106)]
        mb.add_ribbon(pts_c, [0.006, 0.022, 0.004], thick=0.007, uv_u=(0.2, 0.8), uv_v=(0.80, 0.96),
                      weights=[(head_i, head_i, 1.0, 0.0)] * 3, normal_hint=(0.0, 0.0, 1.0))
        # 2. Segmented articulated curved steel hip tassets (left & right!)
        for sgn in (-1.0, 1.0):
            tu_n = 8 if lod == 0 else 5
            tv_n = 6 if lod == 0 else 4
            rings = []
            for iv in range(tv_n + 1):
                tv = iv / float(tv_n)
                y = 0.942 - 0.345 * tv
                rx = 0.152 + 0.132 * tv
                rz = 0.128 + 0.115 * tv
                row = []
                for iu in range(tu_n + 1):
                    tu = iu / float(tu_n)
                    ang = sgn * (0.44 + tu * 1.48)
                    px = math.sin(ang) * rx
                    pz = -0.008 + math.cos(ang) * rz
                    j0, j1, w0, w1 = _skirt_bone_weight(ang, tv, bi)
                    row.append(((px, y, pz), (tu, 0.04 + 0.50 * tv), j0, j1, w0, w1))
                rings.append(row)
            mb.add_grid(rings, wrap_u=False, flip=(sgn < 0))

    elif char_id == "akane":
        # 1. Sweeping curved crimson oni horns rising cleanly above bangs matching 3.png!
        h_segs = 10 if lod == 0 else 6
        for sgn in (-1.0, 1.0):
            pts, rads = [], []
            for s in range(h_segs):
                ts = s / float(h_segs - 1)
                px = sgn * (0.048 + 0.088 * math.sin(ts * math.pi * 0.72) - 0.018 * (ts ** 2.2))
                py = 1.655 + 0.215 * (ts ** 0.90)
                pz = 0.036 + 0.020 * math.sin(ts * math.pi) - 0.012 * ts
                pts.append((px, py, pz))
                rads.append(0.025 * (1.0 - 0.86 * (ts ** 1.25)))
            mb.add_tube(pts, rads, 8 if lod == 0 else 5, uv_u_span=(0.0, 1.0), uv_v_span=(0.04, 0.50),
                        weights=[(head_i, head_i, 1.0, 0.0)] * h_segs, cap_end=True)
        # 2. Structured sleek wrapped traditional kimono Obi sash & front gold knot/tassel (NO tire tube!)
        nu_o = 24 if lod == 0 else 14
        rings = []
        for iv in range(4):
            tv = iv / 3.0
            y = 1.062 - 0.112 * tv
            # Sleek fitted flat wrap conforming cleanly to hourglass waist!
            rx = (0.108 + 0.026 * tv) + 0.005 * math.sin(tv * math.pi)
            rz = (0.088 + 0.020 * tv) + 0.005 * math.sin(tv * math.pi)
            row = []
            for iu in range(nu_o + 1):
                tu = iu / float(nu_o)
                ang = (tu - 0.5) * math.tau
                px = math.sin(ang) * rx
                pz = -0.004 + math.cos(ang) * rz
                row.append(((px, y, pz), (tu, 0.57 + 0.19 * tv), sp_i, hips_i, 0.65, 0.35))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=False)
        # Sculpted front gold Obi-jime cord & pendant tassel matching 3.png!
        for sgn in (-1.0, 1.0):
            pts = [(0.0, 1.005, 0.106), (sgn * 0.036, 0.975, 0.118), (sgn * 0.048, 0.895, 0.132)]
            mb.add_ribbon(pts, [0.014, 0.020, 0.012], thick=0.006, uv_u=(0.1, 0.9), uv_v=(0.80, 0.96),
                          weights=[(sp_i, hips_i, 0.5, 0.5)] * 3, normal_hint=(0.0, 0.0, 1.0))

    elif char_id == "seraphine":
        # 1. Radiant floating golden angelic halo above crown!
        mb.add_torus((0.0, 1.815, -0.008), 0.108, 0.015, 22 if lod == 0 else 12, 8 if lod == 0 else 5,
                     head_i, uv_v_span=(0.74, 0.96))
        # 2. MASSIVE MULTI-TIERED SILKY 3D FEATHERED ANGEL WINGS (Wing_L & Wing_R)!
        for sgn, wname in ((1.0, "Wing_L"), (-1.0, "Wing_R")):
            wb = bi[wname]
            # Smooth sculptural wing arch spine
            arm_pts = [
                (sgn * 0.072, 1.335, -0.105),
                (sgn * 0.280, 1.485, -0.185),
                (sgn * 0.540, 1.665, -0.255),
                (sgn * 0.820, 1.840, -0.290),
            ]
            mb.add_tube(arm_pts, [0.026, 0.024, 0.020, 0.010], 7 if lod == 0 else 5,
                        uv_u_span=(0.0, 1.0), uv_v_span=(0.05, 0.35),
                        weights=[(wb, wb, 1.0, 0.0)] * 4, cap_end=True)

            # Tier 1: Long primary sweeping flight feathers
            n_prim = 10 if lod == 0 else 6
            for k in range(n_prim):
                t = k / float(max(1, n_prim - 1))
                root_x = sgn * (0.14 + 0.68 * t)
                root_y = 1.38 + 0.45 * t
                root_z = -0.13 - 0.16 * t
                flen = 0.36 + 0.24 * math.sin((0.25 + 0.75 * t) * math.pi * 0.75)
                ang_s = math.radians(24.0 - 52.0 * (1.0 - t))
                pts, wids = [], []
                for s in range(5):
                    ts = s / 4.0
                    fx = root_x + sgn * flen * ts * math.cos(ang_s)
                    fy = root_y + flen * ts * math.sin(ang_s) - 0.032 * ts * ts
                    fz = root_z - 0.055 * ts - 0.014 * math.sin(ts * math.pi)
                    pts.append((fx, fy, fz))
                    wids.append(0.044 * (0.42 + 0.72 * math.sin(ts * math.pi * 0.85)) * (1.0 - 0.72 * ts * ts))
                mb.add_ribbon(pts, wids, thick=0.008, uv_u=(0.05, 0.95), uv_v=(0.04, 0.64),
                              weights=[(wb, wb, 1.0, 0.0)] * 5, normal_hint=(0.0, 0.15, 0.98))

            # Tier 2: Secondary layered covert feathers filling inner fan cleanly!
            n_sec = 7 if lod == 0 else 4
            for k in range(n_sec):
                t = k / float(max(1, n_sec - 1))
                root_x = sgn * (0.11 + 0.46 * t)
                root_y = 1.34 + 0.28 * t
                root_z = -0.11 - 0.12 * t
                flen = 0.27 + 0.12 * t
                ang_s = math.radians(-16.0 - 24.0 * (1.0 - t))
                pts, wids = [], []
                for s in range(4):
                    ts = s / 3.0
                    fx = root_x + sgn * flen * ts * math.cos(ang_s)
                    fy = root_y + flen * ts * math.sin(ang_s)
                    fz = root_z - 0.035 * ts
                    pts.append((fx, fy, fz))
                    wids.append(0.040 * (0.45 + 0.65 * math.sin(ts * math.pi * 0.82)) * (1.0 - 0.65 * ts * ts))
                mb.add_ribbon(pts, wids, thick=0.007, uv_u=(0.05, 0.95), uv_v=(0.10, 0.64),
                              weights=[(wb, wb, 1.0, 0.0)] * 4, normal_hint=(0.0, 0.15, 0.98))

    elif char_id == "nyx":
        # 1. Stylish tilted gothic beret resting atop silver hair matching 5.png!
        nu_b = 18 if lod == 0 else 10
        nv_b = 6 if lod == 0 else 4
        tilt = math.radians(24.0)
        ct, st = math.cos(tilt), math.sin(tilt)
        rings = []
        for iv in range(nv_b + 1):
            tv = iv / float(nv_b)
            ang_p = tv * math.pi
            rad = 0.108 * math.sin(ang_p) ** 0.78
            ly = 0.034 * math.cos(ang_p)
            row = []
            for iu in range(nu_b + 1):
                tu = iu / float(nu_b)
                a = tu * math.tau
                lx = rad * math.cos(a)
                lz = rad * math.sin(a)
                rx = lx * ct - ly * st - 0.038
                ry = lx * st + ly * ct + 1.698
                rz = lz - 0.010
                row.append(((rx, ry, rz), (tu, 0.06 + 0.44 * tv), head_i, head_i, 1.0, 0.0))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=True)
        # 2. Royal-blue gothic satin ribbon bow at collar matching 5.png!
        for sgn in (-1.0, 1.0):
            pts = [(0.0, 1.320, 0.102), (sgn * 0.038, 1.332, 0.112), (sgn * 0.054, 1.312, 0.108)]
            mb.add_ribbon(pts, [0.012, 0.022, 0.008], thick=0.006, uv_u=(0.1, 0.9), uv_v=(0.60, 0.92),
                          weights=[(sp2_i, sp2_i, 1.0, 0.0)] * 3, normal_hint=(0.0, 0.0, 1.0))
            pts_t = [(sgn * 0.010, 1.312, 0.106), (sgn * 0.026, 1.248, 0.128), (sgn * 0.034, 1.198, 0.132)]
            mb.add_ribbon(pts_t, [0.014, 0.018, 0.010], thick=0.004, uv_u=(0.1, 0.9), uv_v=(0.60, 0.92),
                          weights=[(sp2_i, sp1_i, 0.7, 0.3)] * 3, normal_hint=(0.0, 0.0, 1.0))

    elif char_id == "vesper":
        # 1. Dramatic flared high standing crimson-lined vampire collar framing head & neck matching 6.png!
        cu = 20 if lod == 0 else 12
        cv = 6 if lod == 0 else 4
        rings = []
        for iv in range(cv + 1):
            tv = iv / float(cv)
            y = 1.345 + 0.230 * tv
            rad_x = 0.092 + 0.118 * (tv ** 1.12)
            rad_z = 0.088 + 0.096 * (tv ** 1.12)
            row = []
            for iu in range(cu + 1):
                tu = iu / float(cu)
                ang = 0.56 + tu * (math.tau - 1.12)
                tip_dip = 1.0 - 0.16 * (1.0 - math.sin(tu * math.pi)) * tv
                px = math.sin(ang) * rad_x
                py = 1.345 + (y - 1.345) * tip_dip
                pz = -0.018 + math.cos(ang) * rad_z
                row.append(((px, py, pz), (tu, 0.94 - 0.88 * tv), sp2_i, neck_i, 0.72, 0.28))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=False)
        # 2. Sleek sculpted gothic velvet hip-drape pannier folds hugging the overskirt cleanly (6.png!)
        for sgn in (-1.0, 1.0):
            pu = 8 if lod == 0 else 5
            pv = 5 if lod == 0 else 3
            p_rings = []
            for iv in range(pv + 1):
                tv = iv / float(pv)
                y = 0.955 - 0.245 * tv
                # Graceful gathered Victorian hip puff tapering smoothly into the flowing bustle skirt!
                puff = 0.034 * math.sin(tv * math.pi)
                rx = 0.148 + 0.115 * tv + puff
                rz = 0.125 + 0.100 * tv + puff * 0.65
                row = []
                for iu in range(pu + 1):
                    tu = iu / float(pu)
                    ang = sgn * (0.58 + tu * 1.48)
                    ripple = 0.010 * math.cos(tu * math.pi * 4.0) * math.sin(tv * math.pi)
                    px = math.sin(ang) * (rx + ripple)
                    pz = -0.008 + math.cos(ang) * (rz + ripple)
                    j0, j1, w0, w1 = _skirt_bone_weight(ang, tv * 0.55, bi)
                    row.append(((px, y, pz), (tu, 0.24 + 0.48 * tv), j0, j1, w0, w1))
                p_rings.append(row)
            mb.add_grid(p_rings, wrap_u=False, flip=(sgn < 0))

    return mb


def build_accessories(char_id, bi, lod):
    if char_id in fighters_ext.EXT_IDS:
        return fighters_ext.ext_accessories(sys.modules[__name__], char_id, bi, lod)
    return _build_accessories_base(char_id, bi, lod)


def _bake_tri_rgb(tris, uv, tex_path):
    """Area-averaged RGB color baking per triangle from the 512x512 texture for crisp Software rendering."""
    im = Image.open(tex_path).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
    h, w, _ = arr.shape
    out = []
    for ia, ib, ic in tris:
        u0, v0 = uv[ia]
        u1, v1 = uv[ib]
        u2, v2 = uv[ic]
        samples = (
            ((u0 + u1 + u2) / 3.0, (v0 + v1 + v2) / 3.0),
            (0.6 * u0 + 0.2 * u1 + 0.2 * u2, 0.6 * v0 + 0.2 * v1 + 0.2 * v2),
            (0.2 * u0 + 0.6 * u1 + 0.2 * u2, 0.2 * v0 + 0.6 * v1 + 0.2 * v2),
            (0.2 * u0 + 0.2 * u1 + 0.6 * u2, 0.2 * v0 + 0.2 * v1 + 0.6 * v2),
        )
        r = g = b = 0.0
        for su, sv in samples:
            px = int((su % 1.0) * (w - 1))
            py = int(max(0.0, min(1.0, sv)) * (h - 1))
            c = arr[py, px]
            r += c[0]
            g += c[1]
            b += c[2]
        out.append((int(r * 0.25), int(g * 0.25), int(b * 0.25)))
    return out


def _write_qbm(path, bones, parts_data):
    meta = {"bones": bones, "parts": []}
    chunks = []
    for pd in parts_data:
        pos = pd["pos"]
        norm = pd["norm"]
        uv = pd["uv"]
        jnt = pd["jnt"]
        wgt = pd["wgt"]
        tris = pd["tris"]
        rgb = pd["tri_rgb"]
        nv = len(pos)
        nt = len(tris)
        pmeta = {
            "name": pd["name"],
            "texture": pd["texture"],
            "n_verts": nv,
            "n_tris": nt,
        }
        if pd.get("morphs"):
            pmeta["morphs"] = pd["morphs"]
        if pd.get("iris_verts"):
            pmeta["iris_verts"] = pd["iris_verts"]
        meta["parts"].append(pmeta)

        chunks.append(struct.pack(f"<{nv * 3}f", *[c for p in pos for c in p]))
        chunks.append(struct.pack(f"<{nv * 3}f", *[c for n in norm for c in n]))
        chunks.append(struct.pack(f"<{nv * 2}f", *[c for u in uv for c in u]))
        chunks.append(bytes([b for j in jnt for b in j]))
        w_bytes = []
        for w0, w1 in wgt:
            i0 = max(0, min(255, int(round(w0 * 255.0))))
            i1 = 255 - i0
            w_bytes.extend((i0, i1))
        chunks.append(bytes(w_bytes))
        chunks.append(struct.pack(f"<{nt * 3}H", *[idx for tr in tris for idx in tr]))
        chunks.append(bytes([max(0, min(255, c)) for col in rgb for c in col]))

    meta_bytes = json.dumps(meta, separators=(",", ":")).encode("utf-8")
    blob = zlib.compress(b"".join(chunks), level=9)
    with open(path, "wb") as f:
        f.write(b"QBM1")
        f.write(struct.pack("<II", len(meta_bytes), len(blob)))
        f.write(meta_bytes)
        f.write(blob)


# True Japanese Anime 3D Proportions: (height_scale, width_scale, head_scale)
# Petite cute anime fighters (~1:5.7-5.9 heads tall); heroic anime fighters (~1:6.2-6.4 heads tall)!
CHAR_PROPORTIONS = {
    # (height, width, head) - anime silhouettes: petite+big head, statuesque, sturdy, slender
    "mireille":  (0.98, 0.96, 1.07),
    "lisette":   (0.89, 0.92, 1.18),
    "isolde":    (1.04, 0.99, 1.04),
    "akane":     (0.96, 1.01, 1.12),
    "seraphine": (1.02, 1.00, 1.06),
    "nyx":       (0.97, 0.91, 1.12),
    "vesper":    (1.05, 0.98, 1.04),
}


fighters_ext.register(_anime_sculpt, sys.modules[__name__])
from tools import anime_v17  # noqa: E402
anime_v17.register(_anime_sculpt, sys.modules[__name__])
from tools import anime_v19  # noqa: E402
anime_v19.register(_anime_sculpt)
from tools import anime_v20  # noqa: E402
anime_v20.register(sys.modules[__name__])


def build_character_qbm(char_id):
    # 1. Generate all 9 supersampled anime textures first so tri_rgb area-baking matches!
    generate_character_textures(char_id, TEXTURES_DIR)

    h_sc, w_sc, hd_sc = CHAR_PROPORTIONS[char_id]
    head_pivot = (0.0, 1.448, -0.002)

    for lod in (0, 1):
        bones = copy.deepcopy(BASE_BONES_35)
        bi = {b["name"]: i for i, b in enumerate(bones)}

        # Add Wing_L (35) and Wing_R (36) bones on Seraphine matching engine/character_motion.py!
        if char_id == "seraphine":
            sp2 = bi["Spine2"]
            bones.append({"name": "Wing_L", "parent": sp2, "head": [0.065, 1.325, -0.108]})
            bones.append({"name": "Wing_R", "parent": sp2, "head": [-0.065, 1.325, -0.108]})
            bi["Wing_L"] = len(bones) - 2
            bi["Wing_R"] = len(bones) - 1

        # Build ALL 9 sculpted anime submeshes cleanly from scratch!
        head_mb = build_anime_head(char_id, bi, lod)
        hair_mb = build_hair(char_id, bi, lod)
        body_mb = build_anime_body(char_id, bi, lod)
        skirt_mb, lace_mb = build_skirt_and_lace(char_id, bi, lod)
        arm_mb = build_anime_arms(char_id, bi, lod)
        legs_mb, boots_mb = build_anime_legs_and_boots(char_id, bi, lod)
        acc_mb = build_accessories(char_id, bi, lod)

        builders = [
            ("M_head",        "head",        head_mb, True),
            ("M_hair",        "hair",        hair_mb, True),
            ("M_body",        "body",        body_mb, False),
            ("M_skirt",       "skirt",       skirt_mb, False),
            ("M_lace",        "lace",        lace_mb, False),
            ("M_arm",         "arm",         arm_mb, False),
            ("M_legs",        "legs",        legs_mb, False),
            ("M_boots",       "boots",       boots_mb, False),
            ("M_accessories", "accessories", acc_mb, False),
        ]

        def scale_pt(p, is_head_group=False):
            x, y, z = p
            if is_head_group:
                # Apply smooth anime head-proportion scaling around Head pivot, keeping neck base anchored!
                if y >= 1.392:
                    t_h = min(1.0, (y - 1.392) / 0.056)
                    s_eff = 1.0 + (hd_sc - 1.0) * t_h
                    x = head_pivot[0] + (x - head_pivot[0]) * s_eff
                    y = head_pivot[1] + (y - head_pivot[1]) * s_eff
                    z = head_pivot[2] + (z - head_pivot[2]) * s_eff
            return (x * w_sc, y * h_sc, z * w_sc)

        parts_out = []
        for pname, suf, mb, is_hd in builders:
            tex_file = f"{char_id}_{suf}.png"
            tex_path = os.path.join(TEXTURES_DIR, tex_file)
            # Compute smooth sculpted normals BEFORE non-uniform scale (preserves anime normal transfer!)
            raw_norm = mb.compute_normals()

            if pname == "M_accessories":
                pos = [
                    scale_pt(p, is_head_group=(mb.jnt[idx][0] == bi["Head"]))
                    for idx, p in enumerate(mb.pos)
                ]
            else:
                pos = [scale_pt(p, is_head_group=is_hd) for p in mb.pos]

            # Renormalize normals cleanly after scaling
            norm = []
            for nx, ny, nz in raw_norm:
                # Inverse-transpose scale for non-uniform w_sc / h_sc
                sx, sy, sz = nx / w_sc, ny / h_sc, nz / w_sc
                ln = max(1e-6, math.sqrt(sx * sx + sy * sy + sz * sz))
                norm.append((sx / ln, sy / ln, sz / ln))

            tri_rgb = _bake_tri_rgb(mb.tris, mb.uv, tex_path)
            part_dict = {
                "name": pname,
                "texture": tex_file,
                "pos": pos,
                "norm": norm,
                "uv": mb.uv,
                "jnt": mb.jnt,
                "wgt": mb.wgt,
                "tris": mb.tris,
                "tri_rgb": tri_rgb,
            }
            if pname == "M_head":
                part_dict["morphs"] = mb.export_morphs_quantized(
                    scale_xyz=(w_sc * hd_sc, h_sc * hd_sc, w_sc * hd_sc)
                )
                part_dict["iris_verts"] = list(mb.iris_verts)
            parts_out.append(part_dict)

        # Scale bone bind heads consistently with vertices
        for b in bones:
            bx, by, bz = b["head"]
            if b["name"] in ("Hair_L", "Hair_R", "Ponytail_1", "Ponytail_2", "Ponytail_3", "Ponytail_4"):
                bx = head_pivot[0] + (bx - head_pivot[0]) * hd_sc
                by = head_pivot[1] + (by - head_pivot[1]) * hd_sc
                bz = head_pivot[2] + (bz - head_pivot[2]) * hd_sc
            b["head"] = [bx * w_sc, by * h_sc, bz * w_sc]

        out_path = os.path.join(MODELS_DIR, f"{char_id}_lod{lod}.qbm")
        _write_qbm(out_path, bones, parts_out)
        total_v = sum(len(p["pos"]) for p in parts_out)
        total_t = sum(len(p["tris"]) for p in parts_out)
        n_m = len(parts_out[0].get("morphs", {}))
        print(f"Built {os.path.basename(out_path):22s} | bones={len(bones):2d} | verts={total_v:4d} | tris={total_t:4d} | morphs={n_m} | {os.path.getsize(out_path):6d} bytes")


def main():
    for cid in (sys.argv[1].split(",") if len(sys.argv) > 1 else ROSTER_IDS):
        build_character_qbm(cid)


if __name__ == "__main__":
    main()
