"""Cinematic Stage Dressing — Queen's Battleground v0.00.0.10 (Stages Refinement Pass).

Senior CG / Level-Design expansion for all 10 arenas. Called once per Arena3D.set_stage()
AFTER the base builder and BEFORE particle init, so new braziers/candles feed the
live flame + ember + 4-light rig systems automatically.

Design language (Quake 3 / Unreal Tournament / Harry Potter: Chamber of Secrets /
Heretic-Hexen adapted to high-detail low-poly, OpenGL 1.1, Intel 4-series safe):
  * Foreground framing silhouettes at screen edges (anamorphic depth cue)
  * Overhead closures (arches / branches / rigging / dome ribs) to finish the top of frame
  * Layered depth: near props -> mid arena -> hero landmark -> far-far skyline silhouettes
  * One enlarged hero landmark beat per stage + perimeter storytelling props
  * All geometry uses Arena3D low-poly helpers (prisms, boxes, beams, spires,
    octahedrons, quads) — no new render paths, full GL1.1 + Software compatibility.
  * Deterministic (fixed Random seeds), finite vertices, outward CCW winding preserved.
  * Keeps 480p readability: large silhouettes, high contrast, clear center stage.

Counts are tuned so every stage keeps a unique (pillar,bell,spire,glass) fingerprint
required by tests/test_stages.py.
"""
import math
import random


# ----------------------------------------------------------------------
# Small shared helpers (operate on an Arena3D instance)
# ----------------------------------------------------------------------

def _hanging_chain(arena, target, cx, top_y, cz, links, link_h=0.22, rad=0.075, rgb=(52, 50, 60)):
    for li in range(links):
        ly = top_y - li * link_h
        arena._add_prism_at(target, cx, cz, ly - link_h * 0.55, ly + link_h * 0.55,
                            rad, rad, rgb, sides=6)


def _rubble_pile(arena, target, cx, cz, seed, n=4, base_col=(52, 48, 62), spread=0.9, y0=0.0):
    rng = random.Random(seed)
    for i in range(n):
        ox = rng.uniform(-spread, spread)
        oz = rng.uniform(-spread, spread)
        rx = rng.uniform(0.22, 0.55)
        ry = rng.uniform(0.16, 0.38)
        rz = rng.uniform(0.22, 0.55)
        sh = rng.uniform(0.75, 1.1)
        col = (min(255, int(base_col[0] * sh)), min(255, int(base_col[1] * sh)), min(255, int(base_col[2] * sh)))
        arena._add_octahedron(target, cx + ox, y0 + ry * 0.55, cz + oz, rx, ry, rz, col)


def _overhead_arch_span(arena, target, x0, z0, x1, z1, spring_y, apex_y, half_w, half_h, rgb):
    """A single cinematic arch spanning across the top of frame (7 segments)."""
    n_seg = 7
    pts = []
    for s in range(n_seg + 1):
        u = s / float(n_seg)
        x = x0 + (x1 - x0) * u
        z = z0 + (z1 - z0) * u
        y = spring_y + (apex_y - spring_y) * math.sin(u * math.pi) ** 0.85
        pts.append((x, y, z))
    for s in range(n_seg):
        arena._add_box_beam(target, pts[s], pts[s + 1], half_w, half_h, rgb)


def _tattered_banner(arena, cx, top_y, cz, w, h, rgb, wave_phase=0.0, target_attr="pillar_tris"):
    """Vertical hanging banner with torn lower hem (3 segments, slight wave)."""
    target = getattr(arena, target_attr)
    n_seg = 3
    for iy in range(n_seg):
        v0 = iy / float(n_seg)
        v1 = (iy + 1) / float(n_seg)
        y_a = top_y - v0 * h
        y_b = top_y - v1 * h
        # skip outer corners on last row for swallow-tail tear
        for ix in range(2):
            if iy == n_seg - 1 and ix == 1 and (int(cx * 10) % 2 == 0):
                continue
            u0 = ix / 2.0
            u1 = (ix + 1) / 2.0
            x0 = cx - w * 0.5 + u0 * w + math.sin(wave_phase + v0 * 3.0) * 0.06
            x1 = cx - w * 0.5 + u1 * w + math.sin(wave_phase + v1 * 3.0) * 0.06
            sh = 0.9 + 0.1 * math.sin(wave_phase + iy)
            col = (min(255, int(rgb[0] * sh)), min(255, int(rgb[1] * sh)), min(255, int(rgb[2] * sh)))
            arena._add_quad(target, (x0, y_b, cz), (x1, y_b, cz), (x1, y_a, cz), (x0, y_a, cz),
                            (u0, v1), (u1, v1), (u1, v0), (u0, v0), col)


def _dead_tree(arena, cx, cz, base_y, height, rgb_bark, spread=1.6, seed=1):
    """Gnarled dead tree: tapered trunk + 5 twisted branches (no leaves)."""
    rng = random.Random(seed)
    arena._add_prism_at(arena.pillar_tris, cx, cz, base_y, base_y + height * 0.55,
                        0.42, 0.26, rgb_bark, sides=7)
    arena._add_prism_at(arena.pillar_tris, cx, cz, base_y + height * 0.55, base_y + height,
                        0.26, 0.12, rgb_bark, sides=6)
    for b in range(5):
        ang = rng.uniform(0, math.tau)
        tilt = rng.uniform(0.5, 1.2)
        bx = cx + math.cos(ang) * spread * rng.uniform(0.5, 1.0)
        bz = cz + math.sin(ang) * spread * rng.uniform(0.5, 1.0)
        by = base_y + height * rng.uniform(0.45, 0.95)
        mid = ((cx + bx) * 0.5, (base_y + height * 0.6 + by) * 0.5, (cz + bz) * 0.5)
        top = (bx, by + tilt * 0.5, bz)
        arena._add_box_beam(arena.pillar_tris, (cx, base_y + height * 0.6, cz), mid, 0.14, 0.12, rgb_bark)
        arena._add_box_beam(arena.pillar_tris, mid, top, 0.09, 0.08, rgb_bark)


def _pine_tree(arena, cx, cz, base_y, height, rgb_pine, rgb_snow, seed=1):
    """Snow-capped pine: trunk + 3 tiered cone layers + snow caps."""
    arena._add_prism_at(arena.pillar_tris, cx, cz, base_y, base_y + height * 0.25,
                        0.22, 0.16, (74, 58, 44), sides=6)
    for ti, (fy, fr) in enumerate(((0.30, 1.25), (0.52, 0.95), (0.72, 0.62))):
        yb = base_y + height * fy
        arena._add_spire(cx, yb, cz, fr, height * 0.34, rgb_pine, sides=7, target_list=arena.pillar_tris)
        arena._add_spire(cx, yb + height * 0.22, cz, fr * 0.55, height * 0.14, rgb_snow, sides=7,
                         target_list=arena.bell_tris)


def _crystal_cluster(arena, target, cx, cz, y0, n, rgb, seed, spread=0.7, smin=0.22, smax=0.6):
    rng = random.Random(seed)
    for i in range(n):
        ox = rng.uniform(-spread, spread)
        oz = rng.uniform(-spread, spread)
        s = rng.uniform(smin, smax)
        arena._add_octahedron(target, cx + ox, y0 + s * 0.9, cz + oz,
                              s * 0.55, s * 1.5, s * 0.55, rgb)
        if i % 2 == 0:
            arena._add_octahedron(arena.ember_tris, cx + ox, y0 + s * 1.4, cz + oz,
                                  s * 0.14, s * 0.22, s * 0.14, rgb)


def _distant_spire_skyline(arena, entries, rgb_base=(20, 16, 30)):
    """Far-far background silhouette towers (cheap 4-sided prisms + spires)."""
    for deg, r_dist, base_y, rad, h in entries:
        a = math.radians(deg)
        sx, sz = math.cos(a) * r_dist, math.sin(a) * r_dist
        arena._add_prism_at(arena.spire_tris, sx, sz, base_y, base_y + h * 0.58,
                            rad, rad * 0.72, rgb_base, sides=4)
        arena._add_spire(sx, base_y + h * 0.58, sz, rad * 0.76, h * 0.46,
                         (max(8, rgb_base[0] - 4), max(8, rgb_base[1] - 3), max(10, rgb_base[2] - 4)), sides=4)


