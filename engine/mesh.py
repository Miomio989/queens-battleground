"""Compact .qbm rigged mesh loader, procedural 3D Gothic Greatsword, and fast CPU skinning."""
import json
import math
import os
import struct
import zlib

from engine.config import MODELS_DIR, remap_rgb
from engine.math3d import mat4_identity, mat4_mul, mat4_trs

# Optional NumPy acceleration (gracefully falls back to fast pure Python if unavailable!)
try:
    import numpy as _np
    HAS_NUMPY = True
except ImportError:
    _np = None
    HAS_NUMPY = False


class SubMesh:
    """Single material submesh with bind-pose vertices, UVs, bone weights, and triangles."""

    def __init__(self, name, texture, pos, norm, uv, jnt, wgt, tris, tri_rgb, double_sided=False):
        self.name = name
        self.texture = texture
        self.double_sided = double_sided
        self.n_verts = len(pos)
        self.n_tris = len(tris)
        # Pure-Python tuples for zero-NumPy compatibility
        self.pos = pos          # list of (x, y, z)
        self.norm = norm        # list of (nx, ny, nz)
        self.uv = uv            # list of (u, v)
        self.jnt = jnt          # list of (b0, b1)
        self.wgt = wgt          # list of (w0, w1) in [0..1]
        self.tris = tris        # list of (a, b, c)
        self.tri_rgb = tri_rgb  # list of (r, g, b)

        # Pre-flattened arrays for ultra-fast NumPy skinning & OpenGL vertex pointers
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
        else:
            self.np_pos = None

    def get_palette_tri_rgb(self, palette):
        """Return palette-shifted per-triangle RGB colors for software rendering."""
        rule = palette["mat_shift"].get(self.name)
        if not rule:
            return self.tri_rgb
        return [remap_rgb(r, g, b, rule) for (r, g, b) in self.tri_rgb]


