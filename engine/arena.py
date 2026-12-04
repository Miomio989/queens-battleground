"""Cathedral of the Blood Moon — Stylized 3D Gothic Arena & Atmospheric Particles.

Inspired by Castlevania PS2, Devil May Cry 3, Demon's Souls, BlazBlue, and Soulcalibur:
  - Circular carved obsidian stone ritual platform (R = 6.2) with glowing crimson edge seal
  - Towering gothic pillars, pointed stained-glass arches, outer ruined cathedral spires
  - Massive glowing Crimson Blood Moon in a deep midnight-indigo sky
  - Drifting crimson embers & dark gothic ash particles
"""
import math
import random

from engine.config import ARENA_RADIUS


class Arena3D:
    """Pre-built low-poly 3D gothic cathedral geometry shared by OpenGL & Software renderers."""

    def __init__(self, radius=ARENA_RADIUS):
        self.radius = radius
        # Floor circular fan triangles: (v0, v1, v2, uv0, uv1, uv2, rgb)
        self.floor_tris = []
        # Pedestal outer stone rim quads
        self.rim_tris = []
        # Gothic cathedral pillars, pointed arches, glowing crimson windows, outer spires
        self.pillar_tris = []
        self.glass_tris = []
        self.spire_tris = []
        # Decorative glowing ritual circle points for crisp software floor detail
        self.rune_rings = []
        # Floating gothic embers
        self.embers = []

        self._build_floor()
        self._build_cathedral()
        self._init_embers()

    def _build_floor(self):
        segs = 28
        R = self.radius
        # Two concentric rings so perspective projection stays ultra-clean in software mode too!
        r_mid = R * 0.56
        for i in range(segs):
            a0 = (i / segs) * math.pi * 2.0
            a1 = ((i + 1) / segs) * math.pi * 2.0
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)

            # Inner wedge
            p_c = (0.0, 0.0, 0.0)
            p_m0 = (c0 * r_mid, 0.0, s0 * r_mid)
            p_m1 = (c1 * r_mid, 0.0, s1 * r_mid)
            uv_c = (0.5, 0.5)
            uv_m0 = (0.5 + c0 * 0.28, 0.5 + s0 * 0.28)
            uv_m1 = (0.5 + c1 * 0.28, 0.5 + s1 * 0.28)
            shade = 44 if (i % 2 == 0) else 38
            self.floor_tris.append((p_c, p_m1, p_m0, uv_c, uv_m1, uv_m0, (shade, shade - 4, shade + 14)))

            # Outer ring quad (2 tris)
            p_o0 = (c0 * R, 0.0, s0 * R)
            p_o1 = (c1 * R, 0.0, s1 * R)
            uv_o0 = (0.5 + c0 * 0.5, 0.5 + s0 * 0.5)
            uv_o1 = (0.5 + c1 * 0.5, 0.5 + s1 * 0.5)
            sh2 = 34 if (i % 2 == 0) else 28
            self.floor_tris.append((p_m0, p_m1, p_o1, uv_m0, uv_m1, uv_o1, (sh2, sh2 - 4, sh2 + 12)))
            self.floor_tris.append((p_m0, p_o1, p_o0, uv_m0, uv_o1, uv_o0, (sh2, sh2 - 4, sh2 + 12)))

            # Vertical dark stone cliff edge dropping into the gothic abyss (Ring Out depth!)
            p_b0 = (c0 * (R + 0.12), -2.6, s0 * (R + 0.12))
            p_b1 = (c1 * (R + 0.12), -2.6, s1 * (R + 0.12))
            self.rim_tris.append((p_o0, p_o1, p_b1, (0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (22, 18, 30)))
            self.rim_tris.append((p_o0, p_b1, p_b0, (0.0, 0.0), (0.5, 1.0), (0.0, 1.0), (18, 15, 26)))

        # Crisp concentric rune ring polylines (outer crimson edge + inner arcane seal)
        for rr, col, npts in (
            (R * 0.96, (235, 38, 62), 36),
            (R * 0.56, (165, 34, 58), 28),
            (R * 0.28, (205, 48, 76), 20),
        ):
            pts = [
                (math.cos(k * math.pi * 2.0 / npts) * rr, 0.015, math.sin(k * math.pi * 2.0 / npts) * rr)
                for k in range(npts)
            ]
            self.rune_rings.append((pts, col))

    def _add_box_to(self, target_list, cx, cy, cz, hx, hy, hz, rgb, uv_box=(0.0, 0.0, 0.5, 1.0)):
        u0, v0, u1, v1 = uv_box
        pts = [
            (cx - hx, cy - hy, cz - hz),
            (cx + hx, cy - hy, cz - hz),
            (cx + hx, cy + hy, cz - hz),
            (cx - hx, cy + hy, cz - hz),
            (cx - hx, cy - hy, cz + hz),
            (cx + hx, cy - hy, cz + hz),
            (cx + hx, cy + hy, cz + hz),
            (cx - hx, cy + hy, cz + hz),
        ]
        # 4 side walls + top
        quads = [
            (0, 3, 2, 1),  # -Z
            (4, 5, 6, 7),  # +Z
            (0, 4, 7, 3),  # -X
            (1, 2, 6, 5),  # +X
            (3, 7, 6, 2),  # +Y
        ]
        for a, b, c, d in quads:
            target_list.append((pts[a], pts[b], pts[c], (u0, v1), (u0, v0), (u1, v0), rgb))
            target_list.append((pts[a], pts[c], pts[d], (u0, v1), (u1, v0), (u1, v1), rgb))

    def _add_spire(self, cx, base_y, cz, rad, height, rgb):
        # Tapered 4-sided gothic spire tip
        p0 = (cx - rad, base_y, cz - rad)
        p1 = (cx + rad, base_y, cz - rad)
        p2 = (cx + rad, base_y, cz + rad)
        p3 = (cx - rad, base_y, cz + rad)
        top = (cx, base_y + height, cz)
        for a, b in ((p0, p1), (p1, p2), (p2, p3), (p3, p0)):
            self.spire_tris.append((a, b, top, (0.0, 1.0), (0.5, 1.0), (0.25, 0.0), rgb))

    def _build_cathedral(self):
        # Ring of 8 monumental gothic cathedral columns with open vaulted arches framing the Blood Moon!
        n_pillars = 8
        dist = self.radius + 5.2
        for i in range(n_pillars):
            ang = (i / n_pillars) * math.pi * 2.0 + math.pi / 8.0
            px = math.cos(ang) * dist
            pz = math.sin(ang) * dist
            # Tall slender carved obsidian column shaft
            self._add_box_to(self.pillar_tris, px, 3.6, pz, 0.44, 5.0, 0.44, (32, 26, 46))
            # Plinth base & ornate gothic capital
            self._add_box_to(self.pillar_tris, px, -1.2, pz, 0.72, 0.55, 0.72, (26, 22, 38))
            self._add_box_to(self.pillar_tris, px, 8.6, pz, 0.64, 0.30, 0.64, (44, 34, 60))
            # Pointed spire atop each pillar
            self._add_spire(px, 8.9, pz, 0.48, 3.6, (22, 16, 34))

            # Pointed gothic stone arch ribs connecting adjacent columns (leaves center sky OPEN for Blood Moon!)
            next_ang = ((i + 1) / n_pillars) * math.pi * 2.0 + math.pi / 8.0
            nx = math.cos(next_ang) * dist
            nz = math.sin(next_ang) * dist
            mx, mz = (px + nx) * 0.5, (pz + nz) * 0.5
            dx, dz = nx - px, nz - pz

            # Left & right gothic arch rib beams rising to a pointed apex at y=8.4
            for t0, y0, t1, y1 in (
                (0.05, 6.4, 0.50, 8.35),
                (0.95, 6.4, 0.50, 8.35),
            ):
                ax0, az0 = px + dx * t0, pz + dz * t0
                ax1, az1 = px + dx * t1, pz + dz * t1
                a0 = (ax0, y0 - 0.36, az0)
                a1 = (ax1, y1 - 0.36, az1)
                a2 = (ax1, y1 + 0.16, az1)
                a3 = (ax0, y0 + 0.16, az0)
                self.pillar_tris.append((a0, a1, a2, (0.0, 1.0), (0.5, 1.0), (0.5, 0.0), (36, 28, 50)))
                self.pillar_tris.append((a0, a2, a3, (0.0, 1.0), (0.5, 0.0), (0.0, 0.0), (30, 24, 44)))

            # Slender gothic iron parapet railing along the base between pillars + tall glowing stained-glass lancets ONLY on alternating bays!
            rail_y0, rail_y1 = -0.35, 0.72
            r0 = (px + dx * 0.08, rail_y0, pz + dz * 0.08)
            r1 = (px + dx * 0.92, rail_y0, pz + dz * 0.92)
            r2 = (px + dx * 0.92, rail_y1, pz + dz * 0.92)
            r3 = (px + dx * 0.08, rail_y1, pz + dz * 0.08)
            self.pillar_tris.append((r0, r1, r2, (0.0, 1.0), (0.5, 1.0), (0.5, 0.7), (24, 18, 34)))
            self.pillar_tris.append((r0, r2, r3, (0.0, 1.0), (0.5, 0.7), (0.0, 0.7), (22, 16, 32)))

            # Slender cathedral stained-glass lancet windows ONLY on odd bays (so the Blood Moon shines dramatically unobstructed!)
            if i % 2 == 1:
                for sub_off in (-0.12, 0.12):
                    cx_w = mx + dx * sub_off
                    cz_w = mz + dz * sub_off
                    w = 0.055
                    # Dark stone frame surround
                    f0 = (cx_w - dx * (w + 0.025), 0.75, cz_w - dz * (w + 0.025))
                    f1 = (cx_w + dx * (w + 0.025), 0.75, cz_w + dz * (w + 0.025))
                    f2 = (cx_w + dx * (w + 0.025), 4.6, cz_w + dz * (w + 0.025))
                    f3 = (cx_w - dx * (w + 0.025), 4.6, cz_w - dz * (w + 0.025))
                    ftop = (cx_w, 5.65, cz_w)
                    self.pillar_tris.append((f0, f1, f2, (0.0, 1.0), (0.5, 1.0), (0.5, 0.0), (18, 14, 28)))
                    self.pillar_tris.append((f0, f2, f3, (0.0, 1.0), (0.5, 0.0), (0.0, 0.0), (18, 14, 28)))
                    self.pillar_tris.append((f3, f2, ftop, (0.0, 0.2), (0.5, 0.2), (0.25, 0.0), (18, 14, 28)))
                    # Recessed glowing crimson stained glass lancet pane (offset slightly inward to avoid Z-fighting)
                    inv_l = 1.0 / max(1e-4, math.hypot(cx_w, cz_w))
                    inx, inz = -cx_w * inv_l * 0.14, -cz_w * inv_l * 0.14
                    g0 = (cx_w + inx - dx * w, 0.95, cz_w + inz - dz * w)
                    g1 = (cx_w + inx + dx * w, 0.95, cz_w + inz + dz * w)
                    g2 = (cx_w + inx + dx * w, 4.45, cz_w + inz + dz * w)
                    g3 = (cx_w + inx - dx * w, 4.45, cz_w + inz - dz * w)
                    gtop = (cx_w + inx, 5.35, cz_w + inz)
                    self.glass_tris.append((g0, g1, g2, (0.54, 1.0), (0.96, 1.0), (0.96, 0.2), (165, 22, 42)))
                    self.glass_tris.append((g0, g2, g3, (0.54, 1.0), (0.96, 0.2), (0.54, 0.2), (165, 22, 42)))
                    self.glass_tris.append((g3, g2, gtop, (0.54, 0.2), (0.96, 0.2), (0.75, 0.0), (225, 48, 66)))

        # Outer distant gothic cathedral towers silhouetted against the Blood Moon sky!
        for i in range(10):
            ang = (i / 10.0) * math.pi * 2.0 + 0.15
            rad_far = 26.0 + (i % 3) * 4.5
            tx = math.cos(ang) * rad_far
            tz = math.sin(ang) * rad_far
            h = 10.5 + (i % 4) * 3.0
            self._add_box_to(self.spire_tris, tx, h * 0.30 - 2.0, tz, 1.0, h * 0.50, 1.0, (18, 13, 28))
            self._add_spire(tx, h * 0.80 - 2.0, tz, 1.0, 5.8 + (i % 3) * 1.8, (14, 10, 22))

    def _init_embers(self):
        rng = random.Random(1337)
        for _ in range(36):
            ang = rng.uniform(0, math.pi * 2.0)
            rad = rng.uniform(0.8, self.radius + 3.5)
            self.embers.append([
                math.cos(ang) * rad,
                rng.uniform(0.1, 4.5),
                math.sin(ang) * rad,
                rng.uniform(0.28, 0.85),   # vertical rise speed
                rng.uniform(0.0, 6.28),    # phase
                rng.uniform(0.035, 0.075), # visual size
            ])

    def update(self, dt):
        for e in self.embers:
            e[4] += dt * 1.6
            e[0] += math.cos(e[4]) * 0.35 * dt
            e[1] += e[3] * dt
            e[2] += math.sin(e[4] * 0.8) * 0.25 * dt
            if e[1] > 5.2:
                e[1] = 0.08
                ang = (e[4] * 3.7) % (math.pi * 2.0)
                rad = 1.2 + (e[4] * 1.9) % (self.radius + 1.8)
                e[0] = math.cos(ang) * rad
                e[2] = math.sin(ang) * rad
