"""Witch Time (v0.00.0.20): a dash that swallows a connecting attack slows the attacker, rewards the dodger, then expires."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from engine.combat import (WITCH_COOLDOWN, WITCH_DAMAGE, WITCH_FRAMES, WITCH_SLOW, CombatEngine,  # noqa: E402
                           FighterInput)
from engine.math3d import Camera3D  # noqa: E402


def fight_engine(a="akane", b="nyx"):
    eng = CombatEngine(None)
    eng.start_match(p1_char=a, p2_char=b)
    cam = Camera3D()
    for _ in range(240):
        eng.step(1 / 60, FighterInput(), FighterInput(), cam)
    assert eng.phase == "FIGHT"
    for f in eng.fighters:
        f.state, f.state_frames, f.invuln_frames = "idle", 0, 0
    eng.p1.x, eng.p1.z, eng.p2.x, eng.p2.z = -0.5, 0.0, 0.5, 0.0
    return eng, cam


def dodge_setup():
    """p1 attacks with a light; p2 dashes so that its invulnerable frames cover the active window."""
    eng, cam = fight_engine()
    inp = FighterInput()
    inp.light = True
    eng.step(1 / 60, inp, FighterInput(), cam)
    md = eng.p1.moves[eng.p1.state]
    # dash one tick before the swing turns active
    d = FighterInput()
    for _ in range(md["startup"] - 2):
        eng.step(1 / 60, FighterInput(), FighterInput(), cam)
    d.dash = True
    d.fwd = -1.0
    eng.step(1 / 60, FighterInput(), d, cam)
    return eng, cam


class WitchTimeTests(unittest.TestCase):
    def test_constants_sane(self):
        self.assertTrue(0.1 <= WITCH_SLOW <= 0.5)
        self.assertGreater(WITCH_COOLDOWN, WITCH_FRAMES)
        self.assertGreater(WITCH_DAMAGE, 1.0)

    def test_perfect_dodge_triggers(self):
        eng, cam = fight_engine()
        att, dfn = eng.p1, eng.p2
        att.start_move("light_1")
        dfn.state, dfn.invuln_frames, dfn.state_frames = "dash", 6, 2
        md = att.moves["light_1"]
        att.state_frames = md["startup"]
        eng._apply_melee_check(att, dfn, cam)
        self.assertGreater(eng.witch_frames, 0)
        self.assertEqual(eng.witch_owner, dfn.slot_id)
        self.assertEqual(dfn.banner_text, "WITCH TIME!")
        self.assertEqual(dfn.hp, dfn.MAX_HP)                 # nothing was hit
        self.assertTrue(att.move_hit_done)                   # the swing is spent

    def test_no_witch_without_dash_or_for_throws(self):
        eng, cam = fight_engine()
        att, dfn = eng.p1, eng.p2
        att.start_move("light_1")
        att.state_frames = att.moves["light_1"]["startup"]
        dfn.invuln_frames = 5                                # invulnerable but not dashing (e.g. wake-up)
        eng._apply_melee_check(att, dfn, cam)
        self.assertEqual(eng.witch_frames, 0)
        att.start_move("grapple")
        dfn.state, dfn.invuln_frames = "dash", 5
        self.assertFalse(eng._perfect_dodge(att, dfn, att.moves["grapple"], cam))

    def test_attacker_is_slowed_dodger_is_not(self):
        eng, cam = fight_engine()
        att, dfn = eng.p1, eng.p2
        eng.witch_frames, eng.witch_owner = WITCH_FRAMES, dfn.slot_id
        att.x, dfn.x = -3.0, 3.0                              # out of reach: pure clock comparison
        att.start_move("light_1")
        dfn.start_move("light_1")
        a0, d0 = att.state_frames, dfn.state_frames
        for _ in range(20):
            eng.step(1 / 60, FighterInput(), FighterInput(), cam)
        adv_a, adv_d = att.state_frames - a0, dfn.state_frames - d0
        self.assertGreaterEqual(adv_d, 18)
        self.assertLessEqual(adv_a, 8)
        self.assertGreaterEqual(adv_a, 4)

    def test_expires_and_has_cooldown(self):
        eng, cam = fight_engine()
        att, dfn = eng.p1, eng.p2
        att.start_move("light_1")
        dfn.state, dfn.invuln_frames = "dash", 6
        att.state_frames = att.moves["light_1"]["startup"]
        eng._apply_melee_check(att, dfn, cam)
        for _ in range(WITCH_FRAMES + 2):
            eng.step(1 / 60, FighterInput(), FighterInput(), cam)
        self.assertEqual(eng.witch_frames, 0)
        self.assertEqual(eng.witch_owner, -1)
        self.assertGreater(eng.witch_cd[dfn.slot_id], 0)
        att.start_move("light_1")
        dfn.state, dfn.invuln_frames = "dash", 6
        self.assertFalse(eng._perfect_dodge(att, dfn, att.moves["light_1"], cam))

    def test_dodger_gets_damage_bonus_and_break_on_hit(self):
        eng, cam = fight_engine()
        a, b = eng.p1, eng.p2
        a.start_move("light_1"); b.state, b.state_frames, b.invuln_frames = "idle", 0, 0
        md = a.moves["light_1"]
        base = b.hp
        eng.witch_frames, eng.witch_owner = 40, a.slot_id
        a.state_frames = md["startup"]
        eng._apply_melee_check(a, b, cam)
        bonus = base - b.hp
        eng2, cam2 = fight_engine()
        eng2.p1.start_move("light_1")
        eng2.p1.state_frames = md["startup"]
        base2 = eng2.p2.hp
        eng2._apply_melee_check(eng2.p1, eng2.p2, cam2)
        self.assertGreater(bonus, base2 - eng2.p2.hp)
        # the spell breaks when the dodger is hit
        eng.hitstop_frames = 0
        eng.p1.state = "hitstun"
        eng.step(1 / 60, FighterInput(), FighterInput(), cam)
        self.assertEqual(eng.witch_frames, 0)

    def test_full_input_path_dash_through_swing(self):
        found = False
        for lead in range(0, 6):
            eng, cam = fight_engine()
            inp = FighterInput(); inp.light = True
            eng.step(1 / 60, inp, FighterInput(), cam)
            md = eng.p1.moves[eng.p1.state]
            for _ in range(max(0, md["startup"] - 1 - lead)):
                eng.step(1 / 60, FighterInput(), FighterInput(), cam)
            d = FighterInput(); d.dash = True; d.side = 1.0
            eng.step(1 / 60, FighterInput(), d, cam)
            for _ in range(14):
                eng.step(1 / 60, FighterInput(), FighterInput(), cam)
            if eng.witch_frames > 0 or eng.witch_cd[1] > 0:
                found = True
                break
        self.assertTrue(found, "some dash timing must produce a perfect dodge through the real input path")

    def test_reset_each_round(self):
        eng, cam = fight_engine()
        eng.witch_frames, eng.witch_owner, eng.witch_cd = 50, 0, [100, 100]
        eng.start_round()
        self.assertEqual((eng.witch_frames, eng.witch_owner, eng.witch_cd), (0, -1, [0, 0]))


if __name__ == "__main__":
    unittest.main()
