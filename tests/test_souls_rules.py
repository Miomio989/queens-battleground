"""Souls-style combat rules: backstab and riposte criticals (v0.00.0.13)."""
import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from engine.combat import CombatEngine
from engine.math3d import Camera3D


class SoulsRulesTests(unittest.TestCase):
    def setUp(self):
        self.eng = CombatEngine()
        self.eng.start_match(cpu_vs_cpu=True, p1_char="mireille", p2_char="akane")
        self.cam = Camera3D()
        self.att, self.dfn = self.eng.p1, self.eng.p2
        self.md = self.att.moves["light_1"]

    def _hit(self):
        self.dfn.hp = self.dfn.MAX_HP
        self.dfn.state, self.dfn.state_frames, self.dfn.invuln_frames = "idle", 0, 0
        self.att.combo_hits = 0
        self.eng._deliver_hit(self.att, self.dfn, self.md, (0.0, 1.0, 0.0), 0.0, self.cam)
        return self.dfn.MAX_HP - self.dfn.hp

    def test_backstab_is_a_critical(self):
        self.att.x, self.dfn.x = -2.0, 0.0
        self.dfn.yaw = -math.pi * 0.5          # faces the attacker (-x)
        front = self._hit()
        self.dfn.yaw = math.pi * 0.5           # faces away from the attacker
        back = self._hit()
        self.assertGreater(back, front * 1.3)
        self.assertEqual(self.att.banner_text, "BACKSTAB!")

    def test_riposte_after_repel_is_a_critical(self):
        self.att.x, self.dfn.x = -2.0, 0.0
        self.dfn.yaw = -math.pi * 0.5
        base = self._hit()
        self.dfn.hp = self.dfn.MAX_HP
        self.dfn.state, self.dfn.state_frames, self.dfn.riposte_open = "guard_crush", 3, True
        self.eng._deliver_hit(self.att, self.dfn, self.md, (0.0, 1.0, 0.0), 0.0, self.cam)
        dmg = self.dfn.MAX_HP - self.dfn.hp
        self.assertGreater(dmg, base * 1.4)
        self.assertEqual(self.att.banner_text, "RIPOSTE!")
        self.assertFalse(self.dfn.riposte_open)


if __name__ == "__main__":
    unittest.main()
