"""Configuration, portable paths, resolution presets, and gothic fighter color palettes."""
import json
import os

VERSION = "0.00.0.2"
GAME_TITLE = "Queen's Battleground"

# Portable directory resolution (strictly inside repository folder)
ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(ENGINE_DIR)
DATA_DIR = os.path.join(BASE_DIR, "data")
MODELS_DIR = os.path.join(DATA_DIR, "models")
TEXTURES_DIR = os.path.join(DATA_DIR, "textures")
UI_DIR = os.path.join(DATA_DIR, "ui")
CONFIG_PATH = os.path.join(DATA_DIR, "qb_config.json")

# Resolution presets: designed for crystal readability at both 480p (PS2-era) and 720p
RES_PRESETS = [
    ("720p", 1280, 720),
    ("480p", 854, 480),
]

FIXED_DT = 1.0 / 60.0
ARENA_RADIUS = 6.2
ROUND_TIME = 60.0
ROUNDS_TO_WIN = 2

# 4 Gothic Color Palettes for Vespera (for mirror matches & customization)
# Each palette defines per-material RGB remapping:
#   mode="identity" -> keep original texture
#   mode="recolor"  -> transform pixel (r,g,b) cleanly per material for crisp mirror contrast
PALETTES = [
    {
        "id": "crimson",
        "name": "CRIMSON ECLIPSE",
        "short": "CRIMSON",
        "hud_primary": (225, 36, 62),
        "hud_secondary": (255, 130, 145),
        "sword_core": (255, 35, 65),
        "sword_edge": (215, 222, 238),
        "sword_body": (34, 30, 42),
        "trail_inner": (255, 220, 225),
        "trail_outer": (225, 24, 52),
        "aura": (235, 30, 58),
        "mat_shift": {},  # Original authentic gothic black/crimson/indigo
    },
    {
        "id": "ivory",
        "name": "IVORY REQUIEM",
        "short": "IVORY",
        "hud_primary": (88, 172, 255),
        "hud_secondary": (210, 236, 255),
        "sword_core": (75, 185, 255),
        "sword_edge": (235, 242, 255),
        "sword_body": (64, 70, 96),
        "trail_inner": (225, 245, 255),
        "trail_outer": (55, 140, 255),
        "aura": (80, 170, 255),
        "mat_shift": {
            "M_hair": ("tint", (0.78, 0.84, 0.96), (135, 142, 165)),      # Silver-platinum hair
            "M_body": ("invert_dark", (215, 218, 232), (48, 108, 225)),   # Ivory corset + azure trim
            "M_skirt": ("swap_red_to", (56, 132, 240), 1.45),             # Ivory/sapphire pleated skirt
            "M_arm": ("swap_red_to", (56, 132, 240), 1.35),               # Azure-striped sleeves
            "M_legs": ("swap_purple_to", (72, 155, 245), 1.05),           # Ice-blue striped stockings
            "M_boots": ("tint", (1.25, 1.28, 1.45), (32, 34, 48)),        # Silver-slate boots
            "M_accessories": ("swap_red_to", (85, 175, 255), 1.15),
        },
    },
    {
        "id": "amethyst",
        "name": "AMETHYST NOCTURNE",
        "short": "AMETHYST",
        "hud_primary": (182, 74, 255),
        "hud_secondary": (236, 176, 255),
        "sword_core": (195, 68, 255),
        "sword_edge": (230, 218, 245),
        "sword_body": (42, 26, 56),
        "trail_inner": (245, 215, 255),
        "trail_outer": (165, 42, 245),
        "aura": (185, 60, 255),
        "mat_shift": {
            "M_hair": ("tint", (1.25, 0.72, 1.35), (28, 8, 36)),          # Deep violet hair
            "M_skirt": ("swap_red_to", (185, 58, 235), 1.05),             # Royal amethyst skirt
            "M_arm": ("swap_red_to", (185, 58, 235), 1.05),
            "M_body": ("swap_red_to", (195, 78, 240), 1.05),
            "M_accessories": ("swap_red_to", (225, 180, 68), 1.05),       # Gold clasps
        },
    },
    {
        "id": "sanguine",
        "name": "SANGUINE GOLD",
        "short": "SANGUINE",
        "hud_primary": (242, 176, 48),
        "hud_secondary": (255, 232, 155),
        "sword_core": (255, 185, 38),
        "sword_edge": (250, 236, 195),
        "sword_body": (48, 22, 24),
        "trail_inner": (255, 244, 196),
        "trail_outer": (238, 138, 26),
        "aura": (248, 168, 36),
        "mat_shift": {
            "M_hair": ("tint", (0.55, 0.42, 0.48), (12, 8, 10)),          # Raven obsidian hair
            "M_skirt": ("swap_red_to", (235, 168, 42), 1.08),             # Baroque gold stripes
            "M_arm": ("swap_red_to", (235, 168, 42), 1.08),
            "M_body": ("swap_red_to", (240, 178, 52), 1.12),
            "M_legs": ("swap_purple_to", (215, 152, 48), 1.05),
            "M_boots": ("tint", (1.18, 0.96, 0.78), (12, 8, 4)),
        },
    },
]


def remap_rgb(r, g, b, rule):
    """Apply a fast deterministic palette rule to an RGB (0..255) triple."""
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
        # Detect reddish pixels (crimson accents/stripes) and shift them to target hue
        redness = max(0, r - max(g, b))
        if redness > 18:
            t = min(1.0, redness / 110.0)
            lum = (0.3 * r + 0.59 * g + 0.11 * b) / 140.0
            nr = r * (1.0 - t) + target[0] * lum * t
            ng = g * (1.0 - t) + target[1] * lum * t
            nb = b * (1.0 - t) + target[2] * lum * t
            return (
                min(255, max(0, int(nr))),
                min(255, max(0, int(ng))),
                min(255, max(0, int(nb))),
            )
        # Optionally lift dark gothic cloth toward ivory/silver when bright > 1.2
        if bright > 1.2 and max(r, g, b) < 115:
            inv = (115 - (r + g + b) / 3.0) * (bright - 1.0) * 2.1
            return (
                min(255, int(r + inv * 0.92)),
                min(255, int(g + inv * 0.94)),
                min(255, int(b + inv * 1.02)),
            )
        return r, g, b
    if mode == "invert_dark":
        ivory, trim = rule[1], rule[2]
        redness = max(0, r - max(g, b))
        # Preserve skin tones (warm bright peach: r > 155, g > 115, b > 95)
        if r > 150 and g > 110 and b > 90 and (r - b) < 75:
            return r, g, b
        if redness > 24:
            lum = (r + g + b) / 260.0
            return (
                min(255, int(trim[0] * lum)),
                min(255, int(trim[1] * lum)),
                min(255, int(trim[2] * lum)),
            )
        # Convert black corset leather into aristocratic silver-ivory
        lum = (r + g + b) / 3.0
        if lum < 120:
            k = 0.65 + (lum / 120.0) * 0.35
            return (
                min(255, int(ivory[0] * k)),
                min(255, int(ivory[1] * k)),
                min(255, int(ivory[2] * k)),
            )
        return r, g, b
    if mode == "swap_purple_to":
        target, bright = rule[1], rule[2]
        # Preserve skin tones on upper thighs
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
