"""Saint Veronika's Belfry — Architectural 3D Gothic Bell-Tower Courtyard Arena & Heavy Rain / Uncharted 2 Atmosphere.

Inspired by Castlevania: Lament of Innocence, Dark Souls, Demon's Souls, Soulcalibur IV, Heavy Rain & Uncharted 2:
  - Circular rain-slicked basalt flagstone bell-tower platform (R = 6.2) with inlaid tarnished-brass compass & beveled Ring-Out curb
  - 8 monumental chamfered octagonal gothic cathedral piers with a wide grand Rear Sanctuary Arch framing the scarred blood moon cleanly
  - Integrated Gothic masonry lancet wall bays with recessed luminous stained-glass windows + cast colored light pools on wet stone
  - Monumental patinated verdigris-bronze Belfry Bell (arena_bronze.png) suspended high inside the rear cathedral arch vault on iron chains
  - Continuous carved Gothic stone parapet balustrade + perimeter flickering sanctuary votive candle clusters
  - 4 ornate wrought-iron & hammered-bronze Gothic Fire Braziers with molten ember beds, volumetric flames & dynamic point-light pools
  - 3D volumetric moonlight & stained-glass god-rays, slanted nocturnal Heavy Rain drizzle, wet flagstone splash ripples, low mist, embers & rose petals
"""
import math
import random

from engine.config import ARENA_RADIUS


def compute_tri_normal(v0, v1, v2):
    """Return unit outward normal for triangle (v0, v1, v2)."""
    e1x, e1y, e1z = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
    e2x, e2y, e2z = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
    nx = e1y * e2z - e1z * e2y
    ny = e1z * e2x - e1x * e2z
    nz = e1x * e2y - e1y * e2x
    nl = math.sqrt(nx * nx + ny * ny + nz * nz)
    if nl < 1e-8:
        return (0.0, 1.0, 0.0)
    inv = 1.0 / nl
    return (nx * inv, ny * inv, nz * inv)


