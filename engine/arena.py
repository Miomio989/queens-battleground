"""Saint Veronika's Belfry — Stylized 3D Gothic Bell-Tower Courtyard Arena & Atmospheric Particles.

Inspired by Castlevania: Lament of Innocence, Dark Souls, Demon's Souls, Soulcalibur III, and BlazBlue:
  - Circular weathered basalt flagstone bell-tower platform (R = 6.2) with inlaid tarnished-brass compass & beveled curb
  - 8 chamfered octagonal gothic cathedral piers with curved multi-segment pointed lancet arches
  - Illuminated gothic stained-glass lancets & wrought-iron parapet balustrade framing the scarred moon cleanly
  - 4 wrought-iron Gothic Fire Braziers with live flickering warm-amber flames around the outer perimeter
  - Floating warm fire-embers AND tumbling dark-crimson gothic rose petals!
"""
import math
import random

from engine.config import ARENA_RADIUS


class Arena3D:
    """Pre-built low-poly 3D gothic belfry geometry shared cleanly by OpenGL & Software renderers."""

    def __init__(self, radius=ARENA_RADIUS):
        self.radius = radius
        self.floor_tris = []    # (v0, v1, v2, uv0, uv1, uv2, rgb)
        self.rim_tris = []      # Beveled stone curb + cliff masonry drop-off
        self.pillar_tris = []   # Octagonal gothic piers, capitals, pointed arch ribs, balustrade, brazier bowls
        self.glass_tris = []    # Illuminated stained-glass lancets
        self.spire_tris = []    # Pillar pinnacles & distant belfry spires
        self.rune_rings = []    # Refined antique-brass & crimson compass rings for crisp SW floor detail
        self.braziers = []      # (x, y_bowl_top, z) world positions for live flickering flame VFX!
        self.embers = []        # Rising warm brazier sparks
        self.petals = []        # Tumbling dark-crimson gothic rose petals!

        self._build_floor()
        self._build_belfry()
        self._build_braziers()
        self._init_particles()

    def _build_floor(self):
        segs = 32
        R = self.radius
        r1 = R * 0.38
        r2 = R * 0.74
        for i in range(segs):
            a0 = (i / segs) * math.pi * 2.0
            a1 = ((i + 1) / segs) * math.pi * 2.0
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)

            # Ring 0: inner inlaid compass medallion stone
            pc = (0.0, 0.0, 0.0)
            p10 = (c0 * r1, 0.0, s0 * r1)
            p11 = (c1 * r1, 0.0, s1 * r1)
            uvc = (0.5, 0.5)
            uv10 = (0.5 + c0 * 0.19, 0.5 + s0 * 0.19)
            uv11 = (0.5 + c1 * 0.19, 0.5 + s1 * 0.19)
            sh0 = 46 if (i % 2 == 0) else 41
            self.floor_tris.append((pc, p11, p10, uvc, uv11, uv10, (sh0, sh0 - 2, sh0 + 10)))

            # Ring 1: weathered radial basalt flagstones
            p20 = (c0 * r2, 0.0, s0 * r2)
            p21 = (c1 * r2, 0.0, s1 * r2)
            uv20 = (0.5 + c0 * 0.37, 0.5 + s0 * 0.37)
            uv21 = (0.5 + c1 * 0.37, 0.5 + s1 * 0.37)
            sh1 = 36 if (i % 2 == 0) else 31
            self.floor_tris.append((p10, p11, p21, uv10, uv11, uv21, (sh1, sh1 - 1, sh1 + 9)))
            self.floor_tris.append((p10, p21, p20, uv10, uv21, uv20, (sh1, sh1 - 1, sh1 + 9)))

            # Ring 2: outer weathered perimeter stone walk
            p30 = (c0 * R, 0.0, s0 * R)
            p31 = (c1 * R, 0.0, s1 * R)
            uv30 = (0.5 + c0 * 0.50, 0.5 + s0 * 0.50)
            uv31 = (0.5 + c1 * 0.50, 0.5 + s1 * 0.50)
            sh2 = 30 if (i % 2 == 0) else 25
            self.floor_tris.append((p20, p21, p31, uv20, uv21, uv31, (sh2, sh2 - 2, sh2 + 8)))
            self.floor_tris.append((p20, p31, p30, uv20, uv31, uv30, (sh2, sh2 - 2, sh2 + 8)))

            # Sculpted raised stone bevel lip + deep masonry belfry drop-off (dramatic Ring Out edge!)
            po0 = (c0 * (R + 0.16), -0.08, s0 * (R + 0.16))
            po1 = (c1 * (R + 0.16), -0.08, s1 * (R + 0.16))
            pb0 = (c0 * (R + 0.24), -3.2, s0 * (R + 0.24))
            pb1 = (c1 * (R + 0.24), -3.2, s1 * (R + 0.24))
            # Beveled curb rim
            self.rim_tris.append((p30, p31, po1, (0.0, 0.0), (0.48, 0.0), (0.48, 0.15), (48, 42, 58)))
            self.rim_tris.append((p30, po1, po0, (0.0, 0.0), (0.48, 0.15), (0.0, 0.15), (44, 38, 54)))
            # Vertical belfry cliff stone
            self.rim_tris.append((po0, po1, pb1, (0.0, 0.15), (0.48, 0.15), (0.48, 1.0), (24, 20, 32)))
            self.rim_tris.append((po0, pb1, pb0, (0.0, 0.15), (0.48, 1.0), (0.0, 1.0), (20, 17, 28)))

        # Tarnished antique brass & muted liturgical crimson inlaid floor rings for SW mode!
        for rr, col, npts in (
            (R * 0.965, (186, 52, 64), 40),    # Ring-out danger curb seal
            (R * 0.925, (132, 108, 76), 40),   # Tarnished brass outer molding
            (R * 0.74,  (82, 74, 96), 32),     # Flagstone masonry seam
            (R * 0.38,  (156, 124, 78), 28),   # Brass astrolabe ring
            (R * 0.22,  (148, 44, 56), 20),    # Inner crimson rose medallion
        ):
            pts = [
                (math.cos(k * math.pi * 2.0 / npts) * rr, 0.016, math.sin(k * math.pi * 2.0 / npts) * rr)
                for k in range(npts)
            ]
            self.rune_rings.append((pts, col))

    def _add_oct_column(self, target_list, cx, y0, y1, r0, r1, rgb_light, rgb_dark, sides=6):
        """Add a sculpted chamfered gothic column/plinth/brazier prism with faceted lighting contrast."""
        for k in range(sides):
            a0 = (k / sides) * math.pi * 2.0
            a1 = ((k + 1) / sides) * math.pi * 2.0
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            p0 = (cx + c0 * r0, y0, s0 * r0)
            p1 = (cx + c1 * r0, y0, s1 * r0)
            p2 = (cx + c1 * r1, y1, s1 * r1)
            p3 = (cx + c0 * r1, y1, s0 * r1)
            # Wait: caller passes (cx, cz) — use helper below!
            _ = (p0, p1, p2, p3)

    def _add_prism_at(self, target_list, cx, cz, y0, y1, r0, r1, rgb_base, sides=6, uv_u=(0.0, 0.48), uv_v=(0.0, 1.0)):
        u0, u1 = uv_u
        v0, v1 = uv_v
        for k in range(sides):
            a0 = (k / sides) * math.pi * 2.0 + math.pi / sides
            a1 = ((k + 1) / sides) * math.pi * 2.0 + math.pi / sides
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            # Subtle directional moonlight shading baked per facet!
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
            target_list.append((p0, p1, p2, (u0, v1), (u1, v1), (u1, v0), col))
            target_list.append((p0, p2, p3, (u0, v1), (u1, v0), (u0, v0), col))

    def _add_spire(self, cx, base_y, cz, rad, height, rgb):
        sides = 4
        top = (cx, base_y + height, cz)
        for k in range(sides):
            a0 = (k / sides) * math.pi * 2.0 + math.pi * 0.25
            a1 = ((k + 1) / sides) * math.pi * 2.0 + math.pi * 0.25
            p0 = (cx + math.cos(a0) * rad, base_y, cz + math.sin(a0) * rad)
            p1 = (cx + math.cos(a1) * rad, base_y, cz + math.sin(a1) * rad)
            sh = 0.84 if k % 2 == 0 else 1.08
            col = (min(255, int(rgb[0] * sh)), min(255, int(rgb[1] * sh)), min(255, int(rgb[2] * sh)))
            self.spire_tris.append((p0, p1, top, (0.0, 0.5), (0.48, 0.5), (0.24, 0.0), col))

    def _add_quad(self, target_list, a, b, c, d, uv0, uv1, uv2, uv3, rgb):
        target_list.append((a, b, c, uv0, uv1, uv2, rgb))
        target_list.append((a, c, d, uv0, uv2, uv3, rgb))

    def _build_belfry(self):
        # 8 monumental chamfered gothic belfry piers arranged so the central rear bay (-Z)
        # opens WIDE directly onto the scarred pale moon & ruined cathedral skyline!
        n_pillars = 8
        dist = self.radius + 5.8
        # Offset angles by pi/8 so bays sit centered at -Z (-pi/2), +Z (+pi/2), -X, +X!
        angles = [(i / n_pillars) * math.pi * 2.0 + math.pi / 8.0 for i in range(n_pillars)]

        for i in range(n_pillars):
            ang = angles[i]
            px, pz = math.cos(ang) * dist, math.sin(ang) * dist

            # Tiered gothic plinth base
            self._add_prism_at(self.pillar_tris, px, pz, -2.6, -0.5, 0.82, 0.72, (28, 25, 40), sides=6, uv_v=(0.5, 1.0))
            self._add_prism_at(self.pillar_tris, px, pz, -0.5, 0.35, 0.72, 0.54, (36, 32, 48), sides=6, uv_v=(0.5, 0.85))
            # Tall slender chamfered stone column shaft
            self._add_prism_at(self.pillar_tris, px, pz, 0.35, 8.2, 0.44, 0.40, (40, 36, 54), sides=6, uv_v=(0.0, 0.55))
            # Sculpted gothic carved capital + abacus
            self._add_prism_at(self.pillar_tris, px, pz, 8.2, 8.75, 0.40, 0.66, (50, 44, 66), sides=6, uv_v=(0.5, 0.75))
            self._add_prism_at(self.pillar_tris, px, pz, 8.75, 9.05, 0.66, 0.52, (42, 36, 56), sides=6, uv_v=(0.5, 0.65))
            # Slender pointed cathedral pinnacle spire atop every pier
            self._add_spire(px, 9.05, pz, 0.46, 3.8, (26, 22, 38))

            # Connect pier i -> pier (i+1) with true curved multi-segment pointed gothic arch ribs!
            next_ang = angles[(i + 1) % n_pillars]
            nx, nz = math.cos(next_ang) * dist, math.sin(next_ang) * dist
            dx, dz = nx - px, nz - pz
            mx, mz = (px + nx) * 0.5, (pz + nz) * 0.5

            # Curved pointed gothic arch (4 segments per side rising from y=6.0 to apex y=8.85!)
            for side_dir in (0, 1):
                pts_curve = []
                n_seg = 4
                for s in range(n_seg + 1):
                    u = s / float(n_seg)  # 0 at pier, 1 at pointed apex
                    t = 0.04 + 0.46 * u if side_dir == 0 else 0.96 - 0.46 * u
                    # Gothic pointed arch curve (steep rise near springing, meeting sharply at apex)
                    y = 5.95 + 2.90 * math.sin(u * math.pi * 0.5) ** 0.82
                    pts_curve.append((px + dx * t, y, pz + dz * t))
                for s in range(n_seg):
                    a0, a1 = pts_curve[s], pts_curve[s + 1]
                    thick = 0.34
                    q0 = (a0[0], a0[1] - thick, a0[2])
                    q1 = (a1[0], a1[1] - thick, a1[2])
                    q2 = (a1[0], a1[1] + thick * 0.45, a1[2])
                    q3 = (a0[0], a0[1] + thick * 0.45, a0[2])
                    self._add_quad(
                        self.pillar_tris, q0, q1, q2, q3,
                        (0.0, 0.55), (0.48, 0.55), (0.48, 0.38), (0.0, 0.38),
                        (44, 38, 58)
                    )

            # Low carved stone parapet wall + gothic open balustrade posts between piers
            r_y0, r_y1 = -0.75, 0.52
            p_a = (px + dx * 0.07, r_y0, pz + dz * 0.07)
            p_b = (px + dx * 0.93, r_y0, pz + dz * 0.93)
            p_c = (px + dx * 0.93, r_y1, pz + dz * 0.93)
            p_d = (px + dx * 0.07, r_y1, pz + dz * 0.07)
            self._add_quad(
                self.pillar_tris, p_a, p_b, p_c, p_d,
                (0.0, 1.0), (0.48, 1.0), (0.48, 0.52), (0.0, 0.52),
                (30, 26, 42)
            )
            # Slender stone rail cap & 4 gothic balustrade mullions along the parapet
            cap_y0, cap_y1 = 1.05, 1.22
            c_a = (px + dx * 0.07, cap_y0, pz + dz * 0.07)
            c_b = (px + dx * 0.93, cap_y0, pz + dz * 0.93)
            c_c = (px + dx * 0.93, cap_y1, pz + dz * 0.93)
            c_d = (px + dx * 0.07, cap_y1, pz + dz * 0.07)
            self._add_quad(
                self.pillar_tris, c_a, c_b, c_c, c_d,
                (0.0, 0.65), (0.48, 0.65), (0.48, 0.55), (0.0, 0.55),
                (44, 38, 58)
            )
            for mk in (0.24, 0.42, 0.58, 0.76):
                bx, bz = px + dx * mk, pz + dz * mk
                self._add_prism_at(self.pillar_tris, bx, bz, 0.50, 1.08, 0.09, 0.08, (36, 32, 48), sides=4, uv_v=(0.5, 0.8))

            # Tall ornate Stained-Glass Cathedral Lancet Windows ONLY on diagonal flank bays (i % 2 == 0)
            # leaving the cardinal rear bay directly behind the fighters OPEN so the giant scarred moon shines through!
            bay_mid_ang = math.atan2(mz, mx)
            # Skip any bay facing nearly due -Z (where the moon sits in camera view!)
            is_moon_bay = abs(math.atan2(math.sin(bay_mid_ang + math.pi * 0.5), math.cos(bay_mid_ang + math.pi * 0.5))) < 0.55
            if (i % 2 == 0) and not is_moon_bay:
                inv_l = 1.0 / max(1e-4, math.hypot(mx, mz))
                inx, inz = -mx * inv_l * 0.14, -mz * inv_l * 0.14
                w_out = 0.23
                w_in = 0.18
                # Luminous stained-glass lancet pane (3 vertical tonal tiers + pointed crown for rich gothic look in both GL & SW!)
                g0 = (mx - dx * w_in, 1.24, mz - dz * w_in)
                g1 = (mx + dx * w_in, 1.24, mz + dz * w_in)
                gm0 = (mx - dx * w_in, 3.20, mz - dz * w_in)
                gm1 = (mx + dx * w_in, 3.20, mz + dz * w_in)
                g2 = (mx + dx * w_in, 5.15, mz + dz * w_in)
                g3 = (mx - dx * w_in, 5.15, mz - dz * w_in)
                gtop = (mx, 6.95, mz)
                self._add_quad(self.glass_tris, g0, g1, gm1, gm0, (0.53, 0.98), (0.97, 0.98), (0.97, 0.62), (0.53, 0.62), (116, 26, 52))
                self._add_quad(self.glass_tris, gm0, gm1, g2, g3, (0.53, 0.62), (0.97, 0.62), (0.97, 0.28), (0.53, 0.28), (156, 38, 66))
                self.glass_tris.append((g3, g2, gtop, (0.53, 0.28), (0.97, 0.28), (0.75, 0.03), (198, 64, 86)))
                # Slender gothic perimeter frame posts & interior stone lancet tracery bars (strictly non-overlapping!)
                for side_w in (-1.0, 1.0):
                    p_in_x, p_in_z = mx + dx * (side_w * w_in), mz + dz * (side_w * w_in)
                    p_ou_x, p_ou_z = mx + dx * (side_w * w_out), mz + dz * (side_w * w_out)
                    self._add_quad(
                        self.pillar_tris,
                        (p_in_x, 1.22, p_in_z), (p_ou_x, 1.22, p_ou_z),
                        (p_ou_x, 5.20, p_ou_z), (p_in_x, 5.20, p_in_z),
                        (0.0, 0.5), (0.12, 0.5), (0.12, 0.0), (0.0, 0.0), (26, 22, 38)
                    )
                    # Pointed arch frame rim bar
                    self._add_quad(
                        self.pillar_tris,
                        (p_in_x, 5.15, p_in_z), (p_ou_x, 5.20, p_ou_z),
                        (mx, 7.22, mz), (mx, 6.92, mz),
                        (0.0, 0.3), (0.12, 0.3), (0.12, 0.0), (0.0, 0.0), (28, 24, 40)
                    )
                # Center vertical stone mullion + horizontal transom sitting cleanly in front of glass
                mw = 0.018
                m_x, m_z = mx + inx * 0.9, mz + inz * 0.9
                self._add_quad(
                    self.pillar_tris,
                    (m_x - dx * mw, 1.24, m_z - dz * mw), (m_x + dx * mw, 1.24, m_z + dz * mw),
                    (m_x + dx * mw, 6.65, m_z + dz * mw), (m_x - dx * mw, 6.65, m_z - dz * mw),
                    (0.0, 0.5), (0.08, 0.5), (0.08, 0.0), (0.0, 0.0), (22, 18, 32)
                )
                for ty in (3.18, 5.12):
                    self._add_quad(
                        self.pillar_tris,
                        (m_x - dx * w_in, ty - 0.07, m_z - dz * w_in), (m_x + dx * w_in, ty - 0.07, m_z + dz * w_in),
                        (m_x + dx * w_in, ty + 0.07, m_z + dz * w_in), (m_x - dx * w_in, ty + 0.07, m_z - dz * w_in),
                        (0.0, 0.4), (0.45, 0.4), (0.45, 0.34), (0.0, 0.34), (22, 18, 32)
                    )

    def _build_braziers(self):
        """Place 4 sculpted wrought-iron gothic fire braziers outside the combat edge for warm/cool contrast."""
        b_rad = self.radius + 1.55
        for deg in (-142.0, -38.0, 38.0, 142.0):
            a = math.radians(deg)
            bx = math.cos(a) * b_rad
            bz = math.sin(a) * b_rad
            # Stone plinth pedestal + tapered wrought-iron stand + flared gothic fire bowl!
            self._add_prism_at(self.pillar_tris, bx, bz, -1.6, 0.0, 0.44, 0.36, (28, 24, 38), sides=6, uv_v=(0.5, 1.0))
            self._add_prism_at(self.pillar_tris, bx, bz, 0.0, 0.72, 0.14, 0.10, (34, 30, 44), sides=6, uv_v=(0.0, 0.4))
            self._add_prism_at(self.pillar_tris, bx, bz, 0.72, 1.06, 0.12, 0.36, (44, 34, 48), sides=6, uv_v=(0.5, 0.8))
            self.braziers.append((bx, 1.08, bz))

    def _init_particles(self):
        rng = random.Random(2026)
        # 26 drifting warm brazier sparks
        for i in range(26):
            bx, by, bz = self.braziers[i % len(self.braziers)]
            if i < 16:
                ex = bx + rng.uniform(-0.35, 0.35)
                ez = bz + rng.uniform(-0.35, 0.35)
                ey = by + rng.uniform(0.0, 4.5)
            else:
                a = rng.uniform(0.0, math.pi * 2.0)
                rr = rng.uniform(1.8, self.radius + 3.5)
                ex, ey, ez = math.cos(a) * rr, rng.uniform(0.3, 5.5), math.sin(a) * rr
            self.embers.append([
                ex, ey, ez,
                rng.uniform(-0.22, 0.22),
                rng.uniform(0.45, 1.15),
                rng.uniform(-0.22, 0.22),
                rng.uniform(0.0, 6.28),
                rng.uniform(0.65, 1.35),
                i % len(self.braziers) if i < 16 else -1,
            ])

        # 18 tumbling dark-crimson gothic rose petals drifting across the moonlit belfry!
        for _ in range(18):
            a = rng.uniform(0.0, math.pi * 2.0)
            rr = rng.uniform(0.5, self.radius + 2.4)
            self.petals.append([
                math.cos(a) * rr,
                rng.uniform(0.5, 5.8),
                math.sin(a) * rr,
                rng.uniform(0.35, 0.85),   # wind vx
                rng.uniform(-0.48, -0.22), # gentle fall vy
                rng.uniform(-0.25, 0.25),  # drift vz
                rng.uniform(0.0, 6.28),    # tumble phase
                rng.uniform(1.8, 3.6),     # tumble speed
            ])

    def update(self, dt):
        # Update rising brazier embers
        for e in self.embers:
            e[6] += dt * 2.4
            e[0] += (e[3] + math.sin(e[6]) * 0.22) * dt
            e[1] += e[4] * dt
            e[2] += (e[5] + math.cos(e[6] * 0.8) * 0.22) * dt
            if e[1] > 6.2:
                b_idx = e[8]
                if b_idx >= 0:
                    bx, by, bz = self.braziers[b_idx]
                    e[0] = bx + math.sin(e[6] * 3.1) * 0.22
                    e[1] = by + 0.05
                    e[2] = bz + math.cos(e[6] * 2.7) * 0.22
                else:
                    e[1] = 0.25
                    e[0] = math.cos(e[6] * 1.9) * (self.radius * 0.9)
                    e[2] = math.sin(e[6] * 1.9) * (self.radius * 0.9)

        # Update drifting rose petals
        for p in self.petals:
            p[6] += dt * p[7]
            p[0] += (p[3] + math.sin(p[6]) * 0.35) * dt
            p[1] += p[4] * dt
            p[2] += (p[5] + math.cos(p[6] * 0.9) * 0.28) * dt
            if p[1] < 0.05 or abs(p[0]) > self.radius + 4.5:
                p[0] = -self.radius - 2.0 + (p[6] % 4.0) * 1.2
                p[1] = 5.4 + (p[6] % 1.4)
                p[2] = math.sin(p[6] * 1.7) * (self.radius * 0.85)
