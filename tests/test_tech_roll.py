"""Ukemi / tech roll (v0.00.0.16): input window, invulnerability, cooldown, AI use and floor clearance of the tumble."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from engine.ai import FighterAI  # noqa: E402
from engine.combat import TECH_WINDOW, CombatEngine, FighterInput  # noqa: E402
from engine.math3d import Camera3D  # noqa: E402
from engine.mesh import RiggedModel  # noqa: E402
from engine.roster import CHARACTER_IDS  # noqa: E402
from engine.animations import TECH_ROLL_POSE  # noqa: E402
from engine.character_motion import CharacterAnimator  # noqa: E402
from engine.combat import MOVES  # noqa: E402
from engine.roster import build_moves  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def knocked_down_engine():
    eng = CombatEngine(None)
    eng.start_match(p1_char="akane", p2_char="zaelith")
    cam = Camera3D()
    for _ in range(200):
        eng.step(1 / 60, FighterInput(), FighterInput(), cam)
        if eng.fighters[0].state == "idle" and eng.fighters[1].state == "idle" and not getattr(eng, "intro_active", False):
            pass
    f = eng.fighters[1]
    f.state, f.state_frames, f.state_total = "knockdown", 0, 32
    f.vx = f.vz = 0.0
    return eng, f, cam


class TechRollTests(unittest.TestCase):
    def test_dash_in_window_rolls_with_invulnerability(self):
        eng, f, cam = knocked_down_engine()
        inp = FighterInput()
        for _ in range(TECH_WINDOW[0] + 1):
            eng.step(1 / 60, FighterInput(), FighterInput(), cam)
        d = FighterInput()
        d.dash = True
        d.side = 1.0
        eng.step(1 / 60, FighterInput(), d, cam)
        self.assertEqual(f.state, "tech_roll")
        self.assertGreater(f.invuln_frames, 8)
        self.assertGreater(f.tech_cooldown, 0)
        self.assertGreater(math.hypot(f.vx, f.vz), 2.0)
        for _ in range(40):
            eng.step(1 / 60, FighterInput(), FighterInput(), cam)
        self.assertEqual(f.state, "idle")

    def test_too_early_or_too_late_does_not_roll(self):
        for wait in (1, TECH_WINDOW[1] + 3):
            eng, f, cam = knocked_down_engine()
            for _ in range(wait):
                eng.step(1 / 60, FighterInput(), FighterInput(), cam)
            d = FighterInput()
            d.dash = True
            eng.step(1 / 60, FighterInput(), d, cam)
            self.assertNotEqual(f.state, "tech_roll", wait)

    def test_cooldown_blocks_second_roll(self):
        eng, f, cam = knocked_down_engine()
        f.tech_cooldown = 100
        for _ in range(TECH_WINDOW[0] + 2):
            eng.step(1 / 60, FighterInput(), FighterInput(), cam)
        d = FighterInput()
        d.dash = True
        eng.step(1 / 60, FighterInput(), d, cam)
        self.assertNotEqual(f.state, "tech_roll")

    def test_tumble_never_sinks_through_the_floor(self):
        for cid in ("lisette", "akane", "zaelith"):
            model = RiggedModel(os.path.join(ROOT, "data", "models", f"{cid}_lod0.qbm"))
            an = CharacterAnimator(cid, build_moves(MOVES, cid))
            names = [b["name"] for b in model.bones]
            lowest = 9.0
            for axis, mv, sd in (("x", 4.0, 0.0), ("z", 0.0, 4.0), ("x", -4.0, 0.0)):
                an._roll_axis = None
                for i in range(0, 19):
                    n = i / 18.0
                    pose = dict(TECH_ROLL_POSE)
                    pose = an.tech_roll_pose(pose, n, mv, sd)
                    w, _ = model.compute_skin_matrices((0, 0, 0), 0.0, pose, root_offset=(0.0, -0.40, 0.0))
                    ys = [m[7] for i, m in enumerate(w) if i and not names[i].startswith(("Ponytail", "Skirt", "Hair", "Wing"))]  # body bones only; cloth/hair are drape-simulated
                    lowest = min(lowest, min(ys))
            # joint origins may be at most a few cm under the floor (limb thickness is carried by the mesh around them)
            self.assertGreater(lowest, -0.08, f"{cid}: lowest joint {lowest:.3f} m")

    def test_ai_uses_tech_roll(self):
        eng, f, cam = knocked_down_engine()
        ai = FighterAI()
        rolled = 0
        for seed in range(40):
            ai.rng.seed(seed)
            f.state, f.state_frames, f.tech_cooldown = "knockdown", 9, 0
            inp = ai.decide(f, eng.fighters[0], 1 / 60)
            rolled += 1 if inp.dash else 0
        self.assertGreater(rolled, 3)
        self.assertLess(rolled, 30)


if __name__ == "__main__":
    unittest.main()
