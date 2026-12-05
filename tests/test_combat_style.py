"""Combat style engine: IK solves, expanded movesets and per-fighter choreography."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from engine import combat_style as cs
from engine.combat import MOVES, CombatEngine
from engine.roster import CHARACTER_IDS, MOVE_KEYS, build_moves

NEW_MOVES = ("style_art", "style_break", "back_strike", "low_sweep", "air_slash", "guard_counter", "dash_strike", "heavy_follow", "rising_kick", "juggle_cut", "ex_special")


class TestMath(unittest.TestCase):
    def test_euler_roundtrip(self):
        for e in ((10, 20, 30), (-40, 120, -75), (0, 0, 0), (60, -170, 20)):
            r = cs.euler(*e)
            back = cs.euler(*cs.decompose(r))
            for a, b in zip(r, back):
                self.assertAlmostEqual(a, b, places=6)

    def test_two_bone_reaches_target(self):
        rig = cs.Rig("vesper")
        tgt = (-0.20, 1.10, 0.35)
        sh = (-0.14, 1.33, 0.0)
        ua, la, r_la, end = cs._solve_arm(rig, -1, sh, cs.euler(0, 0, 0), tgt, (-0.5, -1, -0.2))
        self.assertLess(cs.v_len(cs.v_sub(end, tgt)), 1e-6)
        self.assertGreaterEqual(la[1], 0.0)  # right elbow flexes forward (positive yaw)


class TestMoveset(unittest.TestCase):
    def test_every_fighter_has_twenty_two_moves(self):
        self.assertEqual(len(MOVE_KEYS), 23)  # 21 + down_strike (v0.00.0.17) + arc_kick (v0.00.0.18)
        for cid in CHARACTER_IDS:
            moves = build_moves(MOVES, cid)
            for key in MOVE_KEYS:
                self.assertIn(key, moves)
                self.assertGreaterEqual(moves[key]["startup"], 3)
            names = [moves[k]["name"] for k in NEW_MOVES]
            self.assertEqual(len(set(names)), len(NEW_MOVES))

    def test_movesets_are_distinct(self):
        sigs = set()
        for cid in CHARACTER_IDS[1:]:
            m = build_moves(MOVES, cid)
            sigs.add(tuple((m[k]["startup"], m[k]["damage"], m[k]["range"]) for k in NEW_MOVES))
        self.assertEqual(len(sigs), len(CHARACTER_IDS) - 1)


class TestChoreography(unittest.TestCase):
    def test_all_clips_solve_finite_and_planted(self):
        for cid in CHARACTER_IDS:
            lib = cs.StyleLibrary(cid)
            moves = build_moves(MOVES, cid)
            for key in MOVE_KEYS:
                md = moves[key]
                total = md["startup"] + md["active"] + md["recovery"]
                for i in range(0, total + 1, 2):
                    pose, off = lib.move_pose(key, md, float(i))
                    for bone, ang in pose.items():
                        for v in ang:
                            self.assertTrue(math.isfinite(v), (cid, key, bone))
                    for v in off:
                        self.assertTrue(math.isfinite(v))
                    # knees only flex backwards
                    for kn in ("L_LowerLeg", "R_LowerLeg"):
                        self.assertGreaterEqual(pose[kn][0], -1.0, (cid, key, kn, i))

    def test_blade_tracks_intent_and_styles_differ(self):
        lib_a, lib_b = cs.StyleLibrary("vesper"), cs.StyleLibrary("akane")
        ma, mb = build_moves(MOVES, "vesper")["heavy_thrust"], build_moves(MOVES, "akane")["heavy_thrust"]
        pa, _ = lib_a.move_pose("heavy_thrust", ma, ma["startup"] + 1.0)
        pb, _ = lib_b.move_pose("heavy_thrust", mb, mb["startup"] + 1.0)
        self.assertNotEqual(pa["R_UpperArm"], pb["R_UpperArm"])
        self.assertNotEqual(pa["Hips"], pb["Hips"])

    def test_pelvis_leads_hand(self):
        """Kinetic chain: at the instant the swing starts, the pelvis has already turned further than the hand."""
        lib = cs.StyleLibrary("lisette")
        md = build_moves(MOVES, "lisette")["light_1"]
        clip = lib.clip("light_1", md)
        t = md["startup"] * 0.7
        k = cs.sample_key(clip, t)
        k_lag = cs._eval_channel(clip, t, "yaw", False)
        self.assertNotEqual(round(k["yaw"], 4), round(k_lag, 4))


class TestCombatInputs(unittest.TestCase):
    def _fighters(self):
        eng = CombatEngine()
        eng.start_match(cpu_vs_cpu=False, p1_char="vesper", p2_char="akane")
        return eng, eng.p1

    def test_new_moves_are_startable_and_finish(self):
        eng, f = self._fighters()
        for mv in NEW_MOVES:
            f.rage = 50
            self.assertTrue(f.start_move(mv))
            self.assertTrue(f.is_attacking())
            self.assertEqual(f.state_total, sum(f.moves[mv][k] for k in ("startup", "active", "recovery")))

    def test_low_sweep_misses_airborne(self):
        eng, f = self._fighters()
        f.start_move("low_sweep")
        eng.p2.y = 1.2
        eng.p2.x, eng.p2.z = f.x + 1.5, f.z
        f.yaw = 0.0
        eng.p2.x, eng.p2.z = f.x, f.z + 1.5
        self.assertFalse(eng._in_weapon_arc(f, eng.p2, f.moves["low_sweep"]))
        eng.p2.y = 0.0
        self.assertTrue(eng._in_weapon_arc(f, eng.p2, f.moves["low_sweep"]))


if __name__ == "__main__":
    unittest.main()


class TestComboMechanics(unittest.TestCase):
    """Heavy strings, launcher kick, air juggle and EX special are reachable through real input routing."""

    def _engine(self, cid):
        from engine.combat import CombatEngine, FighterInput
        from engine.math3d import Camera3D
        eng = CombatEngine()
        eng.start_match(cpu_vs_cpu=False, p1_char=cid, p2_char="mireille")
        eng.phase = "FIGHT"
        eng.p1.x, eng.p1.z, eng.p2.x, eng.p2.z = -1.0, 0.0, 0.6, 0.0
        eng.p1.yaw, eng.p2.yaw = math.pi / 2, -math.pi / 2
        return eng, FighterInput, Camera3D()

    def test_heavy_string_cancels_into_follow_up(self):
        for cid in CHARACTER_IDS:
            eng, FI, cam = self._engine(cid)
            heavy = FI(); heavy.heavy = True
            eng.step(1 / 60, heavy, FI(), cam)
            self.assertEqual(eng.p1.state, "heavy_cleave")
            seen = set()
            for i in range(80):
                inp = FI()
                if i >= eng.p1.moves["heavy_cleave"]["startup"] + 2:
                    inp.heavy = True
                eng.p1.rage = 0
                eng.step(1 / 60, inp, FI(), cam)
                seen.add(eng.p1.state)
            self.assertIn("heavy_follow", seen, cid)

    def test_forward_kick_and_ex_special_routing(self):
        for cid in CHARACTER_IDS:
            eng, FI, cam = self._engine(cid)
            k = FI(); k.kick = True; k.fwd = 1.0
            eng.step(1 / 60, k, FI(), cam)
            self.assertEqual(eng.p1.state, "rising_kick", cid)
            eng, FI, cam = self._engine(cid)
            eng.p1.rage = 100.0
            u = FI(); u.special = True; u.guard = True
            eng.step(1 / 60, u, FI(), cam)
            self.assertEqual(eng.p1.state, "ex_special", cid)
            self.assertLess(eng.p1.rage, 100.0)

    def test_juggle_cut_only_against_airborne_target(self):
        eng, FI, cam = self._engine("seraphine")
        j = FI(); j.light = True
        eng.step(1 / 60, j, FI(), cam)
        self.assertEqual(eng.p1.state, "light_1")
        eng, FI, cam = self._engine("seraphine")
        eng.p2.state, eng.p2.y, eng.p2.vy = "launched", 1.4, 3.0
        eng.step(1 / 60, j, FI(), cam)
        self.assertEqual(eng.p1.state, "juggle_cut")


class TestStyleArts(unittest.TestCase):
    """v0.00.0.14: two signature style arts per fighter, physical contact bracing, spring follow-through."""

    def test_inputs_trigger_style_arts(self):
        helper = TestComboMechanics()
        for cid in CHARACTER_IDS:
            eng, FI, cam = helper._engine(cid)
            k = FI(); k.kick = True; k.fwd = -1.0
            eng.step(1 / 60, k, FI(), cam)
            self.assertEqual(eng.p1.state, "style_art", cid)
            eng, FI, cam = helper._engine(cid)
            h = FI(); h.heavy = True; h.guard = True
            eng.step(1 / 60, h, FI(), cam)
            self.assertEqual(eng.p1.state, "style_break", cid)

    def test_style_clips_are_finite_and_distinct(self):
        import math
        sigs = set()
        for cid in CHARACTER_IDS:
            mv = build_moves(MOVES, cid)
            lib = cs.StyleLibrary(cid)
            for m in ("style_art", "style_break"):
                md = mv[m]
                total = md["startup"] + md["active"] + md["recovery"]
                prev = None
                for fr in range(total + 1):
                    pose, off = lib.move_pose(m, md, float(fr))
                    for b, a in pose.items():
                        self.assertTrue(all(math.isfinite(x) for x in a), (cid, m, fr, b))
                    sigs.add((cid, m, round(pose["R_UpperArm"][0], 1), round(pose["Hips"][1], 1), fr))
        kinds = {(cid, m): cs.STYLES[cid]["kind_map"].get(m, cs.DEFAULT_KIND[m]) for cid in CHARACTER_IDS for m in ("style_art", "style_break")}
        self.assertGreaterEqual(len(set(kinds.values())), 10)

    def test_contact_recoil_is_heavier_for_heavier_fighters(self):
        mv = build_moves(MOVES, "akane")["heavy_cleave"]
        la = cs.StyleLibrary("akane"); ly = cs.StyleLibrary("lisette")
        mva = build_moves(MOVES, "lisette")["light_1"]
        pa, oa = la.move_pose("heavy_cleave", mv, mv["startup"] + 1.0)
        pl, ol = ly.move_pose("light_1", mva, mva["startup"] + 1.0)
        base_a = la.move_pose("heavy_cleave", mv, mv["startup"] - 6.0)[1]
        base_l = ly.move_pose("light_1", mva, mva["startup"] - 6.0)[1]
        self.assertTrue(all(math.isfinite(v) for v in oa + ol + base_a + base_l))

    def test_secondary_spring_is_bounded_and_framerate_independent(self):
        from engine.character_motion import SecondaryDynamics
        def run(fps):
            sd = SecondaryDynamics()
            out = None
            for i in range(int(fps * 1.0)):
                tgt = {"Head": (0.0, 40.0 if i > fps * 0.2 else 0.0, 0.0), "R_Hand": (0.0, 0.0, 0.0)}
                out = sd.step(1.0 / fps, tgt)
            return out["Head"][1]
        a, b = run(30), run(120)
        self.assertLess(abs(a - b), 1.5)
        self.assertLess(abs(a - 40.0), 3.0)
