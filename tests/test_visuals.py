"""Run from the game root: python -m unittest discover -s tests -v."""
import math
import unittest
from engine.animations import Animator, PonytailDynamics, blend_poses, sample_track, ANIM_TRACKS
from engine.mesh import load_character_models

class MotionTests(unittest.TestCase):
    def test_crossfade_uses_shortest_angle(self):
        self.assertEqual(blend_poses({'Hips': (0, 350, 0)}, {'Hips': (0, 10, 0)}, .5, shortest=True)['Hips'][1], 360)

    def test_tracks_keep_authored_turns(self):
        self.assertEqual(blend_poses({'Hips': (0, 0, 0)}, {'Hips': (0, 360, 0)}, .5)['Hips'][1], 180)
        for name, frames in ANIM_TRACKS.items():
            for t, pose, offset in frames:
                sampled, actual_offset = sample_track(name, t)
                for bone, rotation in pose.items():
                    for a, b in zip(sampled[bone], rotation):
                        self.assertAlmostEqual(a, b, places=5)
                self.assertEqual(tuple(round(x, 5) for x in actual_offset), tuple(round(x, 5) for x in offset))

    def test_springs_are_bounded_during_stalls(self):
        hair = PonytailDynamics()
        for i in range(600):
            hair.update(.2 if i % 30 == 0 else 1/60, 50*math.sin(i), 50, 30, 1000, i/60)
            for value in hair.pitch + hair.yaw:
                self.assertTrue(math.isfinite(value))
                self.assertLessEqual(abs(value), 32)
        before = hair.pitch[:]
        hair.update(0, 0, 0, 0, 0, 0)
        self.assertEqual(before, hair.pitch)

    def test_secondary_motion_frame_rates(self):
        results = []
        for fps in (30, 60, 120):
            hair = PonytailDynamics()
            for i in range(fps * 3):
                hair.update(1/fps, 3, 1, 0, 2, (i+1)/fps)
            results.append(hair.pitch)
        for result in results[1:]:
            for a, b in zip(results[0], result):
                self.assertAlmostEqual(a, b, places=5)

    def test_zero_dt_does_not_advance_pose(self):
        animator = Animator()
        first = animator.evaluate(0, 0, 'idle', 0, 0, 0, 0, 0)
        second = animator.evaluate(0, 0, 'walk', 0, 8, 4, 0, 0)
        self.assertEqual(first, second)

    def test_lods_have_valid_cloth_weights(self):
        for model in load_character_models()[:2]:
            self.assertTrue('Skirt_Flow' in model.bone_index or 'Skirt_F' in model.bone_index)
            for part in model.parts:
                for joints, weights in zip(part.jnt, part.wgt):
                    self.assertTrue(all(0 <= j < model.n_bones for j in joints))
                    self.assertAlmostEqual(sum(weights), 1, places=5)
            _, matrices = model.compute_skin_matrices((0, 0, 0), 0, {'Skirt_Flow': (7, 0, 5), 'Skirt_F': (-7, 0, 5), 'Skirt_B': (7, 0, 5)})
            for part in model.parts:
                vertices, _ = model.skin_submesh_py(part, matrices)
                self.assertTrue(all(math.isfinite(c) for v in vertices for c in v))

    def test_cloth_solver_thigh_clearance_and_stability(self):
        from engine.physics import ClothAndHairSolver
        solver = ClothAndHairSolver()
        high_kick = {'L_UpperLeg': (-108.0, 18.0, 22.0), 'R_UpperLeg': (12.0, -12.0, -8.0), 'L_LowerLeg': (8.0, 0.0, 0.0)}
        for i in range(60):
            solver.update(1 / 60.0, high_kick, 2.0, 0.0, 0.0, 180.0, (i + 1) / 60.0)
        # Front-left pleat must lift upward (-rx) to clear the 108-deg kicking thigh!
        self.assertLess(solver.skirt_rx['Skirt_FL'], -40.0)
        # Stall resilience: huge dt & wild inputs stay strictly finite and bounded!
        for i in range(60):
            solver.update(0.25, high_kick, 60.0, -60.0, -40.0, 1400.0, 2.0 + i * 0.25)
        for v in list(solver.skirt_rx.values()) + list(solver.skirt_rz.values()) + solver.hair_l + solver.hair_r + solver.rib_l + solver.rib_r:
            self.assertTrue(math.isfinite(v))
            self.assertLessEqual(abs(v), 66.0)

if __name__ == '__main__':
    unittest.main()