class RiggedModel:
    """25-bone rigged 3D character loaded from .qbm with fast hierarchical FK + LBS skinning."""

    DOUBLE_SIDED_MATS = {"M_hair", "M_skirt", "M_lace"}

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

        # Precompute local rest offsets from parent head -> child head
        self.local_offsets = []
        for i, b in enumerate(self.bones):
            p = b["parent"]
            hx, hy, hz = b["head"]
            if p >= 0:
                px, py, pz = self.bones[p]["head"]
                self.local_offsets.append((hx - px, hy - py, hz - pz))
            else:
                self.local_offsets.append((hx, hy, hz))

        # Unpack all submeshes cleanly
        self.parts = []
        off = 0
        for pm in meta["parts"]:
            nv = pm["n_verts"]
            nt = pm["n_tris"]

            sz_pos = nv * 12
            pos_raw = struct.unpack_from(f"<{nv * 3}f", raw, off)
            off += sz_pos
            pos = [(pos_raw[i], pos_raw[i + 1], pos_raw[i + 2]) for i in range(0, nv * 3, 3)]

            sz_nrm = nv * 12
            nrm_raw = struct.unpack_from(f"<{nv * 3}f", raw, off)
            off += sz_nrm
            norm = [(nrm_raw[i], nrm_raw[i + 1], nrm_raw[i + 2]) for i in range(0, nv * 3, 3)]

            sz_uv = nv * 8
            uv_raw = struct.unpack_from(f"<{nv * 2}f", raw, off)
            off += sz_uv
            uv = [(uv_raw[i], uv_raw[i + 1]) for i in range(0, nv * 2, 2)]

            jnt_raw = raw[off:off + nv * 2]
            off += nv * 2
            jnt = [(jnt_raw[i], jnt_raw[i + 1]) for i in range(0, nv * 2, 2)]

            wgt_raw = raw[off:off + nv * 2]
            off += nv * 2
            wgt = [(wgt_raw[i] / 255.0, wgt_raw[i + 1] / 255.0) for i in range(0, nv * 2, 2)]

            tri_raw = struct.unpack_from(f"<{nt * 3}H", raw, off)
            off += nt * 6
            tris = [(tri_raw[i], tri_raw[i + 1], tri_raw[i + 2]) for i in range(0, nt * 3, 3)]

            rgb_raw = raw[off:off + nt * 3]
            off += nt * 3
            tri_rgb = [(rgb_raw[i], rgb_raw[i + 1], rgb_raw[i + 2]) for i in range(0, nt * 3, 3)]

            self.parts.append(
                SubMesh(
                    pm["name"],
                    pm["texture"],
                    pos, norm, uv, jnt, wgt, tris, tri_rgb,
                    double_sided=(pm["name"] in self.DOUBLE_SIDED_MATS),
                )
            )

    def compute_skin_matrices(self, root_pos, root_yaw_deg, pose_rotations, root_offset=(0.0, 0.0, 0.0)):
        """Compute world-space bone matrices AND skinning matrices (world * inv_bind).

        pose_rotations: dict of bone_name -> (rx_deg, ry_deg, rz_deg)
        Returns (world_mats, skin_mats) — lists of 16-float row-major matrices.
        """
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
                # Root bone carries world position + facing yaw + pose offset
                m_root = mat4_trs(wx + ox, wy + oy, wz + oz, rx, root_yaw_deg + ry, rz)
                world_mats[i] = m_root
            else:
                m_loc = mat4_trs(lx, ly, lz, rx, ry, rz)
                world_mats[i] = mat4_mul(world_mats[p], m_loc)

            # Bind pose is pure translation by bind_head, so inv_bind is T(-hx, -hy, -hz)
            hx, hy, hz = self.bind_heads[i]
            wm = world_mats[i]
            # Fast wm @ T(-hx, -hy, -hz): only translation column changes!
            sm = list(wm)
            sm[3] = wm[3] - (wm[0] * hx + wm[1] * hy + wm[2] * hz)
            sm[7] = wm[7] - (wm[4] * hx + wm[5] * hy + wm[6] * hz)
            sm[11] = wm[11] - (wm[8] * hx + wm[9] * hy + wm[10] * hz)
            skin_mats[i] = sm

        return world_mats, skin_mats

    def skin_submesh_np(self, part, skin_mats_np):
        """Vectorized NumPy 2-bone Linear Blend Skinning (returns world_pos, world_norm)."""
        # skin_mats_np: (B, 4, 4) float32
        m0 = skin_mats_np[part.np_j0]  # (N, 4, 4)
        m1 = skin_mats_np[part.np_j1]
        # Blended 3x4 affine transform per vertex
        w0 = part.np_w0[:, :, None]  # (N, 1, 1)
        w1 = part.np_w1[:, :, None]
        M = m0[:, :3, :] * w0 + m1[:, :3, :] * w1  # (N, 3, 4)
        R = M[:, :, :3]
        T = M[:, :, 3]
        v = part.np_pos
        n = part.np_norm
        out_v = _np.einsum("nij,nj->ni", R, v) + T
        out_n = _np.einsum("nij,nj->ni", R, n)
        lens = _np.linalg.norm(out_n, axis=1, keepdims=True)
        out_n /= _np.maximum(lens, 1e-6)
        return out_v, out_n

    def skin_submesh_py(self, part, skin_mats):
        """Pure-Python 2-bone Linear Blend Skinning (zero third-party libs required)."""
        out_v = [None] * part.n_verts
        out_n = [None] * part.n_verts
        pos = part.pos
        norm = part.norm
        jnt = part.jnt
        wgt = part.wgt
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
    """Procedural 3D Gothic Runed Greatsword ('Eclipse Cleaver') matching the concept art.

    Local coordinates (attached to R_Hand):
      - Grip sits at origin (0, 0, 0)
      - Pommel extends to (0, 0, -0.34)
      - Broad gothic runed blade extends forward along +Z to z = +1.62!
      - Blade flat faces +/-X, sharp bevel edges face +/-Y!
    """

    def __init__(self):
        self.verts = []
        self.tris = []
        self.tags = []  # "body", "edge", "core", "hilt" for crisp palette coloring
        self._build()

    def _add_prism(self, z0, z1, x0, y0, x1, y1, tag):
        """Add an octagonal/diamond-profile blade or hilt segment between z0 and z1."""
        base = len(self.verts)
        # 4-point diamond cross section at z0 and z1: +Y (top edge), +X (flat), -Y (bottom edge), -X (flat)
        pts0 = [(0.0, y0, z0), (x0, 0.0, z0), (0.0, -y0, z0), (-x0, 0.0, z0)]
        pts1 = [(0.0, y1, z1), (x1, 0.0, z1), (0.0, -y1, z1), (-x1, 0.0, z1)]
        self.verts.extend(pts0)
        self.verts.extend(pts1)
        for k in range(4):
            kn = (k + 1) % 4
            a, b = base + k, base + kn
            c, d = base + 4 + kn, base + 4 + k
            self.tris.append((a, b, c))
            self.tris.append((a, c, d))
            self.tags.append(tag)
            self.tags.append(tag)

    def _add_box(self, cx, cy, cz, hx, hy, hz, tag):
        b = len(self.verts)
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    self.verts.append((cx + sx * hx, cy + sy * hy, cz + sz * hz))
        faces = [
            (0, 1, 3, 2), (4, 6, 7, 5),
            (0, 4, 5, 1), (2, 3, 7, 6),
            (0, 2, 6, 4), (1, 5, 7, 3),
        ]
        for f0, f1, f2, f3 in faces:
            self.tris.append((b + f0, b + f1, b + f2))
            self.tris.append((b + f0, b + f2, b + f3))
            self.tags.append(tag)
            self.tags.append(tag)

    def _build(self):
        # 1. Sleek two-handed gothic hilt & blood-ruby pommel
        self._add_prism(-0.28, 0.12, 0.017, 0.020, 0.019, 0.022, "hilt")
        self._add_prism(-0.37, -0.28, 0.010, 0.012, 0.032, 0.035, "core")

        # 2. Refined Gothic winged crossguard (sleek BlazBlue / DMC / concept-art silhouette!)
        self._add_box(0.0, 0.0, 0.15, 0.030, 0.165, 0.034, "body")
        # Swept-forward gothic guard fangs
        self._add_box(0.0, 0.155, 0.21, 0.018, 0.028, 0.075, "edge")
        self._add_box(0.0, -0.155, 0.21, 0.018, 0.028, 0.075, "edge")
        # Glowing Blood Ruby core gem in crossguard center
        self._add_box(0.0, 0.0, 0.17, 0.040, 0.046, 0.040, "core")

        # 3. Sleek broad gothic greatsword blade — dark obsidian fuller + razor steel edges
        self._add_prism(0.18, 0.38, 0.022, 0.108, 0.019, 0.092, "body")
        # Glowing crimson rune vein running up the blade center!
        self._add_box(0.0, 0.0, 0.72, 0.021, 0.022, 0.44, "core")
        # Main broadsword blade shaft
        self._add_prism(0.38, 1.24, 0.019, 0.088, 0.016, 0.078, "edge")
        # Dark obsidian inner core panel on blade
        self._add_box(0.0, 0.0, 0.80, 0.020, 0.042, 0.36, "body")
        # Razor tapered spear-tip
        self._add_prism(1.24, 1.60, 0.016, 0.078, 0.002, 0.003, "edge")

        # Compute base & tip reference points for slash ribbon trails!
        self.base_local = (0.0, 0.0, 0.22)
        self.tip_local = (0.0, 0.0, 1.62)

    def transform(self, hand_world_mat):
        """Transform sword vertices + base/tip into world space using R_Hand matrix."""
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
                min(255, core[0] + 60),
                min(255, core[1] + 45),
                min(255, core[2] + 45),
            )
        cmap = {
            "body": palette["sword_body"],
            "edge": palette["sword_edge"],
            "core": core,
            "hilt": (36, 20, 26),
        }
        return [cmap[t] for t in self.tags]


def load_character_models():
    """Load LOD0 (OpenGL) and LOD1 (Software) rigged Vespera models."""
    lod0 = RiggedModel(os.path.join(MODELS_DIR, "mireille_lod0.qbm"))
    lod1 = RiggedModel(os.path.join(MODELS_DIR, "mireille_lod1.qbm"))
    sword = GothicSwordMesh()
    return lod0, lod1, sword
