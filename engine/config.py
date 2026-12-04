"""Configuration, portable paths, resolution presets, and gothic fighter color liveries."""
import json
import os

VERSION = "0.00.0.8"
GAME_TITLE = "Queen's Battleground"
FIGHTER_NAME = "VELIRA"
FIGHTER_TITLE = "THE TOLLING PENITENT"
ARENA_NAME = "SAINT VERONIKA'S BELFRY"
WEAPON_NAME = "TOLLBRAND"

# Portable directory resolution (strictly inside repository folder)
ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(ENGINE_DIR)
DATA_DIR = os.path.join(BASE_DIR, "data")
MODELS_DIR = os.path.join(DATA_DIR, "models")
TEXTURES_DIR = os.path.join(DATA_DIR, "textures")
UI_DIR = os.path.join(DATA_DIR, "ui")
AUDIO_DIR = os.path.join(DATA_DIR, "audio")
CONFIG_PATH = os.path.join(DATA_DIR, "qb_config.json")

# Resolution presets: engineered for crisp readability at both 480p (PS2-era) and 720p
RES_PRESETS = [
    ("720p", 1280, 720),
    ("480p", 854, 480),
]

FIXED_DT = 1.0 / 60.0
ARENA_RADIUS = 6.2
ROUND_TIME = 60.0
ROUNDS_TO_WIN = 2

# 4 Aristocratic Gothic Liveries for Mireille (for instant mirror-match silhouette & hue contrast)
PALETTES = [
    {
        "id": "carmine",
        "name": "NOIR CARMINE",
        "short": "CARMINE",
        "hud_primary": (205, 36, 58),
        "hud_secondary": (244, 198, 152),
        "hud_trim": (214, 172, 108),
        "sword_core": (215, 34, 58),
        "sword_edge": (218, 224, 238),
        "sword_body": (34, 32, 46),
        "sword_trim": (182, 152, 98),
        "trail_inner": (255, 228, 224),
        "trail_outer": (206, 28, 54),
        "aura": (222, 34, 58),
        "eye_iris": (118, 114, 206),
        "mat_shift": {},  # Signature gothic obsidian / carmine / midnight-indigo
    },
    {
        "id": "alabaster",
        "name": "ALABASTER SAINT",
        "short": "ALABASTER",
        "hud_primary": (92, 166, 238),
        "hud_secondary": (224, 240, 255),
        "hud_trim": (206, 218, 238),
        "sword_core": (86, 178, 252),
        "sword_edge": (236, 244, 255),
        "sword_body": (62, 70, 96),
        "sword_trim": (210, 220, 236),
        "trail_inner": (232, 248, 255),
        "trail_outer": (66, 144, 242),
        "aura": (92, 174, 255),
        "eye_iris": (88, 178, 238),
        "mat_shift": {
            "M_hair": ("tint", (0.76, 0.82, 0.94), (138, 144, 166)),       # Moonlit silver-platinum hair
            "M_body": ("invert_dark", (218, 220, 232), (56, 116, 222)),    # Alabaster corset + sapphire piping
            "M_skirt": ("swap_red_to", (62, 134, 232), 1.42),              # Ivory & sapphire velvet pleats
            "M_arm": ("swap_red_to", (62, 134, 232), 1.34),                # Silver-slate sleeves + azure cuff
            "M_legs": ("swap_purple_to", (82, 154, 238), 1.05),            # Glacial slate stockings
            "M_boots": ("tint", (1.28, 1.32, 1.46), (34, 38, 52)),         # Pale silver-slate boots
            "M_accessories": ("swap_red_to", (92, 174, 248), 1.12),
        },
    },
    {
        "id": "mourner",
        "name": "VELVET MOURNER",
        "short": "MOURNER",
        "hud_primary": (166, 86, 236),
        "hud_secondary": (232, 194, 255),
        "hud_trim": (196, 166, 132),
        "sword_core": (182, 74, 248),
        "sword_edge": (226, 218, 242),
        "sword_body": (40, 28, 56),
        "sword_trim": (190, 156, 116),
        "trail_inner": (244, 224, 255),
        "trail_outer": (152, 54, 228),
        "aura": (172, 66, 242),
        "eye_iris": (186, 108, 236),
        "mat_shift": {
            "M_hair": ("tint", (1.24, 0.84, 1.28), (44, 24, 52)),          # Ash-plum lavender hair
            "M_skirt": ("swap_red_to", (162, 62, 218), 1.04),              # Imperial plum pleats
            "M_arm": ("swap_red_to", (162, 62, 218), 1.04),
            "M_body": ("swap_red_to", (174, 78, 224), 1.04),
            "M_accessories": ("swap_red_to", (212, 172, 92), 1.05),        # Tarnished brass accents
        },
    },
    {
        "id": "relic",
        "name": "GILDED RELIC",
        "short": "RELIC",
        "hud_primary": (222, 164, 62),
        "hud_secondary": (252, 234, 176),
        "hud_trim": (238, 198, 118),
        "sword_core": (246, 178, 54),
        "sword_edge": (246, 234, 202),
        "sword_body": (46, 26, 28),
        "sword_trim": (232, 186, 86),
        "trail_inner": (255, 246, 208),
        "trail_outer": (224, 134, 34),
        "aura": (242, 166, 44),
        "eye_iris": (218, 156, 62),
        "mat_shift": {
            "M_hair": ("tint", (0.50, 0.40, 0.44), (10, 8, 10)),           # Raven obsidian hair
            "M_skirt": ("swap_red_to", (218, 156, 48), 1.06),              # Burnished antique gold pleats
            "M_arm": ("swap_red_to", (218, 156, 48), 1.06),
            "M_body": ("swap_red_to", (226, 168, 58), 1.10),
            "M_legs": ("swap_purple_to", (198, 146, 56), 1.04),
            "M_boots": ("tint", (1.16, 0.96, 0.78), (12, 8, 4)),
        },
    },
]


