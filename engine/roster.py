"""Original fighters derived from concept/new-chars.zip, in archive order.

Only immutable design values live here. build_moves returns isolated per-fighter
frame data; neither mirror matches nor CPU opponents mutate the legacy moveset.
All timings are integer 60 Hz simulation frames. No new runtime dependencies.
"""
from copy import deepcopy

ROSTER = {
    "mireille": dict(name="VELIRA", title="THE TOLLING PENITENT", weapon="Tollbrand", style="All-rounder", concept=0, speed=1.0, damage=1.0, tempo=1.0, reach=1.0, color=(205, 36, 58), hair=(56, 40, 70), cloth=(42, 23, 46), trim=(188, 148, 95)),
    "lisette": dict(name="SELVEDGE", title="THE UNRAVELLING SEAMSTRESS", weapon="Gossamer Shears", style="Rushdown", concept=1, speed=1.16, damage=.80, tempo=.78, reach=.79, color=(128, 225, 174), hair=(105, 194, 154), cloth=(24, 29, 35), trim=(231, 229, 215)),
    "isolde": dict(name="NIVARELLE", title="THE HOARFROST REGENT", weapon="Rimefang", style="Zoner", concept=2, speed=.94, damage=.96, tempo=1.08, reach=1.12, color=(122, 209, 250), hair=(159, 218, 237), cloth=(35, 87, 158), trim=(193, 217, 232)),
    "akane": dict(name="HOZUKI", title="THE CINDER-HORNED", weapon="Kilnbreaker", style="Power", concept=3, speed=.83, damage=1.20, tempo=1.24, reach=1.04, color=(248, 129, 51), hair=(213, 197, 184), cloth=(160, 27, 39), trim=(209, 166, 70)),
    "seraphine": dict(name="EOSYNE", title="THE UNSET DAWN", weapon="Dawnscar", style="All-rounder", concept=4, speed=1.05, damage=.94, tempo=.96, reach=1.02, color=(247, 218, 132), hair=(211, 180, 94), cloth=(222, 218, 196), trim=(182, 139, 59)),
    "nyx": dict(name="LETHEA", title="THE HOLLOW HARVEST", weapon="Gravewhisper", style="Zoner", concept=5, speed=.91, damage=.94, tempo=1.12, reach=1.22, color=(188, 112, 245), hair=(224, 220, 237), cloth=(26, 24, 40), trim=(132, 107, 175)),
    "vesper": dict(name="ISAURE", title="THE BLEEDING ROSE", weapon="Briarneedle", style="Duelist", concept=6, speed=1.10, damage=.90, tempo=.86, reach=.96, color=(230, 69, 109), hair=(36, 28, 48), cloth=(100, 19, 44), trim=(179, 73, 100)),
}
CHARACTER_IDS = tuple(ROSTER)
NEW_CHARACTER_IDS = CHARACTER_IDS[1:]

# Order follows the stable input/state contract shared with AI and Animator.
MOVE_KEYS = ("light_1", "light_2", "light_3", "sidestep_slash", "heavy_cleave", "heavy_thrust", "kick_break", "special_wave", "special_launcher", "super_rites",
             "back_strike", "low_sweep", "air_slash", "guard_counter", "dash_strike",
             "heavy_follow", "rising_kick", "juggle_cut", "ex_special", "style_art", "style_break")
