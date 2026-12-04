"""Sculpted 3D Bespoke Weapon Meshes for all 7 Queen's Battleground Fighters.

All weapons share the exact GothicSwordMesh interface (.verts, .tris, .tags,
.base_local, .tip_local, .transform(hand_world_mat), .get_colors(palette, overdrive))
for zero-overhead compatibility with both OpenGL 1.1 and Software renderers.
"""
import math


def _norm3(a):
    l = max(1e-9, math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]))
    return (a[0] / l, a[1] / l, a[2] / l)


def _cross3(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


class WeaponMeshBase:
    """Shared manifold lofting, curved-arm, torus-loop, and transform engine for 3D weapons."""

    def __init__(self, mirror=False):
        self.verts = []
        self.tris = []
        self.tags = []  # "body", "edge", "core", "hilt", "trim", "bone", "cloth"
        self.base_local = (0.0, 0.0, 0.20)
        self.tip_local = (0.0, 0.0, 1.50)
        self.offhand = None  # optional second weapon drawn in L_Hand (dual wield)
        self._build()
        if mirror:
            self._mirror_x()

    def _mirror_x(self):
        """Left-hand twin: mirror across the sagittal plane and keep the triangle winding outward."""
        self.verts = [(-x, y, z) for (x, y, z) in self.verts]
        self.tris = [(a, c, b) for (a, b, c) in self.tris]
        self.base_local = (-self.base_local[0], self.base_local[1], self.base_local[2])
        self.tip_local = (-self.tip_local[0], self.tip_local[1], self.tip_local[2])

    def _add_hoop(self, center, axis, major, minor, segs=18, tsegs=6, tag="trim"):
        """Closed metal torus (hoop) around an arbitrary axis."""
        ax = _norm3(axis)
        ref = (1.0, 0.0, 0.0) if abs(ax[0]) < 0.85 else (0.0, 1.0, 0.0)
        u = _norm3(_cross3(ax, ref))
        v = _cross3(ax, u)
        rings = []
        for i in range(segs + 1):
            a = (i % segs) / float(segs) * math.tau
            rad = (math.cos(a) * u[0] + math.sin(a) * v[0], math.cos(a) * u[1] + math.sin(a) * v[1], math.cos(a) * u[2] + math.sin(a) * v[2])
            c = (center[0] + rad[0] * major, center[1] + rad[1] * major, center[2] + rad[2] * major)
            ring = []
            for k in range(tsegs):
                b = k / float(tsegs) * math.tau
                cb, sb = math.cos(b) * minor, math.sin(b) * minor
                ring.append((c[0] + rad[0] * cb + ax[0] * sb, c[1] + rad[1] * cb + ax[1] * sb, c[2] + rad[2] * cb + ax[2] * sb))
            rings.append(ring)
        self._add_ring_loft(rings, seg_tags=[tag] * tsegs)

    def _add_curved_blade(self, path, widths, thicks, tags=("edge", "body", "body", "edge"), cap_end=True):
        """Loft a lens-section blade along a curved path in the X-Z plane (edge on the convex side)."""
        rings = []
        n = len(path)
        for i in range(n):
            p0 = path[max(0, i - 1)]
            p1 = path[min(n - 1, i + 1)]
            tx, tz = p1[0] - p0[0], p1[2] - p0[2]
            tl = max(1e-6, math.hypot(tx, tz))
            tx, tz = tx / tl, tz / tl
            sx, sz = -tz, tx          # in-plane normal (convex / edge side is -s)
            cx, cy, cz = path[i]
            w, t = widths[i], thicks[i]
            rings.append([(cx + sx * w, cy, cz + sz * w), (cx, cy + t, cz), (cx - sx * w, cy, cz - sz * w), (cx, cy - t, cz)])
        self._add_ring_loft(rings, seg_tags=list(tags), cap_end=cap_end)

    def _build(self):
        raise NotImplementedError

    def _add_ring_loft(self, rings, seg_tags=None, cap_start=False, cap_end=False):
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
            last = base + (len(rings) - 1) * n
            cx = sum(p[0] for p in rings[-1]) / n
            cy = sum(p[1] for p in rings[-1]) / n
            cz = sum(p[2] for p in rings[-1]) / n
            self.verts.append((cx, cy, cz))
            for k in range(n):
                kn = (k + 1) % n
                self.tris.append((c_idx, last + k, last + kn))
                self.tags.append(seg_tags[k] if seg_tags else "body")

    def _cyl_ring(self, z, rx, ry, segs=8, cx=0.0, cy=0.0):
        return [
            (cx + rx * math.cos(k * math.tau / segs), cy + ry * math.sin(k * math.tau / segs), z)
            for k in range(segs)
        ]

    def _add_tube(self, pts, rads, segs=8, tag="body", cap_start=True, cap_end=True):
        rings = []
        n = len(pts)
        for i in range(n):
            cx, cy, cz = pts[i]
            if i == 0:
                tx, ty, tz = pts[1][0] - cx, pts[1][1] - cy, pts[1][2] - cz
            elif i == n - 1:
                tx, ty, tz = cx - pts[i - 1][0], cy - pts[i - 1][1], cz - pts[i - 1][2]
            else:
                tx, ty, tz = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1], pts[i + 1][2] - pts[i - 1][2]
            tl = max(1e-6, math.sqrt(tx * tx + ty * ty + tz * tz))
            tx, ty, tz = tx / tl, ty / tl, tz / tl
            ref = (1.0, 0.0, 0.0) if abs(tx) < 0.85 else (0.0, 1.0, 0.0)
            bx = ty * ref[2] - tz * ref[1]
            by = tz * ref[0] - tx * ref[2]
            bz = tx * ref[1] - ty * ref[0]
            bl = max(1e-6, math.sqrt(bx * bx + by * by + bz * bz))
            bx, by, bz = bx / bl, by / bl, bz / bl
            nx = by * tz - bz * ty
            ny = bz * tx - bx * tz
            nz = bx * ty - by * tx
            r = rads[i]
            rx, ry = (r[0], r[1]) if isinstance(r, (tuple, list)) else (r, r)
            ring = []
            for k in range(segs):
                a = k * math.tau / segs
                ca, sa = math.cos(a) * rx, math.sin(a) * ry
                ring.append((cx + bx * ca + nx * sa, cy + by * ca + ny * sa, cz + bz * ca + nz * sa))
            rings.append(ring)
        self._add_ring_loft(rings, seg_tags=[tag] * segs, cap_start=cap_start, cap_end=cap_end)

    def _add_ellipsoid(self, center, rx, ry, rz, seg_u=10, seg_v=7, tag="bone"):
        cx, cy, cz = center
        rings = []
        for iv in range(1, seg_v):
            phi = (iv / float(seg_v)) * math.pi
            sp, cp = math.sin(phi), math.cos(phi)
            ring = []
            for iu in range(seg_u):
                th = (iu / float(seg_u)) * math.tau
                ring.append((cx + rx * sp * math.cos(th), cy + ry * cp, cz + rz * sp * math.sin(th)))
            rings.append(ring)
        self._add_ring_loft(rings, seg_tags=[tag] * seg_u, cap_start=True, cap_end=True)

    def transform(self, hand_world_mat):
        m = hand_world_mat
        out_v = [
            (
                m[0] * x + m[1] * y + m[2] * z + m[3],
                m[4] * x + m[5] * y + m[6] * z + m[7],
                m[8] * x + m[9] * y + m[10] * z + m[11],
            )
            for (x, y, z) in self.verts
        ]
        bx, by, bz = self.base_local
        tx, ty, tz = self.tip_local
        w_base = (
            m[0] * bx + m[1] * by + m[2] * bz + m[3],
            m[4] * bx + m[5] * by + m[6] * bz + m[7],
            m[8] * bx + m[9] * by + m[10] * bz + m[11],
        )
        w_tip = (
            m[0] * tx + m[1] * ty + m[2] * tz + m[3],
            m[4] * tx + m[5] * ty + m[6] * tz + m[7],
            m[8] * tx + m[9] * ty + m[10] * tz + m[11],
        )
        return out_v, w_base, w_tip

    def get_colors(self, palette, overdrive=False):
        core = palette["sword_core"]
        if overdrive:
            core = (min(255, core[0] + 65), min(255, core[1] + 55), min(255, core[2] + 45))
        cmap = {
            "body": palette.get("weapon_body", palette["sword_body"]),
            "edge": palette.get("weapon_edge", palette["sword_edge"]),
            "core": core,
            "hilt": palette.get("weapon_hilt", (42, 30, 36)),
            "trim": palette.get("sword_trim", (196, 168, 108)),
            "bone": (228, 224, 214),
            "socket": (20, 14, 26),
            "cloth": palette.get("weapon_cloth", core),
        }
        return [cmap.get(t, cmap["body"]) for t in self.tags]


class GiantTailorShearsMesh(WeaponMeshBase):
    """Lisette's 'Silver Seam' — Oversized Victorian Silver Tailoring Shears (Ref 1.png)."""

    def _build(self):
        # Twin crossed razor scissor blades pivoting at z = 0.42, splayed in lethal open V!
        for sgn, x_off in ((1.0, 0.011), (-1.0, -0.011)):
            ang = math.radians(10.5 * sgn)
            ca, sa = math.cos(ang), math.sin(ang)

            def rot_b(lx, ly, lz):
                # Pivot at (0, 0, 0.42)
                dz = lz - 0.42
                ry = ly * ca + dz * sa
                rz = 0.42 - ly * sa + dz * ca
                return (lx + x_off, ry, rz)

            # Sculpted 4-facet beveled scissor blade from handle shank (z=0.18) -> tip (z=1.34)
            blade_rings = []
            for z, y_top, y_bot, w_x in (
                (0.18,  0.022 * sgn, -0.022 * sgn, 0.010),
                (0.42,  0.036 * sgn, -0.026 * sgn, 0.012),
                (0.76,  0.048 * sgn, -0.018 * sgn, 0.011),
                (1.08,  0.038 * sgn, -0.010 * sgn, 0.008),
                (1.34,  0.004 * sgn, -0.002 * sgn, 0.002),
            ):
                ym = 0.5 * (y_top + y_bot)
                blade_rings.append([
                    rot_b(0.0, y_top, z),
                    rot_b(w_x, ym, z),
                    rot_b(0.0, y_bot, z),
                    rot_b(-w_x, ym, z),
                ])
            self._add_ring_loft(blade_rings, seg_tags=["edge", "edge", "body", "body"], cap_start=True, cap_end=True)

            # Iconic sculpted oval finger-ring handles behind the pivot!
            ring_pts = []
            cy_loop = -0.105 * sgn
            cz_loop = 0.02 if sgn > 0 else -0.04
            rx_l = 0.088 if sgn > 0 else 0.115  # Asymmetric tailor thumb & multi-finger bow!
            rz_l = 0.135 if sgn > 0 else 0.165
            for k in range(17):
                t = (k / 16.0) * math.tau
                ring_pts.append((x_off, cy_loop + rx_l * math.sin(t), cz_loop + rz_l * math.cos(t)))
            self._add_tube(ring_pts, [0.014] * len(ring_pts), segs=6, tag="edge", cap_start=False, cap_end=False)
            # Connect shank to ring
            self._add_tube([(x_off, 0.0, 0.24), (x_off, cy_loop * 0.5, cz_loop + rz_l * 0.85)], [0.014, 0.014], segs=6, tag="edge")

        # Raised golden brass pivot bolt & nut at z = 0.42
        self._add_tube([(-0.028, 0.0, 0.42), (0.028, 0.0, 0.42)], [0.024, 0.024], segs=8, tag="trim")
        self.base_local = (0.0, 0.0, 0.36)
        self.tip_local = (0.0, 0.0, 1.36)


