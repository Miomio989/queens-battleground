"""Sculpted 3D Character Builder (LOD0/LOD1 .qbm + 54 PBR-baked textures) for Queen's Battleground.

Builds all 6 new fighters faithfully matching concept/new-chars.zip (1.png .. 6.png):
  - lisette   (35 bones, twin spiral drill-ponytails, Victorian maid apron & double-tiered frills)
  - isolde    (35 bones, multi-spire silver ice-crown, cascading azure hair, pauldrons, steel tassets & floor-length split gown)
  - akane     (35 bones, twin curved crimson oni horns, silver-blonde hair, kimono sleeves & flame-embroidered crimson robe)
  - seraphine (37 bones w/ Wing_L & Wing_R, massive multi-tier sculpted 3D feathered angel wings, floating golden halo & split paladin coat)
  - nyx       (35 bones, silver-white gothic lolita hair, dark beret, black pleated dress, white lace & striped stockings)
  - vesper    (35 bones, jet-black bob, dramatic high standing vampire collar, crimson sweetheart corset & open-front bustle gown)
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
from engine.mesh import RiggedModel
from tools.char_textures import generate_character_textures

MODELS_DIR = os.path.join(ROOT, "data", "models")
TEXTURES_DIR = os.path.join(ROOT, "data", "textures")


class MeshBuilder:
    """Clean manifold 3D quad-strip / loft / tube / feather builder with automatic smooth normals."""

    def __init__(self):
        self.pos = []
        self.uv = []
        self.jnt = []
        self.wgt = []
        self.tris = []

    def add_vert(self, p, uv, j0, j1=None, w0=1.0, w1=0.0):
        if j1 is None:
            j1 = j0
            w0, w1 = 1.0, 0.0
        s = w0 + w1
        if s <= 1e-6:
            w0, w1 = 1.0, 0.0
        else:
            w0, w1 = w0 / s, w1 / s
        idx = len(self.pos)
        self.pos.append((float(p[0]), float(p[1]), float(p[2])))
        self.uv.append((float(uv[0]), float(uv[1])))
        self.jnt.append((int(j0), int(j1)))
        self.wgt.append((float(w0), float(w1)))
        return idx

    def add_grid(self, rings, wrap_u=False, flip=False):
        """rings: list of rows, each row is list of (pos, uv, j0, j1, w0, w1)."""
        nr = len(rings)
        nc = len(rings[0])
        base = len(self.pos)
        for row in rings:
            for p, uv, j0, j1, w0, w1 in row:
                self.add_vert(p, uv, j0, j1, w0, w1)
        cols = nc if wrap_u else (nc - 1)
        for r in range(nr - 1):
            for c in range(cols):
                cn = (c + 1) % nc
                i00 = base + r * nc + c
                i01 = base + r * nc + cn
                i10 = base + (r + 1) * nc + c
                i11 = base + (r + 1) * nc + cn
                if flip:
                    self.tris.append((i00, i11, i01))
                    self.tris.append((i00, i10, i11))
                else:
                    self.tris.append((i00, i01, i11))
                    self.tris.append((i00, i11, i10))

    def add_tube(self, centers, radii, segs, uv_u_span=(0.0, 1.0), uv_v_span=(0.0, 1.0),
                 weights=None, rx_scale=1.0, rz_scale=1.0, cap_end=False):
        """Loft a smooth 3D tube along a curve of 3D center points with elliptic radii."""
        n = len(centers)
        rings = []
        for i in range(n):
            cx, cy, cz = centers[i]
            # Tangent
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
            # Build stable perpendicular frame
            ref = (0.0, 0.0, 1.0) if abs(tz) < 0.88 else (1.0, 0.0, 0.0)
            bx = ty * ref[2] - tz * ref[1]
            by = tz * ref[0] - tx * ref[2]
            bz = tx * ref[1] - ty * ref[0]
            bl = max(1e-6, math.sqrt(bx * bx + by * by + bz * bz))
            bx, by, bz = bx / bl, by / bl, bz / bl
            nx = by * tz - bz * ty
            ny = bz * tx - bx * tz
            nz = bx * ty - by * tx
            rad = radii[i]
            vv = uv_v_span[0] + (uv_v_span[1] - uv_v_span[0]) * (i / max(1, n - 1))
            j0, j1, w0, w1 = weights[i] if weights else (6, 6, 1.0, 0.0)
            row = []
            for s in range(segs + 1):
                frac = s / float(segs)
                ang = frac * math.tau
                ca, sa = math.cos(ang) * rad * rx_scale, math.sin(ang) * rad * rz_scale
                px = cx + bx * ca + nx * sa
                py = cy + by * ca + ny * sa
                pz = cz + bz * ca + nz * sa
                uu = uv_u_span[0] + (uv_u_span[1] - uv_u_span[0]) * frac
                row.append(((px, py, pz), (uu, vv), j0, j1, w0, w1))
            rings.append(row)
        self.add_grid(rings, wrap_u=False, flip=False)
        if cap_end and n >= 2:
            cx, cy, cz = centers[-1]
            j0, j1, w0, w1 = weights[-1] if weights else (6, 6, 1.0, 0.0)
            tip = self.add_vert((cx, cy, cz), (0.5, uv_v_span[1]), j0, j1, w0, w1)
            last_row_start = len(self.pos) - 1 - (segs + 1)
            for s in range(segs):
                self.tris.append((last_row_start + s, last_row_start + s + 1, tip))

    def add_ribbon(self, centers, widths, thick=0.008, uv_u=(0.0, 1.0), uv_v=(0.0, 1.0),
                   weights=None, normal_hint=(0.0, 0.0, 1.0)):
        """Build a 3D volumetric hair/cloth/feather blade ribbon with central ridge (zero flat paper look)."""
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
            # Side vector = cross(tangent, hint)
            sx = ty * hz - tz * hy
            sy = tz * hx - tx * hz
            sz = tx * hy - ty * hx
            sl = max(1e-6, math.sqrt(sx * sx + sy * sy + sz * sz))
            sx, sy, sz = sx / sl, sy / sl, sz / sl
            # Normal vector = cross(side, tangent)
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
                ((cx - nx * th * 0.65, cy - ny * th * 0.65, cz - nz * th * 0.65), (um, vv), j0, j1, w0, w1),
                ((cx - sx * w, cy - sy * w, cz - sz * w), (u0, vv), j0, j1, w0, w1),
            ]
            rings.append(row)
        self.add_grid(rings, wrap_u=False, flip=False)

    def add_torus(self, center, major_r, minor_r, seg_maj, seg_min, j0, uv_v_span=(0.70, 0.98)):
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

    def compute_normals(self):
        nv = len(self.pos)
        pos = np.array(self.pos, dtype=np.float32)
        nrm = np.zeros((nv, 3), dtype=np.float32)
        if self.tris:
            tris = np.array(self.tris, dtype=np.int32)
            v0 = pos[tris[:, 0]]
            v1 = pos[tris[:, 1]]
            v2 = pos[tris[:, 2]]
            fn = np.cross(v1 - v0, v2 - v0)
            np.add.at(nrm, tris[:, 0], fn)
            np.add.at(nrm, tris[:, 1], fn)
            np.add.at(nrm, tris[:, 2], fn)
        lens = np.linalg.norm(nrm, axis=1, keepdims=True)
        nrm = np.where(lens > 1e-6, nrm / np.maximum(lens, 1e-6), np.array([0.0, 1.0, 0.0], dtype=np.float32))
        return [tuple(map(float, row)) for row in nrm]


def _skirt_bone_weight(angle_rad, t_down, bi):
    """Smooth 6-bone skirt panel skinning around Hips (matches ClothAndHairSolver!)."""
    # angle_rad = atan2(x, z): 0=front(+z), pi=back(-z), +pi/2=left(+x), -pi/2=right(-x)
    cands = [
        (bi["Skirt_F"], 0.0),
        (bi["Skirt_FL"], math.radians(52.0)),
        (bi["Skirt_FR"], math.radians(-52.0)),
        (bi["Skirt_BL"], math.radians(128.0)),
        (bi["Skirt_BR"], math.radians(-128.0)),
        (bi["Skirt_B"], math.pi),
    ]
    best_b, best_d = bi["Skirt_F"], 99.0
    for b, a0 in cands:
        d = abs((angle_rad - a0 + math.pi) % math.tau - math.pi)
        if d < best_d:
            best_d = d
            best_b = b
    w_panel = max(0.0, min(1.0, t_down * 1.15))
    return best_b, bi["Hips"], w_panel, 1.0 - w_panel


def _build_skullcap_and_bangs(mb, bi, lod, bang_style="swept", top_y=1.655):
    """Build clean anatomical hair dome over cranium + styled bangs & cheek locks."""
    u_segs = 28 if lod == 0 else 16
    v_segs = 10 if lod == 0 else 6
    head_i = bi["Head"]
    hl_i, hr_i = bi["Hair_L"], bi["Hair_R"]

    # Sculpted hair skullcap covering top/back/sides cleanly above forehead & ears
    rings = []
    for iv in range(v_segs + 1):
        tv = iv / float(v_segs)
        phi = tv * math.pi * 0.62
        row = []
        for iu in range(u_segs + 1):
            tu = iu / float(u_segs)
            theta = (tu - 0.5) * math.tau  # 0 at front (+z), +-pi at back (-z)
            # Smooth organic spherical dome lifting cleanly above brow in front
            front_w = max(0.0, math.cos(theta))
            local_phi = phi * (1.0 - 0.40 * front_w)
            rx = 0.092 * math.sin(local_phi)
            rz = 0.102 * math.sin(local_phi)
            ry = 0.108 * math.cos(local_phi)
            px = rx * math.sin(theta)
            py = 1.552 + ry
            pz = -0.008 + rz * math.cos(theta)
            row.append(((px, py, pz), (tu * 2.0, tv * 0.65), head_i, head_i, 1.0, 0.0))
        rings.append(row)
    mb.add_grid(rings, wrap_u=False, flip=True)

    # Front layered bangs (7-11 tapered sculpted locks framing the forehead cleanly above eyes)
    n_bangs = 9 if lod == 0 else 5
    for k in range(n_bangs):
        frac = (k / float(max(1, n_bangs - 1))) * 2.0 - 1.0  # -1..+1
        ang = frac * 0.72
        if bang_style == "parted":
            # Slight center part revealing forehead (Isolde / Vesper)
            if abs(frac) < 0.15:
                continue
            ang = frac * 0.78 + (0.12 if frac > 0 else -0.12)
        x0 = math.sin(ang) * 0.048
        z0 = 0.052 + math.cos(ang) * 0.046
        y0 = 1.622 - 0.032 * (frac * frac)
        z0 = 0.044 + math.cos(ang) * 0.042
        # Keep eyes 100% crisp and unobstructed while framing brow naturally!
        len_b = 0.080 if bang_style == "straight" else (0.088 - 0.016 * abs(frac))
        pts = []
        wids = []
        wgts = []
        for s in range(5):
            ts = s / 4.0
            curve_out = math.sin(ts * math.pi) * 0.018
            bx = x0 + math.sin(ang) * (0.042 * ts) + (0.012 * frac * ts if bang_style == "swept" else 0.0)
            by = y0 - len_b * ts
            bz = z0 + 0.016 * math.cos(ang) * ts + curve_out
            pts.append((bx, by, bz))
            wids.append(0.022 * (1.0 - 0.72 * ts * ts))
            wgts.append((head_i, head_i, 1.0, 0.0))
        mb.add_ribbon(pts, wids, thick=0.007, uv_u=(0.1, 0.4), uv_v=(0.05, 0.55), weights=wgts, normal_hint=(0.0, 0.0, 1.0))

    # Face-framing cheek locks weighted to Hair_L / Hair_R
    for sgn, hb in ((1.0, hl_i), (-1.0, hr_i)):
        for offset_i, (dz_o, dx_o, length) in enumerate(((0.038, 0.072, 0.24), (0.010, 0.086, 0.27))):
            if lod == 1 and offset_i > 0:
                continue
            pts = []
            wids = []
            wgts = []
            for s in range(6):
                ts = s / 5.0
                px = sgn * (dx_o + 0.014 * math.sin(ts * math.pi) - 0.010 * ts)
                py = 1.552 - length * ts
                pz = dz_o + 0.012 * math.cos(ts * math.pi)
                pts.append((px, py, pz))
                wids.append(0.024 * (1.0 - 0.68 * ts * ts))
                wgts.append((hb, head_i, min(1.0, ts * 1.4), max(0.0, 1.0 - ts * 1.4)))
            mb.add_ribbon(pts, wids, thick=0.008, uv_u=(0.2, 0.6), uv_v=(0.1, 0.85), weights=wgts, normal_hint=(sgn * 0.6, 0.0, 0.8))


def build_hair(char_id, bi, lod):
    mb = MeshBuilder()
    head_i = bi["Head"]
    hl_i, hr_i = bi["Hair_L"], bi["Hair_R"]
    pt1, pt2, pt3, pt4 = bi["Ponytail_1"], bi["Ponytail_2"], bi["Ponytail_3"], bi["Ponytail_4"]

    if char_id == "lisette":
        _build_skullcap_and_bangs(mb, bi, lod, bang_style="swept")
        # Cute curved mint ahoge cowlick on crown
        ahoge = [(0.0, 1.655, 0.01), (0.015, 1.715, 0.018), (0.055, 1.725, 0.024), (0.082, 1.695, 0.020)]
        mb.add_tube(ahoge, [0.009, 0.008, 0.006, 0.002], 6, weights=[(head_i, head_i, 1.0, 0.0)] * 4, cap_end=True)

        # HUGE voluminous curly mint twin drill-ponytails! (6 coiled spiral locks per side!)
        n_locks = 5 if lod == 0 else 3
        segs_t = 16 if lod == 0 else 9
        rad_segs = 8 if lod == 0 else 5
        for sgn, hb in ((1.0, hl_i), (-1.0, hr_i)):
            for li in range(n_locks):
                phase = (li / float(n_locks)) * math.tau
                spread_x = 0.045 * math.cos(phase)
                spread_z = 0.042 * math.sin(phase)
                pts = []
                rads = []
                wgts = []
                for s in range(segs_t):
                    ts = s / float(segs_t - 1)
                    # Voluminous outward arch then thick helical spiral drill cascade!
                    arch_x = sgn * (0.095 + 0.095 * math.sin(min(1.0, ts * 1.45) * math.pi * 0.5) + 0.048 * ts)
                    curl_r = 0.026 * (0.35 + 0.65 * math.sin(ts * math.pi))
                    curl_ang = ts * math.tau * 2.6 + phase
                    px = arch_x + spread_x * (0.35 + 0.65 * ts) + curl_r * math.cos(curl_ang)
                    py = 1.595 + 0.032 * math.sin(ts * math.pi * 0.55) - 0.56 * ts
                    pz = -0.042 - 0.068 * ts + spread_z * (0.35 + 0.65 * ts) + curl_r * math.sin(curl_ang)
                    pts.append((px, py, pz))
                    rads.append(0.036 * (0.65 + 0.55 * math.sin(ts * math.pi)) * (1.0 - 0.65 * ts * ts))
                    if ts < 0.25:
                        wgts.append((hb, head_i, ts * 4.0, 1.0 - ts * 4.0))
                    elif ts < 0.65:
                        wgts.append((pt2, hb, (ts - 0.25) / 0.40, 1.0 - (ts - 0.25) / 0.40))
                    else:
                        wgts.append((pt3, pt2, (ts - 0.65) / 0.35, 1.0 - (ts - 0.65) / 0.35))
                mb.add_tube(pts, rads, rad_segs, uv_u_span=(0.0, 1.5), uv_v_span=(0.0, 1.0), weights=wgts, cap_end=True)

    elif char_id in ("isolde", "akane", "nyx"):
        bstyle = "parted" if char_id == "isolde" else "straight"
        _build_skullcap_and_bangs(mb, bi, lod, bang_style=bstyle)
        # Long flowing waist-length cascading hair curtain (layered multi-ribbon fan across back & shoulders!)
        n_strands = 13 if lod == 0 else 7
        steps = 12 if lod == 0 else 7
        length = 0.72 if char_id == "isolde" else (0.64 if char_id == "akane" else 0.66)
        flare_x = 0.24 if char_id == "isolde" else (0.21 if char_id == "akane" else 0.20)
        for k in range(n_strands):
            frac = (k / float(max(1, n_strands - 1))) * 2.0 - 1.0  # -1..+1
            ang = math.pi + frac * 1.15  # back arc around cranium
            pts = []
            wids = []
            wgts = []
            for s in range(steps):
                ts = s / float(steps - 1)
                swirl = 0.025 * math.sin(ts * math.pi * 1.5 + frac * 1.4) if char_id == "isolde" else 0.0
                # Natural cascading S-curve drape tapering gracefully toward pointed tips!
                drape = 0.095 + flare_x * 0.70 * math.sin(min(1.0, ts * 1.15) * math.pi * 0.65)
                px = math.sin(ang) * drape + swirl
                py = 1.555 - length * (ts * (1.0 - 0.08 * abs(frac)))
                pz = -0.018 + math.cos(ang) * 0.104 - 0.075 * math.sin(ts * math.pi * 0.75) - 0.045 * ts
                pts.append((px, py, pz))
                wids.append(0.042 * (0.90 + 0.25 * math.sin(ts * math.pi)) * (1.0 - 0.84 * (ts ** 1.7)))
                if ts < 0.22:
                    wgts.append((pt1, head_i, ts / 0.22, 1.0 - ts / 0.22))
                elif ts < 0.55:
                    wgts.append((pt2, pt1, (ts - 0.22) / 0.33, 1.0 - (ts - 0.22) / 0.33))
                elif ts < 0.82:
                    wgts.append((pt3, pt2, (ts - 0.55) / 0.27, 1.0 - (ts - 0.55) / 0.27))
                else:
                    wgts.append((pt4, pt3, (ts - 0.82) / 0.18, 1.0 - (ts - 0.82) / 0.18))
            mb.add_ribbon(pts, wids, thick=0.012, uv_u=(0.0, 1.0), uv_v=(0.05, 0.98), weights=wgts, normal_hint=(0.0, 0.0, -1.0))

    elif char_id == "seraphine":
        _build_skullcap_and_bangs(mb, bi, lod, bang_style="swept")
        # Layered shoulder-length golden-blonde windswept paladin bob!
        n_strands = 12 if lod == 0 else 7
        steps = 8 if lod == 0 else 5
        for k in range(n_strands):
            frac = (k / float(max(1, n_strands - 1))) * 2.0 - 1.0
            ang = math.pi + frac * 1.35
            pts = []
            wids = []
            wgts = []
            for s in range(steps):
                ts = s / float(steps - 1)
                flare = 0.045 * math.sin(ts * math.pi * 0.8)
                px = math.sin(ang) * (0.094 + flare)
                py = 1.552 - 0.245 * ts
                pz = -0.014 + math.cos(ang) * (0.102 + flare * 0.7)
                pts.append((px, py, pz))
                wids.append(0.034 * (1.0 - 0.85 * (ts ** 1.6)))
                wgts.append((pt1, head_i, min(1.0, ts * 1.2), max(0.0, 1.0 - ts * 1.2)))
            mb.add_ribbon(pts, wids, thick=0.011, uv_u=(0.0, 1.0), uv_v=(0.05, 0.95), weights=wgts, normal_hint=(0.0, 0.0, -1.0))

    elif char_id == "vesper":
        _build_skullcap_and_bangs(mb, bi, lod, bang_style="parted")
        # Chic short jet-black aristocratic vampire bob curving inward at jawline!
        n_strands = 12 if lod == 0 else 7
        steps = 7 if lod == 0 else 5
        for k in range(n_strands):
            frac = (k / float(max(1, n_strands - 1))) * 2.0 - 1.0
            ang = math.pi + frac * 1.48
            pts = []
            wids = []
            wgts = []
            for s in range(steps):
                ts = s / float(steps - 1)
                bulge = 0.022 * math.sin(ts * math.pi) - 0.018 * (ts ** 2)
                px = math.sin(ang) * (0.092 + bulge)
                py = 1.552 - 0.185 * ts
                pz = -0.012 + math.cos(ang) * (0.098 + bulge)
                pts.append((px, py, pz))
                wids.append(0.032 * (1.0 - 0.82 * (ts ** 1.5)))
                wgts.append((head_i, head_i, 1.0, 0.0))
            mb.add_ribbon(pts, wids, thick=0.010, uv_u=(0.0, 1.0), uv_v=(0.05, 0.92), weights=wgts, normal_hint=(0.0, 0.0, -1.0))

    return mb


def build_skirt_and_lace(char_id, bi, lod):
    """Build bespoke 3D pleated skirts, floor-length split gowns, paladin surcoats, bustle overskirts & lace hems."""
    skirt_mb = MeshBuilder()
    lace_mb = MeshBuilder()
    n_u = 48 if lod == 0 else 24
    n_v = 10 if lod == 0 else 6

    def add_pleated_cone(mb, y_top, y_bot, r_top_x, r_top_z, r_bot_x, r_bot_z,
                         pleats=16, pleat_amp=0.014, u_reps=2.0, open_front_rad=0.0,
                         v_span=(0.02, 0.98), bust_swell=0.0):
        rings = []
        for iv in range(n_v + 1):
            tv = iv / float(n_v)
            y = y_top + (y_bot - y_top) * tv
            # Smooth bell curve flare
            flare = tv ** 0.88 + bust_swell * math.sin(tv * math.pi)
            rx = r_top_x + (r_bot_x - r_top_x) * flare
            rz = r_top_z + (r_bot_z - r_top_z) * flare
            row = []
            for iu in range(n_u + 1):
                tu = iu / float(n_u)
                # Map angle over [open_front_rad, 2pi - open_front_rad] if split-front!
                ang = open_front_rad + tu * (math.tau - 2.0 * open_front_rad)
                p_wave = math.sin(ang * pleats) * pleat_amp * (0.18 + 0.82 * tv)
                px = (rx + p_wave) * math.sin(ang)
                pz = (rz + p_wave) * math.cos(ang)
                j0, j1, w0, w1 = _skirt_bone_weight(ang if ang <= math.pi else ang - math.tau, tv, bi)
                uu = tu * u_reps
                vv = v_span[0] + (v_span[1] - v_span[0]) * tv
                row.append(((px, y, pz), (uu, vv), j0, j1, w0, w1))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=False)

    if char_id == "lisette":
        # Flared double-tiered black Victorian maid skirt + twin concentric sculpted white lace tiers!
        add_pleated_cone(skirt_mb, 0.915, 0.565, 0.120, 0.105, 0.345, 0.310, pleats=18, pleat_amp=0.016, u_reps=2.0)
        # Upper white frill tier around y=0.66..0.72 and lower crisp white lace hem around y=0.51..0.58!
        add_pleated_cone(lace_mb, 0.720, 0.655, 0.258, 0.232, 0.312, 0.282, pleats=20, pleat_amp=0.014, u_reps=6.0)
        add_pleated_cone(lace_mb, 0.580, 0.510, 0.335, 0.302, 0.365, 0.330, pleats=22, pleat_amp=0.016, u_reps=6.0)

    elif char_id == "isolde":
        # Floor-length royal-blue velvet split-front sovereign gown + central sculpted royal tabard panel!
        add_pleated_cone(skirt_mb, 0.915, 0.085, 0.128, 0.112, 0.350, 0.320,
                         pleats=12, pleat_amp=0.014, u_reps=2.0, open_front_rad=0.42)
        # Regal center front blue velvet tabard panel draping from waist (y=0.91) to ankle (y=0.08)!
        tab_cols = 10 if lod == 0 else 6
        tab_rows = 10 if lod == 0 else 6
        rings = []
        for iv in range(tab_rows + 1):
            tv = iv / float(tab_rows)
            y = 0.912 - 0.835 * tv
            hw = 0.082 + 0.070 * (tv ** 0.9)
            z_front = 0.116 + 0.088 * tv + 0.015 * math.sin(tv * math.pi)
            row = []
            for ic in range(tab_cols + 1):
                tc = ic / float(tab_cols)
                ang = (tc - 0.5) * 0.72
                px = math.sin(ang) * hw * 2.5
                pz = z_front * math.cos(ang * 0.65)
                j0, j1, w0, w1 = _skirt_bone_weight(0.0, tv, bi)
                row.append(((px, y, pz), (tc, 0.02 + 0.96 * tv), j0, j1, w0, w1))
            rings.append(row)
        skirt_mb.add_grid(rings, wrap_u=False, flip=False)
        # Subtle frosted silver lace accent along hem
        add_pleated_cone(lace_mb, 0.120, 0.068, 0.342, 0.312, 0.358, 0.328,
                         pleats=12, pleat_amp=0.010, u_reps=4.0, open_front_rad=0.42)

    elif char_id == "akane":
        # Mid-calf pleated crimson & gold Eastern-gothic battle robe/hakama-skirt (y=0.915 -> 0.23)!
        add_pleated_cone(skirt_mb, 0.915, 0.230, 0.126, 0.112, 0.355, 0.315,
                         pleats=16, pleat_amp=0.018, u_reps=2.0)
        add_pleated_cone(lace_mb, 0.245, 0.210, 0.348, 0.308, 0.360, 0.320,
                         pleats=16, pleat_amp=0.012, u_reps=4.0)

    elif char_id == "seraphine":
        # Long dramatic split-front pearl-white & gold paladin battle-coat/surcoat (y=0.915 -> 0.22)!
        add_pleated_cone(skirt_mb, 0.915, 0.220, 0.128, 0.114, 0.375, 0.330,
                         pleats=10, pleat_amp=0.014, u_reps=2.0, open_front_rad=0.52)
        add_pleated_cone(lace_mb, 0.250, 0.200, 0.365, 0.322, 0.382, 0.338,
                         pleats=10, pleat_amp=0.010, u_reps=4.0, open_front_rad=0.52)

    elif char_id == "nyx":
        # Flared 16-pleat black gothic knee-skirt (y=0.915 -> 0.545) + crisp white scalloped lace hem!
        add_pleated_cone(skirt_mb, 0.915, 0.550, 0.118, 0.104, 0.305, 0.275,
                         pleats=16, pleat_amp=0.015, u_reps=2.0)
        add_pleated_cone(lace_mb, 0.562, 0.515, 0.298, 0.268, 0.315, 0.284,
                         pleats=16, pleat_amp=0.012, u_reps=6.0)

    elif char_id == "vesper":
        # Layer 1: Pleated crimson velvet inner mini-skirt visible through front bustle opening!
        add_pleated_cone(skirt_mb, 0.912, 0.610, 0.122, 0.106, 0.235, 0.210,
                         pleats=16, pleat_amp=0.012, u_reps=1.0, v_span=(0.02, 0.85))
        # Layer 2: Dramatic floor-sweeping open-front black-and-crimson vampire bustle overskirt!
        add_pleated_cone(skirt_mb, 0.915, 0.145, 0.138, 0.122, 0.420, 0.375,
                         pleats=14, pleat_amp=0.020, u_reps=2.0, open_front_rad=0.58, bust_swell=0.14)
        # Delicate burgundy-rose lace trim along inner & outer hem!
        add_pleated_cone(lace_mb, 0.620, 0.578, 0.232, 0.208, 0.244, 0.218,
                         pleats=16, pleat_amp=0.010, u_reps=4.0)
        add_pleated_cone(lace_mb, 0.175, 0.125, 0.410, 0.365, 0.428, 0.382,
                         pleats=14, pleat_amp=0.014, u_reps=5.0, open_front_rad=0.58)

    return skirt_mb, lace_mb


def build_accessories(char_id, bi, lod):
    """Build iconic bespoke 3D silhouette accessories: wings, halo, horns, crown, apron, collar, armor."""
    mb = MeshBuilder()
    head_i = bi["Head"]
    neck_i = bi["Neck"]
    sp2_i = bi["Spine2"]
    sp1_i = bi["Spine1"]
    hips_i = bi["Hips"]
    lua_i, rua_i = bi["L_UpperArm"], bi["R_UpperArm"]

    def add_pauldron(sgn, arm_b, y_base=1.335, rx=0.115, ry=0.072, rz=0.078, uv_v=(0.55, 0.95)):
        """Sculpted curved 3D layered knight pauldron capping upper deltoid arm cleanly."""
        nu = 14 if lod == 0 else 8
        nv = 7 if lod == 0 else 4
        rings = []
        for iv in range(nv + 1):
            tv = iv / float(nv)  # 0=inner neck edge -> 1=outer flared arm cuff
            px_c = sgn * (0.105 + rx * tv)
            # Arch high over deltoid then flare down over upper arm
            arch_r = ry * (0.72 + 0.36 * math.sin(tv * math.pi * 0.85))
            row = []
            for iu in range(nu + 1):
                tu = iu / float(nu)
                # Wrap cleanly from front (-1.45 rad) over top (0) to back (+1.45 rad)
                ang = (tu - 0.5) * 2.75
                py = y_base + arch_r * math.cos(ang)
                pz = -0.012 + rz * math.sin(ang) * (0.85 + 0.25 * tv)
                vv = uv_v[0] + (uv_v[1] - uv_v[0]) * tv
                row.append(((px_c, py, pz), (tu, vv), arm_b, sp2_i, 0.72, 0.28))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=(sgn > 0))

    if char_id == "lisette":
        # 1. Twin sculpted golden hair clips at twintail bases (UV V in [0.02, 0.13])
        for sgn in (1.0, -1.0):
            pts = [(sgn * 0.088, 1.595, -0.032), (sgn * 0.112, 1.590, -0.038), (sgn * 0.125, 1.572, -0.042)]
            mb.add_tube(pts, [0.018, 0.022, 0.015], 8, uv_v_span=(0.02, 0.13), weights=[(head_i, head_i, 1.0, 0.0)] * 3, cap_end=True)
        # 2. 3D Sculpted Rounded White Pleated Maid Apron draping proudly over front of skirt! (UV V in [0.35, 0.96])
        nu = 18 if lod == 0 else 10
        nv = 9 if lod == 0 else 5
        rings = []
        for iv in range(nv + 1):
            tv = iv / float(nv)
            y = 0.918 - 0.305 * tv
            # Rounded apron hem shape narrowing gracefully near bottom
            width_ang = 0.88 * math.sqrt(max(0.18, 1.0 - 0.52 * (tv ** 2.2)))
            rad_x = 0.132 + 0.215 * (tv ** 0.88)
            rad_z = 0.118 + 0.205 * (tv ** 0.88)
            row = []
            for iu in range(nu + 1):
                tu = iu / float(nu)
                ang = (tu - 0.5) * 2.0 * width_ang
                pleat = math.sin(tu * math.tau * 8.0) * 0.008 * tv
                px = (rad_x + pleat) * math.sin(ang)
                pz = (rad_z + pleat) * math.cos(ang) + 0.014
                j0, j1, w0, w1 = _skirt_bone_weight(ang, tv, bi)
                row.append(((px, y, pz), (tu, 0.34 + 0.62 * tv), j0, j1, w0, w1))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=False)
        # 3. 3D Black Neck Bow Tie (UV V in [0.16, 0.27])
        for sgn in (1.0, -1.0):
            pts = [(0.0, 1.318, 0.088), (sgn * 0.030, 1.324, 0.098), (sgn * 0.044, 1.312, 0.096)]
            mb.add_tube(pts, [0.009, 0.018, 0.010], 6, uv_v_span=(0.16, 0.27), weights=[(sp2_i, sp2_i, 1.0, 0.0)] * 3, cap_end=True)
        # 4. Crisp 3D White Ruffled Waist Sash Bow on Back (Ribbon_L / Ribbon_R)
        for sgn, rb in ((1.0, bi["Ribbon_L"]), (-1.0, bi["Ribbon_R"])):
            pts = [(0.0, 0.930, -0.118), (sgn * 0.065, 0.915, -0.175), (sgn * 0.088, 0.805, -0.215), (sgn * 0.095, 0.695, -0.228)]
            mb.add_ribbon(pts, [0.024, 0.042, 0.038, 0.022], thick=0.008, uv_v=(0.35, 0.82),
                          weights=[(hips_i, rb, 0.5, 0.5), (rb, hips_i, 0.8, 0.2), (rb, rb, 1.0, 0.0), (rb, rb, 1.0, 0.0)],
                          normal_hint=(0.0, 0.0, -1.0))

    elif char_id == "isolde":
        # 1. Iconic Sculpted 3D Multi-Spire Gothic Silver Ice-Crown perched cleanly on Head!
        crown_segs = 28 if lod == 0 else 16
        rings = []
        for iv in range(4):
            tv = iv / 3.0
            row = []
            for iu in range(crown_segs + 1):
                tu = iu / float(crown_segs)
                ang = (tu - 0.5) * math.tau
                # Tall gothic spires peaking at front center (ang=0) and flanking peaks!
                front_bias = 0.55 + 0.45 * math.cos(ang)
                spire = (max(0.0, math.cos(ang * 4.5)) ** 2.2) * 0.085 * front_bias
                spire += (math.exp(-((ang / 0.28) ** 2))) * 0.055  # Tallest regal center spire!
                r_c = 0.084 + 0.012 * tv
                py = 1.622 + tv * (0.032 + spire)
                px = r_c * math.sin(ang)
                pz = -0.005 + r_c * math.cos(ang) * 1.08
                row.append(((px, py, pz), (tu, 0.02 + 0.22 * tv), head_i, head_i, 1.0, 0.0))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=False)

        # 2. Layered Arched Silver-Steel Shoulder Pauldrons!
        add_pauldron(1.0, lua_i, y_base=1.352, rx=0.105, ry=0.072, rz=0.095, uv_v=(0.25, 0.85))
        add_pauldron(-1.0, rua_i, y_base=1.352, rx=0.105, ry=0.072, rz=0.095, uv_v=(0.25, 0.85))

        # 3. Sculpted Segmented Overlapping Silver-Steel Hip Tassets (4 overlapping lames per hip!)
        for sgn, sk_b in ((1.0, bi["Skirt_FL"]), (-1.0, bi["Skirt_FR"])):
            for lame in range(4):
                tl0 = lame * 0.22
                tl1 = tl0 + 0.28
                y0 = 0.905 - lame * 0.085
                y1 = y0 - 0.105
                r0 = 0.145 + lame * 0.038
                r1 = r0 + 0.045
                rings = []
                for iv in range(3):
                    tv = iv / 2.0
                    y = y0 + (y1 - y0) * tv
                    r = r0 + (r1 - r0) * tv
                    row = []
                    for iu in range(7):
                        tu = iu / 6.0
                        ang = sgn * (0.58 + tu * 1.75)
                        px = r * math.sin(ang)
                        pz = r * 0.88 * math.cos(ang)
                        w_s = min(1.0, (lame + tv) * 0.28)
                        row.append(((px, y, pz), (tu, 0.35 + 0.55 * tv), sk_b, hips_i, w_s, 1.0 - w_s))
                    rings.append(row)
                mb.add_grid(rings, wrap_u=False, flip=(sgn < 0))

    elif char_id == "akane":
        # 1. Twin Curved Glossy Crimson-Lacquered 3D Oni Horns sweeping upward & inward! (UV V in [0.02, 0.48])
        h_steps = 11 if lod == 0 else 6
        h_segs = 10 if lod == 0 else 6
        for sgn in (1.0, -1.0):
            pts = []
            rads = []
            for s in range(h_steps):
                ts = s / float(h_steps - 1)
                # Iconic lyre/crescent inward curve matching 3.png!
                px = sgn * (0.056 + 0.068 * math.sin(ts * math.pi * 0.82) - 0.032 * (ts ** 2.2))
                py = 1.615 + 0.185 * ts + 0.022 * math.sin(ts * math.pi)
                pz = 0.036 - 0.018 * ts
                pts.append((px, py, pz))
                rads.append(0.026 * ((1.0 - ts) ** 0.72) + 0.002)
            mb.add_tube(pts, rads, h_segs, uv_v_span=(0.02, 0.48), weights=[(head_i, head_i, 1.0, 0.0)] * h_steps, cap_end=True)

        # 2. Sculpted 3D Gold-Trimmed Obi Belt Sash & Front Medallion (UV V in [0.55, 0.96])
        obi_segs = 24 if lod == 0 else 14
        rings = []
        for iv in range(4):
            tv = iv / 3.0
            y = 1.035 - 0.115 * tv
            row = []
            for iu in range(obi_segs + 1):
                tu = iu / float(obi_segs)
                ang = tu * math.tau
                rx = 0.128 + 0.010 * math.sin(tv * math.pi)
                rz = 0.112 + 0.010 * math.sin(tv * math.pi)
                row.append(((rx * math.sin(ang), y, rz * math.cos(ang)), (tu, 0.55 + 0.40 * tv), sp1_i, hips_i, 0.5, 0.5))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=False)
        # Gold shoulder trim pauldrons
        add_pauldron(1.0, lua_i, y_base=1.348, rx=0.072, ry=0.044, rz=0.072, uv_v=(0.56, 0.96))
        add_pauldron(-1.0, rua_i, y_base=1.348, rx=0.072, ry=0.044, rz=0.072, uv_v=(0.56, 0.96))

    elif char_id == "seraphine":
        # 1. FLOATING LUMINOUS 3D GOLDEN HALO hovering above crown! (UV V in [0.68, 0.98])
        mb.add_torus((0.0, 1.775, -0.006), 0.125, 0.015, 28 if lod == 0 else 16, 10 if lod == 0 else 6, head_i, uv_v_span=(0.68, 0.98))

        # 2. MASSIVE MULTI-TIER SCULPTED 3D FEATHERED ANGEL WINGS rigged to Wing_L (35) & Wing_R (36)!
        wl_i, wr_i = bi["Wing_L"], bi["Wing_R"]
        n_primary = 11 if lod == 0 else 7
        n_secondary = 9 if lod == 0 else 5
        for sgn, wb in ((1.0, wl_i), (-1.0, wr_i)):
            # Sculpted wing arm/shoulder bone arch (covert ridge)
            arm_pts = [
                (sgn * 0.065, 1.325, -0.108),
                (sgn * 0.240, 1.460, -0.165),
                (sgn * 0.480, 1.595, -0.205),
                (sgn * 0.720, 1.660, -0.220),
            ]
            mb.add_tube(arm_pts, [0.036, 0.040, 0.032, 0.018], 7 if lod == 0 else 5,
                        uv_v_span=(0.04, 0.35), weights=[(wb, sp2_i, 0.85, 0.15)] + [(wb, wb, 1.0, 0.0)] * 3, cap_end=True)

            # Tier A: Long sweeping primary flight feathers fanning majestically outward & upward!
            for k in range(n_primary):
                tk = k / float(max(1, n_primary - 1))  # 0=top-outer tip, 1=lower-inner
                # Attach point along wing arch
                ax = sgn * (0.14 + 0.56 * (1.0 - tk * 0.78))
                ay = 1.35 + 0.30 * (1.0 - tk * 0.82)
                az = -0.125 - 0.085 * (1.0 - tk * 0.65)
                # Feather span & graceful sweep angle
                f_len = 0.58 * (1.0 - 0.36 * tk) + 0.10 * math.sin(tk * math.pi)
                ang_up = math.radians(34.0 - 64.0 * tk)
                pts = []
                wids = []
                wgts = []
                for s in range(6):
                    ts = s / 5.0
                    px = ax + sgn * f_len * ts * math.cos(ang_up)
                    py = ay + f_len * ts * math.sin(ang_up) - 0.045 * (ts ** 2)
                    pz = az - 0.065 * ts - 0.025 * math.sin(ts * math.pi)
                    pts.append((px, py, pz))
                    wids.append(0.056 * math.sin(0.18 + ts * (math.pi - 0.30)) * (1.0 - 0.25 * tk))
                    wgts.append((wb, wb, 1.0, 0.0))
                mb.add_ribbon(pts, wids, thick=0.010, uv_u=(0.0, 1.0), uv_v=(0.05, 0.60),
                              weights=wgts, normal_hint=(0.0, 0.15, 1.0))

            # Tier B: Lush lower secondary plumage filling the inner wing silhouette!
            for k in range(n_secondary):
                tk = k / float(max(1, n_secondary - 1))
                ax = sgn * (0.11 + 0.38 * (1.0 - tk * 0.85))
                ay = 1.29 + 0.21 * (1.0 - tk * 0.85)
                az = -0.115 - 0.055 * (1.0 - tk * 0.6)
                f_len = 0.36 * (1.0 - 0.32 * tk)
                ang_up = math.radians(10.0 - 58.0 * tk)
                pts = []
                wids = []
                wgts = []
                for s in range(5):
                    ts = s / 4.0
                    px = ax + sgn * f_len * ts * math.cos(ang_up)
                    py = ay + f_len * ts * math.sin(ang_up)
                    pz = az - 0.040 * ts
                    pts.append((px, py, pz))
                    wids.append(0.048 * math.sin(0.2 + ts * (math.pi - 0.35)))
                    wgts.append((wb, sp2_i, 0.90, 0.10))
                mb.add_ribbon(pts, wids, thick=0.009, uv_u=(0.0, 1.0), uv_v=(0.08, 0.58),
                              weights=wgts, normal_hint=(0.0, 0.1, 1.0))

        # 3. Sculpted Golden-White Knight Pauldrons!
        add_pauldron(1.0, lua_i, y_base=1.355, rx=0.098, ry=0.066, rz=0.090, uv_v=(0.68, 0.98))
        add_pauldron(-1.0, rua_i, y_base=1.355, rx=0.098, ry=0.066, rz=0.090, uv_v=(0.68, 0.98))

    elif char_id == "nyx":
        # 1. Cute 3D Slanted Dark Gothic Beret perched on upper crown! (UV V in [0.04, 0.50])
        nu = 22 if lod == 0 else 12
        nv = 7 if lod == 0 else 4
        rings = []
        for iv in range(nv + 1):
            tv = iv / float(nv)
            phi = tv * math.pi * 0.85
            r = 0.112 * math.sin(phi) + 0.015 * (1.0 - tv)
            h = 0.052 * math.cos(phi)
            row = []
            for iu in range(nu + 1):
                tu = iu / float(nu)
                ang = tu * math.tau
                lx = r * math.sin(ang)
                ly = h
                lz = r * math.cos(ang)
                # Tilt beret charmingly to the side & back
                px = -0.025 + lx * 0.92 - ly * 0.38
                py = 1.655 + lx * 0.38 + ly * 0.92
                pz = -0.032 + lz
                row.append(((px, py, pz), (tu, 0.04 + 0.45 * tv), head_i, head_i, 1.0, 0.0))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=False)
        # 2. 3D Slate-Blue Collar Bow Tie with hanging ribbon tails! (UV V in [0.60, 0.95])
        for sgn in (1.0, -1.0):
            pts = [(0.0, 1.325, 0.088), (sgn * 0.034, 1.330, 0.098), (sgn * 0.048, 1.315, 0.095)]
            mb.add_tube(pts, [0.009, 0.016, 0.009], 6, uv_v_span=(0.60, 0.95), weights=[(sp2_i, sp2_i, 1.0, 0.0)] * 3, cap_end=True)
            tail = [(sgn * 0.010, 1.318, 0.092), (sgn * 0.022, 1.270, 0.102), (sgn * 0.028, 1.222, 0.106)]
            mb.add_ribbon(tail, [0.012, 0.016, 0.014], thick=0.004, uv_v=(0.62, 0.95),
                          weights=[(sp2_i, sp2_i, 1.0, 0.0)] * 3, normal_hint=(0.0, 0.0, 1.0))

    elif char_id == "vesper":
        # 1. DRAMATIC 3D FLARED HIGH STANDING VAMPIRE COLLAR sweeping up behind neck & jaw! (Ref 6.png!)
        nu = 24 if lod == 0 else 14
        nv = 7 if lod == 0 else 4
        rings = []
        for iv in range(nv + 1):
            tv = iv / float(nv)
            row = []
            for iu in range(nu + 1):
                tu = iu / float(nu)
                # Sweeps around back & sides from front-left (+0.85 rad) around back (pi) to front-right (-0.85 rad)
                ang = 0.72 + tu * (math.tau - 1.44)
                # Taller dramatic pointed wings behind ears/head!
                back_peak = 0.70 + 0.45 * math.sin(tu * math.pi)
                y = 1.345 + tv * 0.185 * back_peak
                flare_r = 0.082 + tv * 0.092 * back_peak
                px = flare_r * math.sin(ang) * 1.15
                pz = -0.012 + flare_r * math.cos(ang) * 0.95
                row.append(((px, y, pz), (tu, 0.04 + 0.92 * tv), sp2_i, neck_i, 1.0 - 0.35 * tv, 0.35 * tv))
            rings.append(row)
        mb.add_grid(rings, wrap_u=False, flip=False)

        # 2. Voluminous Sculpted Velvet Hip Bustle Swags framing the open-front crimson gown!
        for sgn, sk_b in ((1.0, bi["Skirt_FL"]), (-1.0, bi["Skirt_FR"])):
            pts = [
                (sgn * 0.115, 0.910, 0.075),
                (sgn * 0.220, 0.825, 0.020),
                (sgn * 0.255, 0.735, -0.065),
                (sgn * 0.175, 0.790, -0.155),
            ]
            mb.add_tube(pts, [0.028, 0.052, 0.058, 0.044], 8 if lod == 0 else 5,
                        uv_v_span=(0.15, 0.85), weights=[(hips_i, sk_b, 0.65, 0.35)] * 4, cap_end=True)

    return mb


def _reshape_base_part(part, char_id):
    """Clone Mireille's anatomical submesh and sculpt silhouette adjustments per character."""
    pos = [list(p) for p in part.pos]
    uv = list(part.uv)
    jnt = list(part.jnt)
    wgt = list(part.wgt)
    tris = list(part.tris)

    if part.name == "M_arm":
        # Mireille has large puff sleeves for |X| in [0.13, 0.28]; smoothly tailor sleeves per character!
        for i, p in enumerate(pos):
            ax = abs(p[0])
            if 0.12 <= ax <= 0.31:
                dy = p[1] - 1.332
                dz = p[2] + 0.012
                r = math.hypot(dy, dz)
                if r > 1e-4:
                    if char_id == "lisette":
                        # Keep cute Victorian maid puff sleeve!
                        target_r = min(r, 0.096)
                    elif char_id in ("isolde", "seraphine"):
                        # Sleek armored vambrace under sculpted 3D pauldron
                        target_r = min(r, 0.046)
                    elif char_id == "akane":
                        # Graceful medium kimono upper sleeve
                        target_r = min(r, 0.056)
                    else:
                        # Fitted gothic long sleeve (Nyx / Vesper)
                        target_r = min(r, 0.043)
                    sc = target_r / r
                    p[1] = 1.332 + dy * sc
                    p[2] = -0.012 + dz * sc
            elif 0.38 <= ax <= 0.56:
                # Forearm sleeve flare for Akane's kimono cuffs & Vesper's gothic cuffs!
                dy = p[1] - 1.330
                dz = p[2] + 0.012
                t_fore = (ax - 0.38) / 0.18
                if char_id == "akane":
                    flare = 1.0 + 0.42 * t_fore
                    p[1] = 1.330 + dy * flare - 0.018 * t_fore
                    p[2] = -0.012 + dz * flare
                elif char_id == "vesper" and ax > 0.50:
                    flare = 1.0 + 0.28 * ((ax - 0.50) / 0.06)
                    p[1] = 1.330 + dy * flare
                    p[2] = -0.012 + dz * flare

    if part.name == "M_body":
        # Strip Mireille's tiny detached 3D shoulder-strap polygons (small dark strips at y > 1.24, |x| in [0.05, 0.12])
        # Identified cleanly by UV: Mireille's body torso maps smoothly with V < 0.98, whereas straps have narrow UV/detached component!
        # Find connected components of M_body and keep the main anatomical torso component!
        adj = [[] for _ in range(len(pos))]
        for ia, ib, ic in tris:
            adj[ia].append(ib); adj[ia].append(ic)
            adj[ib].append(ia); adj[ib].append(ic)
            adj[ic].append(ia); adj[ic].append(ib)
        vis = [False] * len(pos)
        best_comp = set()
        for v_i in range(len(pos)):
            if not vis[v_i]:
                comp = set()
                stk = [v_i]
                vis[v_i] = True
                while stk:
                    cur = stk.pop()
                    comp.add(cur)
                    for nb in adj[cur]:
                        if not vis[nb]:
                            vis[nb] = True
                            stk.append(nb)
                if len(comp) > len(best_comp):
                    best_comp = comp
        tris = [t for t in tris if t[0] in best_comp and t[1] in best_comp and t[2] in best_comp]

    return pos, uv, jnt, wgt, tris


