"""Multi-Stage 3D Architectural Arena Builder & Dynamic Weather/Atmosphere Engine.

Cinematic refinement (v0.00.0.10): engine/stage_cinema.py layered dressing applied per set_stage().

Builds 10 distinctive, low-end-optimized 3D fighting stages shared by OpenGL 1.1 & Software renderers:
  0. saint_veronikas_belfry : Gothic Bell-Tower Courtyard, Bronze Bell, 8 Piers, 4 Braziers, Stained Glass
  1. ossuary_catacombs      : Vaulted Bone Crypt, Reliquary Altar, Colossal 3D Ivory Skull, Halberds, 36 Candles
  2. maelstrom_brigantine   : Cursed Galleon Quarterdeck, Mainmast & Billowing Sails, 8-Spoke Helm Wheel, Green Lanterns
  3. weeping_necropolis     : Moonlit Cemetery Aisle, Crimson Carpet, Twin Winged Weeping Angel Statues, Thorny Arch
  4. astral_bastion         : Floating Cosmos Citadel, Classical Balustrades, Twin Grand Staircases, Orbiting Monoliths
  5. boreal_abbey           : Snow-Blanketed Gothic Abbey Ruins, Jewel Rose Window, Snow Boulders, Aurora Shafts
  6. celestial_throne       : Cloud-Sea Marble Sanctum, High-Backed Gothic Throne, Chained Pillars, Dual Gold Crowns
  7. sylvan_nave            : Overgrown Cathedral Nave, Colossal World-Tree Trunk & Roots, Reliquary Niche, Choir Pews
  8. obsidian_orangerie     : Victorian Wrought-Iron & Glass Dome Conservatory, Hanging Lanterns, 3D Black Rose Beds
  9. tidewater_pier         : Moonlit Timber Boarding Pier, Moored Wooden Ferry Rowboats, Pier Lamps, Coastal Angels
"""
import math
import random

from engine.config import ARENA_RADIUS
from engine.stages import STAGE_IDS, get_stage_spec
try:
    from engine.stage_cinema import apply_cinematic_dressing