# ----------------------------------------------------------------------
# STAGE 0 — Saint Veronika's Belfry : "The Weeping Cathedral Belfry"
# Cinematic pass: foreground gargoyle bastions, 3 overhead flying arches,
# hanging censer chains + chandelier ring, side chapels, rubble, far towers.
# ----------------------------------------------------------------------
def _dress_belfry(arena):
    R = arena.radius
    stone_dk = (30, 26, 44)
    stone_md = (48, 44, 62)
    brass = (182, 152, 98)

    # 1) Foreground gargoyle bastions framing the camera (dark, out-of-focus feel)
    for sx in (-3.3, 3.3):
        fx, fz = sx, 5.0
        arena._add_prism_at(arena.pillar_tris, fx, fz, -2.2, 2.6, 0.95, 0.72, stone_dk, sides=8)
        arena._add_prism_at(arena.pillar_tris, fx, fz, 2.6, 3.1, 0.72, 0.95, stone_md, sides=8)
        arena._add_spire(fx, 3.1, fz, 0.55, 1.6, stone_dk, sides=4, target_list=arena.pillar_tris)
        # small gargoyle flame on each bastion (new brazier feeds point-light flicker)
        arena._add_prism_at(arena.bell_tris, fx, fz, 3.1, 3.55, 0.14, 0.34, brass, sides=8)
        arena.braziers.append((fx, 3.55, fz))
        arena.candles.append((fx, 3.62, fz, 1.2 if sx < 0 else 3.4))

    # 2) Three overhead flying arches closing the top of frame
    for az, sy, ay in ((-3.5, 7.8, 10.6), (-0.5, 8.2, 11.0), (2.5, 7.8, 10.4)):
        _overhead_arch_span(arena, arena.pillar_tris, -9.5, az, 9.5, az, sy, ay, 0.24, 0.22, stone_md)

    # 3) Hanging censer chains from the central overhead arch + chandelier ring
    for cx in (-3.2, 0.0, 3.2):
        _hanging_chain(arena, arena.bell_tris, cx, 10.2, -0.5, 9, rgb=(58, 54, 68))
        arena._add_prism_at(arena.bell_tris, cx, -0.5, 7.55, 8.05, 0.22, 0.30, brass, sides=8)
        arena._add_octahedron(arena.ember_tris, cx, 7.85, -0.5, 0.13, 0.18, 0.13, (255, 150, 44))
    # wrought-iron chandelier ring with 8 votives high above the arena
    ring_y, ring_r = 7.2, 1.7
    for k in range(8):
        a = (k / 8.0) * math.tau
        cx, cz = math.cos(a) * ring_r, -1.5 + math.sin(a) * ring_r * 0.6
        arena._add_prism_at(arena.bell_tris, cx, cz, ring_y - 0.06, ring_y + 0.28, 0.06, 0.055,
                            (226, 208, 168), sides=5)
        arena.candles.append((cx, ring_y + 0.30, cz, k * 0.8))
    _hanging_chain(arena, arena.pillar_tris, 0.0, 10.6, -1.5, 12, rgb=(46, 42, 58))

    # 4) Side chapel altars with candles + crimson banners
    for sx in (-8.2, 8.2):
        arena._add_box(arena.pillar_tris, sx, -0.4, 0.9, -5.4, 1.15, 0.55, stone_md)
        arena._add_box(arena.bell_tris, sx, 0.9, 1.06, -5.4, 1.28, 0.62, brass)
        for ci, ox in enumerate((-0.7, -0.25, 0.25, 0.7)):
            ch = 1.35 + (ci % 2) * 0.18
            arena._add_prism_at(arena.bell_tris, sx + ox, -5.35, 1.06, ch, 0.06, 0.055,
                                (232, 214, 172), sides=5)
            arena.candles.append((sx + ox, ch, -5.35, ci * 1.1 + (0.5 if sx > 0 else 0.0)))
        _tattered_banner(arena, sx, 6.4, -6.1, 1.1, 3.4, (148, 22, 38), wave_phase=sx)

    # 5) Fallen rubble + cracked flagstone shards near the rim (keeps center clear)
    _rubble_pile(arena, arena.bell_tris, -5.6, -4.4, seed=11, n=4, base_col=(56, 50, 68))
    _rubble_pile(arena, arena.bell_tris, 5.6, -4.2, seed=12, n=4, base_col=(56, 50, 68))
    _rubble_pile(arena, arena.pillar_tris, -6.4, 1.8, seed=13, n=3, base_col=(44, 40, 56))
    _rubble_pile(arena, arena.pillar_tris, 6.4, 1.8, seed=14, n=3, base_col=(44, 40, 56))

    # 6) Far-far cathedral skyline (beyond fog) for layered depth
    _distant_spire_skyline(arena, (
        (-158.0, 32.0, -5.0, 1.6, 16.0),
        (-120.0, 34.0, -6.0, 1.3, 13.0),
        (-60.0, 34.0, -6.0, 1.3, 13.5),
        (-22.0, 32.0, -5.0, 1.6, 15.5),
        (178.0, 30.0, -5.0, 1.2, 12.0),
    ), rgb_base=(18, 14, 28))

    # 7) Extra volumetric drama: side light blades + floor pools
    arena.god_rays.append(((-6.4, 8.6, -8.8), (-4.4, 8.6, -8.8), (-1.2, 0.05, -2.6), (-3.8, 0.05, -2.6),
                           (0.58, 0.66, 0.94, 0.12), 4.2))
    arena.god_rays.append(((4.4, 8.6, -8.8), (6.4, 8.6, -8.8), (3.8, 0.05, -2.6), (1.2, 0.05, -2.6),
                           (0.58, 0.66, 0.94, 0.12), 5.1))
    arena.glass_pools.append((0.0, -4.6, 2.2, (0.72, 0.12, 0.24, 0.16)))


# ----------------------------------------------------------------------
# STAGE 1 — Crypt of the Pale Ossuary : subterranean bone sanctuary
# Cinematic pass: bone chandelier, ossuary wall niches, tattered banners,
# candelabra stands, collapsed pillar, glowing crypt doorway.
# ----------------------------------------------------------------------
def _dress_ossuary(arena):
    bone = (206, 188, 152)
    bone_dk = (150, 130, 102)
    gold = (196, 162, 92)
    stone = (64, 52, 40)

    # 1) Foreground bone piles framing camera
    for sx in (-3.2, 3.2):
        fx, fz = sx, 5.0
        arena._add_prism_at(arena.pillar_tris, fx, fz, -0.6, 0.5, 0.85, 0.65, stone, sides=8)
        for k in range(5):
            a = (k / 5.0) * math.tau + (0.4 if sx > 0 else 0.0)
            arena._add_octahedron(arena.bell_tris, fx + math.cos(a) * 0.55, 0.75, fz + math.sin(a) * 0.45,
                                  0.22, 0.30, 0.22, bone if k % 2 == 0 else bone_dk)
        arena._add_box_beam(arena.bell_tris, (fx - 0.8, 0.9, fz), (fx + 0.8, 1.15, fz), 0.07, 0.07, bone)

    # 2) Colossal bone chandelier: ribcage ring + 10 candles + chains
    ch_y, ch_r = 7.4, 1.9
    _hanging_chain(arena, arena.pillar_tris, 0.0, 11.2, -2.0, 14, rgb=(58, 48, 36))
    for k in range(10):
        a = (k / 10.0) * math.tau
        cx, cz = math.cos(a) * ch_r, -2.0 + math.sin(a) * ch_r * 0.55
        arena._add_box_beam(arena.bell_tris, (0.0, ch_y + 0.9, -2.0), (cx, ch_y, cz), 0.06, 0.06, bone_dk)
        arena._add_prism_at(arena.bell_tris, cx, cz, ch_y - 0.05, ch_y + 0.32, 0.065, 0.06,
                            (236, 218, 178), sides=5)
        arena.candles.append((cx, ch_y + 0.34, cz, k * 0.63))
    # 3) Crossing overhead vault ribs above the chandelier
    _overhead_arch_span(arena, arena.pillar_tris, -10.0, -2.0, 10.0, -2.0, 8.6, 11.2, 0.22, 0.20, stone)
    _overhead_arch_span(arena, arena.pillar_tris, -7.0, -7.5, 7.0, 3.5, 8.2, 10.8, 0.18, 0.16, stone)

    # 4) Ossuary wall niches with skull piles on both flanks
    for sx in (-8.6, 8.6):
        for zi, zw in ((-6.4, 0), (-4.2, 1), (-2.0, 2)):
            arena._add_box(arena.pillar_tris, sx, 0.4, 2.6, zi, 0.35, 0.85, (46, 36, 28))
            arena._add_box(arena.bell_tris, sx * 0.96, 0.45, 0.62, zi, 0.30, 0.80, bone_dk)
            for sk in range(3):
                arena._add_octahedron(arena.bell_tris, sx * 0.96, 0.85 + sk * 0.12, zi - 0.4 + sk * 0.4,
                                      0.14, 0.17, 0.14, bone if sk % 2 == 0 else (226, 208, 168))

    # 5) Tattered funeral banners + candelabra stands
    for sx in (-6.8, -3.4, 3.4, 6.8):
        _tattered_banner(arena, sx, 7.6, -8.2, 1.0, 3.8, (96, 74, 48), wave_phase=sx * 0.7)
    for sx, sz in ((-5.8, -6.2), (5.8, -6.2), (-6.6, 0.8), (6.6, 0.8)):
        arena._add_prism_at(arena.pillar_tris, sx, sz, 0.0, 1.5, 0.16, 0.12, (52, 42, 32), sides=6)
        arena._add_prism_at(arena.bell_tris, sx, sz, 1.5, 1.62, 0.42, 0.42, gold, sides=8)
        for ci, (ox, oz) in enumerate(((-0.28, 0), (0, 0.1), (0.28, 0))):
            ch = 1.95 + (ci % 2) * 0.15
            arena._add_prism_at(arena.bell_tris, sx + ox, sz + oz, 1.62, ch, 0.055, 0.05,
                                (240, 222, 182), sides=5)
            arena.candles.append((sx + ox, ch, sz + oz, ci * 1.3 + sx))

    # 6) Collapsed pillar + rubble on the right flank (asymmetric storytelling)
    arena._add_box_beam(arena.pillar_tris, (7.4, 0.55, -3.4), (4.6, 0.45, -1.2), 0.52, 0.52, (86, 68, 50))
    _rubble_pile(arena, arena.bell_tris, 5.4, -1.8, seed=21, n=5, base_col=(96, 78, 58))
    _rubble_pile(arena, arena.pillar_tris, -6.2, -6.8, seed=22, n=3, base_col=(72, 58, 44))

    # 7) Glowing crypt doorway behind the altar (depth beyond the skull)
    arena._add_box(arena.pillar_tris, 0.0, 0.7, 4.6, -11.6, 1.5, 0.4, (40, 32, 26))
    arena._add_quad(arena.glass_tris, (-0.9, 0.9, -11.18), (0.9, 0.9, -11.18), (0.9, 4.0, -11.18), (-0.9, 4.0, -11.18),
                    (0.52, 0.96), (0.98, 0.96), (0.92, 0.22), (0.58, 0.22), (255, 178, 66))
    arena._add_octahedron(arena.ember_tris, 0.0, 2.4, -11.1, 0.5, 0.9, 0.2, (255, 190, 80))

    arena.god_rays.append(((-1.6, 9.0, -9.8), (1.6, 9.0, -9.8), (1.8, 0.05, 0.4), (-1.8, 0.05, 0.4),
                           (1.0, 0.78, 0.42, 0.13), 4.4))
    arena.glass_pools.append((0.0, -5.2, 2.4, (1.0, 0.66, 0.24, 0.20)))


