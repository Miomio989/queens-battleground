"""Compact .qbm rigged mesh loader, sculptural baroque gothic greatsword ('Carillon'), and fast CPU skinning."""
import json
import math
import os
import struct
import zlib

from engine.config import MODELS_DIR, remap_rgb
from engine.math3d import mat4_mul, mat4_trs

# Optional NumPy acceleration (gracefully falls back to fast pure Python if unavailable!)
try:
    import numpy as _np
    HAS_NUMPY = True
except ImportError:
    _np = None
    HAS_NUMPY = False


class SubMesh:
    """Single material submesh with bind-pose vertices, UVs, bone weights, triangles & optional 3D morphs."""

    def __init__(self, name, texture, pos, norm, uv, jnt, wgt, tris, tri_rgb,
                 double_sided=False, morphs=None, iris_verts=None):
        self.name = name
        self.texture = texture
        self.double_sided = double_sided
        self.n_verts = len(pos)
        self.n_tris = len(tris)
        self.pos = pos
        self.norm = norm
        self.uv = uv
        self.jnt = jnt
        self.wgt = wgt
        self.tris = tris
        self.tri_rgb = tri_rgb
        # Optional sparse 3D facial morph targets: {morph_name: [(vert_idx, dx, dy, dz), ...]}
        self.morphs = morphs or {}
        # Optional eye iris/cornea vertex indices for real-time 2D anime eye-gaze tracking
        self.iris_verts = tuple(iris_verts) if iris_verts else ()

        if HAS_NUMPY:
            self.np_pos = _np.array(pos, dtype=_np.float32)
            self.np_norm = _np.array(norm, dtype=_np.float32)
            self.np_uv = _np.array(uv, dtype=_np.float32)
            self.np_j0 = _np.array([j[0] for j in jnt], dtype=_np.int32)
            self.np_j1 = _np.array([j[1] for j in jnt], dtype=_np.int32)
            self.np_w0 = _np.array([w[0] for w in wgt], dtype=_np.float32)[:, None]
            self.np_w1 = _np.array([w[1] for w in wgt], dtype=_np.float32)[:, None]
            self.np_tris = _np.array(tris, dtype=_np.uint16)
            self.np_tri_rgb = _np.array(tri_rgb, dtype=_np.float32)
            self.np_morphs = {}
            for mname, entries in self.morphs.items():
                if entries:
                    idx_a = _np.array([e[0] for e in entries], dtype=_np.int32)
                    del_a = _np.array([(e[1], e[2], e[3]) for e in entries], dtype=_np.float32)
                    self.np_morphs[mname] = (idx_a, del_a)
            self.np_iris_idx = _np.array(self.iris_verts, dtype=_np.int32) if self.iris_verts else None
        else:
            self.np_pos = None
            self.np_morphs = {}
            self.np_iris_idx = None

    def get_palette_tri_rgb(self, palette):
        """Return livery-shifted per-triangle RGB colors for software rendering."""
        rule = palette["mat_shift"].get(self.name)
        if not rule:
            return self.tri_rgb
        return [remap_rgb(r, g, b, rule) for (r, g, b) in self.tri_rgb]