class GlacialEstocMesh(WeaponMeshBase):
    """Isolde's 'Winter's Edge' — Glacial Crystal Sovereign Estoc/Rapier (Ref 2.png)."""

    def _build(self):
        # Grip & crystalline diamond pommel
        self._add_ring_loft([
            self._cyl_ring(-0.26, 0.005, 0.005, 6),
            self._cyl_ring(-0.21, 0.028, 0.028, 6),
            self._cyl_ring(-0.15, 0.015, 0.015, 6),
        ], seg_tags=["core"] * 6, cap_start=True, cap_end=True)
        self._add_ring_loft([
            self._cyl_ring(-0.15, 0.016, 0.018, 8),
            self._cyl_ring(0.08, 0.018, 0.020, 8),
        ], seg_tags=["hilt"] * 8, cap_end=True)

        # Swept baroque silver basket/knuckle-bow loop guard (iconic feature from 2.png!)
        bow_pts = []
        for k in range(13):
            t = k / 12.0
            a = -0.3 + t * (math.pi + 0.6)
            bow_pts.append((0.0, 0.135 * math.sin(a), -0.02 + 0.165 * math.cos(a)))
        self._add_tube(bow_pts, [0.010] * len(bow_pts), segs=6, tag="trim")
        # S-curved cross-quillons
        for sgn in (1.0, -1.0):
            q = [(0.0, 0.0, 0.12), (0.0, sgn * 0.095, 0.15), (0.0, sgn * 0.175, 0.21)]
            self._add_tube(q, [0.013, 0.010, 0.003], segs=6, tag="trim")

        # Slender faceted crystalline needle blade (z = 0.12 .. 1.66)
        rings = []
        for z, rx, ry in (
            (0.12, 0.014, 0.036),
            (0.45, 0.013, 0.032),
            (0.95, 0.011, 0.025),
            (1.38, 0.008, 0.015),
            (1.66, 0.001, 0.002),
        ):
            rings.append([(rx, 0.0, z), (0.0, ry, z), (-rx, 0.0, z), (0.0, -ry, z)])
        self._add_ring_loft(rings, seg_tags=["edge", "core", "edge", "core"], cap_end=True)
        self.base_local = (0.0, 0.0, 0.16)
        self.tip_local = (0.0, 0.0, 1.66)


