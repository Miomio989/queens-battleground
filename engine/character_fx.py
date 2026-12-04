"""Bounded fixed-function VFX: six recognizable geometries, no shader dependency."""
import math


def emit_character_fx(engine, fighter, move):
    identifier = getattr(fighter, "character_id", "mireille")
    if identifier == "mireille":
        return
    x, z = fighter.x, fighter.z
    color = fighter.palette["aura"]
    special = fighter.state.startswith("special") or fighter.state == "super_rites"
    if not special:
        return
    count = 16 if fighter.state == "super_rites" else 8
    if identifier == "isolde":
        # Six upward crystalline spokes, instead of the default radial explosion.
        for n in range(6):
            a = n * math.tau / 6
            engine.spawn_sparks((x + math.sin(a) * .8, .1, z + math.cos(a) * .8), color, count=2, speed=2.4, size=.045)
            for p in engine.sparks[-2:]:
                p.vx *= .15; p.vz *= .15; p.vy = 5.5 + n * .2
    elif identifier == "akane":
        engine.spawn_ring((x, .08, z), color, max_rad=3.1, life=.5)
        engine.spawn_sparks((x, .2, z), color, count=count, speed=7.5, size=.13)
    elif identifier == "seraphine":
        engine.spawn_ring((x, .15, z), color, max_rad=2.0, life=.6)
        engine.spawn_ring((x, 1.65, z), (255, 244, 194), max_rad=1.2, life=.45)
        engine.spawn_sparks((x, 1.2, z), color, count=count, speed=2.5, size=.045)
    elif identifier == "nyx":
        for n in range(3):
            a = n * math.tau / 3
            engine.spawn_ring((x + math.cos(a) * .8, .5 + n * .25, z + math.sin(a) * .8), color, max_rad=1.1, life=.7, horizontal=False)
    elif identifier == "vesper":
        engine.spawn_sparks((x, 1.35, z), color, count=count, speed=3.5, size=.12)
        for p in engine.sparks[-count:]:
            p.vy *= .2
        engine.spawn_ring((x, .06, z), color, max_rad=1.9, life=.5)
    else:
        engine.spawn_ring((x, 1.0, z), (247, 235, 191), max_rad=1.7, life=.35, horizontal=False)
        engine.spawn_sparks((x, 1, z), color, count=count, speed=5.5, size=.04)
    # Safety cap keeps even mirrored five-hit supers inexpensive on old machines.
    del engine.sparks[:-192]
    del engine.rings[:-24]
