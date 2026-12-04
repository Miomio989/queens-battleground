"""Ultra-Fast Pure-PyGame 3D Software Rasterizer (Castlevania / BlazBlue / Soulcalibur Cel-Shaded Look).

Zero OpenGL or third-party dependencies required! Renders:
  - Painterly nocturnal gothic sky & scarred eclipse moon backdrop (arena_sky.jpg) with subtle camera azimuth parallax
  - Saint Veronika's Belfry 3D arena (radial basalt flagstones, tarnished brass compass inlay, octagonal piers, curved pointed arches, stained glass, 4 flickering wrought-iron fire braziers)
  - Real-time 25-bone rigged Mireille (LOD1) with Lineage II baked cel colors, directional moonlight + warm firelight rim, and crisp 3D-projected gothic facial features (winged lashes, luminous irises, brows, crimson lips)
  - Sculpted manifold baroque greatsword ('Carillon') with metallic steel specular bevels (zero wireframe noise!)
  - Multi-layered luminous slash ribbons, energy crescents, shockwave rings, brazier flames, embers & tumbling rose petals
"""
import math
import os
import pygame

from engine.config import ARENA_RADIUS, TEXTURES_DIR
from engine.math3d import clamp
from engine.mesh import HAS_NUMPY, load_character_asset

if HAS_NUMPY:
    import numpy as _np


