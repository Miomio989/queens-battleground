"""Saint Veronika's Belfry — Architectural 3D Gothic Bell-Tower Courtyard Arena & Atmospheric Particles.

Inspired by Castlevania: Lament of Innocence, Dark Souls, Demon's Souls, Soulcalibur IV, and BlazBlue:
  - Circular weathered basalt flagstone bell-tower platform (R = 6.2) with inlaid tarnished-brass compass & beveled Ring-Out curb
  - 8 monumental chamfered octagonal gothic cathedral piers with a wide grand Rear Sanctuary Arch framing the scarred blood moon cleanly
  - Integrated Gothic masonry lancet wall bays with recessed luminous stained-glass windows (zero floating billboards!)
  - Monumental weathered bronze Belfry Bell suspended high inside the rear cathedral arch vault on iron chains
  - Continuous carved Gothic stone parapet balustrade connecting pier-to-pier
  - 4 ornate wrought-iron Gothic Fire Braziers with glowing molten ember beds, live flickering 3D flames, and warm floor firelight pools
  - Floating warm fire-embers AND tumbling dark-crimson gothic rose petals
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
        self.pillar_tris = []   # Octagonal gothic piers, capitals, pointed arch ribs, masonry walls, balustrade, braziers
        self.glass_tris = []    # Recessed illuminated stained-glass lancets (emissive!)
        self.spire_tris = []    # Pier pinnacles, cathedral bell, iron chains & distant spires
        self.ember_tris = []    # Glowing molten brazier ember cores (unlit warm emissive!)
        self.rune_rings = []    # Antique-brass & crimson compass rings for crisp SW floor detail
        self.braziers = []      # (x, y_bowl_top, z) world positions for live flickering flame VFX & floor firelight pools
        self.embers = []        # Rising warm brazier sparks
        self.petals = []        # Tumbling dark-crimson gothic rose petals

        self._build_floor()
        self._build_belfry()
        self._build_braziers()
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
            target_list.append((p0, p1, p2, (u0, v1), (u1, v1), (u1, v0), col))
            target_list.append((p0, p2, p3, (u0, v1), (u1, v0), (u0, v0), col))

    def _add_spire(self, cx, base_y, cz, rad, height, rgb, sides=4):
        top = (cx, base_y + height, cz)
        for k in range(sides):
            a0 = (k / float(sides)) * math.pi * 2.0 + math.pi * 0.25
            a1 = ((k + 1) / float(sides)) * math.pi * 2.0 + math.pi * 0.25
            p0 = (cx + math.cos(a0) * rad, base_y, cz + math.sin(a0) * rad)
            p1 = (cx + math.cos(a1) * rad, base_y, cz + math.sin(a1) * rad)
            sh = 0.84 if k % 2 == 0 else 1.08
            col = (min(255, int(rgb[0] * sh)), min(255, int(rgb[1] * sh)), min(255, int(rgb[2] * sh)))
            self.spire_tris.append((p0, p1, top, (0.04, 0.45), (0.44, 0.45), (0.24, 0.04), col))

    def _add_quad(self, target_list, a, b, c, d, uv0, uv1, uv2, uv3, rgb):
        target_list.append((a, b, c, uv0, uv1, uv2, rgb))
        target_list.append((a, c, d, uv0, uv2, uv3, rgb))

    def _add_box_beam(self, target_list, p0, p1, half_w, half_h, rgb, uv_v=(0.04, 0.42)):
        """Build a 3D volumetric stone arch rib or beam with depth so it never looks paper-thin."""
        dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        hl = max(1e-4, math.hypot(dx, dz))
        # Horizontal normal perpendicular to beam
        nx, nz = -dz / hl * half_w, dx / hl * half_w
        a0 = (p0[0] - nx, p0[1] - half_h, p0[2] - nz)
        a1 = (p0[0] + nx, p0[1] - half_h, p0[2] + nz)
        a2 = (p0[0] + nx, p0[1] + half_h, p0[2] + nz)
        a3 = (p0[0] - nx, p0[1] + half_h, p0[2] - nz)
        b0 = (p1[0] - nx, p1[1] - half_h, p1[2] - nz)
        b1 = (p1[0] + nx, p1[1] - half_h, p1[2] + nz)
        b2 = (p1[0] + nx, p1[1] + half_h, p1[2] + nz)
        b3 = (p1[0] - nx, p1[1] + half_h, p1[2] - nz)
        v0, v1 = uv_v
        c_dark = (max(8, int(rgb[0] * 0.72)), max(8, int(rgb[1] * 0.72)), max(10, int(rgb[2] * 0.72)))
        c_top = (min(255, int(rgb[0] * 1.12)), min(255, int(rgb[1] * 1.12)), min(255, int(rgb[2] * 1.12)))
        # Inner & outer vertical faces + soffit underside + top face
        self._add_quad(target_list, a1, b1, b2, a2, (0.04, v1), (0.44, v1), (0.44, v0), (0.04, v0), rgb)
        self._add_quad(target_list, b0, a0, a3, b3, (0.04, v1), (0.44, v1), (0.44, v0), (0.04, v0), rgb)
        self._add_quad(target_list, a0, b0, b1, a1, (0.04, v1), (0.44, v1), (0.44, v0), (0.04, v0), c_dark)
        self._add_quad(target_list, a3, a2, b2, b3, (0.04, v1), (0.44, v1), (0.44, v0), (0.04, v0), c_top)

    def _build_floor(self):
        segs = 36
        R = self.radius
        r1 = R * 0.38
        r2 = R * 0.74
        for i in range(segs):
            a0 = (i / float(segs)) * math.pi * 2.0
            a1 = ((i + 1) / float(segs)) * math.pi * 2.0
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

            # Sculpted stepped gothic stone Ring-Out curb molding + deep belfry masonry cliff drop-off!
            p_lip0 = (c0 * (R + 0.08), 0.045, s0 * (R + 0.08))
            p_lip1 = (c1 * (R + 0.08), 0.045, s1 * (R + 0.08))
            po0 = (c0 * (R + 0.24), -0.06, s0 * (R + 0.24))
            po1 = (c1 * (R + 0.24), -0.06, s1 * (R + 0.24))
            pb0 = (c0 * (R + 0.34), -3.6, s0 * (R + 0.34))
            pb1 = (c1 * (R + 0.34), -3.6, s1 * (R + 0.34))
            # Raised bronze-stone Ring-Out curb bevel (crisp silhouette at 480p!)
            self.rim_tris.append((p30, p31, p_lip1, (0.04, 0.56), (0.44, 0.56), (0.44, 0.64), (72, 56, 62)))
            self.rim_tris.append((p30, p_lip1, p_lip0, (0.04, 0.56), (0.44, 0.64), (0.04, 0.64), (66, 52, 58)))
            self.rim_tris.append((p_lip0, p_lip1, po1, (0.04, 0.64), (0.44, 0.64), (0.44, 0.74), (48, 42, 58)))
            self.rim_tris.append((p_lip0, po1, po0, (0.04, 0.64), (0.44, 0.74), (0.04, 0.74), (44, 38, 54)))
            # Deep vertical cathedral belfry stone masonry drop-off
            self.rim_tris.append((po0, po1, pb1, (0.02, 0.02), (0.46, 0.02), (0.46, 0.48), (24, 20, 32)))
            self.rim_tris.append((po0, pb1, pb0, (0.02, 0.02), (0.46, 0.48), (0.02, 0.48), (20, 17, 28)))

        # Tarnished antique brass & muted liturgical crimson inlaid floor rings for SW mode!
        for rr, col, npts in (
            (R * 0.965, (186, 52, 64), 40),
            (R * 0.925, (132, 108, 76), 40),
            (R * 0.74,  (82, 74, 96), 32),
            (R * 0.38,  (156, 124, 78), 28),
            (R * 0.22,  (148, 44, 56), 20),
        ):
            pts = [
                (math.cos(k * math.pi * 2.0 / npts) * rr, 0.016, math.sin(k * math.pi * 2.0 / npts) * rr)
                for k in range(npts)
            ]
            self.rune_rings.append((pts, col))

    def _build_cathedral_bell(self, cx, cz, y_top):
        """Sculpt Saint Veronika's monumental weathered bronze cathedral bell suspended in the rear arch!"""
        # Bell cross-section stations from crown yoke down to flared sound bow lip
        bell_col = (112, 90, 62)
        rim_col = (148, 118, 76)
        # Heavy carved stone-and-iron belfry crossbar spanning across upper rear vault
        self._add_box_beam(
            self.spire_tris,
            (cx - 2.6, y_top + 0.35, cz),
            (cx + 2.6, y_top + 0.35, cz),
            0.22, 0.22, (36, 32, 46), uv_v=(0.04, 0.30)
        )
        # Twin wrought-iron hanging chains dropping to bell crown
        for sx in (-0.36, 0.36):
            self._add_prism_at(self.spire_tris, cx + sx, cz, y_top - 0.15, y_top + 0.40, 0.06, 0.06, (42, 38, 52), sides=4)
        # Sculpted Gothic Bronze Bell Body (flared historic church bell profile!)
        bell_rings = [
            (y_top - 0.10, y_top - 0.42, 0.26, 0.44, bell_col),
            (y_top - 0.42, y_top - 1.12, 0.44, 0.62, bell_col),
            (y_top - 1.12, y_top - 1.62, 0.62, 0.96, rim_col),  # Flared bronze sound bow!
            (y_top - 1.62, y_top - 1.78, 0.96, 1.05, rim_col),  # Thick outer bell lip
        ]
        for y0, y1, r0, r1, col in bell_rings:
            self._add_prism_at(self.spire_tris, cx, cz, y1, y0, r1, r0, col, sides=10, uv_u=(0.04, 0.44), uv_v=(0.54, 0.86))
        # Bronze clapper sphere hanging subtly inside lip
        self._add_prism_at(self.spire_tris, cx, cz, y_top - 2.02, y_top - 1.58, 0.14, 0.08, (54, 46, 40), sides=6)

    def _build_belfry(self):
        # Architectural 8-pier octagonal cathedral belfry with a GRAND WIDE REAR SANCTUARY BAY (-125° .. -55°)
        # so the blood-rimmed moon & cathedral skyline shine cleanly center-stage with ZERO pillar occlusion!
        dist = self.radius + 5.6
        # Symmetric angles in degrees (0=+X, -90=-Z rear moon bay, +90=+Z front camera side):
        pier_degs = [-125.0, -55.0, -14.0, 32.0, 74.0, 106.0, 148.0, -166.0]
        angles = [math.radians(d) for d in pier_degs]
        n_pillars = len(angles)

        for i in range(n_pillars):
            ang = angles[i]
            px, pz = math.cos(ang) * dist, math.sin(ang) * dist

            # Monumental tiered Gothic clustered pier (plinth + molded base + fluted octagonal shaft + capital + finial)
            self._add_prism_at(self.pillar_tris, px, pz, -3.2, -0.55, 0.92, 0.80, (26, 23, 38), sides=8, uv_v=(0.54, 0.98))
            self._add_prism_at(self.pillar_tris, px, pz, -0.55, 0.42, 0.78, 0.56, (38, 34, 52), sides=8, uv_v=(0.54, 0.88))
            self._add_prism_at(self.pillar_tris, px, pz, 0.42, 7.65, 0.46, 0.42, (44, 40, 58), sides=8, uv_v=(0.02, 0.48))
            # Decorative mid-shaft stone band ring (authentic Gothic cathedral pier!)
            self._add_prism_at(self.pillar_tris, px, pz, 3.85, 4.18, 0.54, 0.54, (54, 48, 68), sides=8, uv_v=(0.54, 0.72))
            # Sculpted carved Gothic capital + flared abacus
            self._add_prism_at(self.pillar_tris, px, pz, 7.65, 8.28, 0.42, 0.72, (52, 46, 68), sides=8, uv_v=(0.54, 0.78))
            self._add_prism_at(self.pillar_tris, px, pz, 8.28, 8.62, 0.72, 0.54, (44, 38, 60), sides=8, uv_v=(0.54, 0.68))
            # Tall crocketed cathedral pinnacle spire atop every pier!
            self._add_spire(px, 8.62, pz, 0.48, 4.2, (28, 24, 42), sides=4)

            # Connect pier i -> pier (i+1)
            next_ang = angles[(i + 1) % n_pillars]
            nx, nz = math.cos(next_ang) * dist, math.sin(next_ang) * dist
            dx, dz = nx - px, nz - pz
            mx, mz = (px + nx) * 0.5, (pz + nz) * 0.5
            bay_len = max(1e-4, math.hypot(dx, dz))
            # Inward normal toward arena center
            inv_l = 1.0 / max(1e-4, math.hypot(mx, mz))
            inx, inz = -mx * inv_l, -mz * inv_l

            # Bay 0 is the Grand Rear Moon Sanctuary Bay (pier -125° -> -55°)!
            is_moon_bay = (i == 0)
            # Bays 1 (right flank -55° -> -14°) and 7 (left flank -166° -> -125°) are Monumental Integrated Stained-Glass Wall Bays!
            is_glass_bay = (i in (1, 7, 2, 6))

            # 1. Volumetric 3D Pointed Gothic Cathedral Arch Ribs spanning EVERY bay!
            apex_y = 9.45 if is_moon_bay else 8.45
            spring_y = 6.20 if is_moon_bay else 5.55
            for side_dir in (0, 1):
                pts_curve = []
                n_seg = 5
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
                        (48, 42, 64), uv_v=(0.54, 0.78)
                    )

            # Suspend Saint Veronika's Monumental Bronze Bell cleanly in the upper vault of the Grand Moon Arch!
            if is_moon_bay:
                self._build_cathedral_bell(mx, mz, 9.18)

            # 2. Integrated Gothic Wall Bay + Recessed Luminous Stained-Glass Lancet Window (ZERO floating billboards!)
            if is_glass_bay:
                # Solid carved lower cathedral masonry wall (from cliff base y=-1.8 up to window sill y=1.35!)
                wall_d = 0.24
                w_a = (px + dx * 0.04, -1.8, pz + dz * 0.04)
                w_b = (px + dx * 0.96, -1.8, pz + dz * 0.96)
                w_c = (px + dx * 0.96, 1.38, pz + dz * 0.96)
                w_d = (px + dx * 0.04, 1.38, pz + dz * 0.04)
                self._add_quad(
                    self.pillar_tris, w_a, w_b, w_c, w_d,
                    (0.02, 0.98), (0.46, 0.98), (0.46, 0.52), (0.02, 0.52),
                    (32, 28, 44)
                )
                # Carved stone sill ledge projecting slightly inward
                self._add_box_beam(
                    self.pillar_tris,
                    (px + dx * 0.04 + inx * 0.14, 1.38, pz + dz * 0.04 + inz * 0.14),
                    (px + dx * 0.96 + inx * 0.14, 1.38, pz + dz * 0.96 + inz * 0.14),
                    0.20, 0.14, (50, 44, 66), uv_v=(0.54, 0.72)
                )

                # Solid flanking stone masonry jamb walls connecting piers seamlessly into the stained-glass window!
                win_t0, win_t1 = 0.20, 0.80
                for j0, j1 in ((0.04, win_t0), (win_t1, 0.96)):
                    ja = (px + dx * j0, 1.38, pz + dz * j0)
                    jb = (px + dx * j1, 1.38, pz + dz * j1)
                    jc = (px + dx * j1, 6.20, pz + dz * j1)
                    jd = (px + dx * j0, 6.20, pz + dz * j0)
                    self._add_quad(
                        self.pillar_tris, ja, jb, jc, jd,
                        (0.02, 0.48), (0.24, 0.48), (0.24, 0.02), (0.02, 0.02),
                        (36, 32, 48)
                    )
                # Stone masonry spandrel triangles filling cleanly above the lancet arch up to the bay arch!
                sp_l = (px + dx * 0.04, 6.18, pz + dz * 0.04)
                sp_r = (px + dx * 0.96, 6.18, pz + dz * 0.96)
                sp_wl = (px + dx * win_t0, 5.45, pz + dz * win_t0)
                sp_wr = (px + dx * win_t1, 5.45, pz + dz * win_t1)
                sp_top = (mx, 7.35, mz)
                self.pillar_tris.append((sp_l, sp_wl, sp_top, (0.02, 0.48), (0.22, 0.48), (0.44, 0.04), (34, 30, 46)))
                self.pillar_tris.append((sp_wr, sp_r, sp_top, (0.26, 0.48), (0.46, 0.48), (0.04, 0.04), (34, 30, 46)))

                # Recessed Luminous Pointed Stained-Glass Cathedral Window (set 0.16m behind masonry plane, ZERO ugly crossbars!)
                rx_off, rz_off = -inx * 0.16, -inz * 0.16
                gl_l0 = (px + dx * win_t0 + rx_off, 1.42, pz + dz * win_t0 + rz_off)
                gl_r0 = (px + dx * win_t1 + rx_off, 1.42, pz + dz * win_t1 + rz_off)
                gl_l1 = (px + dx * win_t0 + rx_off, 5.48, pz + dz * win_t0 + rz_off)
                gl_r1 = (px + dx * win_t1 + rx_off, 5.48, pz + dz * win_t1 + rz_off)
                gl_lm = (px + dx * (win_t0 + 0.14) + rx_off, 6.62, pz + dz * (win_t0 + 0.14) + rz_off)
                gl_rm = (px + dx * (win_t1 - 0.14) + rx_off, 6.62, pz + dz * (win_t1 - 0.14) + rz_off)
                gl_apex = (mx + rx_off, 7.28, mz + rz_off)
                # Map right half of arena_gothic.png (u=0.51..0.99, v=0.02..0.98) smoothly across full pointed lancet!
                self._add_quad(
                    self.glass_tris, gl_l0, gl_r0, gl_r1, gl_l1,
                    (0.51, 0.98), (0.99, 0.98), (0.99, 0.34), (0.51, 0.34),
                    (172, 42, 68)
                )
                self._add_quad(
                    self.glass_tris, gl_l1, gl_r1, gl_rm, gl_lm,
                    (0.51, 0.34), (0.99, 0.34), (0.87, 0.12), (0.63, 0.12),
                    (206, 56, 82)
                )
                self.glass_tris.append((gl_lm, gl_rm, gl_apex, (0.63, 0.12), (0.87, 0.12), (0.75, 0.02), (224, 72, 92)))

                # Sculpted Gothic Stone Architrave Hood-Moulding framing the pointed glass cleanly!
                self._add_box_beam(self.pillar_tris, gl_l1, gl_lm, 0.14, 0.14, (54, 48, 70), uv_v=(0.54, 0.72))
                self._add_box_beam(self.pillar_tris, gl_lm, gl_apex, 0.14, 0.14, (54, 48, 70), uv_v=(0.54, 0.72))
                self._add_box_beam(self.pillar_tris, gl_r1, gl_rm, 0.14, 0.14, (54, 48, 70), uv_v=(0.54, 0.72))
                self._add_box_beam(self.pillar_tris, gl_rm, gl_apex, 0.14, 0.14, (54, 48, 70), uv_v=(0.54, 0.72))

            else:
                # 3. Open Sanctuary Bay & Front Bays: Continuous Carved Gothic Stone Parapet Balustrade!
                # Solid carved lower dado wall + continuous beveled coping rail + sculpted Gothic stone balusters
                p_a = (px + dx * 0.03, -1.6, pz + dz * 0.03)
                p_b = (px + dx * 0.97, -1.6, pz + dz * 0.97)
                p_c = (px + dx * 0.97, 0.56, pz + dz * 0.97)
                p_d = (px + dx * 0.03, 0.56, pz + dz * 0.03)
                self._add_quad(
                    self.pillar_tris, p_a, p_b, p_c, p_d,
                    (0.02, 0.98), (0.46, 0.98), (0.46, 0.54), (0.02, 0.54),
                    (30, 26, 42)
                )
                # Sculpted 3D lower plinth rail & upper parapet coping rail!
                self._add_box_beam(
                    self.pillar_tris,
                    (px + dx * 0.03, 0.56, pz + dz * 0.03),
                    (px + dx * 0.97, 0.56, pz + dz * 0.97),
                    0.18, 0.10, (44, 38, 58), uv_v=(0.54, 0.70)
                )
                self._add_box_beam(
                    self.pillar_tris,
                    (px + dx * 0.03, 1.24, pz + dz * 0.03),
                    (px + dx * 0.97, 1.24, pz + dz * 0.97),
                    0.20, 0.11, (52, 46, 68), uv_v=(0.54, 0.70)
                )
                # Evenly spaced Gothic carved balustrade colonnettes along the parapet
                n_bal = 8 if is_moon_bay else 5
                for b_idx in range(1, n_bal):
                    mk = 0.06 + 0.88 * (b_idx / float(n_bal))
                    bx, bz = px + dx * mk, pz + dz * mk
                    self._add_prism_at(self.pillar_tris, bx, bz, 0.62, 1.18, 0.11, 0.085, (42, 36, 56), sides=6, uv_v=(0.54, 0.80))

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
        """Place 4 ornate sculpted gothic bronze & iron fire braziers with glowing ember beds!"""
        b_rad = self.radius + 1.05  # Close to arena rim -> warm firelight bathes the outer flagstones!
        for deg in (-136.0, -44.0, 44.0, 136.0):
            a = math.radians(deg)
            bx = math.cos(a) * b_rad
            bz = math.sin(a) * b_rad
            # Tiered carved octagonal stone pedestal + wrought-iron stem + wide flared gothic cauldron bowl!
            self._add_prism_at(self.pillar_tris, bx, bz, -2.0, 0.02, 0.54, 0.44, (28, 24, 38), sides=8, uv_v=(0.54, 0.96))
            self._add_prism_at(self.pillar_tris, bx, bz, 0.02, 0.36, 0.44, 0.28, (38, 34, 50), sides=8, uv_v=(0.54, 0.80))
            self._add_prism_at(self.pillar_tris, bx, bz, 0.36, 0.92, 0.16, 0.12, (36, 32, 46), sides=6, uv_v=(0.04, 0.42))
            # Flared ornate hammered-bronze fire bowl
            self._add_prism_at(self.pillar_tris, bx, bz, 0.92, 1.24, 0.14, 0.48, (64, 48, 42), sides=8, uv_v=(0.54, 0.78))
            self._add_prism_at(self.pillar_tris, bx, bz, 1.24, 1.34, 0.48, 0.54, (84, 64, 48), sides=8, uv_v=(0.54, 0.68))

            # Glowing molten orange-crimson ember dome nestled inside the cauldron rim (unlit emissive!)
            n_em = 8
            top_em = (bx, 1.44, bz)
            for k in range(n_em):
                a0 = (k / float(n_em)) * math.pi * 2.0
                a1 = ((k + 1) / float(n_em)) * math.pi * 2.0
                p0 = (bx + math.cos(a0) * 0.42, 1.26, bz + math.sin(a0) * 0.42)
                p1 = (bx + math.cos(a1) * 0.42, 1.26, bz + math.sin(a1) * 0.42)
                self.ember_tris.append((p0, p1, top_em, (0.0, 0.0), (0.0, 0.0), (0.0, 0.0), (255, 134, 36)))

            self.braziers.append((bx, 1.32, bz))

    def _init_particles(self):
        rng = random.Random(2026)
        # 32 drifting warm brazier sparks
        for i in range(32):
            bx, by, bz = self.braziers[i % len(self.braziers)]
            if i < 20:
                ex = bx + rng.uniform(-0.35, 0.35)
                ez = bz + rng.uniform(-0.35, 0.35)
                ey = by + rng.uniform(0.0, 4.6)
            else:
                a = rng.uniform(0.0, math.pi * 2.0)
                rr = rng.uniform(1.8, self.radius + 3.5)
                ex, ey, ez = math.cos(a) * rr, rng.uniform(0.3, 5.5), math.sin(a) * rr
            self.embers.append([
                ex, ey, ez,
                rng.uniform(-0.22, 0.22),
                rng.uniform(0.45, 1.18),
                rng.uniform(-0.22, 0.22),
                rng.uniform(0.0, 6.28),
                rng.uniform(0.65, 1.35),
                i % len(self.braziers) if i < 20 else -1,
            ])

        # 20 tumbling dark-crimson gothic rose petals drifting across the moonlit belfry
        for _ in range(20):
            a = rng.uniform(0.0, math.pi * 2.0)
            rr = rng.uniform(0.5, self.radius + 2.4)
            self.petals.append([
                math.cos(a) * rr,
                rng.uniform(0.5, 5.8),
                math.sin(a) * rr,
                rng.uniform(0.35, 0.85),
                rng.uniform(-0.48, -0.22),
                rng.uniform(-0.25, 0.25),
                rng.uniform(0.0, 6.28),
                rng.uniform(0.055, 0.095),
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
                    e[0] = bx + math.sin(e[6] * 2.3) * 0.26
                    e[2] = bz + math.cos(e[6] * 1.9) * 0.26

        for p in self.petals:
            p[6] += dt * 2.4
            p[0] += (p[3] + math.sin(p[6] * 1.4) * 0.45) * dt
            p[1] += p[4] * dt
            p[2] += (p[5] + math.cos(p[6] * 1.1) * 0.32) * dt
            if p[1] < 0.08 or math.hypot(p[0], p[2]) > self.radius + 4.8:
                p[0] = -self.radius * 0.95 + math.sin(p[6] * 3.7) * 2.8
                p[1] = 4.6 + (abs(math.cos(p[6])) * 1.8)
                p[2] = math.cos(p[6] * 2.9) * 4.2
