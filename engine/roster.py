"""Original fighters derived from concept/new-chars.zip, in archive order.

Only immutable design values live here. build_moves returns isolated per-fighter
frame data; neither mirror matches nor CPU opponents mutate the legacy moveset.
All timings are integer 60 Hz simulation frames. No new runtime dependencies.
"""
from copy import deepcopy

ROSTER = {
    "mireille": dict(name="MIREILLE", title="THE PALE CONFESSOR", weapon="Carillon", style="All-rounder", concept=0, speed=1.0, damage=1.0, tempo=1.0, reach=1.0, color=(205, 36, 58), hair=(56, 40, 70), cloth=(42, 23, 46), trim=(188, 148, 95)),
    "lisette": dict(name="LISETTE", title="THE SILKEN BLADE", weapon="Silver Seam", style="Rushdown", concept=1, speed=1.16, damage=.80, tempo=.78, reach=.79, color=(128, 225, 174), hair=(105, 194, 154), cloth=(24, 29, 35), trim=(231, 229, 215)),
    "isolde": dict(name="ISOLDE", title="THE FROST SOVEREIGN", weapon="Winter's Edge", style="Zoner", concept=2, speed=.94, damage=.96, tempo=1.08, reach=1.12, color=(122, 209, 250), hair=(159, 218, 237), cloth=(35, 87, 158), trim=(193, 217, 232)),
    "akane": dict(name="AKANE", title="THE EMBER ONI", weapon="Cinderfall", style="Power", concept=3, speed=.83, damage=1.20, tempo=1.24, reach=1.04, color=(248, 129, 51), hair=(213, 197, 184), cloth=(160, 27, 39), trim=(209, 166, 70)),
    "seraphine": dict(name="SERAPHINE", title="THE FALLEN DAWN", weapon="Daybreak", style="All-rounder", concept=4, speed=1.05, damage=.94, tempo=.96, reach=1.02, color=(247, 218, 132), hair=(211, 180, 94), cloth=(222, 218, 196), trim=(182, 139, 59)),
    "nyx": dict(name="NYX", title="THE PALE REAPER", weapon="Mourning Star", style="Zoner", concept=5, speed=.91, damage=.94, tempo=1.12, reach=1.22, color=(188, 112, 245), hair=(224, 220, 237), cloth=(26, 24, 40), trim=(132, 107, 175)),
    "vesper": dict(name="VESPER", title="THE CRIMSON COUNTESS", weapon="Rosethorn", style="Duelist", concept=6, speed=1.10, damage=.90, tempo=.86, reach=.96, color=(230, 69, 109), hair=(36, 28, 48), cloth=(100, 19, 44), trim=(179, 73, 100)),
}
CHARACTER_IDS = tuple(ROSTER)
NEW_CHARACTER_IDS = CHARACTER_IDS[1:]

# Order follows the stable input/state contract shared with AI and Animator.
MOVE_KEYS = ("light_1", "light_2", "light_3", "sidestep_slash", "heavy_cleave", "heavy_thrust", "kick_break", "special_wave", "special_launcher", "super_rites")
MOVE_NAMES = {
    "lisette": ("SILVER SNIP", "CROSS STITCH", "SEAM RIPPER", "HEM TURN", "GUILLOTINE SHEARS", "NEEDLE POINT", "PIN DROP", "SEVERING THREAD", "RISING STITCH", "A THOUSAND CUTS"),
    "isolde": ("FROSTBITE", "GLACIAL CUT", "WINTER WALTZ", "SNOWDRIFT", "FROZEN CROWN", "ICICLE THRUST", "SHATTER STEP", "RIME LANCE", "GLACIAL ASCENT", "WHITEOUT REIGN"),
    "akane": ("EMBER TAP", "COAL CRUSH", "FURNACE TURN", "CINDER SWEEP", "MOUNTAIN BREAKER", "IRON PILGRIMAGE", "ONI STOMP", "CINDER SURGE", "CALDERA RISE", "CRIMSON CATACLYSM"),
    "seraphine": ("DAWN CUT", "HALO RETURN", "GOLDEN HORIZON", "FEATHER TURN", "JUDGMENT", "RAY OF GRACE", "FALLEN HEEL", "DAWNLIGHT", "ASCENDANT WING", "HEAVENFALL"),
    "nyx": ("DUSK REAP", "SOUL THREAD", "GRAVE ORBIT", "PALE HARVEST", "MIDNIGHT TOLL", "SOUL HOOK", "GRAVE STEP", "WILL-O-WISP", "DEATH'S EMBRACE", "REQUIEM OF SOULS"),
    "vesper": ("ROSE PRICK", "SCARLET FLECHE", "THORN FLOURISH", "PETAL EVADE", "CRIMSON VOW", "ROYAL RIPOSTE", "COURTLY REBUKE", "BLOOD ROSE", "SCARLET ASCENT", "DANSE MACABRE"),
}

