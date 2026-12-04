"""Automated Multi-Character Roster, 3D Rig, Weapon, Motion, Combat Mechanic & Render Tests.

Verifies all 7 playable characters (Mireille + 6 new fighters from concept/new-chars.zip):
  - Sculpted LOD0 & LOD1 .qbm geometry, finite vertices/normals, normalized skin weights, Seraphine 37-bone Wing rig
  - All 9 textures per character, bespoke 3D weapons, studio portraits, and visuals-preview T-pose renders
  - Isolated per-character movesets, SFX manifest coverage, and archetype motion tracks
  - Distinct combat mechanics (Isolde Chill, Akane Oni Super Armor, Vesper Lifesteal, 3D Elemental VFX props)
  - End-to-end headless Software Renderer Title & Battle execution across all 7 characters
"""
import math
import os
import unittest

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
from PIL import Image

from engine.ai import FighterAI
from engine.audio import AudioEngine
from engine.character_fx import emit_character_fx
from engine.combat import CombatEngine, Fighter, FighterInput, MOVES
from engine.config import BASE_DIR, MODELS_DIR, TEXTURES_DIR, UI_DIR
from engine.game import QueensBattlegroundApp
from engine.math3d import Camera3D
from engine.mesh import load_all_character_assets
from engine.roster import CHARACTER_IDS, NEW_CHARACTER_IDS, ROSTER, build_moves


class RosterAssetIntegrityTests(unittest.TestCase):
    """Verify 3D QBM rigs, 54 textures, 7 bespoke weapons, portraits, and T-pose previews."""

    def test_all_seven_characters_load_with_valid_rigs_and_weapons(self):
        assets = load_all_character_assets()
        self.assertEqual(set(assets.keys()), set(CHARACTER_IDS))
        for cid, (lod0, lod1, weapon) in assets.items():
            expected_bones = 37 if cid == "seraphine" else 35
            self.assertEqual(lod0.n_bones, expected_bones, f"{cid} LOD0 bone count mismatch")
            self.assertEqual(lod1.n_bones, expected_bones, f"{cid} LOD1 bone count mismatch")
            if cid == "seraphine":
                self.assertIn("Wing_L", lod0.bone_index)
                self.assertIn("Wing_R", lod0.bone_index)
            for model in (lod0, lod1):
                self.assertEqual(len(model.parts), 9)
                for part in model.parts:
                    tex_path = os.path.join(TEXTURES_DIR, part.texture)
                    self.assertTrue(os.path.isfile(tex_path), f"Missing texture {part.texture}")
                    self.assertGreater(part.n_verts, 0)
                    self.assertGreater(part.n_tris, 0)
                    for x, y, z in part.pos:
                        self.assertTrue(math.isfinite(x) and math.isfinite(y) and math.isfinite(z))
                    for b0, b1 in part.jnt:
                        self.assertTrue(0 <= b0 < model.n_bones and 0 <= b1 < model.n_bones)
                    for w0, w1 in part.wgt:
                        self.assertAlmostEqual(w0 + w1, 1.0, delta=0.02)

            # Verify bespoke 3D weapon transforms cleanly
            self.assertGreater(len(weapon.verts), 40, f"{cid} weapon too sparse")
            self.assertGreater(len(weapon.tris), 40, f"{cid} weapon tris too sparse")
            ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
            wv, wb, wt = weapon.transform(ident)
            self.assertEqual(len(wv), len(weapon.verts))
            self.assertGreater(math.dist(wb, wt), 0.6, f"{cid} weapon trail span too short")

    def test_all_portraits_and_visuals_preview_tposes_present(self):
        preview_dir = os.path.join(BASE_DIR, "visuals-preview")
        for cid in CHARACTER_IDS:
            p_ui = os.path.join(UI_DIR, f"portrait_{cid}.png")
            self.assertTrue(os.path.isfile(p_ui), f"Missing portrait_{cid}.png")
            with Image.open(p_ui) as im:
                self.assertEqual(im.size, (256, 256))

            p_tp = os.path.join(preview_dir, f"{cid}_tpose.png")
            self.assertTrue(os.path.isfile(p_tp), f"Missing visuals-preview/{cid}_tpose.png")
            with Image.open(p_tp) as im:
                self.assertEqual(im.size, (960, 960))
                self.assertEqual(im.mode, "RGB")


