"""v0.00.0.19 character refinement layer (on top of tools/anime_v17.py): elegant anatomy + per-fighter expression.

Applied once and multiplicatively to the tables of tools/anime_sculpt.py:

  * ANATOMY   shoulders x0.955 and trapezius x0.90 (a narrower, more feminine shoulder line with a longer, more graceful
              neck - the typical stylised Korean-studio 'swan' silhouette), upper-arm tone x0.94 (athletic fighters keep
              more of it: Akane / Caelithe x0.98), thin waist lines kept (ab x0.95).
  * EXPRESSION each fighter gets her own eye-size bias on top of the shared v17 factor - big, round, innocent eyes for
              Lisette; sly narrowed eyes for Nyx; cold, half-lidded eyes for Isolde; wide serene eyes for Seraphine; ...
              The eyes are the main read of a fighter's mood at fighting-game camera distance, so this is where the
              designs diverge most.
  * JAW       per-fighter chin taper bias (sharp, predatory V for Vesper / Akane / Zaelith, softer for Lisette / Marazel).

Geometry only (tools/rebuild_models.py); textures are untouched.  Idempotent: register() twice does nothing the second time.
"""

SHOULDER_K = 0.955
TRAP_K = 0.90
ARM_K = 0.94
ARM_K_ATHLETIC = {"akane": 0.98, "caelithe": 0.98}
AB_K = 0.95

EYE_BIAS = {
    "lisette": 1.07, "mireille": 1.03, "seraphine": 1.04, "marazel": 1.03, "caelithe": 1.00,
    "zaelith": 0.98, "vesper": 0.97, "akane": 0.97, "isolde": 0.96, "nyx": 0.95,
}
CHIN_BIAS = {
    "vesper": 1.06, "akane": 1.05, "zaelith": 1.05, "nyx": 1.03, "isolde": 1.03,
    "mireille": 1.00, "caelithe": 1.00, "seraphine": 0.99, "marazel": 0.97, "lisette": 0.95,
}


def register(anime_sculpt):
    if getattr(anime_sculpt, "_v19_done", False):
        return
    anime_sculpt._v19_done = True
    for cid, an in anime_sculpt.ANATOMY.items():
        an["shoulder"] = round(an["shoulder"] * SHOULDER_K, 4)
        an["trap"] = round(an["trap"] * TRAP_K, 4)
        an["arm_tone"] = round(an["arm_tone"] * ARM_K_ATHLETIC.get(cid, ARM_K), 4)
        an["ab"] = round(an["ab"] * AB_K, 4)
    for cid, a in anime_sculpt.ANIME_ARCHETYPES.items():
        a["eye_scale_y"] = round(a["eye_scale_y"] * EYE_BIAS.get(cid, 1.0), 4)
        a["chin_taper"] = round(a["chin_taper"] * CHIN_BIAS.get(cid, 1.0), 4)
