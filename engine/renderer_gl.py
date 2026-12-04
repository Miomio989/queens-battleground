"""Hardware-Accelerated OpenGL 1.1 Fixed-Function 3D Renderer via ctypes (ZERO PyOpenGL needed!).

Optimized specifically for low-end 2008-2010 hardware such as Mobile Intel 4 Series Express Chipset:
  - Uses strictly OpenGL 1.1 core API directly from opengl32.dll (Windows) / libGL.so.1 (Linux)
  - Strict Power-of-Two textures only (zero NPOT fallback stalls!)
  - Renders full LOD0 (3,856-tri) textured rigged Vespera with all 9 painterly textures + mirror palettes
  - Real-time directional moonlight + Blood Moon crimson rim light + atmospheric gothic fog
  - Textured Cathedral of the Blood Moon circular floor, stained-glass arches, spires, Blood Moon backdrop
  - Additive-blended 3D sword slash ribbons, Blood Moon energy waves, shockwave rings, sparks, embers
  - Crisp 2D Gothic Arcade HUD composited via orthographic power-of-two RGBA overlay
"""
import ctypes
import ctypes.util
import math
import os
import sys
import pygame

from engine.config import PALETTES, TEXTURES_DIR, remap_rgb
from engine.math3d import clamp, mat4_to_gl_colmajor
from engine.mesh import HAS_NUMPY

if HAS_NUMPY:
    import numpy as _np

# OpenGL 1.1 Constants
GL_COLOR_BUFFER_BIT = 0x00004000
GL_DEPTH_BUFFER_BIT = 0x00000100
GL_TRIANGLES = 0x0004
GL_QUADS = 0x0007
GL_LINES = 0x0001
GL_LINE_LOOP = 0x0002
GL_LINE_STRIP = 0x0003
GL_POLYGON = 0x0009
GL_UNSIGNED_BYTE = 0x1401
GL_UNSIGNED_SHORT = 0x1403
GL_FLOAT = 0x1406
GL_RGB = 0x1907
GL_RGBA = 0x1908
GL_TEXTURE_2D = 0x0DE1
GL_TEXTURE_MIN_FILTER = 0x2801
GL_TEXTURE_MAG_FILTER = 0x2800
GL_TEXTURE_WRAP_S = 0x2802
GL_TEXTURE_WRAP_T = 0x2803
GL_LINEAR = 0x2601
GL_REPEAT = 0x2901
GL_CLAMP = 0x2900
GL_MODELVIEW = 0x1700
GL_PROJECTION = 0x1701
GL_DEPTH_TEST = 0x0B71
GL_LEQUAL = 0x0203
GL_CULL_FACE = 0x0B44
GL_BACK = 0x0405
GL_FRONT = 0x0404
GL_CCW = 0x0901
GL_BLEND = 0x0BE2
GL_SRC_ALPHA = 0x0302
GL_ONE_MINUS_SRC_ALPHA = 0x0303
GL_ONE = 0x0001
GL_ALPHA_TEST = 0x0BC0
GL_GREATER = 0x0204
GL_LIGHTING = 0x0B50
GL_LIGHT0 = 0x4000
GL_LIGHT1 = 0x4001
GL_AMBIENT = 0x1200
GL_DIFFUSE = 0x1201
GL_SPECULAR = 0x1202
GL_POSITION = 0x1203
GL_LIGHT_MODEL_AMBIENT = 0x0B53
GL_COLOR_MATERIAL = 0x0B57
GL_FRONT_AND_BACK = 0x0408
GL_AMBIENT_AND_DIFFUSE = 0x1602
GL_NORMALIZE = 0x0BA1
GL_SMOOTH = 0x1D01
GL_FOG = 0x0B60
GL_FOG_MODE = 0x0B65
GL_FOG_COLOR = 0x0B66
GL_FOG_START = 0x0B63
GL_FOG_END = 0x0B64
GL_LINEAR_FOG = 0x2601
GL_VERTEX_ARRAY = 0x8074
GL_NORMAL_ARRAY = 0x8075
GL_TEXTURE_COORD_ARRAY = 0x8078
GL_UNPACK_ALIGNMENT = 0x0CF5