# ----------------------------------------------------------------------
# STAGE 2 — The Phantasm Brigantine : cursed maelstrom quarterdeck
# Cinematic pass: fore/mizzen masts, cannons, kraken tentacles, wave crests,
# pennant strings, crow's nest light, rope coils, cargo nets.
# ----------------------------------------------------------------------
def _dress_brigantine(arena):
    R = arena.radius
    wood_dk = (70, 48, 32)
    wood_lt = (118, 84, 54)
    ghost = (52, 242, 146)

    # 1) Foreground rope coils + barrels framing the deck
    for sx in (-3.2, 3.2):
        fx, fz = sx, 5.0
        arena._add_prism_at(arena.pillar_tris, fx, fz, 0.0, 0.55, 0.55, 0.55, wood_dk, sides=10)
        arena._add_prism_at(arena.bell_tris, fx, fz, 0.55, 0.72, 0.50, 0.42, (150, 118, 78), sides=10)
        arena._add_box(arena.pillar_tris, fx * 1.08, 0.0, 0.85, fz - 1.3, 0.45, 0.42, wood_lt)

    # 2) Leaning fore + mizzen masts with small storm sails (depth left/right)
    for sx, lean in ((-6.4, 0.35), (6.4, -0.35)):
        mx, mz = sx, -7.6
        arena._add_box_beam(arena.pillar_tris, (mx, -1.0, mz), (mx + lean * 3.0, 9.2, mz), 0.22, 0.22, wood_dk)
        arena._add_box_beam(arena.pillar_tris, (mx + lean * 2.2 - 2.2, 7.6, mz), (mx + lean * 2.2 + 2.2, 7.6, mz),
                            0.12, 0.12, wood_dk)
        # small tattered sail quad
        y_top, y_bot, hs = 7.4, 5.2, 2.0
        cxm = mx + lean * 2.2
        arena._add_quad(arena.bell_tris, (cxm - hs, y_bot, mz + 0.4), (cxm + hs, y_bot, mz + 0.4),
                        (cxm + hs, y_top, mz), (cxm - hs, y_top, mz),
                        (0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0), (164, 152, 128))

    # 3) Cannon row along both bulwarks (3 per side, matte naval bronze, low-spec to avoid bloom)
    for side in (-1, 1):
        for ci, cz in enumerate((-4.4, -2.9, -1.4)):
            cx = side * (R - 0.65)
            arena._add_box(arena.pillar_tris, cx, 0.0, 0.42, cz, 0.38, 0.50, wood_dk)
            arena._add_prism_at(arena.pillar_tris, cx + side * 0.55, cz, 0.45, 0.62, 0.14, 0.11, (52, 54, 60), sides=8)

    # 4) Kraken tentacles rising from the abyss beyond the ship (hero background beat)
    for tx, tz, th, lean in ((-11.5, -13.5, 6.5, 0.8), (11.5, -13.5, 7.2, -0.8), (0.0, -17.5, 8.5, 0.2)):
        segs = 5
        px, py, pz = tx, -3.5, tz
        for s in range(segs):
            u = (s + 1) / float(segs)
            nx = tx + lean * u * 3.0 + math.sin(u * 3.2) * 0.8
            ny = -3.5 + u * (th + 3.5)
            nz = tz + math.cos(u * 2.4) * 0.9
            w = 0.55 * (1.0 - u * 0.55) + 0.12
            arena._add_box_beam(arena.pillar_tris, (px, py, pz), (nx, ny, nz), w, w * 0.9, (36, 66, 58))
            px, py, pz = nx, ny, nz
        arena._add_octahedron(arena.ember_tris, px, py + 0.3, pz, 0.28, 0.42, 0.28, (64, 255, 170))
        # sucker glow dots along the tentacle
        for su in (0.35, 0.55, 0.75):
            arena._add_octahedron(arena.ember_tris, tx + lean * su * 3.0, -3.5 + su * (th + 3.5), tz,
                                  0.10, 0.12, 0.10, (48, 220, 140))

    # 5) Storm wave swells beyond the bulwarks (dark, low, foamy tips)
    for deg, rr in ((-150.0, 15.0), (-125.0, 16.0), (-55.0, 16.0), (-30.0, 15.0), (-90.0, 17.5)):
        a = math.radians(deg)
        wx, wz = math.cos(a) * rr, math.sin(a) * rr
        arena._add_octahedron(arena.pillar_tris, wx, -1.9, wz, 1.9, 1.05, 1.2, (16, 34, 46))
        arena._add_octahedron(arena.bell_tris, wx, -0.85, wz, 1.15, 0.38, 0.75, (36, 68, 82))

    # 6) Pennant flag strings across the rigging + crow's nest ghost light
    for u in (0.2, 0.4, 0.6, 0.8):
        for side in (-1, 1):
            fx = side * (6.4 - u * 5.6)
            fy = 0.9 + u * 6.7
            fz = -4.5 + u * (-5.3)
            arena._add_quad(arena.bell_tris, (fx, fy, fz), (fx + side * 0.5, fy - 0.12, fz), (fx + side * 0.12, fy - 0.55, fz),
                            (fx, fy - 0.4, fz), (0.0, 0.0), (1.0, 0.0), (0.5, 1.0), (0.0, 1.0),
                            (36, 120, 92) if int(u * 10) % 2 == 0 else (178, 164, 132))
    arena._add_octahedron(arena.ember_tris, 0.0, 8.6, -9.8, 0.30, 0.42, 0.30, (90, 255, 180))
    arena.braziers.append((0.0, 8.35, -9.8))

    # 7) Deck hatches + coiled rigging + extra storm lantern on the helm platform
    arena._add_box(arena.pillar_tris, -2.8, 0.0, 0.24, 2.9, 0.75, 0.70, wood_dk)
    arena._add_box(arena.pillar_tris, 2.8, 0.0, 0.24, 2.9, 0.75, 0.70, wood_dk)
    for sx in (-2.8, 2.8):
        arena._add_box_beam(arena.pillar_tris, (sx - 0.7, 0.26, 2.9), (sx + 0.7, 0.26, 2.9), 0.05, 0.04, wood_dk)

    arena.god_rays.append(((-1.8, 9.6, -10.2), (1.8, 9.6, -10.2), (1.4, 0.05, 1.0), (-1.4, 0.05, 1.0),
                           (0.40, 0.90, 0.80, 0.13), 3.6))
    arena.glass_pools.append((0.0, -3.4, 2.6, (0.24, 0.88, 0.60, 0.20)))


