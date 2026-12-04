"""Bounded fixed-function Elemental 3D VFX for all 6 new fighters (zero shader dependency).

Provides both particle/ring bursts AND lightweight 3D ElementalProp geometry cues
rendered natively in both OpenGL 1.1 and Software Renderer:
  - lisette   : golden spinning tailoring-thread rings & scissor cross-sparks
  - isolde    : erupting 3D jagged translucent crystal ice spires & snowfall
  - akane     : blazing volcanic flame plumes & seismic ember shockwaves
  - seraphine : radiant golden sanctum floor rune circle & ascending light columns
  - nyx       : rotating violet arcane pentagram & twin floating blazing spectral skulls
  - vesper    : swirling scarlet blood-rose tornado vortex & floating crimson petals
"""
import math


class ElementalProp:
    """Lightweight 3D timed elemental VFX entity rendered by both GL 1.1 and SW backends."""

    __slots__ = ("kind", "x", "y", "z", "yaw", "scale", "color", "color2", "life", "max_life", "phase")

    def __init__(self, kind, x, y, z, yaw, scale, color, color2, life=0.85, phase=0.0):
        self.kind = kind
        self.x = x
        self.y = y
        self.z = z
        self.yaw = yaw
        self.scale = scale
        self.color = color
        self.color2 = color2
        self.life = life
        self.max_life = life
        self.phase = phase


def _spawn_prop(engine, prop):
    props = getattr(engine, "elemental_props", None)
    if props is not None:
        props.append(prop)
        if len(props) > 40:
            del props[:-40]


