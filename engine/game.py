"""Main Game State Machine, Input Handling, Fixed-Timestep Simulation, and Dual-Backend Switcher."""
import pygame

from engine.ai import FighterAI
from engine.arena import Arena3D
from engine.audio import AudioEngine
from engine.combat import CombatEngine, FighterInput
from engine.config import (
    FIXED_DT, GAME_TITLE, PALETTES, RES_PRESETS,
    load_user_config, save_user_config,
)
from engine.hud import GothicHUD
from engine.math3d import Camera3D
from engine.mesh import load_all_character_assets, load_character_models
from engine.roster import CHARACTER_IDS
from engine.stages import STAGE_IDS
from engine.renderer_gl import OpenGLRenderer
from engine.renderer_sw import SoftwareRenderer


class QueensBattlegroundApp:
    """Top-level portable game controller for Queen's Battleground."""

    def __init__(self, force_res=None, force_backend=None, force_mute=False):
        pygame.init()
        pygame.display.set_caption(GAME_TITLE)

        self.cfg = load_user_config()
        if force_res:
            self.cfg["resolution"] = force_res
        if force_backend:
            self.cfg["renderer"] = force_backend
        if force_mute:
            self.cfg["muted"] = True

        self.res_idx = 1 if self.cfg["resolution"] == "480p" else 0
        _, self.width, self.height = RES_PRESETS[self.res_idx]

        # Load all 7 sculpted character models & bespoke 3D weapons, gothic arena, audio, combat, and AI
        self.char_assets = load_all_character_assets()
        self.model_lod0, self.model_lod1, self.sword = self.char_assets["mireille"]
        st_id = self.cfg.get('stage', 'saint_veronikas_belfry')
        if st_id not in STAGE_IDS:
            st_id = 'saint_veronikas_belfry'
        self.arena = Arena3D(stage_id=st_id)
        self.audio = AudioEngine(muted=self.cfg["muted"])
        self.combat = CombatEngine(audio=self.audio)
        self.camera = Camera3D()
        self.ai_p1 = FighterAI(style="rushdown", seed=101)
        self.ai_p2 = FighterAI(style="counter", seed=202)

        self.renderer = self._init_renderer(self.cfg["renderer"])
        self.hud = GothicHUD(self.width, self.height)

        # UI state (Main menu strictly has 2 options: 0 = Player vs CPU, 1 = CPU vs CPU)
        p1_c = self.cfg.get("p1_char", "mireille")
        p2_c = self.cfg.get("p2_char", "isolde")
        if p1_c not in CHARACTER_IDS:
            p1_c = "mireille"
        if p2_c not in CHARACTER_IDS:
            p2_c = "isolde"
        self.ui_state = {
            "screen": "TITLE",
            "menu_sel": 0,
            "p1_pal": int(self.cfg.get("p1_palette", 0)) % len(PALETTES),
            "p2_pal": int(self.cfg.get("p2_palette", 1)) % len(PALETTES),
            "p1_char": p1_c,
            "p2_char": p2_c,
            "stage": st_id,
            "paused": False,
            "pause_sel": 0,
        }
        if self.ui_state["p1_pal"] == self.ui_state["p2_pal"]:
            self.ui_state["p2_pal"] = (self.ui_state["p1_pal"] + 1) % len(PALETTES)
        self.combat.p1.set_character(p1_c)
        self.combat.p2.set_character(p2_c)
        self.combat.p1.palette_idx = self.ui_state["p1_pal"]
        self.combat.announcer_sub = self.arena.stage_name

        self.running = True
        self.clock = pygame.time.Clock()
        self._edge_keys = set()
        self.audio.set_stage_ambience(self.arena.stage_id)
        self.audio.start_bgm()

    def _init_renderer(self, pref):
        if pref != "sw":
            try:
                return OpenGLRenderer(self.width, self.height, self.model_lod0, self.sword, self.arena, char_assets=self.char_assets)
            except Exception:
                pass
        return SoftwareRenderer(self.width, self.height, self.model_lod1, self.sword, self.arena, char_assets=self.char_assets)

    def _toggle_resolution(self):
        self.res_idx = (self.res_idx + 1) % len(RES_PRESETS)
        name, self.width, self.height = RES_PRESETS[self.res_idx]
        self.cfg["resolution"] = name
        save_user_config(self.cfg)
        self.renderer.resize(self.width, self.height)
        self.hud.resize(self.width, self.height)

    def _toggle_renderer(self):
        target = "sw" if self.renderer.NAME == "GL" else "gl"
        try:
            if target == "gl":
                self.renderer = OpenGLRenderer(self.width, self.height, self.model_lod0, self.sword, self.arena, char_assets=self.char_assets)
                self.cfg["renderer"] = "gl"
            else:
                self.renderer = SoftwareRenderer(self.width, self.height, self.model_lod1, self.sword, self.arena, char_assets=self.char_assets)
                self.cfg["renderer"] = "sw"
            save_user_config(self.cfg)
        except Exception:
            self.renderer = SoftwareRenderer(self.width, self.height, self.model_lod1, self.sword, self.arena, char_assets=self.char_assets)

    def _cycle_palette(self, delta):
        n = len(PALETTES)
        self.ui_state["p1_pal"] = (self.ui_state["p1_pal"] + delta) % n
        if self.ui_state["p2_pal"] == self.ui_state["p1_pal"]:
            self.ui_state["p2_pal"] = (self.ui_state["p1_pal"] + 1) % n
        self.combat.p1.palette_idx = self.ui_state["p1_pal"]
        self.cfg["p1_palette"] = self.ui_state["p1_pal"]
        self.cfg["p2_palette"] = self.ui_state["p2_pal"]
        save_user_config(self.cfg)
        self.audio.play("ui_palette", 0.62)

    def _cycle_character(self, slot, delta):
        key = "p1_char" if slot == 0 else "p2_char"
        cur = self.ui_state[key]
        idx = CHARACTER_IDS.index(cur) if cur in CHARACTER_IDS else 0
        nxt = CHARACTER_IDS[(idx + delta) % len(CHARACTER_IDS)]
        self.ui_state[key] = nxt
        self.cfg[key] = nxt
        if slot == 0:
            self.combat.p1.set_character(nxt)
            self.combat.p1.reset_for_round(0)
            self.combat.p1.palette_idx = self.ui_state["p1_pal"]
        else:
            self.combat.p2.set_character(nxt)
        save_user_config(self.cfg)
        self.audio.play("ui_char_select", 0.68)

    def _cycle_stage(self, delta):
        cur = self.ui_state.get("stage", self.arena.stage_id)
        idx = STAGE_IDS.index(cur) if cur in STAGE_IDS else 0
        nxt = STAGE_IDS[(idx + delta) % len(STAGE_IDS)]
        self.ui_state["stage"] = nxt
        self.cfg["stage"] = nxt
        self.arena.set_stage(nxt)
        self.combat.announcer_sub = self.arena.stage_name
        self.audio.set_stage_ambience(nxt)
        save_user_config(self.cfg)
        self.audio.play("ui_stage", 0.68)

    def _start_selected_mode(self):
        cpu_vs_cpu = (self.ui_state["menu_sel"] == 1)
        self.ui_state["screen"] = "BATTLE"
        self.ui_state["paused"] = False
        self.audio.set_paused(False)
        self.combat.start_match(
            cpu_vs_cpu=cpu_vs_cpu,
            p1_palette=self.ui_state["p1_pal"],
            p2_palette=self.ui_state["p2_pal"],
            p1_char=self.ui_state["p1_char"],
            p2_char=self.ui_state["p2_char"],
        )
        self.combat.announcer_sub = self.arena.stage_name
        self.audio.set_stage_ambience(self.arena.stage_id)
        self.audio.play("ui_confirm", 0.72)
        trk = self.audio.select_battle_track(self.arena.stage_id, self.ui_state["p1_char"], self.ui_state["p2_char"])
        self.audio.set_track(trk, fade_ms=260)

    def _return_to_title(self):
        self.ui_state["screen"] = "TITLE"
        self.ui_state["paused"] = False
        self.audio.set_paused(False)
        self.audio.set_bgm_duck(1.0)
        self.combat.phase = "TITLE"
        self.combat.p1.reset_for_round(0)
        self.combat.p1.palette_idx = self.ui_state["p1_pal"]
        self.audio.play("ui_cancel", 0.58)
        self.audio.set_track("title", fade_ms=300)

    def _handle_events(self):
        self._edge_keys.clear()
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False
            elif ev.type == pygame.KEYDOWN:
                k = ev.key
                self._edge_keys.add(k)
                if k == pygame.K_F2:
                    self._toggle_resolution()
                    continue
                if k == pygame.K_F3:
                    self._toggle_renderer()
                    continue
                if k == pygame.K_F4:
                    self.audio.play("ui_track", 0.62)
                    self.audio.cycle_battle_track(1, fade_ms=220)
                    continue
                if k == pygame.K_m:
                    self.cfg["muted"] = self.audio.toggle_mute()
                    save_user_config(self.cfg)
                    continue

                if self.ui_state["screen"] == "TITLE":
                    if k in (pygame.K_UP, pygame.K_w):
                        self.ui_state["menu_sel"] = (self.ui_state["menu_sel"] - 1) % 2
                        self.audio.play("ui_move", 0.55)
                    elif k in (pygame.K_DOWN, pygame.K_s):
                        self.ui_state["menu_sel"] = (self.ui_state["menu_sel"] + 1) % 2
                        self.audio.play("ui_move", 0.55)
                    elif k in (pygame.K_LEFT, pygame.K_a):
                        self._cycle_character(0, -1)
                    elif k in (pygame.K_RIGHT, pygame.K_d):
                        self._cycle_character(0, 1)
                    elif k in (pygame.K_q, pygame.K_LEFTBRACKET):
                        self._cycle_character(1, -1)
                    elif k in (pygame.K_e, pygame.K_RIGHTBRACKET):
                        self._cycle_character(1, 1)
                    elif k in (pygame.K_c, pygame.K_l, pygame.K_TAB):
                        self._cycle_palette(1)
                    elif k in (pygame.K_v, pygame.K_PAGEUP):
                        self._cycle_stage(-1)
                    elif k in (pygame.K_b, pygame.K_PAGEDOWN):
                        self._cycle_stage(1)
                    elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_j):
                        self._start_selected_mode()
                    elif k == pygame.K_ESCAPE:
                        self.running = False
                else:
                    if self.ui_state["paused"]:
                        if k in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                            self.ui_state["pause_sel"] = 1 - self.ui_state["pause_sel"]
                            self.audio.play("ui_move", 0.55)
                        elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_j):
                            if self.ui_state["pause_sel"] == 0:
                                self.ui_state["paused"] = False
                                self.audio.set_paused(False)
                                self.audio.play("ui_confirm", 0.55)
                            else:
                                self._return_to_title()
                        elif k == pygame.K_ESCAPE:
                            self.ui_state["paused"] = False
                            self.audio.set_paused(False)
                            self.audio.play("ui_cancel", 0.55)
                    elif self.combat.phase == "MATCH_END":
                        if k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_j):
                            self._start_selected_mode()
                        elif k == pygame.K_ESCAPE:
                            self._return_to_title()
                    else:
                        if k == pygame.K_ESCAPE:
                            if self.combat.cpu_vs_cpu:
                                self._return_to_title()
                            else:
                                self.ui_state["paused"] = True
                                self.ui_state["pause_sel"] = 0
                                self.audio.set_paused(True)
                                self.audio.play("ui_move", 0.58)

    def _read_player_input(self):
        keys = pygame.key.get_pressed()
        inp = FighterInput()

        # Screen-relative movement mapped intuitively onto 3D fighter axis!
        # Pressing D/Right moves toward right side of screen (toward P2 when P1 is on left!)
        p1, p2 = self.combat.p1, self.combat.p2
        cam_dx = self.camera.target[0] - self.camera.eye[0]
        cam_dz = self.camera.target[2] - self.camera.eye[2]
        # Screen right vector in XZ plane
        srx, srz = -cam_dz, cam_dx
        sl = max(1e-4, (srx * srx + srz * srz) ** 0.5)
        srx, srz = srx / sl, srz / sl
        # Axis from P1 -> P2
        odx, odz = p2.x - p1.x, p2.z - p1.z
        ol = max(1e-4, (odx * odx + odz * odz) ** 0.5)
        odx, odz = odx / ol, odz / ol
        sign = 1.0 if (srx * odx + srz * odz) >= 0.0 else -1.0

        horiz = 0.0
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            horiz += 1.0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            horiz -= 1.0
        inp.fwd = horiz * sign

        # W / S (or Up / Down) perform crisp 3D Soulcalibur Sidestepping!
        vert = 0.0
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            vert -= 1.0
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            vert += 1.0
        inp.side = vert * sign

        inp.guard = bool(keys[pygame.K_i] or keys[pygame.K_RSHIFT])
        inp.light = (pygame.K_j in self._edge_keys) or (pygame.K_z in self._edge_keys)
        inp.heavy = (pygame.K_k in self._edge_keys) or (pygame.K_x in self._edge_keys)
        inp.kick = (pygame.K_l in self._edge_keys) or (pygame.K_c in self._edge_keys)
        inp.special = (pygame.K_u in self._edge_keys) or (pygame.K_v in self._edge_keys)
        inp.super_art = (pygame.K_o in self._edge_keys) or (pygame.K_q in self._edge_keys)
        inp.dash = (pygame.K_LSHIFT in self._edge_keys) or (pygame.K_e in self._edge_keys)
        inp.jump = (pygame.K_SPACE in self._edge_keys)
        return inp

    def step_once(self, dt):
        """Run one full update + render cycle (also callable directly by automated visual tests)."""
        self._handle_events()
        if not self.running:
            return

        if not self.ui_state["paused"]:
            self.arena.update(dt)
            if self.ui_state["screen"] == "TITLE":
                self.combat.step(dt, FighterInput(), FighterInput(), self.camera)
            else:
                if self.combat.phase == "FIGHT":
                    inp1 = (
                        self.ai_p1.think(dt, self.combat.p1, self.combat.p2, self.combat.projectiles)
                        if self.combat.p1.is_cpu
                        else self._read_player_input()
                    )
                    inp2 = self.ai_p2.think(dt, self.combat.p2, self.combat.p1, self.combat.projectiles)
                else:
                    inp1, inp2 = FighterInput(), FighterInput()

                self.combat.step(dt, inp1, inp2, self.camera)

                # In CPU vs CPU attract/spectator mode, automatically loop to next match after victory celebration
                if self.combat.cpu_vs_cpu and self.combat.phase == "MATCH_END" and self.combat.phase_timer > 4.2:
                    self._start_selected_mode()

        self.audio.update(dt)
        self.camera.update_matrices(self.width, self.height, dt)
        fps = self.clock.get_fps() or 60.0
        self.renderer.render_frame(self.combat, self.camera, self.hud, self.ui_state, dt, fps)

    def run(self):
        acc = 0.0
        while self.running:
            raw_dt = self.clock.tick(60) / 1000.0
            dt = min(0.05, max(0.001, raw_dt))
            acc += dt

            # Fixed 60Hz combat simulation decoupled from visual framerate
            self._handle_events()
            if not self.running:
                break

            steps = 0
            while acc >= FIXED_DT and steps < 4:
                if not self.ui_state["paused"]:
                    self.arena.update(FIXED_DT)
                    if self.ui_state["screen"] == "TITLE":
                        self.combat.step(FIXED_DT, FighterInput(), FighterInput(), self.camera)
                    else:
                        if self.combat.phase == "FIGHT":
                            inp1 = (
                                self.ai_p1.think(FIXED_DT, self.combat.p1, self.combat.p2, self.combat.projectiles)
                                if self.combat.p1.is_cpu
                                else self._read_player_input()
                            )
                            inp2 = self.ai_p2.think(FIXED_DT, self.combat.p2, self.combat.p1, self.combat.projectiles)
                        else:
                            inp1, inp2 = FighterInput(), FighterInput()
                        self.combat.step(FIXED_DT, inp1, inp2, self.camera)
                        # Consume single-frame edge presses after first sim tick
                        self._edge_keys.clear()
                        if self.combat.cpu_vs_cpu and self.combat.phase == "MATCH_END" and self.combat.phase_timer > 4.2:
                            self._start_selected_mode()
                acc -= FIXED_DT
                steps += 1

            self.audio.update(dt)
            self.camera.update_matrices(self.width, self.height, dt)
            fps = self.clock.get_fps() or 60.0
            self.renderer.render_frame(self.combat, self.camera, self.hud, self.ui_state, dt, fps)

        pygame.quit()