# ----------------------------------------------------------------------
# STAGE 3 — Garden of Weeping Seraphs : moonlit necropolis aisle
# Cinematic pass: dead trees, mausoleums, obelisks, foreground tombs,
# overhead branch canopy, spirit wisps, crimson aisle runners.
# ----------------------------------------------------------------------
def _dress_necropolis(arena):
    stone = (88, 94, 108)
    stone_dk = (58, 62, 74)
    iron = (34, 38, 48)
    bark = (52, 44, 40)

    # 1) Foreground tombstones framing the camera
    for sx in (-3.3, 3.3):
        fx, fz = sx, 5.1
        arena._add_box(arena.pillar_tris, fx, -0.5, 0.25, fz, 0.65, 0.30, stone_dk)
        arena._add_box(arena.pillar_tris, fx, 0.25, 1.95, fz, 0.52, 0.18, stone)
        arena._add_spire(fx, 1.95, fz, 0.50, 0.55, stone, sides=4, target_list=arena.pillar_tris)
        arena._add_box(arena.pillar_tris, fx, 1.45, 1.68, fz, 0.72, 0.13, stone)

    # 2) Grand dead trees arching over the aisle (overhead closure)
    _dead_tree(arena, -7.6, -4.2, -0.5, 7.5, bark, spread=2.2, seed=31)
    _dead_tree(arena, 7.6, -4.2, -0.5, 7.8, bark, spread=2.2, seed=32)
    _overhead_arch_span(arena, arena.pillar_tris, -7.6, -4.2, 7.6, -4.2, 6.2, 8.8, 0.16, 0.14, bark)
    # hanging moon lanterns from the branch arch
    for cx in (-2.6, 0.0, 2.6):
        arena._add_prism_at(arena.pillar_tris, cx, -4.2, 6.6, 8.0, 0.045, 0.045, iron, sides=4)
        arena._add_prism_at(arena.ember_tris, cx, -4.2, 6.05, 6.55, 0.16, 0.20, (196, 214, 255), sides=6)
        arena.candles.append((cx, 6.30, -4.2, cx))

    # 3) Mausoleum facades left/right rear with glowing doors
    for sx in (-10.5, 10.5):
        mz = -8.8
        arena._add_box(arena.pillar_tris, sx, -0.6, 3.2, mz, 2.2, 1.4, stone_dk)
        arena._add_spire(sx, 3.2, mz, 2.4, 1.6, stone, sides=4, target_list=arena.pillar_tris)
        arena._add_quad(arena.glass_tris, (sx - 0.7, 0.0, mz + 1.42), (sx + 0.7, 0.0, mz + 1.42),
                        (sx + 0.7, 2.4, mz + 1.42), (sx - 0.7, 2.4, mz + 1.42),
                        (0.52, 0.96), (0.98, 0.96), (0.92, 0.22), (0.58, 0.22), (150, 190, 255))
        for px in (-1.6, 1.6):
            arena._add_prism_at(arena.pillar_tris, sx + px, mz + 1.6, -0.6, 3.0, 0.28, 0.24, stone, sides=8)

    # 4) Crimson-veined obelisks with spectral runes along the aisle
    for sx, sz in ((-5.9, -6.6), (5.9, -6.6), (-6.4, -1.2), (6.4, -1.2)):
        arena._add_box(arena.pillar_tris, sx, -0.4, 0.5, sz, 0.55, 0.55, stone_dk)
        arena._add_prism_at(arena.pillar_tris, sx, sz, 0.5, 2.8, 0.42, 0.30, stone, sides=4)
        arena._add_spire(sx, 2.8, sz, 0.30, 0.8, stone, sides=4)
        arena._add_octahedron(arena.ember_tris, sx, 1.7, sz + 0.32, 0.08, 0.30, 0.06, (255, 70, 110))

    # 5) Broken angel wing fragments + wrought-iron benches (storytelling)
    for sx in (-3.4, 3.4):
        arena._add_box_beam(arena.bell_tris, (sx, 0.25, -7.2), (sx + 1.4, 0.9, -6.4), 0.16, 0.10, (178, 184, 198))
        arena._add_box_beam(arena.bell_tris, (sx + 0.3, 0.20, -7.0), (sx + 1.8, 0.65, -6.6), 0.12, 0.08, (146, 152, 168))
    for sx in (-7.8, 7.8):
        arena._add_box(arena.pillar_tris, sx, 0.35, 0.50, -0.6, 1.0, 0.30, iron)
        for lx in (-0.8, 0.8):
            arena._add_prism_at(arena.pillar_tris, sx + lx, -0.6, -0.2, 0.38, 0.08, 0.07, iron, sides=4)

    # 6) Distant dead-forest silhouettes + floating spirit wisps
    for deg, rr in ((-152.0, 22.0), (-128.0, 24.0), (-52.0, 24.0), (-28.0, 22.0)):
        a = math.radians(deg)
        arena._add_prism_at(arena.spire_tris, math.cos(a) * rr, math.sin(a) * rr, -2.0, 5.5,
                            0.5, 0.2, (22, 24, 34), sides=5)
    for wx, wy, wz in ((-3.2, 2.2, -5.5), (3.4, 2.8, -6.2), (-1.2, 1.6, -3.0), (1.6, 3.1, -4.4)):
        arena._add_octahedron(arena.ember_tris, wx, wy, wz, 0.12, 0.18, 0.12, (170, 200, 255))

    arena.god_rays.append(((-1.6, 9.4, -10.0), (1.6, 9.4, -10.0), (1.6, 0.05, -0.4), (-1.6, 0.05, -0.4),
                           (0.80, 0.86, 1.0, 0.13), 4.7))
    arena.glass_pools.append((0.0, -5.0, 2.4, (0.70, 0.78, 0.98, 0.18)))


