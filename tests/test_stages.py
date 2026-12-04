"""Automated 10-Stage Scenery, 3D Architecture, Texture, Preview & Runtime Tests.

Verifies all 10 stages (Saint Veronika's Belfry + 9 stages from concept/new-stages.zip):
  - Stage registry completeness, concept mapping (0..9), and safe fallback
  - All 40 stage textures (floor, wall, trim, sky) present with Power-of-Two dimensions
  - Distinct 3D stage geometry, outward floor normals, landmark meshes, lighting rigs & particle stability
  - All 10 textured in-game stage renders (1280x720 RGB) present in visuals-preview/
  - Headless Software Renderer cycling and fighting across all 10 stages
"""
import math
import os
import unittest

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
from PIL import Image

from engine.arena import Arena3D, compute_tri_normal
from engine.config import BASE_DIR, TEXTURES_DIR
from engine.game import QueensBattlegroundApp
from engine.stages import NEW_STAGE_IDS, STAGE_IDS, STAGES, get_stage_spec


class StageArchitectureAndAssetTests(unittest.TestCase):
    """Verify all 10 stage specs, 40 textures, 3D geometry, and visuals-preview renders."""

    def test_stage_registry_and_fallback(self):
        self.assertEqual(len(STAGE_IDS), 10)
        self.assertEqual(len(NEW_STAGE_IDS), 9)
        self.assertEqual({STAGES[s]["concept"] for s in STAGE_IDS}, set(range(10)))
        self.assertEqual(get_stage_spec("nonexistent_stage")["id"], "saint_veronikas_belfry")

    def test_all_stage_textures_present_and_pot(self):
        total_new_bytes = 0
        for sid in STAGE_IDS:
            tmap = STAGES[sid]["textures"]
            for role in ("floor", "wall", "trim", "sky"):
                fname = tmap[role]
                path = os.path.join(TEXTURES_DIR, fname)
                self.assertTrue(os.path.isfile(path), f"Missing {sid}.{role} texture: {fname}")
                if sid in NEW_STAGE_IDS:
                    total_new_bytes += os.path.getsize(path)
                with Image.open(path) as im:
                    w, h = im.size
                    self.assertEqual(w & (w - 1), 0, f"{fname} width {w} is not Power-of-Two")
                    self.assertEqual(h & (h - 1), 0, f"{fname} height {h} is not Power-of-Two")
        self.assertLess(total_new_bytes, 5_500_000, "Stage albedo/sky textures must stay compact for the 60 MB budget")

    def test_all_ten_stages_build_distinct_valid_3d_geometry(self):
        arena = Arena3D()
        fingerprints = set()
        for sid in STAGE_IDS:
            arena.set_stage(sid)
            self.assertEqual(arena.stage_id, sid)
            self.assertEqual(len(arena.floor_tris), 200)
            self.assertGreater(len(arena.rim_tris), 100)
            self.assertGreater(len(arena.pillar_tris), 200, f"{sid} pillar_tris too sparse")
            self.assertGreater(len(arena.bell_tris), 200, f"{sid} landmark bell_tris too sparse")
            self.assertGreaterEqual(len(arena.braziers), 4)
            self.assertGreaterEqual(len(arena.god_rays), 2)
            self.assertGreaterEqual(len(arena.glass_pools), 3)

            # Verify floor triangles have upward (+Y) outward normals
            for v0, v1, v2, *_ in arena.floor_tris[:16]:
                nx, ny, nz = compute_tri_normal(v0, v1, v2)
                self.assertGreater(ny, 0.99)

            # Verify all vertices are finite across all geometry groups
            for grp in (arena.floor_tris, arena.rim_tris, arena.pillar_tris, arena.bell_tris, arena.spire_tris, arena.glass_tris, arena.ember_tris):
                for v0, v1, v2, *_ in grp:
                    for vv in (v0, v1, v2):
                        self.assertTrue(all(math.isfinite(c) for c in vv))

            # Advance weather particles 60 frames and verify finite coordinates
            for _ in range(60):
                arena.update(1.0 / 60.0)
            for e in arena.embers:
                self.assertTrue(all(math.isfinite(c) for c in e[:3]))
            for p in arena.petals:
                self.assertTrue(all(math.isfinite(c) for c in p[:3]))

            fingerprints.add((len(arena.pillar_tris), len(arena.bell_tris), len(arena.spire_tris), len(arena.glass_tris)))
        self.assertEqual(len(fingerprints), 10, "Every stage must have a unique 3D architectural geometry fingerprint")

    def test_all_ten_stage_previews_present_in_visuals_preview(self):
        preview_dir = os.path.join(BASE_DIR, "visuals-preview")
        for sid in STAGE_IDS:
            p = os.path.join(preview_dir, f"{sid}.png")
            self.assertTrue(os.path.isfile(p), f"Missing stage preview visuals-preview/{sid}.png")
            with Image.open(p) as im:
                self.assertEqual(im.size, (1280, 720))
                self.assertEqual(im.mode, "RGB")

    def test_headless_sw_app_cycles_all_ten_stages_and_renders_battle(self):
        pygame.init()
        app = QueensBattlegroundApp(force_backend="sw", force_mute=True)
        visited = set()
        for _ in range(len(STAGE_IDS)):
            app._cycle_stage(1)
            visited.add(app.arena.stage_id)
            app.step_once(1.0 / 60.0)
        self.assertEqual(visited, set(STAGE_IDS))

        app._cycle_stage(1)
        target_stage = app.arena.stage_id
        app.ui_state["menu_sel"] = 1
        app._start_selected_mode()
        self.assertEqual(app.combat.announcer_sub, app.arena.stage_name)
        app.combat.phase = "FIGHT"
        for _ in range(10):
            app.step_once(1.0 / 60.0)
        self.assertEqual(app.arena.stage_id, target_stage)


if __name__ == "__main__":
    unittest.main()