def emit_character_fx(engine, fighter, move):
    """Emit unmistakable signature elemental 3D VFX matched to concept/new-chars.zip."""
    identifier = getattr(fighter, "character_id", "mireille")
    if identifier == "mireille":
        return
    x, y, z = fighter.x, fighter.y, fighter.z
    yaw = fighter.yaw
    fx, fz = math.sin(yaw), math.cos(yaw)
    color = fighter.palette["aura"]
    inner = fighter.palette["trail_inner"]
    state = fighter.state
    is_super = (state == "super_rites")
    is_special = state.startswith("special") or is_super
    is_heavy = state in ("heavy_cleave", "heavy_thrust", "light_3", "sidestep_slash", "low_sweep", "air_slash", "guard_counter", "dash_strike")

    if not (is_special or is_heavy):
        return

    count = 20 if is_super else (12 if is_special else 6)

    if identifier == "lisette":
        # Ref 1.png: Dazzling golden champagne ribbon-thread rings swirling around her!
        gold_outer = (244, 212, 124)
        gold_inner = (255, 248, 214)
        engine.spawn_ring((x, y + 0.95, z), gold_outer, max_rad=2.5 if is_super else 1.75, life=0.45, horizontal=True)
        if is_special:
            engine.spawn_ring((x, y + 1.15, z), gold_inner, max_rad=2.2 if is_super else 1.45, life=0.42, horizontal=False)
            _spawn_prop(engine, ElementalProp("ribbon_vortex", x, y + 0.85, z, yaw, 1.55 if is_super else 1.10, gold_inner, gold_outer, life=0.72 if is_super else 0.48))
        engine.spawn_sparks((x + fx * 0.7, y + 1.0, z + fz * 0.7), gold_inner, count=count, speed=6.2, size=0.055)

    elif identifier == "isolde":
        # Ref 2.png: Towering jagged translucent crystal ice spires & drifting snowfall!
        ice_outer = (84, 188, 255)
        ice_inner = (224, 248, 255)
        if is_super:
            # Coronation ring of 8 towering crystal ice spires erupting around Isolde!
            for n in range(8):
                a = n * math.tau / 8.0 + yaw * 0.3
                rad = 1.35 + (n % 2) * 0.55
                sx, sz = x + math.sin(a) * rad, z + math.cos(a) * rad
                _spawn_prop(engine, ElementalProp("ice_spire", sx, 0.0, sz, a, 1.45 + (n % 3) * 0.32, ice_inner, ice_outer, life=1.15, phase=n * 0.4))
            engine.spawn_ring((x, 0.08, z), ice_outer, max_rad=3.4, life=0.62, horizontal=True)
        elif is_special:
            for k in range(3):
                d = 1.15 + k * 0.65
                _spawn_prop(engine, ElementalProp("ice_spire", x + fx * d, 0.0, z + fz * d, yaw, 0.95 + k * 0.18, ice_inner, ice_outer, life=0.78, phase=k * 0.5))
        # Upward crystalline frost motes
        for n in range(6 if is_special else 3):
            a = n * math.tau / 6.0
            engine.spawn_sparks((x + math.sin(a) * 0.9, y + 0.15, z + math.cos(a) * 0.9), ice_inner, count=2, speed=2.2, size=0.055)
            for p in engine.sparks[-2:]:
                p.vx *= 0.22; p.vz *= 0.22; p.vy = 4.6 + n * 0.25

    elif identifier == "akane":
        # Ref 3.png: Roaring golden-orange volcanic flame plumes & radial ember ground slams!
        fire_core = (255, 224, 96)
        fire_outer = (255, 92, 24)
        engine.spawn_ring((x, 0.08, z), fire_outer, max_rad=3.6 if is_super else 2.2, life=0.55, horizontal=True)
        if is_super:
            engine.spawn_ring((x, 0.14, z), fire_core, max_rad=2.5, life=0.45, horizontal=True)
            for sgn in (-1.0, 1.0):
                px = x + (-fz * sgn) * 1.15 + fx * 0.55
                pz = z + (fx * sgn) * 1.15 + fz * 0.55
                _spawn_prop(engine, ElementalProp("flame_burst", px, 0.0, pz, yaw, 1.55, fire_core, fire_outer, life=0.95, phase=sgn))
        elif is_special or state == "heavy_cleave":
            _spawn_prop(engine, ElementalProp("flame_burst", x + fx * 1.35, 0.0, z + fz * 1.35, yaw, 1.15 if is_special else 0.85, fire_core, fire_outer, life=0.68))
        engine.spawn_sparks((x + fx * 0.9, 0.25, z + fz * 0.9), fire_core, count=count, speed=8.2, size=0.11)

    elif identifier == "seraphine":
        # Ref 4.png: Golden celestial sanctum rune ring, radiant light columns & halo burst!
        gold_core = (255, 250, 214)
        gold_aura = (252, 206, 78)
        engine.spawn_ring((x, 0.10, z), gold_aura, max_rad=2.8 if is_super else 1.85, life=0.62, horizontal=True)
        engine.spawn_ring((x, y + 1.72, z), gold_core, max_rad=1.35, life=0.48, horizontal=True)
        if is_special:
            _spawn_prop(engine, ElementalProp("holy_sigil", x, 0.05, z, yaw, 1.85 if is_super else 1.20, gold_core, gold_aura, life=1.05 if is_super else 0.65))
        engine.spawn_sparks((x, y + 1.15, z), gold_core, count=count, speed=3.6, size=0.065)

    elif identifier == "nyx":
        # Ref 5.png: Rotating violet arcane pentagram underfoot & twin blazing spectral skulls!
        soul_core = (242, 186, 255)
        soul_outer = (178, 56, 245)
        if is_super:
            _spawn_prop(engine, ElementalProp("pentagram", x, 0.06, z, yaw, 2.05, soul_core, soul_outer, life=1.25))
            for sgn in (-1.0, 1.0):
                sx = x + (-fz * sgn) * 1.35 + fx * 0.25
                sz = z + (fx * sgn) * 1.35 + fz * 0.25
                _spawn_prop(engine, ElementalProp("skull_wisp", sx, 1.18, sz, yaw, 1.15, soul_core, soul_outer, life=1.20, phase=sgn * 1.2))
        elif is_special:
            _spawn_prop(engine, ElementalProp("pentagram", x, 0.06, z, yaw, 1.25, soul_core, soul_outer, life=0.72))
            _spawn_prop(engine, ElementalProp("skull_wisp", x + fx * 1.15, 1.10, z + fz * 1.15, yaw, 0.85, soul_core, soul_outer, life=0.75))
        for n in range(3 if is_special else 1):
            a = n * math.tau / 3.0 + yaw
            engine.spawn_ring((x + math.cos(a) * 0.75, 0.55 + n * 0.25, z + math.sin(a) * 0.75), soul_outer, max_rad=1.25, life=0.65, horizontal=False)
        engine.spawn_sparks((x + fx * 0.8, 1.05, z + fz * 0.8), soul_core, count=count, speed=4.4, size=0.075)

    elif identifier == "vesper":
        # Ref 6.png: Swirling scarlet crimson tornado vortex, blood circle & floating rose petals!
        rose_core = (255, 130, 152)
        rose_outer = (212, 22, 54)
        engine.spawn_ring((x, 0.06, z), rose_outer, max_rad=2.5 if is_super else 1.65, life=0.58, horizontal=True)
        if is_special:
            _spawn_prop(engine, ElementalProp("blood_vortex", x, 0.08, z, yaw, 1.75 if is_super else 1.15, rose_core, rose_outer, life=1.05 if is_super else 0.62))
        engine.spawn_sparks((x, y + 1.25, z), rose_outer, count=count, speed=4.2, size=0.105)
        for p in engine.sparks[-count:]:
            p.vy = p.vy * 0.28 + 0.35

    elif identifier == "zaelith":
        # Umbral dancer: indigo moon-crescent afterimages, falling shadow petals, blood-violet mist
        lun_core = (214, 220, 255)
        lun_outer = (92, 104, 255)
        engine.spawn_ring((x, 0.07, z), lun_outer, max_rad=2.7 if is_super else 1.55, life=0.52, horizontal=True)
        for n in range(4 if is_super else 2):
            a = yaw + n * math.tau / (4 if is_super else 2) + 0.6
            engine.spawn_ring((x + math.sin(a) * 0.62, 0.95 + 0.22 * n, z + math.cos(a) * 0.62), lun_core, max_rad=1.35, life=0.34, horizontal=False)
        if is_special:
            _spawn_prop(engine, ElementalProp("pentagram", x, 0.06, z, yaw, 1.6 if is_super else 1.0, lun_core, lun_outer, life=0.9 if is_super else 0.5))
        engine.spawn_sparks((x + fx * 0.7, y + 1.0, z + fz * 0.7), lun_outer, count=count, speed=5.4, size=0.07)

    elif identifier == "marazel":
        # Greywillow ringstaff: spinning verdant rune hoops, drifting leaf motes, root sigil underfoot
        leaf_core = (230, 255, 170)
        leaf_outer = (110, 210, 50)
        for n in range(3 if is_special else 2):
            engine.spawn_ring((x + fx * (0.5 + 0.35 * n), 0.7 + 0.32 * n, z + fz * (0.5 + 0.35 * n)), leaf_outer, max_rad=1.1 + 0.25 * n, life=0.5, horizontal=(n % 2 == 0))
        if is_special:
            _spawn_prop(engine, ElementalProp("holy_sigil", x, 0.05, z, yaw, 1.9 if is_super else 1.15, leaf_core, leaf_outer, life=1.1 if is_super else 0.62))
        engine.spawn_sparks((x + fx * 0.9, y + 1.1, z + fz * 0.9), leaf_core, count=count, speed=3.4, size=0.075)
        for p in engine.sparks[-count:]:
            p.vy = p.vy * 0.4 + 0.25

    elif identifier == "caelithe":
        # Longwatch spear: cyan lumen streaks, pennon wind rings and a ward-lantern sigil
        lum_core = (226, 255, 255)
        lum_outer = (36, 206, 222)
        engine.spawn_ring((x + fx * 0.9, y + 1.1, z + fz * 0.9), lum_outer, max_rad=1.5 if is_super else 0.95, life=0.36, horizontal=False)
        if is_special:
            _spawn_prop(engine, ElementalProp("holy_sigil", x, 0.05, z, yaw, 1.8 if is_super else 1.1, lum_core, lum_outer, life=1.0 if is_super else 0.6))
        engine.spawn_sparks((x + fx * 1.5, y + 1.1, z + fz * 1.5), lum_core, count=count, speed=7.2, size=0.06)

    # Strict upper cap guarantees blazing FPS even during chaotic 5-hit mirror supers
    if len(engine.sparks) > 192:
        del engine.sparks[:-192]
    if len(engine.rings) > 24:
        del engine.rings[:-24]