# ----------------------------------------------------------------------
# STAGE 4 — Bastion of the Cracked Moon : eclipse floating citadel
# Cinematic pass: 3D cracked-moon fragment + black-sun disc, floating islands,
# broken causeway under camera, crystal growths, orbiting monoliths, banners.
# ----------------------------------------------------------------------
def _dress_astral(arena):
    R = arena.radius
    stone_lt = (176, 172, 188)
    stone_md = (138, 134, 152)
    void = (10, 8, 18)

    # 1) Foreground floating rock shards (parallax near camera)
    for sx, sy, sz in ((-3.9, 1.4, 4.3), (3.9, 2.1, 4.3), (-4.6, 0.4, 2.8), (4.6, 0.9, 2.8)):
        arena._add_octahedron(arena.pillar_tris, sx, sy, sz, 0.55, 0.85, 0.48, stone_md)
        arena._add_octahedron(arena.bell_tris, sx, sy + 0.9, sz, 0.30, 0.45, 0.26, stone_lt)

    # 2) 3D cracked-moon shard + black-sun eclipse disc (offset from skybox bodies)
    arena._add_octahedron(arena.spire_tris, -12.5, 10.8, -20.5, 1.6, 1.9, 0.9, (214, 212, 226))
    arena._add_octahedron(arena.spire_tris, -10.8, 9.4, -20.0, 0.8, 1.0, 0.5, (188, 186, 202))
    arena._add_octahedron(arena.ember_tris, -11.6, 10.1, -20.2, 0.14, 1.1, 0.14, (150, 130, 255))
    arena._add_octahedron(arena.spire_tris, 12.0, 9.8, -20.0, 1.25, 1.25, 0.5, void)
    for k in range(10):
        a = (k / 10.0) * math.tau
        arena._add_octahedron(arena.ember_tris, 12.0 + math.cos(a) * 1.55, 9.8 + math.sin(a) * 1.55, -20.0,
                              0.18, 0.18, 0.10, (196, 170, 255))

    # 3) Distant floating islands (inverted rock cones + marble tops)
    for deg, rr, ry in ((-140.0, 24.0, 3.5), (-105.0, 27.0, 5.0), (-75.0, 27.0, 4.6), (-40.0, 24.0, 3.2)):
        a = math.radians(deg)
        ix, iz = math.cos(a) * rr, math.sin(a) * rr
        arena._add_prism_at(arena.spire_tris, ix, iz, ry - 4.5, ry, 0.6, 2.6, (52, 50, 66), sides=6)
        arena._add_prism_at(arena.spire_tris, ix, iz, ry, ry + 0.7, 2.6, 2.9, stone_lt, sides=8)
        arena._add_prism_at(arena.spire_tris, ix, iz, ry + 0.7, ry + 3.2, 0.5, 0.42, stone_lt, sides=6)

    # 4) Broken causeway extending forward under the camera (vertigo depth)
    for step in range(4):
        sz = R + 1.2 + step * 1.5
        sy = -0.35 - step * 0.55
        arena._add_box(arena.pillar_tris, 0.0, sy - 0.3, sy + 0.1, sz, 1.5 - step * 0.18, 0.62, stone_md)

    # 5) Orbiting monoliths with violet rune cores (6, varied heights)
    for k, (deg, rr, ry) in enumerate(((-118.0, 10.5, 5.2), (-96.0, 11.5, 6.4), (-72.0, 11.0, 5.8),
                                       (-58.0, 10.0, 4.6), (-132.0, 9.5, 4.2), (-48.0, 9.5, 6.8))):
        a = math.radians(deg)
        mx, mz = math.cos(a) * rr, math.sin(a) * rr
        arena._add_octahedron(arena.spire_tris, mx, ry, mz, 0.42, 0.95, 0.38, stone_lt)
        arena._add_octahedron(arena.ember_tris, mx, ry, mz + 0.30, 0.10, 0.55, 0.08, (168, 132, 255))

    # 6) Violet crystal growths around the rim + star banners on flank arches
    _crystal_cluster(arena, arena.bell_tris, -6.2, -3.4, 0.0, 4, (148, 122, 238), seed=41)
    _crystal_cluster(arena, arena.bell_tris, 6.2, -3.4, 0.0, 4, (148, 122, 238), seed=42)
    _crystal_cluster(arena, arena.bell_tris, 0.0, -7.8, 0.0, 3, (186, 180, 255), seed=43, spread=1.1)
    for sx in (-6.8, 6.8):
        _tattered_banner(arena, sx, 6.2, -6.2 if sx < 0 else -3.2, 0.9, 2.8, (92, 78, 168), wave_phase=sx)

    arena.god_rays.append(((0.0, 10.0, -11.0), (2.8, 10.0, -11.0), (2.2, 0.05, 0.6), (-0.8, 0.05, 0.6),
                           (0.72, 0.62, 1.0, 0.13), 4.1))
    arena.glass_pools.append((0.0, -0.6, 2.8, (0.70, 0.60, 0.98, 0.16)))


# ----------------------------------------------------------------------
# STAGE 5 — Frostfire Abbey Ruins : snow abbey + aurora
# Cinematic pass: frozen fountain, ice clusters, fallen columns, pines,
# collapsed roof beams + icicles, mountain/pine skyline, snowdrifts.
# ----------------------------------------------------------------------
def _dress_boreal(arena):
    R = arena.radius
    stone_ice = (108, 128, 152)
    snow = (206, 224, 242)
    ice_glow = (72, 236, 188)

    # 1) Foreground snowdrifts + frosty pine branches framing camera
    for sx in (-3.4, 3.4):
        arena._add_octahedron(arena.pillar_tris, sx, 0.15, 5.0, 1.15, 0.55, 0.85, snow)
        arena._add_octahedron(arena.pillar_tris, sx * 1.12, 0.10, 3.6, 0.80, 0.40, 0.60, snow)
    _pine_tree(arena, -6.2, 3.4, -0.3, 4.6, (52, 92, 78), snow, seed=51)
    _pine_tree(arena, 6.2, 3.4, -0.3, 4.2, (52, 92, 78), snow, seed=52)

    # 2) Frozen fountain at rear (stepped basin + ice shards + aurora glow)
    fz = -8.2
    arena._add_prism_at(arena.pillar_tris, 0.0, fz, -0.3, 0.35, 1.9, 1.7, stone_ice, sides=10)
    arena._add_prism_at(arena.pillar_tris, 0.0, fz, 0.35, 1.15, 0.55, 0.42, snow, sides=8)
    arena._add_prism_at(arena.bell_tris, 0.0, fz, 1.15, 1.45, 1.05, 0.85, snow, sides=10)
    for k in range(7):
        a = (k / 7.0) * math.tau
        arena._add_octahedron(arena.bell_tris, math.cos(a) * 0.7, 1.9, fz + math.sin(a) * 0.5,
                              0.16, 0.75, 0.16, (168, 224, 240))
    arena._add_octahedron(arena.ember_tris, 0.0, 1.75, fz, 0.30, 0.55, 0.30, ice_glow)
    arena._add_quad(arena.glass_tris, (-1.5, 0.42, fz - 1.1), (1.5, 0.42, fz - 1.1), (1.5, 0.42, fz + 1.1), (-1.5, 0.42, fz + 1.1),
                    (0.52, 0.96), (0.98, 0.96), (0.92, 0.22), (0.58, 0.22), (120, 220, 235))

    # 3) Ice crystal clusters around the perimeter
    _crystal_cluster(arena, arena.bell_tris, -5.8, -5.2, 0.0, 5, (140, 220, 235), seed=53)
    _crystal_cluster(arena, arena.bell_tris, 5.8, -5.2, 0.0, 5, (140, 220, 235), seed=54)
    _crystal_cluster(arena, arena.bell_tris, -6.6, 0.6, 0.0, 3, (178, 150, 245), seed=55)
    _crystal_cluster(arena, arena.bell_tris, 6.6, 0.6, 0.0, 3, (178, 150, 245), seed=56)

    # 4) Fallen snow-capped columns (asymmetric ruins storytelling)
    arena._add_box_beam(arena.pillar_tris, (-7.2, 0.62, -2.6), (-4.4, 0.50, -1.0), 0.48, 0.48, stone_ice)
    arena._add_box_beam(arena.bell_tris, (-7.2, 1.12, -2.6), (-4.4, 1.00, -1.0), 0.50, 0.10, snow)
    arena._add_box_beam(arena.pillar_tris, (7.4, 0.55, -5.2), (5.2, 0.48, -3.2), 0.44, 0.44, stone_ice)
    _rubble_pile(arena, arena.bell_tris, -5.0, -0.6, seed=57, n=4, base_col=(150, 176, 200))
    _rubble_pile(arena, arena.bell_tris, 5.6, -2.6, seed=58, n=4, base_col=(150, 176, 200))

    # 5) Collapsed roof beams overhead + hanging icicles
    _overhead_arch_span(arena, arena.pillar_tris, -9.0, -3.0, 9.0, -3.0, 8.0, 9.6, 0.20, 0.18, (86, 104, 128))
    arena._add_box_beam(arena.pillar_tris, (-6.5, 8.6, -5.5), (5.5, 8.1, -1.5), 0.18, 0.16, (96, 114, 138))
    for ix, iz in ((-4.2, -3.4), (-1.4, -2.8), (1.6, -2.6), (4.4, -3.2), (0.0, -4.6)):
        arena._add_prism_at(arena.bell_tris, ix, iz, 7.5, 8.6, 0.03, 0.14, (196, 226, 244), sides=5)

    # 6) Pine + mountain far skyline
    for deg, rr, hh in ((-148.0, 25.0, 9.0), (-118.0, 28.0, 11.0), (-62.0, 28.0, 10.5), (-32.0, 25.0, 9.5)):
        a = math.radians(deg)
        mx, mz = math.cos(a) * rr, math.sin(a) * rr
        arena._add_spire(mx, -3.0, mz, 3.2, hh, (40, 58, 82), sides=5)
        arena._add_spire(mx, hh - 5.4, mz, 1.2, 2.6, snow, sides=5)
    for deg, rr in ((-136.0, 19.0), (-44.0, 19.0)):
        a = math.radians(deg)
        _pine_tree(arena, math.cos(a) * rr, math.sin(a) * rr, -2.5, 7.5, (36, 66, 58), snow, seed=int(rr))

    arena.god_rays.append(((-5.2, 9.6, -9.8), (-3.0, 9.6, -9.8), (-2.0, 0.05, -2.4), (-4.6, 0.05, -2.4),
                           (0.32, 0.94, 0.76, 0.13), 4.8))
    arena.glass_pools.append((0.0, -5.4, 2.6, (0.30, 0.92, 0.74, 0.20)))


