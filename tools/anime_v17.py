"""v0.00.0.17 character refinement layer: a more stylised, 'Korean-studio' anime read for every fighter.

Applied once, multiplicatively, on top of the per-fighter tables in tools/anime_sculpt.py, tools/fighters_ext.py and
tools/build_characters.py (so every fighter keeps her own identity - only the shared design language moves):

  * HEAD        x1.065 head scale (clamped to 1.24): bigger, more readable heads - about 5.6-5.9 heads tall.
  * EYES        x1.14 eye height (large, soulful anime eyes) and x1.55 eye slant (sharper tsurime / softer tareme
                contrast between fighters: the sign of the existing slant is kept, so each face keeps her mood).
  * FACE        chin taper x1.05 (slimmer V-line jaw), cheek fullness x0.98.
  * BODY        waist x0.96 / hip curve x1.03 (clearer hourglass under the cloth), thighs x1.03,
                hands x1.05 (hands read better at fighting-game camera distance), calves x1.02.
  * HEIGHT      +1.5 % overall stature on every fighter, +0.5 % width.

The pass is idempotent: calling register() twice does nothing the second time.
"""

HEAD_K = 1.065
HEAD_MAX = 1.24
EYE_K = 1.14
SLANT_K = 1.55
CHIN_K = 1.05
CHEEK_K = 0.98
WAIST_K = 0.96
HIP_K = 1.03
THIGH_K = 1.03
HAND_K = 1.05
CALF_K = 1.02
HEIGHT_K = 1.015
WIDTH_K = 1.005

def register(anime_sculpt, build_characters):
    if not getattr(anime_sculpt, "_v17_done", False):
        anime_sculpt._v17_done = True
        _refine_tables(anime_sculpt)
    if not getattr(build_characters, "_v17_done", False):
        build_characters._v17_done = True
        for cid, (h, w, hd) in list(build_characters.CHAR_PROPORTIONS.items()):
            build_characters.CHAR_PROPORTIONS[cid] = (round(h * HEIGHT_K, 4), round(w * WIDTH_K, 4),
                                                      round(min(HEAD_MAX, hd * HEAD_K), 4))


def _refine_tables(anime_sculpt):
    for cid, a in anime_sculpt.ANIME_ARCHETYPES.items():
        a["eye_scale_y"] = round(a["eye_scale_y"] * EYE_K, 4)
        a["eye_slant"] = round(a["eye_slant"] * SLANT_K, 5)
        a["chin_taper"] = round(a["chin_taper"] * CHIN_K, 4)
        a["cheek_full"] = round(a["cheek_full"] * CHEEK_K, 4)
        a["waist_slim"] = round(a["waist_slim"] * WAIST_K, 4)
        a["hip_curve"] = round(a["hip_curve"] * HIP_K, 4)
        a["thigh_full"] = round(a["thigh_full"] * THIGH_K, 4)
    for cid, an in anime_sculpt.ANATOMY.items():
        an["hand_k"] = round(an["hand_k"] * HAND_K, 4)
        an["calf"] = round(an["calf"] * CALF_K, 4)