def _bake_tri_rgb(tris, uv, tex_path):
    """Area-averaged RGB color baking per triangle from the 512x512 texture for crisp LOD1 SW rendering."""
    im = Image.open(tex_path).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
    h, w, _ = arr.shape
    out = []
    for ia, ib, ic in tris:
        u0, v0 = uv[ia]
        u1, v1 = uv[ib]
        u2, v2 = uv[ic]
        # 4-sample centroid + midpoints average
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
            r += c[0]; g += c[1]; b += c[2]
        out.append((int(r * 0.25), int(g * 0.25), int(b * 0.25)))
    return out


def _recompute_normals(pos, tris):
    p = np.array(pos, dtype=np.float32)
    n = np.zeros_like(p)
    if tris:
        t = np.array(tris, dtype=np.int32)
        fn = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        np.add.at(n, t[:, 0], fn)
        np.add.at(n, t[:, 1], fn)
        np.add.at(n, t[:, 2], fn)
    lens = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.where(lens > 1e-6, n / np.maximum(lens, 1e-6), np.array([0.0, 1.0, 0.0], dtype=np.float32))
    return [tuple(map(float, row)) for row in n]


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
        meta["parts"].append({
            "name": pd["name"],
            "texture": pd["texture"],
            "n_verts": nv,
            "n_tris": nt,
        })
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