class OniWarMaulMesh(WeaponMeshBase):
    """Akane's 'Cinderfall' — Heavy Twin-Headed Banded Iron War-Maul (Ref 3.png)."""

    def _build(self):
        # Long dark iron-shod hardwood shaft spanning both behind and ahead of grip!
        self._add_ring_loft([
            self._cyl_ring(-0.72, 0.024, 0.024, 8),
            self._cyl_ring(0.00, 0.023, 0.023, 8),
            self._cyl_ring(1.16, 0.026, 0.026, 8),
        ], seg_tags=["hilt"] * 8, cap_start=True, cap_end=True)

        # Massive octagonal banded cast-iron drum heads on BOTH ends!
        for z0, z1, rad in ((1.06, 1.48, 0.125), (-0.84, -0.54, 0.095)):
            zm = 0.5 * (z0 + z1)
            rings = [
                self._cyl_ring(z0, rad * 0.78, rad * 0.78, 8),
                self._cyl_ring(z0 + 0.05, rad, rad, 8),
                self._cyl_ring(zm - 0.03, rad * 1.04, rad * 1.04, 8),
                self._cyl_ring(zm + 0.03, rad * 1.04, rad * 1.04, 8),
                self._cyl_ring(z1 - 0.05, rad, rad, 8),
                self._cyl_ring(z1, rad * 0.78, rad * 0.78, 8),
            ]
            self._add_ring_loft(rings, seg_tags=["body", "body", "trim", "body", "body", "body", "trim", "body"], cap_start=True, cap_end=True)
            # Glowing molten ember center forge-band proud of drum surface!
            ember_rings = [
                self._cyl_ring(zm - 0.024, rad * 1.07, rad * 1.07, 8),
                self._cyl_ring(zm + 0.024, rad * 1.07, rad * 1.07, 8),
            ]
            self._add_ring_loft(ember_rings, seg_tags=["core"] * 8)
        self.base_local = (0.0, 0.0, 0.30)
        self.tip_local = (0.0, 0.0, 1.48)


