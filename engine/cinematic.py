"""Dark-cinematic art direction: one place that defines how every stage is graded.

Reference mood: Demon's Souls / Dark Souls (low-key lighting, pooled torch light, heavy fog),
Legacy of Kain (oppressive gothic silhouettes) and Heretic (dark but saturated accent colour).
Each stage receives one saturated ACCENT that drives its coloured rim light, grade tint and
floor sigils, while everything else is pushed toward deep, desaturated shadow.

apply_stage_grade() is applied exactly once, on import of engine.stages.
"""

# stage id -> (accent rgb 0..255, shadow tint rgb 0..1, vignette strength)
STAGE_ART = {
    "saint_veronikas_belfry": ((230, 50, 72), (0.05, 0.03, 0.10), 0.62),
    "ossuary_catacombs": ((255, 150, 48), (0.09, 0.05, 0.02), 0.66),
    "maelstrom_brigantine": ((60, 255, 176), (0.01, 0.07, 0.07), 0.62),
    "weeping_necropolis": ((255, 60, 92), (0.05, 0.03, 0.09), 0.64),
    "astral_bastion": ((150, 120, 255), (0.05, 0.03, 0.12), 0.60),
    "boreal_abbey": ((70, 230, 255), (0.02, 0.06, 0.11), 0.60),
    "celestial_throne": ((255, 190, 70), (0.05, 0.04, 0.09), 0.60),
    "sylvan_nave": ((120, 255, 90), (0.02, 0.08, 0.04), 0.64),
    "obsidian_orangerie": ((220, 90, 255), (0.07, 0.03, 0.11), 0.62),
    "tidewater_pier": ((255, 160, 60), (0.03, 0.05, 0.09), 0.62),
}
DEFAULT_ART = ((200, 80, 120), (0.04, 0.03, 0.08), 0.60)


def _mul(c, k):
    return tuple(float(x) * k for x in c)


def stage_art(stage_id):
    accent, shadow, vig = STAGE_ART.get(stage_id, DEFAULT_ART)
    return {"accent": accent, "accent_f": tuple(c / 255.0 for c in accent), "shadow_tint": shadow, "vignette": vig}


def apply_stage_grade(stage_id, spec):
    """Darken and tension-grade one stage spec in place (idempotent per spec)."""
    if spec.get("_cinematic"):
        return spec
    L = spec["lighting"]
    art = stage_art(stage_id)
    af = art["accent_f"]
    L["ambient"] = _mul(L["ambient"], 0.46)               # deep shadows, readable silhouettes
    L["key_ambient"] = _mul(L["key_ambient"], 0.70)
    L["key_diffuse"] = _mul(L["key_diffuse"], 0.86)       # v17: slightly brighter key so the faces and costumes read
    L["point_diffuse"] = _mul(L["point_diffuse"], 1.46)     # torches/braziers pool light dramatically (v17: hotter pools)
    L["point_specular"] = _mul(L["point_specular"], 1.28)
    rim = L["rim_diffuse"]
    L["rim_diffuse"] = tuple(rim[i] * 0.28 + af[i] * 0.66 for i in range(3))   # coloured rim = vibrant-in-the-dark (v17: stronger accent)
    L["fog_color"] = tuple(L["fog_color"][i] * 0.62 + art["shadow_tint"][i] * 0.5 for i in range(3))
    L["clear_color"] = _mul(L["clear_color"], 0.6)
    L["fog_start"] = L["fog_start"] * 0.78
    L["fog_end"] = L["fog_end"] * 0.80
    L["sw_fog_rgb"] = tuple(int(c * 0.65) for c in L["sw_fog_rgb"])
    L["relief_strength"] = 1.0
    spec["art"] = art
    spec["_cinematic"] = True
    return spec