def _load_gl_library():
    if sys.platform == "win32":
        lib = ctypes.WinDLL("opengl32")
    elif sys.platform == "darwin":
        lib = ctypes.CDLL("/System/Library/Frameworks/OpenGL.framework/OpenGL")
    else:
        name = ctypes.util.find_library("GL") or "libGL.so.1"
        lib = ctypes.CDLL(name)

    c_u = ctypes.c_uint
    c_i = ctypes.c_int
    c_f = ctypes.c_float
    c_d = ctypes.c_double
    c_b = ctypes.c_ubyte
    c_vp = ctypes.c_void_p
    pf = ctypes.POINTER(c_f)
    pu = ctypes.POINTER(c_u)

    sigs = {
        "glViewport": ([c_i, c_i, c_i, c_i], None),
        "glMatrixMode": ([c_u], None),
        "glLoadIdentity": ([], None),
        "glLoadMatrixf": ([pf], None),
        "glOrtho": ([c_d, c_d, c_d, c_d, c_d, c_d], None),
        "glClearColor": ([c_f, c_f, c_f, c_f], None),
        "glClear": ([c_u], None),
        "glEnable": ([c_u], None),
        "glDisable": ([c_u], None),
        "glDepthFunc": ([c_u], None),
        "glDepthMask": ([c_b], None),
        "glBlendFunc": ([c_u, c_u], None),
        "glAlphaFunc": ([c_u, c_f], None),
        "glCullFace": ([c_u], None),
        "glFrontFace": ([c_u], None),
        "glShadeModel": ([c_u], None),
        "glLightfv": ([c_u, c_u, pf], None),
        "glLightModelfv": ([c_u, pf], None),
        "glColorMaterial": ([c_u, c_u], None),
        "glFogi": ([c_u, c_i], None),
        "glFogf": ([c_u, c_f], None),
        "glFogfv": ([c_u, pf], None),
        "glColor3f": ([c_f, c_f, c_f], None),
        "glColor4f": ([c_f, c_f, c_f, c_f], None),
        "glBegin": ([c_u], None),
        "glEnd": ([], None),
        "glVertex2f": ([c_f, c_f], None),
        "glVertex3f": ([c_f, c_f, c_f], None),
        "glNormal3f": ([c_f, c_f, c_f], None),
        "glTexCoord2f": ([c_f, c_f], None),
        "glLineWidth": ([c_f], None),
        "glGenTextures": ([c_i, pu], None),
        "glDeleteTextures": ([c_i, pu], None),
        "glBindTexture": ([c_u, c_u], None),
        "glTexParameteri": ([c_u, c_u, c_i], None),
        "glPixelStorei": ([c_u, c_i], None),
        "glTexImage2D": ([c_u, c_i, c_i, c_i, c_i, c_i, c_u, c_u, c_vp], None),
        "glTexSubImage2D": ([c_u, c_i, c_i, c_i, c_i, c_i, c_u, c_u, c_vp], None),
        "glEnableClientState": ([c_u], None),
        "glDisableClientState": ([c_u], None),
        "glVertexPointer": ([c_i, c_u, c_i, c_vp], None),
        "glNormalPointer": ([c_u, c_i, c_vp], None),
        "glTexCoordPointer": ([c_i, c_u, c_i, c_vp], None),
        "glDrawElements": ([c_u, c_i, c_u, c_vp], None),
    }
    for fn, (args, res) in sigs.items():
        f = getattr(lib, fn)
        f.argtypes = args
        f.restype = res
    return lib


def _surf_to_rgba_bytes(surf):
    if hasattr(pygame.image, "tobytes"):
        return pygame.image.tobytes(surf, "RGBA", False)
    return pygame.image.tostring(surf, "RGBA", False)


def _next_pot(n):
    p = 1
    while p < n:
        p <<= 1
    return p