MOVE_NAMES = {
    "lisette": ("SILVER SNIP", "CROSS STITCH", "SEAM RIPPER", "HEM TURN", "GUILLOTINE SHEARS", "NEEDLE POINT", "PIN DROP", "SEVERING THREAD", "RISING STITCH", "A THOUSAND CUTS", "HEM SKIP", "SEAM SLIDE", "PINWHEEL DROP", "BUTTONHOLE RIPOSTE", "TAILOR'S DASH", "SHEARS SNAP", "TAILOR'S HEEL", "STITCH FLURRY", "THREADBARE TEMPEST", "THREAD CARTWHEEL", "SHEAR CLAMP"),
    "isolde": ("FROSTBITE", "GLACIAL CUT", "WINTER WALTZ", "SNOWDRIFT", "FROZEN CROWN", "ICICLE THRUST", "SHATTER STEP", "RIME LANCE", "GLACIAL ASCENT", "WHITEOUT REIGN", "HOARFROST SKIP", "ICE SKATE", "SLEET DIVE", "COLD RIPOSTE", "GLACIER GLIDE", "GLACIER FALL", "FROST HEEL", "SLEET LANCES", "ABSOLUTE ZERO", "RIME PASSATA", "SOVEREIGN'S VERDICT"),
    "akane": ("EMBER TAP", "COAL CRUSH", "FURNACE TURN", "CINDER SWEEP", "MOUNTAIN BREAKER", "IRON PILGRIMAGE", "ONI STOMP", "CINDER SURGE", "CALDERA RISE", "CRIMSON CATACLYSM", "HAFT CHECK", "SCORCHED EARTH", "METEOR HAMMER", "FURNACE REBUKE", "RAMMING CINDER", "MOUNTAIN ECHO", "ONI KNEE-BREAKER", "HAMMER VOLLEY", "CALDERA PULSE", "ONI QUAKE", "EMBER CHARGE"),
    "seraphine": ("DAWN CUT", "HALO RETURN", "GOLDEN HORIZON", "FEATHER TURN", "JUDGMENT", "RAY OF GRACE", "FALLEN HEEL", "DAWNLIGHT", "ASCENDANT WING", "HEAVENFALL", "FEATHER SKIP", "FALLEN ARC", "HEAVEN'S DESCENT", "AEGIS DAWN", "SOLAR RUSH", "HALO REVERSAL", "ASCENDING HEEL", "FEATHERSTORM", "SERAPHIC LANCE", "WING DIVE", "DAWNBREAKER"),
    "nyx": ("DUSK REAP", "SOUL THREAD", "GRAVE ORBIT", "PALE HARVEST", "MIDNIGHT TOLL", "SOUL HOOK", "GRAVE STEP", "WILL-O-WISP", "DEATH'S EMBRACE", "REQUIEM OF SOULS", "DEATH'S SIDESTEP", "ANKLE REAPER", "CROW DIVE", "SOUL SNARE", "SPECTRAL GLIDE", "REAPER'S RETURN", "GRAVE HEEL", "SOUL HARVEST", "DANCE OF THE DEAD", "SCYTHE VAULT", "SOUL REND"),
    "vesper": ("ROSE PRICK", "SCARLET FLECHE", "THORN FLOURISH", "PETAL EVADE", "CRIMSON VOW", "ROYAL RIPOSTE", "COURTLY REBUKE", "BLOOD ROSE", "SCARLET ASCENT", "DANSE MACABRE", "PETAL RETREAT", "THORN SWEEP", "FALLING ROSE", "LA RIPOSTE", "FLECHE", "COUP DE GRACE", "SCARLET HEEL", "PASSATA SOTTO", "VERMILION WALTZ", "ROSE FEINT", "BLOODLETTING FLOURISH"),
}