class RiggedModel:
    """25-bone rigged 3D character loaded from .qbm with fast hierarchical FK + LBS skinning."""

    DOUBLE_SIDED_MATS = {"M_hair", "M_skirt", "M_lace", "M_accessories"}

    def __init__(self, path):
        with open(path, "rb") as f:
            magic = f.read(4)
            if magic != b"QBM1":
                raise ValueError(f"Invalid QBM file: {path}")
            meta_len, blob_len = struct.unpack("<II", f.read(8))
            meta = json.loads(f.read(meta_len).decode("utf-8"))
            raw = zlib.decompress(f.read(blob_len))

        self.bones = meta["bones"]
        self.n_bones = len(self.bones)
        self.bone_index = {b["name"]: i for i, b in enumerate(self.bones)}
        self.bone_parents = [b["parent"] for b in self.bones]
        self.bind_heads = [tuple(b["head"]) for b in self.bones]

        self.local_offsets = []
        for i, b in enumerate(self.bones):
            p = b["parent"]
            hx, hy, hz = b["head"]
            if p >= 0:
                px, py, pz = self.bones[p]["head"]
                self.local_offsets.append((hx - px, hy - py, hz - pz))
            else:
                self.local_offsets.append((hx, hy, hz))

        self.parts = []
        off = 0
        for pm in meta["parts"]:
            nv = pm["n_verts"]
            nt = pm["n_tris"]

            pos_raw = struct.unpack_from(f"<{nv * 3}f", raw, off); off += nv * 12
            pos = [(pos_raw[i], pos_raw[i + 1], pos_raw[i + 2]) for i in range(0, nv * 3, 3)]

            nrm_raw = struct.unpack_from(f"<{nv * 3}f", raw, off); off += nv * 12
            norm = [(nrm_raw[i], nrm_raw[i + 1], nrm_raw[i + 2]) for i in range(0, nv * 3, 3)]

            uv_raw = struct.unpack_from(f"<{nv * 2}f", raw, off); off += nv * 8
            uv = [(uv_raw[i], uv_raw[i + 1]) for i in range(0, nv * 2, 2)]

            jnt_raw = raw[off:off + nv * 2]; off += nv * 2
            jnt = [(jnt_raw[i], jnt_raw[i + 1]) for i in range(0, nv * 2, 2)]

            wgt_raw = raw[off:off + nv * 2]; off += nv * 2
            wgt = [(wgt_raw[i] / 255.0, wgt_raw[i + 1] / 255.0) for i in range(0, nv * 2, 2)]

            tri_raw = struct.unpack_from(f"<{nt * 3}H", raw, off); off += nt * 6
            tris = [(tri_raw[i], tri_raw[i + 1], tri_raw[i + 2]) for i in range(0, nt * 3, 3)]

            rgb_raw = raw[off:off + nt * 3]; off += nt * 3
            tri_rgb = [(rgb_raw[i], rgb_raw[i + 1], rgb_raw[i + 2]) for i in range(0, nt * 3, 3)]

            # Optional sparse 3D facial morphs (packed in JSON meta for 100% QBM1 compatibility)
            morphs_parsed = {}
            for mname, mlist in (pm.get("morphs") or {}).items():
                # Compact quantized mm-scale [idx, dx_mm, dy_mm, dz_mm] or float tuples
                parsed = []
                for entry in mlist:
                    idx = int(entry[0])
                    if 0 <= idx < nv:
                        parsed.append((idx, float(entry[1]) * 1e-4, float(entry[2]) * 1e-4, float(entry[3]) * 1e-4))
                if parsed:
                    morphs_parsed[mname] = parsed
            iris_verts = [int(i) for i in (pm.get("iris_verts") or ()) if 0 <= int(i) < nv]
            self.parts.append(
                SubMesh(
                    pm["name"], pm["texture"], pos, norm, uv, jnt, wgt, tris, tri_rgb,
                    double_sided=(pm["name"] in self.DOUBLE_SIDED_MATS),
                    morphs=morphs_parsed,
                    iris_verts=iris_verts,
                )
            )

    def compute_skin_matrices(self, root_pos, root_yaw_deg, pose_rotations, root_offset=(0.0, 0.0, 0.0)):
        """Compute world-space bone matrices AND skinning matrices (world * inv_bind)."""
        wx, wy, wz = root_pos
        ox, oy, oz = root_offset
        world_mats = [None] * self.n_bones
        skin_mats = [None] * self.n_bones

        for i in range(self.n_bones):
            bname = self.bones[i]["name"]
            p = self.bone_parents[i]
            lx, ly, lz = self.local_offsets[i]
            rx, ry, rz = pose_rotations.get(bname, (0.0, 0.0, 0.0))

            if p < 0:
                # the animator expresses the root offset in character space (x = left, z = forward)
                yr = math.radians(root_yaw_deg)
                cyr, syr = math.cos(yr), math.sin(yr)
                world_mats[i] = mat4_trs(wx + ox * cyr + oz * syr, wy + oy, wz - ox * syr + oz * cyr,
                                         rx, root_yaw_deg + ry, rz)
            else:
                world_mats[i] = mat4_mul(world_mats[p], mat4_trs(lx, ly, lz, rx, ry, rz))

            hx, hy, hz = self.bind_heads[i]
            wm = world_mats[i]
            sm = list(wm)
            sm[3] = wm[3] - (wm[0] * hx + wm[1] * hy + wm[2] * hz)
            sm[7] = wm[7] - (wm[4] * hx + wm[5] * hy + wm[6] * hz)
            sm[11] = wm[11] - (wm[8] * hx + wm[9] * hy + wm[10] * hz)
            skin_mats[i] = sm

        return world_mats, skin_mats

    def evaluate_morphs_np(self, part, facial_weights=None, facial_gaze=(0.0, 0.0)):
        """Apply real-time 3D facial morph targets & eye-gaze offset in NumPy (zero-copy fast path)."""
        base_pos = part.np_pos
        base_uv = part.np_uv
        active_pos = False
        if facial_weights and part.np_morphs:
            for mname, w in facial_weights.items():
                if w > 1e-4 and mname in part.np_morphs:
                    if not active_pos:
                        base_pos = base_pos.copy()
                        active_pos = True
                    idx_a, del_a = part.np_morphs[mname]
                    base_pos[idx_a] += del_a * float(w)
        gx, gy = facial_gaze if facial_gaze else (0.0, 0.0)
        if part.np_iris_idx is not None and (abs(gx) > 1e-4 or abs(gy) > 1e-4):
            # Subtle 3D eye-gaze iris shift on cornea UV coordinates & micro-position
            base_uv = base_uv.copy()
            base_uv[part.np_iris_idx, 0] -= float(gx) * 0.012
            base_uv[part.np_iris_idx, 1] += float(gy) * 0.009
        return base_pos, base_uv

    def evaluate_morphs_py(self, part, facial_weights=None, facial_gaze=(0.0, 0.0)):
        """Pure-Python 3D facial morph evaluation (zero third-party dependencies)."""
        pos = part.pos
        if facial_weights and part.morphs:
            pos_mut = None
            for mname, w in facial_weights.items():
                if w > 1e-4 and mname in part.morphs:
                    if pos_mut is None:
                        pos_mut = [list(p) for p in pos]
                    wf = float(w)
                    for idx, dx, dy, dz in part.morphs[mname]:
                        v = pos_mut[idx]
                        v[0] += dx * wf
                        v[1] += dy * wf
                        v[2] += dz * wf
            if pos_mut is not None:
                pos = [tuple(p) for p in pos_mut]
        return pos

    def skin_submesh_np(self, part, skin_mats_np, facial_weights=None, facial_gaze=(0.0, 0.0)):
        """Vectorized NumPy 2-bone Linear Blend Skinning with optional real-time 3D facial morphs."""
        src_pos = part.np_pos
        if facial_weights and part.np_morphs:
            src_pos, _ = self.evaluate_morphs_np(part, facial_weights, (0.0, 0.0))
        m0 = skin_mats_np[part.np_j0]
        m1 = skin_mats_np[part.np_j1]
        M = m0[:, :3, :] * part.np_w0[:, :, None] + m1[:, :3, :] * part.np_w1[:, :, None]
        out_v = _np.einsum("nij,nj->ni", M[:, :, :3], src_pos) + M[:, :, 3]
        out_n = _np.einsum("nij,nj->ni", M[:, :, :3], part.np_norm)
        out_n /= _np.maximum(_np.linalg.norm(out_n, axis=1, keepdims=True), 1e-6)
        return out_v, out_n

    def skin_submesh_py(self, part, skin_mats, facial_weights=None, facial_gaze=(0.0, 0.0)):
        """Pure-Python 2-bone Linear Blend Skinning (zero third-party libs required)."""
        out_v = [None] * part.n_verts
        out_n = [None] * part.n_verts
        pos = self.evaluate_morphs_py(part, facial_weights, facial_gaze) if (facial_weights and part.morphs) else part.pos
        norm, jnt, wgt = part.norm, part.jnt, part.wgt
        for i in range(part.n_verts):
            x, y, z = pos[i]
            nx, ny, nz = norm[i]
            b0, b1 = jnt[i]
            w0, w1 = wgt[i]
            m0 = skin_mats[b0]
            if w1 < 0.01 or b0 == b1:
                vx = m0[0]*x + m0[1]*y + m0[2]*z + m0[3]
                vy = m0[4]*x + m0[5]*y + m0[6]*z + m0[7]
                vz = m0[8]*x + m0[9]*y + m0[10]*z + m0[11]
                rnx = m0[0]*nx + m0[1]*ny + m0[2]*nz
                rny = m0[4]*nx + m0[5]*ny + m0[6]*nz
                rnz = m0[8]*nx + m0[9]*ny + m0[10]*nz
            else:
                m1 = skin_mats[b1]
                vx = w0*(m0[0]*x + m0[1]*y + m0[2]*z + m0[3]) + w1*(m1[0]*x + m1[1]*y + m1[2]*z + m1[3])
                vy = w0*(m0[4]*x + m0[5]*y + m0[6]*z + m0[7]) + w1*(m1[4]*x + m1[5]*y + m1[6]*z + m1[7])
                vz = w0*(m0[8]*x + m0[9]*y + m0[10]*z + m0[11]) + w1*(m1[8]*x + m1[9]*y + m1[10]*z + m1[11])
                rnx = w0*(m0[0]*nx + m0[1]*ny + m0[2]*nz) + w1*(m1[0]*nx + m1[1]*ny + m1[2]*nz)
                rny = w0*(m0[4]*nx + m0[5]*ny + m0[6]*nz) + w1*(m1[4]*nx + m1[5]*ny + m1[6]*nz)
                rnz = w0*(m0[8]*nx + m0[9]*ny + m0[10]*nz) + w1*(m1[8]*nx + m1[9]*ny + m1[10]*nz)
            out_v[i] = (vx, vy, vz)
            out_n[i] = (rnx, rny, rnz)
        return out_v, out_n