class SoftwareRenderer:
    """High-speed Pure-PyGame 3D software renderer with automatic NumPy acceleration when present."""

    NAME = "SW"

    def __init__(self, width, height, model_lod1, sword_mesh, arena, char_assets=None):
        self.width = width
        self.height = height
        self.model = model_lod1
        self.sword = sword_mesh
        self.arena = arena
        self.screen = pygame.display.set_mode((width, height))
        self._palette_cache = {}
        self.char_assets = {}
        if char_assets:
            for cid, (_m0, m1, wep) in char_assets.items():
                self.char_assets[cid] = (m1, wep)
        self.char_assets.setdefault("mireille", (model_lod1, sword_mesh))
        self._sky_raw = None
        self._sky_surf = None
        self._fx_surf = None
        self._load_sky()
        self._rebuild_caches()

    def _load_sky(self):
        self._sky_stage_id = None
        self._sky_cache = {}
        sky_path = os.path.join(TEXTURES_DIR, "arena_sky.jpg")
        try:
            self._sky_raw = pygame.image.load(sky_path).convert()
        except Exception:
            self._sky_raw = None

    def _ensure_stage_sky(self):
        stage_id = getattr(self.arena, "stage_id", "saint_veronikas_belfry")
        if getattr(self, "_sky_stage_id", None) == stage_id and self._sky_surf is not None:
            return
        self._sky_stage_id = stage_id
        W, H = self.width, self.height
        cached = getattr(self, "_sky_cache", {}).get((stage_id, W, H))
        if cached is not None:
            self._sky_surf = cached
            return
        fname = getattr(self.arena, "stage_spec", {}).get("textures", {}).get("sky", "arena_sky.jpg")
        p = os.path.join(TEXTURES_DIR, fname)
        try:
            raw = pygame.image.load(p).convert()
            sw = int(W * 1.16)
            self._sky_surf = pygame.transform.smoothscale(raw, (sw, H))
            self._sky_cache[(stage_id, W, H)] = self._sky_surf
        except Exception:
            pass

    def resize(self, width, height):
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height))
        self._rebuild_caches()

    def _rebuild_caches(self):
        W, H = self.width, self.height
        if self._sky_raw is not None:
            # Slightly wider than screen (1.16x) so camera yaw drives smooth subtle moon/city parallax!
            sw = int(W * 1.16)
            self._sky_surf = pygame.transform.smoothscale(self._sky_raw, (sw, H))
        else:
            # Graceful fallback procedural gothic sky
            sky = pygame.Surface((W, H))
            for y in range(0, H, 2):
                t = y / float(max(1, H - 1))
                r = int(12 + 30 * (1.0 - abs(t - 0.55)))
                g = int(10 + 14 * (1.0 - t))
                b = int(28 + 34 * (1.0 - abs(t - 0.45)))
                pygame.draw.rect(sky, (clamp(r, 0, 255), clamp(g, 0, 255), clamp(b, 0, 255)), (0, y, W, 2))
            self._sky_surf = sky
        self._fx_surf = pygame.Surface((W, H), pygame.SRCALPHA)

    def _get_char_asset(self, char_id):
        pair = self.char_assets.get(char_id)
        if pair is None:
            _m0, m1, wep = load_character_asset(char_id)
            pair = (m1, wep)
            self.char_assets[char_id] = pair
        return pair

    def _get_part_colors(self, palette_idx, part, palette, char_id="mireille"):
        key = (char_id, palette_idx, part.name)
        cols = self._palette_cache.get(key)
        if cols is None:
            cols = part.get_palette_tri_rgb(palette)
            self._palette_cache[key] = cols
        return cols

    def render_frame(self, combat, camera, hud, ui_state, dt, fps):
        W, H = self.width, self.height
        surf = self.screen

        # 0. Draw painterly stage sky backdrop with smooth camera-azimuth parallax!
        self._ensure_stage_sky()
        sw = self._sky_surf.get_width()
        if sw > W:
            az = math.atan2(camera.eye[0], max(0.01, camera.eye[2]))
            pan_t = clamp(0.5 + az * 0.22, 0.0, 1.0)
            ox = -int((sw - W) * pan_t)
            surf.blit(self._sky_surf, (ox, 0))
        else:
            surf.blit(self._sky_surf, (0, 0))

        # Dramatic Last Rites Super Flash dark theater scrim
        if combat.super_flash_timer > 0.0:
            dim = pygame.Surface((W, H), pygame.SRCALPHA)
            dim.fill((28, 4, 14, 150))
            surf.blit(dim, (0, 0))

        # 1. Draw Saint Veronika's Belfry 3D Architecture, Flagstone Deck & Background Brazier Flames
        self._draw_arena(surf, camera, combat.time_now)
        self._draw_brazier_flames(surf, camera, combat.time_now)

        # 2. Ground contact shadows for active fighters
        fighters = [combat.p1] if combat.phase == "TITLE" else [combat.p1, combat.p2]
        for f in fighters:
            if not f.ring_out:
                self._draw_ground_shadow(surf, camera, f.x, f.z, max(0.36, 0.74 - f.y * 0.14))

        # 3. Skin & collect all 3D character + facial features + Carillon greatsword polygons
        poly_queue = []
        # Cool moonlit key light (front-right high) + warm crimson-amber rim from belfry braziers!
        lx, ly, lz = 0.42, 0.72, 0.56
        ll = math.sqrt(lx*lx + ly*ly + lz*lz)
        lx, ly, lz = lx / ll, ly / ll, lz / ll

        for f in fighters:
            self._enqueue_fighter(f, camera, poly_queue, (lx, ly, lz), combat.phase == "TITLE", combat.time_now, dt)

        # Back-to-front painter's sort
        poly_queue.sort(key=lambda item: item[0], reverse=True)
        draw_poly = pygame.draw.polygon
        draw_line = pygame.draw.line
        draw_circle = pygame.draw.circle
        for item in poly_queue:
            kind = item[1]
            if kind == 0:
                draw_poly(surf, item[3], item[2])
            elif kind == 1:
                draw_line(surf, item[3], item[2][0], item[2][1], item[4])
            elif kind == 2:
                draw_circle(surf, item[3], (int(item[2][0]), int(item[2][1])), item[4])

        # 4. Translucent VFX layer (Brazier Flames, Candles, Heavy Rain, Slash Ribbons, Waves, Shockwaves, Sparks, Embers, Petals)
        self._draw_vfx(surf, camera, combat, fighters)

        # 4b. Animated cinematic widescreen letterbox bars during Intro / Last Rites / KO Slow-Mo
        lb = getattr(camera, "letterbox", 0.0)
        if lb > 0.003:
            bar_h = max(1, int(H * lb))
            pygame.draw.rect(surf, (6, 4, 10), (0, 0, W, bar_h))
            pygame.draw.rect(surf, (6, 4, 10), (0, H - bar_h, W, bar_h))

        # 5. Crisp 2D Japanese Gothic Console HUD / Title Menu / Pause Overlay
        mode_tag = f"{H}p | SW"
        if ui_state["screen"] == "TITLE":
            hud.draw_title_menu(
                surf, ui_state["menu_sel"], ui_state["p1_pal"], ui_state["p2_pal"],
                combat.time_now, mode_tag,
                p1_char=ui_state.get("p1_char", "mireille"),
                p2_char=ui_state.get("p2_char", "isolde"),
                stage_id=ui_state.get("stage", getattr(self.arena, "stage_id", "saint_veronikas_belfry")),
            )
        else:
            hud.draw_battle_hud(surf, combat, mode_tag, fps)
            if ui_state.get("paused"):
                hud.draw_pause_overlay(surf, ui_state["pause_sel"])

        pygame.display.flip()

    def _project_tri_list(self, tris, camera, out_list, shade_mul=1.0):
        W, H = self.width, self.height
        m = camera.vp_mat
        m0, m1, m2, m3 = m[0], m[1], m[2], m[3]
        m4, m5, m6, m7 = m[4], m[5], m[6], m[7]
        m12, m13, m14, m15 = m[12], m[13], m[14], m[15]
        hw, hh = W * 0.5, H * 0.5

        for v0, v1, v2, _, _, _, rgb in tris:
            w0 = m12*v0[0] + m13*v0[1] + m14*v0[2] + m15
            w1 = m12*v1[0] + m13*v1[1] + m14*v1[2] + m15
            w2 = m12*v2[0] + m13*v2[1] + m14*v2[2] + m15
            if w0 <= 0.25 or w1 <= 0.25 or w2 <= 0.25:
                continue
            iw0, iw1, iw2 = 1.0 / w0, 1.0 / w1, 1.0 / w2
            sx0 = ((m0*v0[0] + m1*v0[1] + m2*v0[2] + m3) * iw0 + 1.0) * hw
            sy0 = (1.0 - (m4*v0[0] + m5*v0[1] + m6*v0[2] + m7) * iw0) * hh
            sx1 = ((m0*v1[0] + m1*v1[1] + m2*v1[2] + m3) * iw1 + 1.0) * hw
            sy1 = (1.0 - (m4*v1[0] + m5*v1[1] + m6*v1[2] + m7) * iw1) * hh
            sx2 = ((m0*v2[0] + m1*v2[1] + m2*v2[2] + m3) * iw2 + 1.0) * hw
            sy2 = (1.0 - (m4*v2[0] + m5*v2[1] + m6*v2[2] + m7) * iw2) * hh

            if max(sx0, sx1, sx2) < -24 or min(sx0, sx1, sx2) > W + 24:
                continue
            if max(sy0, sy1, sy2) < -24 or min(sy0, sy1, sy2) > H + 24:
                continue

            zavg = (w0 + w1 + w2) * 0.3333
            # Atmospheric midnight-violet belfry distance fog
            fog = clamp((zavg - 11.0) / 34.0, 0.0, 0.72)
            fr, fg, fb = getattr(self.arena, 'stage_spec', {}).get('lighting', {}).get('sw_fog_rgb', (18, 14, 30))
            r = int(clamp(rgb[0] * shade_mul * (1.0 - fog) + fr * fog, 0, 255))
            g = int(clamp(rgb[1] * shade_mul * (1.0 - fog) + fg * fog, 0, 255))
            b = int(clamp(rgb[2] * shade_mul * (1.0 - fog) + fb * fog, 0, 255))
            out_list.append((zavg, ((sx0, sy0), (sx1, sy1), (sx2, sy2)), (r, g, b)))

    def _draw_arena(self, surf, camera, time_now):
        bg_polys = []
        self._project_tri_list(self.arena.spire_tris, camera, bg_polys, 0.90)
        self._project_tri_list(self.arena.pillar_tris, camera, bg_polys, 1.02)
        if getattr(self.arena, "bell_tris", None):
            self._project_tri_list(self.arena.bell_tris, camera, bg_polys, 1.12)
        pulse = 0.90 + 0.14 * math.sin(time_now * 2.2)
        glass_polys = []
        self._project_tri_list(self.arena.glass_tris, camera, glass_polys, pulse)
        for z, pts, col in glass_polys:
            bg_polys.append((z, pts, col, True))
        if getattr(self.arena, "ember_tris", None):
            em_polys = []
            self._project_tri_list(self.arena.ember_tris, camera, em_polys, 1.08)
            for z, pts, col in em_polys:
                bg_polys.append((z, pts, col, False))
        # Normalize 3-tuples to 4-tuples
        norm_bg = [(x[0], x[1], x[2], False) if len(x) == 3 else x for x in bg_polys]
        rim_polys = []
        self._project_tri_list(self.arena.rim_tris, camera, rim_polys, 1.02)
        for z, pts, col in rim_polys:
            norm_bg.append((z, pts, col, False))
        norm_bg.sort(key=lambda x: x[0], reverse=True)
        for _, pts, col, is_glass in norm_bg:
            pygame.draw.polygon(surf, col, pts)


        # Circular basalt flagstone bell-tower floor
        floor_polys = []
        self._project_tri_list(self.arena.floor_tris, camera, floor_polys, 1.06)
        floor_polys.sort(key=lambda x: x[0], reverse=True)
        for _, pts, col in floor_polys:
            pygame.draw.polygon(surf, col, pts)

        # Tarnished antique brass & muted crimson cathedral compass inlay lines
        W, H = self.width, self.height
        lw_thin = max(1, int(H / 480))
        for ring_pts, rcol in self.arena.rune_rings:
            proj = []
            for p in ring_pts:
                sp = camera.project(p, W, H)
                if sp is not None:
                    proj.append((sp[0], sp[1]))
            if len(proj) >= 3:
                pygame.draw.lines(surf, rcol, True, proj, lw_thin)

        # 8-pointed liturgical astrolabe compass spokes inlaid in tarnished brass
        r_in = ARENA_RADIUS * 0.22
        r_out = ARENA_RADIUS * 0.74
        for k in range(8):
            a = k * math.pi * 0.25
            p1 = camera.project((math.cos(a) * r_in, 0.018, math.sin(a) * r_in), W, H)
            p2 = camera.project((math.cos(a) * r_out, 0.018, math.sin(a) * r_out), W, H)
            if p1 and p2:
                col = (144, 114, 76) if k % 2 == 0 else (98, 56, 68)
                pygame.draw.line(surf, col, (p1[0], p1[1]), (p2[0], p2[1]), 1)

        # Center cathedral rose star geometry (muted antique gold-crimson)
        sr = ARENA_RADIUS * 0.36
        for k in range(8):
            a1 = k * math.pi * 0.25
            a2 = a1 + math.pi * 0.75
            p1 = camera.project((math.cos(a1) * sr, 0.019, math.sin(a1) * sr), W, H)
            p2 = camera.project((math.cos(a2) * sr, 0.019, math.sin(a2) * sr), W, H)
            if p1 and p2:
                pygame.draw.line(surf, (152, 112, 72), (p1[0], p1[1]), (p2[0], p2[1]), 1)

    def _draw_brazier_flames(self, surf, camera, tnow):
        """Draw flickering fire brazier flames cleanly behind the fighters on the belfry perimeter."""
        W, H = self.width, self.height
        fx = self._fx_surf
        fx.fill((0, 0, 0, 0))
        dirty = False
        for idx, (bx, by, bz) in enumerate(self.arena.braziers):
            p_base = camera.project((bx, by, bz), W, H)
            if not p_base or p_base[2] < 1.2:
                continue
            dirty = True
            flk = math.sin(tnow * 11.5 + idx * 1.9) * 0.12 + math.cos(tnow * 17.3 + idx * 2.7) * 0.07
            sway = math.sin(tnow * 6.8 + idx * 2.1) * 0.08
            scale_px = clamp(H / (p_base[2] * 7.5), 5.0, 38.0)

            gx, gy = int(p_base[0]), int(p_base[1] - scale_px * 0.55)
            pygame.draw.circle(fx, (220, 72, 28, 36), (gx, gy), int(scale_px * 2.3))
            pygame.draw.circle(fx, (255, 132, 48, 56), (gx, gy), int(scale_px * 1.35))

            for w_mul, h_mul, off_x, fcol in (
                (0.62, 1.45 + flk, sway, (215, 48, 28, 190)),
                (0.42, 1.15 - flk * 0.6, -sway * 0.7, (252, 146, 36, 225)),
                (0.22, 0.75 + flk * 0.5, sway * 0.4, (255, 242, 185, 240)),
            ):
                p_tip = camera.project((bx + off_x, by + 0.58 * h_mul, bz + off_x * 0.4), W, H)
                if p_tip:
                    w_px = scale_px * w_mul
                    pts = [
                        (p_base[0] - w_px, p_base[1] + 2),
                        (p_base[0] - w_px * 0.45, (p_base[1] + p_tip[1]) * 0.5),
                        (p_tip[0], p_tip[1]),
                        (p_base[0] + w_px * 0.45, (p_base[1] + p_tip[1]) * 0.5),
                        (p_base[0] + w_px, p_base[1] + 2),
                    ]
                    pygame.draw.polygon(fx, fcol, pts)
        if dirty:
            surf.blit(fx, (0, 0))

    def _draw_ground_shadow(self, surf, camera, cx, cz, rad):
        W, H = self.width, self.height
        r_eff = rad * 0.74
        pts = []
        for k in range(14):
            a = k * math.pi * 2.0 / 14.0
            sp = camera.project((cx + math.cos(a) * r_eff, 0.024, cz + math.sin(a) * r_eff), W, H)
            if sp is not None:
                pts.append((sp[0], sp[1]))
        if len(pts) >= 3:
            self._fx_surf.fill((0, 0, 0, 0))
            pygame.draw.polygon(self._fx_surf, (6, 4, 12, 145), pts)
            surf.blit(self._fx_surf, (0, 0))

    @staticmethod
    def _xform_pt(m, x, y, z):
        return (
            m[0]*x + m[1]*y + m[2]*z + m[3],
            m[4]*x + m[5]*y + m[6]*z + m[7],
            m[8]*x + m[9]*y + m[10]*z + m[11],
        )

    def _enqueue_face_features(self, head_mat, camera, poly_queue, pal, flash,
                               char_id="mireille", facial_weights=None, facial_gaze=(0.0, 0.0)):
        """Project expressive, live-animated 3D anime eyes, lashes, brows & mouth onto the head in SW mode!"""
        from engine.facial import CHARACTER_FACIAL_PROFILES
        W, H = self.width, self.height
        hx, hy, hz = head_mat[3], head_mat[7], head_mat[11]
        fx, fy, fz = head_mat[2], head_mat[6], head_mat[10]
        vx, vy, vz = camera.eye[0] - hx, camera.eye[1] - hy, camera.eye[2] - hz
        vl = max(1e-5, math.sqrt(vx*vx + vy*vy + vz*vz))
        if (fx * vx + fy * vy + fz * vz) / vl < 0.14:
            return

        def proj_loc(lx, ly, lz):
            wx, wy, wz = self._xform_pt(head_mat, lx, ly, lz)
            return camera.project((wx, wy, wz), W, H)

        prof = CHARACTER_FACIAL_PROFILES.get(char_id, CHARACTER_FACIAL_PROFILES["mireille"])
        fw = facial_weights or {}
        blink = float(fw.get("blink", 0.0))
        happy = float(fw.get("happy_eyes", 0.0))
        angry = float(fw.get("brow_angry", 0.0))
        pain = float(fw.get("brow_pain", 0.0))
        m_open = float(fw.get("mouth_open", 0.0))
        m_smile = float(fw.get("mouth_smile", 0.0))
        m_smirk = float(fw.get("mouth_smirk", 0.0))
        m_wince = float(fw.get("mouth_wince", 0.0))
        gx, gy = facial_gaze if facial_gaze else (0.0, 0.0)

        iris_col = pal.get("eye_iris", prof["eye_iris"]) if char_id == "mireille" else prof["eye_iris"]
        iris_hi = prof["eye_iris_hi"]
        if flash > 0.25:
            iris_col = (240, 240, 255)
        lash_col = (24, 18, 34)
        brow_col = prof["eye_brow"]
        lip_col = prof["lip_color"]

        # Expressive anime eyes matching the new sculpted anime head (y_eye = +0.084, x = ±0.043)
        eye_open = max(0.0, 1.0 - max(blink, happy * 0.95, pain * 0.35))
        for sgn in (-1.0, 1.0):
            ex = sgn * 0.043
            ey = 0.084
            ez = 0.098
            p_in = proj_loc(ex - sgn * 0.020, ey - 0.002, ez + 0.003)
            p_out = proj_loc(ex + sgn * 0.022, ey + 0.002, ez - 0.008)
            p_wing = proj_loc(ex + sgn * 0.026, ey + 0.005, ez - 0.011)
            # Dynamic upper eyelid height responding to blink, happy_eyes, and angry narrow!
            top_dy = (0.018 * eye_open - 0.005 * angry) if happy < 0.45 else (0.006 * happy)
            p_top = proj_loc(ex + sgn * 0.001, ey + top_dy, ez + 0.003)
            p_bot = proj_loc(ex + sgn * 0.001, ey - 0.015 * max(0.15, eye_open), ez + 0.002)
            p_mid = proj_loc(ex + sgn * 0.001 + gx * 0.006, ey + gy * 0.004, ez + 0.004)
            if not (p_in and p_out and p_top and p_bot and p_mid and p_wing):
                continue
            zf = p_mid[2] - 0.018
            eye_span = math.hypot(p_out[0] - p_in[0], p_out[1] - p_in[1])
            if eye_span < 2.2:
                continue

            lw_lash = max(1, int(round(eye_span * 0.16)))
            if happy >= 0.48:
                # Joyful ^ ^ curved anime smiling eyes!
                p_arc_l = proj_loc(ex - sgn * 0.019, ey - 0.003, ez + 0.003)
                p_arc_t = proj_loc(ex, ey + 0.009, ez + 0.004)
                p_arc_r = proj_loc(ex + sgn * 0.021, ey - 0.002, ez - 0.006)
                if p_arc_l and p_arc_t and p_arc_r:
                    poly_queue.append((zf - 0.001, 1, ((p_arc_l[0], p_arc_l[1]), (p_arc_t[0], p_arc_t[1])), lash_col, lw_lash))
                    poly_queue.append((zf - 0.001, 1, ((p_arc_t[0], p_arc_t[1]), (p_arc_r[0], p_arc_r[1])), lash_col, lw_lash))
            elif eye_open < 0.22:
                # Smooth closed blink / KO lash arc
                p_cl = proj_loc(ex, ey - 0.006, ez + 0.003)
                if p_cl:
                    poly_queue.append((zf - 0.001, 1, ((p_in[0], p_in[1]), (p_cl[0], p_cl[1])), lash_col, lw_lash))
                    poly_queue.append((zf - 0.001, 1, ((p_cl[0], p_cl[1]), (p_out[0], p_out[1])), lash_col, lw_lash))
            else:
                # Open large jewel anime eye (sclera + large luminous iris + lower crescent glow + pupil + catchlight!)
                sclera = ((p_in[0], p_in[1]), (p_top[0], p_top[1]), (p_out[0], p_out[1]), (p_bot[0], p_bot[1]))
                poly_queue.append((zf + 0.002, 0, sclera, (242, 241, 249)))
                ir_r = max(1, int(round(eye_span * 0.36 * min(1.0, eye_open + 0.25))))
                poly_queue.append((zf + 0.001, 2, (p_mid[0], p_mid[1]), iris_col, ir_r))
                if ir_r >= 2:
                    poly_queue.append((zf + 0.0004, 2, (p_mid[0], p_mid[1] + max(1, ir_r // 3)), iris_hi, max(1, ir_r // 2)))
                    poly_queue.append((zf, 2, (p_mid[0], p_mid[1]), (20, 14, 32), max(1, ir_r // 2)))
                    poly_queue.append((zf - 0.0005, 2, (p_mid[0] - max(1, ir_r // 3), p_mid[1] - max(1, ir_r // 3)), (255, 255, 255), 1))
                poly_queue.append((zf - 0.001, 1, ((p_in[0], p_in[1]), (p_top[0], p_top[1])), lash_col, lw_lash))
                poly_queue.append((zf - 0.001, 1, ((p_top[0], p_top[1]), (p_wing[0], p_wing[1])), lash_col, lw_lash))

            # Expressive animated anime eyebrows (V-furrow on angry, worried arch on pain!)
            b_in_dy = 0.028 - 0.011 * angry + 0.008 * pain + 0.004 * happy
            b_out_dy = 0.028 + 0.005 * angry - 0.006 * pain + 0.004 * happy
            b_in = proj_loc(ex - sgn * 0.020, ey + b_in_dy, ez + 0.004)
            b_out = proj_loc(ex + sgn * 0.022, ey + b_out_dy, ez - 0.006)
            if b_in and b_out:
                poly_queue.append((zf - 0.001, 1, ((b_in[0], b_in[1]), (b_out[0], b_out[1])), brow_col, max(1, lw_lash - 1)))

        # Expressive animated anime mouth (open battle cry / cheerful smile / confident smirk / wince!)
        my = 0.026
        mz = 0.097
        open_h = 0.003 + 0.012 * m_open + 0.005 * m_smile + 0.005 * m_wince
        c_lift_l = 0.005 * m_smile - 0.004 * m_wince
        c_lift_r = 0.005 * m_smile + 0.005 * m_smirk - 0.004 * m_wince
        l_l = proj_loc(-0.016 - 0.004 * m_open, my + c_lift_l, mz)
        l_r = proj_loc(0.016 + 0.004 * m_open, my + c_lift_r, mz)
        l_t = proj_loc(0.0, my + 0.003 + 0.003 * m_open, mz + 0.002)
        l_b = proj_loc(0.0, my - open_h, mz + 0.001)
        if l_l and l_r and l_t and l_b:
            zm = l_t[2] - 0.018
            if math.hypot(l_r[0] - l_l[0], l_r[1] - l_l[1]) >= 2.0:
                m_col = (176, 62, 78) if (m_open > 0.25 or m_wince > 0.35) else lip_col
                poly_queue.append((zm, 0, ((l_l[0], l_l[1]), (l_t[0], l_t[1]), (l_r[0], l_r[1]), (l_b[0], l_b[1])), m_col))

    def _enqueue_fighter(self, f, camera, poly_queue, light_dir, title_mode, time_now, dt):
        W, H = self.width, self.height
        char_id = getattr(f, "character_id", "mireille")
        model, weapon = self._get_char_asset(char_id)
        state_norm = f.state_frames / float(max(1, f.state_total))
        yaw_vel = (f.yaw - f.prev_yaw) * 60.0
        pose, root_off = f.animator.evaluate(
            dt, time_now, f.state, state_norm,
            f.move_speed_local, f.side_speed_local, f.vy, yaw_vel,
            title_mode=title_mode,
        )
        facial_weights, facial_gaze = (
            f.facial.evaluate(dt, time_now, f.state, state_norm, title_mode=title_mode)
            if hasattr(f, "facial") else (None, (0.0, 0.0))
        )
        world_mats, skin_mats = model.compute_skin_matrices(
            (f.x, f.y, f.z), f.yaw * (180.0 / math.pi), pose, root_offset=root_off
        )
        f.last_world_mats = world_mats
        f.last_skin_mats = skin_mats

        lx, ly, lz = light_dir
        # Camera view direction for specular highlights on Carillon steel & boots!
        cx_cam, cy_cam, cz_cam = camera.eye
        m = camera.vp_mat
        m0, m1, m2, m3 = m[0], m[1], m[2], m[3]
        m4, m5, m6, m7 = m[4], m[5], m[6], m[7]
        m12, m13, m14, m15 = m[12], m[13], m[14], m[15]
        hw, hh = W * 0.5, H * 0.5
        pal = f.palette
        flash = f.flash_white
        rage_glow = 1.0 if f.rage >= 99.0 else 0.0

        skin_mats_np = _np.array(skin_mats, dtype=_np.float32).reshape(-1, 4, 4) if HAS_NUMPY else None
        for part in model.parts:
            part_cols = self._get_part_colors(f.palette_idx, part, pal, char_id=char_id)
            fw_arg = facial_weights if (part.name == "M_head" and facial_weights) else None
            if HAS_NUMPY:
                wv, _ = model.skin_submesh_np(part, skin_mats_np, facial_weights=fw_arg, facial_gaze=facial_gaze)
                wv_list = wv.tolist()
            else:
                wv_list, _ = model.skin_submesh_py(part, skin_mats, facial_weights=fw_arg, facial_gaze=facial_gaze)

            proj = [None] * len(wv_list)
            for i, (vx, vy, vz) in enumerate(wv_list):
                cw = m12*vx + m13*vy + m14*vz + m15
                if cw > 0.55:
                    iw = 1.0 / cw
                    sx = ((m0*vx + m1*vy + m2*vz + m3) * iw + 1.0) * hw
                    sy = (1.0 - (m4*vx + m5*vy + m6*vz + m7) * iw) * hh
                    proj[i] = (sx, sy, cw)

            ds = part.double_sided
            tris = part.tris
            is_head = (part.name == "M_head")
            for ti in range(part.n_tris):
                ia, ib, ic = tris[ti]
                pa, pb, pc = proj[ia], proj[ib], proj[ic]
                if pa is None or pb is None or pc is None:
                    continue
                ax, ay, az = pa
                bx, by, bz = pb
                cx_, cy_, cz = pc
                area2 = (bx - ax) * (cy_ - ay) - (by - ay) * (cx_ - ax)
                if not ds and area2 >= 0.0:
                    continue

                va, vb, vc = wv_list[ia], wv_list[ib], wv_list[ic]
                e1x, e1y, e1z = vb[0] - va[0], vb[1] - va[1], vb[2] - va[2]
                e2x, e2y, e2z = vc[0] - va[0], vc[1] - va[1], vc[2] - va[2]
                nx = e1y * e2z - e1z * e2y
                ny = e1z * e2x - e1x * e2z
                nz = e1x * e2y - e1y * e2x
                nl = math.sqrt(nx*nx + ny*ny + nz*nz)
                if nl < 1e-8:
                    continue
                ndotl = (nx*lx + ny*ly + nz*lz) / nl
                if ds and area2 > 0.0:
                    ndotl = -ndotl

                # Smooth soft cel shading on porcelain face so it never looks faceted; crisp 3-band BlazBlue cel on cloth/armor!
                if is_head:
                    sh = 0.86 + 0.20 * clamp(ndotl, -0.3, 1.0)
                    rim = 0.08 if ndotl < -0.2 else 0.0
                else:
                    if ndotl > 0.52:
                        sh = 1.16
                    elif ndotl > 0.08:
                        sh = 0.90
                    else:
                        sh = 0.60
                    rim = 0.24 if ndotl < -0.18 else 0.0

                cr, cg, cb = part_cols[ti]
                # Warm brazier-crimson rim accent + moonlight key
                r = int(clamp(cr * sh + rim * 92.0 + flash * 155.0 + rage_glow * 24.0, 0, 255))
                g = int(clamp(cg * sh + rim * 28.0 + flash * 155.0, 0, 255))
                b = int(clamp(cb * sh + rim * 44.0 + flash * 155.0, 0, 255))

                zavg = (az + bz + cz) * 0.3333
                poly_queue.append((zavg, 0, ((ax, ay), (bx, by), (cx_, cy_)), (r, g, b)))

        # Crisp 3D-projected anime facial features right on Mireille's head!
        head_idx = model.bone_index["Head"]
        self._enqueue_face_features(world_mats[head_idx], camera, poly_queue, pal, flash, char_id=char_id, facial_weights=facial_weights, facial_gaze=facial_gaze)

        # Sculpted weapon(s) attached to R_Hand, plus a twin blade in L_Hand for dual wielders
        slots = [(weapon, "R_Hand")]
        if getattr(weapon, "offhand", None) is not None:
            slots.append((weapon.offhand, "L_Hand"))
        for wpn, hand_name in slots:
            hand_mat = world_mats[model.bone_index[hand_name]]
            sw_verts, w_base, w_tip = wpn.transform(hand_mat)
            if hand_name == "R_Hand":
                f.record_sword_trail(w_base, w_tip)
            else:
                f.record_offhand_trail(w_base, w_tip)
            sw_cols = wpn.get_colors(pal, overdrive=(f.rage >= 99.0))

            sw_proj = [camera.project(v, W, H) for v in sw_verts]
            for ti, (ia, ib, ic) in enumerate(wpn.tris):
                pa, pb, pc = sw_proj[ia], sw_proj[ib], sw_proj[ic]
                if pa is None or pb is None or pc is None:
                    continue
                if pa[2] < 0.45 or pb[2] < 0.45 or pc[2] < 0.45:
                    continue
                va, vb, vc = sw_verts[ia], sw_verts[ib], sw_verts[ic]
                e1x, e1y, e1z = vb[0] - va[0], vb[1] - va[1], vb[2] - va[2]
                e2x, e2y, e2z = vc[0] - va[0], vc[1] - va[1], vc[2] - va[2]
                nx = e1y * e2z - e1z * e2y
                ny = e1z * e2x - e1x * e2z
                nz = e1x * e2y - e1y * e2x
                nl = max(1e-7, math.sqrt(nx*nx + ny*ny + nz*nz))
                nx, ny, nz = nx / nl, ny / nl, nz / nl

                ndotl = abs(nx*lx + ny*ly + nz*lz)
                tag = wpn.tags[ti]
                cr, cg, cb = sw_cols[ti]

                if tag == "core":
                    # Luminous reliquary crimson-gold fuller vein
                    sh = 1.24 if f.rage < 99.0 else 1.48
                    spec = 0.0
                elif tag in ("edge", "trim"):
                    # Cold polished cathedral steel / tarnished brass with directional specular glint!
                    mx_v = (va[0] + vb[0] + vc[0]) * 0.3333
                    my_v = (va[1] + vb[1] + vc[1]) * 0.3333
                    mz_v = (va[2] + vb[2] + vc[2]) * 0.3333
                    vx_c, vy_c, vz_c = cx_cam - mx_v, cy_cam - my_v, cz_cam - mz_v
                    vl_c = max(1e-5, math.sqrt(vx_c*vx_c + vy_c*vy_c + vz_c*vz_c))
                    hx_s, hy_s, hz_s = lx + vx_c / vl_c, ly + vy_c / vl_c, lz + vz_c / vl_c
                    hl_s = max(1e-5, math.sqrt(hx_s*hx_s + hy_s*hy_s + hz_s*hz_s))
                    ndoth = abs((nx*hx_s + ny*hy_s + nz*hz_s) / hl_s)
                    spec = (ndoth ** 10) * 85.0
                    sh = 0.62 + 0.56 * ndotl
                else:
                    sh = 0.54 + 0.52 * ndotl
                    spec = 0.0

                col = (
                    int(clamp(cr * sh + spec, 0, 255)),
                    int(clamp(cg * sh + spec, 0, 255)),
                    int(clamp(cb * sh + spec * 1.05, 0, 255)),
                )
                z_bias = 0.075 if tag == "core" else 0.04
                zavg = (pa[2] + pb[2] + pc[2]) * 0.3333 - z_bias
                poly_queue.append((zavg, 0, ((pa[0], pa[1]), (pb[0], pb[1]), (pc[0], pc[1])), col))

    def _draw_vfx(self, surf, camera, combat, fighters):
        W, H = self.width, self.height
        fx = self._fx_surf
        fx.fill((0, 0, 0, 0))
        dirty = False
        tnow = combat.time_now

        # 2. Penance Ignited (100% Stigmata) Fighter Aura Wisps
        for f in fighters:
            if f.rage >= 99.0 and not f.ring_out:
                dirty = True
                ac = f.palette["aura"]
                for k in range(5):
                    ang = tnow * 3.2 + k * 1.256
                    h_off = 0.25 + ((tnow * 1.4 + k * 0.35) % 1.45)
                    rad = 0.44 * (1.0 - h_off * 0.25)
                    sp = camera.project((f.x + math.cos(ang) * rad, f.y + h_off, f.z + math.sin(ang) * rad), W, H)
                    if sp:
                        r_px = max(2, int(H / (sp[2] * 38.0)))
                        pygame.draw.circle(fx, (*ac, 95), (int(sp[0]), int(sp[1])), r_px * 2)
                        pygame.draw.circle(fx, (255, 228, 220, 165), (int(sp[0]), int(sp[1])), r_px)

        # 3. Tapered Multi-Layered Luminous Carillon Slash Ribbons!
        for f in fighters:
            tr = f.sword_trail
            if len(tr) >= 2:
                dirty = True
                c_in = f.palette["trail_inner"]
                c_out = f.palette["trail_outer"]
                n_seg = len(tr) - 1
                for i in range(n_seg):
                    b0, t0, life0, mlife = tr[i]
                    b1, t1, life1, _ = tr[i + 1]
                    # Pull inner ribbon edge slightly toward tip as it fades for a razor crescent taper!
                    fade0 = clamp(life0 / mlife, 0.0, 1.0)
                    fade1 = clamp(life1 / mlife, 0.0, 1.0)
                    w0 = fade0 * 0.56
                    w1 = fade1 * 0.56
                    mb0 = (b0[0] * w0 + t0[0] * (1.0 - w0),
                           b0[1] * w0 + t0[1] * (1.0 - w0),
                           b0[2] * w0 + t0[2] * (1.0 - w0))
                    mb1 = (b1[0] * w1 + t1[0] * (1.0 - w1),
                           b1[1] * w1 + t1[1] * (1.0 - w1),
                           b1[2] * w1 + t1[2] * (1.0 - w1))
                    pb0 = camera.project(mb0, W, H)
                    pt0 = camera.project(t0, W, H)
                    pb1 = camera.project(mb1, W, H)
                    pt1 = camera.project(t1, W, H)
                    if pb0 and pt0 and pb1 and pt1:
                        a = int(clamp((fade0 ** 1.25) * 185, 0, 195))
                        quad = [(pb0[0], pb0[1]), (pt0[0], pt0[1]), (pt1[0], pt1[1]), (pb1[0], pb1[1])]
                        pygame.draw.polygon(fx, (*c_out, a), quad)
                        # Hot silver-white leading razor streak along blade tip!
                        lw_tip = max(2, int(H / 220))
                        pygame.draw.line(fx, (*c_in, min(255, a + 65)), (pt0[0], pt0[1]), (pt1[0], pt1[1]), lw_tip)

        # 4. Choir Crescent 3D Energy Waves
        for p in combat.projectiles:
            dirty = True
            fx_d, fz_d = math.sin(p.yaw), math.cos(p.yaw)
            rx_d, rz_d = -fz_d, fx_d
            pts_out, pts_in = [], []
            for k in range(7):
                u = (k / 6.0) * 2.0 - 1.0
                bulge = (1.0 - u * u) * 0.72
                w_out = (p.x + fx_d * bulge + rx_d * u * 0.45, p.y + u * 0.80, p.z + fz_d * bulge + rz_d * u * 0.45)
                w_in = (p.x + fx_d * (bulge - 0.34) + rx_d * u * 0.32, p.y + u * 0.80, p.z + fz_d * (bulge - 0.34) + rz_d * u * 0.32)
                po = camera.project(w_out, W, H)
                pi = camera.project(w_in, W, H)
                if po and pi:
                    pts_out.append((po[0], po[1]))
                    pts_in.append((pi[0], pi[1]))
            if len(pts_out) >= 3:
                poly = pts_out + list(reversed(pts_in))
                pygame.draw.polygon(fx, (*p.color_outer, 185), poly)
                pygame.draw.lines(fx, (*p.color_inner, 245), False, pts_out, max(2, int(H / 200)))

        # 5. Expanding Shockwave Rings (Iron Repel Parry, Heavy Cleave, Last Rites)
        for r in combat.rings:
            dirty = True
            t = 1.0 - (r.life / r.max_life)
            rad = 0.25 + r.max_rad * t
            alpha = int(clamp((1.0 - t) * 235, 0, 240))
            pts = []
            for k in range(18):
                ang = k * math.pi * 2.0 / 18.0
                if r.horizontal:
                    wp = (r.x + math.cos(ang) * rad, r.y, r.z + math.sin(ang) * rad)
                else:
                    wp = (r.x + math.cos(ang) * rad, r.y + math.sin(ang) * rad, r.z)
                sp = camera.project(wp, W, H)
                if sp:
                    pts.append((sp[0], sp[1]))
            if len(pts) >= 4:
                pygame.draw.lines(fx, (*r.color, alpha), True, pts, max(2, int(H / 210)))

        # 6. Dynamic Impact & Clash Sparks
        for s in combat.sparks:
            dirty = True
            p0 = camera.project((s.x, s.y, s.z), W, H)
            p1 = camera.project((s.x - s.vx * 0.042, s.y - s.vy * 0.042, s.z - s.vz * 0.042), W, H)
            if p0 and p1:
                a = int(clamp((s.life / s.max_life) * 255, 0, 255))
                pygame.draw.line(fx, (*s.color, a), (p0[0], p0[1]), (p1[0], p1[1]), max(2, int(H / 320)))

        # 6b. Sanctuary Votive Candle Glints + Heavy Rain Slanted Nocturnal Drizzle & Wet Floor Ripples!
        for cx_c, cy_c, cz_c, ph in getattr(self.arena, "candles", ()):
            sp = camera.project((cx_c, cy_c + 0.10, cz_c), W, H)
            if sp and 1.0 < sp[2] < 24.0:
                dirty = True
                flk = 0.85 + 0.15 * math.sin(tnow * 10.8 + ph)
                r_c = max(2, int(clamp(H / (sp[2] * 92.0), 2.0, 6.0)))
                pygame.draw.circle(fx, (255, 152, 54, int(92 * flk)), (int(sp[0]), int(sp[1])), r_c * 2)
                pygame.draw.circle(fx, (255, 240, 178, 220), (int(sp[0]), int(sp[1])), max(1, r_c // 2))

        for rd in getattr(self.arena, "rain_drops", ()):
            p0 = camera.project((rd[0], rd[1], rd[2]), W, H)
            p1 = camera.project((rd[0] + 0.045, rd[1] - rd[4], rd[2]), W, H)
            if p0 and p1 and 1.2 < p0[2] < 20.0:
                dirty = True
                al = int(clamp(82 - p0[2] * 3.0, 18, 72))
                pygame.draw.line(fx, (176, 198, 242, al), (p0[0], p0[1]), (p1[0], p1[1]), 1)

        for sp_r in getattr(self.arena, "rain_splashes", ()):
            t_sp = sp_r[2] / max(1e-4, sp_r[3])
            rad_w = 0.03 + sp_r[4] * t_sp
            al = int(clamp((1.0 - t_sp) * 95, 0, 95))
            pts_r = []
            for k in range(8):
                a = k * math.pi * 0.25
                q = camera.project((sp_r[0] + math.cos(a) * rad_w, 0.022, sp_r[1] + math.sin(a) * rad_w), W, H)
                if q:
                    pts_r.append((q[0], q[1]))
            if len(pts_r) >= 4:
                dirty = True
                pygame.draw.lines(fx, (182, 206, 246, al), True, pts_r, 1)

        # 7. Warm Rising Brazier Embers
        for e in self.arena.embers:
            sp = camera.project((e[0], e[1], e[2]), W, H)
            if sp and 1.0 < sp[2] < 24.0:
                dirty = True
                rad = max(1, int(clamp(H / (sp[2] * 125.0) * e[7], 1.5, 4.5)))
                pygame.draw.circle(fx, (255, 165, 76, 175), (int(sp[0]), int(sp[1])), rad)

        # 8. Tumbling Gothic Crimson Rose Petals!
        for pt in self.arena.petals:
            sp = camera.project((pt[0], pt[1], pt[2]), W, H)
            if sp and 1.2 < sp[2] < 22.0:
                dirty = True
                sz = clamp(H / (sp[2] * 62.0), 2.5, 8.5)
                ang = pt[6]
                ca, sa = math.cos(ang), math.sin(ang)
                sx, sy = sp[0], sp[1]
                # Delicate tilted diamond petal silhouette
                p_pts = [
                    (sx + ca * sz, sy + sa * sz * 0.7),
                    (sx - sa * sz * 0.45, sy + ca * sz * 0.45),
                    (sx - ca * sz, sy - sa * sz * 0.7),
                    (sx + sa * sz * 0.45, sy - ca * sz * 0.45),
                ]
                pygame.draw.polygon(fx, (184, 28, 52, 185), p_pts)

        # 6b. Bespoke Character 3D Elemental VFX Props in Software Renderer!
        for ep in getattr(combat, "elemental_props", ()):
            u_t = 1.0 - (ep.life / max(1e-4, ep.max_life))
            fade = clamp(min(u_t * 6.0, (1.0 - u_t) * 2.5), 0.0, 1.0)
            a1 = int(215 * fade)
            a2 = int(155 * fade)
            if ep.kind in ("ice_spire", "flame_burst"):
                h_cur = ep.scale * (1.45 if ep.kind == "ice_spire" else 1.65)
                rad = ep.scale * (0.24 if ep.kind == "ice_spire" else 0.48)
                p_tip = camera.project((ep.x, ep.y + h_cur, ep.z), W, H)
                p_l = camera.project((ep.x - rad, ep.y, ep.z), W, H)
                p_r = camera.project((ep.x + rad, ep.y, ep.z), W, H)
                if p_tip and p_l and p_r:
                    dirty = True
                    pygame.draw.polygon(fx, (*ep.color2, a2), [(p_l[0], p_l[1]), (p_r[0], p_r[1]), (p_tip[0], p_tip[1])])
                    pygame.draw.line(fx, (*ep.color, a1), (p_tip[0], p_tip[1]), ((p_l[0] + p_r[0]) * 0.5, (p_l[1] + p_r[1]) * 0.5), 2)
            elif ep.kind in ("pentagram", "holy_sigil"):
                rad = ep.scale * 1.12
                ring_pts = []
                for k in range(16):
                    ang = k * math.tau / 16.0 + ep.phase * 0.35
                    sp = camera.project((ep.x + math.cos(ang) * rad, ep.y, ep.z + math.sin(ang) * rad), W, H)
                    if sp:
                        ring_pts.append((sp[0], sp[1]))
                if len(ring_pts) >= 4:
                    dirty = True
                    pygame.draw.lines(fx, (*ep.color2, a1), True, ring_pts, 2)
                if ep.kind == "pentagram":
                    star_pts = []
                    for k in range(5):
                        ang = (k * 2) * math.tau / 5.0 + ep.phase * 0.35
                        sp = camera.project((ep.x + math.cos(ang) * rad * 0.9, ep.y + 0.02, ep.z + math.sin(ang) * rad * 0.9), W, H)
                        if sp:
                            star_pts.append((sp[0], sp[1]))
                    if len(star_pts) == 5:
                        pygame.draw.lines(fx, (*ep.color, a1), True, star_pts, 2)
            elif ep.kind == "skull_wisp":
                sp = camera.project((ep.x, ep.y + math.sin(ep.phase * 1.6) * 0.14, ep.z), W, H)
                if sp:
                    dirty = True
                    rr = max(4, int(H / (sp[2] * 22.0) * ep.scale))
                    pygame.draw.circle(fx, (*ep.color2, a2), (int(sp[0]), int(sp[1])), int(rr * 1.6))
                    pygame.draw.circle(fx, (*ep.color, a1), (int(sp[0]), int(sp[1])), rr)
            elif ep.kind in ("blood_vortex", "ribbon_vortex"):
                pts = []
                for k in range(14):
                    tk = k / 13.0
                    ang = tk * math.tau * 1.3 + ep.phase * 1.6
                    rad = ep.scale * (0.45 + 0.72 * tk)
                    py = ep.y + (0.1 + 1.35 * tk if ep.kind == "blood_vortex" else 0.3 * math.sin(tk * math.tau))
                    sp = camera.project((ep.x + math.cos(ang) * rad, py, ep.z + math.sin(ang) * rad), W, H)
                    if sp:
                        pts.append((sp[0], sp[1]))
                if len(pts) >= 2:
                    dirty = True
                    pygame.draw.lines(fx, (*ep.color2, a1), False, pts, 3)

        if dirty:
            surf.blit(fx, (0, 0))