except Exception:
    apply_cinematic_dressing = None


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
    """Pre-built 3D stage architecture & dynamic weather/atmosphere shared by OpenGL & Software renderers."""

    def __init__(self, radius=ARENA_RADIUS, stage_id="saint_veronikas_belfry"):
        self.radius = radius
        self.stage_id = "saint_veronikas_belfry"
        self.stage_spec = get_stage_spec(stage_id)
        self.stage_name = self.stage_spec["name"]
        self.stage_subtitle = self.stage_spec["subtitle"]

        self.floor_tris = []     # (v0, v1, v2, uv0, uv1, uv2, rgb)
        self.rim_tris = []       # Beveled stone/timber curb + cliff/hull/pier drop-off
        self.pillar_tris = []    # Piers, arches, walls, balustrades, headstones, conservatory iron
        self.glass_tris = []     # Recessed illuminated stained-glass lancets & rose windows (emissive!)
        self.bell_tris = []      # Sculpted centerpiece landmarks (Bell, Skull, Sails/Helm, Angels, Throne/Crowns, World-Tree, Black Roses, Boats)
        self.spire_tris = []     # Pinnacles, thorns, orbiting monoliths, distant spires & dome ribs
        self.ember_tris = []     # Glowing molten ember cores, ruby crown gems & lantern cores (unlit emissive!)
        self.rune_rings = []     # Inlaid floor rings for crisp SW mode detail
        self.braziers = []       # (x, y_bowl_top, z) world positions for live volumetric flames & point lights
        self.candles = []        # (x, y, z, phase) sanctuary/crypt/altar votive candle clusters
        self.god_rays = []       # (p_tl, p_tr, p_br, p_bl, rgba, phase) 3D volumetric light shafts
        self.glass_pools = []    # (cx, cz, rad, rgba) colored light projections on floor
        self.embers = []         # Rising warm sparks / astral motes / fireflies
        self.petals = []         # Tumbling rose petals / autumn leaves / golden motes
        self.rain_drops = []     # Slanted rain streaks or drifting snow crystals [x, y, z, speed, length]
        self.rain_splashes = []  # Expanding wet-floor splash rings [x, z, age, max_age, max_r]
        self.mist_wisps = []     # Low-lying drifting mist clouds [x, y, z, vx, vz, size, phase]

        self.set_stage(stage_id)

    def set_stage(self, stage_id):
        """Rebuild all 3D geometry, lighting rigs, volumetric shafts & particles for stage_id."""
        spec = get_stage_spec(stage_id)
        self.stage_id = spec["id"]
        self.stage_spec = spec
        self.stage_name = spec["name"]
        self.stage_subtitle = spec["subtitle"]
        self.radius = spec.get("radius", ARENA_RADIUS)

        self.floor_tris.clear()
        self.rim_tris.clear()
        self.pillar_tris.clear()
        self.glass_tris.clear()
        self.bell_tris.clear()
        self.spire_tris.clear()
        self.ember_tris.clear()
        self.rune_rings.clear()
        self.braziers.clear()
        self.candles.clear()
        self.god_rays.clear()
        self.glass_pools.clear()
        self.embers.clear()
        self.petals.clear()
        self.rain_drops.clear()
        self.rain_splashes.clear()
        self.mist_wisps.clear()

        self._build_floor()
        builders = {
            "saint_veronikas_belfry": self._build_stage_belfry,
            "ossuary_catacombs":      self._build_stage_ossuary,
            "maelstrom_brigantine":   self._build_stage_brigantine,
            "weeping_necropolis":     self._build_stage_necropolis,
            "astral_bastion":         self._build_stage_astral,
            "boreal_abbey":           self._build_stage_boreal,
            "celestial_throne":       self._build_stage_throne,
            "sylvan_nave":            self._build_stage_sylvan,
            "obsidian_orangerie":     self._build_stage_orangerie,
            "tidewater_pier":         self._build_stage_pier,
        }
        builders.get(self.stage_id, self._build_stage_belfry)()
        # Cinematic scenery refinement pass (v0.00.0.10): layered foreground/
        # overhead/background dressing, hero landmarks, storytelling props.
        try:
            if apply_cinematic_dressing is not None:
                apply_cinematic_dressing(self)
        except Exception:
            pass
        self._init_particles()

    # ------------------------------------------------------------------
    # Geometric Primitives (Outward CCW Winding & UV-Mapped)
    # ------------------------------------------------------------------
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
            target_list.append((p0, p2, p1, (u0, v1), (u1, v0), (u1, v1), col))
            target_list.append((p0, p3, p2, (u0, v1), (u0, v0), (u1, v0), col))

    def _add_spire(self, cx, base_y, cz, rad, height, rgb, sides=4, target_list=None):
        tgt = self.spire_tris if target_list is None else target_list
        top = (cx, base_y + height, cz)
        for k in range(sides):
            a0 = (k / float(sides)) * math.pi * 2.0 + math.pi * 0.25
            a1 = ((k + 1) / float(sides)) * math.pi * 2.0 + math.pi * 0.25
            p0 = (cx + math.cos(a0) * rad, base_y, cz + math.sin(a0) * rad)
            p1 = (cx + math.cos(a1) * rad, base_y, cz + math.sin(a1) * rad)
            sh = 0.84 if k % 2 == 0 else 1.08
            col = (min(255, int(rgb[0] * sh)), min(255, int(rgb[1] * sh)), min(255, int(rgb[2] * sh)))
            tgt.append((p0, top, p1, (0.04, 0.45), (0.24, 0.04), (0.44, 0.45), col))

    def _add_octahedron(self, target_list, cx, cy, cz, rx, ry, rz, rgb, uv_u=(0.05, 0.95), uv_v=(0.05, 0.95)):
        """Build a 3D faceted crystal/monolith/boulder octahedron."""
        top = (cx, cy + ry, cz)
        bot = (cx, cy - ry * 0.85, cz)
        pts = [
            (cx + rx, cy, cz),
            (cx, cy, cz - rz),
            (cx - rx, cy, cz),
            (cx, cy, cz + rz),
        ]
        u0, u1 = uv_u
        v0, v1 = uv_v
        for k in range(4):
            p0, p1 = pts[k], pts[(k + 1) % 4]
            sh = 0.82 + 0.12 * (k % 2)
            c_up = (min(255, int(rgb[0] * sh * 1.08)), min(255, int(rgb[1] * sh * 1.08)), min(255, int(rgb[2] * sh * 1.08)))
            c_dn = (max(8, int(rgb[0] * sh * 0.72)), max(8, int(rgb[1] * sh * 0.72)), max(10, int(rgb[2] * sh * 0.72)))
            target_list.append((p0, p1, top, (u0, v1), (u1, v1), (0.5 * (u0 + u1), v0), c_up))
            target_list.append((p1, p0, bot, (u1, v0), (u0, v0), (0.5 * (u0 + u1), v1), c_dn))

    def _add_quad(self, target_list, a, b, c, d, uv0, uv1, uv2, uv3, rgb):
        target_list.append((a, b, c, uv0, uv1, uv2, rgb))
        target_list.append((a, c, d, uv0, uv2, uv3, rgb))

    def _add_box(self, target_list, cx, y0, y1, cz, hx, hz, rgb, uv_u=(0.04, 0.44), uv_v=(0.04, 0.44)):
        """Add an axis-aligned 3D box with top, front, back, left, and right faces."""
        self._add_box_beam(target_list, (cx - hx, 0.5 * (y0 + y1), cz), (cx + hx, 0.5 * (y0 + y1), cz), hz, 0.5 * (y1 - y0), rgb, uv_u, uv_v)
        u0, u1 = uv_u
        v0, v1 = uv_v
        c_side = (max(8, int(rgb[0] * 0.84)), max(8, int(rgb[1] * 0.84)), max(10, int(rgb[2] * 0.84)))
        # Cap left (-X) and right (+X) ends
        self._add_quad(
            target_list,
            (cx - hx, y0, cz - hz), (cx - hx, y0, cz + hz), (cx - hx, y1, cz + hz), (cx - hx, y1, cz - hz),
            (u0, v1), (u1, v1), (u1, v0), (u0, v0), c_side,
        )
        self._add_quad(
            target_list,
            (cx + hx, y0, cz + hz), (cx + hx, y0, cz - hz), (cx + hx, y1, cz - hz), (cx + hx, y1, cz + hz),
            (u0, v1), (u1, v1), (u1, v0), (u0, v0), c_side,
        )

    def _add_box_beam(self, target_list, p0, p1, half_w, half_h, rgb, uv_u=(0.04, 0.44), uv_v=(0.04, 0.42)):
        """Build a 3D volumetric stone, wood or wrought-iron beam/rib with outward normals."""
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

    def _add_pointed_arch(self, target_list, px, pz, nx, nz, spring_y, apex_y, half_w, half_h, rgb, n_seg=6, uv_v=(0.54, 0.78)):
        dx, dz = nx - px, nz - pz
        for side_dir in (0, 1):
            pts_curve = []
            for s in range(n_seg + 1):
                u = s / float(n_seg)
                t = 0.03 + 0.47 * u if side_dir == 0 else 0.97 - 0.47 * u
                y = spring_y + (apex_y - spring_y) * (math.sin(u * math.pi * 0.5) ** 0.78)
                pts_curve.append((px + dx * t, y, pz + dz * t))
            for s in range(n_seg):
                self._add_box_beam(target_list, pts_curve[s], pts_curve[s + 1], half_w, half_h, rgb, uv_v=uv_v)

    def _add_brazier_stand(self, bx, bz, stone_col=(36, 32, 48), bowl_col=(136, 106, 74), ember_col=(255, 148, 42)):
        self._add_prism_at(self.pillar_tris, bx, bz, -2.0, 0.02, 0.56, 0.45, stone_col, sides=8, uv_v=(0.54, 0.96))
        self._add_prism_at(self.pillar_tris, bx, bz, 0.02, 0.40, 0.45, 0.28, stone_col, sides=8, uv_v=(0.54, 0.80))
        self._add_prism_at(self.bell_tris, bx, bz, 0.40, 0.92, 0.16, 0.12, bowl_col, sides=8, uv_u=(0.0, 1.0), uv_v=(0.06, 0.34))
        self._add_prism_at(self.bell_tris, bx, bz, 0.92, 1.24, 0.15, 0.49, bowl_col, sides=10, uv_u=(0.0, 1.0), uv_v=(0.38, 0.74))
        self._add_prism_at(self.bell_tris, bx, bz, 1.24, 1.35, 0.49, 0.56, bowl_col, sides=10, uv_u=(0.0, 1.0), uv_v=(0.76, 0.96))
        n_em = 10
        top_em = (bx, 1.44, bz)
        for k in range(n_em):
            a0 = (k / float(n_em)) * math.pi * 2.0
            a1 = ((k + 1) / float(n_em)) * math.pi * 2.0
            p0 = (bx + math.cos(a0) * 0.43, 1.27, bz + math.sin(a0) * 0.43)
            p1 = (bx + math.cos(a1) * 0.43, 1.27, bz + math.sin(a1) * 0.43)
            self.ember_tris.append((p0, top_em, p1, (0.0, 0.0), (0.0, 0.0), (0.0, 0.0), ember_col))
        self.braziers.append((bx, 1.32, bz))

    # ------------------------------------------------------------------
    # Shared Radial Floor Deck & Stage-Themed Curb / Under-Cliff
    # ------------------------------------------------------------------
    def _build_floor(self):
        segs = 40
        R = self.radius
        r1 = R * 0.36
        r2 = R * 0.72

        floor_themes = {
            "saint_veronikas_belfry": ((46, 44, 56), (78, 62, 68), (52, 46, 62), (26, 22, 34), (192, 54, 66), (142, 116, 82)),
            "ossuary_catacombs":      ((52, 42, 32), (96, 78, 56), (68, 54, 38), (30, 22, 16), (212, 168, 86), (168, 134, 76)),
            "maelstrom_brigantine":   ((64, 48, 34), (92, 66, 44), (66, 48, 32), (28, 22, 18), (64, 212, 138), (154, 122, 74)),
            "weeping_necropolis":     ((44, 48, 46), (82, 86, 98), (58, 62, 74), (24, 28, 36), (196, 36, 58),  (148, 154, 168)),
            "astral_bastion":         ((84, 82, 92), (146, 142, 158), (112, 108, 126), (48, 44, 64), (156, 132, 232), (186, 182, 204)),
            "boreal_abbey":           ((78, 92, 108), (124, 146, 168), (88, 108, 132), (34, 46, 64), (72, 228, 186), (164, 204, 224)),
            "celestial_throne":       ((96, 98, 106), (168, 172, 184), (132, 136, 148), (64, 68, 82), (228, 184, 72), (196, 164, 92)),
            "sylvan_nave":            ((54, 64, 48), (88, 96, 78), (64, 72, 58), (28, 34, 24), (124, 206, 92), (158, 134, 78)),
            "obsidian_orangerie":     ((48, 54, 58), (74, 82, 90), (52, 58, 66), (22, 26, 32), (168, 82, 212), (112, 126, 138)),
            "tidewater_pier":         ((58, 52, 46), (88, 76, 64), (62, 54, 46), (26, 24, 22), (228, 162, 68), (146, 122, 84)),
        }
        f_base, lip_c, mid_c, bot_c, ring_a, ring_b = floor_themes.get(
            self.stage_id, floor_themes["saint_veronikas_belfry"]
        )
        is_floating = self.stage_id in ("astral_bastion", "celestial_throne")

        for i in range(segs):
            a0 = (i / float(segs)) * math.pi * 2.0
            a1 = ((i + 1) / float(segs)) * math.pi * 2.0
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)

            pc = (0.0, 0.0, 0.0)
            p10 = (c0 * r1, 0.0, s0 * r1)
            p11 = (c1 * r1, 0.0, s1 * r1)
            uvc = (0.5, 0.5)
            uv10 = (0.5 + c0 * 0.18, 0.5 + s0 * 0.18)
            uv11 = (0.5 + c1 * 0.18, 0.5 + s1 * 0.18)
            alt = 1.04 if (i % 2 == 0) else 0.94
            c_in = (int(f_base[0] * alt), int(f_base[1] * alt), int(f_base[2] * alt))
            self.floor_tris.append((pc, p11, p10, uvc, uv11, uv10, c_in))

            p20 = (c0 * r2, 0.0, s0 * r2)
            p21 = (c1 * r2, 0.0, s1 * r2)
            uv20 = (0.5 + c0 * 0.36, 0.5 + s0 * 0.36)
            uv21 = (0.5 + c1 * 0.36, 0.5 + s1 * 0.36)
            c_md = (int(f_base[0] * 0.86 * alt), int(f_base[1] * 0.86 * alt), int(f_base[2] * 0.86 * alt))
            self.floor_tris.append((p10, p11, p21, uv10, uv11, uv21, c_md))
            self.floor_tris.append((p10, p21, p20, uv10, uv21, uv20, c_md))

            p30 = (c0 * R, 0.0, s0 * R)
            p31 = (c1 * R, 0.0, s1 * R)
            uv30 = (0.5 + c0 * 0.50, 0.5 + s0 * 0.50)
            uv31 = (0.5 + c1 * 0.50, 0.5 + s1 * 0.50)
            c_out = (int(f_base[0] * 0.74 * alt), int(f_base[1] * 0.74 * alt), int(f_base[2] * 0.74 * alt))
            self.floor_tris.append((p20, p21, p31, uv20, uv21, uv31, c_out))
            self.floor_tris.append((p20, p31, p30, uv20, uv31, uv30, c_out))

            p_lip0 = (c0 * (R + 0.09), 0.055, s0 * (R + 0.09))
            p_lip1 = (c1 * (R + 0.09), 0.055, s1 * (R + 0.09))
            po0 = (c0 * (R + 0.28), -0.06, s0 * (R + 0.28))
            po1 = (c1 * (R + 0.28), -0.06, s1 * (R + 0.28))
            # Floating islands taper inward into a craggy inverted rock cone underneath!
            rad_bot = (R * (0.48 + 0.12 * math.sin(i * 1.7))) if is_floating else (R + 0.38)
            y_bot = -4.6 if is_floating else -3.8
            pb0 = (c0 * rad_bot, y_bot, s0 * rad_bot)
            pb1 = (c1 * rad_bot, y_bot, s1 * rad_bot)
            self.rim_tris.append((p30, p31, p_lip1, (0.04, 0.56), (0.44, 0.56), (0.44, 0.64), lip_c))
            self.rim_tris.append((p30, p_lip1, p_lip0, (0.04, 0.56), (0.44, 0.64), (0.04, 0.64), lip_c))
            self.rim_tris.append((p_lip0, p_lip1, po1, (0.04, 0.64), (0.44, 0.64), (0.44, 0.74), mid_c))
            self.rim_tris.append((p_lip0, po1, po0, (0.04, 0.64), (0.44, 0.74), (0.04, 0.74), mid_c))
            self.rim_tris.append((po0, po1, pb1, (0.02, 0.02), (0.46, 0.02), (0.46, 0.48), bot_c))
            self.rim_tris.append((po0, pb1, pb0, (0.02, 0.02), (0.46, 0.48), (0.02, 0.48), bot_c))

        for rr, col, npts in (
            (R * 0.965, ring_a, 40),
            (R * 0.925, ring_b, 40),
            (R * 0.72,  mid_c,  32),
            (R * 0.36,  ring_b, 28),
            (R * 0.21,  ring_a, 20),
        ):
            pts = [
                (math.cos(k * math.pi * 2.0 / npts) * rr, 0.016, math.sin(k * math.pi * 2.0 / npts) * rr)
                for k in range(npts)
            ]
            self.rune_rings.append((pts, col))

    # ------------------------------------------------------------------
    # STAGE 0: SAINT VERONIKA'S BELFRY (Refined Gothic Bell-Tower Courtyard)
    # ------------------------------------------------------------------
    def _build_cathedral_bell(self, cx, cz, y_top):
        bell_col = (158, 126, 84)
        rim_col = (192, 154, 98)
        iron_col = (72, 66, 74)
        self._add_box_beam(self.bell_tris, (cx - 2.9, y_top + 0.34, cz), (cx + 2.9, y_top + 0.34, cz), 0.22, 0.22, iron_col, uv_u=(0.05, 0.95), uv_v=(0.04, 0.20))
        self._add_box_beam(self.bell_tris, (cx - 0.85, y_top + 0.04, cz), (cx + 0.85, y_top + 0.04, cz), 0.26, 0.18, (112, 88, 64), uv_u=(0.10, 0.90), uv_v=(0.08, 0.24))
        for sx in (-0.42, 0.42):
            self._add_prism_at(self.bell_tris, cx + sx, cz, y_top - 0.16, y_top + 0.44, 0.065, 0.065, iron_col, sides=6, uv_u=(0.0, 1.0), uv_v=(0.02, 0.24))
        bell_rings = [
            (y_top - 0.06, y_top - 0.30, 0.28, 0.42, bell_col, (0.04, 0.18)),
            (y_top - 0.30, y_top - 0.82, 0.42, 0.56, bell_col, (0.18, 0.44)),
            (y_top - 0.82, y_top - 1.38, 0.56, 0.78, bell_col, (0.44, 0.72)),
            (y_top - 1.38, y_top - 1.72, 0.78, 1.06, rim_col,  (0.72, 0.92)),
            (y_top - 1.72, y_top - 1.86, 1.06, 1.12, rim_col,  (0.92, 0.99)),
        ]
        for y1, y0, r1, r0, col, uv_v in bell_rings:
            self._add_prism_at(self.bell_tris, cx, cz, y0, y1, r0, r1, col, sides=14, uv_u=(0.0, 1.0), uv_v=uv_v)
        self._add_prism_at(self.bell_tris, cx, cz, y_top - 2.08, y_top - 1.72, 0.15, 0.08, (118, 92, 62), sides=8, uv_u=(0.0, 1.0), uv_v=(0.75, 0.96))

    def _build_stage_belfry(self):
        dist = self.radius + 5.6
        pier_degs = [-125.0, -55.0, -14.0, 32.0, 74.0, 106.0, 148.0, -166.0]
        angles = [math.radians(d) for d in pier_degs]
        n_pillars = len(angles)
        rng_c = random.Random(777)

        for i in range(n_pillars):
            ang = angles[i]
            px, pz = math.cos(ang) * dist, math.sin(ang) * dist
            in_x, in_z = -math.cos(ang), -math.sin(ang)

            self._add_prism_at(self.pillar_tris, px, pz, -3.4, -0.55, 0.94, 0.82, (28, 25, 42), sides=8, uv_v=(0.54, 0.98))
            self._add_prism_at(self.pillar_tris, px, pz, -0.55, 0.44, 0.80, 0.56, (42, 38, 56), sides=8, uv_v=(0.54, 0.88))
            self._add_prism_at(self.pillar_tris, px, pz, 0.44, 7.65, 0.47, 0.43, (48, 44, 62), sides=8, uv_v=(0.02, 0.48))
            self._add_prism_at(self.pillar_tris, px, pz, 3.85, 4.20, 0.55, 0.55, (58, 52, 74), sides=8, uv_v=(0.54, 0.72))
            self._add_prism_at(self.pillar_tris, px, pz, 7.65, 8.30, 0.43, 0.74, (56, 50, 72), sides=8, uv_v=(0.54, 0.78))
            self._add_prism_at(self.pillar_tris, px, pz, 8.30, 8.64, 0.74, 0.54, (48, 42, 64), sides=8, uv_v=(0.54, 0.68))
            self._add_spire(px, 8.64, pz, 0.48, 4.2, (32, 28, 46), sides=4)

            # Exterior Gothic Flying Buttress strut bracing each pier
            bx_out, bz_out = math.cos(ang) * (dist + 2.4), math.sin(ang) * (dist + 2.4)
            self._add_prism_at(self.pillar_tris, bx_out, bz_out, -3.6, 5.2, 0.52, 0.42, (34, 30, 48), sides=6)
            self._add_spire(bx_out, 5.2, bz_out, 0.40, 2.2, (28, 24, 42), sides=4)
            self._add_box_beam(self.pillar_tris, (bx_out, 4.4, bz_out), (px, 6.8, pz), 0.18, 0.22, (46, 40, 60))

            if i in (0, 1, 2, 7):
                for ci, lat in enumerate((-0.26, 0.0, 0.24)):
                    tx_l, tz_l = -in_z * lat, in_x * lat
                    self.candles.append((px + in_x * 0.72 + tx_l, 0.54 + (ci % 2) * 0.14, pz + in_z * 0.72 + tz_l, rng_c.uniform(0.0, 6.28)))

            next_ang = angles[(i + 1) % n_pillars]
            nx, nz = math.cos(next_ang) * dist, math.sin(next_ang) * dist
            dx, dz = nx - px, nz - pz
            mx, mz = (px + nx) * 0.5, (pz + nz) * 0.5
            inv_l = 1.0 / max(1e-4, math.hypot(mx, mz))
            inx, inz = -mx * inv_l, -mz * inv_l

            is_moon_bay = (i == 0)
            is_glass_bay = (i in (1, 7, 2, 6))
            self._add_pointed_arch(
                self.pillar_tris, px, pz, nx, nz,
                6.22 if is_moon_bay else 5.58,
                9.48 if is_moon_bay else 8.48,
                0.26 if is_moon_bay else 0.22,
                0.24 if is_moon_bay else 0.20,
                (52, 46, 68),
            )
            if is_moon_bay:
                self._build_cathedral_bell(mx, mz, 9.20)

            if is_glass_bay:
                self._add_lancet_window_bay(px, pz, dx, dz, mx, mz, inx, inz, (36, 32, 48), (58, 52, 74), (216, 62, 88))
            else:
                self._add_balustrade_bay(px, pz, dx, dz, 8 if is_moon_bay else 5, (34, 30, 46), (52, 46, 68))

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

        b_rad = self.radius + 1.05
        for deg in (-136.0, -44.0, 44.0, 136.0):
            a = math.radians(deg)
            self._add_brazier_stand(math.cos(a) * b_rad, math.sin(a) * b_rad)

        self.god_rays = [
            ((-3.6, 8.8, -10.8), (-0.8, 8.8, -10.8), (1.8, 0.05, -2.0), (-2.6, 0.05, -2.0), (0.62, 0.70, 0.96, 0.14), 0.0),
            (( 0.4, 9.0, -10.8), ( 3.2, 9.0, -10.8), (5.2, 0.05, -1.5), ( 1.0, 0.05, -1.5), (0.66, 0.72, 0.98, 0.12), 1.6),
            ((-1.5, 9.2, -10.6), ( 1.4, 9.2, -10.6), (3.4, 0.05,  0.6), (-0.8, 0.05,  0.6), (0.70, 0.76, 1.00, 0.11), 3.1),
            ((-8.2, 6.2, -5.8), (-6.8, 6.2, -3.2), (-2.8, 0.05, -1.8), (-5.0, 0.05, -4.6), (0.86, 0.20, 0.34, 0.13), 0.8),
            (( 6.8, 6.2, -3.2), ( 8.2, 6.2, -5.8), ( 5.0, 0.05, -4.6), ( 2.8, 0.05, -1.8), (0.86, 0.20, 0.34, 0.13), 2.4),
        ]
        self.glass_pools = [
            (-4.2, -2.6, 2.85, (0.78, 0.14, 0.28, 0.19)),
            ( 4.2, -2.6, 2.85, (0.78, 0.14, 0.28, 0.19)),
            ( 0.0, -3.4, 3.60, (0.48, 0.58, 0.88, 0.17)),
        ]

    def _add_lancet_window_bay(self, px, pz, dx, dz, mx, mz, inx, inz, wall_col, trim_col, glass_col):
        w_a = (px + dx * 0.04, -1.8, pz + dz * 0.04)
        w_b = (px + dx * 0.96, -1.8, pz + dz * 0.96)
        w_c = (px + dx * 0.96, 1.38, pz + dz * 0.96)
        w_d = (px + dx * 0.04, 1.38, pz + dz * 0.04)
        self._add_quad(self.pillar_tris, w_a, w_b, w_c, w_d, (0.02, 0.98), (0.46, 0.98), (0.46, 0.52), (0.02, 0.52), wall_col)
        self._add_box_beam(
            self.pillar_tris,
            (px + dx * 0.04 + inx * 0.14, 1.38, pz + dz * 0.04 + inz * 0.14),
            (px + dx * 0.96 + inx * 0.14, 1.38, pz + dz * 0.96 + inz * 0.14),
            0.20, 0.14, trim_col, uv_v=(0.54, 0.72),
        )
        win_t0, win_t1 = 0.20, 0.80
        for j0, j1 in ((0.04, win_t0), (win_t1, 0.96)):
            ja = (px + dx * j0, 1.38, pz + dz * j0)
            jb = (px + dx * j1, 1.38, pz + dz * j1)
            jc = (px + dx * j1, 6.20, pz + dz * j1)
            jd = (px + dx * j0, 6.20, pz + dz * j0)
            self._add_quad(self.pillar_tris, ja, jb, jc, jd, (0.02, 0.48), (0.24, 0.48), (0.24, 0.02), (0.02, 0.02), wall_col)
        sp_l = (px + dx * 0.04, 6.18, pz + dz * 0.04)
        sp_r = (px + dx * 0.96, 6.18, pz + dz * 0.96)
        sp_wl = (px + dx * win_t0, 5.45, pz + dz * win_t0)
        sp_wr = (px + dx * win_t1, 5.45, pz + dz * win_t1)
        sp_top = (mx, 7.35, mz)
        self.pillar_tris.append((sp_l, sp_wl, sp_top, (0.02, 0.48), (0.22, 0.48), (0.44, 0.04), wall_col))
        self.pillar_tris.append((sp_wr, sp_r, sp_top, (0.26, 0.48), (0.46, 0.48), (0.04, 0.04), wall_col))

        rx_off, rz_off = -inx * 0.16, -inz * 0.16
        gl_l0 = (px + dx * win_t0 + rx_off, 1.42, pz + dz * win_t0 + rz_off)
        gl_r0 = (px + dx * win_t1 + rx_off, 1.42, pz + dz * win_t1 + rz_off)
        gl_l1 = (px + dx * win_t0 + rx_off, 5.48, pz + dz * win_t0 + rz_off)
        gl_r1 = (px + dx * win_t1 + rx_off, 5.48, pz + dz * win_t1 + rz_off)
        gl_lm = (px + dx * (win_t0 + 0.14) + rx_off, 6.62, pz + dz * (win_t0 + 0.14) + rz_off)
        gl_rm = (px + dx * (win_t1 - 0.14) + rx_off, 6.62, pz + dz * (win_t1 - 0.14) + rz_off)
        gl_apex = (mx + rx_off, 7.28, mz + rz_off)
        self._add_quad(self.glass_tris, gl_l0, gl_r0, gl_r1, gl_l1, (0.51, 0.98), (0.99, 0.98), (0.99, 0.34), (0.51, 0.34), glass_col)
        self._add_quad(self.glass_tris, gl_l1, gl_r1, gl_rm, gl_lm, (0.51, 0.34), (0.99, 0.34), (0.87, 0.12), (0.63, 0.12), glass_col)
        self.glass_tris.append((gl_lm, gl_rm, gl_apex, (0.63, 0.12), (0.87, 0.12), (0.75, 0.02), glass_col))
        self._add_box_beam(self.pillar_tris, gl_l1, gl_lm, 0.14, 0.14, trim_col, uv_v=(0.54, 0.72))
        self._add_box_beam(self.pillar_tris, gl_lm, gl_apex, 0.14, 0.14, trim_col, uv_v=(0.54, 0.72))
        self._add_box_beam(self.pillar_tris, gl_r1, gl_rm, 0.14, 0.14, trim_col, uv_v=(0.54, 0.72))
        self._add_box_beam(self.pillar_tris, gl_rm, gl_apex, 0.14, 0.14, trim_col, uv_v=(0.54, 0.72))

    def _add_balustrade_bay(self, px, pz, dx, dz, n_bal, wall_col, rail_col, target=None):
        tgt = self.pillar_tris if target is None else target
        p_a = (px + dx * 0.03, -1.6, pz + dz * 0.03)
        p_b = (px + dx * 0.97, -1.6, pz + dz * 0.97)
        p_c = (px + dx * 0.97, 0.56, pz + dz * 0.97)
        p_d = (px + dx * 0.03, 0.56, pz + dz * 0.03)
        self._add_quad(tgt, p_a, p_b, p_c, p_d, (0.02, 0.98), (0.46, 0.98), (0.46, 0.54), (0.02, 0.54), wall_col)
        self._add_box_beam(tgt, (px + dx * 0.03, 0.56, pz + dz * 0.03), (px + dx * 0.97, 0.56, pz + dz * 0.97), 0.18, 0.10, rail_col, uv_v=(0.54, 0.70))
        self._add_box_beam(tgt, (px + dx * 0.03, 1.24, pz + dz * 0.03), (px + dx * 0.97, 1.24, pz + dz * 0.97), 0.20, 0.11, rail_col, uv_v=(0.54, 0.70))
        for b_idx in range(1, n_bal):
            mk = 0.06 + 0.88 * (b_idx / float(n_bal))
            bx, bz = px + dx * mk, pz + dz * mk
            self._add_prism_at(tgt, bx, bz, 0.62, 1.18, 0.11, 0.085, rail_col, sides=6, uv_v=(0.54, 0.80))

    # ------------------------------------------------------------------
    # STAGE 1: CRYPT OF THE PALE OSSUARY (concept/new-stages.zip 1.png)
    # ------------------------------------------------------------------
    def _build_giant_skull(self, cx, cy, cz):
        """Sculpt the monumental 3D Ivory Cranium suspended above the ossuary reliquary altar."""
        ivory = (214, 196, 162)
        aged = (176, 154, 122)
        socket = (22, 16, 14)

        # Cranium dome (tiered 12-sided sculpted vault)
        cranium_rings = [
            (cy - 0.18, cy + 0.18, 0.92, 1.18, aged,  (0.35, 0.55)),
            (cy + 0.18, cy + 0.68, 1.18, 1.34, ivory, (0.20, 0.42)),
            (cy + 0.68, cy + 1.15, 1.34, 1.16, ivory, (0.08, 0.26)),
            (cy + 1.15, cy + 1.48, 1.16, 0.64, ivory, (0.02, 0.12)),
        ]
        for y0, y1, r0, r1, col, uv_v in cranium_rings:
            self._add_prism_at(self.bell_tris, cx, cz, y0, y1, r0, r1, col, sides=12, uv_u=(0.0, 1.0), uv_v=uv_v)

        # Brow ridge + cheekbones + upper maxilla + lower mandible jaw
        self._add_box(self.bell_tris, cx, cy + 0.12, cy + 0.36, cz + 0.96, 1.06, 0.34, ivory)
        for sx in (-0.72, 0.72):
            self._add_box(self.bell_tris, cx + sx, cy - 0.38, cy + 0.14, cz + 0.88, 0.32, 0.32, aged)
        # Deep recessed orbital eye sockets & nasal cavity
        for sx in (-0.42, 0.42):
            self._add_prism_at(self.pillar_tris, cx + sx, cz + 1.12, cy - 0.24, cy + 0.12, 0.28, 0.26, socket, sides=8)
        self._add_spire(cx, cy - 0.52, cz + 1.14, 0.18, 0.36, socket, sides=3, target_list=self.pillar_tris)

        # Upper & lower sculpted teeth row + heavy jawbone
        self._add_box(self.bell_tris, cx, cy - 0.74, cy - 0.36, cz + 0.82, 0.76, 0.42, ivory)
        for ti in range(-3, 4):
            tx = cx + ti * 0.18
            self._add_prism_at(self.bell_tris, tx, cz + 1.12, cy - 0.96, cy - 0.68, 0.065, 0.055, (232, 220, 194), sides=6)
        self._add_box(self.bell_tris, cx, cy - 1.32, cy - 0.94, cz + 0.72, 0.68, 0.44, aged)

    def _build_stage_ossuary(self):
        dist = self.radius + 4.8
        pier_degs = [-122.0, -58.0, -18.0, 26.0, 68.0, 112.0, 154.0, -162.0]
        angles = [math.radians(d) for d in pier_degs]
        n_p = len(angles)
        rng = random.Random(101)

        # 1. 8 Carved Bone-and-Filigree Crypt Columns + Cross-Ribbed Subterranean Groin Vault Ceiling!
        for i, ang in enumerate(angles):
            px, pz = math.cos(ang) * dist, math.sin(ang) * dist
            in_x, in_z = -math.cos(ang), -math.sin(ang)
            self._add_prism_at(self.pillar_tris, px, pz, -3.0, 0.55, 0.95, 0.72, (58, 46, 34), sides=10, uv_v=(0.54, 0.96))
            self._add_prism_at(self.pillar_tris, px, pz, 0.55, 6.80, 0.56, 0.52, (86, 68, 50), sides=10, uv_v=(0.04, 0.48))
            self._add_prism_at(self.pillar_tris, px, pz, 6.80, 7.65, 0.52, 0.88, (104, 82, 60), sides=10, uv_v=(0.54, 0.78))

            # Abundant flickering tallow pillar candles clustered around every crypt column base!
            for ci in range(4):
                ca = ang + (ci - 1.5) * 0.22
                cr = 0.78 + (ci % 2) * 0.18
                cx_c, cz_c = px + in_x * cr + math.sin(ca) * 0.25, pz + in_z * cr + math.cos(ca) * 0.25
                ch = 0.38 + (ci % 3) * 0.16
                self._add_prism_at(self.bell_tris, cx_c, cz_c, 0.02, ch, 0.075, 0.070, (226, 208, 168), sides=6)
                self.candles.append((cx_c, ch, cz_c, rng.uniform(0.0, 6.28)))

            nx, nz = math.cos(angles[(i + 1) % n_p]) * dist, math.sin(angles[(i + 1) % n_p]) * dist
            dx, dz = nx - px, nz - pz
            mx, mz = 0.5 * (px + nx), 0.5 * (pz + nz)
            inv_l = 1.0 / max(1e-4, math.hypot(mx, mz))
            inx, inz = -mx * inv_l, -mz * inv_l

            self._add_pointed_arch(self.pillar_tris, px, pz, nx, nz, 5.6, 8.8, 0.26, 0.24, (78, 62, 46))
            # Diagonal subterranean groin-vault ceiling ribs converging toward high central vault boss
            self._add_pointed_arch(self.pillar_tris, px, pz, -px * 0.35, -pz * 0.35, 6.8, 11.4, 0.20, 0.18, (64, 50, 36), n_seg=5)

            if i in (1, 7, 2, 6):
                self._add_lancet_window_bay(px, pz, dx, dz, mx, mz, inx, inz, (54, 42, 32), (82, 66, 48), (232, 174, 78))

        # 2. Stepped Rear Reliquary Altar + Ceremonial Bone Spears/Greatswords + Colossal Ivory Skull!
        az = -9.4
        self._add_box(self.pillar_tris, 0.0, -0.2, 0.36, az, 3.4, 1.65, (68, 54, 40))
        self._add_box(self.pillar_tris, 0.0, 0.36, 0.72, az - 0.15, 2.8, 1.30, (82, 66, 48))
        # Ornate carved stone sarcophagus altar table + golden mensa slab
        self._add_box(self.pillar_tris, 0.0, 0.72, 2.25, az - 0.25, 2.15, 0.85, (96, 78, 58), uv_v=(0.54, 0.94))
        self._add_box(self.bell_tris, 0.0, 2.25, 2.48, az - 0.25, 2.38, 1.02, (186, 152, 96))

        # Crossed & slanted ceremonial bone halberds/spears & ritual candlesticks on the altar
        for sx, tilt in ((-1.55, -0.36), (-1.10, -0.18), (1.10, 0.18), (1.55, 0.36)):
            self._add_box_beam(self.bell_tris, (sx, 2.40, az - 0.25), (sx + tilt * 2.2, 5.45, az - 0.35), 0.055, 0.055, (206, 188, 152))
            self._add_spire(sx + tilt * 2.2, 5.45, az - 0.35, 0.12, 0.55, (224, 192, 118), sides=4, target_list=self.bell_tris)

        for sx in (-1.75, -1.35, -0.85, 0.85, 1.35, 1.75):
            ch = 2.88 + abs(sx) * 0.14
            self._add_prism_at(self.bell_tris, sx, az + 0.35, 2.48, ch, 0.065, 0.060, (236, 218, 178), sides=6)
            self.candles.append((sx, ch, az + 0.35, rng.uniform(0.0, 6.28)))

        self._build_giant_skull(0.0, 4.35, az - 0.35)

        b_rad = self.radius + 1.05
        for deg in (-136.0, -44.0, 44.0, 136.0):
            a = math.radians(deg)
            self._add_brazier_stand(math.cos(a) * b_rad, math.sin(a) * b_rad, (58, 46, 34), (168, 136, 82), (255, 178, 52))

        self.god_rays = [
            ((-2.8, 8.8, -10.2), (2.8, 8.8, -10.2), (3.8, 0.05, -1.2), (-3.8, 0.05, -1.2), (0.94, 0.74, 0.38, 0.13), 0.0),
            ((-7.8, 6.4, -5.2), (-6.2, 6.4, -2.8), (-2.2, 0.05, -1.5), (-4.6, 0.05, -4.2), (0.96, 0.68, 0.28, 0.12), 1.4),
            (( 6.2, 6.4, -2.8), ( 7.8, 6.4, -5.2), ( 4.6, 0.05, -4.2), ( 2.2, 0.05, -1.5), (0.96, 0.68, 0.28, 0.12), 2.8),
        ]
        self.glass_pools = [
            ( 0.0, -2.6, 3.80, (0.94, 0.68, 0.26, 0.20)),
            (-4.0, -2.2, 2.60, (0.92, 0.62, 0.22, 0.17)),
            ( 4.0, -2.2, 2.60, (0.92, 0.62, 0.22, 0.17)),
        ]

    # ------------------------------------------------------------------
    # STAGE 2: THE PHANTASM BRIGANTINE (concept/new-stages.zip 2.png)
    # ------------------------------------------------------------------
    def _build_ships_helm_and_mast(self):
        """Sculpt the 8-spoked wooden Ship's Helm Wheel, Binnacle, Green Storm Lanterns, Mainmast & Billowing Sails."""
        wood_dk = (78, 54, 34)
        wood_lt = (118, 84, 54)
        brass = (176, 148, 86)
        sail_col = (188, 174, 148)

        # Raised quarterdeck binnacle & steering stand at (0, 0..-7.6)
        hz = -7.4
        self._add_box(self.pillar_tris, 0.0, -0.2, 0.35, hz, 3.2, 1.45, wood_dk)
        self._add_box(self.pillar_tris, 0.0, 0.35, 1.35, hz + 0.25, 0.55, 0.42, wood_lt)

        # Sculpted 8-Spoked Ship's Helm Wheel centered at (0, 1.75, hz + 0.72)
        wy, wz = 1.78, hz + 0.72
        self._add_prism_at(self.bell_tris, 0.0, wz, wy - 0.18, wy + 0.18, 0.22, 0.22, brass, sides=8)
        n_spokes = 12
        r_in, r_out = 0.82, 1.02
        for k in range(n_spokes):
            a0 = (k / float(n_spokes)) * math.tau
            a1 = ((k + 1) / float(n_spokes)) * math.tau
            x0, y0 = math.cos(a0), math.sin(a0)
            x1, y1 = math.cos(a1), math.sin(a1)
            self._add_box_beam(
                self.bell_tris,
                (x0 * r_in, wy + y0 * r_in, wz),
                (x1 * r_in, wy + y1 * r_in, wz),
                0.08, 0.09, wood_lt,
            )
            if k % 2 == 0:
                # Spoke + outer turned handle peg
                self._add_box_beam(
                    self.bell_tris,
                    (0.0, wy, wz),
                    (x0 * (r_out + 0.26), wy + y0 * (r_out + 0.26), wz),
                    0.045, 0.045, brass if k % 4 == 0 else wood_lt,
                )

        # Twin Eerie Emerald-Green Storm Lanterns flanking the Helm Wheel!
        for sx in (-1.95, 1.95):
            lx, lz = sx, hz + 0.45
            self._add_prism_at(self.pillar_tris, lx, lz, 0.35, 0.72, 0.32, 0.24, (44, 48, 52), sides=8)
            self._add_prism_at(self.glass_tris, lx, lz, 0.72, 1.42, 0.22, 0.26, (52, 242, 146), sides=8, uv_u=(0.52, 0.96), uv_v=(0.18, 0.82))
            self._add_prism_at(self.pillar_tris, lx, lz, 1.42, 1.68, 0.28, 0.10, (44, 48, 52), sides=8)
            self._add_octahedron(self.ember_tris, lx, 1.06, lz, 0.16, 0.24, 0.16, (72, 255, 164))
            self.braziers.append((lx, 1.15, lz))

        # Towering Wooden Mainmast & Crow's Nest at (0, -9.8)
        mz = -9.8
        self._add_prism_at(self.pillar_tris, 0.0, mz, -2.5, 12.6, 0.46, 0.32, wood_dk, sides=10)
        self._add_prism_at(self.pillar_tris, 0.0, mz, 7.6, 8.2, 0.95, 1.12, wood_lt, sides=10)

        # Upper & Lower Horizontal Yardarms + Billowing 3D Square-Rigged Canvas Sails!
        for y_top, y_bot, half_span, belly_z in (
            (7.35, 3.35, 5.4, 1.25),
            (11.6, 8.15, 4.4, 0.95),
        ):
            self._add_box_beam(self.pillar_tris, (-half_span - 0.4, y_top, mz), (half_span + 0.4, y_top, mz), 0.16, 0.16, wood_dk)
            # 3D wind-bellied segmented square sail with tattered battle-scarred lower hem
            nx_seg, ny_seg = 10, 4
            for ix in range(nx_seg):
                u0, u1 = ix / float(nx_seg), (ix + 1) / float(nx_seg)
                x0 = -half_span + u0 * (2.0 * half_span)
                x1 = -half_span + u1 * (2.0 * half_span)
                for iy in range(ny_seg):
                    v0, v1 = iy / float(ny_seg), (iy + 1) / float(ny_seg)
                    # Tattered notch on right-center of lower sail matching 2.png!
                    if iy == ny_seg - 1 and ix in (6, 7):
                        continue
                    ya = y_top - v0 * (y_top - y_bot)
                    yb = y_top - v1 * (y_top - y_bot)
                    za0 = mz + math.sin(v0 * math.pi) * math.cos((u0 - 0.5) * 1.4) * belly_z
                    za1 = mz + math.sin(v0 * math.pi) * math.cos((u1 - 0.5) * 1.4) * belly_z
                    zb1 = mz + math.sin(v1 * math.pi) * math.cos((u1 - 0.5) * 1.4) * belly_z
                    zb0 = mz + math.sin(v1 * math.pi) * math.cos((u0 - 0.5) * 1.4) * belly_z
                    sh = 0.88 + 0.12 * math.sin(v0 * math.pi)
                    sc = (int(sail_col[0] * sh), int(sail_col[1] * sh), int(sail_col[2] * sh))
                    self._add_quad(
                        self.bell_tris,
                        (x0, yb, zb0), (x1, yb, zb1), (x1, ya, za1), (x0, ya, za0),
                        (u0, v1), (u1, v1), (u1, v0), (u0, v0), sc,
                    )

        # Taut Diagonal Rigging Shrouds & Stays
        for sx in (-6.4, -4.8, 4.8, 6.4):
            self._add_box_beam(self.pillar_tris, (sx, 0.9, -4.5), (sx * 0.15, 7.6, mz), 0.04, 0.04, (54, 46, 38))

    def _build_stage_brigantine(self):
        R = self.radius
        # Curved Ship Gunwale Bulwark Railings & Turned Wooden Balusters around the deck perimeter
        n_seg = 24
        for i in range(n_seg):
            a0 = (i / float(n_seg)) * math.tau
            a1 = ((i + 1) / float(n_seg)) * math.tau
            # Leave front camera view slightly lower so deck is framed cleanly
            if 0.22 * math.pi < (a0 % math.tau) < 0.78 * math.pi:
                continue
            r_bul = R + 0.55
            px, pz = math.cos(a0) * r_bul, math.sin(a0) * r_bul
            nx, nz = math.cos(a1) * r_bul, math.sin(a1) * r_bul
            self._add_balustrade_bay(px, pz, nx - px, nz - pz, 4, (74, 50, 32), (108, 76, 48))

        # Stacked wooden cargo crates & barrels along the port and starboard deck edges
        for cx, cz, hx, hz, h in (
            (-5.4, -3.6, 0.55, 0.48, 0.78),
            (-5.8, -2.4, 0.45, 0.45, 0.58),
            ( 5.4, -3.6, 0.58, 0.48, 0.82),
            ( 5.7, -2.3, 0.44, 0.44, 0.56),
        ):
            self._add_box(self.pillar_tris, cx, 0.0, h, cz, hx, hz, (96, 68, 42))

        # Two additional green ghostly deck lanterns on port & starboard bulwarks
        for deg in (-142.0, -38.0):
            a = math.radians(deg)
            bx, bz = math.cos(a) * (R + 0.95), math.sin(a) * (R + 0.95)
            self._add_brazier_stand(bx, bz, (64, 46, 32), (48, 92, 74), (64, 255, 156))

        self._build_ships_helm_and_mast()

        self.god_rays = [
            ((-4.8, 9.5, -10.5), (-1.4, 9.5, -10.5), (-0.4, 0.05, -1.5), (-4.2, 0.05, -1.5), (0.52, 0.88, 0.96, 0.13), 0.0),
            (( 1.2, 9.2, -10.5), ( 4.6, 9.2, -10.5), ( 4.2, 0.05, -1.5), ( 0.6, 0.05, -1.5), (0.34, 0.92, 0.68, 0.12), 1.8),
        ]
        self.glass_pools = [
            (-1.95, -5.2, 2.6, (0.20, 0.94, 0.56, 0.22)),
            ( 1.95, -5.2, 2.6, (0.20, 0.94, 0.56, 0.22)),
            ( 0.0,  -1.2, 3.2, (0.38, 0.72, 0.82, 0.16)),
        ]

    # ------------------------------------------------------------------
    # STAGE 3: GARDEN OF WEEPING SERAPHS (concept/new-stages.zip 3.png)
    # ------------------------------------------------------------------
    def _build_weeping_angel_statue(self, cx, cz, yaw_inward):
        """Sculpt a monumental Carved Marble Winged Weeping/Praying Angel Statue on a stepped plinth."""
        marble = (188, 194, 208)
        marble_sh = (146, 152, 168)
        plinth_c = (96, 102, 116)

        # Tiered Gothic stone pedestal plinth (Y = -1.2 .. 1.65)
        self._add_box(self.pillar_tris, cx, -1.2, 0.45, cz, 1.35, 1.35, plinth_c)
        self._add_box(self.pillar_tris, cx, 0.45, 1.52, cz, 1.05, 1.05, (118, 124, 138))
        self._add_box(self.pillar_tris, cx, 1.52, 1.72, cz, 1.18, 1.18, marble_sh)

        # Draped pleated marble robe skirt & torso (Y = 1.72 .. 4.45)
        self._add_prism_at(self.bell_tris, cx, cz, 1.72, 3.15, 0.72, 0.46, marble, sides=10, uv_u=(0.0, 1.0), uv_v=(0.55, 0.95))
        self._add_prism_at(self.bell_tris, cx, cz, 3.15, 4.28, 0.44, 0.52, marble, sides=10, uv_u=(0.0, 1.0), uv_v=(0.25, 0.55))
        # Bowed marble head & halo wreath (Y = 4.28 .. 4.95)
        self._add_prism_at(self.bell_tris, cx, cz + 0.08, 4.28, 4.82, 0.28, 0.30, marble, sides=10, uv_u=(0.0, 1.0), uv_v=(0.05, 0.25))
        self._add_prism_at(self.bell_tris, cx, cz + 0.08, 4.82, 4.96, 0.32, 0.18, (212, 218, 232), sides=10)

        # Folded praying forearms clasped over chest
        fx, fz = math.sin(yaw_inward) * 0.42, math.cos(yaw_inward) * 0.42
        self._add_box_beam(self.bell_tris, (cx - 0.48, 3.95, cz), (cx + fx, 3.65, cz + fz), 0.14, 0.14, marble)
        self._add_box_beam(self.bell_tris, (cx + 0.48, 3.95, cz), (cx + fx, 3.65, cz + fz), 0.14, 0.14, marble)

        # Sweeping Multi-Feathered 3D Marble Angel Wings!
        for side in (-1, 1):
            wx0, wy0, wz0 = cx + side * 0.36, 3.95, cz - 0.18
            for fi in range(6):
                t = fi / 5.0
                span_x = cx + side * (1.85 + 0.55 * math.sin(t * 2.2))
                span_y = 5.65 - t * 2.15
                span_z = cz - 0.55 - t * 0.25
                self._add_box_beam(
                    self.bell_tris,
                    (wx0, wy0 - t * 0.35, wz0),
                    (span_x, span_y, span_z),
                    0.12, 0.16, marble if fi % 2 == 0 else marble_sh,
                )

    def _build_stage_necropolis(self):
        # 1. Twin Monumental Winged Weeping Angel Statues framing the crimson cemetery aisle!
        self._build_weeping_angel_statue(-4.6, -8.6, 0.35)
        self._build_weeping_angel_statue( 4.6, -8.6, -0.35)

        # 2. Overarching Twisted Thorny Wrought-Iron Archway at Rear Center framing the Full Moon!
        az = -10.2
        iron_col = (38, 42, 52)
        self._add_prism_at(self.pillar_tris, -3.5, az, -1.8, 4.2, 0.28, 0.24, iron_col, sides=8)
        self._add_prism_at(self.pillar_tris,  3.5, az, -1.8, 4.2, 0.28, 0.24, iron_col, sides=8)
        n_arch = 14
        for s in range(n_arch):
            u0 = s / float(n_arch)
            u1 = (s + 1) / float(n_arch)
            a0 = math.pi * (1.0 - u0)
            a1 = math.pi * (1.0 - u1)
            p0 = (math.cos(a0) * 3.5, 4.2 + math.sin(a0) * 3.8, az)
            p1 = (math.cos(a1) * 3.5, 4.2 + math.sin(a1) * 3.8, az)
            self._add_box_beam(self.pillar_tris, p0, p1, 0.18, 0.18, iron_col)
            # Radiating 3D iron thorns along the arch ring (matching 3.png bottom-right!)
            mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
            rx, ry = math.cos(a0), math.sin(a0)
            for dir_s in (-1.0, 1.0):
                tip = (mx + rx * 0.72 * dir_s, my + ry * 0.72 * dir_s, az + (0.22 if s % 2 == 0 else -0.22))
                self._add_box_beam(self.spire_tris, (mx, my, az), tip, 0.045, 0.045, (28, 30, 40))

        # 3. Symmetrical Rows of Sculpted 3D Gothic Headstones, Celtic Crosses & Urns + Wrought-Iron Fence
        for side in (-1, 1):
            for idx, (dist_x, z_pos, h_stone) in enumerate((
                (6.8, -5.8, 1.65),
                (7.4, -3.8, 1.85),
                (7.6, -1.6, 1.55),
                (7.2,  0.6, 1.75),
                (8.6, -6.8, 2.05),
                (9.0, -4.6, 1.70),
                (9.2, -2.4, 1.90),
            )):
                gx = side * dist_x
                st_c = (88, 94, 108) if idx % 2 == 0 else (72, 78, 92)
                self._add_box(self.pillar_tris, gx, -0.4, 0.22, z_pos, 0.52, 0.28, (62, 66, 78))
                self._add_box(self.pillar_tris, gx, 0.22, h_stone, z_pos, 0.42, 0.16, st_c)
                self._add_spire(gx, h_stone, z_pos, 0.40, 0.42, st_c, sides=4, target_list=self.pillar_tris)
                if idx % 3 == 0:
                    # Crossbar for Celtic/Gothic cross monument
                    self._add_box(self.pillar_tris, gx, h_stone + 0.12, h_stone + 0.32, z_pos, 0.56, 0.12, st_c)

        # Wrought-iron cemetery fence along the rear perimeter
        for sx in (-8.5, -3.5, 3.5, 8.5):
            if abs(sx) > 4.0:
                self._add_box_beam(self.pillar_tris, (sx, 1.85, az), (sx * 0.42, 1.85, az), 0.08, 0.08, iron_col)
                for p_i in range(6):
                    fx = sx + (sx * 0.42 - sx) * (p_i / 5.0)
                    self._add_prism_at(self.pillar_tris, fx, az, -0.5, 2.25, 0.045, 0.035, iron_col, sides=4)

        b_rad = self.radius + 1.05
        for deg in (-136.0, -44.0, 44.0, 136.0):
            a = math.radians(deg)
            self._add_brazier_stand(math.cos(a) * b_rad, math.sin(a) * b_rad, (74, 80, 94), (112, 118, 134), (238, 64, 96))

        self.god_rays = [
            ((-2.8, 9.2, -10.5), (2.8, 9.2, -10.5), (2.6, 0.05, 1.2), (-2.6, 0.05, 1.2), (0.76, 0.84, 1.00, 0.15), 0.0),
            ((-5.6, 7.8, -9.2), (-3.2, 7.8, -9.2), (-1.8, 0.05, -2.0), (-4.8, 0.05, -2.0), (0.68, 0.76, 0.96, 0.12), 1.7),
            (( 3.2, 7.8, -9.2), ( 5.6, 7.8, -9.2), ( 4.8, 0.05, -2.0), ( 1.8, 0.05, -2.0), (0.68, 0.76, 0.96, 0.12), 3.1),
        ]
        self.glass_pools = [
            ( 0.0, -2.2, 3.60, (0.86, 0.16, 0.30, 0.20)),
            (-4.2, -4.8, 2.60, (0.66, 0.76, 0.96, 0.18)),
            ( 4.2, -4.8, 2.60, (0.66, 0.76, 0.96, 0.18)),
        ]

    # ------------------------------------------------------------------
    # STAGE 4: BASTION OF THE CRACKED MOON (concept/new-stages.zip 4.png)
    # ------------------------------------------------------------------
    def _build_stage_astral(self):
        R = self.radius
        stone_lt = (176, 172, 188)
        stone_md = (138, 134, 152)

        # 1. Classical Carved White-Limestone Balustrade Railings & Corner Pedestals around the rim
        n_bays = 16
        for i in range(n_bays):
            a0 = (i / float(n_bays)) * math.tau
            a1 = ((i + 1) / float(n_bays)) * math.tau
            deg_m = math.degrees(0.5 * (a0 + a1)) % 360.0
            # Open causeways at rear (-112°, -68°) and front camera opening
            if (60.0 < deg_m < 120.0) or (240.0 < deg_m < 300.0):
                continue
            r_b = R + 0.35
            px, pz = math.cos(a0) * r_b, math.sin(a0) * r_b
            nx, nz = math.cos(a1) * r_b, math.sin(a1) * r_b
            self._add_balustrade_bay(px, pz, nx - px, nz - pz, 5, stone_md, stone_lt, target=self.bell_tris)

        # 2. Twin Grand Descending Stone Staircases & Bridged Causeways (matching 4.png bottom-left!)
        for sx in (-2.45, 2.45):
            for step in range(8):
                sy0 = -0.15 - step * 0.34
                sy1 = sy0 + 0.34
                sz = -R - 0.4 - step * 0.68
                self._add_box(self.pillar_tris, sx, sy0 - 0.8, sy1, sz, 1.15, 0.36, stone_lt)
            # Stepped staircase cheek-walls / stringers
            self._add_box_beam(self.bell_tris, (sx - 1.18, 0.65, -R - 0.2), (sx - 1.18, -2.2, -R - 5.8), 0.18, 0.26, stone_lt)
            self._add_box_beam(self.bell_tris, (sx + 1.18, 0.65, -R - 0.2), (sx + 1.18, -2.2, -R - 5.8), 0.18, 0.26, stone_lt)

        # 3. Ruined Gothic Tracery Archways & Fractured Obelisk Pillars on Left & Right Flanks
        for side in (-1, 1):
            ax1, az1 = side * 6.8, -6.2
            ax2, az2 = side * 8.4, -3.2
            self._add_prism_at(self.pillar_tris, ax1, az1, -2.2, 6.8, 0.56, 0.46, stone_lt, sides=8)
            self._add_prism_at(self.pillar_tris, ax2, az2, -2.2, 5.4, 0.52, 0.42, stone_md, sides=8)
            self._add_pointed_arch(self.pillar_tris, ax1, az1, ax2, az2, 4.4, 7.2, 0.24, 0.22, stone_lt)
            self._add_spire(ax1, 6.8, az1, 0.44, 2.4, stone_lt, sides=4)

        # 4. 12 Zero-Gravity Orbiting Astral Rock Monoliths & Crystal Shards in the Cosmic Abyss!
        for deg, dist_m, ym, rx, ry, rz in (
            (-148.0, 12.5, 4.8, 0.65, 1.25, 0.55),
            (-126.0, 15.0, 7.2, 0.50, 0.95, 0.48),
            (-54.0,  15.0, 6.8, 0.55, 1.10, 0.50),
            (-32.0,  12.5, 4.4, 0.68, 1.30, 0.58),
            (-165.0, 10.8, 2.6, 0.42, 0.85, 0.40),
            (-15.0,  10.8, 2.8, 0.45, 0.88, 0.42),
            (-105.0, 16.5, 8.4, 0.38, 0.72, 0.36),
            (-75.0,  16.5, 8.0, 0.36, 0.70, 0.35),
        ):
            a = math.radians(deg)
            self._add_octahedron(self.spire_tris, math.cos(a) * dist_m, ym, math.sin(a) * dist_m, rx, ry, rz, (158, 152, 184))

        b_rad = self.radius + 1.05
        for deg in (-138.0, -42.0, 42.0, 138.0):
            a = math.radians(deg)
            self._add_brazier_stand(math.cos(a) * b_rad, math.sin(a) * b_rad, stone_md, stone_lt, (168, 132, 255))

        self.god_rays = [
            ((-4.2, 9.5, -11.0), (-0.6, 9.5, -11.0), (1.4, 0.05, -1.2), (-3.2, 0.05, -1.2), (0.82, 0.80, 0.98, 0.14), 0.0),
            (( 1.2, 9.5, -11.0), ( 4.8, 9.5, -11.0), (4.6, 0.05, -1.5), ( 0.8, 0.05, -1.5), (0.68, 0.56, 0.98, 0.13), 1.9),
        ]
        self.glass_pools = [
            ( 0.0, -2.4, 3.8, (0.76, 0.72, 0.96, 0.19)),
            (-3.8, -2.8, 2.6, (0.62, 0.48, 0.94, 0.17)),
            ( 3.8, -2.8, 2.6, (0.62, 0.48, 0.94, 0.17)),
        ]

    # ------------------------------------------------------------------
    # STAGE 5: FROSTFIRE ABBEY RUINS (concept/new-stages.zip 5.png)
    # ------------------------------------------------------------------
    def _build_stage_boreal(self):
        dist = self.radius + 5.2
        pier_degs = [-124.0, -56.0, -18.0, 26.0, 68.0, 112.0, 154.0, -162.0]
        angles = [math.radians(d) for d in pier_degs]
        n_p = len(angles)
        stone_ice = (108, 128, 152)
        snow_cap = (206, 224, 242)

        # 1. Ruined High-Gothic Abbey Arcade, Snow-Capped Turret Buttresses & Grand Rear Rose/Lancet Window!
        for i, ang in enumerate(angles):
            px, pz = math.cos(ang) * dist, math.sin(ang) * dist
            self._add_prism_at(self.pillar_tris, px, pz, -3.2, 0.65, 0.92, 0.74, (78, 96, 118), sides=8)
            self._add_prism_at(self.pillar_tris, px, pz, 0.65, 7.80, 0.54, 0.48, stone_ice, sides=8)
            self._add_prism_at(self.pillar_tris, px, pz, 7.80, 8.50, 0.48, 0.76, snow_cap, sides=8)
            self._add_spire(px, 8.50, pz, 0.56, 4.4, (148, 174, 198), sides=6)

            nx, nz = math.cos(angles[(i + 1) % n_p]) * dist, math.sin(angles[(i + 1) % n_p]) * dist
            dx, dz = nx - px, nz - pz
            mx, mz = 0.5 * (px + nx), 0.5 * (pz + nz)
            inv_l = 1.0 / max(1e-4, math.hypot(mx, mz))
            inx, inz = -mx * inv_l, -mz * inv_l

            is_rear = (i == 0)
            self._add_pointed_arch(
                self.pillar_tris, px, pz, nx, nz,
                6.0 if is_rear else 5.2,
                10.2 if is_rear else 8.2,
                0.28 if is_rear else 0.22,
                0.26 if is_rear else 0.20,
                stone_ice,
            )
            if is_rear or i in (1, 7):
                self._add_lancet_window_bay(
                    px, pz, dx, dz, mx, mz, inx, inz,
                    (82, 102, 126), snow_cap,
                    (78, 238, 186) if is_rear else (168, 96, 236),
                )
            else:
                self._add_balustrade_bay(px, pz, dx, dz, 5, (76, 94, 116), snow_cap)

        # 2. Sculpted Frost-Covered Boulders & Snowdrifts around the outer perimeter (matching 5.png!)
        for deg, r_b, rx, ry, rz in (
            (-148.0, self.radius + 1.4, 0.85, 0.55, 0.68),
            (-112.0, self.radius + 1.8, 0.72, 0.48, 0.62),
            (-68.0,  self.radius + 1.8, 0.76, 0.52, 0.64),
            (-32.0,  self.radius + 1.4, 0.88, 0.58, 0.70),
            ( 158.0, self.radius + 1.5, 0.68, 0.44, 0.58),
            ( 22.0,  self.radius + 1.5, 0.70, 0.46, 0.58),
        ):
            a = math.radians(deg)
            self._add_octahedron(self.bell_tris, math.cos(a) * r_b, 0.18, math.sin(a) * r_b, rx, ry, rz, snow_cap)

        b_rad = self.radius + 1.05
        for deg in (-136.0, -44.0, 44.0, 136.0):
            a = math.radians(deg)
            self._add_brazier_stand(math.cos(a) * b_rad, math.sin(a) * b_rad, stone_ice, snow_cap, (64, 248, 196))

        # Emerald-green & violet-magenta Aurora Borealis shafts!
        self.god_rays = [
            ((-4.2, 9.8, -10.8), (-0.8, 9.8, -10.8), (1.2, 0.05, -1.6), (-3.4, 0.05, -1.6), (0.28, 0.96, 0.72, 0.15), 0.0),
            (( 0.6, 9.8, -10.8), ( 4.0, 9.8, -10.8), (4.4, 0.05, -1.4), ( 0.4, 0.05, -1.4), (0.76, 0.38, 0.96, 0.14), 1.6),
            ((-1.8, 10.0, -10.5), (1.8, 10.0, -10.5), (2.2, 0.05,  0.8), (-2.2, 0.05,  0.8), (0.36, 0.92, 0.84, 0.12), 3.0),
        ]
        self.glass_pools = [
            ( 0.0, -3.0, 3.8, (0.24, 0.94, 0.72, 0.21)),
            (-4.0, -2.4, 2.8, (0.72, 0.34, 0.94, 0.18)),
            ( 4.0, -2.4, 2.8, (0.72, 0.34, 0.94, 0.18)),
        ]

    # ------------------------------------------------------------------
    # STAGE 6: THRONE OF THE DUAL CROWNS (concept/new-stages.zip 6.webp)
    # ------------------------------------------------------------------
    def _build_royal_crown(self, cx, cy, cz):
        """Sculpt a gleaming 24k Gold & Ruby Royal Crown resting on a throne armrest."""
        gold = (242, 198, 74)
        ruby = (248, 42, 68)
        self._add_prism_at(self.bell_tris, cx, cz, cy, cy + 0.22, 0.34, 0.38, gold, sides=10, uv_u=(0.0, 1.0), uv_v=(0.5, 0.9))
        for k in range(6):
            a = (k / 6.0) * math.tau
            px, pz = cx + math.cos(a) * 0.35, cz + math.sin(a) * 0.35
            self._add_spire(px, cy + 0.20, pz, 0.09, 0.26, gold, sides=4, target_list=self.bell_tris)
            self._add_octahedron(self.ember_tris, px, cy + 0.11, pz, 0.05, 0.06, 0.05, ruby)

    def _build_stage_throne(self):
        marble = (212, 216, 226)
        marble_dk = (164, 168, 182)
        chain_c = (52, 56, 66)
        tz = -8.6

        # 1. Stepped Octagonal Marble Dais + Monumental High-Backed Gothic Marble Throne!
        self._add_prism_at(self.pillar_tris, 0.0, tz, -0.4, 0.32, 3.4, 3.1, marble_dk, sides=8)
        self._add_prism_at(self.pillar_tris, 0.0, tz, 0.32, 0.68, 2.7, 2.5, marble, sides=8)
        self._add_prism_at(self.pillar_tris, 0.0, tz, 0.68, 1.02, 2.1, 1.95, marble, sides=8)

        # Throne Seat & Armrest Pillars
        self._add_box(self.pillar_tris, 0.0, 1.02, 2.05, tz + 0.25, 1.45, 0.95, marble_dk)
        for sx in (-1.42, 1.42):
            self._add_box(self.pillar_tris, sx, 1.02, 3.05, tz + 0.35, 0.38, 1.05, marble)
            # Heavy wrought-iron hanging chains draped down front & sides of armrest & backrest pillars!
            for cy_link in range(8):
                ly = 1.15 + cy_link * 0.22
                self._add_prism_at(self.bell_tris, sx, tz + 1.44, ly, ly + 0.16, 0.08, 0.08, chain_c, sides=6)
            for cy_link in range(14):
                ly = 3.10 + cy_link * 0.28
                self._add_prism_at(self.bell_tris, sx, tz - 0.15, ly, ly + 0.20, 0.085, 0.085, chain_c, sides=6)
            # Sculpted Golden Royal Crown resting on each armrest (matching 6.webp!)
            self._build_royal_crown(sx, 3.05, tz + 0.72)

        # Towering Gothic Throne Backrest, Pointed Gable Pediment & Twin Spire Finials
        self._add_box(self.pillar_tris, 0.0, 2.05, 6.85, tz - 0.45, 1.55, 0.36, marble)
        self._add_spire(0.0, 6.85, tz - 0.45, 1.65, 2.15, marble, sides=4, target_list=self.pillar_tris)
        for sx in (-1.42, 1.42):
            self._add_prism_at(self.pillar_tris, sx, tz - 0.45, 3.05, 7.45, 0.28, 0.24, marble_dk, sides=8)
            self._add_spire(sx, 7.45, tz - 0.45, 0.28, 1.65, marble, sides=4)

        # 2. Curved Colonnade of Fluted Classical/Gothic Marble Columns & Broken Pillars + Entablature
        dist = self.radius + 4.8
        col_degs = [-142.0, -118.0, -96.0, -84.0, -62.0, -38.0, 152.0, 28.0]
        for idx, deg in enumerate(col_degs):
            a = math.radians(deg)
            px, pz = math.cos(a) * dist, math.sin(a) * dist
            # Outer columns broken at dramatic heights, rear colonnade topped by architrave lintel
            h_top = 8.4 if -122.0 <= deg <= -58.0 else (3.6 + (idx % 3) * 1.4)
            self._add_prism_at(self.pillar_tris, px, pz, -2.6, 0.45, 0.72, 0.56, marble_dk, sides=10)
            self._add_prism_at(self.pillar_tris, px, pz, 0.45, h_top, 0.46, 0.42, marble, sides=12)
            self._add_prism_at(self.pillar_tris, px, pz, h_top, h_top + 0.48, 0.42, 0.66, marble, sides=10)

        # 3. 10 Levitating Fractured Marble Monolith Shards suspended in mid-air!
        for deg, r_m, ym, rx, ry, rz in (
            (-130.0, dist - 0.4, 4.2, 0.38, 0.75, 0.34),
            (-106.0, dist - 0.4, 5.4, 0.34, 0.68, 0.32),
            (-74.0,  dist - 0.4, 5.2, 0.36, 0.70, 0.32),
            (-50.0,  dist - 0.4, 4.0, 0.40, 0.78, 0.35),
            (-156.0, dist + 1.8, 6.2, 0.55, 1.15, 0.48),
            (-24.0,  dist + 1.8, 6.0, 0.55, 1.15, 0.48),
        ):
            a = math.radians(deg)
            self._add_octahedron(self.spire_tris, math.cos(a) * r_m, ym, math.sin(a) * r_m, rx, ry, rz, marble)

        b_rad = self.radius + 1.05
        for deg in (-136.0, -44.0, 44.0, 136.0):
            a = math.radians(deg)
            self._add_brazier_stand(math.cos(a) * b_rad, math.sin(a) * b_rad, marble_dk, (218, 178, 68), (255, 212, 82))

        self.god_rays = [
            ((-4.6, 10.2, -10.8), (-1.2, 10.2, -10.8), (-0.8, 0.05, -1.8), (-4.4, 0.05, -1.8), (0.94, 0.96, 1.00, 0.15), 0.0),
            (( 1.2, 10.2, -10.8), ( 4.6, 10.2, -10.8), ( 4.4, 0.05, -1.8), ( 0.8, 0.05, -1.8), (0.94, 0.96, 1.00, 0.15), 1.5),
            ((-1.8, 10.5, -10.2), ( 1.8, 10.5, -10.2), ( 2.0, 0.05,  0.5), (-2.0, 0.05,  0.5), (1.00, 0.92, 0.68, 0.13), 2.9),
        ]
        self.glass_pools = [
            ( 0.0, -3.2, 3.8, (1.00, 0.88, 0.48, 0.20)),
            (-3.6, -2.4, 2.6, (0.86, 0.90, 1.00, 0.17)),
            ( 3.6, -2.4, 2.6, (0.86, 0.90, 1.00, 0.17)),
        ]

    # ------------------------------------------------------------------
    # STAGE 7: SANCTUARY OF THE WORLD-BOUGH (concept/new-stages.zip 7.webp)
    # ------------------------------------------------------------------
    def _build_stage_sylvan(self):
        bark_dk = (78, 56, 38)
        bark_lt = (108, 78, 52)
        pew_wood = (92, 62, 38)
        leaf_col = (58, 128, 52)
        stone_col = (84, 92, 78)
        rng = random.Random(707)

        # 1. Colossal Living World-Tree Trunk & Recessed Candlelit Reliquary Altar Niche at Rear!
        tz = -9.6
        self._add_box(self.pillar_tris, 0.0, -0.2, 0.48, tz + 1.2, 3.2, 1.4, stone_col)
        self._add_box(self.pillar_tris, 0.0, 0.48, 1.85, tz + 0.9, 1.85, 0.78, (102, 110, 96))
        # Tapered gnarled World-Tree trunk rising to cathedral vault
        self._add_prism_at(self.bell_tris, 0.0, tz, -1.5, 2.8, 2.65, 2.10, bark_dk, sides=12, uv_u=(0.0, 1.0), uv_v=(0.5, 1.0))
        self._add_prism_at(self.bell_tris, 0.0, tz, 2.8, 7.2, 2.10, 1.68, bark_lt, sides=12, uv_u=(0.0, 1.0), uv_v=(0.1, 0.5))
        self._add_prism_at(self.bell_tris, 0.0, tz, 7.2, 12.2, 1.68, 1.95, bark_dk, sides=12, uv_u=(0.0, 1.0), uv_v=(0.0, 0.4))

        # Luminous Golden-Amber Gothic Reliquary Niche carved into the World-Tree trunk above the altar!
        self._add_quad(
            self.glass_tris,
            (-0.85, 1.90, tz + 1.92), (0.85, 1.90, tz + 1.92), (0.72, 4.45, tz + 1.82), (-0.72, 4.45, tz + 1.82),
            (0.52, 0.96), (0.98, 0.96), (0.92, 0.22), (0.58, 0.22), (242, 186, 84),
        )
        for sx in (-1.25, -0.75, -0.35, 0.0, 0.35, 0.75, 1.25):
            self.candles.append((sx, 1.92, tz + 1.45, rng.uniform(0.0, 6.28)))

        # 8 Massive Gnarled 3D Tree Roots cascading over the altar and snaking around the mossy floor!
        for deg_off, r_end, spread_x in (
            (-0.65, 6.4, -4.6), (-0.38, 6.2, -2.8), (-0.15, 6.1, -1.2),
            ( 0.15, 6.1,  1.2), ( 0.38, 6.2,  2.8), ( 0.65, 6.4,  4.6),
            (-0.95, 7.2, -6.2), ( 0.95, 7.2,  6.2),
        ):
            p0 = (spread_x * 0.35, 3.4, tz + 1.2)
            p1 = (spread_x * 0.72, 1.15, tz + 2.8)
            p2 = (spread_x * 1.05, 0.18, -r_end * 0.55)
            self._add_box_beam(self.bell_tris, p0, p1, 0.32, 0.28, bark_lt)
            self._add_box_beam(self.bell_tris, p1, p2, 0.24, 0.18, bark_dk)

        # 6 Spreading Overhead World-Tree Canopy Branches & Emerald Foliage Clusters!
        for bx_end, by_end, bz_end in (
            (-5.8, 10.4, -4.5), (-3.2, 11.2, -2.0), (0.0, 11.6, -1.5),
            ( 3.2, 11.2, -2.0), ( 5.8, 10.4, -4.5), (0.0, 10.8, -6.2),
        ):
            self._add_box_beam(self.bell_tris, (0.0, 7.8, tz), (bx_end, by_end, bz_end), 0.34, 0.30, bark_dk)
            self._add_octahedron(self.spire_tris, bx_end, by_end + 0.35, bz_end, 1.65, 0.75, 1.45, leaf_col)

        # 2. Carved Wooden Cathedral Choir Pews on Left & Right Flanks (matching 7.webp!)
        for side in (-1, 1):
            for row_i, pz_pew in enumerate((-4.8, -3.1, -1.4)):
                px_pew = side * (self.radius + 1.45)
                self._add_box(self.bell_tris, px_pew, 0.0, 0.52, pz_pew, 1.15, 0.32, pew_wood)
                self._add_box(self.bell_tris, px_pew + side * 0.22, 0.52, 1.18, pz_pew, 1.15, 0.10, pew_wood)

        # 3. Flanking Gothic Cathedral Nave Piers & Stained-Glass Clerestory Lancets
        dist = self.radius + 5.4
        pier_degs = [-132.0, -48.0, -16.0, 24.0, 156.0, -164.0]
        angles = [math.radians(d) for d in pier_degs]
        for i, ang in enumerate(angles):
            px, pz = math.cos(ang) * dist, math.sin(ang) * dist
            self._add_prism_at(self.pillar_tris, px, pz, -2.5, 8.2, 0.58, 0.48, stone_col, sides=8)
            nx, nz = math.cos(angles[(i + 1) % len(angles)]) * dist, math.sin(angles[(i + 1) % len(angles)]) * dist
            if i in (1, 4):
                dx, dz = nx - px, nz - pz
                mx, mz = 0.5 * (px + nx), 0.5 * (pz + nz)
                inv_l = 1.0 / max(1e-4, math.hypot(mx, mz))
                self._add_lancet_window_bay(px, pz, dx, dz, mx, mz, -mx * inv_l, -mz * inv_l, stone_col, (108, 116, 102), (124, 224, 108))

        b_rad = self.radius + 1.05
        for deg in (-136.0, -44.0, 44.0, 136.0):
            a = math.radians(deg)
            self._add_brazier_stand(math.cos(a) * b_rad, math.sin(a) * b_rad, stone_col, bark_lt, (255, 186, 62))

        self.god_rays = [
            ((-3.6, 10.2, -8.8), (-0.4, 10.2, -8.8), (1.6, 0.05, -1.2), (-2.4, 0.05, -1.2), (0.72, 0.94, 0.52, 0.15), 0.0),
            (( 0.4, 10.2, -8.8), ( 3.6, 10.2, -8.8), (4.2, 0.05, -1.0), ( 0.6, 0.05, -1.0), (0.94, 0.86, 0.48, 0.14), 1.7),
        ]
        self.glass_pools = [
            ( 0.0, -2.6, 3.8, (0.68, 0.90, 0.44, 0.20)),
            (-3.8, -2.2, 2.6, (0.94, 0.74, 0.28, 0.18)),
            ( 3.8, -2.2, 2.6, (0.94, 0.74, 0.28, 0.18)),
        ]

    # ------------------------------------------------------------------
    # STAGE 8: THE OBSIDIAN ORANGERIE (concept/new-stages.zip 8.webp)
    # ------------------------------------------------------------------
    def _build_black_rose_cluster(self, cx, cz, seed_i):
        """Sculpt a cluster of 3D Velvet Black Roses on thorny emerald stems."""
        rose_in = (28, 14, 38)
        rose_out = (68, 28, 78)
        stem_c = (32, 72, 42)
        for k in range(3):
            ox = math.cos(seed_i * 2.1 + k * 2.09) * 0.36
            oz = math.sin(seed_i * 1.7 + k * 2.09) * 0.36
            h = 0.68 + (k % 2) * 0.22
            self._add_prism_at(self.pillar_tris, cx + ox, cz + oz, 0.05, h, 0.04, 0.035, stem_c, sides=5)
            # Multi-layered velvet black-rose blossom cup
            self._add_prism_at(self.bell_tris, cx + ox, cz + oz, h - 0.04, h + 0.16, 0.08, 0.26, rose_out, sides=7, uv_u=(0.0, 1.0), uv_v=(0.2, 0.8))
            self._add_prism_at(self.bell_tris, cx + ox, cz + oz, h + 0.04, h + 0.22, 0.05, 0.15, rose_in, sides=6, uv_u=(0.0, 1.0), uv_v=(0.2, 0.8))

    def _build_stage_orangerie(self):
        dist = self.radius + 4.8
        iron_c = (44, 52, 62)
        iron_lt = (68, 78, 92)
        n_ribs = 10
        angles = [math.radians(-165.0 + i * (210.0 / (n_ribs - 1))) for i in range(n_ribs)]

        # 1. Victorian Wrought-Iron Conservatory Columns, Pointed Arch Ribs & Ribbed Glass Dome!
        apex_dome = (0.0, 11.8, -2.2)
        for i, ang in enumerate(angles):
            px, pz = math.cos(ang) * dist, math.sin(ang) * dist
            self._add_prism_at(self.pillar_tris, px, pz, -2.0, 6.4, 0.34, 0.28, iron_c, sides=8)
            self._add_prism_at(self.pillar_tris, px, pz, 6.4, 6.8, 0.28, 0.44, iron_lt, sides=8)

            # Curved conservatory dome rib arching from column capital to central glass cupola!
            p_prev = (px, 6.6, pz)
            for s in range(1, 6):
                u = s / 5.0
                rx = px * (1.0 - u) + apex_dome[0] * u
                rz = pz * (1.0 - u) + apex_dome[2] * u
                ry = 6.6 + (apex_dome[1] - 6.6) * math.sin(u * math.pi * 0.5)
                p_cur = (rx, ry, rz)
                self._add_box_beam(self.spire_tris, p_prev, p_cur, 0.12, 0.12, iron_c)
                p_prev = p_cur

            if i < n_ribs - 1:
                nx, nz = math.cos(angles[i + 1]) * dist, math.sin(angles[i + 1]) * dist
                dx, dz = nx - px, nz - pz
                mx, mz = 0.5 * (px + nx), 0.5 * (pz + nz)
                inv_l = 1.0 / max(1e-4, math.hypot(mx, mz))
                self._add_pointed_arch(self.pillar_tris, px, pz, nx, nz, 5.2, 7.4, 0.16, 0.16, iron_lt)
                # Cracked stained-glass conservatory sidelight bays on flanks
                if i in (0, 1, 2, 6, 7, 8):
                    gl_col = (168, 92, 224) if i % 2 == 0 else (72, 196, 184)
                    self._add_lancet_window_bay(px, pz, dx, dz, mx, mz, -mx * inv_l, -mz * inv_l, iron_c, iron_lt, gl_col)
                else:
                    self._add_balustrade_bay(px, pz, dx, dz, 5, iron_c, iron_lt)

                # Horizontal dome purlin rings connecting adjacent ribs
                for u_ring in (0.28, 0.56, 0.82):
                    ry = 6.6 + (apex_dome[1] - 6.6) * math.sin(u_ring * math.pi * 0.5)
                    self._add_box_beam(
                        self.spire_tris,
                        (px * (1.0 - u_ring), ry, pz * (1.0 - u_ring) + apex_dome[2] * u_ring),
                        (nx * (1.0 - u_ring), ry, nz * (1.0 - u_ring) + apex_dome[2] * u_ring),
                        0.08, 0.08, iron_c,
                    )

        # 2. Hanging Warm Amber Wrought-Iron Conservatory Lanterns!
        for deg in (-144.0, -112.0, -68.0, -36.0):
            a = math.radians(deg)
            lx, lz = math.cos(a) * (self.radius + 1.8), math.sin(a) * (self.radius + 1.8)
            self._add_box_beam(self.pillar_tris, (lx, 7.2, lz), (lx, 4.6, lz), 0.04, 0.04, iron_c)
            self._add_prism_at(self.bell_tris, lx, lz, 4.35, 4.62, 0.28, 0.08, iron_c, sides=6)
            self._add_prism_at(self.ember_tris, lx, lz, 3.85, 4.35, 0.18, 0.24, (255, 186, 72), sides=6)
            self._add_prism_at(self.bell_tris, lx, lz, 3.68, 3.85, 0.06, 0.18, iron_c, sides=6)

        # 3. Lush Perimeter Planter Beds of Sculpted 3D Velvet Black Roses!
        for k in range(14):
            deg = -160.0 + k * (140.0 / 13.0)
            a = math.radians(deg)
            rx_b = math.cos(a) * (self.radius + 0.72)
            rz_b = math.sin(a) * (self.radius + 0.72)
            self._build_black_rose_cluster(rx_b, rz_b, k)

        b_rad = self.radius + 1.05
        for deg in (-136.0, -44.0, 44.0, 136.0):
            a = math.radians(deg)
            self._add_brazier_stand(math.cos(a) * b_rad, math.sin(a) * b_rad, iron_c, iron_lt, (255, 174, 58))

        self.god_rays = [
            ((-3.2, 9.8, -9.2), (1.8, 9.8, -9.2), (2.8, 0.05, -0.8), (-2.6, 0.05, -0.8), (0.76, 0.84, 0.96, 0.14), 0.0),
            ((-7.4, 6.2, -5.2), (-5.8, 6.2, -2.8), (-2.2, 0.05, -1.6), (-4.4, 0.05, -4.0), (0.68, 0.34, 0.92, 0.13), 1.6),
            (( 5.8, 6.2, -2.8), ( 7.4, 6.2, -5.2), ( 4.4, 0.05, -4.0), ( 2.2, 0.05, -1.6), (0.34, 0.84, 0.78, 0.13), 3.0),
        ]
        self.glass_pools = [
            ( 0.0, -2.4, 3.6, (0.72, 0.80, 0.94, 0.18)),
            (-3.8, -2.6, 2.7, (0.68, 0.32, 0.90, 0.18)),
            ( 3.8, -2.6, 2.7, (0.96, 0.68, 0.24, 0.18)),
        ]

    # ------------------------------------------------------------------
    # STAGE 9: CHARON'S TIDEWATER PIER (concept/new-stages.zip 9.webp)
    # ------------------------------------------------------------------
    def _build_ferry_rowboat(self, cx, cy, cz, yaw):
        """Sculpt a 3D wooden Venetian/Gothic ferryman skiff moored in the dark tidewater."""
        hull_dk = (68, 48, 34)
        hull_lt = (106, 76, 52)
        c, s = math.cos(yaw), math.sin(yaw)

        def rot(lx, ly, lz):
            return (cx + lx * c - lz * s, cy + ly, cz + lx * s + lz * c)

        # Pointed bow & stern prows + curved midship gunwales + wooden thwarts
        bow = rot(0.0, 0.75, -2.35)
        stern = rot(0.0, 0.68, 2.35)
        keel_f = rot(0.0, -0.35, -1.75)
        keel_b = rot(0.0, -0.35, 1.75)
        for side in (-1, 1):
            mid_top = rot(side * 0.78, 0.38, 0.0)
            mid_bot = rot(side * 0.52, -0.32, 0.0)
            self.bell_tris.append((bow, mid_top, keel_f, (0.1, 0.1), (0.5, 0.2), (0.2, 0.9), hull_lt))
            self.bell_tris.append((keel_f, mid_top, mid_bot, (0.2, 0.9), (0.5, 0.2), (0.5, 0.9), hull_dk))
            self.bell_tris.append((stern, keel_b, mid_top, (0.9, 0.1), (0.8, 0.9), (0.5, 0.2), hull_lt))
            self.bell_tris.append((keel_b, mid_bot, mid_top, (0.8, 0.9), (0.5, 0.9), (0.5, 0.2), hull_dk))
        for z_th in (-0.85, 0.0, 0.85):
            self._add_box_beam(self.bell_tris, rot(-0.68, 0.26, z_th), rot(0.68, 0.26, z_th), 0.14, 0.06, hull_lt)

    def _build_stage_pier(self):
        R = self.radius
        wood_post = (72, 58, 46)
        wood_rail = (98, 80, 64)
        iron_lamp = (42, 46, 54)

        # 1. Heavy Timber Dock Pilings, Cross-Braces & Rear Wooden Jetty Causeway leading toward the Island Cathedral!
        for step in range(7):
            jz = -R - 0.8 - step * 1.35
            self._add_box(self.pillar_tris, 0.0, -0.15, 0.04, jz, 2.25, 0.64, wood_rail)
            for sx in (-2.15, 2.15):
                self._add_prism_at(self.pillar_tris, sx, jz, -3.8, 1.15, 0.22, 0.20, wood_post, sides=6)
            if step < 6:
                for sx in (-2.15, 2.15):
                    self._add_box_beam(self.pillar_tris, (sx, 0.95, jz), (sx, 0.95, jz - 1.35), 0.09, 0.09, wood_rail)

        # Perimeter Timber Pilings & Guardrails around the main pier platform
        n_posts = 16
        for i in range(n_posts):
            deg = -165.0 + i * (210.0 / (n_posts - 1))
            if -108.0 < deg < -72.0:
                continue
            a = math.radians(deg)
            px, pz = math.cos(a) * (R + 0.32), math.sin(a) * (R + 0.32)
            self._add_prism_at(self.pillar_tris, px, pz, -3.8, 1.18, 0.24, 0.21, wood_post, sides=6)
            if i < n_posts - 1:
                ndeg = -165.0 + (i + 1) * (210.0 / (n_posts - 1))
                if not (-108.0 < ndeg < -72.0):
                    na = math.radians(ndeg)
                    nx, nz = math.cos(na) * (R + 0.32), math.sin(na) * (R + 0.32)
                    self._add_box_beam(self.pillar_tris, (px, 0.98, pz), (nx, 0.98, nz), 0.09, 0.09, wood_rail)
                    self._add_box_beam(self.pillar_tris, (px, 0.48, pz), (nx, 0.48, nz), 0.07, 0.07, wood_post)

        # 2. 4 Moored 3D Wooden Venetian/Gothic Ferry Skiffs floating in the Tidewater!
        self._build_ferry_rowboat(-7.8, -0.85, -5.2, 0.32)
        self._build_ferry_rowboat(-8.4, -0.85, -1.2, 0.14)
        self._build_ferry_rowboat( 7.8, -0.85, -5.2, -0.32)
        self._build_ferry_rowboat( 8.4, -0.85, -1.2, -0.14)

        # 3. Coastal Winged Angel Monuments & Tilted Weathered Headstones on the Rocky Shore Flanks!
        self._build_weeping_angel_statue(-6.6, -8.2, 0.45)
        self._build_weeping_angel_statue( 6.6, -8.2, -0.45)
        for sx, sz in ((-5.2, -7.2), (-4.4, -8.8), (4.4, -8.8), (5.2, -7.2)):
            self._add_box(self.pillar_tris, sx, -0.5, 1.45, sz, 0.38, 0.15, (84, 88, 96))

        # 4. Wrought-Iron Pier Lamp Posts with Warm Glowing Amber Glass Lanterns!
        for lx, lz in ((-2.35, -R - 1.2), (2.35, -R - 1.2), (-R - 0.65, -3.2), (R + 0.65, -3.2)):
            self._add_prism_at(self.pillar_tris, lx, lz, -0.2, 3.65, 0.12, 0.09, iron_lamp, sides=6)
            self._add_box_beam(self.pillar_tris, (lx, 3.55, lz), (lx * 0.88, 3.55, lz), 0.06, 0.06, iron_lamp)
            hx = lx * 0.88
            self._add_prism_at(self.ember_tris, hx, lz, 2.95, 3.45, 0.16, 0.22, (255, 182, 68), sides=6)
            self.braziers.append((hx, 2.95, lz))

        self.god_rays = [
            ((-3.4, 9.2, -10.8), (3.4, 9.2, -10.8), (2.8, 0.05, -0.6), (-2.8, 0.05, -0.6), (0.94, 0.86, 0.64, 0.14), 0.0),
            ((-6.2, 7.6, -8.8), (-3.6, 7.6, -8.8), (-2.0, 0.05, -2.2), (-4.8, 0.05, -2.2), (0.78, 0.82, 0.92, 0.11), 1.8),
        ]
        self.glass_pools = [
            ( 0.0, -2.8, 3.8, (0.96, 0.80, 0.42, 0.20)),
            (-2.35, -5.4, 2.6, (0.98, 0.68, 0.24, 0.20)),
            ( 2.35, -5.4, 2.6, (0.98, 0.68, 0.24, 0.20)),
        ]

    # ------------------------------------------------------------------
    # Stage-Aware Weather & Atmospheric Particle System
    # ------------------------------------------------------------------
    def _init_particles(self):
        rng = random.Random(2026 + self.stage_spec.get("concept", 0) * 37)
        wcfg = self.stage_spec["weather"]
        n_embers = wcfg.get("ember_count", 36)
        n_petals = wcfg.get("petal_count", 22)
        n_rain = wcfg.get("rain_count", 72)

        for i in range(n_embers):
            if self.braziers and i < 24:
                bx, by, bz = self.braziers[i % len(self.braziers)]
                ex = bx + rng.uniform(-0.32, 0.32)
                ez = bz + rng.uniform(-0.32, 0.32)
                ey = by + rng.uniform(0.0, 4.8)
                b_idx = i % len(self.braziers)
            else:
                a = rng.uniform(0.0, math.pi * 2.0)
                rr = rng.uniform(1.6, self.radius + 3.5)
                ex, ey, ez = math.cos(a) * rr, rng.uniform(0.3, 5.6), math.sin(a) * rr
                b_idx = -1
            self.embers.append([
                ex, ey, ez,
                rng.uniform(-0.22, 0.22),
                rng.uniform(0.45, 1.25),
                rng.uniform(-0.22, 0.22),
                rng.uniform(0.0, 6.28),
                rng.uniform(0.70, 1.45),
                b_idx,
            ])

        for _ in range(n_petals):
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

        is_snow = (self.stage_id == "boreal_abbey")
        for _ in range(n_rain):
            self.rain_drops.append([
                rng.uniform(-9.5, 9.5),
                rng.uniform(0.2, 8.8),
                rng.uniform(-9.5, 6.5),
                rng.uniform(2.4, 4.2) if is_snow else rng.uniform(11.5, 15.8),
                rng.uniform(0.10, 0.18) if is_snow else rng.uniform(0.32, 0.58),
            ])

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
                e[1] = 1.32 if (e[8] >= 0 and e[8] < len(self.braziers)) else 0.25
                if 0 <= e[8] < len(self.braziers):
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

        wind_x = 0.55 if self.stage_id == "boreal_abbey" else 1.45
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