# ----------------------------------------------------------------------
# STAGE 6 — Throne of the Dual Crowns : cloud-sea marble sanctum
# Cinematic pass: griffin statues, banner poles, floating steps, sun halo,
# cloud-sea discs, distant sky temples, foreground pedestals.
# ----------------------------------------------------------------------
def _dress_throne(arena):
    R = arena.radius
    marble = (212, 216, 226)
    marble_dk = (164, 168, 182)
    gold = (232, 196, 86)

    # 1) Foreground marble pedestals with golden griffins framing camera
    for sx in (-3.3, 3.3):
        fx, fz = sx, 5.0
        arena._add_box(arena.pillar_tris, fx, -1.0, 1.4, fz, 0.75, 0.75, marble_dk)
        arena._add_box(arena.pillar_tris, fx, 1.4, 1.62, fz, 0.9, 0.9, marble)
        arena._add_octahedron(arena.bell_tris, fx, 2.2, fz, 0.42, 0.62, 0.42, gold)
        arena._add_box_beam(arena.bell_tris, (fx - 0.55, 2.5, fz), (fx + 0.55, 2.9, fz), 0.10, 0.14, gold)

    # 2) Golden sun halo ring behind the throne (emissive corona)
    tz = -8.6
    for k in range(12):
        a = (k / 12.0) * math.tau
        arena._add_octahedron(arena.ember_tris, math.cos(a) * 2.6, 7.6 + math.sin(a) * 2.6, tz - 0.7,
                              0.20, 0.20, 0.12, (255, 226, 130))

    # 3) Marble griffin guardians flanking the throne dais
    for sx in (-3.6, 3.6):
        arena._add_box(arena.pillar_tris, sx, 0.3, 1.5, tz + 1.6, 0.6, 0.6, marble_dk)
        arena._add_prism_at(arena.bell_tris, sx, tz + 1.6, 1.5, 2.5, 0.42, 0.30, marble, sides=8)
        arena._add_octahedron(arena.bell_tris, sx, 2.85, tz + 1.6, 0.28, 0.35, 0.28, gold)
        arena._add_box_beam(arena.bell_tris, (sx - 0.5, 2.3, tz + 1.6), (sx + 0.5, 2.7, tz + 1.6), 0.09, 0.12, marble)

    # 4) Banner poles with flowing crimson-gold banners
    for sx, sz in ((-5.6, -5.8), (5.6, -5.8), (-6.4, 0.4), (6.4, 0.4)):
        arena._add_prism_at(arena.pillar_tris, sx, sz, -0.4, 5.6, 0.10, 0.08, (58, 60, 72), sides=6)
        arena._add_octahedron(arena.bell_tris, sx, 5.75, sz, 0.12, 0.16, 0.12, gold)
        arena._add_box_beam(arena.pillar_tris, (sx, 5.4, sz), (sx + (0.9 if sx < 0 else -0.9), 5.4, sz), 0.05, 0.05, gold)
        _tattered_banner(arena, sx + (0.45 if sx < 0 else -0.45), 5.35, sz, 0.85, 2.6,
                         (178, 28, 48), wave_phase=sx, target_attr="bell_tris")

    # 5) Floating marble steps ascending to the throne (cloud ascent)
    for si in range(4):
        sy = 0.9 + si * 0.55
        sz = tz + 4.6 - si * 1.1
        arena._add_box(arena.bell_tris, 0.0, sy - 0.14, sy + 0.14, sz, 1.15 - si * 0.12, 0.42, marble)

    # 6) Cloud-sea discs beyond the rim + distant sky temples
    for deg, rr in ((-150.0, 14.0), (-120.0, 16.0), (-90.0, 17.0), (-60.0, 16.0), (-30.0, 14.0)):
        a = math.radians(deg)
        cx, cz = math.cos(a) * rr, math.sin(a) * rr
        arena._add_octahedron(arena.pillar_tris, cx, -1.6, cz, 3.4, 0.7, 2.4, (232, 238, 248))
    for deg, rr in ((-128.0, 26.0), (-52.0, 26.0)):
        a = math.radians(deg)
        tx, tzz = math.cos(a) * rr, math.sin(a) * rr
        arena._add_box(arena.spire_tris, tx, 0.5, 2.2, tzz, 2.4, 1.4, (200, 204, 216))
        arena._add_spire(tx, 2.2, tzz, 2.6, 1.8, (214, 218, 230), sides=4)
        for px in (-1.5, 1.5):
            arena._add_prism_at(arena.spire_tris, tx + px, tzz + 1.6, -0.5, 2.0, 0.3, 0.26, (206, 210, 222), sides=6)

    # 7) Overhead floating architrave fragments + hanging chains
    arena._add_box(arena.spire_tris, -2.2, 9.4, 10.1, -3.0, 2.6, 0.5, marble)
    arena._add_box(arena.spire_tris, 2.4, 9.7, 10.4, -2.4, 2.2, 0.5, marble_dk)
    for cx in (-2.2, 2.4):
        _hanging_chain(arena, arena.bell_tris, cx, 9.4, -2.7, 6, rgb=(72, 66, 52))
        arena._add_octahedron(arena.ember_tris, cx, 7.6, -2.7, 0.12, 0.16, 0.12, (255, 214, 110))

    arena.god_rays.append(((-2.6, 10.4, -9.6), (2.6, 10.4, -9.6), (2.4, 0.05, -0.2), (-2.4, 0.05, -0.2),
                           (1.0, 0.94, 0.72, 0.13), 4.3))
    arena.glass_pools.append((0.0, -5.6, 2.4, (1.0, 0.82, 0.40, 0.20)))


