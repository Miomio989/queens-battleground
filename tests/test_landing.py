"""Impact-scaled landing compression (v0.00.0.16)."""
import os
import unittest

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
from engine.animations import Animator  # noqa: E402
from engine.character_motion import CharacterAnimator  # noqa: E402
from engine.combat import MOVES  # noqa: E402
from engine.roster import build_moves  # noqa: E402


def land(cid, impact):
    a = CharacterAnimator(cid, build_moves(MOVES, cid))
    t = 0.0
    for _ in range(10):
        a.evaluate(1 / 60, t, "idle", 0.0, 0.0, 0.0, 0.0, 0.0)
        t += 1 / 60
    for _ in range(6):
        a.evaluate(1 / 60, t, "jump", 0.5, 0.0, 0.0, -impact, 0.0)
        t += 1 / 60
    lows, n = [], 0
    for _ in range(60):
        _, off = a.evaluate(1 / 60, t, "idle", 0.0, 0.0, 0.0, 0.0, 0.0)
        lows.append(off[1])
        t += 1 / 60
    base = lows[-1]
    return base - min(lows), a._land_total


class LandingTests(unittest.TestCase):
    def test_response_monotonic(self):
        d1, t1 = Animator.landing_response(2.0)
        d2, t2 = Animator.landing_response(6.0)
        self.assertLess(d1, d2)
        self.assertLess(t1, t2)
        self.assertLessEqual(d2, 0.105)
        self.assertGreater(Animator.landing_response(4.0, 1.45)[1], Animator.landing_response(4.0, 0.7)[1])

    def test_hard_fall_dips_deeper_than_hop(self):
        for cid in ("lisette", "akane", "zaelith"):
            hop, _ = land(cid, 3.0)
            fall, _ = land(cid, 7.0)
            self.assertGreater(fall, hop, cid)

    def test_heavy_fighter_recovers_slower(self):
        _, t_light = land("lisette", 5.0)
        _, t_heavy = land("akane", 5.0)
        self.assertGreater(t_heavy, t_light)


if __name__ == "__main__":
    unittest.main()