class SeraphGreatswordMesh(WeaponMeshBase):
    """Seraphine's 'Daybreak' — Radiant Winged Seraphic Holy Greatsword (Ref 4.png)."""

    def _build(self):
        # Pommel & ivory-gold grip
        self._add_ring_loft([
            self._cyl_ring(-0.34, 0.006, 0.006, 8),
            self._cyl_ring(-0.28, 0.034, 0.034, 8),
            self._cyl_ring(-0.22, 0.018, 0.018, 8),
        ], seg_tags=["trim"] * 8, cap_start=True, cap_end=True)
        self._add_ring_loft([
            self._cyl_ring(-0.22, 0.018, 0.020, 8),
            self._cyl_ring(0.12, 0.020, 0.022, 8),
        ], seg_tags=["hilt"] * 8)

        # Sweeping golden winged cross-guard + radiant sun medallion!
        self._add_ellipsoid((0.0, 0.0, 0.16), 0.032, 0.056, 0.056, seg_u=8, seg_v=5, tag="core")
        for sgn in (1.0, -1.0):
            wing_q = [
                (0.0, sgn * 0.03, 0.15),
                (0.0, sgn * 0.13, 0.18),
                (0.0, sgn * 0.23, 0.25),
                (0.0, sgn * 0.28, 0.33),
            ]
            self._add_tube(wing_q, [(0.016, 0.024), (0.014, 0.020), (0.010, 0.014), (0.002, 0.003)], segs=6, tag="trim")

        # Broad luminous silver-gold hexagonal paladin greatblade (z = 0.18 .. 1.60)
        rings = []
        for z, rx, wf, we in (
            (0.18, 0.016, 0.026, 0.068),
            (0.60, 0.015, 0.024, 0.064),
            (1.12, 0.013, 0.020, 0.056),
            (1.42, 0.009, 0.012, 0.034),
            (1.60, 0.001, 0.001, 0.002),
        ):
            rings.append([
                (0.0, we, z), (rx, wf, z), (rx, -wf, z),
                (0.0, -we, z), (-rx, -wf, z), (-rx, wf, z),
            ])
        self._add_ring_loft(rings, seg_tags=["edge", "core", "edge", "edge", "core", "edge"], cap_end=True)
        self.base_local = (0.0, 0.0, 0.20)
        self.tip_local = (0.0, 0.0, 1.60)


class SkullScytheMesh(WeaponMeshBase):
    """Nyx's 'Mourning Star' — Amethyst Gothic Skull-Mounted Reaper Scythe (Ref 5.png)."""

    def _build(self):
        # Tall dark-amethyst polearm shaft with gilded end-ferrules (z = -0.66 .. 1.48)
        self._add_ring_loft([
            self._cyl_ring(-0.66, 0.008, 0.008, 8),
            self._cyl_ring(-0.60, 0.028, 0.028, 8),
            self._cyl_ring(-0.52, 0.020, 0.020, 8),
        ], seg_tags=["trim"] * 8, cap_start=True)
        self._add_ring_loft([
            self._cyl_ring(-0.52, 0.018, 0.018, 8),
            self._cyl_ring(1.36, 0.020, 0.020, 8),
        ], seg_tags=["hilt"] * 8)
        self._add_ring_loft([
            self._cyl_ring(1.34, 0.026, 0.026, 8),
            self._cyl_ring(1.42, 0.030, 0.030, 8),
        ], seg_tags=["trim"] * 8)

        # Sculpted 3D Ivory Gothic Skull Mount at shaft head (z = 1.50)!
        self._add_ellipsoid((0.0, 0.00, 1.52), 0.082, 0.088, 0.095, seg_u=10, seg_v=7, tag="bone")
        self._add_ellipsoid((0.0, 0.01, 1.43), 0.054, 0.048, 0.056, seg_u=8, seg_v=5, tag="bone")  # Jaw
        # Sunken dark eye sockets on both faces so skull reads unmistakably from any angle!
        for sx in (0.068, -0.068):
            for sy in (-0.028, 0.028):
                self._add_ellipsoid((sx, sy, 1.525), 0.020, 0.022, 0.024, seg_u=6, seg_v=4, tag="socket")

        # Massive sweeping curved crescent spectral-violet reaper scythe blade!
        blade_rings = []
        steps = 12
        for i in range(steps):
            t = i / float(steps - 1)
            # Sweeping graceful scythe arc from skull (y=0.05, z=1.52) outward & curving down to sharp reaping tip!
            cy = 0.06 + 0.72 * math.sin(t * math.pi * 0.62) + 0.14 * t
            cz = 1.54 + 0.18 * math.sin(t * math.pi * 0.85) - 0.42 * (t ** 1.85)
            chord = 0.135 * (1.0 - 0.88 * (t ** 1.5)) * (0.72 + 0.35 * math.sin(t * math.pi))
            thick = 0.016 * (1.0 - 0.82 * t)
            # Direction toward inner concave cutting edge (down & inward)
            ex, ey, ez = 0.0, -0.35 * chord, -0.94 * chord
            blade_rings.append([
                (0.0, cy + 0.18 * chord, cz + 0.25 * chord),  # Metallic dorsal spine
                (thick, cy, cz),
                (0.0, cy + ey, cz + ez),                      # Glowing spectral violet reaping edge!
                (-thick, cy, cz),
            ])
        self._add_ring_loft(blade_rings, seg_tags=["edge", "core", "core", "edge"], cap_start=True, cap_end=True)
        self.base_local = (0.0, 0.08, 1.42)
        self.tip_local = (0.0, 0.82, 1.26)


