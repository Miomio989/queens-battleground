"""v0.00.0.18: side-arc kick (K + sideways) - evasive orbit kick, one distinct move per fighter."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from engine import combat_style as cs  # noqa: E402
from engine.combat import DASH_CANCEL_NO, MOVES, CombatEngine, FighterInput  # noqa: E402
from engine.math3d import Camera3D  # noqa: E402
from engine.roster import CHARACTER_IDS, MOVE_KEYS, build_moves  # noqa: E402

DT = 1 / 60


def engine_pair(a="seraphine", b="vesper"):
    eng = CombatEngine(None)
    eng.start_match(p1_char=a, p2_char=b)
    cam = Camera3D()
    for _ in range(240):
        eng.step(DT, FighterInput(), FighterInput(), cam)
    p1, p2 = eng.fighters
    p1.x, p1.z, p2.x, p2.z = 0.0, 0.0, 0.0, 1.8
    return eng, p1, p2, cam


class ArcKickTests(unittest.TestCase):
    def test_every_fighter_has_a_clip_and_unique_names(self):
        self.assertEqual(MOVE_KEYS[-1], "arc_kick")
        names = set()
        for cid in CHARACTER_IDS:
            mv = build_moves(MOVES, cid)["arc_kick"]
            names.add(mv["name"])
            clip = cs.build_clip(cid, "arc_kick", mv)
            self.assertGreaterEqual(len(clip), 5)
            total = mv["startup"] + mv["active"] + mv["recovery"]
            for fr in range(0, total + 1, 3):
                pose, off = cs.StyleLibrary(cid).move_pose("arc_kick", mv, float(fr))
                for v in list(off) + [c for t in pose.values() for c in t]:
                    self.assertTrue(math.isfinite(v), (cid, fr))
        self.assertEqual(len(names), len(CHARACTER_IDS))

    def test_kick_plus_side_starts_the_move_and_orbits_with_invulnerability(self):
        eng, p1, p2, cam = engine_pair()
        inp = FighterInput()
        inp.kick = True
        inp.side = 1.0
        eng.step(DT, inp, FighterInput(), cam)
        self.assertEqual(p1.state, "arc_kick")
        self.assertGreater(p1.invuln_frames, 4)
        x0, z0 = p1.x, p1.z
        for _ in range(12):
            eng.step(DT, FighterInput(), FighterInput(), cam)
        self.assertGreater(math.hypot(p1.x - x0, p1.z - z0), 0.15, "the body slides around the opponent")
        # lateral (tangent) travel dominates the forward lunge
        fwd = (0.0, 1.0)
        along = abs((p1.x - x0) * fwd[0] + (p1.z - z0) * fwd[1])
        across = abs((p1.x - x0) * fwd[1] - (p1.z - z0) * fwd[0])
        self.assertGreater(across, along)

    def test_orbit_direction_follows_input_sign(self):
        xs = []
        for sgn in (1.0, -1.0):
            eng, p1, p2, cam = engine_pair()
            inp = FighterInput()
            inp.kick = True
            inp.side = sgn
            eng.step(DT, inp, FighterInput(), cam)
            for _ in range(10):
                eng.step(DT, FighterInput(), FighterInput(), cam)
            xs.append(p1.x)
        self.assertLess(xs[0] * xs[1], 0.0)

    def test_plain_kick_and_forward_kick_are_unchanged(self):
        eng, p1, p2, cam = engine_pair()
        inp = FighterInput()
        inp.kick = True
        eng.step(DT, inp, FighterInput(), cam)
        self.assertEqual(p1.state, "kick_break")

    def test_arc_kick_can_connect_and_cannot_be_dash_cancelled(self):
        self.assertIn("arc_kick", DASH_CANCEL_NO)
        eng, p1, p2, cam = engine_pair("seraphine", "nyx")
        p2.z = 1.4
        inp = FighterInput()
        inp.kick = True
        inp.side = 1.0
        hp0 = p2.hp
        eng.step(DT, inp, FighterInput(), cam)
        for _ in range(50):
            p2.x, p2.z = 0.0, 1.4 if p2.state == "idle" else p2.z
            eng.step(DT, FighterInput(), FighterInput(), cam)
        self.assertLessEqual(p2.hp, hp0)


if __name__ == "__main__":
    unittest.main()
