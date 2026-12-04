"""Automated Tests for 3D Anime Facial Anatomy, Morph Targets, Eye Gaze & Facial Animation.

Verifies:
  - All 7 fighters (LOD0 & LOD1) embed all 8 sculpted 3D facial morph targets + iris_verts
  - Custom Anime Ellipsoid Normal Transfer keeps facial front normals luminous & outward-forward
  - NumPy & pure-Python morph evaluation preserve bind pose at zero weight and deform cleanly when active
  - Eye-gaze UV shifting moves only tagged iris vertices within bounded ranges
  - FacialAnimator determinism, zero-dt freeze, natural autonomous blinking, personality profiles,
    and combat expression transitions (super_rites shout, hitstun wince, ko closure, victory smile, title charm)
  - Headless Software Renderer renders all 7 fighters cleanly across animated expression states
"""
import math
import os
import unittest

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from engine.arena import Arena3D
from engine.combat import CombatEngine
from engine.facial import CHARACTER_FACIAL_PROFILES, MORPH_NAMES, FacialAnimator
from engine.math3d import Camera3D
from engine.mesh import HAS_NUMPY, load_all_character_assets
from engine.renderer_sw import SoftwareRenderer
from engine.roster import CHARACTER_IDS


class AnimeFacialAnatomyAndMorphTests(unittest.TestCase):
    """Verify sculpted 3D anime heads, 8 morph targets, iris gaze verts & anime normal transfer."""

    def test_all_seven_characters_have_all_eight_morphs_and_anime_normals(self):
        assets = load_all_character_assets()
        for cid, (lod0, lod1, _) in assets.items():
            for lod_i, model in ((0, lod0), (1, lod1)):
                head = next(p for p in model.parts if p.name == "M_head")
                # All 8 facial morph targets present and non-empty
                for mname in MORPH_NAMES:
                    self.assertIn(mname, head.morphs, f"{cid} LOD{lod_i} missing morph {mname}")
                    entries = head.morphs[mname]
                    self.assertGreater(len(entries), 4, f"{cid} LOD{lod_i} morph {mname} too sparse")
                    max_disp = 0.0
                    for idx, dx, dy, dz in entries:
                        self.assertTrue(0 <= idx < head.n_verts)
                        self.assertTrue(math.isfinite(dx) and math.isfinite(dy) and math.isfinite(dz))
                        max_disp = max(max_disp, math.sqrt(dx * dx + dy * dy + dz * dz))
                    self.assertGreater(max_disp, 0.001, f"{cid} LOD{lod_i} morph {mname} displacement too tiny")
                    self.assertLess(max_disp, 0.08, f"{cid} LOD{lod_i} morph {mname} displacement exploded")

                # Tagged iris vertices for live 2D eye-gaze tracking
                self.assertGreaterEqual(len(head.iris_verts), 8, f"{cid} LOD{lod_i} missing iris_verts")

                # Verify Anime Ellipsoid Normal Transfer: front-center facial skin normals point
                # cleanly forward (+Z > 0.55) and never deeply downward (ny > -0.15)
                hy_base = model.bind_heads[model.bone_index["Head"]][1]
                checked = 0
                for (x, y, z), (nx, ny, nz) in zip(head.pos, head.norm):
                    if abs(x) < 0.035 and z > 0.06 and (hy_base + 0.015) < y < (hy_base + 0.14):
                        self.assertGreater(nz, 0.55, f"{cid} LOD{lod_i} face normal not forward: {(nx, ny, nz)}")
                        self.assertGreater(ny, -0.15, f"{cid} LOD{lod_i} chin/cheek normal tilted down: {(nx, ny, nz)}")
                        checked += 1
                self.assertGreater(checked, 6, f"{cid} LOD{lod_i} too few checked front face vertices")

    def test_morph_evaluation_identity_deformation_and_gaze_uv_shift(self):
        assets = load_all_character_assets()
        lod0, _, _ = assets["mireille"]
        head = next(p for p in lod0.parts if p.name == "M_head")
        _, skin_mats = lod0.compute_skin_matrices((0.0, 0.0, 0.0), 0.0, {})

        # Pure-Python: zero morphs == bind pose; active mouth_open visibly deforms vertices
        v_zero, _ = lod0.skin_submesh_py(head, skin_mats, facial_weights=FacialAnimator.neutral_weights())
        for a, b in zip(v_zero, head.pos):
            self.assertLess(max(abs(a[i] - b[i]) for i in range(3)), 1e-5)

        v_shout, _ = lod0.skin_submesh_py(head, skin_mats, facial_weights={"mouth_open": 1.0, "brow_angry": 1.0})
        max_delta_py = max(math.dist(a, b) for a, b in zip(v_zero, v_shout))
        self.assertGreater(max_delta_py, 0.005)

        if HAS_NUMPY:
            import numpy as np
            sm_np = np.array(skin_mats, dtype=np.float32).reshape(-1, 4, 4)
            nv_zero, _ = lod0.skin_submesh_np(head, sm_np, facial_weights=FacialAnimator.neutral_weights())
            nv_blink, _ = lod0.skin_submesh_np(head, sm_np, facial_weights={"blink": 1.0})
            self.assertGreater(float(np.max(np.linalg.norm(nv_blink - nv_zero, axis=1))), 0.005)

            # Eye gaze shifts ONLY iris_verts UV coordinates cleanly
            _, uv_gaze = lod0.evaluate_morphs_np(head, None, (0.8, -0.5))
            diff_uv = np.linalg.norm(uv_gaze - head.np_uv, axis=1)
            iris_set = set(head.iris_verts)
            for idx in range(head.n_verts):
                if idx in iris_set:
                    self.assertGreater(float(diff_uv[idx]), 0.004)
                else:
                    self.assertAlmostEqual(float(diff_uv[idx]), 0.0, places=6)