class CrimsonRapierMesh(WeaponMeshBase):
    """Vesper's 'Rosethorn' — Aristocratic Crimson-Silver Dueling Rapier (Ref 6.png)."""

    def _build(self):
        # Ruby rose pommel & black velvet grip
        self._add_ellipsoid((0.0, 0.0, -0.22), 0.024, 0.024, 0.028, seg_u=8, seg_v=5, tag="core")
        self._add_ring_loft([
            self._cyl_ring(-0.19, 0.014, 0.016, 8),
            self._cyl_ring(0.08, 0.016, 0.018, 8),
        ], seg_tags=["hilt"] * 8)

        # Ornate baroque silver swept-hilt cup & thorny rose cross-quillons!
        self._add_ring_loft([
            self._cyl_ring(0.07, 0.022, 0.022, 10),
            self._cyl_ring(0.11, 0.068, 0.068, 10),
            self._cyl_ring(0.14, 0.036, 0.036, 10),
        ], seg_tags=["trim"] * 10, cap_start=True, cap_end=True)
        for sgn in (1.0, -1.0):
            q = [(0.0, 0.0, 0.12), (0.0, sgn * 0.11, 0.14), (0.0, sgn * 0.18, 0.09)]
            self._add_tube(q, [0.011, 0.008, 0.003], segs=6, tag="trim")
            # Knuckle-guard filigree loop
            loop = [(0.0, sgn * 0.05, 0.11), (0.0, sgn * 0.095, -0.02), (0.0, sgn * 0.03, -0.18)]
            self._add_tube(loop, [0.007, 0.007, 0.006], segs=6, tag="core")

        # Ultra-slender gleaming silver dueling needle blade (z = 0.14 .. 1.56)
        rings = []
        for z, rx, ry in (
            (0.14, 0.011, 0.026),
            (0.55, 0.010, 0.022),
            (1.05, 0.008, 0.016),
            (1.40, 0.005, 0.009),
            (1.56, 0.001, 0.001),
        ):
            rings.append([(rx, 0.0, z), (0.0, ry, z), (-rx, 0.0, z), (0.0, -ry, z)])
        self._add_ring_loft(rings, seg_tags=["edge", "edge", "body", "edge"], cap_end=True)
        self.base_local = (0.0, 0.0, 0.16)
        self.tip_local = (0.0, 0.0, 1.56)