OVERRIDES = {
    "lisette": {
        "light_1": dict(startup=5, active=4, recovery=10, damage=55),
        "light_2": dict(startup=5, active=4, recovery=10, damage=60),
        "light_3": dict(startup=7, active=7, recovery=17, damage=105, arc_deg=145),
        "special_wave": dict(damage=80, wave_speed=16.0, wave_life=.65, wave_radius=.65, rage_cost=18),
        "super_rites": dict(startup=10, active=26, recovery=24, multi_hits=(10, 16, 22, 28, 34), damage=65, push=2.2, lift=0),
    },
    "isolde": {
        "heavy_thrust": dict(range=3.65, arc_deg=21, startup=16),
        "special_wave": dict(startup=18, damage=105, wave_speed=9.2, wave_life=1.55, wave_radius=.72, chill=45, rage_cost=26),
        "special_launcher": dict(lift=7.0, chill=30),
        "super_rites": dict(startup=18, active=26, recovery=28, multi_hits=(18, 29, 40), damage=110, range=3.8, lunge=3.0, chill=75),
    },
    "akane": {
        "heavy_cleave": dict(startup=23, active=9, recovery=31, damage=270, guard_dmg=58, armor=True, lift=4.2),
        "heavy_thrust": dict(startup=20, damage=205, lunge=6.5, armor=True),
        "special_wave": dict(startup=24, damage=150, wave_speed=7.6, wave_life=1.0, wave_radius=1.2, guard_dmg=38),
        "super_rites": dict(startup=25, active=8, recovery=34, multi_hits=(25,), damage=365, range=3.6, arc_deg=180, lift=7.5, lunge=3.0),
    },
    "seraphine": {
        "special_launcher": dict(startup=9, active=8, recovery=24, lift=8.2, lunge=5.4, damage=120, rage_cost=18),
        "special_wave": dict(wave_speed=13.8, wave_life=.9, wave_radius=.8, damage=100),
        "super_rites": dict(startup=14, active=27, recovery=25, multi_hits=(14, 26, 38), damage=110, lift=5.2, range=3.5),
    },
    "nyx": {
        "light_3": dict(range=3.5, arc_deg=165, startup=15, damage=125),
        "heavy_cleave": dict(range=3.7, arc_deg=105, is_vertical=False, startup=22, recovery=30, damage=190),
        "special_wave": dict(startup=23, wave_speed=6.2, wave_life=1.9, wave_radius=1.12, damage=135, rage_cost=28),
        "super_rites": dict(startup=20, active=26, recovery=30, multi_hits=(20, 31, 42), range=4.0, arc_deg=180, damage=110, lunge=2.2),
    },
    "vesper": {
        "light_1": dict(startup=6, range=2.5, arc_deg=25, is_vertical=True, damage=65),
        "heavy_thrust": dict(startup=10, range=3.6, arc_deg=18, damage=175, lunge=10.5, recovery=26),
        "sidestep_slash": dict(startup=8, damage=95, lunge=2.5),
        "special_wave": dict(damage=95, wave_speed=12.5, wave_life=.9, wave_radius=.7, lifesteal=.20, rage_cost=25),
        "super_rites": dict(startup=12, active=25, recovery=27, multi_hits=(12, 23, 34), damage=100, arc_deg=55, lifesteal=.16),
    },
}


def character(identifier):
    """Corrupt/old portable settings safely fall back to Mireille."""
    return ROSTER.get(identifier, ROSTER["mireille"])


def build_moves(base, identifier):
    result = deepcopy(base)
    if identifier not in MOVE_NAMES:
        return result
    spec = ROSTER[identifier]
    for key, name in zip(MOVE_KEYS, MOVE_NAMES[identifier]):
        move = result[key]
        move["name"] = name
        for field in ("startup", "active", "recovery"):
            move[field] = max(3, round(move[field] * spec["tempo"]))
        move["damage"] = round(move["damage"] * spec["damage"])
        move["range"] = round(move["range"] * spec["reach"], 3)
        move["effect"] = identifier
        if key not in ("kick_break",):
            move["sfx_swing"] = identifier + ("_super" if key == "super_rites" else "_swing")
        if key.startswith("special") or key == "super_rites":
            move["sfx_hit"] = identifier + "_swing"
        move.update(OVERRIDES.get(identifier, {}).get(key, {}))
    return result


def fighter_palette(identifier, palette_index, palettes):
    source = palettes[palette_index % len(palettes)]
    if identifier == "mireille":
        return source
    spec = character(identifier)
    result = dict(source)
    color = spec["color"]
    if palette_index % 2:
        color = tuple(min(255, int(c * .62 + 68)) for c in color)
    result.update(id=identifier + str(palette_index), name=spec["title"], short=spec["name"],
                  hud_primary=color, hud_secondary=tuple(min(255, c + 45) for c in color),
                  sword_core=color, trail_outer=color, aura=color,
                  trail_inner=tuple(min(255, int(c * .3 + 175)) for c in color),
                  sword_trim=spec["trim"], eye_iris=color, mat_shift={})
    return result