OVERRIDES = {
    "lisette": {
        "light_1": dict(startup=5, active=4, recovery=10, damage=55),
        "light_2": dict(startup=5, active=4, recovery=10, damage=60),
        "light_3": dict(startup=7, active=7, recovery=17, damage=105, arc_deg=145),
        "special_wave": dict(damage=80, wave_speed=16.0, wave_life=.65, wave_radius=.65, rage_cost=18),
        "super_rites": dict(startup=10, active=26, recovery=24, multi_hits=(10, 16, 22, 28, 34), damage=65, push=2.2, lift=0),
        "back_strike": dict(startup=6, active=8, recovery=14, multi_hits=(6, 11), damage=40, lunge=-2.0, arc_deg=80),
        "low_sweep": dict(startup=9, lunge=5.0, range=2.3, lift=1.6, damage=80),
        "air_slash": dict(startup=5, active=9, multi_hits=(5, 10), damage=48, range=2.2),
        "guard_counter": dict(startup=4, damage=80, recovery=16),
        "dash_strike": dict(startup=5, lunge=8.0, damage=70, range=2.3),
        "heavy_follow": dict(startup=7, active=6, recovery=18, damage=110, range=2.3, arc_deg=170, lunge=3.8),
        "rising_kick": dict(startup=11, damage=70, lift=5.4, range=2.0),
        "juggle_cut": dict(startup=5, multi_hits=(5, 9, 13), active=10, damage=34, range=2.7),
        "ex_special": dict(startup=12, active=22, recovery=22, multi_hits=(12, 17, 22, 27, 32), damage=40, range=2.6, arc_deg=180, push=2.4, rage_cost=33),
    },
    "isolde": {
        "heavy_thrust": dict(range=3.65, arc_deg=21, startup=16),
        "special_wave": dict(startup=18, damage=105, wave_speed=9.2, wave_life=1.55, wave_radius=.72, chill=45, rage_cost=26),
        "special_launcher": dict(lift=7.0, chill=30),
        "super_rites": dict(startup=18, active=26, recovery=28, multi_hits=(18, 29, 40), damage=110, range=3.8, lunge=3.0, chill=75),
        "back_strike": dict(range=3.1, arc_deg=34, damage=62, chill=20),
        "low_sweep": dict(startup=12, lunge=6.0, range=3.1, arc_deg=40, chill=30, damage=88),
        "air_slash": dict(range=3.1, arc_deg=40, damage=90, chill=24),
        "guard_counter": dict(startup=5, range=3.5, arc_deg=30, chill=40, damage=100),
        "dash_strike": dict(lunge=10.5, range=3.5, arc_deg=22, damage=92, recovery=22),
        "heavy_follow": dict(startup=12, range=3.9, arc_deg=22, damage=125, lunge=6.0, chill=30, is_vertical=True),
        "rising_kick": dict(damage=76, lift=5.8, chill=20, range=2.4),
        "juggle_cut": dict(multi_hits=(6, 11), damage=44, range=3.6, arc_deg=70, chill=18),
        "ex_special": dict(startup=17, active=24, recovery=28, multi_hits=(17, 25, 33), damage=72, range=3.8, arc_deg=150, chill=90, rage_cost=38),
    },
    "akane": {
        "heavy_cleave": dict(startup=23, active=9, recovery=31, damage=270, guard_dmg=58, armor=True, lift=4.2),
        "heavy_thrust": dict(startup=20, damage=205, lunge=6.5, armor=True),
        "special_wave": dict(startup=24, damage=150, wave_speed=7.6, wave_life=1.0, wave_radius=1.2, guard_dmg=38),
        "super_rites": dict(startup=25, active=8, recovery=34, multi_hits=(25,), damage=365, range=3.6, arc_deg=180, lift=7.5, lunge=3.0),
        "back_strike": dict(startup=12, active=6, recovery=22, damage=120, lunge=3.5, armor=True, push=6.0, range=2.1, arc_deg=60, lift=1.2),
        "low_sweep": dict(startup=20, recovery=30, damage=150, lift=4.0, range=3.0, arc_deg=150, guard_dmg=40),
        "air_slash": dict(startup=9, damage=160, lunge=2.0, push=5.0, lift=2.0, range=2.7, arc_deg=120),
        "guard_counter": dict(startup=8, damage=150, armor=True, guard_dmg=60, lunge=3.8),
        "dash_strike": dict(startup=9, lunge=9.0, damage=125, armor=True, push=5.4),
        "heavy_follow": dict(startup=15, active=8, recovery=30, damage=225, guard_dmg=50, armor=True, lift=3.0, range=2.9, push=7.0),
        "rising_kick": dict(startup=16, damage=120, lift=5.0, range=2.2, arc_deg=60, armor=False),
        "juggle_cut": dict(startup=8, multi_hits=(8, 15), damage=62, range=3.1, lift=3.8, hitstop=5),
        "ex_special": dict(startup=17, active=20, recovery=32, multi_hits=(17, 25, 33), damage=96, range=3.5, arc_deg=180, armor=True, guard_dmg=50, push=5.0, lift=2.0, rage_cost=40),
    },
    "seraphine": {
        "special_launcher": dict(startup=9, active=8, recovery=24, lift=8.2, lunge=5.4, damage=120, rage_cost=18),
        "special_wave": dict(wave_speed=13.8, wave_life=.9, wave_radius=.8, damage=100),
        "super_rites": dict(startup=14, active=27, recovery=25, multi_hits=(14, 26, 38), damage=110, lift=5.2, range=3.5),
        "back_strike": dict(startup=8, damage=66, lunge=-3.0),
        "low_sweep": dict(range=2.8, arc_deg=140, damage=95),
        "air_slash": dict(startup=6, lunge=5.0, range=3.0, damage=100),
        "guard_counter": dict(damage=100, lift=1.5, range=2.8),
        "dash_strike": dict(lunge=7.5, damage=90, startup=5),
        "heavy_follow": dict(startup=9, active=8, damage=118, arc_deg=170, range=3.0, lunge=3.2, lift=1.2),
        "rising_kick": dict(damage=84, lift=6.6, range=2.3),
        "juggle_cut": dict(startup=5, multi_hits=(5, 9, 13), active=10, damage=38, range=3.2, lift=5.0),
        "ex_special": dict(startup=13, active=22, recovery=24, multi_hits=(13, 21, 29), damage=70, range=3.4, lift=3.0, rage_cost=36),
    },
    "nyx": {
        "light_3": dict(range=3.5, arc_deg=165, startup=15, damage=125),
        "heavy_cleave": dict(range=3.7, arc_deg=105, is_vertical=False, startup=22, recovery=30, damage=190),
        "special_wave": dict(startup=23, wave_speed=6.2, wave_life=1.9, wave_radius=1.12, damage=135, rage_cost=28),
        "super_rites": dict(startup=20, active=26, recovery=30, multi_hits=(20, 31, 42), range=4.0, arc_deg=180, damage=110, lunge=2.2),
        "back_strike": dict(startup=11, range=3.1, arc_deg=110, damage=72, lunge=-2.8),
        "low_sweep": dict(range=3.6, arc_deg=150, damage=105, startup=17),
        "air_slash": dict(range=3.2, arc_deg=120, damage=95),
        "guard_counter": dict(range=3.4, arc_deg=80, damage=100, startup=7),
        "dash_strike": dict(lunge=7.0, range=3.3, arc_deg=90, damage=85),
        "heavy_follow": dict(startup=13, range=3.9, arc_deg=140, damage=135, push=-2.6, lunge=2.0, is_vertical=False),
        "rising_kick": dict(startup=14, damage=80, lift=5.6, range=2.4),
        "juggle_cut": dict(startup=7, multi_hits=(7, 13), damage=46, range=3.7, arc_deg=180),
        "ex_special": dict(startup=19, active=24, recovery=28, multi_hits=(19, 27, 35), damage=74, range=4.1, arc_deg=180, push=-3.0, rage_cost=38),
    },
    "vesper": {
        "light_1": dict(startup=6, range=2.5, arc_deg=25, is_vertical=True, damage=65),
        "heavy_thrust": dict(startup=10, range=3.6, arc_deg=18, damage=175, lunge=10.5, recovery=26),
        "sidestep_slash": dict(startup=8, damage=95, lunge=2.5),
        "special_wave": dict(damage=95, wave_speed=12.5, wave_life=.9, wave_radius=.7, lifesteal=.20, rage_cost=25),
        "super_rites": dict(startup=12, active=25, recovery=27, multi_hits=(12, 23, 34), damage=100, arc_deg=55, lifesteal=.16),
        "back_strike": dict(startup=7, range=3.0, arc_deg=22, is_vertical=True, damage=66, lunge=-3.2),
        "low_sweep": dict(startup=11, range=3.1, arc_deg=24, lunge=7.0, damage=92, lift=1.4),
        "air_slash": dict(startup=6, range=2.9, arc_deg=34, damage=88, lunge=4.0),
        "guard_counter": dict(startup=4, range=3.4, arc_deg=20, damage=110, lunge=6.4),
        "dash_strike": dict(lunge=12.0, range=3.6, arc_deg=18, damage=96, recovery=22),
        "heavy_follow": dict(startup=8, range=3.7, arc_deg=18, damage=130, lunge=9.5, lifesteal=.12, is_vertical=True),
        "rising_kick": dict(startup=11, damage=72, lift=5.6, range=2.1),
        "juggle_cut": dict(startup=5, multi_hits=(5, 9, 13), active=10, damage=36, range=3.3, arc_deg=40),
        "ex_special": dict(startup=13, active=22, recovery=24, multi_hits=(13, 21, 29), damage=66, range=3.4, arc_deg=70, lifesteal=.10, rage_cost=36),
    },
}