# ----------------------------------------------------------------------
# STAGE 7 — Sanctuary of the World-Bough : overgrown cathedral nave
# Cinematic pass: root arch gates, canopy closure, hanging vines, mushrooms,
# fireflies, sword-in-stone, choir loft, forest-giant skyline.
# ----------------------------------------------------------------------
def _dress_sylvan(arena):
    bark_dk = (78, 56, 38)
    bark_lt = (108, 78, 52)
    leaf = (58, 128, 52)
    leaf_lt = (96, 178, 72)
    stone = (84, 92, 78)

    # 1) Foreground hanging vines + leaf clusters framing camera
    for sx in (-3.3, 3.3):
        arena._add_prism_at(arena.bell_tris, sx, 5.0, 3.4, 9.0, 0.10, 0.08, bark_dk, sides=6)
        for vy in (6.8, 5.4, 4.0):
            arena._add_octahedron(arena.bell_tris, sx + (0.3 if vy > 5.0 else -0.3), vy, 5.0,
                                  0.55, 0.40, 0.45, leaf if vy > 5.0 else leaf_lt)

    # 2) Two massive root arch gates framing the sanctuary (high natural proscenium, center clear)
    for rz, rh in ((-6.0, 7.4), (-3.6, 7.9)):
        _overhead_arch_span(arena, arena.bell_tris, -8.0, rz, 8.0, rz, 3.6, rh, 0.28, 0.24, bark_lt)
        for vx in (-5.0, 5.0):
            vy = 3.6 + (rh - 3.6) * math.sin((vx + 8.0) / 16.0 * math.pi) ** 0.85
            arena._add_octahedron(arena.bell_tris, vx, vy + 0.5, rz, 0.85, 0.55, 0.70, leaf)

    # 3) Denser overhead canopy (4 extra branches + foliage)
    for bx, by, bz in ((-7.2, 11.0, -3.0), (-2.4, 11.8, -0.8), (2.4, 11.8, -0.8), (7.2, 11.0, -3.0)):
        arena._add_box_beam(arena.bell_tris, (0.0, 8.4, -9.6), (bx, by, bz), 0.30, 0.26, bark_dk)
        arena._add_octahedron(arena.spire_tris, bx, by + 0.4, bz, 1.9, 0.85, 1.6, leaf)
        arena._add_octahedron(arena.spire_tris, bx * 0.7, by - 0.5, bz + 1.2, 1.2, 0.55, 1.0, leaf_lt)

    # 4) Mushroom rings + fern clusters around the roots
    for mx, mz, ms in ((-4.8, -5.6, 1.0), (4.8, -5.6, 1.0), (-6.2, -2.0, 0.8), (6.2, -2.0, 0.8)):
        for k in range(3):
            ox = (k - 1) * 0.45 * ms
            arena._add_prism_at(arena.bell_tris, mx + ox, mz, 0.0, 0.35 * ms, 0.09, 0.07, (214, 206, 188), sides=6)
            arena._add_octahedron(arena.bell_tris, mx + ox, 0.45 * ms, mz, 0.22 * ms, 0.16 * ms, 0.22 * ms,
                                  (178, 42, 52) if k % 2 == 0 else (214, 178, 84))
        arena._add_octahedron(arena.bell_tris, mx, 0.30, mz + 0.8, 0.55, 0.30, 0.45, leaf_lt)

    # 5) Sword-in-stone side altar (Soulcalibur storytelling beat)
    sx, sz = -6.8, -6.4
    arena._add_box(arena.pillar_tris, sx, -0.3, 0.75, sz, 0.75, 0.55, stone)
    arena._add_box_beam(arena.bell_tris, (sx, 0.75, sz), (sx + 0.25, 2.6, sz), 0.09, 0.05, (196, 202, 214))
    arena._add_box_beam(arena.bell_tris, (sx - 0.35, 1.55, sz), (sx + 0.55, 1.65, sz), 0.06, 0.06, (150, 122, 72))
    arena._add_octahedron(arena.ember_tris, sx + 0.25, 2.65, sz, 0.10, 0.14, 0.10, (255, 236, 160))
    arena.candles.append((sx - 0.9, 0.85, sz + 0.5, 1.1))
    arena.candles.append((sx + 0.9, 0.85, sz + 0.5, 2.2))

    # 6) Choir loft balcony overhead rear + forest giants beyond
    arena._add_box(arena.pillar_tris, 0.0, 5.4, 5.75, -10.4, 3.4, 0.55, (92, 62, 38))
    arena._add_box_beam(arena.pillar_tris, (-3.4, 6.35, -10.0), (3.4, 6.35, -10.0), 0.10, 0.10, (92, 62, 38))
    for px in (-3.0, -1.5, 0.0, 1.5, 3.0):
        arena._add_prism_at(arena.pillar_tris, px, -10.0, 5.75, 6.35, 0.06, 0.05, (92, 62, 38), sides=4)
    for deg, rr in ((-138.0, 22.0), (-112.0, 25.0), (-68.0, 25.0), (-42.0, 22.0)):
        a = math.radians(deg)
        gx, gz = math.cos(a) * rr, math.sin(a) * rr
        arena._add_prism_at(arena.spire_tris, gx, gz, -3.0, 9.0, 1.6, 1.1, (34, 44, 32), sides=7)
        arena._add_octahedron(arena.spire_tris, gx, 9.6, gz, 2.6, 1.3, 2.2, (30, 58, 34))

    # 7) Firefly cluster (unlit motes read as magic in both renderers)
    for fxi, fyi, fzi in ((-2.2, 2.4, -4.4), (2.4, 2.0, -4.8), (0.4, 3.2, -3.2), (-3.6, 1.4, -2.2), (3.8, 3.6, -2.6)):
        arena._add_octahedron(arena.ember_tris, fxi, fyi, fzi, 0.09, 0.12, 0.09, (220, 255, 150))

    arena.god_rays.append(((-5.0, 10.0, -7.6), (-2.8, 10.0, -7.6), (-1.6, 0.05, -2.0), (-4.2, 0.05, -2.0),
                           (0.76, 0.95, 0.55, 0.13), 4.6))
    arena.glass_pools.append((0.0, -4.8, 2.6, (0.72, 0.88, 0.42, 0.18)))


# ----------------------------------------------------------------------
# STAGE 8 — The Obsidian Orangerie : Victorian glass conservatory
# Cinematic pass: rose arch foreground, cupola chandelier, blackwater fountain,
# benches, topiary, orchid stands, greenhouse wings, hedge maze.
# ----------------------------------------------------------------------
def _dress_orangerie(arena):
    iron = (44, 52, 62)
    iron_lt = (68, 78, 92)
    rose_dk = (48, 20, 58)
    leaf = (36, 78, 46)
    gold = (255, 186, 72)

    # 1) Foreground rose arch framing the camera
    for sx in (-3.6, 3.6):
        arena._add_prism_at(arena.pillar_tris, sx, 5.2, -0.5, 3.4, 0.16, 0.13, iron, sides=8)
    _overhead_arch_span(arena, arena.pillar_tris, -3.6, 5.2, 3.6, 5.2, 3.4, 5.2, 0.12, 0.10, iron)
    for k in range(7):
        u = k / 6.0
        rx = -3.6 + u * 7.2
        ry = 3.4 + (5.2 - 3.4) * math.sin(u * math.pi) ** 0.85
        arena._build_black_rose_cluster(rx, 5.2, k + 20)

    # 2) Cupola rose chandelier: hanging ring + 8 amber rose lanterns
    ch_y = 8.2
    arena._add_prism_at(arena.pillar_tris, 0.0, -2.2, ch_y + 0.6, 11.6, 0.07, 0.07, iron, sides=6)
    for k in range(8):
        a = (k / 8.0) * math.tau
        cx, cz = math.cos(a) * 1.4, -2.2 + math.sin(a) * 1.4
        arena._add_box_beam(arena.bell_tris, (0.0, ch_y + 0.6, -2.2), (cx, ch_y, cz), 0.045, 0.045, iron)
        arena._add_prism_at(arena.ember_tris, cx, cz, ch_y - 0.45, ch_y - 0.05, 0.14, 0.18, gold, sides=6)
        arena._add_prism_at(arena.bell_tris, cx, cz, ch_y - 0.05, ch_y + 0.08, 0.18, 0.06, iron, sides=6)

    # 3) Blackwater fountain centerpiece (behind the fighting circle)
    fz = -7.6
    arena._add_prism_at(arena.pillar_tris, 0.0, fz, -0.3, 0.45, 1.7, 1.5, iron, sides=10)
    arena._add_prism_at(arena.pillar_tris, 0.0, fz, 0.45, 1.35, 0.35, 0.28, iron_lt, sides=8)
    arena._add_prism_at(arena.bell_tris, 0.0, fz, 1.35, 1.60, 0.95, 0.75, iron_lt, sides=10)
    arena._add_quad(arena.glass_tris, (-1.35, 0.52, fz - 0.9), (1.35, 0.52, fz - 0.9), (1.35, 0.52, fz + 0.9), (-1.35, 0.52, fz + 0.9),
                    (0.52, 0.96), (0.98, 0.96), (0.92, 0.22), (0.58, 0.22), (28, 22, 44))
    arena._build_black_rose_cluster(0.0, fz, 30)
    arena._add_octahedron(arena.ember_tris, 0.0, 1.85, fz, 0.14, 0.20, 0.14, (196, 120, 255))

    # 4) Wrought-iron benches + topiary + orchid stands
    for sx, sz in ((-5.4, -2.4), (5.4, -2.4)):
        arena._add_box(arena.pillar_tris, sx, 0.40, 0.54, sz, 1.05, 0.32, iron)
        arena._add_box(arena.pillar_tris, sx, 0.54, 1.05, sz - 0.32, 1.05, 0.08, iron)
        for lx in (-0.85, 0.85):
            arena._add_prism_at(arena.pillar_tris, sx + lx, sz, -0.1, 0.42, 0.07, 0.06, iron, sides=4)
    for tx, tz in ((-6.4, -5.4), (6.4, -5.4)):
        arena._add_prism_at(arena.pillar_tris, tx, tz, 0.0, 1.0, 0.12, 0.10, (52, 66, 52), sides=6)
        arena._add_octahedron(arena.bell_tris, tx, 1.45, tz, 0.55, 0.62, 0.55, leaf)
        arena._add_octahedron(arena.bell_tris, tx, 2.15, tz, 0.38, 0.42, 0.38, (48, 96, 58))
    for ox, oz in ((-3.2, -6.6), (3.2, -6.6)):
        arena._add_prism_at(arena.pillar_tris, ox, oz, 0.0, 0.85, 0.30, 0.24, iron, sides=8)
        arena._add_prism_at(arena.bell_tris, ox, oz, 0.85, 1.15, 0.06, 0.22, rose_dk, sides=7)
        arena._add_octahedron(arena.ember_tris, ox, 1.22, oz, 0.08, 0.10, 0.08, (220, 140, 255))

    # 5) Greenhouse side wings + hedge maze blocks in the background
    for sx in (-13.5, 13.5):
        arena._add_box(arena.spire_tris, sx, -0.5, 3.4, -9.5, 3.2, 2.0, (30, 38, 46))
        arena._add_spire(sx, 3.4, -9.5, 3.4, 1.8, (36, 46, 56), sides=4)
        arena._add_quad(arena.glass_tris, (sx - 2.4, 0.2, -7.48), (sx + 2.4, 0.2, -7.48),
                        (sx + 2.4, 2.8, -7.48), (sx - 2.4, 2.8, -7.48),
                        (0.52, 0.96), (0.98, 0.96), (0.92, 0.22), (0.58, 0.22),
                        (150, 110, 220) if sx < 0 else (90, 200, 190))
    for hx, hz in ((-8.8, -11.5), (-4.4, -12.2), (4.4, -12.2), (8.8, -11.5)):
        arena._add_box(arena.spire_tris, hx, -0.5, 1.6, hz, 1.9, 0.7, (26, 52, 36))

    # 6) Extra rose beds along the front rim (velvet black-rose storytelling)
    for k in range(6):
        deg = -138.0 + k * (96.0 / 5.0)
        a = math.radians(deg)
        arena._build_black_rose_cluster(math.cos(a) * (arena.radius + 1.35), math.sin(a) * (arena.radius + 1.35), k + 40)

    arena.god_rays.append(((-1.4, 10.0, -8.4), (1.4, 10.0, -8.4), (1.8, 0.05, 0.2), (-1.8, 0.05, 0.2),
                           (0.80, 0.86, 0.98, 0.13), 4.9))
    arena.glass_pools.append((0.0, -5.0, 2.6, (0.62, 0.36, 0.88, 0.18)))