class FacialAnimatorRuntimeTests(unittest.TestCase):
    """Verify FacialAnimator state machine, autonomous blinking & renderer integration."""

    @classmethod
    def setUpClass(cls):
        pygame.init()

    def test_zero_dt_freeze_and_natural_blink_cycle(self):
        fa = FacialAnimator("lisette")
        w0, g0 = fa.evaluate(1 / 60.0, 0.5, "idle", 0.0)
        w1, g1 = fa.evaluate(0.0, 9.9, "super_rites", 0.5)
        self.assertEqual(w0, w1)
        self.assertEqual(g0, g1)

        # Simulate 6 seconds of idle and confirm organic blink reaches peak > 0.9 and reopens < 0.05
        max_b, min_after = 0.0, 1.0
        seen_peak = False
        t = 0.0
        for _ in range(360):
            t += 1 / 60.0
            w, (gx, gy) = fa.evaluate(1 / 60.0, t, "idle", 0.0, title_mode=True)
            for val in w.values():
                self.assertTrue(math.isfinite(val) and 0.0 <= val <= 1.0)
            self.assertTrue(-1.0 <= gx <= 1.0 and -1.0 <= gy <= 1.0)
            if w["blink"] > max_b:
                max_b = w["blink"]
            if max_b > 0.9:
                seen_peak = True
            if seen_peak and w["blink"] < min_after:
                min_after = w["blink"]
        self.assertGreater(max_b, 0.9, "Autonomous blink never closed")
        self.assertLess(min_after, 0.05, "Autonomous blink never reopened")

    def test_combat_state_expressions_and_distinct_profiles(self):
        self.assertEqual(set(CHARACTER_FACIAL_PROFILES.keys()), set(CHARACTER_IDS))
        fa = FacialAnimator("akane")

        # Super Art battle cry: fierce brow_angry + open mouth
        for i in range(25):
            w, _ = fa.evaluate(1 / 60.0, i / 60.0, "super_rites", 0.5)
        self.assertGreater(w["brow_angry"], 0.85)
        self.assertGreater(w["mouth_open"], 0.75)

        # Hitstun wince: high brow_pain, blink squint & mouth_wince
        for i in range(25):
            w, _ = fa.evaluate(1 / 60.0, 1.0 + i / 60.0, "hitstun", 0.4)
        self.assertGreater(w["brow_pain"], 0.80)
        self.assertGreater(w["mouth_wince"], 0.60)

        # KO: gently closed eyes
        for i in range(25):
            w, _ = fa.evaluate(1 / 60.0, 2.0 + i / 60.0, "ko", 1.0)
        self.assertGreater(w["blink"], 0.90)

        # Victory: warm smile & happy eyes
        for i in range(30):
            w, _ = fa.evaluate(1 / 60.0, 3.0 + i / 60.0, "victory", 1.0)
        self.assertGreater(w["mouth_smile"], 0.70)
        self.assertGreater(w["happy_eyes"], 0.50)

    def test_sw_renderer_renders_all_seven_fighters_across_facial_states(self):
        arena = Arena3D()
        assets = load_all_character_assets()
        _, m_lod1, m_sw = assets["mireille"]
        renderer = SoftwareRenderer(426, 240, m_lod1, m_sw, arena)
        cam = Camera3D()
        cam.update_matrices(426, 240)
        combat = CombatEngine()
        for cid in CHARACTER_IDS:
            combat.start_match(True, 0, 1, cid, "mireille")
            for st in ("idle", "super_rites", "hitstun", "victory", "ko"):
                combat.p1.state = st
                combat.p1.state_frames = 8
                combat.p1.state_total = 16
                poly_queue = []
                renderer._enqueue_fighter(
                    combat.p1, cam, poly_queue, (0.4, 0.8, 0.5),
                    title_mode=(st == "idle"), time_now=1.5, dt=1 / 60.0,
                )
                self.assertGreater(len(poly_queue), 40)


if __name__ == "__main__":
    unittest.main()