class VeilsongScimitarMesh(WeaponMeshBase):
    """Zaelith's 'Veilsong Twins' - long, elegantly recurved dark-elven sabres (right hand; mirror=True for the left twin)."""

    def _build(self):
        # wrapped leather grip, gold pommel ring with a violet moonstone
        self._add_tube([(0.0, 0.0, -0.14), (0.0, 0.0, 0.0), (0.0, 0.0, 0.15)], [0.017, 0.015, 0.016], segs=8, tag="hilt")
        for z in (-0.09, -0.03, 0.03, 0.09):
            self._add_hoop((0.0, 0.0, z), (0.0, 0.0, 1.0), 0.0175, 0.0032, segs=10, tsegs=4, tag="trim")
        self._add_ellipsoid((0.0, 0.0, -0.165), 0.026, 0.026, 0.020, seg_u=8, seg_v=5, tag="trim")
        self._add_ellipsoid((0.0, 0.0, -0.188), 0.013, 0.013, 0.012, seg_u=6, seg_v=4, tag="core")
        # crescent guard: swept quillons, one hooked forward (Dark Souls curved-sword silhouette)
        self._add_tube([(-0.085, 0.0, 0.105), (-0.050, 0.0, 0.158), (0.0, 0.0, 0.175), (0.050, 0.0, 0.158), (0.085, 0.0, 0.118), (0.092, 0.0, 0.200)],
                       [0.006, 0.0085, 0.010, 0.0085, 0.006, 0.0035], segs=6, tag="trim", cap_start=True, cap_end=True)
        # curved blade: belly swell then a long needle tip; glowing blood-groove inlay along the spine
        path, widths, thicks = [], [], []
        n = 14
        for i in range(n):
            t = i / float(n - 1)
            z = 0.17 + 1.00 * t
            x = 0.30 * (t ** 1.85)
            path.append((x, 0.0, z))
            widths.append(0.012 + 0.020 * math.sin(math.pi * min(1.0, t ** 0.62)) * (1.0 - t ** 3.2) + 0.002 * (1.0 - t))
            thicks.append(0.0072 * (1.0 - 0.62 * t) + 0.0004)
        widths[-1] = 0.0015
        self._add_curved_blade(path, widths, thicks)
        groove = []
        for i in range(2, n - 3):
            t = i / float(n - 1)
            p0, p1 = path[i - 1], path[i + 1]
            tx, tz = p1[0] - p0[0], p1[2] - p0[2]
            tl = max(1e-6, math.hypot(tx, tz))
            sx, sz = -tz / tl, tx / tl
            w = widths[i] * 0.42
            groove.append((path[i][0] + sx * w, thicks[i] * 0.75, path[i][2] + sz * w))
        self._add_tube(groove, [0.0036] * len(groove), segs=4, tag="core", cap_start=True, cap_end=True)
        self.base_local = (0.02, 0.0, 0.30)
        self.tip_local = (path[-1][0], 0.0, path[-1][2])


class GreywillowStaffMesh(WeaponMeshBase):
    """Marazel's 'Greywillow Ringstaff' - an ordinary-looking gnarled willow staff with loose metal hoops; the faint
    rune-rings and ember bead betray the enchantment that lets it fight like a spear and a mace."""

    def _build(self):
        pts, rads = [], []
        zs = [-0.86 + 0.19 * i for i in range(12)]            # -0.86 .. 1.23
        for z in zs:
            pts.append((0.007 * math.sin(z * 4.6), 0.005 * math.sin(z * 3.1 + 1.0), z))
            rads.append(0.0205 - 0.0022 * (z + 0.86) / 2.1 + 0.0016 * math.sin(z * 9.0))
        self._add_tube(pts, rads, segs=8, tag="body")
        # knuckled willow crown + splayed butt
        self._add_ellipsoid((0.0, 0.0, 1.27), 0.031, 0.029, 0.052, seg_u=8, seg_v=6, tag="body")
        self._add_ellipsoid((0.0, 0.0, -0.89), 0.026, 0.026, 0.030, seg_u=8, seg_v=5, tag="trim")
        # leather-wrapped grips where the two hands sit
        for z0 in (-0.64, -0.10):
            self._add_tube([(0.0, 0.0, z0 - 0.15), (0.0, 0.0, z0), (0.0, 0.0, z0 + 0.15)], [0.0225, 0.0235, 0.0225], segs=8, tag="hilt")
        # the "couple of metallic hoops": loose bronze rings, slightly tilted so they look hung rather than welded
        for z, tilt, R in ((0.52, 0.18, 0.050), (0.69, -0.22, 0.044), (1.07, 0.30, 0.056), (1.16, -0.16, 0.046)):
            self._add_hoop((0.004, 0.0, z), (math.sin(tilt), 0.0, math.cos(tilt)), R, 0.0058, segs=22, tsegs=6, tag="trim")
        # barely-there enchantment: thin glowing rune bands and an ember bead cradled in the crown
        for z in (0.84, 0.91, 0.98):
            self._add_hoop((0.0, 0.0, z), (0.0, 0.0, 1.0), 0.0205, 0.0030, segs=12, tsegs=4, tag="core")
        self._add_ellipsoid((0.0, 0.0, 1.335), 0.017, 0.017, 0.020, seg_u=6, seg_v=5, tag="core")
        self.base_local = (0.0, 0.0, 0.40)
        self.tip_local = (0.0, 0.0, 1.36)


