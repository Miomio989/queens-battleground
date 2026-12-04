"""Centre-of-mass balance stage of the IK solver (v0.00.0.16): weight is carried over the support foot/feet."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from engine import combat_style as cs  # noqa: E402
from engine.combat import MOVES  # noqa: E402
from engine.roster import CHARACTER_IDS, build_moves  # noqa: E402


def _keys(cid, move_id):
    md = build_moves(MOVES, cid)[move_id]
    clip = cs.build_clip(cid, move_id, md)
    total = md["startup"] + md["active"] + md["recovery"]
    return [cs.sample_key(clip, f) for f in range(0, total + 1, 2)]


class BalanceTests(unittest.TestCase):
    def test_correction_is_bounded_and_finite(self):
        for cid in CHARACTER_IDS:
            rig = cs.Rig(cid)
            for mv in ("light_1", "heavy_cleave", "kick_break", "low_sweep", "rising_kick", "dash_strike"):
                for k in _keys(cid, mv):
                    dx, dz = cs.balance_shift(rig, k)
                    self.assertTrue(math.isfinite(dx) and math.isfinite(dz))
                    self.assertLessEqual(abs(dx), cs.BALANCE_LIMIT[0] + 1e-9)
                    self.assertLessEqual(abs(dz), cs.BALANCE_LIMIT[1] + 1e-9)

    def test_com_error_shrinks_over_the_whole_moveset(self):
        for cid in CHARACTER_IDS:
            rig = cs.Rig(cid)
            before = after = 0.0
            n = 0
            for mv in ("light_1", "light_2", "heavy_cleave", "heavy_thrust", "kick_break", "low_sweep", "rising_kick", "dash_strike", "style_art"):
                for k in _keys(cid, mv):
                    sx, sz = cs.support_centre(rig, k)
                    cx, cz = cs.com_projection(rig, k)
                    dx, dz = cs.balance_shift(rig, k)
                    before += math.hypot(sx - cx, sz - cz)
                    after += math.hypot(sx - cx - dx, sz - cz - dz)
                    n += 1
            self.assertLess(after, before, cid)
            self.assertGreater(n, 50)

    def test_lifted_foot_pulls_weight_to_the_planted_foot(self):
        rig = cs.Rig("zaelith")
        k = cs.ready(cs.Ctx("zaelith"))
        k = dict(k)
        k["O"] = (0.0, k["O"][1], 0.0)
        k["fl"] = (k["fl"][0], k["fl"][1], 0.0)
        k["fr"] = (k["fr"][0], k["fr"][1], 0.16)          # right foot kicking
        sx, _ = cs.support_centre(rig, k)
        self.assertGreater(sx, 0.5 * k["fl"][0] * rig.w)    # support centre sits almost on the left (planted) foot
        dx, _ = cs.balance_shift(rig, k)
        self.assertGreater(dx, 0.0)                          # pelvis shifts toward the planted (left, +x) foot

    def test_feet_stay_planted_after_balancing(self):
        for cid in ("akane", "lisette", "zaelith"):
            rig = cs.Rig(cid)
            k = cs.ready(cs.Ctx(cid))
            _, off_bal = cs.solve_pose(rig, k)
            k2 = dict(k)
            k2["nobalance"] = True
            _, off_raw = cs.solve_pose(rig, k2)
            self.assertLessEqual(abs(off_bal[0] - off_raw[0]), cs.BALANCE_LIMIT[0] + 1e-9)
            self.assertEqual(off_bal[1], off_raw[1])        # no vertical change


if __name__ == "__main__":
    unittest.main()
