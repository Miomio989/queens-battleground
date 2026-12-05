"""v0.00.0.19: GRAPPLE (Heavy + Kick together) - unblockable throw, one distinct move per fighter."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_AUDIODIRVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from engine import combat_style as cs  # noqa: E402
from engine.combat import DASH_CANCEL_NO, MOVES, CombatEngine, FighterInput  # noqa: E402
from engine.math3d import Camera3D  # noqa: E402
from engine.roster import CHARACTER_IDS, MOVE_KEYS, build_moves  # noqa: E402

DT = 1 / 60


def engine_pair(a="seraphine", b="vesper", dist=1.2):
    eng = CombatEngine(None)
    eng.start_match(p1_char=a, p2_char=b)
    cam = Camera3D()
    for _ in range(240):
        eng.step(DT, FighterInput(), FighterInput(), cam)
    p1, p2 = eng.fighters
    p1.x, p1.z, p2.x, p2.z = 0.0, 0.0, 0.0, dist
    return eng, p1, p2, cam


def grab_input():
    inp = FighterInput()
    inp.heavy = True
    inp.kick = True
    return inp


class GrappleTests(unittest.TestCase):
    def test_every_fighter_has_a_distinct_named_clip(self):
        self.assertEqual(MOVE_KEYS[-1], "grapple")
        names, kinds = set(), set()
        for cid in CHARACTER_IDS:
            mv = build_moves(MOVES, cid)["grapple"]
            names.add(mv["name"])
            kinds.add(cs.STYLES[cid]["kind_map"].get("grapple", cs.DEFAULT_KIND["grapple"]))
            self.assertTrue(mv["unblockable"] and mv["throw"])
            total = mv["startup"] + mv["active"] + mv["recovery"]
            lib = cs.StyleLibrary(cid)
            for fr in range(0, total + 1, 2):
                pose, off = lib.move_pose("grapple", mv, float(fr))
                for v in list(off) + [c for t in pose.values() for c in t]:
                    self.assertTrue(math.isfinite(v), (cid, fr))
        self.assertEqual(len(names), len(CHARACTER_IDS))
        self.assertGreaterEqual(len(kinds), 3, "three different choreography archetypes")

    def test_heavy_plus_kick_starts_the_grapple(self):
        eng, p1, p2, cam = engine_pair()
        eng.step(DT, grab_input(), FighterInput(), cam)
        self.assertEqual(p1.state, "grapple")

    def test_single_buttons_are_unchanged(self):
        for attr, move in (("heavy", "heavy_cleave"), ("kick", "kick_break")):
            eng, p1, p2, cam = engine_pair()
            inp = FighterInput()
            setattr(inp, attr, True)
            eng.step(DT, inp, FighterInput(), cam)
            self.assertEqual(p1.state, move)

    def _run(self, eng, cam, frames, inp2=None):
        for _ in range(frames):
            eng.step(DT, FighterInput(), inp2 or FighterInput(), cam)

    def test_grapple_beats_guard_and_throws_the_victim_behind(self):
        eng, p1, p2, cam = engine_pair()
        g = FighterInput()
        g.guard = True
        for _ in range(20):
            eng.step(DT, FighterInput(), g, cam)
        self.assertEqual(p2.state, "guard")
        hp0 = p2.hp
        eng.step(DT, grab_input(), g, cam)
        for _ in range(40):
            eng.step(DT, FighterInput(), g, cam)
            if p2.state == "launched":
                break
        self.assertEqual(p2.state, "launched", "a guarding opponent is still grabbed")
        self.assertLess(p2.hp, hp0)
        self.assertTrue(p2.floor_hit, "the throw spends the one ground bounce")
        self.assertLess(p2.z, p1.z + 0.05, "the victim lands behind the thrower")

    def test_whiffs_against_airborne_and_downed_targets(self):
        for state, y in (("knockdown", 0.0), ("launched", 1.2)):
            eng, p1, p2, cam = engine_pair()
            p2.state, p2.y = state, y
            p2.state_frames = 0
            p2.state_total = 200
            p2.vy = 0.0
            hp0 = p2.hp
            eng.step(DT, grab_input(), FighterInput(), cam)
            for _ in range(10):
                eng.step(DT, FighterInput(), FighterInput(), cam)
            self.assertGreaterEqual(p2.hp, hp0 - 1e-6, state)

    def test_out_of_range_whiff_and_no_dash_cancel(self):
        self.assertIn("grapple", DASH_CANCEL_NO)
        eng, p1, p2, cam = engine_pair(dist=3.4)
        hp0 = p2.hp
        eng.step(DT, grab_input(), FighterInput(), cam)
        self._run(eng, cam, 50)
        self.assertEqual(p2.hp, hp0)

    def test_it_is_slow_to_recover(self):
        for cid in CHARACTER_IDS:
            mv = build_moves(MOVES, cid)["grapple"]
            self.assertGreaterEqual(mv["recovery"], 3 * mv["active"], cid)


if __name__ == "__main__":
    unittest.main()


class TumbleTests(unittest.TestCase):
    def test_launched_body_pitches_with_vertical_velocity_and_is_bounded(self):
        from engine.character_motion import CharacterAnimator
        from engine.roster import build_moves
        an = CharacterAnimator("seraphine", build_moves(MOVES, "seraphine"))
        self.assertGreater(an.tumble_target(6.0), an.tumble_target(0.0))
        self.assertGreater(an.tumble_target(0.0), an.tumble_target(-8.0))
        for vy in (-50.0, -3.0, 0.0, 4.0, 50.0):
            self.assertTrue(-38.0 <= an.tumble_target(vy) <= 22.0)
        base = None
        for i in range(90):
            vy = 6.0 - i * 0.14
            pose, _ = an.evaluate(DT, i * DT, "launched", 0.5, 0.0, 0.0, vy, 0.0)
            for t in pose.values():
                for c in t:
                    self.assertTrue(math.isfinite(c))
        self.assertLess(an._tumble, -10.0, "falling back-first at the end of the arc")
        for i in range(60):
            an.evaluate(DT, i * DT, "idle", 0.0, 0.0, 0.0, 0.0, 0.0)
        self.assertLess(abs(an._tumble), 0.5, "the tumble relaxes once she is no longer airborne")
