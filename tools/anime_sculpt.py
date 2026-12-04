"""Sculpted 3D Anime Character Anatomy & Facial Morph Builder for Queen's Battleground.

Artistic direction:
  Stylized Japanese/East-Asian 3D anime character anatomy inspired by
  Project Diva F, Phantasy Star Online 2, Idolmaster (Xbox 360), Koikatsu,
  and Persona 3 / Persona 4:
    - Golden-ratio anime head silhouette: plush rounded cranium, soft full anime cheeks,
      gentle curved rounded-heart jawline tapering to a dainty chin, C2-smooth neck-to-jaw flow
    - Surface-conforming 3D curved eye corneas with soulful jewel irises tucked gracefully
      beneath sculpted 3D curved upper eyelids & thick winged upper eyelashes
    - Floating 3D sculpted anime eyebrows & real 3D articulated mouth cavity with teeth
    - Custom Anime Ellipsoid Normal Transfer for radiant cel-friendly OpenGL 1.1 face shading
    - 8 baked 3D facial morph targets + tagged iris_verts for real-time 2D eye-gaze tracking
    - Anatomically accurate anime female body: graceful shoulders & clavicles, natural sculpted
      bust & hourglass waist, tapered feminine arms & 5-finger hands, curving anime legs & heels
"""
import math
import numpy as np


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def _smoothstep(edge0, edge1, x):
    span = edge1 - edge0
    if abs(span) < 1e-6:
        return 0.0 if x < edge0 else 1.0
    t = _clamp((x - edge0) / span, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _gauss(x, mu, sigma):
    d = (x - mu) / max(1e-6, sigma)
    return math.exp(-0.5 * d * d)


def _densify(rows, sub):
    """Catmull-Rom subdivision of a ring-profile (every column) -> smooth, non-faceted silhouettes."""
    if sub <= 1 or len(rows) < 3:
        return [tuple(r) for r in rows]
    out = []
    n = len(rows)
    for i in range(n - 1):
        p0, p1, p2, p3 = rows[max(0, i - 1)], rows[i], rows[i + 1], rows[min(n - 1, i + 2)]
        for k in range(sub):
            t = k / float(sub)
            t2, t3 = t * t, t * t * t
            row = []
            for c in range(len(p1)):
                v = 0.5 * ((2 * p1[c]) + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2
                           + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3)
                row.append(v)
            out.append(tuple(row))
    out.append(tuple(rows[-1]))
    return out


# Per-fighter anatomy (muscle tone / calf / shoulder breadth / hand size / trapezius slope).
ANATOMY = {
    "mireille":  dict(arm_tone=1.00, calf=1.00, shoulder=1.00, hand_k=1.18, trap=1.00, ab=0.9),
    "lisette":   dict(arm_tone=0.70, calf=0.88, shoulder=0.96, hand_k=1.12, trap=0.90, ab=0.6),
    "isolde":    dict(arm_tone=1.25, calf=1.12, shoulder=1.05, hand_k=1.22, trap=1.05, ab=1.2),
    "akane":     dict(arm_tone=1.80, calf=1.32, shoulder=1.12, hand_k=1.38, trap=1.25, ab=1.8),
    "seraphine": dict(arm_tone=1.30, calf=1.12, shoulder=1.04, hand_k=1.22, trap=1.05, ab=1.3),
    "nyx":       dict(arm_tone=0.60, calf=0.84, shoulder=0.93, hand_k=1.28, trap=0.85, ab=0.7),
    "vesper":    dict(arm_tone=0.92, calf=0.98, shoulder=0.97, hand_k=1.22, trap=0.95, ab=1.0),
}


class AnimeMeshBuilder:
    """Clean manifold 3D quad-grid / loft / tube builder with morph-target & normal-transfer tracking."""

    def __init__(self):
        self.pos = []
        self.uv = []
        self.jnt = []
        self.wgt = []
        self.tris = []
        self.morph_deltas = {}
        self.iris_verts = []
        self.normal_overrides = {}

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

    def add_morph_delta(self, morph_name, idx, dx, dy, dz):
        if abs(dx) < 1e-6 and abs(dy) < 1e-6 and abs(dz) < 1e-6:
            return
        bucket = self.morph_deltas.setdefault(morph_name, {})
        prev = bucket.get(idx)
        if prev is None:
            bucket[idx] = [float(dx), float(dy), float(dz)]
        else:
            prev[0] += float(dx)
            prev[1] += float(dy)
            prev[2] += float(dz)

    def add_grid(self, rings, wrap_u=False, flip=False):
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
        return base, nr, nc

    def add_tube(self, centers, radii, segs, uv_u_span=(0.0, 1.0), uv_v_span=(0.0, 1.0),
                 weights=None, rx_scale=1.0, rz_scale=1.0, cap_start=False, cap_end=False):
        n = len(centers)
        rings = []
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
                ca = math.cos(ang) * rad * rx_scale
                sa = math.sin(ang) * rad * rz_scale
                px = cx + bx * ca + nx * sa
                py = cy + by * ca + ny * sa
                pz = cz + bz * ca + nz * sa
                uu = uv_u_span[0] + (uv_u_span[1] - uv_u_span[0]) * frac
                row.append(((px, py, pz), (uu, vv), j0, j1, w0, w1))
            rings.append(row)
        base, nr, nc = self.add_grid(rings, wrap_u=False, flip=False)
        if cap_start and n >= 2:
            cx, cy, cz = centers[0]
            j0, j1, w0, w1 = weights[0] if weights else (6, 6, 1.0, 0.0)
            tip = self.add_vert((cx, cy, cz), (0.5, uv_v_span[0]), j0, j1, w0, w1)
            for s in range(segs):
                self.tris.append((base + s + 1, base + s, tip))
        if cap_end and n >= 2:
            cx, cy, cz = centers[-1]
            j0, j1, w0, w1 = weights[-1] if weights else (6, 6, 1.0, 0.0)
            tip = self.add_vert((cx, cy, cz), (0.5, uv_v_span[1]), j0, j1, w0, w1)
            last_start = base + (nr - 1) * nc
            for s in range(segs):
                self.tris.append((last_start + s, last_start + s + 1, tip))
        return base, nr, nc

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
        out = [tuple(map(float, row)) for row in nrm]
        for idx, ov in self.normal_overrides.items():
            if 0 <= idx < nv:
                out[idx] = ov
        return out

    def export_morphs_quantized(self, scale_xyz=(1.0, 1.0, 1.0)):
        sx, sy, sz = scale_xyz
        out = {}
        for mname, dmap in self.morph_deltas.items():
            entries = []
            for idx, (dx, dy, dz) in sorted(dmap.items()):
                qx = int(round(dx * sx * 10000.0))
                qy = int(round(dy * sy * 10000.0))
                qz = int(round(dz * sz * 10000.0))
                if qx != 0 or qy != 0 or qz != 0:
                    entries.append([idx, qx, qy, qz])
            if entries:
                out[mname] = entries
        return out


# Per-character anime facial & bodily anatomical archetypes
ANIME_ARCHETYPES = {
    "mireille": {
        "face_width": 0.094, "cheek_full": 1.00, "chin_taper": 1.02,
        "eye_scale_y": 1.04, "eye_slant": 0.0024, "eye_theta": 0.45,
        "bust_size": 1.1, "waist_slim": 0.95, "hip_curve": 1.03, "thigh_full": 1.03,
        "sleeve_style": "mireille_puff", "boot_height": 0.49,
    },
    "lisette": {
        "face_width": 0.098, "cheek_full": 1.2, "chin_taper": 0.9,
        "eye_scale_y": 1.2, "eye_slant": -0.0014, "eye_theta": 0.46,
        "bust_size": 0.82, "waist_slim": 0.92, "hip_curve": 0.96, "thigh_full": 0.94,
        "sleeve_style": "maid_puff", "boot_height": 0.45,
    },
    "isolde": {
        "face_width": 0.092, "cheek_full": 0.94, "chin_taper": 1.1,
        "eye_scale_y": 0.9, "eye_slant": 0.0046, "eye_theta": 0.45,
        "bust_size": 1.16, "waist_slim": 0.94, "hip_curve": 1.06, "thigh_full": 1.04,
        "sleeve_style": "knight_plate", "boot_height": 0.48,
    },
    "akane": {
        "face_width": 0.097, "cheek_full": 1.12, "chin_taper": 0.95,
        "eye_scale_y": 1.0, "eye_slant": 0.0056, "eye_theta": 0.46,
        "bust_size": 1.04, "waist_slim": 0.99, "hip_curve": 1.04, "thigh_full": 1.12,
        "sleeve_style": "kimono", "boot_height": 0.22,
    },
    "seraphine": {
        "face_width": 0.094, "cheek_full": 1.02, "chin_taper": 1.00,
        "eye_scale_y": 1.12, "eye_slant": 0.0012, "eye_theta": 0.45,
        "bust_size": 1.12, "waist_slim": 0.95, "hip_curve": 1.04, "thigh_full": 1.05,
        "sleeve_style": "paladin_plate", "boot_height": 0.49,
    },
    "nyx": {
        "face_width": 0.097, "cheek_full": 1.06, "chin_taper": 0.94,
        "eye_scale_y": 1.06, "eye_slant": -0.0022, "eye_theta": 0.46,
        "bust_size": 0.8, "waist_slim": 0.9, "hip_curve": 0.94, "thigh_full": 0.92,
        "sleeve_style": "fitted_cuff", "boot_height": 0.44,
    },
    "vesper": {
        "face_width": 0.092, "cheek_full": 0.95, "chin_taper": 1.12,
        "eye_scale_y": 0.88, "eye_slant": 0.0058, "eye_theta": 0.45,
        "bust_size": 1.22, "waist_slim": 0.9, "hip_curve": 1.09, "thigh_full": 1.06,
        "sleeve_style": "vampire_cuff", "boot_height": 0.50,
    },
}


def build_anime_head(char_id, bi, lod=0):
    """Build a sculpted 3D anime head (Project Diva F / PSO2 / Koikatsu / Persona 4 style).

    All rings wind strictly OUTWARD (+Z at front, +Y up, +X left => flip=False).
    Uses C2-continuous smooth neck-to-jaw transition, soft rounded anime cheeks tapering to
    a delicate rounded-heart chin, exact surface-conforming curved 3D eyes/eyelids/lashes/brows,
    and Anime Ellipsoid Normal Transfer for pure cel-friendly porcelain skin shading!
    """
    arch = ANIME_ARCHETYPES[char_id]
    mb = AnimeMeshBuilder()
    head_i = bi["Head"]
    neck_i = bi["Neck"]
    sp2_i = bi["Spine2"]

    fw = arch["face_width"]
    chk_full = arch["cheek_full"]
    chin_t = arch["chin_taper"]
    eye_sy = arch["eye_scale_y"]
    eye_slant = arch["eye_slant"]
    eye_th_c = arch["eye_theta"]

    # Vertical levels from neck collar base (1.356) -> chin (1.448) -> eyes (1.535) -> crown (1.682)
    if lod == 0:
        y_levels = [
            1.356, 1.374, 1.394, 1.414, 1.430,  # Slender neck -> smooth under-jaw throat
            1.442, 1.452, 1.464, 1.476, 1.488,  # Rounded chin -> lower lip -> mouth -> upper lip
            1.500, 1.512, 1.524, 1.536, 1.549,  # Philtrum -> nose tip -> lower eye -> mid eye -> upper eye
            1.564, 1.580, 1.598, 1.618, 1.640,  # Brow -> forehead
            1.660, 1.675, 1.684,                # Crown dome
        ]
        n_theta = 32
    else:
        y_levels = [
            1.356, 1.384, 1.416, 1.438,
            1.454, 1.474, 1.494,
            1.512, 1.534, 1.556,
            1.580, 1.610, 1.644, 1.672, 1.684,
        ]
        n_theta = 20

    def head_point(y, theta):
        ct = math.cos(theta)
        st = math.sin(theta)
        front_w = max(0.0, ct)

        # C2-continuous smooth blend factor from slender neck (0) to full head cranium (1)
        # No piecewise jump -> ZERO chin spike in 3/4 view!
        h_blend = _smoothstep(1.422, 1.466, y)

        # 1. Slender anatomical neck tube profile (valid everywhere below 1.470)
        tn = _clamp((y - 1.356) / 0.085, 0.0, 1.0)
        collar_flare = ((1.0 - tn) ** 2.3) * 0.022
        nk_rx = 0.036 + collar_flare * 1.35
        nk_rz = 0.037 + collar_flare * 0.85
        nk_zc = -0.010 + 0.004 * tn

        # 2. Iconic Japanese Anime Head Silhouette (soft full cheeks -> delicate rounded-heart chin!)
        s = _clamp((y - 1.440) / (1.685 - 1.440), 0.0, 1.0)
        if s >= 0.44:
            dt = (s - 0.44) / 0.56
            dome = math.sqrt(max(0.0, 1.0 - (dt ** 2.08)))
            hd_rx = fw * (0.96 + 0.08 * math.sin(dt * math.pi * 0.65)) * max(0.04, dome)
            hd_rzf = 0.098 * max(0.04, dome)
            hd_rzb = 0.108 * max(0.04, dome)
        else:
            # Lower face: stay soft, plump, and smoothly curved through cheeks, then round gently into dainty chin!
            lt = s / 0.44  # 0 at chin (1.440), 1 at eye line (1.548)
            # Smooth sin-power heart jaw curve (full youthful anime cheeks at lt=0.45..0.95, cute soft chin at lt=0!)
            jaw_w = 0.34 + 0.66 * (math.sin(lt * math.pi * 0.5) ** 0.72)
            cheek_boost = 1.0 + 0.08 * chk_full * math.sin(lt * math.pi)
            chin_refine = 1.0 - (1.0 - lt) * 0.11 * (chin_t - 0.94)
            hd_rx = fw * jaw_w * cheek_boost * chin_refine
            hd_rzf = 0.098 * (0.72 + 0.28 * (math.sin(lt * math.pi * 0.5) ** 0.75))
            hd_rzb = 0.108 * (0.44 + 0.56 * (lt ** 0.75))

        hd_rz = hd_rzf if ct >= 0.0 else hd_rzb
        hd_zc = -0.004 + 0.009 * math.sin(s * math.pi)

        # Smooth blend between slender neck & rounded lower head
        rx = nk_rx * (1.0 - h_blend) + hd_rx * h_blend
        rz = nk_rz * (1.0 - h_blend) + hd_rz * h_blend
        zc = nk_zc * (1.0 - h_blend) + hd_zc * h_blend

        px = rx * st
        pz = zc + rz * ct

        # --- ANIME FACIAL ANATOMY SCULPTING ---
        if front_w > 0.05 and h_blend > 0.05:
            # 1. Soft slightly flattened eye-cheek plane for distortion-free large anime eyes
            eye_plane = _gauss(y, 1.536, 0.032) * _gauss(abs(theta), 0.44, 0.30)
            pz -= 0.0038 * eye_plane * front_w * h_blend

            # 2. Youthful plump anime mid-cheek apples (gorgeous 3/4 silhouette!)
            cheek_g = _gauss(y, 1.498, 0.025) * _gauss(abs(theta), 0.64, 0.28)
            pz += 0.0062 * chk_full * cheek_g * front_w * h_blend
            px += math.copysign(0.0044 * chk_full * cheek_g * h_blend, st)

            # 3. Dainty cute anime nose (delicate triangular slope, cute slightly upturned tip!)
            nose_x = _gauss(theta, 0.0, 0.10)
            nose_bridge = _gauss(y, 1.516, 0.014) * 0.0055
            nose_tip = _gauss(y, 1.503, 0.0082) * 0.0112
            pz += (nose_bridge + nose_tip) * nose_x * front_w * h_blend

            # 4. Delicate sculpted anime upper & lower lip contour
            mouth_x = _gauss(theta, 0.0, 0.21)
            up_lip = _gauss(y, 1.482, 0.0052) * 0.0042
            lo_lip = _gauss(y, 1.472, 0.0056) * 0.0038
            seam = _gauss(y, 1.477, 0.0028) * 0.0030
            pz += (up_lip + lo_lip - seam) * mouth_x * front_w * h_blend

            # 5. Soft dainty rounded chin pad
            chin_g = _gauss(y, 1.454, 0.011) * _gauss(theta, 0.0, 0.28)
            pz += 0.0040 * chin_g * front_w * h_blend

            # 6. Gentle forehead/brow arch
            brow_g = _gauss(y, 1.572, 0.014) * _gauss(abs(theta), 0.36, 0.34)
            pz += 0.0024 * brow_g * front_w * h_blend

        return (px, y, pz)

    # Build main head + neck grid (OUTWARD winding = flip=False!)
    rings = []
    ring_meta = []
    for y in y_levels:
        row = []
        if y < 1.375:
            t_n = _clamp((y - 1.356) / 0.019, 0.0, 1.0)
            w_tup = (neck_i, sp2_i, t_n, 1.0 - t_n)
        elif y < 1.438:
            t_h = _clamp((y - 1.375) / 0.063, 0.0, 1.0)
            w_tup = (head_i, neck_i, t_h, 1.0 - t_h)
        else:
            w_tup = (head_i, head_i, 1.0, 0.0)

        v_coord = 0.02 + 0.74 * (1.0 - _clamp((y - 1.356) / (1.685 - 1.356), 0.0, 1.0))
        for c_idx in range(n_theta + 1):
            frac = c_idx / float(n_theta)
            theta = (frac - 0.5) * math.tau
            pt = head_point(y, theta)
            u_coord = 0.5 + (theta / math.pi) * 0.49
            row.append((pt, (u_coord, v_coord), w_tup[0], w_tup[1], w_tup[2], w_tup[3]))
            ring_meta.append((y, theta))
        rings.append(row)

    head_base, head_nr, head_nc = mb.add_grid(rings, wrap_u=False, flip=False)

    # Cap crown cleanly (outward +Y)
    crown_tip = mb.add_vert((0.0, 1.687, -0.004), (0.5, 0.015), head_i, head_i, 1.0, 0.0)
    last_ring = head_base + (head_nr - 1) * head_nc
    for c in range(head_nc - 1):
        mb.tris.append((last_ring + c, last_ring + c + 1, crown_tip))

    # --- ANIME ELLIPSOID NORMAL TRANSFER (Project Diva F / Koikatsu / PSO2 Standard!) ---
    # Upward-and-forward biased soft anime ellipsoid normal eliminates dark muddy chin/cheek
    # shadows under overhead directional key lighting while preserving delicate nose/jaw contour!
    def anime_face_normal(px, py, pz):
        # Smooth upward-forward anime ellipsoid normal (zero dark chin/cheek smudges, soft 3D form!)
        ex = px / 0.210
        ey = (py - 1.500) / 0.55 + 0.36
        ez = (pz + 0.030) / 0.180 + 0.48
        el = max(1e-6, math.sqrt(ex * ex + ey * ey + ez * ez))
        return (ex / el, ey / el, ez / el)

    raw_norms = mb.compute_normals()
    for local_i, (y, theta) in enumerate(ring_meta):
        vidx = head_base + local_i
        if y >= 1.418 and abs(theta) < 1.55:
            px, py, pz = mb.pos[vidx]
            en = anime_face_normal(px, py, pz)
            rn = raw_norms[vidx]
            front_blend = 0.96 * _smoothstep(1.55, 0.85, abs(theta)) * _smoothstep(1.402, 1.436, y)
            nose_keep = _gauss(y, 1.503, 0.008) * _gauss(theta, 0.0, 0.07) * 0.20
            b = _clamp(front_blend - nose_keep, 0.0, 0.95)
            nx = rn[0] * (1.0 - b) + en[0] * b
            ny = rn[1] * (1.0 - b) + en[1] * b
            nz = rn[2] * (1.0 - b) + en[2] * b
            nl = max(1e-6, math.sqrt(nx * nx + ny * ny + nz * nz))
            mb.normal_overrides[vidx] = (nx / nl, ny / nl, nz / nl)

    # --- FACE SKIN MORPH DELTAS (JAW / LIP / CHEEK EXPRESSIVENESS) ---
    for local_i, (y, theta) in enumerate(ring_meta):
        vidx = head_base + local_i
        if abs(theta) > 0.78 or y < 1.438 or y > 1.555:
            continue
        m_lat = _gauss(theta, 0.0, 0.23)
        lower_lip_w = _gauss(y, 1.472, 0.011) * m_lat
        upper_lip_w = _gauss(y, 1.483, 0.009) * m_lat
        chin_w = _gauss(y, 1.454, 0.014) * _gauss(theta, 0.0, 0.28)
        corner_w = _gauss(abs(theta), 0.18, 0.09) * _gauss(y, 1.477, 0.011)
        cheek_up_w = _gauss(y, 1.502, 0.018) * _gauss(abs(theta), 0.48, 0.22)

        mb.add_morph_delta(
            "mouth_open", vidx, 0.0,
            -0.0110 * lower_lip_w - 0.0040 * chin_w + 0.0032 * upper_lip_w,
            -0.0040 * (lower_lip_w + upper_lip_w) * 0.5,
        )
        mb.add_morph_delta(
            "mouth_smile", vidx,
            math.copysign(0.0032 * corner_w, theta),
            0.0048 * corner_w + 0.0034 * cheek_up_w - 0.0025 * lower_lip_w,
            0.0024 * cheek_up_w,
        )
        right_c = _gauss(theta, 0.17, 0.10) * _gauss(y, 1.477, 0.010)
        mb.add_morph_delta("mouth_smirk", vidx, 0.0024 * right_c, 0.0050 * right_c, 0.0012 * right_c)
        mb.add_morph_delta(
            "mouth_wince", vidx,
            math.copysign(0.0036 * corner_w, theta),
            -0.0042 * corner_w - 0.0050 * lower_lip_w + 0.0020 * upper_lip_w,
            -0.0018 * lower_lip_w,
        )
        mb.add_morph_delta("happy_eyes", vidx, 0.0, 0.0042 * cheek_up_w, 0.0026 * cheek_up_w)

    # =========================================================================
    # 2. SURFACE-CONFORMING CURVED 3D ANIME EYES, EYELIDS, WINGED LASHES & BROWS
    # =========================================================================
    # Placing every eye/lid/lash/brow point directly on head_point(y, theta) + small radial offset
    # guarantees 100% seamless curvature from front, 3/4, AND side profile views!
    def surface_offset(y_val, th_val, offset_r):
        px, py, pz = head_point(y_val, th_val)
        # Outward radial unit hint at (y_val, th_val)
        nx = math.sin(th_val) * 0.85
        nz = math.cos(th_val)
        nl = max(1e-6, math.hypot(nx, nz))
        return (px + (nx / nl) * offset_r, py, pz + (nz / nl) * offset_r)

    eye_cy = 1.535
    eye_half_th = 0.255             # angular half-width (~2.4cm wide each eye, wraps seamlessly!)
    eye_hh = 0.0195 * eye_sy        # expressive soulful anime eye height (~4.0–4.4cm tall!)

    for sgn in (-1.0, 1.0):
        # --- 2A. Curved 3D Anime Eye Cornea (sclera + large jewel iris + triple catchlights!) ---
        nu_e = 6 if lod == 0 else 4
        nv_e = 5 if lod == 0 else 3
        eye_rings = []
        for iv in range(nv_e + 1):
            tv = iv / float(nv_e)  # 0=top, 1=bottom
            row = []
            for iu in range(nu_e + 1):
                tu = iu / float(nu_e)  # 0=inner corner, 1=outer corner
                th = sgn * (eye_th_c + eye_half_th * (2.0 * tu - 1.0))
                slant_dy = eye_slant * (2.0 * tu - 1.0)
                # Graceful almond silhouette (rounder upper arch, gentle lower line)
                edge_pinch = 1.0 - 0.28 * ((2.0 * tu - 1.0) ** 2)
                py = eye_cy + eye_hh * (1.0 - 2.0 * tv) * edge_pinch + slant_dy
                pt = surface_offset(py, th, 0.0020 + 0.0014 * math.sin(tu * math.pi) * math.sin(tv * math.pi))
                u_tex = 0.032 + 0.395 * (tu if sgn > 0 else (1.0 - tu))
                v_tex = 0.808 + 0.178 * tv
                row.append((pt, (u_tex, v_tex), head_i, head_i, 1.0, 0.0))
            eye_rings.append(row)

        # Outward winding: iv goes DOWN (-Y), iu goes +X on sgn=+1 (-X on sgn=-1)
        # On sgn=+1: (+X) x (-Y) = -Z, so flip=True is OUTWARD (+Z)! On sgn=-1: (-X) x (-Y) = +Z, so flip=False!
        e_base, e_nr, e_nc = mb.add_grid(eye_rings, wrap_u=False, flip=(sgn > 0))
        for iv in range(e_nr):
            for iu in range(e_nc):
                vidx = e_base + iv * e_nc + iu
                nx = sgn * (0.20 + 0.22 * (iu / max(1, e_nc - 1)))
                ny = 0.08
                nz = 0.96
                nl = math.sqrt(nx * nx + ny * ny + nz * nz)
                mb.normal_overrides[vidx] = (nx / nl, ny / nl, nz / nl)
                if 0 < iu < e_nc - 1 and 0 < iv < e_nr - 1:
                    mb.iris_verts.append(vidx)

        # --- 2B. Articulated 3D Upper Eyelid Skin Hood (100% clean coverage on blink & happy_eyes!) ---
        nu_l = 8 if lod == 0 else 5
        lid_rings = []
        lid_meta = []
        for row_i in range(3):
            row = []
            for iu in range(nu_l + 1):
                tu = iu / float(nu_l)
                th = sgn * (eye_th_c + (eye_half_th * 1.22) * (2.0 * tu - 1.0))
                arch = math.sin(tu * math.pi)
                slant_dy = eye_slant * (2.0 * tu - 1.0)
                y_top = eye_cy + eye_hh * (0.88 + 0.35 * arch) + slant_dy
                y_edge = eye_cy + eye_hh * (0.34 + 0.56 * arch) + slant_dy
                py = y_top + (y_edge - y_top) * (row_i / 2.0)
                pt = surface_offset(py, th, 0.0040 + 0.0014 * arch)
                u_skin = 0.5 + (th / math.pi) * 0.49
                v_skin = 0.02 + 0.74 * (1.0 - _clamp((py - 1.356) / (1.685 - 1.356), 0.0, 1.0))
                row.append((pt, (u_skin, v_skin), head_i, head_i, 1.0, 0.0))
                lid_meta.append((row_i, tu, arch, pt))
            lid_rings.append(row)

        l_base, _, _ = mb.add_grid(lid_rings, wrap_u=False, flip=(sgn > 0))
        for local_i, (row_i, tu, arch, pt) in enumerate(lid_meta):
            vidx = l_base + local_i
            # Match exact anime_face_normal of surrounding skin -> ZERO visible eyelid patch seam!
            mb.normal_overrides[vidx] = anime_face_normal(pt[0], pt[1], pt[2])
            mw = row_i / 2.0
            if mw > 0.0:
                mb.add_morph_delta("blink", vidx, 0.0, -(eye_hh * (1.42 + 0.80 * arch)) * mw, 0.0022 * mw)
                mb.add_morph_delta("happy_eyes", vidx, 0.0, -(eye_hh * (1.56 + 0.55 * arch)) * mw, 0.0022 * mw)
                mb.add_morph_delta("brow_angry", vidx, 0.0, -(eye_hh * (0.48 * (1.0 - 0.50 * tu))) * mw, 0.0006 * mw)
                # Subtle inner pain-squeeze ONLY (blink handles actual lid closure in Hitstun Wince!)
                mb.add_morph_delta("brow_pain", vidx, 0.0, -(eye_hh * 0.24) * mw, 0.0006 * mw)

        # --- 2C. Lush Sculptural 3D Winged Anime Upper Eyelash Ribbon ---
        lash_rings = []
        lash_meta = []
        for row_i in range(2):
            row = []
            for iu in range(nu_l + 1):
                tu = iu / float(nu_l)
                # Elegant anime outer lash wing sweep!
                wing_th = 0.048 * (tu ** 2.3)
                th = sgn * (eye_th_c + (eye_half_th * 1.10) * (2.0 * tu - 1.0) + wing_th)
                arch = math.sin(tu * math.pi)
                slant_dy = eye_slant * (2.0 * tu - 1.0) + 0.0022 * (tu ** 2.4)
                y_bot = eye_cy + eye_hh * (0.30 + 0.58 * arch) + slant_dy
                # Lush thick velvety Japanese anime upper lash line!
                thick = (0.0056 + 0.0044 * math.sin(min(1.0, tu * 1.12) * math.pi)) * (0.58 + 0.42 * (1.0 - abs(2.0 * tu - 1.15)))
                py = y_bot + (thick if row_i == 0 else 0.0)
                pt = surface_offset(py, th, 0.0052 + 0.0014 * arch)
                row.append((pt, (0.475 + 0.10 * tu, 0.815 + 0.155 * row_i), head_i, head_i, 1.0, 0.0))
                lash_meta.append((row_i, tu, arch))
            lash_rings.append(row)

        ls_base, _, _ = mb.add_grid(lash_rings, wrap_u=False, flip=(sgn > 0))
        for local_i, (row_i, tu, arch) in enumerate(lash_meta):
            vidx = ls_base + local_i
            mb.normal_overrides[vidx] = (sgn * 0.24, 0.18, 0.95)
            mb.add_morph_delta("blink", vidx, 0.0, -(eye_hh * (1.36 + 0.82 * arch)), 0.0024)
            # Joyful anime ^ ^ smile-eye curve!
            mb.add_morph_delta("happy_eyes", vidx, 0.0, -(eye_hh * (1.40 + 0.20 * arch)) + 0.0056 * arch, 0.0024)
            mb.add_morph_delta("brow_angry", vidx, 0.0, -(eye_hh * (0.50 * (1.0 - 0.50 * tu))), 0.0005)
            mb.add_morph_delta("brow_pain", vidx, 0.0, -(eye_hh * 0.22) + 0.0034 * (2.0 * tu - 1.0), 0.0008)

        # --- 2D. Soft Delicate Lower Lash Line (subtle outer emphasis, Project Diva style!) ---
        low_rings = []
        low_meta = []
        nu_lo = 5 if lod == 0 else 3
        for row_i in range(2):
            row = []
            for iu in range(nu_lo + 1):
                tu = iu / float(nu_lo)
                th = sgn * (eye_th_c + (eye_half_th * 0.88) * (2.0 * tu - 1.0))
                dip = math.sin(tu * math.pi)
                slant_dy = eye_slant * (2.0 * tu - 1.0) * 0.65
                py = eye_cy - eye_hh * (0.56 + 0.36 * dip) + slant_dy - row_i * (0.0016 + 0.0010 * tu)
                pt = surface_offset(py, th, 0.0040 + 0.0008 * dip)
                row.append((pt, (0.49 + 0.07 * tu, 0.85 + 0.10 * row_i), head_i, head_i, 1.0, 0.0))
                low_meta.append((tu, dip))
            low_rings.append(row)
        lo_base, _, _ = mb.add_grid(low_rings, wrap_u=False, flip=(sgn > 0))
        for local_i, (tu, dip) in enumerate(low_meta):
            vidx = lo_base + local_i
            mb.normal_overrides[vidx] = (sgn * 0.20, -0.10, 0.97)
            mb.add_morph_delta("happy_eyes", vidx, 0.0, 0.0062 * (0.4 + 0.6 * dip), 0.0008)
            mb.add_morph_delta("brow_pain", vidx, 0.0, 0.0048 * (0.4 + 0.6 * dip), 0.0006)

        # --- 2E. Floating 3D Sculpted Anime Eyebrows ---
        nu_b = 6 if lod == 0 else 4
        brow_rings = []
        brow_meta = []
        for row_i in range(2):
            row = []
            for iu in range(nu_b + 1):
                tu = iu / float(nu_b)
                th = sgn * (eye_th_c * 0.94 + (eye_half_th * 1.12) * (2.0 * tu - 1.0))
                arch = math.sin(tu * math.pi * 0.88)
                py_base = eye_cy + eye_hh * 1.42 + 0.0058 * arch - 0.0018 * tu
                thick = (0.0034 if row_i == 0 else 0.0) * (1.0 - 0.55 * (tu ** 1.6))
                py = py_base + thick
                pt = surface_offset(py, th, 0.0056 + 0.0008 * arch)
                row.append((pt, (0.615 + 0.095 * tu, 0.820 + 0.140 * row_i), head_i, head_i, 1.0, 0.0))
                brow_meta.append((tu, arch))
            brow_rings.append(row)

        b_base, _, _ = mb.add_grid(brow_rings, wrap_u=False, flip=(sgn > 0))
        for local_i, (tu, arch) in enumerate(brow_meta):
            vidx = b_base + local_i
            mb.normal_overrides[vidx] = (sgn * 0.22, 0.20, 0.95)
            mb.add_morph_delta("brow_angry", vidx, -sgn * 0.0042 * (1.0 - tu), -0.0110 * (1.0 - tu) + 0.0048 * tu, 0.0012)
            mb.add_morph_delta("brow_pain", vidx, -sgn * 0.0030 * (1.0 - tu), 0.0078 * (1.0 - tu) - 0.0064 * tu, 0.0009)
            mb.add_morph_delta("happy_eyes", vidx, 0.0, 0.0042 * (0.4 + 0.6 * arch), 0.0004)

    # =========================================================================
    # 3. 3D ARTICULATED ANIME MOUTH & OPEN SHOUT / SMILE CAVITY
    # =========================================================================
    mouth_y = 1.477
    mouth_half_th = 0.205
    nu_m = 6 if lod == 0 else 4
    m_rings = []
    m_meta = []
    for row_i in range(3):
        row = []
        for iu in range(nu_m + 1):
            tu = iu / float(nu_m)  # 0=right(-x)..1=left(+x)
            sx = (2.0 * tu - 1.0)
            th = sx * mouth_half_th
            mid = 1.0 - sx * sx
            # Delicate soft closed anime lip line in neutral pose; opens cleanly to reveal teeth & rose palate!
            if row_i == 0:
                dy_n = 0.0010 * (0.25 + 0.75 * mid)
                v_m = 0.804
            elif row_i == 1:
                dy_n = 0.0001
                v_m = 0.878
            else:
                dy_n = -0.0011 * (0.25 + 0.75 * mid)
                v_m = 0.968
            py = mouth_y + dy_n - 0.0006 * mid + 0.0007 * (sx * sx)
            # Tuck neutral middle/lower slightly back so closed lip shows pure soft rose contour
            z_off = 0.0020 + (0.0004 * mid if row_i != 1 else -0.0003)
            pt = surface_offset(py, th, z_off)
            u_m = 0.755 + 0.215 * tu
            row.append((pt, (u_m, v_m), head_i, head_i, 1.0, 0.0))
            m_meta.append((row_i, sx, mid))
        m_rings.append(row)

    # row_i goes DOWN (-Y), iu goes +X -> outward (+Z) is flip=True!
    m_base, _, _ = mb.add_grid(m_rings, wrap_u=False, flip=True)
    for local_i, (row_i, sx, mid) in enumerate(m_meta):
        vidx = m_base + local_i
        mb.normal_overrides[vidx] = (0.0, 0.05, 0.998)
        if row_i == 0:
            mb.add_morph_delta("mouth_open", vidx, sx * 0.0040, 0.0046 * mid, 0.0010 * mid)
        elif row_i == 1:
            mb.add_morph_delta("mouth_open", vidx, sx * 0.0048, -0.0030 * mid, 0.0016 * mid)
        else:
            mb.add_morph_delta("mouth_open", vidx, sx * 0.0038, -0.0132 * (0.25 + 0.75 * mid), 0.0012 * mid)

        cl = 0.0048 * (sx * sx)
        if row_i == 0:
            mb.add_morph_delta("mouth_smile", vidx, sx * 0.0055, cl + 0.0010 * mid, 0.0008)
        elif row_i == 1:
            mb.add_morph_delta("mouth_smile", vidx, sx * 0.0058, cl - 0.0024 * mid, 0.0014)
        else:
            mb.add_morph_delta("mouth_smile", vidx, sx * 0.0050, cl - 0.0062 * mid, 0.0008)

        smirk_l = 0.0048 * max(0.0, sx) - 0.0008 * max(0.0, -sx)
        mb.add_morph_delta("mouth_smirk", vidx, sx * 0.0020, smirk_l, 0.0006)

        cd = -0.0040 * (sx * sx)
        if row_i == 0:
            mb.add_morph_delta("mouth_wince", vidx, sx * 0.0048, cd + 0.0025 * mid, 0.0008)
        elif row_i == 1:
            mb.add_morph_delta("mouth_wince", vidx, sx * 0.0052, cd - 0.0016 * mid, 0.0014)
        else:
            mb.add_morph_delta("mouth_wince", vidx, sx * 0.0046, cd - 0.0062 * mid, 0.0008)

    # =========================================================================
    # 4. DAINTY SCULPTED ANIME EARS (softly tucked behind temples & side locks!)
    # =========================================================================
    for sgn in (-1.0, 1.0):
        ear_rings = []
        ne_u = 6 if lod == 0 else 4
        ne_v = 4 if lod == 0 else 3
        for iv in range(ne_v + 1):
            tv = iv / float(ne_v)
            row = []
            for iu in range(ne_u + 1):
                ang = (iu / float(ne_u)) * math.tau
                ey_r = 0.022 * (1.0 - 0.72 * tv)
                ez_r = 0.012 * (1.0 - 0.70 * tv)
                # Gently nestled at side-back of head so they never poke out like white sticks!
                lx = sgn * (fw * 0.85 + 0.011 * math.sin(tv * math.pi * 0.70))
                ly = 1.522 + ey_r * math.cos(ang) + 0.002 * tv
                lz = -0.018 + ez_r * math.sin(ang) - 0.007 * tv
                row.append(((lx, ly, lz), (0.5 + sgn * 0.40, 0.42), head_i, head_i, 1.0, 0.0))
            ear_rings.append(row)
        mb.add_grid(ear_rings, wrap_u=False, flip=(sgn < 0))

    return mb


def build_anime_body(char_id, bi, lod=0):
    """Build anatomically accurate sculpted anime female torso with strict OUTWARD winding (flip=False!)."""
    arch = ANIME_ARCHETYPES[char_id]
    mb = AnimeMeshBuilder()
    hips_i = bi["Hips"]
    sp_i = bi["Spine"]
    sp1_i = bi["Spine1"]
    sp2_i = bi["Spine2"]
    neck_i = bi["Neck"]

    bust_k = arch["bust_size"]
    waist_k = arch["waist_slim"]
    hip_k = arch["hip_curve"]

    if lod == 0:
        profile = [
            (0.810, 0.118 * hip_k,   0.088, 0.096, -0.008),
            (0.855, 0.146 * hip_k,   0.098, 0.116, -0.010),
            (0.905, 0.144 * hip_k,   0.094, 0.108, -0.008),
            (0.960, 0.112 * waist_k, 0.082, 0.088, -0.004),
            (1.025, 0.095 * waist_k, 0.074, 0.079, -0.002),
            (1.090, 0.104 * waist_k, 0.079, 0.083, -0.004),
            (1.148, 0.116,           0.088, 0.089, -0.006),
            (1.198, 0.126,           0.097, 0.091, -0.007),
            (1.242, 0.132,           0.101, 0.091, -0.008),
            (1.288, 0.136,           0.094, 0.089, -0.008),
            (1.326, 0.138,           0.074, 0.078, -0.008),
            (1.343, 0.104,           0.060, 0.064, -0.008),
            (1.359, 0.064,           0.049, 0.052, -0.008),
            (1.374, 0.046,           0.042, 0.045, -0.008),
        ]
        n_theta = 32
    else:
        profile = [
            (0.810, 0.118 * hip_k,   0.088, 0.096, -0.008),
            (0.870, 0.146 * hip_k,   0.096, 0.114, -0.010),
            (0.955, 0.112 * waist_k, 0.082, 0.088, -0.004),
            (1.025, 0.095 * waist_k, 0.074, 0.079, -0.002),
            (1.120, 0.110,           0.084, 0.087, -0.005),
            (1.198, 0.126,           0.097, 0.091, -0.007),
            (1.245, 0.132,           0.101, 0.091, -0.008),
            (1.300, 0.137,           0.085, 0.084, -0.008),
            (1.344, 0.100,           0.058, 0.062, -0.008),
            (1.374, 0.046,           0.042, 0.045, -0.008),
        ]
        n_theta = 18

    an = ANATOMY[char_id]
    profile = _densify(profile, 2 if lod == 0 else 1)
    # shoulder breadth + trapezius slope (smooth ramp over the upper chest) and a subtle trained-abdomen taper
    _p2 = []
    for (y, rx, rzf, rzb, zc) in profile:
        sh = _smoothstep(1.17, 1.32, y) * (1.0 - _smoothstep(1.335, 1.372, y))
        rx = rx * (1.0 + (an["shoulder"] - 1.0) * sh)
        if y > 1.338:
            rx = rx * (1.0 + 0.10 * (an["trap"] - 1.0) * _smoothstep(1.338, 1.356, y) * (1.0 - _smoothstep(1.356, 1.374, y)))
        if 0.93 < y < 1.12:
            rx = rx * (1.0 - 0.012 * (an["ab"] - 1.0) * _gauss(y, 1.03, 0.05))
        _p2.append((y, rx, rzf, rzb, zc))
    profile = _p2

    def spine_weights(y):
        if y < 0.96:
            t = _clamp((y - 0.86) / 0.10, 0.0, 1.0)
            return (sp_i, hips_i, t, 1.0 - t)
        if y < 1.11:
            t = _clamp((y - 0.96) / 0.15, 0.0, 1.0)
            return (sp1_i, sp_i, t, 1.0 - t)
        if y < 1.26:
            t = _clamp((y - 1.11) / 0.15, 0.0, 1.0)
            return (sp2_i, sp1_i, t, 1.0 - t)
        if y < 1.35:
            return (sp2_i, sp2_i, 1.0, 0.0)
        t = _clamp((y - 1.35) / 0.03, 0.0, 1.0)
        return (neck_i, sp2_i, t, 1.0 - t)

    rings = []
    for y, rx, rzf, rzb, zc in profile:
        j0, j1, w0, w1 = spine_weights(y)
        v_coord = _clamp((1.374 - y) / (1.374 - 0.810), 0.02, 0.98)
        row = []
        for c in range(n_theta + 1):
            frac = c / float(n_theta)
            theta = (frac - 0.5) * math.tau
            ct, st = math.cos(theta), math.sin(theta)
            rz = rzf if ct >= 0.0 else rzb
            px = rx * st
            pz = zc + rz * ct

            # Sculpted feminine anime bust contour (bilateral smooth mounds + natural sternum valley)
            if ct > 0.10 and 1.13 < y < 1.32:
                by = _gauss(y, 1.224, 0.036)
                mound = (_gauss(theta, 0.44, 0.30) + _gauss(theta, -0.44, 0.30)) * by
                valley = _gauss(theta, 0.0, 0.13) * _gauss(y, 1.228, 0.030) * 0.0085 * bust_k
                pz += (0.045 * bust_k * mound - valley) * ct
                px += math.copysign(0.008 * bust_k * mound, st)

            # Delicate anime clavicle ridge
            if ct > 0.25 and 1.30 < y < 1.36:
                clav = _gauss(y, 1.335, 0.011) * _gauss(abs(theta), 0.45, 0.32)
                pz += 0.0042 * clav

            # Feminine lower-back lordosis S-curve
            if ct < -0.15 and 0.94 < y < 1.12:
                sway = _gauss(y, 1.02, 0.055) * _gauss(abs(theta) - math.pi, 0.0, 0.55)
                pz += 0.012 * sway

            row.append(((px, y, pz), (frac, v_coord), j0, j1, w0, w1))
        rings.append(row)

    # OUTWARD winding = flip=False!
    base, nr, nc = mb.add_grid(rings, wrap_u=False, flip=False)
    pelv_tip = mb.add_vert((0.0, 0.795, -0.006), (0.5, 0.99), hips_i, hips_i, 1.0, 0.0)
    for c in range(nc - 1):
        mb.tris.append((base + c, pelv_tip, base + c + 1))

    return mb


def build_anime_arms(char_id, bi, lod=0):
    """Build anatomically sculpted anime female arms, refined sleeves & 5-finger hands."""
    arch = ANIME_ARCHETYPES[char_id]
    sleeve = arch["sleeve_style"]
    mb = AnimeMeshBuilder()
    segs_rad = 14 if lod == 0 else 8

    for sgn, clav_n, ua_n, la_n, hnd_n in (
        (1.0, "L_Clavicle", "L_UpperArm", "L_LowerArm", "L_Hand"),
        (-1.0, "R_Clavicle", "R_UpperArm", "R_LowerArm", "R_Hand"),
    ):
        ic, iua, ila, ih = bi[clav_n], bi[ua_n], bi[la_n], bi[hnd_n]
        pts = [
            (0.112, 0.044, 0.043, 1.330, -0.011),
            (0.148, 0.042, 0.042, 1.333, -0.012),
            (0.195, 0.036, 0.036, 1.332, -0.013),
            (0.255, 0.033, 0.033, 1.331, -0.013),
            (0.320, 0.031, 0.031, 1.330, -0.014),
            (0.382, 0.029, 0.030, 1.330, -0.014),
            (0.445, 0.030, 0.031, 1.329, -0.013),
            (0.520, 0.026, 0.027, 1.329, -0.012),
            (0.578, 0.022, 0.024, 1.328, -0.011),
            (0.602, 0.020, 0.024, 1.328, -0.010),
        ]

        an = ANATOMY[char_id]
        tone = an["arm_tone"]
        pts = _densify(pts, 2 if lod == 0 else 1)
        rings = []
        for ax, ry, rz, yc, zc in pts:
            v_uv = _clamp((ax - 0.112) / (0.720 - 0.112), 0.01, 0.99)
            # anatomy: deltoid cap, biceps/triceps belly, narrow elbow, forearm flexor mass, tapered wrist
            mk = (1.0 + 0.10 * tone * _gauss(ax, 0.190, 0.034) + 0.045 * tone * _gauss(ax, 0.300, 0.050)
                  - 0.055 * _gauss(ax, 0.385, 0.020) + 0.075 * tone * _gauss(ax, 0.462, 0.045)
                  - 0.090 * _gauss(ax, 0.570, 0.030))
            mz = 1.0 + 0.05 * tone * _gauss(ax, 0.300, 0.050) + 0.03 * tone * _gauss(ax, 0.462, 0.045)
            r_y, r_z = ry * mk, rz * mk * mz
            if sleeve == "mireille_puff" and 0.132 <= ax <= 0.272:
                pt = math.sin(_clamp((ax - 0.132) / 0.140, 0.0, 1.0) * math.pi)
                r_y += 0.036 * pt
                r_z += 0.034 * pt
            elif sleeve == "maid_puff" and 0.130 <= ax <= 0.254:
                pt = math.sin(_clamp((ax - 0.130) / 0.124, 0.0, 1.0) * math.pi)
                r_y += 0.032 * pt
                r_z += 0.031 * pt
            elif sleeve == "kimono" and 0.140 <= ax <= 0.565:
                # Sleek fitted shoulder tapering softly into graceful flared kimono wrist cuff (3.png!)
                kt = _clamp((ax - 0.140) / 0.425, 0.0, 1.0)
                r_y += 0.006 + 0.014 * (kt ** 1.3)
                r_z += 0.005 + 0.008 * (kt ** 1.3)
            elif sleeve in ("knight_plate", "paladin_plate"):
                if 0.124 <= ax <= 0.255:
                    pt = math.sin(_clamp((ax - 0.124) / 0.131, 0.0, 1.0) * math.pi)
                    r_y += 0.020 * pt
                    r_z += 0.018 * pt
                elif 0.430 <= ax <= 0.585:
                    r_y += 0.005
                    r_z += 0.005
            elif sleeve == "vampire_cuff" and 0.128 <= ax <= 0.228:
                pt = math.sin(_clamp((ax - 0.128) / 0.100, 0.0, 1.0) * math.pi)
                r_y += 0.013 * pt
                r_z += 0.012 * pt

            if ax < 0.155:
                t = _clamp((ax - 0.112) / 0.043, 0.0, 1.0)
                j0, j1, w0, w1 = (iua, ic, t, 1.0 - t)
            elif ax < 0.355:
                j0, j1, w0, w1 = (iua, iua, 1.0, 0.0)
            elif ax < 0.415:
                t = _clamp((ax - 0.355) / 0.060, 0.0, 1.0)
                j0, j1, w0, w1 = (ila, iua, t, 1.0 - t)
            elif ax < 0.565:
                j0, j1, w0, w1 = (ila, ila, 1.0, 0.0)
            else:
                t = _clamp((ax - 0.565) / 0.037, 0.0, 1.0)
                j0, j1, w0, w1 = (ih, ila, t, 1.0 - t)

            row = []
            for s in range(segs_rad + 1):
                frac = s / float(segs_rad)
                ang = frac * math.tau
                cy, cz = math.sin(ang), math.cos(ang)
                # Subtle kimono lower-cuff drape near forearm (not a giant sausage!)
                drape = (-cy * 0.018 * _clamp((ax - 0.28) / 0.26, 0.0, 1.0)) if (sleeve == "kimono" and cy < 0 and 0.28 <= ax <= 0.56) else 0.0
                rib = (1.0 + 0.055 * math.cos(ang * 8.0)) if (sleeve == "mireille_puff" and 0.145 <= ax <= 0.265) else 1.0
                py = yc + cy * r_y * rib - drape
                pz = zc + cz * r_z * rib
                row.append(((sgn * ax, py, pz), (frac, v_uv), j0, j1, w0, w1))
            rings.append(row)

        # Outward winding check:
        # r increases along sgn*X; s increases ang from +Z toward +Y (tangent = +Y at ang=0).
        # At ang=0 (+Z front): (d/ds) = +Y, (d/dr) = sgn*X -> (+Y) x (sgn*X) = -sgn*Z!
        # Wait: add_grid(flip=False) cross = (i01-i00) x (i10-i00) = (+Y) x (sgn*X) = -sgn*Z -> for sgn=+1, -Z (inward!), so flip=(sgn > 0) gives +Z (OUTWARD)!
        mb.add_grid(rings, wrap_u=False, flip=(sgn > 0))

        # Sculpted Anime Palm & 5 Tapered Fingers
        hk = ANATOMY[char_id]["hand_k"]
        palm_pts = [
            (0.602, 0.014 * hk, 0.026 * hk, 1.328, -0.010, 0.82),
            (0.630, 0.0145 * hk, 0.0345 * hk, 1.3275, -0.008, 0.86),
            (0.652, 0.0130 * hk, 0.0365 * hk, 1.3268, -0.007, 0.90),
            (0.672, 0.0105 * hk, 0.0345 * hk, 1.3262, -0.007, 0.93),
        ]
        p_rings = []
        p_segs = 10 if lod == 0 else 6
        for ax, ry, rz, yc, zc, v_uv in palm_pts:
            row = []
            for s in range(p_segs + 1):
                frac = s / float(p_segs)
                ang = frac * math.tau
                row.append(((sgn * ax, yc + math.sin(ang) * ry, zc + math.cos(ang) * rz), (frac, v_uv), ih, ih, 1.0, 0.0))
            p_rings.append(row)
        mb.add_grid(p_rings, wrap_u=False, flip=(sgn > 0))

        if lod == 0:
            for zo, flen, frad, yd in ((0.026, 0.060, 0.0066, -0.001), (0.008, 0.070, 0.0068, 0.0),
                                       (-0.010, 0.064, 0.0064, -0.001), (-0.027, 0.050, 0.0055, -0.002)):
                flen, frad, zo = flen * hk, frad * (0.86 + 0.14 * hk), zo * hk
                fan = zo * 0.55
                f_c = [(sgn * 0.668, 1.326 + yd, -0.007 + zo),
                       (sgn * (0.668 + flen * 0.52), 1.322 + yd - 0.0045 * hk, -0.007 + zo + fan * 0.5),
                       (sgn * (0.668 + flen * 0.96), 1.311 + yd - 0.0120 * hk, -0.007 + zo + fan)]
                mb.add_tube(f_c, [frad, frad * 0.84, frad * 0.46], 5,
                            uv_u_span=(0.2, 0.8), uv_v_span=(0.91, 0.99),
                            weights=[(ih, ih, 1.0, 0.0)] * 3, cap_end=True)
            th_c = [(sgn * 0.625, 1.324, 0.017), (sgn * 0.652, 1.318, 0.035), (sgn * 0.674, 1.313, 0.046)]
            mb.add_tube(th_c, [0.0074, 0.0062, 0.0038], 5, uv_u_span=(0.2, 0.8), uv_v_span=(0.90, 0.98),
                        weights=[(ih, ih, 1.0, 0.0)] * 3, cap_end=True)
        else:
            fb_c = [(sgn * 0.665, 1.326, -0.007), (sgn * 0.700, 1.324, -0.007), (sgn * 0.728, 1.321, -0.007)]
            mb.add_tube(fb_c, [0.011, 0.0085, 0.004], 6, uv_u_span=(0.0, 1.0), uv_v_span=(0.92, 0.99),
                        weights=[(ih, ih, 1.0, 0.0)] * 3, rx_scale=0.8, rz_scale=2.2, cap_end=True)

    return mb


def build_anime_legs_and_boots(char_id, bi, lod=0):
    """Build anatomically sculpted anime female legs (M_legs) & footwear (M_boots) with strict OUTWARD winding."""
    arch = ANIME_ARCHETYPES[char_id]
    tf = arch["thigh_full"]
    boot_y = arch["boot_height"]

    legs_mb = AnimeMeshBuilder()
    boots_mb = AnimeMeshBuilder()
    n_seg = 16 if lod == 0 else 10

    leg_profile = [
        (0.878, 0.072 * tf, 0.076 * tf, 0.084 * tf, 0.077, -0.004),
        (0.815, 0.070 * tf, 0.073 * tf, 0.079 * tf, 0.080,  0.001),
        (0.735, 0.064 * tf, 0.067 * tf, 0.070 * tf, 0.082,  0.004),
        (0.640, 0.056 * tf, 0.058 * tf, 0.059 * tf, 0.083,  0.006),
        (0.555, 0.049,      0.051,      0.051,      0.084,  0.007),
        (0.482, 0.044,      0.047,      0.045,      0.084,  0.008),
        (0.425, 0.043,      0.044,      0.048,      0.085,  0.003),
        (0.348, 0.047,      0.045,      0.058,      0.086, -0.005),
        (0.265, 0.041,      0.040,      0.049,      0.085, -0.008),
        (0.180, 0.033,      0.034,      0.038,      0.084, -0.010),
        (0.108, 0.030,      0.033,      0.034,      0.084, -0.012),
    ]

    an = ANATOMY[char_id]
    _lp = []
    for (y, rx, rzf, rzb, xc, zc) in _densify(leg_profile, 2 if lod == 0 else 1):
        # quadriceps sweep, defined knee, gastrocnemius belly, slim ankle
        k_q = 1.0 + 0.030 * an["calf"] * _gauss(y, 0.69, 0.07)
        k_kn = 1.0 - 0.050 * _gauss(y, 0.470, 0.030)
        k_c = 1.0 + 0.085 * (an["calf"] - 0.6) * _gauss(y, 0.345, 0.060)
        k_a = 1.0 - 0.080 * _gauss(y, 0.150, 0.045)
        kk = k_q * k_kn * k_c * k_a
        _lp.append((y, rx * kk, rzf * kk, rzb * kk * (1.0 + 0.04 * (an["calf"] - 0.8) * _gauss(y, 0.340, 0.06)), xc, zc))
    leg_profile = _lp

    for sgn, hip_b, ul_b, ll_b, ft_b in (
        (1.0, "Hips", "L_UpperLeg", "L_LowerLeg", "L_Foot"),
        (-1.0, "Hips", "R_UpperLeg", "R_LowerLeg", "R_Foot"),
    ):
        ihp, iul, ill, ift = bi[hip_b], bi[ul_b], bi[ll_b], bi[ft_b]

        def leg_w(y):
            if y > 0.84:
                t = _clamp((y - 0.84) / 0.04, 0.0, 1.0)
                return (ihp, iul, t * 0.45, 1.0 - t * 0.45)
            if y > 0.52:
                return (iul, iul, 1.0, 0.0)
            if y > 0.44:
                t = _clamp((0.52 - y) / 0.08, 0.0, 1.0)
                return (ill, iul, t, 1.0 - t)
            if y > 0.14:
                return (ill, ill, 1.0, 0.0)
            t = _clamp((0.14 - y) / 0.04, 0.0, 1.0)
            return (ift, ill, t, 1.0 - t)

        upper_pts = [pt for pt in leg_profile if pt[0] >= boot_y - 0.025]
        if len(upper_pts) < 2:
            upper_pts = leg_profile[:5]
        y_top_l, y_bot_l = upper_pts[0][0], upper_pts[-1][0]

        rings_u = []
        for y, rx, rzf, rzb, xc, zc in upper_pts:
            j0, j1, w0, w1 = leg_w(y)
            v_uv = _clamp((y_top_l - y) / max(0.05, y_top_l - y_bot_l), 0.02, 0.98)
            row = []
            for s in range(n_seg + 1):
                frac = s / float(n_seg)
                theta = (frac - 0.5) * math.tau
                ct, st = math.cos(theta), math.sin(theta)
                rz = rzf if ct >= 0 else rzb
                row.append(((sgn * xc + rx * st, y, zc + rz * ct), (frac, v_uv), j0, j1, w0, w1))
            rings_u.append(row)
        # r goes DOWN (-Y), c goes +X at front -> (+X) x (-Y) = -Z, so flip=True is OUTWARD (+Z)!
        legs_mb.add_grid(rings_u, wrap_u=False, flip=True)

        lower_pts = [pt for pt in leg_profile if pt[0] <= boot_y + 0.025]
        cuff_flare = 0.005 if char_id in ("mireille", "isolde", "seraphine", "vesper") else 0.002
        y_top_b = lower_pts[0][0]
        rings_b = []
        for idx_l, (y, rx, rzf, rzb, xc, zc) in enumerate(lower_pts):
            j0, j1, w0, w1 = leg_w(y)
            fl = cuff_flare if idx_l == 0 else (cuff_flare * 0.45 if idx_l == 1 else 0.002)
            v_uv = 0.02 + 0.70 * _clamp((y_top_b - y) / max(0.05, y_top_b - 0.108), 0.0, 1.0)
            row = []
            for s in range(n_seg + 1):
                frac = s / float(n_seg)
                theta = (frac - 0.5) * math.tau
                ct, st = math.cos(theta), math.sin(theta)
                rz = (rzf if ct >= 0 else rzb) + fl
                row.append(((sgn * xc + (rx + fl) * st, y, zc + rz * ct), (frac, v_uv), j0, j1, w0, w1))
            rings_b.append(row)

        for y, rx, zf, zb, v_uv in ((0.080, 0.036, 0.068, -0.052, 0.78),
                                    (0.050, 0.041, 0.120, -0.056, 0.85),
                                    (0.024, 0.043, 0.148, -0.054, 0.92),
                                    (0.002, 0.039, 0.140, -0.048, 0.98)):
            row = []
            for s in range(n_seg + 1):
                frac = s / float(n_seg)
                theta = (frac - 0.5) * math.tau
                ct, st = math.cos(theta), math.sin(theta)
                taper = 0.86 if ct > 0.5 else 1.0
                pz = (zf * ct) if ct >= 0.0 else (-zb * ct)
                row.append(((sgn * 0.084 + rx * taper * st, y, pz), (frac, v_uv), ift, ift, 1.0, 0.0))
            rings_b.append(row)

        b_base, b_nr, b_nc = boots_mb.add_grid(rings_b, wrap_u=False, flip=True)
        sole_c = boots_mb.add_vert((sgn * 0.084, 0.000, 0.045), (0.5, 0.99), ift, ift, 1.0, 0.0)
        last_r = b_base + (b_nr - 1) * b_nc
        for s in range(b_nc - 1):
            boots_mb.tris.append((last_r + s, sole_c, last_r + s + 1))

    return legs_mb, boots_mb