class RosterMovesMotionAndCombatTests(unittest.TestCase):
    """Verify isolated movesets, SFX coverage, motions, special mechanics, and elemental VFX."""

    @classmethod
    def setUpClass(cls):
        pygame.init()

    def test_all_character_movesets_isolated_and_reference_valid_sfx(self):
        valid_sfx = set(AudioEngine.SFX_MANIFEST.keys())
        base_l1_name = MOVES["light_1"]["name"]
        seen_supers = set()
        for cid in CHARACTER_IDS:
            mset = build_moves(MOVES, cid)
            self.assertEqual(MOVES["light_1"]["name"], base_l1_name, "Legacy MOVES mutated!")
            seen_supers.add(mset["super_rites"]["name"])
            for mid, md in mset.items():
                self.assertIn(md["sfx_swing"], valid_sfx, f"{cid}.{mid} unknown sfx_swing {md['sfx_swing']}")
                self.assertIn(md["sfx_hit"], valid_sfx, f"{cid}.{mid} unknown sfx_hit {md['sfx_hit']}")
        self.assertEqual(len(seen_supers), len(CHARACTER_IDS), "Every fighter must have a unique super name")

    def test_all_new_characters_motion_sets_and_seraphine_wings(self):
        for cid in NEW_CHARACTER_IDS:
            f = Fighter(0, character_id=cid)
            for st in ("idle", "light_1", "light_2", "light_3", "heavy_cleave", "heavy_thrust", "special_wave", "special_launcher", "super_rites", "victory"):
                pose, off = f.animator.evaluate(1.0 / 60.0, 1.2, st, 0.5, 0.0, 0.0, 0.0, 0.0, title_mode=(st == "idle"))
                for v in off:
                    self.assertTrue(math.isfinite(v))
                for angs in pose.values():
                    for a in angs:
                        self.assertTrue(math.isfinite(a))
                if cid == "seraphine":
                    self.assertIn("Wing_L", pose)
                    self.assertIn("Wing_R", pose)

    def test_unique_mechanics_chill_armor_lifesteal_and_elemental_vfx(self):
        cam = Camera3D()
        # 1. Isolde Chill debuff & crystal ice spires
        ce = CombatEngine()
        ce.start_match(cpu_vs_cpu=True, p1_char="isolde", p2_char="lisette")
        ce.phase = "FIGHT"
        ce.p1.x, ce.p2.x = -0.8, 0.8
        ce.p1.rage = 100.0
        ce.p1.start_move("super_rites")
        emit_character_fx(ce, ce.p1, ce.p1.moves["super_rites"])
        self.assertTrue(any(ep.kind == "ice_spire" for ep in ce.elemental_props))
        ce._deliver_hit(ce.p1, ce.p2, ce.p1.moves["super_rites"], (0.0, 1.0, 0.0), math.pi * 0.5, cam)
        self.assertGreater(ce.p2.chill_frames, 0)

        # 2. Akane Oni Super Armor absorbs light poke without hitstun
        ce2 = CombatEngine()
        ce2.start_match(cpu_vs_cpu=True, p1_char="lisette", p2_char="akane")
        ce2.phase = "FIGHT"
        ce2.p2.start_move("heavy_cleave")
        ce2.p2.state_frames = 6
        ce2._deliver_hit(ce2.p1, ce2.p2, ce2.p1.moves["light_1"], (0.0, 1.0, 0.0), math.pi * 0.5, cam)
        self.assertEqual(ce2.p2.state, "heavy_cleave", "Akane Oni Armor should prevent flinching")
        self.assertGreater(ce2.p2.armor_flash, 0.5)

        # 3. Vesper Vampiric Lifesteal heals on Blood Rose / Danse Macabre
        ce3 = CombatEngine()
        ce3.start_match(cpu_vs_cpu=True, p1_char="vesper", p2_char="nyx")
        ce3.phase = "FIGHT"
        ce3.p1.hp = 600.0
        ce3._deliver_hit(ce3.p1, ce3.p2, ce3.p1.moves["special_wave"], (0.0, 1.0, 0.0), math.pi * 0.5, cam)
        self.assertGreater(ce3.p1.hp, 600.0, "Vesper Blood Rose must lifesteal HP")

        # 4. Every new fighter spawns distinct elemental_props on super_rites
        expected_kinds = {
            "lisette": "ribbon_vortex",
            "isolde": "ice_spire",
            "akane": "flame_burst",
            "seraphine": "holy_sigil",
            "nyx": "pentagram",
            "vesper": "blood_vortex",
        }
        for cid, kind in expected_kinds.items():
            ce_fx = CombatEngine()
            ce_fx.start_match(cpu_vs_cpu=True, p1_char=cid, p2_char="mireille")
            ce_fx.p1.rage = 100.0
            ce_fx.p1.start_move("super_rites")
            emit_character_fx(ce_fx, ce_fx.p1, ce_fx.p1.moves["super_rites"])
            self.assertTrue(any(ep.kind == kind for ep in ce_fx.elemental_props), f"{cid} missing {kind} VFX")

    def test_headless_sw_app_cycles_all_seven_characters_and_fights(self):
        app = QueensBattlegroundApp(force_backend="sw", force_mute=True)
        for _ in range(len(CHARACTER_IDS)):
            app._cycle_character(0, 1)
            app.step_once(1.0 / 60.0)
        app.ui_state["p1_char"] = "nyx"
        app.ui_state["p2_char"] = "vesper"
        app.ui_state["menu_sel"] = 1
        app._start_selected_mode()
        app.combat.phase = "FIGHT"
        for _ in range(12):
            app.step_once(1.0 / 60.0)
        self.assertEqual(app.combat.p1.character_id, "nyx")
        self.assertEqual(app.combat.p2.character_id, "vesper")


if __name__ == "__main__":
    unittest.main()