def remap_rgb(r, g, b, rule):
    """Apply a fast deterministic livery remap to an RGB (0..255) triple."""
    if not rule:
        return r, g, b
    mode = rule[0]
    if mode == "tint":
        mul, add = rule[1], rule[2]
        return (
            min(255, max(0, int(r * mul[0] + add[0]))),
            min(255, max(0, int(g * mul[1] + add[1]))),
            min(255, max(0, int(b * mul[2] + add[2]))),
        )
    if mode == "swap_red_to":
        target, bright = rule[1], rule[2]
        redness = max(0, r - max(g, b))
        if redness > 18:
            t = min(1.0, redness / 108.0)
            lum = (0.3 * r + 0.59 * g + 0.11 * b) / 138.0
            nr = r * (1.0 - t) + target[0] * lum * t
            ng = g * (1.0 - t) + target[1] * lum * t
            nb = b * (1.0 - t) + target[2] * lum * t
            return (
                min(255, max(0, int(nr))),
                min(255, max(0, int(ng))),
                min(255, max(0, int(nb))),
            )
        if bright > 1.2 and max(r, g, b) < 115:
            inv = (115 - (r + g + b) / 3.0) * (bright - 1.0) * 2.05
            return (
                min(255, int(r + inv * 0.92)),
                min(255, int(g + inv * 0.94)),
                min(255, int(b + inv * 1.02)),
            )
        return r, g, b
    if mode == "invert_dark":
        ivory, trim = rule[1], rule[2]
        redness = max(0, r - max(g, b))
        if r > 152 and g > 112 and b > 92 and (r - b) < 76:
            return r, g, b
        if redness > 24:
            lum = (r + g + b) / 255.0
            return (
                min(255, int(trim[0] * lum)),
                min(255, int(trim[1] * lum)),
                min(255, int(trim[2] * lum)),
            )
        lum = (r + g + b) / 3.0
        if lum < 120:
            k = 0.66 + (lum / 120.0) * 0.34
            return (
                min(255, int(ivory[0] * k)),
                min(255, int(ivory[1] * k)),
                min(255, int(ivory[2] * k)),
            )
        return r, g, b
    if mode == "swap_purple_to":
        target, bright = rule[1], rule[2]
        if r > 155 and g > 115 and b > 95 and r > b:
            return r, g, b
        purp = max(0, b - g)
        if purp > 18:
            t = min(1.0, purp / 95.0)
            lum = (0.25 * r + 0.45 * g + 0.30 * b) / 115.0
            nr = r * (1.0 - t) + target[0] * lum * t
            ng = g * (1.0 - t) + target[1] * lum * t
            nb = b * (1.0 - t) + target[2] * lum * t
            return (
                min(255, max(0, int(nr * bright))),
                min(255, max(0, int(ng * bright))),
                min(255, max(0, int(nb * bright))),
            )
        return r, g, b
    return r, g, b


def load_user_config():
    """Load portable settings strictly from local ./data/qb_config.json."""
    defaults = {
        "resolution": "720p",
        "renderer": "auto",  # "auto" (OpenGL->SW fallback), "gl", or "sw"
        "muted": False,
        "p1_palette": 0,
        "p2_palette": 1,
        "p1_char": "mireille",
        "p2_char": "isolde",
    }
    try:
        if os.path.isfile(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                defaults.update(saved)
    except Exception:
        pass
    return defaults


def save_user_config(cfg):
    """Save portable settings strictly inside ./data/qb_config.json."""
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass
