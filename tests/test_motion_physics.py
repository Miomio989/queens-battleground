"""Spring-layer physics: stability, mass ordering and frame-rate independence of SecondaryDynamics."""
import math
import os
import unittest

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
from engine.character_motion import SecondaryDynamics  # noqa: E402
from engine.combat_style import MASS  # noqa: E402
from engine.roster import CHARACTER_IDS  # noqa: E402


def step_response(mass, fps, seconds=1.0, jump=40.0):
    sd = SecondaryDynamics(mass)
    sd.step(1 / fps, {"Spine": (0.0, 0.0, 0.0)})
    xs = []
    for i in range(int(seconds * fps)):
        out = sd.step(1 / fps, {"Spine": (jump, 0.0, 0.0)})
        xs.append(out["Spine"][0])
    return xs


class MotionPhysicsTests(unittest.TestCase):
    def test_every_fighter_is_stable_and_settles(self):
        for cid in CHARACTER_IDS:
            xs = step_response(MASS.get(cid, 1.0), 60)
            self.assertTrue(all(math.isfinite(x) for x in xs), cid)
            self.assertLess(max(xs), 40.0 * 1.30, f"{cid} overshoots too much")   # under-damped but bounded
            self.assertAlmostEqual(xs[-1], 40.0, delta=1.0, msg=f"{cid} does not settle")

    def test_heavier_fighters_lag_behind_lighter_ones(self):
        def t_half(mass):
            xs = step_response(mass, 960, 0.3)
            return next(i for i, x in enumerate(xs) if x >= 20.0)
        self.assertGreater(t_half(MASS["akane"]), t_half(MASS["mireille"]))
        self.assertGreater(t_half(MASS["mireille"]), t_half(MASS["lisette"]))

    def test_frame_rate_independent(self):
        a = step_response(1.45, 30)[-1]
        b = step_response(1.45, 144)[-1]
        self.assertAlmostEqual(a, b, delta=0.6)
        ca = step_response(0.7, 30)[14]      # t = 0.5 s
        cb = step_response(0.7, 144)[71]
        self.assertAlmostEqual(ca, cb, delta=2.0)

    def test_scales_are_bounded(self):
        for m in (0.1, 0.7, 1.0, 1.45, 5.0):
            sd = SecondaryDynamics(m)
            self.assertTrue(0.80 <= sd.hz_scale <= 1.14)
            self.assertTrue(-0.04 <= sd.zeta_add <= 0.06)


if __name__ == "__main__":
    unittest.main()