class GothicSwordMesh:
    """Sculptural Baroque Cathedral Zweihander ('Carillon') — zero Z-fighting manifold bevels.

    Local coordinates (attached to R_Hand):
      - Braided leather grip centered at (0, 0, -0.06)
      - Gothic reliquary tear-drop pommel at z = -0.39..-0.24
      - Swept cathedral lancet crossguard at z = 0.10..0.28
      - Blackened ricasso with twin zweihander parrying thorns at z = 0.20..0.44
      - Slender 6-facet hexagonal steel cathedral blade with raised inlaid fuller & spear tip to z = +1.64
    """

    def __init__(self):
        self.verts = []
        self.tris = []
        self.tags = []  # "body", "edge", "core", "hilt", "trim"
        self._build()

    def _add_ring_loft(self, rings, seg_tags=None, cap_start=False, cap_end=False):
        """Loft a sequence of equal-length 3D point loops with outward winding."""
        n = len(rings[0])
        base = len(self.verts)
        for r in rings:
            self.verts.extend(r)
        for ri in range(len(rings) - 1):
            r0 = base + ri * n
            r1 = base + (ri + 1) * n
            for k in range(n):
                kn = (k + 1) % n
                tag = seg_tags[k] if seg_tags else "body"
                self.tris.append((r0 + k, r0 + kn, r1 + kn))
                self.tris.append((r0 + k, r1 + kn, r1 + k))
                self.tags.append(tag)
                self.tags.append(tag)
        if cap_start:
            c_idx = len(self.verts)
            cx = sum(p[0] for p in rings[0]) / n
            cy = sum(p[1] for p in rings[0]) / n
            cz = sum(p[2] for p in rings[0]) / n
            self.verts.append((cx, cy, cz))
            for k in range(n):
                kn = (k + 1) % n
                self.tris.append((c_idx, base + kn, base + k))
                self.tags.append(seg_tags[k] if seg_tags else "body")
        if cap_end:
            c_idx = len(self.verts)
            last = rings[-1]
            r_last = base + (len(rings) - 1) * n
            cx = sum(p[0] for p in last) / n
            cy = sum(p[1] for p in last) / n
            cz = sum(p[2] for p in last) / n
            self.verts.append((cx, cy, cz))
            for k in range(n):
                kn = (k + 1) % n
                self.tris.append((c_idx, r_last + k, r_last + kn))
                self.tags.append(seg_tags[k] if seg_tags else "body")

    def _oval_ring(self, z, rx, ry, cx=0.0, cy=0.0, n=6):
        pts = []
        for k in range(n):
            a = k * (math.pi * 2.0 / n)
            pts.append((cx + math.cos(a) * rx, cy + math.sin(a) * ry, z))
        return pts

    def _hex_blade_ring(self, z, full_x, full_y, edge_y):
        """True 6-point hexagonal beveled sword blade cross section (0..5):
        0: +Y sharp razor edge     (0, +edge_y)
        1: +X upper fuller ridge   (+full_x, +full_y)
        2: +X lower fuller ridge   (+full_x, -full_y)
        3: -Y sharp razor edge     (0, -edge_y)
        4: -X lower fuller ridge   (-full_x, -full_y)
        5: -X upper fuller ridge   (-full_x, +full_y)
        Segments: 0->1 (edge), 1->2 (body fuller), 2->3 (edge), 3->4 (edge), 4->5 (body fuller), 5->0 (edge)
        """
        return [
            (0.0, edge_y, z),
            (full_x, full_y, z),
            (full_x, -full_y, z),
            (0.0, -edge_y, z),
            (-full_x, -full_y, z),
            (-full_x, full_y, z),
        ]

    def _add_curved_arm(self, spine_pts, radii_xy, tag_top="body", tag_tip="trim"):
        """Sculpt a graceful tapered 4-sided gothic quillon / thorn along a 3D curve."""
        rings = []
        for idx, ((cx, cy, cz), (rx, ry)) in enumerate(zip(spine_pts, radii_xy)):
            # Tangent in YZ plane (crossguard curves in Y-Z!)
            if idx == 0:
                ty = spine_pts[1][1] - cy
                tz = spine_pts[1][2] - cz
            elif idx == len(spine_pts) - 1:
                ty = cy - spine_pts[idx - 1][1]
                tz = cz - spine_pts[idx - 1][2]
            else:
                ty = spine_pts[idx + 1][1] - spine_pts[idx - 1][1]
                tz = spine_pts[idx + 1][2] - spine_pts[idx - 1][2]
            tl = max(1e-5, math.hypot(ty, tz))
            ny, nz = -tz / tl, ty / tl  # perpendicular in YZ
            rings.append([
                (cx + rx, cy, cz),
                (cx, cy + ny * ry, cz + nz * ry),
                (cx - rx, cy, cz),
                (cx, cy - ny * ry, cz - nz * ry),
            ])
        tags = [tag_top, tag_tip, tag_top, tag_tip]
        self._add_ring_loft(rings, seg_tags=tags, cap_start=True, cap_end=True)

    def _build(self):
        # 1. Gothic Reliquary Tear-Drop Pommel (z = -0.39 .. -0.23)
        pom_rings = [
            self._oval_ring(-0.39, 0.002, 0.002),
            self._oval_ring(-0.35, 0.022, 0.026),
            self._oval_ring(-0.30, 0.028, 0.034),
            self._oval_ring(-0.25, 0.017, 0.020),
        ]
        self._add_ring_loft(pom_rings, seg_tags=["trim", "body", "trim", "trim", "body", "trim"])
        # Faceted crimson pommel jewel inset protruding cleanly at z=-0.32
        gem_pom = [
            self._oval_ring(-0.345, 0.004, 0.004, n=4),
            self._oval_ring(-0.315, 0.031, 0.018, n=4),
            self._oval_ring(-0.285, 0.004, 0.004, n=4),
        ]
        self._add_ring_loft(gem_pom, seg_tags=["core"] * 4)

        # 2. Braided Two-Handed Leather Grip with Antique Brass Collars (z = -0.25 .. 0.11)
        grip_rings = [
            self._oval_ring(-0.25, 0.016, 0.020),
            self._oval_ring(-0.14, 0.014, 0.018),
            self._oval_ring(-0.08, 0.017, 0.021),
            self._oval_ring(-0.04, 0.015, 0.019),
            self._oval_ring(0.06, 0.016, 0.020),
            self._oval_ring(0.11, 0.020, 0.025),
        ]
        self._add_ring_loft(grip_rings, seg_tags=["hilt"] * 6)
        # Central antique-gold grip ferrule band
        ring_band = [
            self._oval_ring(-0.095, 0.0185, 0.0225),
            self._oval_ring(-0.065, 0.0185, 0.0225),
        ]
        self._add_ring_loft(ring_band, seg_tags=["trim"] * 6, cap_start=True, cap_end=True)

        # 3. Sculpted Cathedral Crossguard Collar & Faceted Crimson Reliquary Crest (z = 0.11 .. 0.21)
        collar = [
            self._oval_ring(0.11, 0.024, 0.042),
            self._oval_ring(0.155, 0.030, 0.056),
            self._oval_ring(0.205, 0.024, 0.046),
            self._oval_ring(0.235, 0.017, 0.044),
        ]
        self._add_ring_loft(collar, seg_tags=["trim", "body", "trim", "trim", "body", "trim"])
        # Proud diamond reliquary jewel on both flats of the crossguard (ZERO overlap!)
        crest_gem = [
            self._oval_ring(0.125, 0.006, 0.006, n=4),
            self._oval_ring(0.160, 0.036, 0.028, n=4),
            self._oval_ring(0.195, 0.006, 0.006, n=4),
        ]
        self._add_ring_loft(crest_gem, seg_tags=["core"] * 4)

        # 4. Swept Gothic Lancet Arch Quillons (both +Y and -Y, curving forward with razor finials!)
        for sgn in (1.0, -1.0):
            quillon_spine = [
                (0.0, sgn * 0.036, 0.155),
                (0.0, sgn * 0.105, 0.150),
                (0.0, sgn * 0.168, 0.185),
                (0.0, sgn * 0.210, 0.248),
                (0.0, sgn * 0.195, 0.305),
            ]
            quillon_r = [
                (0.022, 0.024),
                (0.019, 0.021),
                (0.016, 0.018),
                (0.012, 0.014),
                (0.002, 0.003),
            ]
            self._add_curved_arm(quillon_spine, quillon_r, tag_top="body", tag_tip="trim")

            # Zweihander Gothic Parrying Thorns (Parierhaken) flaring out at z = 0.34..0.44!
            lug_spine = [
                (0.0, sgn * 0.040, 0.365),
                (0.0, sgn * 0.088, 0.395),
                (0.0, sgn * 0.118, 0.455),
            ]
            lug_r = [(0.013, 0.014), (0.010, 0.012), (0.002, 0.002)]
            self._add_curved_arm(lug_spine, lug_r, tag_top="body", tag_tip="edge")

        # 5. True 6-Facet Hexagonal Cathedral Greatblade (Ricasso -> Tapered Waist -> Broad Blade -> Spear Tip)
        # Segment tags around hex ring: 0-1 edge, 1-2 fuller body, 2-3 edge, 3-4 edge, 4-5 fuller body, 5-0 edge
        ricasso_tags = ["body", "body", "body", "body", "body", "body"]
        blade_tags = ["edge", "body", "edge", "edge", "body", "edge"]

        # Blackened ricasso neck (z = 0.23 .. 0.42)
        ric_rings = [
            self._hex_blade_ring(0.23, 0.016, 0.022, 0.046),
            self._hex_blade_ring(0.37, 0.016, 0.022, 0.050),
            self._hex_blade_ring(0.43, 0.017, 0.026, 0.072),
        ]
        self._add_ring_loft(ric_rings, seg_tags=ricasso_tags)

        # Main razor-beveled gothic greatblade (z = 0.43 .. 1.64) — slender, noble, deadly!
        blade_rings = [
            self._hex_blade_ring(0.43, 0.017, 0.026, 0.072),
            self._hex_blade_ring(0.68, 0.016, 0.025, 0.068),
            self._hex_blade_ring(0.98, 0.015, 0.023, 0.076),  # Subtle gothic swell near percussion point
            self._hex_blade_ring(1.28, 0.013, 0.018, 0.064),
            self._hex_blade_ring(1.48, 0.009, 0.010, 0.036),
            self._hex_blade_ring(1.64, 0.001, 0.001, 0.002),  # Needle-sharp spear tip
        ]
        self._add_ring_loft(blade_rings, seg_tags=blade_tags, cap_end=True)

        # 6. Raised Liturgical Crimson-Light Fuller Vein (strictly offset proud of fuller face -> ZERO Z-fighting!)
        for side_x in (1.0, -1.0):
            # Thin raised faceted ridge sitting cleanly at x = side_x * 0.0185 (proud of blade's 0.015..0.017!)
            vein_rings = []
            for z, wy, px in (
                (0.25, 0.002, 0.0170),
                (0.32, 0.010, 0.0195),
                (0.75, 0.009, 0.0188),
                (1.12, 0.007, 0.0165),
                (1.26, 0.001, 0.0138),
            ):
                vein_rings.append([
                    (side_x * (px - 0.0025), wy, z),
                    (side_x * px, 0.0, z),
                    (side_x * (px - 0.0025), -wy, z),
                ])
            n_v = 3
            base = len(self.verts)
            for r in vein_rings:
                self.verts.extend(r)
            for ri in range(len(vein_rings) - 1):
                r0 = base + ri * n_v
                r1 = base + (ri + 1) * n_v
                for k in range(2):
                    if side_x > 0:
                        self.tris.append((r0 + k, r0 + k + 1, r1 + k + 1))
                        self.tris.append((r0 + k, r1 + k + 1, r1 + k))
                    else:
                        self.tris.append((r0 + k, r1 + k + 1, r0 + k + 1))
                        self.tris.append((r0 + k, r1 + k, r1 + k + 1))
                    self.tags.append("core")
                    self.tags.append("core")

        self.base_local = (0.0, 0.0, 0.24)
        self.tip_local = (0.0, 0.0, 1.65)

    def transform(self, hand_world_mat):
        """Transform Carillon vertices + base/tip into world space using R_Hand matrix."""
        m = hand_world_mat
        out_v = [
            (
                m[0]*x + m[1]*y + m[2]*z + m[3],
                m[4]*x + m[5]*y + m[6]*z + m[7],
                m[8]*x + m[9]*y + m[10]*z + m[11],
            )
            for (x, y, z) in self.verts
        ]
        bx, by, bz = self.base_local
        tx, ty, tz = self.tip_local
        w_base = (
            m[0]*bx + m[1]*by + m[2]*bz + m[3],
            m[4]*bx + m[5]*by + m[6]*bz + m[7],
            m[8]*bx + m[9]*by + m[10]*bz + m[11],
        )
        w_tip = (
            m[0]*tx + m[1]*ty + m[2]*tz + m[3],
            m[4]*tx + m[5]*ty + m[6]*tz + m[7],
            m[8]*tx + m[9]*ty + m[10]*tz + m[11],
        )
        return out_v, w_base, w_tip

    def get_colors(self, palette, overdrive=False):
        core = palette["sword_core"]
        if overdrive:
            core = (
                min(255, core[0] + 65),
                min(255, core[1] + 55),
                min(255, core[2] + 45),
            )
        cmap = {
            "body": palette["sword_body"],
            "edge": palette["sword_edge"],
            "core": core,
            "hilt": (36, 22, 28),
            "trim": palette.get("sword_trim", (184, 154, 102)),
        }
        return [cmap[t] for t in self.tags]