# Per-character silhouette proportions: (height_scale, width_scale, head_scale)
CHAR_PROPORTIONS = {
    "lisette":   (0.92, 0.94, 1.07),
    "isolde":    (1.05, 1.01, 0.98),
    "akane":     (0.94, 0.98, 1.03),
    "seraphine": (1.04, 1.02, 0.99),
    "nyx":       (0.96, 0.94, 1.03),
    "vesper":    (1.04, 0.99, 0.98),
}


def build_character_qbm(char_id, base_lod0, base_lod1):
    # 1. Generate all 9 PBR-baked textures first so we can area-bake tri_rgb accurately!
    generate_character_textures(char_id, TEXTURES_DIR)

    h_sc, w_sc, hd_sc = CHAR_PROPORTIONS[char_id]

    for lod, base_model in ((0, base_lod0), (1, base_lod1)):
        bones = copy.deepcopy(base_model.bones)
        bi = {b["name"]: i for i, b in enumerate(bones)}

        # Add Wing_L (35) and Wing_R (36) bones on Seraphine matching engine/character_motion.py!
        if char_id == "seraphine":
            sp2 = bi["Spine2"]
            bones.append({"name": "Wing_L", "parent": sp2, "head": [0.065, 1.325, -0.108]})
            bones.append({"name": "Wing_R", "parent": sp2, "head": [-0.065, 1.325, -0.108]})
            bi["Wing_L"] = len(bones) - 2
            bi["Wing_R"] = len(bones) - 1

        # Build bespoke sculpted geometry submeshes in base coordinate space first
        hair_mb = build_hair(char_id, bi, lod)
        skirt_mb, lace_mb = build_skirt_and_lace(char_id, bi, lod)
        acc_mb = build_accessories(char_id, bi, lod)

        parts_out = []
        base_parts = {p.name: p for p in base_model.parts}
        part_order = ["M_head", "M_hair", "M_body", "M_skirt", "M_lace", "M_arm", "M_legs", "M_boots", "M_accessories"]
        tex_suffix = {
            "M_head": "head", "M_hair": "hair", "M_body": "body", "M_skirt": "skirt",
            "M_lace": "lace", "M_arm": "arm", "M_legs": "legs", "M_boots": "boots", "M_accessories": "accessories",
        }

        head_pivot = (0.0, 1.452, -0.002)

        def scale_pt(p, is_head_group=False):
            x, y, z = p
            if is_head_group:
                # Apply delicate anime head-proportion scaling around Head pivot
                x = head_pivot[0] + (x - head_pivot[0]) * hd_sc
                y = head_pivot[1] + (y - head_pivot[1]) * hd_sc
                z = head_pivot[2] + (z - head_pivot[2]) * hd_sc
            return (x * w_sc, y * h_sc, z * w_sc)

        for pname in part_order:
            tex_file = f"{char_id}_{tex_suffix[pname]}.png"
            tex_path = os.path.join(TEXTURES_DIR, tex_file)
            is_head_g = pname in ("M_head", "M_hair")

            if pname == "M_hair":
                pos = [scale_pt(p, True) for p in hair_mb.pos]
                uv, jnt, wgt, tris = hair_mb.uv, hair_mb.jnt, hair_mb.wgt, hair_mb.tris
                norm = _recompute_normals(pos, tris)
            elif pname == "M_skirt":
                pos = [scale_pt(p, False) for p in skirt_mb.pos]
                uv, jnt, wgt, tris = skirt_mb.uv, skirt_mb.jnt, skirt_mb.wgt, skirt_mb.tris
                norm = _recompute_normals(pos, tris)
            elif pname == "M_lace":
                pos = [scale_pt(p, False) for p in lace_mb.pos]
                uv, jnt, wgt, tris = lace_mb.uv, lace_mb.jnt, lace_mb.wgt, lace_mb.tris
                norm = _recompute_normals(pos, tris)
            elif pname == "M_accessories":
                # Scale head-mounted accessories with head_scale so crowns/horns/beret/halo align cleanly!
                pos = []
                for idx, p in enumerate(acc_mb.pos):
                    j0 = acc_mb.jnt[idx][0]
                    pos.append(scale_pt(p, is_head_group=(j0 == bi["Head"])))
                uv, jnt, wgt, tris = acc_mb.uv, acc_mb.jnt, acc_mb.wgt, acc_mb.tris
                norm = _recompute_normals(pos, tris)
            else:
                bp = base_parts[pname]
                raw_pos, uv, jnt, wgt, tris = _reshape_base_part(bp, char_id)
                pos = [scale_pt(p, is_head_g) for p in raw_pos]
                norm = _recompute_normals(pos, tris) if pname == "M_arm" else list(bp.norm)

            tri_rgb = _bake_tri_rgb(tris, uv, tex_path)
            parts_out.append({
                "name": pname,
                "texture": tex_file,
                "pos": pos,
                "norm": norm,
                "uv": uv,
                "jnt": jnt,
                "wgt": wgt,
                "tris": tris,
                "tri_rgb": tri_rgb,
            })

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
        print(f"Built {os.path.basename(out_path):22s} | bones={len(bones):2d} | verts={total_v:4d} | tris={total_t:4d} | {os.path.getsize(out_path):6d} bytes")


def main():
    base_lod0 = RiggedModel(os.path.join(MODELS_DIR, "mireille_lod0.qbm"))
    base_lod1 = RiggedModel(os.path.join(MODELS_DIR, "mireille_lod1.qbm"))
    for cid in ("lisette", "isolde", "akane", "seraphine", "nyx", "vesper"):
        build_character_qbm(cid, base_lod0, base_lod1)


if __name__ == "__main__":
    main()