# ----------------------------------------------------------------------
# STAGE 9 — Charon's Tidewater Pier : moonlit boarding pier
# Cinematic pass: foreground pier posts, string lanterns, lighthouse beam,
# island cathedral + tall-ship silhouettes, moon-glitter path, nets/crates,
# coastal rocks, gull silhouettes.
# ----------------------------------------------------------------------
def _dress_pier(arena):
    R = arena.radius
    wood_post = (72, 58, 46)
    wood_rail = (98, 80, 64)
    iron = (42, 46, 54)
    amber = (255, 182, 68)

    # 1) Foreground pier posts at screen edges (parallax framing, keeps center clear)
    for sx in (-3.1, 3.1):
        fx, fz = sx, 4.9
        arena._add_prism_at(arena.pillar_tris, fx, fz, -3.8, 3.1, 0.26, 0.22, wood_post, sides=8)
        arena._add_prism_at(arena.pillar_tris, fx, fz, 3.1, 3.45, 0.30, 0.34, wood_rail, sides=8)
        # single side lantern hung inward, high enough to clear the duelists
        arena._add_prism_at(arena.pillar_tris, fx * 0.82, fz - 0.35, 2.9, 3.35, 0.06, 0.05, iron, sides=4)
        arena._add_prism_at(arena.ember_tris, fx * 0.82, fz - 0.35, 2.45, 2.90, 0.12, 0.16, amber, sides=6)
        arena.braziers.append((fx * 0.82, 2.45, fz - 0.35))

    # 2) Lighthouse silhouette + rotating beam + island cathedral + tall ship
    arena._add_prism_at(arena.spire_tris, -19.0, -20.5, -2.0, 7.5, 1.5, 1.0, (30, 32, 42), sides=8)
    arena._add_prism_at(arena.spire_tris, -19.0, -20.5, 7.5, 9.0, 1.0, 0.7, (38, 40, 52), sides=8)
    arena._add_octahedron(arena.ember_tris, -19.0, 8.2, -20.5, 0.45, 0.55, 0.45, (255, 220, 140))
    arena.god_rays.append(((-19.4, 8.2, -20.5), (-18.6, 8.2, -20.5), (-6.0, 0.4, -6.0), (-9.0, 0.4, -7.5),
                           (1.0, 0.88, 0.60, 0.16), 2.2))
    # island cathedral
    arena._add_box(arena.spire_tris, 1.5, -1.5, 2.5, -29.0, 3.4, 1.6, (24, 26, 36))
    arena._add_spire(-0.5, 2.5, -29.0, 1.3, 5.5, (26, 28, 38), sides=4)
    arena._add_spire(3.5, 2.5, -29.0, 1.1, 4.5, (26, 28, 38), sides=4)
    # moored tall-ship silhouette starboard
    arena._add_box(arena.spire_tris, 13.5, -1.8, -0.2, -22.0, 3.2, 0.9, (22, 24, 32))
    for mxi in (12.2, 13.5, 14.8):
        arena._add_prism_at(arena.spire_tris, mxi, -22.0, -0.2, 6.5, 0.10, 0.08, (26, 28, 36), sides=6)
    arena._add_quad(arena.spire_tris, (11.6, 3.0, -22.0), (15.4, 3.0, -22.0), (15.4, 6.2, -22.0), (11.6, 6.2, -22.0),
                    (0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0), (34, 38, 48))

    # 3) Moon-glitter path on the tidewater (emissive quads beyond the jetty)
    for gi in range(5):
        gz = -R - 3.0 - gi * 2.2
        gw = 1.15 - gi * 0.12
        arena._add_quad(arena.ember_tris, (-gw, -0.55, gz - 0.8), (gw, -0.55, gz - 0.8),
                        (gw * 0.8, -0.55, gz + 0.8), (-gw * 0.8, -0.55, gz + 0.8),
                        (0.0, 0.0), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0), (246, 214, 140))

    # 4) Fishing nets + crates + barrels + coiled ropes + anchor
    for nx, nz in ((-4.6, 3.4), (4.6, 3.4)):
        arena._add_box_beam(arena.pillar_tris, (nx - 0.9, 0.05, nz), (nx + 0.9, 1.15, nz), 0.06, 0.06, wood_post)
        arena._add_box_beam(arena.pillar_tris, (nx - 0.9, 1.15, nz), (nx + 0.9, 0.05, nz), 0.05, 0.05, wood_rail)
        arena._add_box(arena.pillar_tris, nx + 1.5, 0.0, 0.62, nz + 0.4, 0.42, 0.40, wood_rail)
        arena._add_prism_at(arena.pillar_tris, nx - 1.6, nz + 0.5, 0.0, 0.75, 0.38, 0.34, wood_post, sides=8)
    arena._add_box(arena.pillar_tris, -1.8, 0.0, 0.55, 4.2, 0.55, 0.48, wood_post)
    arena._add_prism_at(arena.bell_tris, 1.8, 4.2, 0.0, 0.18, 0.45, 0.45, (150, 126, 92), sides=10)

    # 5) Coastal rocks with foam caps on both flanks
    for rx, rz in ((-8.8, -7.6), (-9.6, -4.2), (8.8, -7.6), (9.6, -4.2)):
        arena._add_octahedron(arena.pillar_tris, rx, -0.9, rz, 1.15, 0.85, 0.95, (62, 66, 74))
        arena._add_octahedron(arena.bell_tris, rx, -0.15, rz, 0.85, 0.28, 0.70, (214, 222, 232))

    # 6) Gull silhouettes high above (simple V beams read at 480p)
    for gx, gy, gz in ((-4.5, 8.8, -9.5), (0.5, 9.4, -11.0), (4.8, 8.6, -8.8)):
        arena._add_box_beam(arena.spire_tris, (gx - 0.55, gy, gz), (gx, gy + 0.18, gz), 0.045, 0.045, (28, 30, 38))
        arena._add_box_beam(arena.spire_tris, (gx, gy + 0.18, gz), (gx + 0.55, gy, gz), 0.045, 0.045, (28, 30, 38))

    arena.god_rays.append(((-2.2, 9.4, -10.4), (2.2, 9.4, -10.4), (2.0, 0.05, 0.8), (-2.0, 0.05, 0.8),
                           (0.96, 0.88, 0.66, 0.12), 4.0))
    arena.glass_pools.append((0.0, -6.2, 2.8, (0.98, 0.78, 0.40, 0.22)))


# ----------------------------------------------------------------------
# Entry point
# ----------------------------------------------------------------------
def apply_cinematic_dressing(arena):
    sid = getattr(arena, "stage_id", "saint_veronikas_belfry")
    if sid == "saint_veronikas_belfry":
        _dress_belfry(arena)
    elif sid == "ossuary_catacombs":
        _dress_ossuary(arena)
    elif sid == "maelstrom_brigantine":
        _dress_brigantine(arena)
    elif sid == "weeping_necropolis":
        _dress_necropolis(arena)
    elif sid == "astral_bastion":
        _dress_astral(arena)
    elif sid == "boreal_abbey":
        _dress_boreal(arena)
    elif sid == "celestial_throne":
        _dress_throne(arena)
    elif sid == "sylvan_nave":
        _dress_sylvan(arena)
    elif sid == "obsidian_orangerie":
        _dress_orangerie(arena)
    elif sid == "tidewater_pier":
        _dress_pier(arena)
    else:
        _dress_belfry(arena)