class OpenGLRenderer:
    """OpenGL 1.1 hardware renderer with full textured LOD0 models and power-of-two HUD overlay."""

    NAME = "GL"

    def __init__(self, width, height, model_lod0, sword_mesh, arena):
        self.width = width
        self.height = height
        self.model = model_lod0
        self.sword = sword_mesh
        self.arena = arena
        self.gl = _load_gl_library()

        pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 16)
        pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)
        self.screen = pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)

        self.tex_ids = {}         # key -> GLuint texture id
        self.base_tex_surfs = {}  # mat_name -> loaded pygame Surface
        self.part_gl_buffers = {} # static UV & index ctypes buffers per submesh
        self.hud_surf = None
        self.hud_tex = 0
        self.hud_tw = 0
        self.hud_th = 0
        self.sky_tex = 0
        self.sky_tw = 0
        self.sky_th = 0

        self._init_gl_state()
        self._prepare_static_mesh_buffers()
        self._load_arena_and_base_textures()
        self._rebuild_screen_textures()

    def resize(self, width, height):
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
        self._init_gl_state()
        # Re-upload textures cleanly (Windows GL context reset safety on resize!)
        self.tex_ids.clear()
        self.hud_tex = 0
        self.sky_tex = 0
        self._load_arena_and_base_textures()
        self._rebuild_screen_textures()

    def _init_gl_state(self):
        gl = self.gl
        gl.glViewport(0, 0, self.width, self.height)
        gl.glClearColor(0.05, 0.03, 0.10, 1.0)
        gl.glEnable(GL_DEPTH_TEST)
        gl.glDepthFunc(GL_LEQUAL)
        gl.glShadeModel(GL_SMOOTH)
        gl.glEnable(GL_NORMALIZE)
        gl.glEnable(GL_COLOR_MATERIAL)
        gl.glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        gl.glPixelStorei(GL_UNPACK_ALIGNMENT, 1)

        # Moonlight + Blood Moon Crimson Rim Lighting
        amb_global = (ctypes.c_float * 4)(0.38, 0.34, 0.44, 1.0)
        gl.glLightModelfv(GL_LIGHT_MODEL_AMBIENT, amb_global)

        gl.glEnable(GL_LIGHT0)
        gl.glLightfv(GL_LIGHT0, GL_AMBIENT, (ctypes.c_float * 4)(0.16, 0.14, 0.20, 1.0))
        gl.glLightfv(GL_LIGHT0, GL_DIFFUSE, (ctypes.c_float * 4)(0.95, 0.90, 0.94, 1.0))

        gl.glEnable(GL_LIGHT1)
        gl.glLightfv(GL_LIGHT1, GL_AMBIENT, (ctypes.c_float * 4)(0.05, 0.01, 0.03, 1.0))
        gl.glLightfv(GL_LIGHT1, GL_DIFFUSE, (ctypes.c_float * 4)(0.72, 0.14, 0.24, 1.0))

        # Atmospheric gothic distance fog
        gl.glFogi(GL_FOG_MODE, GL_LINEAR_FOG)
        gl.glFogf(GL_FOG_START, 14.0)
        gl.glFogf(GL_FOG_END, 42.0)
        gl.glFogfv(GL_FOG_COLOR, (ctypes.c_float * 4)(0.07, 0.04, 0.11, 1.0))

    def _prepare_static_mesh_buffers(self):
        for part in self.model.parts:
            uv_flat = [c for uv in part.uv for c in uv]
            idx_flat = [i for tri in part.tris for i in tri]
            uv_buf = (ctypes.c_float * len(uv_flat))(*uv_flat)
            idx_buf = (ctypes.c_ushort * len(idx_flat))(*idx_flat)
            self.part_gl_buffers[part.name] = (uv_buf, idx_buf, len(idx_flat))

    def _upload_surface_texture(self, surf, repeat=True):
        gl = self.gl
        tex_id = ctypes.c_uint(0)
        gl.glGenTextures(1, ctypes.byref(tex_id))
        tid = tex_id.value
        gl.glBindTexture(GL_TEXTURE_2D, tid)
        wrap = GL_REPEAT if repeat else GL_CLAMP
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, wrap)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, wrap)
        w, h = surf.get_size()
        raw = _surf_to_rgba_bytes(surf)
        gl.glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, raw)
        return tid

    @staticmethod
    def _load_rgba_surface(path):
        raw = pygame.image.load(path)
        surf = pygame.Surface(raw.get_size(), pygame.SRCALPHA, 32)
        surf.blit(raw, (0, 0))
        return surf

    def _load_arena_and_base_textures(self):
        for key, fname in (("arena_floor", "arena_floor.png"), ("arena_gothic", "arena_gothic.png")):
            p = os.path.join(TEXTURES_DIR, fname)
            surf = self._load_rgba_surface(p)
            self.tex_ids[key] = self._upload_surface_texture(surf, repeat=True)

        for part in self.model.parts:
            p = os.path.join(TEXTURES_DIR, part.texture)
            surf = self._load_rgba_surface(p)
            self.base_tex_surfs[part.name] = surf
            self.tex_ids[(0, part.name)] = self._upload_surface_texture(surf, repeat=True)

    def _get_character_texture(self, palette_idx, part_name):
        key = (palette_idx, part_name)
        tid = self.tex_ids.get(key)
        if tid is not None:
            return tid
        pal = PALETTES[palette_idx]
        rule = pal["mat_shift"].get(part_name)
        if not rule:
            tid = self.tex_ids[(0, part_name)]
            self.tex_ids[key] = tid
            return tid
        # Build palette-shifted surface once & upload to GL texture cache!
        base = self.base_tex_surfs[part_name]
        w, h = base.get_size()
        shifted = base.copy()
        shifted.lock()
        for y in range(h):
            for x in range(w):
                r, g, b, a = shifted.get_at((x, y))
                nr, ng, nb = remap_rgb(r, g, b, rule)
                shifted.set_at((x, y), (nr, ng, nb, a))
        shifted.unlock()
        tid = self._upload_surface_texture(shifted, repeat=True)
        self.tex_ids[key] = tid
        return tid

    def _rebuild_screen_textures(self):
        gl = self.gl
        W, H = self.width, self.height

        # 1. Blood Moon Gothic Sky backdrop baked into a crisp 512x256 POT texture!
        sw, sh = 512, 256
        sky = pygame.Surface((sw, sh), pygame.SRCALPHA)
        for y in range(sh):
            t = y / float(sh - 1)
            if t < 0.54:
                u = t / 0.54
                r = int(10 + 40 * (u ** 1.7))
                g = int(8 + 12 * u)
                b = int(26 + 28 * u)
            elif t < 0.74:
                u = (t - 0.54) / 0.20
                r = int(50 + 40 * (1.0 - abs(u - 0.4)))
                g = int(20 - 6 * u)
                b = int(54 - 24 * u)
            else:
                r, g, b = 16, 9, 22
            pygame.draw.line(sky, (clamp(r, 0, 255), clamp(g, 0, 255), clamp(b, 0, 255), 255), (0, y), (sw, y))

        mx, my, mr = int(sw * 0.54), int(sh * 0.27), int(sh * 0.21)
        for mult, alpha, col in ((2.1, 24, (165, 20, 42)), (1.55, 42, (215, 32, 56)), (1.22, 74, (248, 54, 74))):
            pygame.draw.circle(sky, (*col, alpha), (mx, my), int(mr * mult))
        pygame.draw.circle(sky, (246, 88, 100, 255), (mx, my), mr)
        pygame.draw.circle(sky, (218, 52, 70, 255), (mx - int(mr * 0.2), my - int(mr * 0.12)), int(mr * 0.40))
        pygame.draw.circle(sky, (255, 152, 152, 255), (mx + int(mr * 0.16), my + int(mr * 0.10)), int(mr * 0.60), 2)

        # Distant cathedral spire silhouettes
        sil = (14, 9, 22, 255)
        hor = int(sh * 0.65)
        for tx_n, th_n, tw_n in ((0.08, 0.28, 0.05), (0.17, 0.36, 0.06), (0.82, 0.34, 0.06), (0.92, 0.26, 0.05)):
            tx, th, tw = int(sw * tx_n), int(sh * th_n), int(sw * tw_n)
            pygame.draw.rect(sky, sil, (tx - tw // 2, hor - th, tw, sh - (hor - th)))
            pygame.draw.polygon(sky, sil, [(tx - tw // 2 - 2, hor - th), (tx, hor - th - int(th * 0.4)), (tx + tw // 2 + 2, hor - th)])
            pygame.draw.rect(sky, (145, 24, 42, 255), (tx - 2, hor - int(th * 0.72), 4, int(th * 0.28)))

        self.sky_tex = self._upload_surface_texture(sky, repeat=False)
        self.sky_tw, self.sky_th = sw, sh

        # 2. Power-of-two RGBA HUD overlay texture
        self.hud_surf = pygame.Surface((W, H), pygame.SRCALPHA)
        self.hud_tw = _next_pot(W)
        self.hud_th = _next_pot(H)
        tid = ctypes.c_uint(0)
        gl.glGenTextures(1, ctypes.byref(tid))
        self.hud_tex = tid.value
        gl.glBindTexture(GL_TEXTURE_2D, self.hud_tex)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP)
        blank = bytes(self.hud_tw * self.hud_th * 4)
        gl.glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, self.hud_tw, self.hud_th, 0, GL_RGBA, GL_UNSIGNED_BYTE, blank)

    def _begin_ortho(self):
        gl = self.gl
        gl.glMatrixMode(GL_PROJECTION)
        gl.glLoadIdentity()
        gl.glOrtho(0.0, float(self.width), float(self.height), 0.0, -1.0, 1.0)
        gl.glMatrixMode(GL_MODELVIEW)
        gl.glLoadIdentity()

    def _draw_sky_backdrop(self, super_flash):
        gl = self.gl
        self._begin_ortho()
        gl.glDisable(GL_DEPTH_TEST)
        gl.glDepthMask(0)
        gl.glDisable(GL_LIGHTING)
        gl.glDisable(GL_FOG)
        gl.glDisable(GL_CULL_FACE)
        gl.glEnable(GL_TEXTURE_2D)
        gl.glBindTexture(GL_TEXTURE_2D, self.sky_tex)
        if super_flash:
            gl.glColor4f(0.42, 0.14, 0.22, 1.0)
        else:
            gl.glColor4f(1.0, 1.0, 1.0, 1.0)
        W, H = float(self.width), float(self.height)
        gl.glBegin(GL_QUADS)
        gl.glTexCoord2f(0.0, 0.0); gl.glVertex2f(0.0, 0.0)
        gl.glTexCoord2f(1.0, 0.0); gl.glVertex2f(W, 0.0)
        gl.glTexCoord2f(1.0, 1.0); gl.glVertex2f(W, H)
        gl.glTexCoord2f(0.0, 1.0); gl.glVertex2f(0.0, H)
        gl.glEnd()
        gl.glDepthMask(1)
        gl.glEnable(GL_DEPTH_TEST)

    def render_frame(self, combat, camera, hud, ui_state, dt, fps):
        gl = self.gl
        gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        # 1. Blood Moon Gothic Sky Backdrop
        self._draw_sky_backdrop(combat.super_flash_timer > 0.0)

        # 2. Setup 3D Perspective & LookAt Camera
        gl.glMatrixMode(GL_PROJECTION)
        proj_col = (ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.proj_mat))
        gl.glLoadMatrixf(proj_col)
        gl.glMatrixMode(GL_MODELVIEW)
        view_col = (ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.view_mat))
        gl.glLoadMatrixf(view_col)

        # Directional lights in world space
        gl.glLightfv(GL_LIGHT0, GL_POSITION, (ctypes.c_float * 4)(4.0, 9.0, 6.0, 0.0))
        gl.glLightfv(GL_LIGHT1, GL_POSITION, (ctypes.c_float * 4)(-3.0, 4.0, -8.0, 0.0))

        # 3. Draw 3D Cathedral of the Blood Moon Arena
        self._draw_arena_3d(combat.time_now)

        # 4. Ground Contact Shadows
        fighters = [combat.p1] if combat.phase == "TITLE" else [combat.p1, combat.p2]
        for f in fighters:
            if not f.ring_out:
                self._draw_ground_shadow_3d(f.x, f.z, max(0.35, 0.72 - f.y * 0.14))

        # 5. Draw Textured Rigged 3D Vespera Fighters + 3D Runed Greatswords!
        gl.glEnable(GL_LIGHTING)
        gl.glEnable(GL_FOG)
        for f in fighters:
            self._draw_fighter_3d(f, combat.phase == "TITLE", combat.time_now, dt)

        # 6. Draw Additive 3D Slash Ribbons, Blood Moon Waves, Shockwave Rings, Sparks & Embers
        self._draw_vfx_3d(combat, fighters)

        # 7. Render & Composite Crisp 2D Gothic HUD Overlay
        self.hud_surf.fill((0, 0, 0, 0))
        mode_tag = f"{self.height}p | GL"
        if ui_state["screen"] == "TITLE":
            hud.draw_title_menu(
                self.hud_surf, ui_state["menu_sel"], ui_state["p1_pal"], ui_state["p2_pal"],
                combat.time_now, mode_tag
            )
        else:
            hud.draw_battle_hud(self.hud_surf, combat, mode_tag, fps)
            if ui_state.get("paused"):
                hud.draw_pause_overlay(self.hud_surf, ui_state["pause_sel"])

        self._composite_hud_overlay()
        pygame.display.flip()

    def _draw_arena_3d(self, time_now):
        gl = self.gl
        gl.glEnable(GL_FOG)
        gl.glDisable(GL_LIGHTING)
        gl.glDisable(GL_CULL_FACE)
        gl.glEnable(GL_TEXTURE_2D)

        # Textured circular ritual stone floor (arena_floor.png!)
        gl.glBindTexture(GL_TEXTURE_2D, self.tex_ids["arena_floor"])
        gl.glColor4f(1.0, 1.0, 1.0, 1.0)
        gl.glBegin(GL_TRIANGLES)
        for v0, v1, v2, uv0, uv1, uv2, _ in self.arena.floor_tris:
            gl.glTexCoord2f(uv0[0], uv0[1]); gl.glVertex3f(v0[0], v0[1], v0[2])
            gl.glTexCoord2f(uv1[0], uv1[1]); gl.glVertex3f(v1[0], v1[1], v1[2])
            gl.glTexCoord2f(uv2[0], uv2[1]); gl.glVertex3f(v2[0], v2[1], v2[2])
        gl.glEnd()

        # Textured cathedral pillars, outer cliff rim, glowing stained glass & spires
        gl.glBindTexture(GL_TEXTURE_2D, self.tex_ids["arena_gothic"])
        gl.glBegin(GL_TRIANGLES)
        gl.glColor4f(0.85, 0.80, 0.92, 1.0)
        for tri_group in (self.arena.rim_tris, self.arena.pillar_tris):
            for v0, v1, v2, uv0, uv1, uv2, _ in tri_group:
                gl.glTexCoord2f(uv0[0], uv0[1]); gl.glVertex3f(v0[0], v0[1], v0[2])
                gl.glTexCoord2f(uv1[0], uv1[1]); gl.glVertex3f(v1[0], v1[1], v1[2])
                gl.glTexCoord2f(uv2[0], uv2[1]); gl.glVertex3f(v2[0], v2[1], v2[2])
        pulse = 0.90 + 0.14 * math.sin(time_now * 2.5)
        gl.glColor4f(pulse, pulse * 0.72, pulse * 0.78, 1.0)
        for v0, v1, v2, uv0, uv1, uv2, _ in self.arena.glass_tris:
            gl.glTexCoord2f(uv0[0], uv0[1]); gl.glVertex3f(v0[0], v0[1], v0[2])
            gl.glTexCoord2f(uv1[0], uv1[1]); gl.glVertex3f(v1[0], v1[1], v1[2])
            gl.glTexCoord2f(uv2[0], uv2[1]); gl.glVertex3f(v2[0], v2[1], v2[2])
        gl.glColor4f(0.55, 0.48, 0.68, 1.0)
        for v0, v1, v2, uv0, uv1, uv2, _ in self.arena.spire_tris:
            gl.glTexCoord2f(uv0[0], uv0[1]); gl.glVertex3f(v0[0], v0[1], v0[2])
            gl.glTexCoord2f(uv1[0], uv1[1]); gl.glVertex3f(v1[0], v1[1], v1[2])
            gl.glTexCoord2f(uv2[0], uv2[1]); gl.glVertex3f(v2[0], v2[1], v2[2])
        gl.glEnd()

    def _draw_ground_shadow_3d(self, cx, cz, rad):
        gl = self.gl
        gl.glDisable(GL_TEXTURE_2D)
        gl.glDisable(GL_LIGHTING)
        gl.glEnable(GL_BLEND)
        gl.glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        gl.glColor4f(0.03, 0.01, 0.06, 0.62)
        gl.glBegin(GL_POLYGON)
        for k in range(14):
            a = k * math.pi * 2.0 / 14.0
            gl.glVertex3f(cx + math.cos(a) * rad, 0.02, cz + math.sin(a) * rad)
        gl.glEnd()
        gl.glDisable(GL_BLEND)

    def _draw_fighter_3d(self, f, title_mode, time_now, dt):
        gl = self.gl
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

        skin_mats_np = _np.array(skin_mats, dtype=_np.float32).reshape(-1, 4, 4) if HAS_NUMPY else None

        gl.glEnable(GL_TEXTURE_2D)
        gl.glEnable(GL_LIGHTING)
        gl.glEnableClientState(GL_VERTEX_ARRAY)
        gl.glEnableClientState(GL_NORMAL_ARRAY)
        gl.glEnableClientState(GL_TEXTURE_COORD_ARRAY)

        flash = f.flash_white
        tint_r = min(1.8, 1.0 + flash * 0.8 + (0.16 if f.rage >= 99.0 else 0.0))
        tint_g = min(1.8, 1.0 + flash * 0.8)
        tint_b = min(1.8, 1.0 + flash * 0.8)
        gl.glColor4f(tint_r, tint_g, tint_b, 1.0)

        for part in self.model.parts:
            if HAS_NUMPY:
                wv, wn = self.model.skin_submesh_np(part, skin_mats_np)
                v_ptr = wv.ctypes.data
                n_ptr = wn.ctypes.data
            else:
                wv_py, wn_py = self.model.skin_submesh_py(part, skin_mats)
                vf = [c for p in wv_py for c in p]
                nf = [c for p in wn_py for c in p]
                v_arr = (ctypes.c_float * len(vf))(*vf)
                n_arr = (ctypes.c_float * len(nf))(*nf)
                v_ptr = ctypes.cast(v_arr, ctypes.c_void_p)
                n_ptr = ctypes.cast(n_arr, ctypes.c_void_p)

            uv_buf, idx_buf, n_idx = self.part_gl_buffers[part.name]
            tid = self._get_character_texture(f.palette_idx, part.name)
            gl.glBindTexture(GL_TEXTURE_2D, tid)

            if part.name == "M_lace":
                gl.glEnable(GL_ALPHA_TEST)
                gl.glAlphaFunc(GL_GREATER, 0.35)
            else:
                gl.glDisable(GL_ALPHA_TEST)

            if part.double_sided:
                gl.glDisable(GL_CULL_FACE)
            else:
                gl.glEnable(GL_CULL_FACE)
                gl.glCullFace(GL_BACK)

            gl.glVertexPointer(3, GL_FLOAT, 0, v_ptr)
            gl.glNormalPointer(GL_FLOAT, 0, n_ptr)
            gl.glTexCoordPointer(2, GL_FLOAT, 0, ctypes.cast(uv_buf, ctypes.c_void_p))
            gl.glDrawElements(GL_TRIANGLES, n_idx, GL_UNSIGNED_SHORT, ctypes.cast(idx_buf, ctypes.c_void_p))

        gl.glDisable(GL_ALPHA_TEST)
        gl.glDisableClientState(GL_VERTEX_ARRAY)
        gl.glDisableClientState(GL_NORMAL_ARRAY)
        gl.glDisableClientState(GL_TEXTURE_COORD_ARRAY)

        # Draw 3D Gothic Greatsword ('Eclipse Cleaver') attached to R_Hand!
        r_hand_idx = self.model.bone_index["R_Hand"]
        sw_verts, w_base, w_tip = self.sword.transform(world_mats[r_hand_idx])
        f.record_sword_trail(w_base, w_tip)
        sw_cols = self.sword.get_colors(f.palette, overdrive=(f.rage >= 99.0))

        gl.glDisable(GL_TEXTURE_2D)
        gl.glDisable(GL_CULL_FACE)
        gl.glBegin(GL_TRIANGLES)
        for ti, (ia, ib, ic) in enumerate(self.sword.tris):
            va, vb, vc = sw_verts[ia], sw_verts[ib], sw_verts[ic]
            e1x, e1y, e1z = vb[0] - va[0], vb[1] - va[1], vb[2] - va[2]
            e2x, e2y, e2z = vc[0] - va[0], vc[1] - va[1], vc[2] - va[2]
            nx = e1y * e2z - e1z * e2y
            ny = e1z * e2x - e1x * e2z
            nz = e1x * e2y - e1y * e2x
            cr, cg, cb = sw_cols[ti]
            gl.glColor3f(cr / 255.0, cg / 255.0, cb / 255.0)
            gl.glNormal3f(nx, ny, nz)
            gl.glVertex3f(va[0], va[1], va[2])
            gl.glVertex3f(vb[0], vb[1], vb[2])
            gl.glVertex3f(vc[0], vc[1], vc[2])
        gl.glEnd()

    def _draw_vfx_3d(self, combat, fighters):
        gl = self.gl
        gl.glDisable(GL_TEXTURE_2D)
        gl.glDisable(GL_LIGHTING)
        gl.glDisable(GL_CULL_FACE)
        gl.glEnable(GL_BLEND)
        gl.glBlendFunc(GL_SRC_ALPHA, GL_ONE)
        gl.glDepthMask(0)

        # 1. Additive Glowing Slash Ribbons
        for f in fighters:
            tr = f.sword_trail
            if len(tr) >= 2:
                ci = f.palette["trail_inner"]
                co = f.palette["trail_outer"]
                gl.glBegin(GL_QUADS)
                for i in range(len(tr) - 1):
                    b0, t0, l0, ml = tr[i]
                    b1, t1, l1, _ = tr[i + 1]
                    a0 = clamp(l0 / ml, 0.0, 1.0) * 0.85
                    a1 = clamp(l1 / ml, 0.0, 1.0) * 0.85
                    gl.glColor4f(co[0] / 255.0, co[1] / 255.0, co[2] / 255.0, a0 * 0.55)
                    gl.glVertex3f(b0[0], b0[1], b0[2])
                    gl.glColor4f(ci[0] / 255.0, ci[1] / 255.0, ci[2] / 255.0, a0)
                    gl.glVertex3f(t0[0], t0[1], t0[2])
                    gl.glColor4f(ci[0] / 255.0, ci[1] / 255.0, ci[2] / 255.0, a1)
                    gl.glVertex3f(t1[0], t1[1], t1[2])
                    gl.glColor4f(co[0] / 255.0, co[1] / 255.0, co[2] / 255.0, a1 * 0.55)
                    gl.glVertex3f(b1[0], b1[1], b1[2])
                gl.glEnd()

        # 2. Blood Moon Crescent Energy Waves
        for p in combat.projectiles:
            fx_d, fz_d = math.sin(p.yaw), math.cos(p.yaw)
            rx_d, rz_d = -fz_d, fx_d
            co, ci = p.color_outer, p.color_inner
            gl.glBegin(GL_QUADS)
            for k in range(6):
                u0 = (k / 6.0) * 2.0 - 1.0
                u1 = ((k + 1) / 6.0) * 2.0 - 1.0
                b0 = (1.0 - u0 * u0) * 0.72
                b1 = (1.0 - u1 * u1) * 0.72
                p0_out = (p.x + fx_d * b0 + rx_d * u0 * 0.42, p.y + u0 * 0.78, p.z + fz_d * b0 + rz_d * u0 * 0.42)
                p1_out = (p.x + fx_d * b1 + rx_d * u1 * 0.42, p.y + u1 * 0.78, p.z + fz_d * b1 + rz_d * u1 * 0.42)
                p1_in = (p.x + fx_d * (b1 - 0.34) + rx_d * u1 * 0.34, p.y + u1 * 0.78, p.z + fz_d * (b1 - 0.34) + rz_d * u1 * 0.34)
                p0_in = (p.x + fx_d * (b0 - 0.34) + rx_d * u0 * 0.34, p.y + u0 * 0.78, p.z + fz_d * (b0 - 0.34) + rz_d * u0 * 0.34)
                gl.glColor4f(ci[0] / 255.0, ci[1] / 255.0, ci[2] / 255.0, 0.92)
                gl.glVertex3f(*p0_out)
                gl.glVertex3f(*p1_out)
                gl.glColor4f(co[0] / 255.0, co[1] / 255.0, co[2] / 255.0, 0.45)
                gl.glVertex3f(*p1_in)
                gl.glVertex3f(*p0_in)
            gl.glEnd()

        # 3. Expanding Shockwave Rings
        gl.glLineWidth(2.5)
        for r in combat.rings:
            t = 1.0 - (r.life / r.max_life)
            rad = 0.25 + r.max_rad * t
            a = (1.0 - t) * 0.92
            gl.glColor4f(r.color[0] / 255.0, r.color[1] / 255.0, r.color[2] / 255.0, a)
            gl.glBegin(GL_LINE_LOOP)
            for k in range(20):
                ang = k * math.pi * 2.0 / 20.0
                if r.horizontal:
                    gl.glVertex3f(r.x + math.cos(ang) * rad, r.y, r.z + math.sin(ang) * rad)
                else:
                    gl.glVertex3f(r.x + math.cos(ang) * rad, r.y + math.sin(ang) * rad, r.z)
            gl.glEnd()

        # 4. Impact Sparks & Atmospheric Floating Embers
        gl.glLineWidth(2.0)
        gl.glBegin(GL_LINES)
        for s in combat.sparks:
            a = clamp(s.life / s.max_life, 0.0, 1.0)
            gl.glColor4f(s.color[0] / 255.0, s.color[1] / 255.0, s.color[2] / 255.0, a)
            gl.glVertex3f(s.x, s.y, s.z)
            gl.glVertex3f(s.x - s.vx * 0.04, s.y - s.vy * 0.04, s.z - s.vz * 0.04)
        for e in self.arena.embers:
            gl.glColor4f(1.0, 0.30, 0.35, 0.72)
            gl.glVertex3f(e[0], e[1], e[2])
            gl.glVertex3f(e[0], e[1] + e[5] * 2.2, e[2])
        gl.glEnd()

        gl.glDepthMask(1)
        gl.glDisable(GL_BLEND)

    def _composite_hud_overlay(self):
        gl = self.gl
        self._begin_ortho()
        gl.glDisable(GL_DEPTH_TEST)
        gl.glDepthMask(0)
        gl.glDisable(GL_LIGHTING)
        gl.glDisable(GL_FOG)
        gl.glDisable(GL_CULL_FACE)
        gl.glEnable(GL_TEXTURE_2D)
        gl.glEnable(GL_BLEND)
        gl.glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        gl.glBindTexture(GL_TEXTURE_2D, self.hud_tex)
        raw = _surf_to_rgba_bytes(self.hud_surf)
        gl.glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, self.width, self.height, GL_RGBA, GL_UNSIGNED_BYTE, raw)

        u_max = self.width / float(self.hud_tw)
        v_max = self.height / float(self.hud_th)
        W, H = float(self.width), float(self.height)
        gl.glColor4f(1.0, 1.0, 1.0, 1.0)
        gl.glBegin(GL_QUADS)
        gl.glTexCoord2f(0.0, 0.0);     gl.glVertex2f(0.0, 0.0)
        gl.glTexCoord2f(u_max, 0.0);   gl.glVertex2f(W, 0.0)
        gl.glTexCoord2f(u_max, v_max); gl.glVertex2f(W, H)
        gl.glTexCoord2f(0.0, v_max);   gl.glVertex2f(0.0, H)
        gl.glEnd()

        gl.glDisable(GL_BLEND)
        gl.glDepthMask(1)
        gl.glEnable(GL_DEPTH_TEST)
