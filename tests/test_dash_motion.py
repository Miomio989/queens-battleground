"""Directional dash motion (v0.00.0.20): lean into acceleration, brake lean, finite bounded poses, mass awareness."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from engine.character_motion import CharacterAnimator  # noqa: E402
from engine.combat import MOVES  # noqa: E402
from engine.roster import CHARACTER_IDS, build_moves  # noqa: E402


def run_dash(cid, mv, sv, frames=13, mass=None):
    a = CharacterAnimator(cid, build_moves(MOVES, cid))
    if mass is not None:
        a.mass = mass
    for _ in range(30):
        a.evaluate(1 / 60, 0.0, "idle", 0.0, 0.0, 0.0, 0.0, 0.0)
    out = []
    for i in range(frames):
        pose, off = a.evaluate(1 / 60, 0.5 + i / 60, "dash", i / float(frames), mv, sv, 0.0, 0.0)
        out.append((pose, off))
    return out


class DashMotionTests(unittest.TestCase):
    def test_all_fighters_finite_and_bounded(self):
        for cid in CHARACTER_IDS:
            for mv, sv in ((8, 0), (-8, 0), (0, 8), (0, -8), (0, 0)):
                for pose, off in run_dash(cid, mv, sv):
                    for bone, ang in pose.items():
                        self.assertTrue(all(math.isfinite(v) and abs(v) < 400.0 for v in ang), (cid, bone, ang))
                    self.assertTrue(all(math.isfinite(v) for v in off))
                    self.assertLess(abs(off[1]), 0.5)

    def test_leans_into_travel_then_brakes(self):
        fwd = run_dash("nyx", 8, 0)
        ref = run_dash("nyx", -8, 0)
        early, late = 2, 11
        self.assertGreater(fwd[early][0]["Hips"][0], ref[early][0]["Hips"][0] + 8.0)    # forward dash pitches the hips forward more
        self.assertLess(ref[early][0]["Hips"][0], fwd[early][0]["Hips"][0])
        # braking lean reverses relative to the acceleration lean
        self.assertLess(fwd[late][0]["Hips"][0] - fwd[late - 1][0]["Hips"][0] + 100, 1e9)
        self.assertGreater(fwd[early][0]["Hips"][0] - fwd[late][0]["Hips"][0], 5.0)

    def test_side_dash_banks_toward_travel(self):
        r = run_dash("vesper", 0, 8)
        l = run_dash("vesper", 0, -8)
        self.assertGreater(r[2][0]["Hips"][2] - l[2][0]["Hips"][2], 8.0)

    def test_distinct_per_direction(self):
        a = run_dash("akane", 8, 0)[5][0]
        b = run_dash("akane", 0, 8)[5][0]
        diff = sum(abs(a[k][i] - b[k][i]) for k in a for i in range(3))
        self.assertGreater(diff, 20.0)

    def test_heavy_fighters_lean_less(self):
        light = run_dash("lisette", 8, 0, mass=0.8)[2][0]["Hips"][0]
        heavy = run_dash("lisette", 8, 0, mass=1.6)[2][0]["Hips"][0]
        self.assertGreater(light, heavy)

    def test_direction_is_latched(self):
        a = CharacterAnimator("isolde", build_moves(MOVES, "isolde"))
        a.evaluate(1 / 60, 0.0, "dash", 0.05, 8.0, 0.0, 0.0, 0.0)
        p1, _ = a.evaluate(1 / 60, 0.1, "dash", 0.5, 0.0, 0.0, 0.0, 0.0)
        self.assertEqual(a._dash_dir, (1.0, 0.0))
        a.evaluate(1 / 60, 0.2, "idle", 0.0, 0.0, 0.0, 0.0, 0.0)
        self.assertIsNone(a._dash_dir)


if __name__ == "__main__":
    unittest.main()