class LongwatchSpearMesh(WeaponMeshBase):
    """Caelithe's 'Longwatch Spear' - slim elven war-spear: banded ash haft, long leaf blade with a lumen midrib, wing lugs and a pennon."""

    def _build(self):
        self._add_tube([(0.0, 0.0, -0.92), (0.0, 0.0, -0.20), (0.0, 0.0, 0.60), (0.0, 0.0, 1.25)], [0.0185, 0.0195, 0.0195, 0.0185], segs=8, tag="body")
        for z in (-0.56, 0.10, 0.52, 0.98):
            self._add_hoop((0.0, 0.0, z), (0.0, 0.0, 1.0), 0.0205, 0.0040, segs=10, tsegs=4, tag="trim")
        self._add_tube([(0.0, 0.0, -0.22), (0.0, 0.0, 0.0), (0.0, 0.0, 0.22)], [0.0215, 0.0225, 0.0215], segs=8, tag="hilt")
        self._add_ellipsoid((0.0, 0.0, -0.95), 0.021, 0.021, 0.036, seg_u=8, seg_v=5, tag="trim")
        # socket with flared collar, then the long leaf blade
        self._add_tube([(0.0, 0.0, 1.20), (0.0, 0.0, 1.30), (0.0, 0.0, 1.40), (0.0, 0.0, 1.46)], [0.021, 0.026, 0.0235, 0.017], segs=8, tag="trim")
        rings = []
        zs = [1.44 + 0.0425 * i for i in range(14)]           # 1.44 .. ~2.0
        for i, z in enumerate(zs):
            t = i / float(len(zs) - 1)
            w = 0.060 * (math.sin(math.pi * min(1.0, t ** 0.72)) ** 0.85) * (1.0 - 0.25 * t) + 0.004
            th = 0.0085 * (1.0 - 0.55 * t) + 0.0006
            if i == len(zs) - 1:
                w = 0.0012
            rings.append([(w, 0.0, z), (0.0, th, z), (-w, 0.0, z), (0.0, -th, z)])
        self._add_ring_loft(rings, seg_tags=["edge", "edge", "edge", "edge"], cap_end=True)
        self._add_tube([(0.0, 0.0105, 1.52), (0.0, 0.0105, 1.70), (0.0, 0.0075, 1.90)], [0.0042, 0.0040, 0.0030], segs=4, tag="core", cap_start=True, cap_end=True)
        # swept wing lugs
        for sg in (-1.0, 1.0):
            self._add_tube([(sg * 0.026, 0.0, 1.43), (sg * 0.060, 0.0, 1.47), (sg * 0.074, 0.0, 1.55)], [0.0075, 0.0060, 0.0030], segs=5, tag="trim")
        # pennon: a fixed gust-blown ribbon (cloth tag)
        prings = []
        for i in range(9):
            s = i / 8.0
            z = 1.30 - 0.52 * s
            x = 0.024 + 0.115 * s + 0.020 * math.sin(s * 5.4)
            y = 0.018 * math.sin(s * 4.2 + 0.6) * s
            hgt = 0.060 * (1.0 - 0.58 * s)
            prings.append([(x, y + hgt, z), (x + 0.0025, y, z), (x, y - hgt, z), (x - 0.0025, y, z)])
        self._add_ring_loft(prings, seg_tags=["cloth"] * 4, cap_end=True)
        self.base_local = (0.0, 0.0, 1.10)
        self.tip_local = (0.0, 0.0, 2.01)


def create_weapon_mesh(char_id):
    """Instantiate the bespoke sculpted 3D weapon mesh for any roster fighter."""
    if char_id == "lisette":
        return GiantTailorShearsMesh()
    if char_id == "isolde":
        return GlacialEstocMesh()
    if char_id == "akane":
        return OniWarMaulMesh()
    if char_id == "seraphine":
        return SeraphGreatswordMesh()
    if char_id == "nyx":
        return SkullScytheMesh()
    if char_id == "vesper":
        return CrimsonRapierMesh()
    if char_id == "zaelith":
        main = VeilsongScimitarMesh()
        main.offhand = VeilsongScimitarMesh(mirror=True)   # dual wield: twin blade in L_Hand
        return main
    if char_id == "marazel":
        return GreywillowStaffMesh()
    if char_id == "caelithe":
        return LongwatchSpearMesh()
    from engine.mesh import GothicSwordMesh
    return GothicSwordMesh()