def load_character_models():
    """Load LOD0 (OpenGL) and LOD1 (Software) rigged Mireille models + Carillon greatsword."""
    lod0 = RiggedModel(os.path.join(MODELS_DIR, "mireille_lod0.qbm"))
    lod1 = RiggedModel(os.path.join(MODELS_DIR, "mireille_lod1.qbm"))
    sword = GothicSwordMesh()
    return lod0, lod1, sword


def load_character_asset(char_id="mireille"):
    """Load (lod0, lod1, bespoke_weapon_mesh) for any fighter ID, safely falling back to Mireille."""
    from engine.weapons import create_weapon_mesh
    p0 = os.path.join(MODELS_DIR, f"{char_id}_lod0.qbm")
    p1 = os.path.join(MODELS_DIR, f"{char_id}_lod1.qbm")
    if not os.path.isfile(p0):
        p0 = os.path.join(MODELS_DIR, "mireille_lod0.qbm")
    if not os.path.isfile(p1):
        p1 = os.path.join(MODELS_DIR, "mireille_lod1.qbm")
    return RiggedModel(p0), RiggedModel(p1), create_weapon_mesh(char_id)


def load_all_character_assets():
    """Preload all roster characters' LOD0/LOD1 rigs and bespoke 3D weapons."""
    from engine.roster import CHARACTER_IDS
    return {cid: load_character_asset(cid) for cid in CHARACTER_IDS}