class Arena3D:
    """Pre-built low-poly 3D gothic belfry geometry & dynamic weather/atmosphere shared by OpenGL & Software renderers."""

    def __init__(self, radius=ARENA_RADIUS):
        self.radius = radius
        self.floor_tris = []     # (v0, v1, v2, uv0, uv1, uv2, rgb)
        self.rim_tris = []       # Beveled stone curb + cliff masonry drop-off
        self.pillar_tris = []    # Octagonal gothic piers, capitals, pointed arch ribs, masonry walls, balustrade
        self.glass_tris = []     # Recessed illuminated stained-glass lancets (emissive!)
        self.bell_tris = []      # Patinated antique verdigris-bronze Belfry Bell, iron chains & ornate brazier bowls!
        self.spire_tris = []     # Pier pinnacles & distant ruined cathedral spires
        self.ember_tris = []     # Glowing molten brazier ember cores (unlit warm emissive!)
        self.rune_rings = []     # Antique-brass & crimson compass rings for crisp SW floor detail
        self.braziers = []       # (x, y_bowl_top, z) world positions for live volumetric flame VFX & point lights
        self.candles = []        # (x, y, z, phase) perimeter cathedral votive candle clusters
        self.god_rays = []       # (p_tl, p_tr, p_br, p_bl, rgba, phase) 3D volumetric light shafts
        self.glass_pools = []    # (cx, cz, rad, rgba) stained-glass colored projections on wet floor
        self.embers = []         # Rising warm brazier sparks
        self.petals = []         # Tumbling dark-crimson gothic rose petals
        self.rain_drops = []     # Heavy Rain slanted nocturnal rain streaks [x, y, z, speed, length]
        self.rain_splashes = []  # Expanding wet-stone raindrop splash rings [x, z, age, max_age, max_r]
        self.mist_wisps = []     # Low-lying drifting nocturnal cathedral mist [x, y, z, vx, vz, size, phase]

        self._build_floor()
        self._build_belfry()
        self._build_braziers()
        self._build_god_rays_and_pools()
        self._init_particles()

    def _add_prism_at(self, target_list, cx, cz, y0, y1, r0, r1, rgb_base, sides=6,
                      uv_u=(0.02, 0.46), uv_v=(0.02, 0.48), phase=None):
        u0, u1 = uv_u
        v0, v1 = uv_v
        ph = (math.pi / sides) if phase is None else phase
        for k in range(sides):
            a0 = (k / float(sides)) * math.pi * 2.0 + ph
            a1 = ((k + 1) / float(sides)) * math.pi * 2.0 + ph
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            am = 0.5 * (a0 + a1)
            shade = 0.78 + 0.28 * max(-0.5, math.cos(am - 0.7))
            col = (
                min(255, max(8, int(rgb_base[0] * shade))),
                min(255, max(8, int(rgb_base[1] * shade))),
                min(255, max(10, int(rgb_base[2] * shade))),
            )
            p0 = (cx + c0 * r0, y0, cz + s0 * r0)
            p1 = (cx + c1 * r0, y0, cz + s1 * r0)
            p2 = (cx + c1 * r1, y1, cz + s1 * r1)
            p3 = (cx + c0 * r1, y1, cz + s0 * r1)
            # Outward CCW winding when viewed from outside cylinder!
            target_list.append((p0, p2, p1, (u0, v1), (u1, v0), (u1, v1), col))
            target_list.append((p0, p3, p2, (u0, v1), (u0, v0), (u1, v0), col))

    def _add_spire(self, cx, base_y, cz, rad, height, rgb, sides=4):
        top = (cx, base_y + height, cz)
        for k in range(sides):
            a0 = (k / float(sides)) * math.pi * 2.0 + math.pi * 0.25
            a1 = ((k + 1) / float(sides)) * math.pi * 2.0 + math.pi * 0.25
            p0 = (cx + math.cos(a0) * rad, base_y, cz + math.sin(a0) * rad)
            p1 = (cx + math.cos(a1) * rad, base_y, cz + math.sin(a1) * rad)
            sh = 0.84 if k % 2 == 0 else 1.08
            col = (min(255, int(rgb[0] * sh)), min(255, int(rgb[1] * sh)), min(255, int(rgb[2] * sh)))
            self.spire_tris.append((p0, top, p1, (0.04, 0.45), (0.24, 0.04), (0.44, 0.45), col))

    def _add_quad(self, target_list, a, b, c, d, uv0, uv1, uv2, uv3, rgb):
        target_list.append((a, b, c, uv0, uv1, uv2, rgb))
        target_list.append((a, c, d, uv0, uv2, uv3, rgb))

    def _add_box_beam(self, target_list, p0, p1, half_w, half_h, rgb, uv_u=(0.04, 0.44), uv_v=(0.04, 0.42)):
        """Build a 3D volumetric stone or wrought-iron arch rib/beam with true outward normals."""
        dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        hl = max(1e-4, math.hypot(dx, dz))
        nx, nz = -dz / hl * half_w, dx / hl * half_w
        a0 = (p0[0] - nx, p0[1] - half_h, p0[2] - nz)
        a1 = (p0[0] + nx, p0[1] - half_h, p0[2] + nz)
        a2 = (p0[0] + nx, p0[1] + half_h, p0[2] + nz)
        a3 = (p0[0] - nx, p0[1] + half_h, p0[2] - nz)
        b0 = (p1[0] - nx, p1[1] - half_h, p1[2] - nz)
        b1 = (p1[0] + nx, p1[1] - half_h, p1[2] + nz)
        b2 = (p1[0] + nx, p1[1] + half_h, p1[2] + nz)
        b3 = (p1[0] - nx, p1[1] + half_h, p1[2] - nz)
        u0, u1 = uv_u
        v0, v1 = uv_v
        c_dark = (max(8, int(rgb[0] * 0.72)), max(8, int(rgb[1] * 0.72)), max(10, int(rgb[2] * 0.72)))
        c_top = (min(255, int(rgb[0] * 1.12)), min(255, int(rgb[1] * 1.12)), min(255, int(rgb[2] * 1.12)))
        self._add_quad(target_list, a1, b1, b2, a2, (u0, v1), (u1, v1), (u1, v0), (u0, v0), rgb)
        self._add_quad(target_list, b0, a0, a3, b3, (u0, v1), (u1, v1), (u1, v0), (u0, v0), rgb)
        self._add_quad(target_list, a0, b0, b1, a1, (u0, v1), (u1, v1), (u1, v0), (u0, v0), c_dark)
        self._add_quad(target_list, a3, a2, b2, b3, (u0, v1), (u1, v1), (u1, v0), (u0, v0), c_top)

    def _build_floor(self):
        segs = 40
        R = self.radius
        r1 = R * 0.36
        r2 = R * 0.72
        for i in range(segs):
            a0 = (i / float(segs)) * math.pi * 2.0
            a1 = ((i + 1) / float(segs)) * math.pi * 2.0
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)

            # All floor triangles strictly CCW when viewed from +Y above -> normal = (0, +1, 0)!
            pc = (0.0, 0.0, 0.0)
            p10 = (c0 * r1, 0.0, s0 * r1)
            p11 = (c1 * r1, 0.0, s1 * r1)
            uvc = (0.5, 0.5)
            uv10 = (0.5 + c0 * 0.18, 0.5 + s0 * 0.18)
            uv11 = (0.5 + c1 * 0.18, 0.5 + s1 * 0.18)
            sh0 = 48 if (i % 2 == 0) else 43
            self.floor_tris.append((pc, p11, p10, uvc, uv11, uv10, (sh0, sh0 - 2, sh0 + 10)))

            p20 = (c0 * r2, 0.0, s0 * r2)
            p21 = (c1 * r2, 0.0, s1 * r2)
            uv20 = (0.5 + c0 * 0.36, 0.5 + s0 * 0.36)
            uv21 = (0.5 + c1 * 0.36, 0.5 + s1 * 0.36)
            sh1 = 38 if (i % 2 == 0) else 33
            self.floor_tris.append((p10, p11, p21, uv10, uv11, uv21, (sh1, sh1 - 1, sh1 + 9)))
            self.floor_tris.append((p10, p21, p20, uv10, uv21, uv20, (sh1, sh1 - 1, sh1 + 9)))

            p30 = (c0 * R, 0.0, s0 * R)
            p31 = (c1 * R, 0.0, s1 * R)
            uv30 = (0.5 + c0 * 0.50, 0.5 + s0 * 0.50)
            uv31 = (0.5 + c1 * 0.50, 0.5 + s1 * 0.50)
            sh2 = 32 if (i % 2 == 0) else 27
            self.floor_tris.append((p20, p21, p31, uv20, uv21, uv31, (sh2, sh2 - 2, sh2 + 8)))
            self.floor_tris.append((p20, p31, p30, uv20, uv31, uv30, (sh2, sh2 - 2, sh2 + 8)))

            # Sculpted stepped gothic stone Ring-Out curb molding + deep belfry masonry cliff drop-off!
            p_lip0 = (c0 * (R + 0.09), 0.055, s0 * (R + 0.09))
            p_lip1 = (c1 * (R + 0.09), 0.055, s1 * (R + 0.09))
            po0 = (c0 * (R + 0.26), -0.05, s0 * (R + 0.26))
            po1 = (c1 * (R + 0.26), -0.05, s1 * (R + 0.26))
            pb0 = (c0 * (R + 0.38), -3.8, s0 * (R + 0.38))
            pb1 = (c1 * (R + 0.38), -3.8, s1 * (R + 0.38))
            self.rim_tris.append((p30, p31, p_lip1, (0.04, 0.56), (0.44, 0.56), (0.44, 0.64), (78, 62, 68)))
            self.rim_tris.append((p30, p_lip1, p_lip0, (0.04, 0.56), (0.44, 0.64), (0.04, 0.64), (72, 58, 64)))
            self.rim_tris.append((p_lip0, p_lip1, po1, (0.04, 0.64), (0.44, 0.64), (0.44, 0.74), (52, 46, 62)))
            self.rim_tris.append((p_lip0, po1, po0, (0.04, 0.64), (0.44, 0.74), (0.04, 0.74), (48, 42, 58)))
            self.rim_tris.append((po0, po1, pb1, (0.02, 0.02), (0.46, 0.02), (0.46, 0.48), (26, 22, 34)))
            self.rim_tris.append((po0, pb1, pb0, (0.02, 0.02), (0.46, 0.48), (0.02, 0.48), (22, 19, 30)))

        # Tarnished antique brass & muted liturgical crimson inlaid floor rings for SW mode!
        for rr, col, npts in (
            (R * 0.965, (192, 54, 66), 40),
            (R * 0.925, (142, 116, 82), 40),
            (R * 0.72,  (86, 78, 102), 32),
            (R * 0.36,  (164, 130, 82), 28),
            (R * 0.21,  (156, 46, 58), 20),
        ):
            pts = [
                (math.cos(k * math.pi * 2.0 / npts) * rr, 0.016, math.sin(k * math.pi * 2.0 / npts) * rr)
                for k in range(npts)
            ]
            self.rune_rings.append((pts, col))

    def _build_cathedral_bell(self, cx, cz, y_top):
        """Sculpt Saint Veronika's monumental patinated antique bronze cathedral bell (arena_bronze.png!)."""
        bell_col = (158, 126, 84)
        rim_col = (192, 154, 98)
        iron_col = (72, 66, 74)

        # Heavy iron-bound timber headstock & belfry crossbar spanning across upper rear sanctuary vault
        self._add_box_beam(
            self.bell_tris,
            (cx - 2.9, y_top + 0.34, cz),
            (cx + 2.9, y_top + 0.34, cz),
            0.22, 0.22, iron_col, uv_u=(0.05, 0.95), uv_v=(0.04, 0.20)
        )
        # Carved cathedral bell yoke cradle directly atop crown
        self._add_box_beam(
            self.bell_tris,
            (cx - 0.85, y_top + 0.04, cz),
            (cx + 0.85, y_top + 0.04, cz),
            0.26, 0.18, (112, 88, 64), uv_u=(0.10, 0.90), uv_v=(0.08, 0.24)
        )
        # Twin wrought-iron hanging chains + central mounting rod
        for sx in (-0.42, 0.42):
            self._add_prism_at(self.bell_tris, cx + sx, cz, y_top - 0.16, y_top + 0.44, 0.065, 0.065, iron_col, sides=6, uv_u=(0.0, 1.0), uv_v=(0.02, 0.24))

        # Sculpted Historic Gothic Bronze Bell Profile (14-sided flared parabolic silhouette with antique relief!)
        bell_rings = [
            (y_top - 0.06, y_top - 0.30, 0.28, 0.42, bell_col, (0.04, 0.18)),  # Crown & shoulder
            (y_top - 0.30, y_top - 0.82, 0.42, 0.56, bell_col, (0.18, 0.44)),  # Inscription frieze waist
            (y_top - 0.82, y_top - 1.38, 0.56, 0.78, bell_col, (0.44, 0.72)),  # Sculpted gothic arches skirt
            (y_top - 1.38, y_top - 1.72, 0.78, 1.06, rim_col,  (0.72, 0.92)),  # Flared bronze sound bow!
            (y_top - 1.72, y_top - 1.86, 1.06, 1.12, rim_col,  (0.92, 0.99)),  # Thick beveled outer lip
        ]
        for y1, y0, r1, r0, col, uv_v in bell_rings:
            self._add_prism_at(self.bell_tris, cx, cz, y0, y1, r0, r1, col, sides=14, uv_u=(0.0, 1.0), uv_v=uv_v)

        # Heavy hammered-bronze clapper pendulum hanging cleanly below the bell lip
        self._add_prism_at(self.bell_tris, cx, cz, y_top - 2.08, y_top - 1.72, 0.15, 0.08, (118, 92, 62), sides=8, uv_u=(0.0, 1.0), uv_v=(0.75, 0.96))

    def _build_belfry(self):
        # Architectural 8-pier octagonal cathedral belfry with a GRAND WIDE REAR SANCTUARY BAY (-125° .. -55°)
        # so the blood-rimmed moon, volumetric moonlight beams & bronze bell frame the duel majestically!
        dist = self.radius + 5.6
        pier_degs = [-125.0, -55.0, -14.0, 32.0, 74.0, 106.0, 148.0, -166.0]
        angles = [math.radians(d) for d in pier_degs]
        n_pillars = len(angles)
        rng_c = random.Random(777)

        for i in range(n_pillars):
            ang = angles[i]
            px, pz = math.cos(ang) * dist, math.sin(ang) * dist
            # Inward vector toward arena center for votive candle clusters at pier plinths
            in_x, in_z = -math.cos(ang), -math.sin(ang)

            # Monumental tiered Gothic clustered pier (plinth + molded base + fluted octagonal shaft + mid-ring + capital + finial)
            self._add_prism_at(self.pillar_tris, px, pz, -3.4, -0.55, 0.94, 0.82, (28, 25, 42), sides=8, uv_v=(0.54, 0.98))
            self._add_prism_at(self.pillar_tris, px, pz, -0.55, 0.44, 0.80, 0.56, (42, 38, 56), sides=8, uv_v=(0.54, 0.88))
            self._add_prism_at(self.pillar_tris, px, pz, 0.44, 7.65, 0.47, 0.43, (48, 44, 62), sides=8, uv_v=(0.02, 0.48))
            self._add_prism_at(self.pillar_tris, px, pz, 3.85, 4.20, 0.55, 0.55, (58, 52, 74), sides=8, uv_v=(0.54, 0.72))
            self._add_prism_at(self.pillar_tris, px, pz, 7.65, 8.30, 0.43, 0.74, (56, 50, 72), sides=8, uv_v=(0.54, 0.78))
            self._add_prism_at(self.pillar_tris, px, pz, 8.30, 8.64, 0.74, 0.54, (48, 42, 64), sides=8, uv_v=(0.54, 0.68))
            self._add_spire(px, 8.64, pz, 0.48, 4.2, (32, 28, 46), sides=4)

            # Intimate Sanctuary Votive Candle Clusters nestled on visible rear/flank pier plinth ledges!
            if i in (0, 1, 2, 7):
                for ci, lat in enumerate((-0.26, 0.0, 0.24)):
                    tx_l, tz_l = -in_z * lat, in_x * lat
                    cx_c = px + in_x * 0.72 + tx_l
                    cz_c = pz + in_z * 0.72 + tz_l
                    ch_c = 0.54 + (ci % 2) * 0.14
                    self.candles.append((cx_c, ch_c, cz_c, rng_c.uniform(0.0, 6.28)))

            next_ang = angles[(i + 1) % n_pillars]
            nx, nz = math.cos(next_ang) * dist, math.sin(next_ang) * dist
            dx, dz = nx - px, nz - pz
            mx, mz = (px + nx) * 0.5, (pz + nz) * 0.5
            inv_l = 1.0 / max(1e-4, math.hypot(mx, mz))
            inx, inz = -mx * inv_l, -mz * inv_l

            is_moon_bay = (i == 0)
            is_glass_bay = (i in (1, 7, 2, 6))

            # 1. Volumetric 3D Pointed Gothic Cathedral Arch Ribs spanning EVERY bay!
            apex_y = 9.48 if is_moon_bay else 8.48
            spring_y = 6.22 if is_moon_bay else 5.58
            for side_dir in (0, 1):
                pts_curve = []
                n_seg = 6
                for s in range(n_seg + 1):
                    u = s / float(n_seg)
                    t = 0.03 + 0.47 * u if side_dir == 0 else 0.97 - 0.47 * u
                    y = spring_y + (apex_y - spring_y) * (math.sin(u * math.pi * 0.5) ** 0.78)
                    pts_curve.append((px + dx * t, y, pz + dz * t))
                for s in range(n_seg):
                    self._add_box_beam(
                        self.pillar_tris, pts_curve[s], pts_curve[s + 1],
                        0.26 if is_moon_bay else 0.22,
                        0.24 if is_moon_bay else 0.20,
                        (52, 46, 68), uv_v=(0.54, 0.78)
                    )

            if is_moon_bay:
                self._build_cathedral_bell(mx, mz, 9.20)

            # 2. Integrated Gothic Wall Bay + Recessed Luminous Stained-Glass Lancet Window
            if is_glass_bay:
                w_a = (px + dx * 0.04, -1.8, pz + dz * 0.04)
                w_b = (px + dx * 0.96, -1.8, pz + dz * 0.96)
                w_c = (px + dx * 0.96, 1.38, pz + dz * 0.96)
                w_d = (px + dx * 0.04, 1.38, pz + dz * 0.04)
                self._add_quad(
                    self.pillar_tris, w_a, w_b, w_c, w_d,
                    (0.02, 0.98), (0.46, 0.98), (0.46, 0.52), (0.02, 0.52),
                    (36, 32, 48)
                )
                self._add_box_beam(
                    self.pillar_tris,
                    (px + dx * 0.04 + inx * 0.14, 1.38, pz + dz * 0.04 + inz * 0.14),
                    (px + dx * 0.96 + inx * 0.14, 1.38, pz + dz * 0.96 + inz * 0.14),
                    0.20, 0.14, (54, 48, 70), uv_v=(0.54, 0.72)
                )

                win_t0, win_t1 = 0.20, 0.80
                for j0, j1 in ((0.04, win_t0), (win_t1, 0.96)):
                    ja = (px + dx * j0, 1.38, pz + dz * j0)
                    jb = (px + dx * j1, 1.38, pz + dz * j1)
                    jc = (px + dx * j1, 6.20, pz + dz * j1)
                    jd = (px + dx * j0, 6.20, pz + dz * j0)
                    self._add_quad(
                        self.pillar_tris, ja, jb, jc, jd,
                        (0.02, 0.48), (0.24, 0.48), (0.24, 0.02), (0.02, 0.02),
                        (40, 36, 52)
                    )
                sp_l = (px + dx * 0.04, 6.18, pz + dz * 0.04)
                sp_r = (px + dx * 0.96, 6.18, pz + dz * 0.96)
                sp_wl = (px + dx * win_t0, 5.45, pz + dz * win_t0)
                sp_wr = (px + dx * win_t1, 5.45, pz + dz * win_t1)
                sp_top = (mx, 7.35, mz)
                self.pillar_tris.append((sp_l, sp_wl, sp_top, (0.02, 0.48), (0.22, 0.48), (0.44, 0.04), (38, 34, 50)))
                self.pillar_tris.append((sp_wr, sp_r, sp_top, (0.26, 0.48), (0.46, 0.48), (0.04, 0.04), (38, 34, 50)))

                rx_off, rz_off = -inx * 0.16, -inz * 0.16
                gl_l0 = (px + dx * win_t0 + rx_off, 1.42, pz + dz * win_t0 + rz_off)
                gl_r0 = (px + dx * win_t1 + rx_off, 1.42, pz + dz * win_t1 + rz_off)
                gl_l1 = (px + dx * win_t0 + rx_off, 5.48, pz + dz * win_t0 + rz_off)
                gl_r1 = (px + dx * win_t1 + rx_off, 5.48, pz + dz * win_t1 + rz_off)
                gl_lm = (px + dx * (win_t0 + 0.14) + rx_off, 6.62, pz + dz * (win_t0 + 0.14) + rz_off)
                gl_rm = (px + dx * (win_t1 - 0.14) + rx_off, 6.62, pz + dz * (win_t1 - 0.14) + rz_off)
                gl_apex = (mx + rx_off, 7.28, mz + rz_off)
                self._add_quad(
                    self.glass_tris, gl_l0, gl_r0, gl_r1, gl_l1,
                    (0.51, 0.98), (0.99, 0.98), (0.99, 0.34), (0.51, 0.34),
                    (182, 46, 72)
                )
                self._add_quad(
                    self.glass_tris, gl_l1, gl_r1, gl_rm, gl_lm,
                    (0.51, 0.34), (0.99, 0.34), (0.87, 0.12), (0.63, 0.12),
                    (216, 62, 88)
                )
                self.glass_tris.append((gl_lm, gl_rm, gl_apex, (0.63, 0.12), (0.87, 0.12), (0.75, 0.02), (232, 78, 98)))

                self._add_box_beam(self.pillar_tris, gl_l1, gl_lm, 0.14, 0.14, (58, 52, 74), uv_v=(0.54, 0.72))
                self._add_box_beam(self.pillar_tris, gl_lm, gl_apex, 0.14, 0.14, (58, 52, 74), uv_v=(0.54, 0.72))
                self._add_box_beam(self.pillar_tris, gl_r1, gl_rm, 0.14, 0.14, (58, 52, 74), uv_v=(0.54, 0.72))
                self._add_box_beam(self.pillar_tris, gl_rm, gl_apex, 0.14, 0.14, (58, 52, 74), uv_v=(0.54, 0.72))

            else:
                # 3. Open Sanctuary Bay & Front Bays: Continuous Carved Gothic Stone Parapet Balustrade
                p_a = (px + dx * 0.03, -1.6, pz + dz * 0.03)
                p_b = (px + dx * 0.97, -1.6, pz + dz * 0.97)
                p_c = (px + dx * 0.97, 0.56, pz + dz * 0.97)
                p_d = (px + dx * 0.03, 0.56, pz + dz * 0.03)
                self._add_quad(
                    self.pillar_tris, p_a, p_b, p_c, p_d,
                    (0.02, 0.98), (0.46, 0.98), (0.46, 0.54), (0.02, 0.54),
                    (34, 30, 46)
                )
                self._add_box_beam(
                    self.pillar_tris,
                    (px + dx * 0.03, 0.56, pz + dz * 0.03),
                    (px + dx * 0.97, 0.56, pz + dz * 0.97),
                    0.18, 0.10, (48, 42, 62), uv_v=(0.54, 0.70)
                )
                self._add_box_beam(
                    self.pillar_tris,
                    (px + dx * 0.03, 1.24, pz + dz * 0.03),
                    (px + dx * 0.97, 1.24, pz + dz * 0.97),
                    0.20, 0.11, (56, 50, 72), uv_v=(0.54, 0.70)
                )
                n_bal = 8 if is_moon_bay else 5
                for b_idx in range(1, n_bal):
                    mk = 0.06 + 0.88 * (b_idx / float(n_bal))
                    bx, bz = px + dx * mk, pz + dz * mk
                    self._add_prism_at(self.pillar_tris, bx, bz, 0.62, 1.18, 0.11, 0.085, (46, 40, 60), sides=6, uv_v=(0.54, 0.80))

        # 4. Distant Ruined Cathedral Spires flanking the misty abyss (never blocking center moon!)
        for deg, r_dist, base_y, rad, h in (
            (-146.0, 22.0, -4.0, 1.35, 13.5),
            (-132.0, 26.5, -5.0, 1.10, 11.0),
            (-48.0,  26.5, -5.0, 1.15, 11.5),
            (-34.0,  22.0, -4.0, 1.40, 14.0),
        ):
            a = math.radians(deg)
            sx, sz = math.cos(a) * r_dist, math.sin(a) * r_dist
            self._add_prism_at(self.spire_tris, sx, sz, base_y, base_y + h * 0.58, rad, rad * 0.72, (20, 16, 30), sides=4)
            self._add_spire(sx, base_y + h * 0.58, sz, rad * 0.76, h * 0.46, (16, 13, 26), sides=4)

    def _build_braziers(self):
        """Place 4 ornate sculpted gothic stone & patinated bronze fire braziers with molten ember domes."""
        b_rad = self.radius + 1.05
        for deg in (-136.0, -44.0, 44.0, 136.0):
            a = math.radians(deg)
            bx = math.cos(a) * b_rad
            bz = math.sin(a) * b_rad
            # Tiered carved octagonal stone pedestal
            self._add_prism_at(self.pillar_tris, bx, bz, -2.0, 0.02, 0.56, 0.45, (32, 28, 44), sides=8, uv_v=(0.54, 0.96))
            self._add_prism_at(self.pillar_tris, bx, bz, 0.02, 0.40, 0.45, 0.28, (44, 40, 56), sides=8, uv_v=(0.54, 0.80))
            # Patinated wrought-iron & hammered bronze stem + wide flared ornate cauldron bowl (arena_bronze.png!)
            self._add_prism_at(self.bell_tris, bx, bz, 0.40, 0.92, 0.16, 0.12, (88, 74, 58), sides=8, uv_u=(0.0, 1.0), uv_v=(0.06, 0.34))
            self._add_prism_at(self.bell_tris, bx, bz, 0.92, 1.24, 0.15, 0.49, (124, 96, 68), sides=10, uv_u=(0.0, 1.0), uv_v=(0.38, 0.74))
            self._add_prism_at(self.bell_tris, bx, bz, 1.24, 1.35, 0.49, 0.56, (156, 122, 82), sides=10, uv_u=(0.0, 1.0), uv_v=(0.76, 0.96))

            # Glowing molten orange-crimson ember dome nestled inside the cauldron rim (unlit emissive!)
            n_em = 10
            top_em = (bx, 1.44, bz)
            for k in range(n_em):
                a0 = (k / float(n_em)) * math.pi * 2.0
                a1 = ((k + 1) / float(n_em)) * math.pi * 2.0
                p0 = (bx + math.cos(a0) * 0.43, 1.27, bz + math.sin(a0) * 0.43)
                p1 = (bx + math.cos(a1) * 0.43, 1.27, bz + math.sin(a1) * 0.43)
                self.ember_tris.append((p0, top_em, p1, (0.0, 0.0), (0.0, 0.0), (0.0, 0.0), (255, 148, 42)))

            self.braziers.append((bx, 1.32, bz))

    def _build_god_rays_and_pools(self):
        """Construct Uncharted 2 / Castlevania 3D volumetric moonlight god-rays & crimson stained-glass light pools."""
        # 1. Grand Silver-Blue Moonlight Shafts cascading diagonally through the Rear Sanctuary Arch
        self.god_rays = [
            # (p_tl, p_tr, p_br, p_bl, (r, g, b, a), phase)
            ((-3.6, 8.8, -10.8), (-0.8, 8.8, -10.8), (1.8, 0.05, -2.0), (-2.6, 0.05, -2.0), (0.62, 0.70, 0.96, 0.14), 0.0),
            (( 0.4, 9.0, -10.8), ( 3.2, 9.0, -10.8), (5.2, 0.05, -1.5), ( 1.0, 0.05, -1.5), (0.66, 0.72, 0.98, 0.12), 1.6),
            ((-1.5, 9.2, -10.6), ( 1.4, 9.2, -10.6), (3.4, 0.05,  0.6), (-0.8, 0.05,  0.6), (0.70, 0.76, 1.00, 0.11), 3.1),
            # 2. Ruby-Crimson Cathedral Stained-Glass Sun/Moon Beams slanting from flanking lancet bays!
            ((-8.2, 6.2, -5.8), (-6.8, 6.2, -3.2), (-2.8, 0.05, -1.8), (-5.0, 0.05, -4.6), (0.86, 0.20, 0.34, 0.13), 0.8),
            (( 6.8, 6.2, -3.2), ( 8.2, 6.2, -5.8), ( 5.0, 0.05, -4.6), ( 2.8, 0.05, -1.8), (0.86, 0.20, 0.34, 0.13), 2.4),
        ]

        # Soft colored stained-glass reflections cast onto rain-slicked flagstones near flanking bays
        self.glass_pools = [
            (-4.2, -2.6, 2.85, (0.78, 0.14, 0.28, 0.19)),
            ( 4.2, -2.6, 2.85, (0.78, 0.14, 0.28, 0.19)),
            ( 0.0, -3.4, 3.60, (0.48, 0.58, 0.88, 0.17)),  # Cool silver moon sheen pool at rear center
        ]

    def _init_particles(self):
        rng = random.Random(2026)
        # 36 drifting warm brazier sparks
        for i in range(36):
            bx, by, bz = self.braziers[i % len(self.braziers)]
            if i < 24:
                ex = bx + rng.uniform(-0.32, 0.32)
                ez = bz + rng.uniform(-0.32, 0.32)
                ey = by + rng.uniform(0.0, 4.8)
            else:
                a = rng.uniform(0.0, math.pi * 2.0)
                rr = rng.uniform(1.6, self.radius + 3.5)
                ex, ey, ez = math.cos(a) * rr, rng.uniform(0.3, 5.6), math.sin(a) * rr
            self.embers.append([
                ex, ey, ez,
                rng.uniform(-0.22, 0.22),
                rng.uniform(0.45, 1.25),
                rng.uniform(-0.22, 0.22),
                rng.uniform(0.0, 6.28),
                rng.uniform(0.70, 1.45),
                i % len(self.braziers) if i < 24 else -1,
            ])

        # 22 tumbling dark-crimson gothic rose petals drifting across the moonlit belfry
        for _ in range(22):
            a = rng.uniform(0.0, math.pi * 2.0)
            rr = rng.uniform(0.5, self.radius + 2.4)
            self.petals.append([
                math.cos(a) * rr,
                rng.uniform(0.5, 5.8),
                math.sin(a) * rr,
                rng.uniform(0.38, 0.90),
                rng.uniform(-0.48, -0.22),
                rng.uniform(-0.25, 0.25),
                rng.uniform(0.0, 6.28),
                rng.uniform(0.055, 0.095),
            ])

        # 72 Heavy Rain fine slanted nocturnal rain streaks across the open belfry courtyard
        for _ in range(72):
            self.rain_drops.append([
                rng.uniform(-9.5, 9.5),
                rng.uniform(0.2, 8.8),
                rng.uniform(-9.5, 6.5),
                rng.uniform(11.5, 15.8),   # Fall speed (m/s)
                rng.uniform(0.32, 0.58),   # Streak length
            ])

        # 14 wet-stone concentric raindrop splash ripples across the basalt flagstones
        for _ in range(14):
            a = rng.uniform(0.0, math.pi * 2.0)
            rr = math.sqrt(rng.random()) * (self.radius - 0.35)
            max_age = rng.uniform(0.45, 0.85)
            self.rain_splashes.append([
                math.cos(a) * rr,
                math.sin(a) * rr,
                rng.uniform(0.0, max_age),
                max_age,
                rng.uniform(0.16, 0.32),
            ])

        # 10 slow-drifting low nocturnal cathedral mist clouds hugging the outer perimeter
        for k in range(10):
            a = (k / 10.0) * math.pi * 2.0 + rng.uniform(-0.2, 0.2)
            rr = self.radius + rng.uniform(0.4, 3.6)
            self.mist_wisps.append([
                math.cos(a) * rr,
                rng.uniform(0.45, 1.45),
                math.sin(a) * rr,
                rng.uniform(0.18, 0.42),
                rng.uniform(-0.12, 0.14),
                rng.uniform(1.9, 3.1),
                rng.uniform(0.0, 6.28),
            ])

    def update(self, dt):
        for e in self.embers:
            e[6] += dt * 3.1
            e[0] += (e[3] + math.sin(e[6]) * 0.24) * dt
            e[1] += e[4] * dt
            e[2] += (e[5] + math.cos(e[6] * 0.8) * 0.24) * dt
            if e[1] > 6.2:
                e[1] = 1.32 if e[8] >= 0 else 0.25
                if e[8] >= 0:
                    bx, _, bz = self.braziers[e[8]]
                    e[0] = bx + math.sin(e[6] * 2.3) * 0.24
                    e[2] = bz + math.cos(e[6] * 1.9) * 0.24

        for p in self.petals:
            p[6] += dt * 2.4
            p[0] += (p[3] + math.sin(p[6] * 1.4) * 0.45) * dt
            p[1] += p[4] * dt
            p[2] += (p[5] + math.cos(p[6] * 1.1) * 0.32) * dt
            if p[1] < 0.08 or math.hypot(p[0], p[2]) > self.radius + 4.8:
                p[0] = -self.radius * 0.95 + math.sin(p[6] * 3.7) * 2.8
                p[1] = 4.6 + (abs(math.cos(p[6])) * 1.8)
                p[2] = math.cos(p[6] * 2.9) * 4.2

        # Heavy Rain slanted wind-swept rain streaks
        wind_x = 1.45
        for rd in self.rain_drops:
            rd[0] += wind_x * dt
            rd[1] -= rd[3] * dt
            if rd[1] < 0.04:
                rd[1] += 8.6
                rd[0] = ((rd[0] + 9.5) % 19.0) - 9.5

        for sp in self.rain_splashes:
            sp[2] += dt
            if sp[2] >= sp[3]:
                sp[2] -= sp[3]
                # Deterministic pseudo-random relocation on wet deck (zero allocs!)
                ang = (sp[0] * 17.3 + sp[1] * 29.1 + sp[3] * 41.7) % (math.pi * 2.0)
                rr = (0.25 + 0.72 * abs(math.sin(sp[0] * 9.7 + sp[1] * 13.1))) * (self.radius - 0.35)
                sp[0] = math.cos(ang) * rr
                sp[1] = math.sin(ang) * rr

        for ms in self.mist_wisps:
            ms[6] += dt * 0.65
            ms[0] += ms[3] * dt
            ms[2] += ms[4] * dt
            if ms[0] > self.radius + 5.0:
                ms[0] = -(self.radius + 4.5)
            elif ms[0] < -(self.radius + 5.0):
                ms[0] = self.radius + 4.5
