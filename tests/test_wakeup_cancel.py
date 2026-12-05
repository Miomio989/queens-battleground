"""v0.00.0.17: wake-up punish (down_strike, ground bounce) and rage-priced dash cancel."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from engine import combat_style as cs  # noqa: E402
from engine.combat import DASH_CANCEL_COST, MOVES, CombatEngine, FighterInput  # noqa: E402
from engine.math3d import Camera3D  # noqa: E402
from engine.roster import CHARACTER_IDS, MOVE_KEYS, MOVE_NAMES, build_moves  # noqa: E402

DT = 1 / 60


def engine_pair(a="seraphine", b="vesper"):
    eng = CombatEngine(None)
    eng.start_match(p1_char=a, p2_char=b)
    cam = Camera3D()
    for _ in range(240):
        eng.step(DT, FighterInput(), FighterInput(), cam)
    p1, p2 = eng.fighters
    p1.x, p1.z, p2.x, p2.z = 0.0, 0.0, 0.0, 1.5
    return eng, p1, p2, cam


def knock_down(f):
    f.state, f.state_frames, f.state_total = "knockdown", 0, 32
    f.vx = f.vz = f.vy = 0.0
    f.y = 0.0


class DownStrikeTests(unittest.TestCase):
    def test_every_fighter_has_a_named_ground_move_with_its_own_clip(self):
        self.assertEqual(MOVE_KEYS[-1], "down_strike")
        names = set()
        for cid in CHARACTER_IDS:
            mv = build_moves(MOVES, cid)["down_strike"]
            self.assertTrue(mv["ground"])
            names.add(mv["name"])
            clip = cs.build_clip(cid, "down_strike", mv)
            self.assertGreaterEqual(len(clip), 4)
        self.assertEqual(len(names), len(CHARACTER_IDS), "every fighter's wake-up move has its own name")
        for cid, tup in MOVE_NAMES.items():
            self.assertEqual(len(tup), len(MOVE_KEYS), cid)

    def test_light_against_a_fallen_opponent_ground_bounces_once(self):
        eng, p1, p2, cam = engine_pair()
        knock_down(p2)
        hp0 = p2.hp
        l = FighterInput()
        l.light = True
        eng.step(DT, l, FighterInput(), cam)
        self.assertEqual(p1.state, "down_strike")
        bounced = False
        for _ in range(60):
            knock_down(p2) if (p2.state == "knockdown" and p2.state_frames > 20 and not p2.floor_hit) else None
            eng.step(DT, FighterInput(), FighterInput(), cam)
            if p2.floor_hit and p2.state == "launched":
                bounced = True
        self.assertTrue(bounced)
        self.assertLess(p2.hp, hp0)
        self.assertGreaterEqual(p2.y, 0.0)

    def test_it_whiffs_against_a_standing_opponent_and_cannot_repeat(self):
        eng, p1, p2, cam = engine_pair()
        mv = p1.moves["down_strike"]
        p1.start_move("down_strike")
        hp0 = p2.hp
        for _ in range(mv["startup"] + mv["active"] + 4):
            eng.step(DT, FighterInput(), FighterInput(), cam)
        self.assertEqual(p2.hp, hp0, "standing target is not hit by a ground-only strike")
        p2.floor_hit = True
        knock_down(p2)
        p1.state = "idle"
        l = FighterInput()
        l.light = True
        eng.step(DT, l, FighterInput(), cam)
        self.assertNotEqual(p1.state, "down_strike", "one wake-up punish per knockdown")

    def test_floor_flag_resets_when_the_victim_gets_up(self):
        eng, p1, p2, cam = engine_pair()
        p2.floor_hit = True
        p2.state = "idle"
        eng.step(DT, FighterInput(), FighterInput(), cam)
        self.assertFalse(p2.floor_hit)

    def test_poses_stay_finite_for_every_fighter(self):
        for cid in CHARACTER_IDS:
            mv = build_moves(MOVES, cid)["down_strike"]
            lib = cs.StyleLibrary(cid)
            total = mv["startup"] + mv["active"] + mv["recovery"]
            for fr in range(0, total + 1, 2):
                pose, off = lib.move_pose("down_strike", mv, fr)
                for v in (list(off) if hasattr(off, "__iter__") else [off]):
                    self.assertTrue(math.isfinite(float(v)), (cid, fr))


class DashCancelTests(unittest.TestCase):
    def _connected_light(self, rage):
        eng, p1, p2, cam = engine_pair()
        p1.rage = rage
        p1.start_move("light_1")
        md = p1.moves["light_1"]
        p1.move_hit_done = True
        p1.state_frames = md["startup"] + md["active"] + 1
        return eng, p1, p2, cam

    def test_cancel_after_a_hit_costs_rage_and_dashes(self):
        eng, p1, p2, cam = self._connected_light(60.0)
        d = FighterInput()
        d.dash = True
        eng.step(DT, d, FighterInput(), cam)
        self.assertEqual(p1.state, "dash")
        self.assertGreater(p1.invuln_frames, 3)
        self.assertEqual(p1.dash_cancels, 1)
        self.assertLessEqual(p1.rage, 60.0 - DASH_CANCEL_COST + 1.0)

    def test_no_cancel_on_whiff_or_without_rage(self):
        eng, p1, p2, cam = self._connected_light(60.0)
        p1.move_hit_done = False
        d = FighterInput()
        d.dash = True
        eng.step(DT, d, FighterInput(), cam)
        self.assertNotEqual(p1.state, "dash")
        eng, p1, p2, cam = self._connected_light(DASH_CANCEL_COST - 5.0)
        eng.step(DT, d, FighterInput(), cam)
        self.assertNotEqual(p1.state, "dash")

    def test_supers_cannot_be_cancelled(self):
        eng, p1, p2, cam = engine_pair()
        p1.rage = 100.0
        p1.start_move("super_rites")
        p1.move_hit_done = True
        p1.state_frames = p1.moves["super_rites"]["startup"] + p1.moves["super_rites"]["active"] + 1
        self.assertFalse(eng._can_dash_cancel(p1))


if __name__ == "__main__":
    unittest.main()