# v0.00.0.14 style arts - frame data per fighter (names above; Mireille keeps the base data)
STYLE_ART_OVERRIDES = {
    "lisette": {
        "style_art": dict(startup=8, active=12, recovery=18, multi_hits=(8, 12, 16), damage=30, range=2.2, arc_deg=140, lunge=4.0, push=2.2, hitstun=20),
        "style_break": dict(startup=11, active=5, recovery=20, damage=70, guard_dmg=110, range=1.95, arc_deg=60, lunge=2.6, push=1.8),
    },
    "isolde": {
        "style_art": dict(multi_hits=(), startup=10, active=6, recovery=22, damage=84, range=3.7, arc_deg=20, lunge=8.2, chill=40, is_vertical=False, low=True),
        "style_break": dict(startup=24, active=6, recovery=30, damage=150, range=3.3, arc_deg=44, guard_dmg=95, lift=1.4),
    },
    "akane": {
        "style_art": dict(multi_hits=(), startup=22, active=8, recovery=34, damage=190, range=2.9, arc_deg=150, lift=4.6, armor=True, push=5.0, guard_dmg=40, hitstop=10),
        "style_break": dict(startup=14, active=10, recovery=28, damage=140, range=2.4, arc_deg=70, lunge=8.0, armor=True, push=7.0, guard_dmg=100),
    },
    "seraphine": {
        "style_art": dict(multi_hits=(), startup=14, active=10, recovery=26, damage=112, range=3.3, arc_deg=60, lunge=6.8, lift=2.6, is_vertical=True),
        "style_break": dict(startup=18, active=7, recovery=28, damage=152, range=3.5, arc_deg=100, guard_dmg=100, lift=1.6),
    },
    "nyx": {
        "style_art": dict(startup=13, active=12, recovery=24, multi_hits=(13, 21), damage=58, range=3.7, arc_deg=180, push=-2.4, lunge=1.0),
        "style_break": dict(startup=19, active=7, recovery=30, damage=135, range=3.9, arc_deg=50, push=-4.2, guard_dmg=105, lunge=0.4),
    },
    "vesper": {
        "style_art": dict(multi_hits=(), startup=14, active=5, recovery=18, damage=104, range=3.5, arc_deg=18, lunge=7.4, lifesteal=.15, is_vertical=True),
        "style_break": dict(startup=12, active=6, recovery=24, damage=88, range=2.9, arc_deg=120, guard_dmg=100, lunge=2.0, lifesteal=.08),
    },
}
for _cid, _mv in STYLE_ART_OVERRIDES.items():
    OVERRIDES[_cid].update(_mv)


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
