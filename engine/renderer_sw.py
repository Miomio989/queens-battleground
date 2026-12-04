"""Ultra-Fast Pure-PyGame 3D Software Rasterizer (BlazBlue / Castlevania Cel-Shaded Look).

Zero OpenGL or third-party dependencies required! Renders:
  - Deep midnight gothic sky + glowing Crimson Blood Moon + atmospheric moonbeam halo
  - 3D Cathedral of the Blood Moon arena (circular stone ritual floor, crimson runes, gothic pillars, stained glass, spires)
  - Real-time 25-bone rigged Vespera (LOD1 1,609 tris) with baked painterly texture colors + 2-band directional & crimson rim lighting
  - Custom 3D Runed Gothic Greatsword ('Eclipse Cleaver') + glowing slash ribbons + energy waves + shockwave rings + sparks
  - Full 2D Gothic Arcade HUD
"""
import math
import pygame

from engine.config import ARENA_RADIUS
from engine.math3d import clamp
from engine.mesh import HAS_NUMPY

if HAS_NUMPY:
    import numpy as _np


class SoftwareRenderer:
    """High-speed Pure-PyGame 3D software renderer with automatic NumPy acceleration when present."""

    NAME = "SW"

    def __init__(self, width, height, model_lod1, sword_mesh, arena):
        self.width = width
        self.height = height
        self.model = model_lod1
        self.sword = sword_mesh
        self.arena = arena
        self.screen = pygame.display.set_mode((width, height))
        self._palette_cache = {}
        self._sky_surf = None
        self._fx_surf = None
        self._rebuild_caches()

    def resize(self, width, height):
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height))
        self._rebuild_caches()

    def _rebuild_caches(self):
        W, H = self.width, self.height
        # Pre-render dramatic midnight-indigo + crimson horizon gothic sky gradient!
        sky = pygame.Surface((W, H))
        for y in range(0, H, 2):
            t = y / float(max(1, H - 1))
            if t < 0.52:
                u = t / 0.52
                r = int(10 + 38 * (u ** 1.7))
                g = int(8 + 12 * u)
                b = int(26 + 26 * u)
            elif t < 0.72:
                u = (t - 0.52) / 0.20
                r = int(48 + 38 * (1.0 - abs(u - 0.4)))
                g = int(20 - 6 * u)
                b = int(52 - 22 * u)
            else:
                u = (t - 0.72) / 0.28
                r = int(18 * (1.0 - u * 0.5))
                g = int(10 * (1.0 - u * 0.5))
                b = int(24 * (1.0 - u * 0.4))
            pygame.draw.rect(sky, (clamp(r, 0, 255), clamp(g, 0, 255), clamp(b, 0, 255)), (0, y, W, 2))

        # Giant Glowing Crimson Blood Moon (iconic gothic Castlevania / concept-art backdrop!)
        mx = int(W * 0.54)
        my = int(H * 0.25)
        mr = int(H * 0.20)
        # Soft atmospheric crimson halo rings
        halo = pygame.Surface((W, H), pygame.SRCALPHA)
        for mult, alpha, col in (
            (2.15, 22, (160, 18, 40)),
            (1.65, 36, (205, 28, 52)),
            (1.30, 58, (238, 48, 70)),
            (1.10, 95, (255, 78, 92)),
        ):
            pygame.draw.circle(halo, (*col, alpha), (mx, my), int(mr * mult))
        sky.blit(halo, (0, 0))
        # Blood Moon body + subtle eclipse craters
        pygame.draw.circle(sky, (244, 86, 98), (mx, my), mr)
        pygame.draw.circle(sky, (218, 54, 72), (mx - int(mr * 0.22), my - int(mr * 0.14)), int(mr * 0.42))
        pygame.draw.circle(sky, (255, 148, 148), (mx + int(mr * 0.18), my + int(mr * 0.12)), int(mr * 0.62), max(2, mr // 18))
        pygame.draw.circle(sky, (198, 42, 62), (mx + int(mr * 0.25), my - int(mr * 0.24)), int(mr * 0.24))

        # Distant gothic cathedral skyline silhouettes framing the Blood Moon!
        sil_col = (14, 9, 22)
        horizon = int(H * 0.62)
        towers = [
            (0.06, 0.26, 0.055), (0.14, 0.34, 0.065), (0.24, 0.22, 0.05),
            (0.76, 0.28, 0.06), (0.86, 0.38, 0.07), (0.94, 0.24, 0.055),
        ]
        for tx_n, th_n, tw_n in towers:
            tx = int(W * tx_n)
            tw = int(W * tw_n)
            th = int(H * th_n)
            pygame.draw.rect(sky, sil_col, (tx - tw // 2, horizon - th, tw, th + H - horizon))
            pygame.draw.polygon(sky, sil_col, [
                (tx - tw // 2 - 4, horizon - th),
                (tx, horizon - th - int(th * 0.42)),
                (tx + tw // 2 + 4, horizon - th),
            ])
            # Faint crimson lancet window slit inside silhouette tower
            pygame.draw.rect(sky, (135, 22, 38), (tx - max(2, tw // 9), horizon - int(th * 0.72), max(4, tw // 4), int(th * 0.28)))

        self._sky_surf = sky
        self._fx_surf = pygame.Surface((W, H), pygame.SRCALPHA)

    def _get_part_colors(self, palette_idx, part, palette):
        key = (palette_idx, part.name)
        cols = self._palette_cache.get(key)
        if cols is None:
            cols = part.get_palette_tri_rgb(palette)
            self._palette_cache[key] = cols
        return cols

    def render_frame(self, combat, camera, hud, ui_state, dt, fps):
        W, H = self.width, self.height
        surf = self.screen
        surf.blit(self._sky_surf, (0, 0))

        # Super Flash dark crimson theater backdrop!
        if combat.super_flash_timer > 0.0:
            dim = pygame.Surface((W, H), pygame.SRCALPHA)
            dim.fill((36, 4, 14, 135))
            surf.blit(dim, (0, 0))

        # 1. Draw 3D Gothic Cathedral Arena (distant spires, pillars, stained glass, circular floor, crimson runes)
        self._draw_arena(surf, camera, combat.time_now)

        # 2. Ground shadows for active fighters
        fighters = [combat.p1] if combat.phase == "TITLE" else [combat.p1, combat.p2]
        for f in fighters:
            if not f.ring_out:
                self._draw_ground_shadow(surf, camera, f.x, f.z, max(0.35, 0.72 - f.y * 0.14))

        # 3. Skin & collect all 3D character + greatsword polygons (sorted back-to-front!)
        poly_queue = []
        # Key directional light from high front-right + crimson moon backlight!
        lx, ly, lz = 0.42, 0.72, 0.55
        ll = math.sqrt(lx*lx + ly*ly + lz*lz)
        lx, ly, lz = lx / ll, ly / ll, lz / ll

        for f in fighters:
            self._enqueue_fighter(f, camera, poly_queue, (lx, ly, lz), combat.phase == "TITLE", combat.time_now, dt)

        # Sort and rasterize characters + greatswords cleanly
        poly_queue.sort(key=lambda item: item[0], reverse=True)
        draw_poly = pygame.draw.polygon
        for _, pts, col, outline in poly_queue:
            draw_poly(surf, col, pts)
            if outline is not None:
                draw_poly(surf, outline, pts, 1)

        # 4. Additive-feel translucent VFX layer (Slash Ribbons, Blood Moon Waves, Shockwave Rings, Sparks, Embers!)
        self._draw_vfx(surf, camera, combat, fighters)

        # 5. Render Crisp 2D Gothic HUD / Title Menu / Pause Overlay
        mode_tag = f"{H}p | SW"
        if ui_state["screen"] == "TITLE":
            hud.draw_title_menu(
                surf, ui_state["menu_sel"], ui_state["p1_pal"], ui_state["p2_pal"],
                combat.time_now, mode_tag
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

            # Frustum screen-bounds quick reject
            if max(sx0, sx1, sx2) < -20 or min(sx0, sx1, sx2) > W + 20:
                continue
            if max(sy0, sy1, sy2) < -20 or min(sy0, sy1, sy2) > H + 20:
                continue

            zavg = (w0 + w1 + w2) * 0.3333
            # Atmospheric gothic distance fog blend toward deep violet-obsidian
            fog = clamp((zavg - 10.0) / 34.0, 0.0, 0.72)
            r = int(clamp(rgb[0] * shade_mul * (1.0 - fog) + 18.0 * fog, 0, 255))
            g = int(clamp(rgb[1] * shade_mul * (1.0 - fog) + 12.0 * fog, 0, 255))
            b = int(clamp(rgb[2] * shade_mul * (1.0 - fog) + 28.0 * fog, 0, 255))
            out_list.append((zavg, ((sx0, sy0), (sx1, sy1), (sx2, sy2)), (r, g, b)))

    def _draw_arena(self, surf, camera, time_now):
        bg_polys = []
        self._project_tri_list(self.arena.spire_tris, camera, bg_polys, 0.92)
        self._project_tri_list(self.arena.pillar_tris, camera, bg_polys, 1.0)
        pulse = 0.88 + 0.14 * math.sin(time_now * 2.5)
        self._project_tri_list(self.arena.glass_tris, camera, bg_polys, pulse)
        self._project_tri_list(self.arena.rim_tris, camera, bg_polys, 1.0)
        bg_polys.sort(key=lambda x: x[0], reverse=True)
        for _, pts, col in bg_polys:
            pygame.draw.polygon(surf, col, pts)

        # Draw circular obsidian stone arena floor on top of pedestal rim
        floor_polys = []
        self._project_tri_list(self.arena.floor_tris, camera, floor_polys, 1.05)
        floor_polys.sort(key=lambda x: x[0], reverse=True)
        for _, pts, col in floor_polys:
            pygame.draw.polygon(surf, col, pts)

        # Draw crisp glowing crimson runic circles & 8-pointed arcane star on floor!
        W, H = self.width, self.height
        for ring_pts, rcol in self.arena.rune_rings:
            proj = []
            for p in ring_pts:
                sp = camera.project(p, W, H)
                if sp is not None:
                    proj.append((sp[0], sp[1]))
            if len(proj) >= 3:
                pygame.draw.lines(surf, rcol, True, proj, max(1, int(H / 360)))

        # Center 8-pointed ritual seal lines
        sr = ARENA_RADIUS * 0.28
        for k in range(8):
            a1 = k * math.pi * 0.25
            a2 = a1 + math.pi * 0.75
            p1 = camera.project((math.cos(a1) * sr, 0.02, math.sin(a1) * sr), W, H)
            p2 = camera.project((math.cos(a2) * sr, 0.02, math.sin(a2) * sr), W, H)
            if p1 and p2:
                pygame.draw.line(surf, (190, 38, 62), (p1[0], p1[1]), (p2[0], p2[1]), 1)

    def _draw_ground_shadow(self, surf, camera, cx, cz, rad):
        W, H = self.width, self.height
        r_eff = rad * 0.72
        pts = []
        for k in range(12):
            a = k * math.pi * 2.0 / 12.0
            sp = camera.project((cx + math.cos(a) * r_eff, 0.025, cz + math.sin(a) * r_eff), W, H)
            if sp is not None:
                pts.append((sp[0], sp[1]))
        if len(pts) >= 3:
            self._fx_surf.fill((0, 0, 0, 0))
            pygame.draw.polygon(self._fx_surf, (6, 3, 12, 135), pts)
            surf.blit(self._fx_surf, (0, 0))

    def _enqueue_fighter(self, f, camera, poly_queue, light_dir, title_mode, time_now, dt):
        W, H = self.width, self.height
        state_norm = f.state_frames / float(max(1, f.state_total))
        yaw_vel = (f.yaw - f.prev_yaw) * 60.0
        pose, root_off = f.animator.evaluate(
            dt, time_now, f.state, state_norm,
            f.move_speed_local, f.side_speed_local, f.vy, yaw_vel,
            title_mode=title_mode,
        )
        world_mats, skin_mats = self.model.compute_skin_matrices(
            (f.x, f.y, f.z), f.yaw * (180.0 / math.pi), pose, root_offset=root_off
        )
        f.last_world_mats = world_mats
        f.last_skin_mats = skin_mats

        lx, ly, lz = light_dir
        m = camera.vp_mat
        m0, m1, m2, m3 = m[0], m[1], m[2], m[3]
        m4, m5, m6, m7 = m[4], m[5], m[6], m[7]
        m12, m13, m14, m15 = m[12], m[13], m[14], m[15]
        hw, hh = W * 0.5, H * 0.5
        pal = f.palette
        flash = f.flash_white
        rage_glow = 1.0 if f.rage >= 99.0 else 0.0

        # Skin each submesh (NumPy vectorized fast path OR clean pure-Python fallback!)
        skin_mats_np = _np.array(skin_mats, dtype=_np.float32).reshape(-1, 4, 4) if HAS_NUMPY else None
        for part in self.model.parts:
            part_cols = self._get_part_colors(f.palette_idx, part, pal)
            if HAS_NUMPY:
                wv, _ = self.model.skin_submesh_np(part, skin_mats_np)
                wv_list = wv.tolist()
            else:
                wv_list, _ = self.model.skin_submesh_py(part, skin_mats)

            # Project all vertices of this submesh once
            proj = [None] * len(wv_list)
            for i, (vx, vy, vz) in enumerate(wv_list):
                cw = m12*vx + m13*vy + m14*vz + m15
                if cw > 0.65:
                    iw = 1.0 / cw
                    sx = ((m0*vx + m1*vy + m2*vz + m3) * iw + 1.0) * hw
                    sy = (1.0 - (m4*vx + m5*vy + m6*vz + m7) * iw) * hh
                    proj[i] = (sx, sy, cw)

            ds = part.double_sided
            tris = part.tris
            for ti in range(part.n_tris):
                ia, ib, ic = tris[ti]
                pa, pb, pc = proj[ia], proj[ib], proj[ic]
                if pa is None or pb is None or pc is None:
                    continue
                ax, ay, az = pa
                bx, by, bz = pb
                cx_, cy_, cz = pc
                # 2D signed screen area for instant backface culling!
                area2 = (bx - ax) * (cy_ - ay) - (by - ay) * (cx_ - ax)
                if not ds and area2 >= 0.0:
                    continue

                # Face normal in world space for crisp BlazBlue 2-band cel shading!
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

                # Stylized anime cel lighting ramp (crisp shadow + bright highlight + crimson moon rim!)
                if ndotl > 0.48:
                    sh = 1.18
                elif ndotl > 0.05:
                    sh = 0.88
                else:
                    sh = 0.56

                cr, cg, cb = part_cols[ti]
                # Crimson Blood Moon backlight rim tint
                rim = 0.22 if ndotl < -0.15 else 0.0
                r = int(clamp(cr * sh + rim * 95.0 + flash * 150.0 + rage_glow * 24.0, 0, 255))
                g = int(clamp(cg * sh + rim * 18.0 + flash * 150.0, 0, 255))
                b = int(clamp(cb * sh + rim * 42.0 + flash * 150.0, 0, 255))

                zavg = (az + bz + cz) * 0.3333
                poly_queue.append((zavg, ((ax, ay), (bx, by), (cx_, cy_)), (r, g, b), None))

        # 3D Gothic Greatsword ('Eclipse Cleaver') attached to R_Hand!
        r_hand_idx = self.model.bone_index["R_Hand"]
        hand_mat = world_mats[r_hand_idx]
        sw_verts, w_base, w_tip = self.sword.transform(hand_mat)
        f.record_sword_trail(w_base, w_tip)
        sw_cols = self.sword.get_colors(pal, overdrive=(f.rage >= 99.0))

        sw_proj = [camera.project(v, W, H) for v in sw_verts]
        for ti, (ia, ib, ic) in enumerate(self.sword.tris):
            pa, pb, pc = sw_proj[ia], sw_proj[ib], sw_proj[ic]
            if pa is None or pb is None or pc is None:
                continue
            if pa[2] < 0.65 or pb[2] < 0.65 or pc[2] < 0.65:
                continue
            va, vb, vc = sw_verts[ia], sw_verts[ib], sw_verts[ic]
            e1x, e1y, e1z = vb[0] - va[0], vb[1] - va[1], vb[2] - va[2]
            e2x, e2y, e2z = vc[0] - va[0], vc[1] - va[1], vc[2] - va[2]
            nx = e1y * e2z - e1z * e2y
            ny = e1z * e2x - e1x * e2z
            nz = e1x * e2y - e1y * e2x
            nl = max(1e-7, math.sqrt(nx*nx + ny*ny + nz*nz))
            ndotl = abs((nx*lx + ny*ly + nz*lz) / nl)
            tag = self.sword.tags[ti]
            sh = 1.25 if tag == "core" else (0.58 + 0.65 * ndotl)
            cr, cg, cb = sw_cols[ti]
            col = (int(clamp(cr * sh, 0, 255)), int(clamp(cg * sh, 0, 255)), int(clamp(cb * sh, 0, 255)))
            outline = (18, 8, 22) if tag != "core" else None
            zavg = (pa[2] + pb[2] + pc[2]) * 0.3333 - 0.08
            poly_queue.append((zavg, ((pa[0], pa[1]), (pb[0], pb[1]), (pc[0], pc[1])), col, outline))

    def _draw_vfx(self, surf, camera, combat, fighters):
        W, H = self.width, self.height
        fx = self._fx_surf
        fx.fill((0, 0, 0, 0))
        dirty = False

        # 1. Glowing 3D Greatsword Slash Ribbons (DMC4 / Bayonetta / Soulcalibur signature!)
        for f in fighters:
            tr = f.sword_trail
            if len(tr) >= 2:
                dirty = True
                c_in = f.palette["trail_inner"]
                c_out = f.palette["trail_outer"]
                for i in range(len(tr) - 1):
                    b0, t0, life0, mlife = tr[i]
                    b1, t1, life1, _ = tr[i + 1]
                    pb0 = camera.project(b0, W, H)
                    pt0 = camera.project(t0, W, H)
                    pb1 = camera.project(b1, W, H)
                    pt1 = camera.project(t1, W, H)
                    if pb0 and pt0 and pb1 and pt1:
                        a = int(clamp((life0 / mlife) * 210, 0, 220))
                        quad = [(pb0[0], pb0[1]), (pt0[0], pt0[1]), (pt1[0], pt1[1]), (pb1[0], pb1[1])]
                        pygame.draw.polygon(fx, (*c_out, a), quad)
                        # Bright hot outer edge along blade tip!
                        pygame.draw.line(fx, (*c_in, min(255, a + 40)), (pt0[0], pt0[1]), (pt1[0], pt1[1]), max(2, H // 220))

        # 2. Blood Moon Crescent Wave Projectiles
        for p in combat.projectiles:
            dirty = True
            fx_dir = math.sin(p.yaw)
            fz_dir = math.cos(p.yaw)
            rx_dir = -fz_dir
            rz_dir = fx_dir
            pts_out = []
            pts_in = []
            for k in range(7):
                u = (k / 6.0) * 2.0 - 1.0  # -1..+1 vertical/curved crescent arc
                fwd_bulge = (1.0 - u * u) * 0.72
                wx = p.x + fx_dir * fwd_bulge + rx_dir * (u * 0.42)
                wy = p.y + u * 0.78
                wz = p.z + fz_dir * fwd_bulge + rz_dir * (u * 0.42)
                sp = camera.project((wx, wy, wz), W, H)
                if sp:
                    pts_out.append((sp[0], sp[1]))
                wx2 = p.x + fx_dir * (fwd_bulge - 0.32) + rx_dir * (u * 0.34)
                wz2 = p.z + fz_dir * (fwd_bulge - 0.32) + rz_dir * (u * 0.34)
                sp2 = camera.project((wx2, wy, wz2), W, H)
                if sp2:
                    pts_in.append((sp2[0], sp2[1]))
            if len(pts_out) >= 3 and len(pts_in) >= 3:
                poly = pts_out + list(reversed(pts_in))
                pygame.draw.polygon(fx, (*p.color_outer, 195), poly)
                pygame.draw.lines(fx, (*p.color_inner, 250), False, pts_out, max(3, H // 180))

        # 3. Expanding 3D Shockwave Rings (Parry, Heavy Slam, Super Flash!)
        for r in combat.rings:
            dirty = True
            t = 1.0 - (r.life / r.max_life)
            rad = 0.25 + r.max_rad * t
            alpha = int((1.0 - t) * 230)
            pts = []
            for k in range(16):
                a = k * math.pi * 2.0 / 16.0
                if r.horizontal:
                    wx, wy, wz = r.x + math.cos(a) * rad, r.y, r.z + math.sin(a) * rad
                else:
                    wx, wy, wz = r.x + math.cos(a) * rad, r.y + math.sin(a) * rad, r.z
                sp = camera.project((wx, wy, wz), W, H)
                if sp:
                    pts.append((sp[0], sp[1]))
            if len(pts) >= 4:
                pygame.draw.lines(fx, (*r.color, alpha), True, pts, max(2, H // 200))

        # 4. Impact & Clash Sparks
        for s in combat.sparks:
            sp0 = camera.project((s.x, s.y, s.z), W, H)
            sp1 = camera.project((s.x - s.vx * 0.035, s.y - s.vy * 0.035, s.z - s.vz * 0.035), W, H)
            if sp0 and sp1:
                dirty = True
                a = int(clamp((s.life / s.max_life) * 255, 0, 255))
                pygame.draw.line(fx, (*s.color, a), (sp0[0], sp0[1]), (sp1[0], sp1[1]), max(2, H // 260))

        # 5. Atmospheric Floating Gothic Embers
        for e in self.arena.embers:
            sp = camera.project((e[0], e[1], e[2]), W, H)
            if sp and 0 <= sp[0] <= W and 0 <= sp[1] <= H:
                dirty = True
                rad = max(1, int(e[5] * H / max(1.5, sp[2])))
                pygame.draw.circle(fx, (255, 78, 86, 175), (int(sp[0]), int(sp[1])), rad)

        if dirty:
            surf.blit(fx, (0, 0))
