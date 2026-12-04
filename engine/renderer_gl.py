"""Hardware-Accelerated OpenGL 1.1 Fixed-Function 3D Renderer via ctypes (ZERO PyOpenGL needed!).

Optimized specifically for low-end 2008-2010 hardware such as Mobile Intel 4 Series Express Chipset:
  - Uses strictly OpenGL 1.1 core API directly from opengl32.dll (Windows) / libGL.so.1 (Linux)
  - Strict Power-of-Two textures with complete trilinear mipmap chains (zero NPOT stalls, zero distance shimmer!)
  - Pre-compiled OpenGL 1.1 display lists for static floor, gothic masonry & smoothed patinated bronze cathedral bell
  - 4-light Heavy Rain / Uncharted 2 hardware lighting rig (cool silver-blue moonlight key + 2 flickering positional
    brazier point lights with distance attenuation + nocturnal twilight rim bounce)
  - Renders full 35-bone LOD0 sculpted Mireille with all 9 PBR-baked textures, 4 liveries (NumPy-accelerated remap),
    and manifold Carillon baroque greatsword
  - Textured fx_atlas.png volumetric billowing flames, amber bloom halos, sanctuary votive candles, 3D moonlight &
    stained-glass god-rays, Heavy Rain slanted drizzle & wet-stone splash ripples, low mist, bokeh embers & rose petals
  - Subtle atmospheric film vignette & animated widescreen letterbox framing composited beneath crisp 2D Gothic HUD
"""
import ctypes
import ctypes.util
import math
import os
import sys
import pygame

from engine.arena import compute_tri_normal
from engine.normalmap import bake_relief
from engine.config import PALETTES, TEXTURES_DIR, remap_rgb
from engine.math3d import clamp, mat4_to_gl_colmajor
from engine.mesh import load_character_asset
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
GL_RGBA = 0x1908
GL_TEXTURE_2D = 0x0DE1
GL_TEXTURE_MIN_FILTER = 0x2801
GL_TEXTURE_MAG_FILTER = 0x2800
GL_TEXTURE_WRAP_S = 0x2802
GL_TEXTURE_WRAP_T = 0x2803
GL_LINEAR = 0x2601
GL_LINEAR_MIPMAP_LINEAR = 0x2703
GL_REPEAT = 0x2901
GL_CLAMP = 0x2900
GL_MODELVIEW = 0x1700
GL_PROJECTION = 0x1701
GL_DEPTH_TEST = 0x0B71
GL_LEQUAL = 0x0203
GL_CULL_FACE = 0x0B44
GL_BACK = 0x0405
GL_BLEND = 0x0BE2
GL_SRC_ALPHA = 0x0302
GL_ONE_MINUS_SRC_ALPHA = 0x0303
GL_ONE = 0x0001
GL_ALPHA_TEST = 0x0BC0
GL_GREATER = 0x0204
GL_LIGHTING = 0x0B50
GL_LIGHT0 = 0x4000
GL_LIGHT1 = 0x4001
GL_LIGHT2 = 0x4002
GL_LIGHT3 = 0x4003
GL_AMBIENT = 0x1200
GL_DIFFUSE = 0x1201
GL_SPECULAR = 0x1202
GL_POSITION = 0x1203
GL_CONSTANT_ATTENUATION = 0x1207
GL_LINEAR_ATTENUATION = 0x1208
GL_QUADRATIC_ATTENUATION = 0x1209
GL_LIGHT_MODEL_AMBIENT = 0x0B53
GL_COLOR_MATERIAL = 0x0B57
GL_FRONT_AND_BACK = 0x0408
GL_EMISSION = 0x1600
GL_AMBIENT_AND_DIFFUSE = 0x1602
GL_SHININESS = 0x1601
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
GL_COMPILE = 0x1300
GL_COLOR_ARRAY = 0x8076
GL_FRONT = 0x0404


def _load_gl_library():
    if sys.platform == "win32":
        lib = ctypes.WinDLL("opengl32")
    elif sys.platform == "darwin":
        lib = ctypes.CDLL("/System/Library/Frameworks/OpenGL.framework/OpenGL")
    else:
        name = ctypes.util.find_library("GL") or "libGL.so.1"
        lib = ctypes.CDLL(name)

    c_u, c_i, c_f, c_d, c_b, c_vp = ctypes.c_uint, ctypes.c_int, ctypes.c_float, ctypes.c_double, ctypes.c_ubyte, ctypes.c_void_p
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
        "glShadeModel": ([c_u], None),
        "glLightf": ([c_u, c_u, c_f], None),
        "glLightfv": ([c_u, c_u, pf], None),
        "glLightModelfv": ([c_u, pf], None),
        "glColorMaterial": ([c_u, c_u], None),
        "glMaterialfv": ([c_u, c_u, pf], None),
        "glMaterialf": ([c_u, c_u, c_f], None),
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
        "glColorPointer": ([c_i, c_u, c_i, c_vp], None),
        "glDrawElements": ([c_u, c_i, c_u, c_vp], None),
        "glGenLists": ([c_i], c_u),
        "glNewList": ([c_u, c_u], None),
        "glEndList": ([], None),
        "glCallList": ([c_u], None),
        "glDeleteLists": ([c_u, c_i], None),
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
    """OpenGL 1.1 hardware renderer with Heavy Rain / Uncharted 2 4-light rig, volumetric FX & display-list caching."""

    NAME = "GL"

    def __init__(self, width, height, model_lod0, sword_mesh, arena, char_assets=None):
        self.width = width
        self.height = height
        self.model = model_lod0
        self.sword = sword_mesh
        self.arena = arena
        self.gl = _load_gl_library()

        pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 16)
        pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)
        self.screen = pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)

        self.tex_ids = {}
        self.base_tex_surfs = {}
        self.part_gl_buffers = {}
        self.char_assets = {}
        if char_assets:
            for cid, (m0, _m1, wep) in char_assets.items():
                self.char_assets[cid] = (m0, wep)
        self.char_assets.setdefault("mireille", (model_lod0, sword_mesh))
        self._arena_lists = {}
        self.hud_surf = None
        self.hud_tex = 0
        self.hud_tw = 0
        self.hud_th = 0
        self.sky_tex = 0

        self._init_gl_state()
        self._prepare_static_mesh_buffers()
        self._load_arena_and_base_textures()
        self._rebuild_screen_textures()

    def resize(self, width, height):
        for display_list in self._arena_lists.values():
            self.gl.glDeleteLists(display_list, 1)
        self._arena_lists.clear()
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
        self._init_gl_state()
        self.tex_ids.clear()
        self.hud_tex = 0
        self.sky_tex = 0
        self._load_arena_and_base_textures()
        self._rebuild_screen_textures()

    def _init_gl_state(self):
        gl = self.gl
        gl.glViewport(0, 0, self.width, self.height)
        gl.glClearColor(0.045, 0.035, 0.085, 1.0)
        gl.glEnable(GL_DEPTH_TEST)
        gl.glDepthFunc(GL_LEQUAL)
        gl.glShadeModel(GL_SMOOTH)
        gl.glEnable(GL_NORMALIZE)
        gl.glEnable(GL_COLOR_MATERIAL)
        gl.glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        gl.glPixelStorei(GL_UNPACK_ALIGNMENT, 1)

        # Heavy Rain / Uncharted 2 4-Light Nocturnal Cinematic Rig (100% OpenGL 1.1 fixed-function!)
        gl.glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (ctypes.c_float * 4)(0.22, 0.22, 0.31, 1.0))

        # GL_LIGHT0: Cool silver-blue nocturnal moonlight directional key
        gl.glEnable(GL_LIGHT0)
        gl.glLightfv(GL_LIGHT0, GL_AMBIENT, (ctypes.c_float * 4)(0.07, 0.08, 0.12, 1.0))
        gl.glLightfv(GL_LIGHT0, GL_DIFFUSE, (ctypes.c_float * 4)(0.74, 0.77, 0.88, 1.0))
        gl.glLightfv(GL_LIGHT0, GL_SPECULAR, (ctypes.c_float * 4)(0.72, 0.76, 0.88, 1.0))

        # GL_LIGHT1: Warm flickering rear-left brazier positional point light
        gl.glEnable(GL_LIGHT1)
        gl.glLightfv(GL_LIGHT1, GL_AMBIENT, (ctypes.c_float * 4)(0.03, 0.015, 0.01, 1.0))
        gl.glLightfv(GL_LIGHT1, GL_DIFFUSE, (ctypes.c_float * 4)(1.22, 0.48, 0.18, 1.0))
        gl.glLightfv(GL_LIGHT1, GL_SPECULAR, (ctypes.c_float * 4)(0.92, 0.40, 0.16, 1.0))
        gl.glLightf(GL_LIGHT1, GL_CONSTANT_ATTENUATION, 0.85)
        gl.glLightf(GL_LIGHT1, GL_LINEAR_ATTENUATION, 0.09)
        gl.glLightf(GL_LIGHT1, GL_QUADRATIC_ATTENUATION, 0.022)

        # GL_LIGHT2: Warm flickering rear-right brazier positional point light
        gl.glEnable(GL_LIGHT2)
        gl.glLightfv(GL_LIGHT2, GL_AMBIENT, (ctypes.c_float * 4)(0.03, 0.015, 0.01, 1.0))
        gl.glLightfv(GL_LIGHT2, GL_DIFFUSE, (ctypes.c_float * 4)(1.22, 0.48, 0.18, 1.0))
        gl.glLightfv(GL_LIGHT2, GL_SPECULAR, (ctypes.c_float * 4)(0.92, 0.40, 0.16, 1.0))
        gl.glLightf(GL_LIGHT2, GL_CONSTANT_ATTENUATION, 0.85)
        gl.glLightf(GL_LIGHT2, GL_LINEAR_ATTENUATION, 0.09)
        gl.glLightf(GL_LIGHT2, GL_QUADRATIC_ATTENUATION, 0.022)

        # GL_LIGHT3: Soft front-upper twilight rim/fill so dark obsidian leather & hair stay legible at 480p!
        gl.glEnable(GL_LIGHT3)
        gl.glLightfv(GL_LIGHT3, GL_AMBIENT, (ctypes.c_float * 4)(0.03, 0.03, 0.05, 1.0))
        gl.glLightfv(GL_LIGHT3, GL_DIFFUSE, (ctypes.c_float * 4)(0.30, 0.30, 0.42, 1.0))
        gl.glLightfv(GL_LIGHT3, GL_SPECULAR, (ctypes.c_float * 4)(0.22, 0.24, 0.34, 1.0))

        # Atmospheric nocturnal indigo distance fog
        gl.glFogi(GL_FOG_MODE, GL_LINEAR_FOG)
        gl.glFogf(GL_FOG_START, 14.0)
        gl.glFogf(GL_FOG_END, 40.0)
        gl.glFogfv(GL_FOG_COLOR, (ctypes.c_float * 4)(0.055, 0.048, 0.105, 1.0))

    def _prepare_model_buffers(self, char_id, model):
        for part in model.parts:
            key = (char_id, part.name)
            if key in self.part_gl_buffers:
                continue
            uv_flat = [c for uv in part.uv for c in uv]
            idx_flat = [i for tri in part.tris for i in tri]
            uv_buf = (ctypes.c_float * len(uv_flat))(*uv_flat)
            idx_buf = (ctypes.c_ushort * len(idx_flat))(*idx_flat)
            self.part_gl_buffers[key] = (uv_buf, idx_buf, len(idx_flat))
            if char_id == "mireille":
                self.part_gl_buffers[part.name] = self.part_gl_buffers[key]

    def _prepare_static_mesh_buffers(self):
        self._prepare_model_buffers("mireille", self.model)

    def _get_char_asset(self, char_id):
        pair = self.char_assets.get(char_id)
        if pair is None:
            m0, _m1, wep = load_character_asset(char_id)
            pair = (m0, wep)
            self.char_assets[char_id] = pair
        self._prepare_model_buffers(char_id, pair[0])
        return pair

    def _upload_surface_texture(self, surf, repeat=True, mipmaps=True):
        gl = self.gl
        tex_id = ctypes.c_uint(0)
        gl.glGenTextures(1, ctypes.byref(tex_id))
        tid = tex_id.value
        gl.glBindTexture(GL_TEXTURE_2D, tid)
        wrap = GL_REPEAT if repeat else GL_CLAMP
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR if mipmaps else GL_LINEAR)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, wrap)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, wrap)
        w, h = surf.get_size()
        if (w & (w - 1)) or (h & (h - 1)):
            surf = pygame.transform.smoothscale(surf, (_next_pot(w), _next_pot(h)))
            w, h = surf.get_size()
        level = 0
        while True:
            raw = _surf_to_rgba_bytes(surf)
            gl.glTexImage2D(GL_TEXTURE_2D, level, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, raw)
            if not mipmaps or (w == 1 and h == 1):
                break
            w, h = max(1, w // 2), max(1, h // 2)
            surf = pygame.transform.smoothscale(surf, (w, h))
            level += 1
        return tid

    @staticmethod
    def _load_rgba_surface(path):
        raw = pygame.image.load(path)
        surf = pygame.Surface(raw.get_size(), pygame.SRCALPHA, 32)
        surf.blit(raw, (0, 0))
        return surf

    def _load_arena_and_base_textures(self):
        for key, fname, rep, mip in (
            ("arena_floor", "arena_floor.png", True, True),
            ("arena_gothic", "arena_gothic.png", True, True),
            ("arena_bronze", "arena_bronze.png", True, True),
            ("fx_atlas", "fx_atlas.png", False, False),
        ):
            p = os.path.join(TEXTURES_DIR, fname)
            if os.path.isfile(p):
                surf0 = self._load_rgba_surface(p)
                if key.startswith("arena_"):
                    surf0 = bake_relief(surf0, p, 1.0)
                self.tex_ids[key] = self._upload_surface_texture(surf0, repeat=rep, mipmaps=mip)
            elif key == "arena_bronze":
                self.tex_ids[key] = self.tex_ids.get("arena_gothic", 0)
            else:
                self.tex_ids[key] = 0

    def _get_stage_textures(self):
        stage_id = getattr(self.arena, "stage_id", "saint_veronikas_belfry")
        cached = self.tex_ids.get(("stage_pack", stage_id))
        if cached is not None:
            return cached
        spec = getattr(self.arena, "stage_spec", None) or {}
        tmap = spec.get("textures", {})
        if stage_id == "saint_veronikas_belfry":
            pack = {
                "floor": self.tex_ids.get("arena_floor", 0),
                "wall": self.tex_ids.get("arena_gothic", 0),
                "trim": self.tex_ids.get("arena_bronze", self.tex_ids.get("arena_gothic", 0)),
                "sky": self.sky_tex,
            }
            self.tex_ids[("stage_pack", stage_id)] = pack
            return pack
        pack = {}
        for role, default_key, rep, mip in (
            ("floor", "arena_floor", True, True),
            ("wall", "arena_gothic", True, True),
            ("trim", "arena_bronze", True, True),
            ("sky", None, False, False),
        ):
            fname = tmap.get(role, "")
            p = os.path.join(TEXTURES_DIR, fname) if fname else ""
            if p and os.path.isfile(p):
                surf = self._load_rgba_surface(p)
                if role != "sky":
                    surf = bake_relief(surf, p, 1.0)
                pack[role] = self._upload_surface_texture(surf, repeat=rep, mipmaps=mip)
            else:
                pack[role] = self.sky_tex if role == "sky" else self.tex_ids.get(default_key, 0)
        self.tex_ids[("stage_pack", stage_id)] = pack
        return pack

        for part in self.model.parts:
            p = os.path.join(TEXTURES_DIR, part.texture)
            surf = self._load_rgba_surface(p)
            self.base_tex_surfs[part.name] = surf
            self.tex_ids[(0, part.name)] = self._upload_surface_texture(surf, repeat=True, mipmaps=True)

    @staticmethod
    def _remap_surface_fast(base_surf, rule):
        """Vectorized NumPy livery remap (<3ms per 512x512 texture!) with clean pure-Python fallback."""
        w, h = base_surf.get_size()
        if HAS_NUMPY:
            raw = _surf_to_rgba_bytes(base_surf)
            arr = _np.frombuffer(raw, dtype=_np.uint8).reshape(h, w, 4).copy()
            r = arr[:, :, 0].astype(_np.float32)
            g = arr[:, :, 1].astype(_np.float32)
            b = arr[:, :, 2].astype(_np.float32)
            mode = rule[0]
            if mode == "tint":
                mul, add = rule[1], rule[2]
                nr, ng, nb = r * mul[0] + add[0], g * mul[1] + add[1], b * mul[2] + add[2]
            elif mode == "swap_red_to":
                target, bright = rule[1], rule[2]
                redness = _np.maximum(0.0, r - _np.maximum(g, b))
                t = _np.clip(redness / 108.0, 0.0, 1.0)
                m_red = redness > 18.0
                lum = (0.3 * r + 0.59 * g + 0.11 * b) / 138.0
                nr = _np.where(m_red, r * (1.0 - t) + target[0] * lum * t, r)
                ng = _np.where(m_red, g * (1.0 - t) + target[1] * lum * t, g)
                nb = _np.where(m_red, b * (1.0 - t) + target[2] * lum * t, b)
                if bright > 1.2:
                    m_dk = (~m_red) & (_np.maximum(_np.maximum(r, g), b) < 115.0)
                    inv = (115.0 - (r + g + b) / 3.0) * (bright - 1.0) * 2.05
                    nr = _np.where(m_dk, r + inv * 0.92, nr)
                    ng = _np.where(m_dk, g + inv * 0.94, ng)
                    nb = _np.where(m_dk, b + inv * 1.02, nb)
            elif mode == "invert_dark":
                ivory, trim = rule[1], rule[2]
                redness = _np.maximum(0.0, r - _np.maximum(g, b))
                is_skin = (r > 152.0) & (g > 112.0) & (b > 92.0) & ((r - b) < 76.0)
                is_red = (~is_skin) & (redness > 24.0)
                lum_s = (r + g + b) / 255.0
                lum3 = (r + g + b) / 3.0
                is_dk = (~is_skin) & (~is_red) & (lum3 < 120.0)
                k = 0.66 + (lum3 / 120.0) * 0.34
                nr = _np.where(is_red, trim[0] * lum_s, _np.where(is_dk, ivory[0] * k, r))
                ng = _np.where(is_red, trim[1] * lum_s, _np.where(is_dk, ivory[1] * k, g))
                nb = _np.where(is_red, trim[2] * lum_s, _np.where(is_dk, ivory[2] * k, b))
            elif mode == "swap_purple_to":
                target, bright = rule[1], rule[2]
                is_skin = (r > 155.0) & (g > 115.0) & (b > 95.0) & (r > b)
                purp = _np.maximum(0.0, b - g)
                m_p = (~is_skin) & (purp > 18.0)
                t = _np.clip(purp / 95.0, 0.0, 1.0)
                lum = (0.25 * r + 0.45 * g + 0.30 * b) / 115.0
                nr = _np.where(m_p, (r * (1.0 - t) + target[0] * lum * t) * bright, r)
                ng = _np.where(m_p, (g * (1.0 - t) + target[1] * lum * t) * bright, g)
                nb = _np.where(m_p, (b * (1.0 - t) + target[2] * lum * t) * bright, b)
            else:
                nr, ng, nb = r, g, b
            arr[:, :, 0] = _np.clip(nr, 0, 255).astype(_np.uint8)
            arr[:, :, 1] = _np.clip(ng, 0, 255).astype(_np.uint8)
            arr[:, :, 2] = _np.clip(nb, 0, 255).astype(_np.uint8)
            raw_out = arr.tobytes()
            if hasattr(pygame.image, "frombytes"):
                return pygame.image.frombytes(raw_out, (w, h), "RGBA")
            return pygame.image.fromstring(raw_out, (w, h), "RGBA")

        shifted = base_surf.copy()
        shifted.lock()
        for y in range(h):
            for x in range(w):
                r, g, b, a = shifted.get_at((x, y))
                nr, ng, nb = remap_rgb(r, g, b, rule)
                shifted.set_at((x, y), (nr, ng, nb, a))
        shifted.unlock()
        return shifted

    def _get_character_texture(self, palette_idx, part_name, char_id="mireille", tex_file=None, pal=None):
        key = (char_id, palette_idx, part_name)
        tid = self.tex_ids.get(key)
        if tid is not None:
            return tid
        base_key = (char_id, part_name)
        base_surf = self.base_tex_surfs.get(base_key)
        if base_surf is None:
            if char_id == "mireille" and part_name in self.base_tex_surfs:
                base_surf = self.base_tex_surfs[part_name]
            else:
                tf = tex_file or f"{char_id}_{part_name.replace('M_', '')}.png"
                p = os.path.join(TEXTURES_DIR, tf)
                if not os.path.isfile(p):
                    p = os.path.join(TEXTURES_DIR, f"mireille_{part_name.replace('M_', '')}.png")
                base_surf = bake_relief(self._load_rgba_surface(p), p, 0.55 if part_name != "M_head" else 0.0)
            self.base_tex_surfs[base_key] = base_surf
        pal_obj = pal if pal is not None else PALETTES[palette_idx % len(PALETTES)]
        rule = pal_obj.get("mat_shift", {}).get(part_name)
        if not rule:
            base_tid = self.tex_ids.get((char_id, 0, part_name))
            if base_tid is None:
                base_tid = self._upload_surface_texture(base_surf, repeat=True, mipmaps=True)
                self.tex_ids[(char_id, 0, part_name)] = base_tid
            self.tex_ids[key] = base_tid
            return base_tid
        shifted = self._remap_surface_fast(base_surf, rule)
        tid = self._upload_surface_texture(shifted, repeat=True, mipmaps=True)
        self.tex_ids[key] = tid
        return tid

    def _rebuild_screen_textures(self):
        gl = self.gl
        W, H = self.width, self.height

        sky_path = os.path.join(TEXTURES_DIR, "arena_sky.jpg")
        try:
            sky = self._load_rgba_surface(sky_path)
            if sky.get_size() != (1024, 512):
                sky = pygame.transform.smoothscale(sky, (1024, 512))
        except Exception:
            sky = pygame.Surface((512, 256), pygame.SRCALPHA)
            sky.fill((16, 12, 28, 255))
        self.sky_tex = self._upload_surface_texture(sky, repeat=False, mipmaps=False)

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
        gl.glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, self.hud_tw, self.hud_th, 0, GL_RGBA, GL_UNSIGNED_BYTE, bytes(self.hud_tw * self.hud_th * 4))

    def _begin_ortho(self):
        gl = self.gl
        gl.glMatrixMode(GL_PROJECTION)
        gl.glLoadIdentity()
        gl.glOrtho(0.0, float(self.width), float(self.height), 0.0, -1.0, 1.0)
        gl.glMatrixMode(GL_MODELVIEW)
        gl.glLoadIdentity()

    def _draw_sky_backdrop(self, camera, super_flash):
        gl = self.gl
        self._begin_ortho()
        gl.glDisable(GL_DEPTH_TEST)
        gl.glDepthMask(0)
        gl.glDisable(GL_LIGHTING)
        gl.glDisable(GL_FOG)
        gl.glDisable(GL_CULL_FACE)
        gl.glEnable(GL_TEXTURE_2D)
        gl.glBindTexture(GL_TEXTURE_2D, self._get_stage_textures()["sky"])
        if super_flash:
            gl.glColor4f(0.42, 0.14, 0.22, 1.0)
        else:
            gl.glColor4f(1.0, 1.0, 1.0, 1.0)
        az = math.atan2(camera.eye[0], max(0.01, camera.eye[2]))
        u_shift = clamp(0.145 + az * 0.035, 0.06, 0.22)
        u0, u1 = u_shift, min(1.0, u_shift + 0.84)
        W, H = float(self.width), float(self.height)
        gl.glBegin(GL_QUADS)
        gl.glTexCoord2f(u0, 0.0); gl.glVertex2f(0.0, 0.0)
        gl.glTexCoord2f(u1, 0.0); gl.glVertex2f(W, 0.0)
        gl.glTexCoord2f(u1, 1.0); gl.glVertex2f(W, H)
        gl.glTexCoord2f(u0, 1.0); gl.glVertex2f(0.0, H)
        gl.glEnd()
        gl.glDepthMask(1)
        gl.glEnable(GL_DEPTH_TEST)

    def _update_dynamic_lights(self, time_now):
        """Position stage-specific 4-light rig with flickering positional point lights & linear fog."""
        gl = self.gl
        lcfg = getattr(self.arena, "stage_spec", {}).get("lighting", {})
        amb = lcfg.get("ambient", (0.22, 0.22, 0.31))
        kpos = lcfg.get("key_pos", (3.6, 8.6, 5.4, 0.0))
        kamb = lcfg.get("key_ambient", (0.07, 0.08, 0.12))
        kdif = lcfg.get("key_diffuse", (0.74, 0.77, 0.88))
        kspc = lcfg.get("key_specular", (0.72, 0.76, 0.88))
        pdif = lcfg.get("point_diffuse", (1.26, 0.50, 0.18))
        pspc = lcfg.get("point_specular", (0.94, 0.42, 0.16))
        rpos = lcfg.get("rim_pos", (-2.2, 4.2, 7.5, 0.0))
        rdif = lcfg.get("rim_diffuse", (0.30, 0.30, 0.42))
        fogc = lcfg.get("fog_color", (0.055, 0.048, 0.105))

        gl.glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (ctypes.c_float * 4)(amb[0], amb[1], amb[2], 1.0))
        gl.glLightfv(GL_LIGHT0, GL_POSITION, (ctypes.c_float * 4)(*kpos))
        gl.glLightfv(GL_LIGHT0, GL_AMBIENT, (ctypes.c_float * 4)(kamb[0], kamb[1], kamb[2], 1.0))
        gl.glLightfv(GL_LIGHT0, GL_DIFFUSE, (ctypes.c_float * 4)(kdif[0], kdif[1], kdif[2], 1.0))
        gl.glLightfv(GL_LIGHT0, GL_SPECULAR, (ctypes.c_float * 4)(kspc[0], kspc[1], kspc[2], 1.0))
        gl.glLightfv(GL_LIGHT3, GL_POSITION, (ctypes.c_float * 4)(*rpos))
        gl.glLightfv(GL_LIGHT3, GL_DIFFUSE, (ctypes.c_float * 4)(rdif[0], rdif[1], rdif[2], 1.0))
        gl.glFogf(GL_FOG_START, float(lcfg.get("fog_start", 14.0)))
        gl.glFogf(GL_FOG_END, float(lcfg.get("fog_end", 40.0)))
        gl.glFogfv(GL_FOG_COLOR, (ctypes.c_float * 4)(fogc[0], fogc[1], fogc[2], 1.0))

        if len(self.arena.braziers) >= 2:
            for idx, lid in ((0, GL_LIGHT1), (1, GL_LIGHT2)):
                bx, by, bz = self.arena.braziers[idx]
                flk = 0.90 + 0.14 * math.sin(time_now * 10.7 + idx * 2.1) + 0.06 * math.cos(time_now * 17.9 + idx)
                gl.glLightfv(lid, GL_POSITION, (ctypes.c_float * 4)(bx, by + 0.72, bz, 1.0))
                gl.glLightfv(lid, GL_DIFFUSE, (ctypes.c_float * 4)(pdif[0] * flk, pdif[1] * flk, pdif[2] * flk, 1.0))
                gl.glLightfv(lid, GL_SPECULAR, (ctypes.c_float * 4)(pspc[0] * flk, pspc[1] * flk, pspc[2] * flk, 1.0))
        else:
            gl.glLightfv(GL_LIGHT1, GL_POSITION, (ctypes.c_float * 4)(-4.0, 3.8, -7.5, 0.0))
            gl.glLightfv(GL_LIGHT2, GL_POSITION, (ctypes.c_float * 4)(4.0, 3.8, -7.5, 0.0))

    def render_frame(self, combat, camera, hud, ui_state, dt, fps):
        gl = self.gl
        self.cam_eye = tuple(camera.eye)
        gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        # 1. Painterly Nocturnal Gothic Sky Backdrop
        self._draw_sky_backdrop(camera, combat.super_flash_timer > 0.0)

        # 2. Setup 3D Perspective & LookAt Camera + 4-Light Hardware Rig
        gl.glMatrixMode(GL_PROJECTION)
        gl.glLoadMatrixf((ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.proj_mat)))
        gl.glMatrixMode(GL_MODELVIEW)
        gl.glLoadMatrixf((ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.view_mat)))
        self._update_dynamic_lights(combat.time_now)

        # 3. Draw 3D Saint Veronika's Belfry Arena (hardware-lit display lists + bronze bell + wet reflections)
        self._draw_arena_3d(combat.time_now)

        # 4. Feathered Ground Contact Shadows
        fighters = [combat.p1] if combat.phase == "TITLE" else [combat.p1, combat.p2]
        for f in fighters:
            if not f.ring_out:
                self._draw_ground_shadow_3d(f.x, f.z, max(0.36, 0.74 - f.y * 0.14))

        # 5. Draw Full 35-Bone LOD0 Rigged Mireille + Carillon Greatsword
        for f in fighters:
            self._draw_fighter_3d(f, combat.phase == "TITLE", combat.time_now, dt)

        # 6. Draw Volumetric God-Rays, Billowing Flames, Candles, Heavy Rain, Mist, Slash Ribbons, Waves & Petals
        self._draw_vfx_3d(combat, fighters, camera)

        # 7. Subtle Heavy Rain / Uncharted 2 Atmospheric Vignette & Dynamic Widescreen Letterbox (beneath HUD!)
        self._draw_cinematic_post_fx(camera, combat.super_flash_timer > 0.0)

        # 8. Render & Composite Crisp 2D Gothic Arcade HUD
        self.hud_surf.fill((0, 0, 0, 0))
        mode_tag = f"{self.height}p | GL"
        if ui_state["screen"] == "TITLE":
            hud.draw_title_menu(
                self.hud_surf, ui_state["menu_sel"], ui_state["p1_pal"], ui_state["p2_pal"],
                combat.time_now, mode_tag,
                p1_char=ui_state.get("p1_char", "mireille"),
                p2_char=ui_state.get("p2_char", "isolde"),
                stage_id=ui_state.get("stage", getattr(self.arena, "stage_id", "saint_veronikas_belfry")),
            )
        else:
            hud.draw_battle_hud(self.hud_surf, combat, mode_tag, fps)
            if ui_state.get("paused"):
                hud.draw_pause_overlay(self.hud_surf, ui_state["pause_sel"])

        self._composite_hud_overlay()
        pygame.display.flip()

    def _draw_cached_stage(self, key, groups, smooth_normals=False, force_up=False):
        """Compile static arena geometry ONCE into an OpenGL 1.1 display list with real vertex normals!"""
        gl = self.gl
        cache_key = (getattr(self.arena, 'stage_id', 'saint_veronikas_belfry'), key)
        display_list = self._arena_lists.get(cache_key)
        if display_list:
            gl.glCallList(display_list)
            return

        # Optional smooth welded vertex normals (for buttery curved specular on bronze bell & braziers!)
        welded = {}
        if smooth_normals:
            acc = {}
            for group in groups:
                for v0, v1, v2, *_ in group:
                    nm = compute_tri_normal(v0, v1, v2)
                    for vv in (v0, v1, v2):
                        k = (round(vv[0], 3), round(vv[1], 3), round(vv[2], 3))
                        prev = acc.get(k)
                        if prev is None:
                            acc[k] = [nm[0], nm[1], nm[2]]
                        else:
                            prev[0] += nm[0]; prev[1] += nm[1]; prev[2] += nm[2]
            for k, nv in acc.items():
                ln = math.sqrt(nv[0] * nv[0] + nv[1] * nv[1] + nv[2] * nv[2])
                welded[k] = (nv[0] / ln, nv[1] / ln, nv[2] / ln) if ln > 1e-6 else (0.0, 1.0, 0.0)

        display_list = gl.glGenLists(1)
        if display_list:
            gl.glNewList(display_list, GL_COMPILE)
        gl.glBegin(GL_TRIANGLES)
        for group in groups:
            for v0, v1, v2, uv0, uv1, uv2, rgb in group:
                if force_up:
                    tn = (0.0, 1.0, 0.0)
                else:
                    tn = compute_tri_normal(v0, v1, v2)
                if key == "floor":
                    cr, cg, cb = 1.0, 1.0, 1.0
                elif key == "bronze":
                    cr = clamp(0.76 + rgb[0] / 240.0, 0.72, 1.25)
                    cg = clamp(0.72 + rgb[1] / 240.0, 0.68, 1.18)
                    cb = clamp(0.66 + rgb[2] / 240.0, 0.62, 1.12)
                else:
                    cr = clamp(0.66 + rgb[0] / 125.0, 0.56, 1.15)
                    cg = clamp(0.64 + rgb[1] / 128.0, 0.54, 1.12)
                    cb = clamp(0.70 + rgb[2] / 125.0, 0.60, 1.20)
                gl.glColor4f(cr, cg, cb, 1.0)
                for vertex, uv in ((v0, uv0), (v1, uv1), (v2, uv2)):
                    if smooth_normals:
                        nm = welded.get((round(vertex[0], 3), round(vertex[1], 3), round(vertex[2], 3)), tn)
                    else:
                        nm = tn
                    gl.glNormal3f(nm[0], nm[1], nm[2])
                    gl.glTexCoord2f(uv[0], uv[1])
                    gl.glVertex3f(vertex[0], vertex[1], vertex[2])
        gl.glEnd()
        if display_list:
            gl.glEndList()
            self._arena_lists[cache_key] = display_list
            gl.glCallList(display_list)

    def _draw_quad_fx(self, center, rx, ry, rz, ux, uy, uz, hw, hh, u0, v0, u1, v1, r, g, b, a):
        gl = self.gl
        cx, cy, cz = center
        gl.glColor4f(r, g, b, a)
        gl.glTexCoord2f(u0, v1); gl.glVertex3f(cx - rx * hw - ux * hh, cy - ry * hw - uy * hh, cz - rz * hw - uz * hh)
        gl.glTexCoord2f(u1, v1); gl.glVertex3f(cx + rx * hw - ux * hh, cy + ry * hw - uy * hh, cz + rz * hw - uz * hh)
        gl.glTexCoord2f(u1, v0); gl.glVertex3f(cx + rx * hw + ux * hh, cy + ry * hw + uy * hh, cz + rz * hw + uz * hh)
        gl.glTexCoord2f(u0, v0); gl.glVertex3f(cx - rx * hw + ux * hh, cy - ry * hw + uy * hh, cz - rz * hw + uz * hh)

    def _draw_arena_3d(self, time_now):
        gl = self.gl
        self._update_dynamic_lights(time_now)
        gl.glEnable(GL_FOG)
        gl.glEnable(GL_LIGHTING)
        gl.glDisable(GL_CULL_FACE)
        gl.glEnable(GL_TEXTURE_2D)

        st_tex = self._get_stage_textures()
        lcfg = getattr(self.arena, "stage_spec", {}).get("lighting", {})
        f_sp = lcfg.get("floor_spec", (0.68, 0.72, 0.84))
        w_sp = lcfg.get("wall_spec", (0.26, 0.25, 0.34))
        t_sp = lcfg.get("trim_spec", (0.86, 0.70, 0.42))

        # 1. Stage Floor Deck (hardware-lit display list with specular sheen)
        gl.glBindTexture(GL_TEXTURE_2D, st_tex["floor"])
        gl.glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (ctypes.c_float * 4)(f_sp[0], f_sp[1], f_sp[2], 1.0))
        gl.glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, float(lcfg.get("floor_shininess", 24.0)))
        self._draw_cached_stage("floor", (self.arena.floor_tris,), force_up=True)

        # 2. Stage Perimeter Architecture, Piers, Arches, Balustrades & Spires
        gl.glBindTexture(GL_TEXTURE_2D, st_tex["wall"])
        gl.glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (ctypes.c_float * 4)(w_sp[0], w_sp[1], w_sp[2], 1.0))
        gl.glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, float(lcfg.get("wall_shininess", 16.0)))
        self._draw_cached_stage("stone", (self.arena.rim_tris, self.arena.pillar_tris, self.arena.spire_tris))

        # 3. Sculpted Stage Centerpiece Landmarks (Bell, Skull, Sails/Helm, Angels, Throne/Crowns, World-Tree, Black Roses, Skiffs)
        if getattr(self.arena, "bell_tris", None):
            gl.glBindTexture(GL_TEXTURE_2D, st_tex["trim"])
            gl.glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (ctypes.c_float * 4)(t_sp[0], t_sp[1], t_sp[2], 1.0))
            gl.glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, float(lcfg.get("trim_shininess", 38.0)))
            self._draw_cached_stage("bronze", (self.arena.bell_tris,), smooth_normals=True)

        # 4. Emissive Luminous Stained-Glass Windows & Reliquaries
        gl.glDisable(GL_LIGHTING)
        gl.glBindTexture(GL_TEXTURE_2D, st_tex["wall"])
        pulse = 0.96 + 0.045 * math.sin(time_now * 1.4)
        gl.glColor4f(pulse, pulse * 0.90, pulse * 0.94, 1.0)
        gl.glBegin(GL_TRIANGLES)
        for v0, v1, v2, uv0, uv1, uv2, _ in self.arena.glass_tris:
            gl.glTexCoord2f(uv0[0], uv0[1]); gl.glVertex3f(v0[0], v0[1], v0[2])
            gl.glTexCoord2f(uv1[0], uv1[1]); gl.glVertex3f(v1[0], v1[1], v1[2])
            gl.glTexCoord2f(uv2[0], uv2[1]); gl.glVertex3f(v2[0], v2[1], v2[2])
        gl.glEnd()

        # 5. Glowing Molten Brazier Ember Domes
        gl.glDisable(GL_TEXTURE_2D)
        if getattr(self.arena, "ember_tris", None):
            em_flk = 0.90 + 0.14 * math.sin(time_now * 9.3)
            gl.glBegin(GL_TRIANGLES)
            for v0, v1, v2, _, _, _, rgb in self.arena.ember_tris:
                gl.glColor4f(min(1.0, (rgb[0] / 255.0) * em_flk),
                             min(1.0, (rgb[1] / 255.0) * em_flk),
                             min(1.0, (rgb[2] / 255.0) * em_flk), 1.0)
                gl.glVertex3f(v0[0], v0[1], v0[2])
                gl.glVertex3f(v1[0], v1[1], v1[2])
                gl.glVertex3f(v2[0], v2[1], v2[2])
            gl.glEnd()

        # 6. Soft Radial Wet-Floor Reflections: Warm Brazier Firelight + Crimson Stained-Glass + Silver Moon Pools!
        gl.glEnable(GL_BLEND)
        gl.glBlendFunc(GL_SRC_ALPHA, GL_ONE)
        gl.glDepthMask(0)
        fx_tid = self.tex_ids.get("fx_atlas", 0)
        if fx_tid:
            gl.glEnable(GL_TEXTURE_2D)
            gl.glBindTexture(GL_TEXTURE_2D, fx_tid)
            gl.glBegin(GL_QUADS)
            for idx, (bx, _, bz) in enumerate(self.arena.braziers):
                bl = max(1e-4, math.hypot(bx, bz))
                px, pz = bx * (self.arena.radius - 0.55) / bl, bz * (self.arena.radius - 0.55) / bl
                flk = 0.86 + 0.14 * math.sin(time_now * 10.5 + idx * 1.7)
                pb_c = getattr(self.arena, 'stage_spec', {}).get('weather', {}).get('pool_brazier', (1.0, 0.40, 0.11, 0.36))
                self._draw_quad_fx((px, 0.026, pz), 1, 0, 0, 0, 0, 1, 2.75, 2.75,
                                   0.02, 0.02, 0.48, 0.48, pb_c[0], pb_c[1], pb_c[2], pb_c[3] * flk)
            for cx_p, cz_p, r_p, rgba_p in getattr(self.arena, "glass_pools", ()):
                self._draw_quad_fx((cx_p, 0.022, cz_p), 1, 0, 0, 0, 0, 1, r_p, r_p,
                                   0.02, 0.02, 0.48, 0.48, rgba_p[0], rgba_p[1], rgba_p[2], rgba_p[3])
            gl.glEnd()
        gl.glDepthMask(1)
        gl.glDisable(GL_BLEND)

    def _draw_ground_shadow_3d(self, cx, cz, rad):
        gl = self.gl
        gl.glDisable(GL_LIGHTING)
        gl.glEnable(GL_BLEND)
        gl.glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        gl.glDepthMask(0)
        fx_tid = self.tex_ids.get("fx_atlas", 0)
        if fx_tid:
            gl.glEnable(GL_TEXTURE_2D)
            gl.glBindTexture(GL_TEXTURE_2D, fx_tid)
            gl.glBegin(GL_QUADS)
            self._draw_quad_fx((cx, 0.021, cz), 1, 0, 0, 0, 0, 1, rad * 1.12, rad * 0.90,
                               0.02, 0.02, 0.48, 0.48, 0.015, 0.018, 0.032, 0.68)
            gl.glEnd()
        else:
            gl.glDisable(GL_TEXTURE_2D)
            gl.glBegin(GL_TRIANGLES)
            for k in range(28):
                a0, a1 = k * math.tau / 28, (k + 1) * math.tau / 28
                gl.glColor4f(0.018, 0.022, 0.035, 0.58)
                gl.glVertex3f(cx, 0.02, cz)
                gl.glColor4f(0.018, 0.022, 0.035, 0.0)
                gl.glVertex3f(cx + math.cos(a0) * rad, 0.02, cz + math.sin(a0) * rad * 0.78)
                gl.glVertex3f(cx + math.cos(a1) * rad, 0.02, cz + math.sin(a1) * rad * 0.78)
            gl.glEnd()
        gl.glDepthMask(1)
        gl.glDisable(GL_BLEND)

    # ------------------------------------------------------------------ anime toon shading (GL 1.1 only)
    TOON_KEY_DIR = (0.38, 0.70, 0.60)      # key light used for the cel terminator (upper-front-right)
    TOON_RIM_DIR = (-0.55, 0.30, -0.78)    # back-left kicker that carries the rim light

    def _toon_passes(self, f, drawn, char_id, tint):
        """Inverted-hull ink outline + hue-shifted cel shadow + stepped rim light.

        Uses only OpenGL 1.1 fixed function (vertex colour arrays, alpha/additive blending, face culling),
        so it runs on the same legacy hardware as the rest of the renderer.  All shading values are
        computed per vertex with NumPy from the skinned world-space normals.
        """
        gl = self.gl
        spec = getattr(f, "spec", {}) or {}
        col = _np.array(spec.get("color", (200, 80, 120)), dtype=_np.float32) / 255.0
        cloth = _np.array(spec.get("cloth", (40, 30, 60)), dtype=_np.float32) / 255.0
        eye = _np.array(getattr(self, "cam_eye", (0.0, 1.5, 6.5)), dtype=_np.float32)
        key = _np.array(self.TOON_KEY_DIR, dtype=_np.float32); key /= _np.linalg.norm(key)
        rimd = _np.array(self.TOON_RIM_DIR, dtype=_np.float32); rimd /= _np.linalg.norm(rimd)
        # per-fighter art direction: shadow hue (cool violet pulled toward the fighter's colour), ink and rim tint
        shadow_rgb = _np.clip(_np.array((0.20, 0.12, 0.34), dtype=_np.float32) * 0.72 + col * 0.10 + cloth * 0.20, 0.0, 1.0)
        ink = _np.clip(cloth * 0.16 + col * 0.05 + 0.015, 0.0, 0.25)
        rim_rgb = (_np.array((1.0, 1.0, 1.0), dtype=_np.float32) * 0.45 + col * 0.55) * 0.62
        dist = float(_np.linalg.norm(eye - _np.array((f.x, 1.0, f.z), dtype=_np.float32)))
        thick = max(0.0022, min(0.02, dist * 0.00125 * (720.0 / max(1.0, float(self.height)))))
        flash = getattr(f, "flash_white", 0.0)

        gl.glDisable(GL_TEXTURE_2D)
        gl.glDisable(GL_LIGHTING)
        gl.glDisable(GL_FOG)
        gl.glDisable(GL_ALPHA_TEST)
        gl.glEnable(GL_CULL_FACE)

        # 1) ink outline: back faces pushed out along the smooth normal
        gl.glCullFace(GL_FRONT)
        gl.glColor4f(float(ink[0]), float(ink[1]), float(ink[2]), 1.0)
        for part, wv, wn, idx_buf, n_idx in drawn:
            if part.name == "M_lace":
                continue
            t = thick * (0.6 if part.name == "M_head" else (0.8 if part.name == "M_accessories" else 1.0))
            ov = (wv + wn * t).astype(_np.float32)
            gl.glVertexPointer(3, GL_FLOAT, 0, ov.ctypes.data)
            gl.glDrawElements(GL_TRIANGLES, n_idx, GL_UNSIGNED_SHORT, ctypes.cast(idx_buf, ctypes.c_void_p))
        gl.glCullFace(GL_BACK)

        # 2) cel shadow (alpha-blended hue-shifted band) and 3) stepped rim (additive)
        gl.glDepthMask(0)
        gl.glEnable(GL_BLEND)
        gl.glEnableClientState(GL_COLOR_ARRAY)
        for pass_id in (0, 1):
            if pass_id == 0:
                gl.glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            else:
                gl.glBlendFunc(GL_ONE, GL_ONE)
            for part, wv, wn, idx_buf, n_idx in drawn:
                if part.name == "M_lace":
                    continue
                if pass_id == 0:
                    ndl = wn @ key
                    band = 1.0 - _np.clip((ndl + 0.02) / 0.30, 0.0, 1.0)
                    band = band * band * (3.0 - 2.0 * band)
                    strength = 0.40 if part.name in ("M_head", "M_hair") else 0.52
                    # darker underside (skirt interior / chin / under-bust) reads as ambient occlusion
                    ao = _np.clip(-wn[:, 1] * 0.5, 0.0, 0.35)
                    a = _np.clip(band * strength + ao, 0.0, 0.62) * (1.0 - min(1.0, flash * 1.5))
                    cols = _np.empty((len(a), 4), dtype=_np.float32)
                    cols[:, 0], cols[:, 1], cols[:, 2], cols[:, 3] = shadow_rgb[0], shadow_rgb[1], shadow_rgb[2], a
                else:
                    vdir = eye[None, :] - wv
                    vdir /= _np.maximum(_np.linalg.norm(vdir, axis=1, keepdims=True), 1e-6)
                    ndv = _np.clip(_np.sum(wn * vdir, axis=1), 0.0, 1.0)
                    edge = 1.0 - ndv
                    step = _np.clip((edge - 0.60) / 0.14, 0.0, 1.0)
                    soft = edge ** 2.6
                    kick = 0.40 + 0.60 * _np.clip(wn @ rimd * 0.5 + 0.5, 0.0, 1.0)
                    r = (0.62 * step + 0.38 * soft) * kick
                    cols = _np.empty((len(r), 4), dtype=_np.float32)
                    cols[:, 0], cols[:, 1], cols[:, 2], cols[:, 3] = r * rim_rgb[0], r * rim_rgb[1], r * rim_rgb[2], 1.0
                gl.glVertexPointer(3, GL_FLOAT, 0, wv.ctypes.data)
                gl.glColorPointer(4, GL_FLOAT, 0, cols.ctypes.data)
                gl.glDrawElements(GL_TRIANGLES, n_idx, GL_UNSIGNED_SHORT, ctypes.cast(idx_buf, ctypes.c_void_p))
        gl.glDisableClientState(GL_COLOR_ARRAY)
        gl.glDisable(GL_BLEND)
        gl.glDepthMask(1)
        gl.glEnable(GL_FOG)
        gl.glEnable(GL_LIGHTING)
        gl.glEnableClientState(GL_TEXTURE_COORD_ARRAY)
        gl.glEnable(GL_TEXTURE_2D)

    def _draw_fighter_3d(self, f, title_mode, time_now, dt):
        gl = self.gl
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
        skin_mats_np = _np.array(skin_mats, dtype=_np.float32).reshape(-1, 4, 4) if HAS_NUMPY else None

        gl.glEnable(GL_TEXTURE_2D)
        gl.glEnable(GL_LIGHTING)
        gl.glEnableClientState(GL_VERTEX_ARRAY)
        gl.glEnableClientState(GL_NORMAL_ARRAY)
        gl.glEnableClientState(GL_TEXTURE_COORD_ARRAY)

        flash = f.flash_white
        chill = 0.28 if getattr(f, "chill_frames", 0) > 0 else 0.0
        armor_g = getattr(f, "armor_flash", 0.0) * 0.45
        tint_r = min(1.8, 1.0 + flash * 0.8 + armor_g + (0.14 if f.rage >= 99.0 else 0.0) - chill * 0.35)
        tint_g = min(1.8, 1.0 + flash * 0.8 + armor_g * 0.45 + chill * 0.12)
        tint_b = min(1.8, 1.0 + flash * 0.8 + chill * 0.55)
        gl.glColor4f(tint_r, tint_g, tint_b, 1.0)

        # Carefully calibrated PBR-inspired material separation (skin matte, hair anisotropic violet, leather satin, steel crisp!)
        mat_spec = {
            "M_head":        ((0.04, 0.035, 0.04, 1.0), 10.0),
            "M_hair":        ((0.36, 0.36, 0.56, 1.0), 36.0),
            "M_body":        ((0.20, 0.18, 0.25, 1.0), 20.0),
            "M_skirt":       ((0.10, 0.08, 0.11, 1.0), 12.0),
            "M_lace":        ((0.04, 0.04, 0.06, 1.0),  8.0),
            "M_arm":         ((0.18, 0.16, 0.22, 1.0), 18.0),
            "M_legs":        ((0.14, 0.12, 0.18, 1.0), 16.0),
            "M_boots":       ((0.40, 0.38, 0.48, 1.0), 34.0),
            "M_accessories": ((0.72, 0.74, 0.86, 1.0), 50.0),
        }
        drawn = []
        for part in model.parts:
            sp_rgba, sp_shin = mat_spec.get(part.name, ((0.18, 0.18, 0.24, 1.0), 16.0))
            gl.glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (ctypes.c_float * 4)(*sp_rgba))
            gl.glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, sp_shin)
            is_face = (part.name == "M_head") and (facial_weights is not None)
            uv_ptr = None
            morphed_uv = None
            if HAS_NUMPY:
                if is_face:
                    wv, wn = model.skin_submesh_np(part, skin_mats_np, facial_weights=facial_weights, facial_gaze=facial_gaze)
                    if part.np_iris_idx is not None and (abs(facial_gaze[0]) > 1e-4 or abs(facial_gaze[1]) > 1e-4):
                        _, morphed_uv = model.evaluate_morphs_np(part, None, facial_gaze)
                        uv_ptr = morphed_uv.ctypes.data
                else:
                    wv, wn = model.skin_submesh_np(part, skin_mats_np)
                v_ptr, n_ptr = wv.ctypes.data, wn.ctypes.data
            else:
                wv_py, wn_py = model.skin_submesh_py(
                    part, skin_mats,
                    facial_weights=(facial_weights if is_face else None),
                    facial_gaze=(facial_gaze if is_face else (0.0, 0.0)),
                )
                v_arr = (ctypes.c_float * (len(wv_py) * 3))(*[c for p in wv_py for c in p])
                n_arr = (ctypes.c_float * (len(wn_py) * 3))(*[c for p in wn_py for c in p])
                v_ptr = ctypes.cast(v_arr, ctypes.c_void_p)
                n_ptr = ctypes.cast(n_arr, ctypes.c_void_p)

            uv_buf, idx_buf, n_idx = self.part_gl_buffers[(char_id, part.name)]
            if uv_ptr is None:
                uv_ptr = ctypes.cast(uv_buf, ctypes.c_void_p)
            gl.glBindTexture(GL_TEXTURE_2D, self._get_character_texture(f.palette_idx, part.name, char_id=char_id, tex_file=part.texture, pal=f.palette))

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
            gl.glTexCoordPointer(2, GL_FLOAT, 0, uv_ptr)
            gl.glDrawElements(GL_TRIANGLES, n_idx, GL_UNSIGNED_SHORT, ctypes.cast(idx_buf, ctypes.c_void_p))
            if HAS_NUMPY:
                drawn.append((part, wv, wn, idx_buf, n_idx))

        gl.glDisable(GL_ALPHA_TEST)
        if HAS_NUMPY and drawn and getattr(self, "toon", True):
            self._toon_passes(f, drawn, char_id, (tint_r, tint_g, tint_b))
        gl.glDisableClientState(GL_VERTEX_ARRAY)
        gl.glDisableClientState(GL_NORMAL_ARRAY)
        gl.glDisableClientState(GL_TEXTURE_COORD_ARRAY)

        # Draw bespoke 3D weapon(s): main hand (R_Hand) plus an optional twin blade in L_Hand (dual wield)
        slots = [(weapon, "R_Hand")]
        if getattr(weapon, "offhand", None) is not None:
            slots.append((weapon.offhand, "L_Hand"))
        for wpn, hand_name in slots:
            sw_verts, w_base, w_tip = wpn.transform(world_mats[model.bone_index[hand_name]])
            if hand_name == "R_Hand":
                f.record_sword_trail(w_base, w_tip)
            else:
                f.record_offhand_trail(w_base, w_tip)
            if not wpn.tris:
                continue
            sw_cols = wpn.get_colors(f.palette, overdrive=(f.rage >= 99.0))

            gl.glDisable(GL_TEXTURE_2D)
            gl.glDisable(GL_CULL_FACE)
            gl.glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (ctypes.c_float * 4)(0.90, 0.92, 1.0, 1.0))
            gl.glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, 56.0)
            gl.glBegin(GL_TRIANGLES)
            for ti, (ia, ib, ic) in enumerate(wpn.tris):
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

    def _draw_vfx_3d(self, combat, fighters, camera):
        gl = self.gl
        gl.glDisable(GL_LIGHTING)
        gl.glDisable(GL_CULL_FACE)
        gl.glEnable(GL_BLEND)
        gl.glDepthMask(0)
        tnow = combat.time_now

        cdx = camera.target[0] - camera.eye[0]
        cdz = camera.target[2] - camera.eye[2]
        cl = max(1e-4, math.hypot(cdx, cdz))
        rx, rz = -cdz / cl, cdx / cl
        fx_tid = self.tex_ids.get("fx_atlas", 0)

        # 1. Drifting Nocturnal Low Cathedral Mist & Warm Brazier Heat Smoke (alpha blended fx_atlas BL!)
        if fx_tid:
            gl.glEnable(GL_TEXTURE_2D)
            gl.glBindTexture(GL_TEXTURE_2D, fx_tid)
            gl.glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            gl.glBegin(GL_QUADS)
            for ms in getattr(self.arena, "mist_wisps", ()):
                pulse_m = 0.85 + 0.15 * math.sin(ms[6])
                self._draw_quad_fx((ms[0], ms[1], ms[2]), rx, 0, rz, 0, 1, 0, ms[5], ms[5] * 0.44,
                                   0.02, 0.52, 0.48, 0.98, 0.34, 0.36, 0.56, 0.14 * pulse_m)
            for idx, (bx, by, bz) in enumerate(self.arena.braziers):
                sw = math.sin(tnow * 3.4 + idx * 1.9) * 0.14
                self._draw_quad_fx((bx + sw, by + 1.55, bz), rx, 0, rz, 0, 1, 0, 0.68, 0.82,
                                   0.02, 0.52, 0.48, 0.98, 0.34, 0.22, 0.20, 0.15)
            gl.glEnd()

            # 2. Additive Volumetric 3D Moonlight & Crimson Stained-Glass God-Rays (fx_atlas BR!)
            gl.glBlendFunc(GL_SRC_ALPHA, GL_ONE)
            gl.glBegin(GL_QUADS)
            for (p_tl, p_tr, p_br, p_bl, rgba, ph) in getattr(self.arena, "god_rays", ()):
                breath = 0.86 + 0.14 * math.sin(tnow * 0.85 + ph)
                gl.glColor4f(rgba[0], rgba[1], rgba[2], rgba[3] * breath)
                gl.glTexCoord2f(0.52, 0.52); gl.glVertex3f(*p_tl)
                gl.glTexCoord2f(0.98, 0.52); gl.glVertex3f(*p_tr)
                gl.glTexCoord2f(0.98, 0.98); gl.glVertex3f(*p_br)
                gl.glTexCoord2f(0.52, 0.98); gl.glVertex3f(*p_bl)

            # 3. Organic Billowing Multi-Layer Volumetric Brazier Flames + Stage-Tinted Bloom Halos (fx_atlas TR/TL!)
            wcfg = getattr(self.arena, "stage_spec", {}).get("weather", {})
            fm = wcfg.get("flame_main", (1.00, 0.38, 0.10))
            fc = wcfg.get("flame_core", (1.00, 0.88, 0.48))
            for idx, (bx, by, bz) in enumerate(self.arena.braziers):
                flk = math.sin(tnow * 11.5 + idx * 1.9) * 0.14 + math.cos(tnow * 17.3 + idx * 2.7) * 0.08
                sway = math.sin(tnow * 6.8 + idx * 2.1) * 0.09
                self._draw_quad_fx((bx, by + 0.62, bz), rx, 0, rz, 0, 1, 0, 1.85, 1.85,
                                   0.02, 0.02, 0.48, 0.48, fm[0], fm[1], fm[2], 0.30 + flk * 0.18)
                for off_x, off_y, hw, hh, rc, gc, bc, ac in (
                    ( 0.00 + sway * 0.5, 0.66 + flk * 0.25, 0.54, 0.82 + flk * 0.3, fm[0], fm[1], fm[2], 0.80),
                    (-0.14 - sway * 0.4, 0.54 - flk * 0.20, 0.35, 0.62 - flk * 0.2, fm[0], min(1.0, fm[1] * 1.25), min(1.0, fm[2] * 1.25), 0.72),
                    ( 0.15 + sway * 0.4, 0.52 + flk * 0.18, 0.33, 0.58 + flk * 0.2, fm[0], min(1.0, fm[1] * 1.18), min(1.0, fm[2] * 1.18), 0.70),
                    ( 0.01 + sway * 0.2, 0.42 + flk * 0.10, 0.28, 0.50,             fc[0], fc[1], fc[2], 0.92),
                ):
                    self._draw_quad_fx((bx + rx * off_x, by + off_y, bz + rz * off_x), rx, 0, rz, 0, 1, 0,
                                       hw, hh, 0.52, 0.02, 0.98, 0.48, rc, gc, bc, ac)

            # 4. Sanctuary Votive Candle Clusters (warm intimate flickering pinpoint glints!)
            for cx_c, cy_c, cz_c, ph in getattr(self.arena, "candles", ()):
                cflk = 0.85 + 0.15 * math.sin(tnow * 11.2 + ph)
                self._draw_quad_fx((cx_c, cy_c + 0.10, cz_c), rx, 0, rz, 0, 1, 0, 0.22, 0.22,
                                   0.02, 0.02, 0.48, 0.48, 1.0, 0.60, 0.20, 0.46 * cflk)
                self._draw_quad_fx((cx_c, cy_c + 0.11, cz_c), rx, 0, rz, 0, 1, 0, 0.065, 0.10,
                                   0.52, 0.02, 0.98, 0.48, 1.0, 0.94, 0.68, 0.94)

            # 5. Soft Glowing Bokeh Rising Brazier Embers (fx_atlas TL!)
            for e in self.arena.embers:
                sz = 0.052 * e[7]
                self._draw_quad_fx((e[0], e[1], e[2]), rx, 0, rz, 0, 1, 0, sz, sz,
                                   0.02, 0.02, 0.48, 0.48, 1.0, 0.66, 0.26, 0.88)
            gl.glEnd()

        # Untextured additive combat & weather primitives
        gl.glDisable(GL_TEXTURE_2D)
        gl.glBlendFunc(GL_SRC_ALPHA, GL_ONE)

        # 6. Heavy Rain Slanted Nocturnal Drizzle Streaks & Wet-Stone Concentric Splash Ripples!
        gl.glLineWidth(1.0)
        gl.glBegin(GL_LINES)
        for rd in getattr(self.arena, "rain_drops", ()):
            gl.glColor4f(0.68, 0.78, 0.96, 0.28)
            gl.glVertex3f(rd[0], rd[1], rd[2])
            gl.glColor4f(0.68, 0.78, 0.96, 0.04)
            gl.glVertex3f(rd[0] + 0.045, rd[1] - rd[4], rd[2])
        gl.glEnd()

        for sp in getattr(self.arena, "rain_splashes", ()):
            t_sp = sp[2] / max(1e-4, sp[3])
            rad = 0.03 + sp[4] * t_sp
            al = (1.0 - t_sp) * 0.34
            gl.glColor4f(0.72, 0.82, 0.98, al)
            gl.glBegin(GL_LINE_LOOP)
            for k in range(12):
                a = k * math.tau / 12.0
                gl.glVertex3f(sp[0] + math.cos(a) * rad, 0.022, sp[1] + math.sin(a) * rad)
            gl.glEnd()

        # 7. Additive Tapered Carillon Slash Ribbons
        for f in fighters:
            tr = f.sword_trail
            if len(tr) >= 2:
                ci = f.palette["trail_inner"]
                co = f.palette["trail_outer"]
                gl.glBegin(GL_QUADS)
                for i in range(len(tr) - 1):
                    b0, t0, l0, ml = tr[i]
                    b1, t1, l1, _ = tr[i + 1]
                    a0 = clamp(l0 / ml, 0.0, 1.0) * 0.88
                    a1 = clamp(l1 / ml, 0.0, 1.0) * 0.88
                    gl.glColor4f(co[0] / 255.0, co[1] / 255.0, co[2] / 255.0, a0 * 0.48)
                    gl.glVertex3f(b0[0], b0[1], b0[2])
                    gl.glColor4f(ci[0] / 255.0, ci[1] / 255.0, ci[2] / 255.0, a0)
                    gl.glVertex3f(t0[0], t0[1], t0[2])
                    gl.glColor4f(ci[0] / 255.0, ci[1] / 255.0, ci[2] / 255.0, a1)
                    gl.glVertex3f(t1[0], t1[1], t1[2])
                    gl.glColor4f(co[0] / 255.0, co[1] / 255.0, co[2] / 255.0, a1 * 0.48)
                    gl.glVertex3f(b1[0], b1[1], b1[2])
                gl.glEnd()

        # 8. Choir Crescent Energy Waves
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
                gl.glVertex3f(*p0_out); gl.glVertex3f(*p1_out)
                gl.glColor4f(co[0] / 255.0, co[1] / 255.0, co[2] / 255.0, 0.45)
                gl.glVertex3f(*p1_in); gl.glVertex3f(*p0_in)
            gl.glEnd()

        # 9. Expanding Shockwave Rings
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

        # 10. Dynamic Impact & Clash Sparks
        gl.glLineWidth(2.0)
        gl.glBegin(GL_LINES)
        for s in combat.sparks:
            a = clamp(s.life / s.max_life, 0.0, 1.0)
            gl.glColor4f(s.color[0] / 255.0, s.color[1] / 255.0, s.color[2] / 255.0, a)
            gl.glVertex3f(s.x, s.y, s.z)
            gl.glVertex3f(s.x - s.vx * 0.04, s.y - s.vy * 0.04, s.z - s.vz * 0.04)
        gl.glEnd()

        # 10b. Bespoke Character 3D Elemental Props (Ice Spires, Arcane Pentagrams, Spectral Skulls, Sanctum Pillars, Flame Plumes, Blood Vortex)
        for ep in getattr(combat, "elemental_props", ()):
            u_t = 1.0 - (ep.life / max(1e-4, ep.max_life))
            fade = clamp(min(u_t * 6.0, (1.0 - u_t) * 2.5), 0.0, 1.0)
            c1 = (ep.color[0] / 255.0, ep.color[1] / 255.0, ep.color[2] / 255.0)
            c2 = (ep.color2[0] / 255.0, ep.color2[1] / 255.0, ep.color2[2] / 255.0)
            if ep.kind == "ice_spire":
                h_cur = ep.scale * 1.45 * min(1.0, u_t * 5.0)
                rad = ep.scale * 0.24
                tip = (ep.x + math.sin(ep.yaw) * 0.25, ep.y + h_cur, ep.z + math.cos(ep.yaw) * 0.25)
                gl.glBegin(GL_TRIANGLES)
                for k in range(5):
                    a0 = k * math.tau / 5.0 + ep.phase
                    a1 = (k + 1) * math.tau / 5.0 + ep.phase
                    gl.glColor4f(c2[0], c2[1], c2[2], 0.72 * fade)
                    gl.glVertex3f(ep.x + math.cos(a0) * rad, ep.y, ep.z + math.sin(a0) * rad)
                    gl.glVertex3f(ep.x + math.cos(a1) * rad, ep.y, ep.z + math.sin(a1) * rad)
                    gl.glColor4f(c1[0], c1[1], c1[2], 0.92 * fade)
                    gl.glVertex3f(*tip)
                gl.glEnd()
            elif ep.kind == "flame_burst":
                h_cur = ep.scale * 1.65 * (0.4 + 0.6 * math.sin(min(1.0, u_t * 2.2) * math.pi * 0.5))
                rad = ep.scale * 0.52 * (1.0 - 0.3 * u_t)
                gl.glBegin(GL_TRIANGLES)
                for k in range(6):
                    a0 = k * math.tau / 6.0 + ep.phase
                    a1 = (k + 1) * math.tau / 6.0 + ep.phase
                    sway = math.sin(ep.phase * 2.0 + k) * 0.16
                    gl.glColor4f(c2[0], c2[1], c2[2], 0.78 * fade)
                    gl.glVertex3f(ep.x + math.cos(a0) * rad, ep.y, ep.z + math.sin(a0) * rad)
                    gl.glVertex3f(ep.x + math.cos(a1) * rad, ep.y, ep.z + math.sin(a1) * rad)
                    gl.glColor4f(c1[0], c1[1], c1[2], 0.92 * fade)
                    gl.glVertex3f(ep.x + sway, ep.y + h_cur, ep.z - sway)
                gl.glEnd()
            elif ep.kind == "holy_sigil":
                rad = ep.scale * 1.15
                gl.glLineWidth(2.4)
                gl.glColor4f(c2[0], c2[1], c2[2], 0.85 * fade)
                gl.glBegin(GL_LINE_LOOP)
                for k in range(24):
                    a = k * math.tau / 24.0 + ep.phase * 0.2
                    gl.glVertex3f(ep.x + math.cos(a) * rad, ep.y, ep.z + math.sin(a) * rad)
                gl.glEnd()
                gl.glBegin(GL_QUADS)
                for k in range(6):
                    a = k * math.tau / 6.0 + ep.phase * 0.3
                    px, pz = ep.x + math.cos(a) * rad * 0.78, ep.z + math.sin(a) * rad * 0.78
                    hw = 0.12 * ep.scale
                    gl.glColor4f(c1[0], c1[1], c1[2], 0.42 * fade)
                    gl.glVertex3f(px - rx * hw, ep.y, pz - rz * hw)
                    gl.glVertex3f(px + rx * hw, ep.y, pz + rz * hw)
                    gl.glColor4f(c2[0], c2[1], c2[2], 0.0)
                    gl.glVertex3f(px + rx * hw, ep.y + 2.4 * ep.scale, pz + rz * hw)
                    gl.glVertex3f(px - rx * hw, ep.y + 2.4 * ep.scale, pz - rz * hw)
                gl.glEnd()
            elif ep.kind == "pentagram":
                rad = ep.scale * 1.10
                gl.glLineWidth(2.5)
                gl.glColor4f(c1[0], c1[1], c1[2], 0.90 * fade)
                gl.glBegin(GL_LINE_LOOP)
                for k in range(24):
                    a = k * math.tau / 24.0 + ep.phase * 0.35
                    gl.glVertex3f(ep.x + math.cos(a) * rad, ep.y, ep.z + math.sin(a) * rad)
                gl.glEnd()
                gl.glColor4f(c2[0], c2[1], c2[2], 0.92 * fade)
                gl.glBegin(GL_LINE_LOOP)
                for k in range(5):
                    a = (k * 2) * math.tau / 5.0 + ep.phase * 0.35
                    gl.glVertex3f(ep.x + math.cos(a) * rad * 0.92, ep.y + 0.02, ep.z + math.sin(a) * rad * 0.92)
                gl.glEnd()
            elif ep.kind == "skull_wisp":
                bob = math.sin(ep.phase * 1.6) * 0.16
                cy = ep.y + bob
                sz = 0.24 * ep.scale
                gl.glBegin(GL_QUADS)
                gl.glColor4f(c2[0], c2[1], c2[2], 0.52 * fade)
                gl.glVertex3f(ep.x - rx * sz * 1.6, cy - sz * 1.4, ep.z - rz * sz * 1.6)
                gl.glVertex3f(ep.x + rx * sz * 1.6, cy - sz * 1.4, ep.z + rz * sz * 1.6)
                gl.glVertex3f(ep.x + rx * sz * 1.6, cy + sz * 1.8, ep.z + rz * sz * 1.6)
                gl.glVertex3f(ep.x - rx * sz * 1.6, cy + sz * 1.8, ep.z - rz * sz * 1.6)
                gl.glColor4f(c1[0], c1[1], c1[2], 0.92 * fade)
                gl.glVertex3f(ep.x - rx * sz * 0.72, cy - sz * 0.65, ep.z - rz * sz * 0.72)
                gl.glVertex3f(ep.x + rx * sz * 0.72, cy - sz * 0.65, ep.z + rz * sz * 0.72)
                gl.glVertex3f(ep.x + rx * sz * 0.72, cy + sz * 0.80, ep.z + rz * sz * 0.72)
                gl.glVertex3f(ep.x - rx * sz * 0.72, cy + sz * 0.80, ep.z - rz * sz * 0.72)
                gl.glEnd()
            elif ep.kind in ("blood_vortex", "ribbon_vortex"):
                gl.glLineWidth(2.6)
                for band in range(3):
                    gl.glBegin(GL_LINE_STRIP)
                    for k in range(18):
                        tk = k / 17.0
                        a = tk * math.tau * 1.35 + ep.phase * 1.6 + band * 2.094
                        rad = ep.scale * (0.45 + 0.78 * tk)
                        py = ep.y + (0.12 + 1.45 * tk if ep.kind == "blood_vortex" else 0.35 * math.sin(tk * math.tau + band))
                        gl.glColor4f(c1[0] if band == 0 else c2[0], c1[1] if band == 0 else c2[1], c1[2] if band == 0 else c2[2], 0.82 * fade * math.sin(tk * math.pi))
                        gl.glVertex3f(ep.x + math.cos(a) * rad, py, ep.z + math.sin(a) * rad)
                    gl.glEnd()

        # 11. Tumbling Dark-Crimson Gothic Rose Petals
        gl.glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        gl.glBegin(GL_QUADS)
        for pt in self.arena.petals:
            px, py, pz = pt[0], pt[1], pt[2]
            ca, sa = math.cos(pt[6]), math.sin(pt[6])
            sz = 0.085
            pt_c = getattr(self.arena, 'stage_spec', {}).get('weather', {}).get('petal_color', (0.74, 0.11, 0.20))
            gl.glColor4f(pt_c[0], pt_c[1], pt_c[2], 0.88)
            gl.glVertex3f(px - rx * sz * ca, py + sz * 0.5 * sa, pz - rz * sz * ca)
            gl.glVertex3f(px + rx * sz * 0.35 * sa, py + sz * 0.6 * ca, pz + rz * sz * 0.35 * sa)
            gl.glVertex3f(px + rx * sz * ca, py - sz * 0.5 * sa, pz + rz * sz * ca)
            gl.glVertex3f(px - rx * sz * 0.35 * sa, py - sz * 0.6 * ca, pz - rz * sz * 0.35 * sa)
        gl.glEnd()

        gl.glDepthMask(1)
        gl.glDisable(GL_BLEND)

    def _draw_cinematic_post_fx(self, camera, super_flash):
        """Ultra-fast GL 1.1 screen-edge atmospheric vignette + animated Heavy Rain / Uncharted 2 widescreen bars."""
        gl = self.gl
        self._begin_ortho()
        gl.glDisable(GL_DEPTH_TEST)
        gl.glDepthMask(0)
        gl.glDisable(GL_LIGHTING)
        gl.glDisable(GL_FOG)
        gl.glDisable(GL_CULL_FACE)
        gl.glDisable(GL_TEXTURE_2D)
        gl.glEnable(GL_BLEND)
        gl.glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        W, H = float(self.width), float(self.height)
        # Perimeter vignette ring (0% overdraw in center, subtle deep midnight-indigo lens falloff at edges!)
        art = (getattr(self.arena, "stage_spec", None) or {}).get("art") or {}
        acc = art.get("accent_f", (0.6, 0.3, 0.5))
        shd = art.get("shadow_tint", (0.03, 0.02, 0.06))
        va = 0.74 if super_flash else art.get("vignette", 0.6)
        vc_r, vc_g, vc_b = (0.08, 0.0, 0.03) if super_flash else shd
        ix0, ix1 = W * 0.10, W * 0.90
        iy0, iy1 = H * 0.10, H * 0.90
        gl.glBegin(GL_QUADS)
        for (ox0, oy0, ox1, oy1, nx0, ny0, nx1, ny1) in (
            (0.0, 0.0, W, 0.0, ix1, iy0, ix0, iy0),   # Top edge
            (W, 0.0, W, H, ix1, iy1, ix1, iy0),       # Right edge
            (W, H, 0.0, H, ix0, iy1, ix1, iy1),       # Bottom edge
            (0.0, H, 0.0, 0.0, ix0, iy0, ix0, iy1),   # Left edge
        ):
            gl.glColor4f(vc_r, vc_g, vc_b, va)
            gl.glVertex2f(ox0, oy0)
            gl.glVertex2f(ox1, oy1)
            gl.glColor4f(vc_r, vc_g, vc_b, 0.0)
            gl.glVertex2f(nx0, ny0)
            gl.glVertex2f(nx1, ny1)
        gl.glEnd()

        # Stage-accent split-tone: cold desaturated top, accent-coloured bloom haze rising from the floor
        # (two gradient quads, no extra textures)
        gl.glBegin(GL_QUADS)
        gl.glColor4f(0.04, 0.10, 0.22, 0.12); gl.glVertex2f(0.0, 0.0); gl.glVertex2f(W, 0.0)
        gl.glColor4f(0.04, 0.10, 0.22, 0.0);  gl.glVertex2f(W, H * 0.45); gl.glVertex2f(0.0, H * 0.45)
        gl.glColor4f(acc[0], acc[1], acc[2], 0.0);   gl.glVertex2f(0.0, H * 0.62); gl.glVertex2f(W, H * 0.62)
        gl.glColor4f(acc[0], acc[1], acc[2], 0.085); gl.glVertex2f(W, H); gl.glVertex2f(0.0, H)
        gl.glEnd()

        # Smooth animated widescreen cinematic letterbox bars during Intro / Last Rites / KO Slow-Mo
        lb = getattr(camera, "letterbox", 0.0)
        if lb > 0.002:
            bar_h = H * lb
            gl.glColor4f(0.02, 0.015, 0.035, 0.94)
            gl.glBegin(GL_QUADS)
            gl.glVertex2f(0.0, 0.0); gl.glVertex2f(W, 0.0); gl.glVertex2f(W, bar_h); gl.glVertex2f(0.0, bar_h)
            gl.glVertex2f(0.0, H - bar_h); gl.glVertex2f(W, H - bar_h); gl.glVertex2f(W, H); gl.glVertex2f(0.0, H)
            gl.glEnd()

        gl.glDisable(GL_BLEND)
        gl.glDepthMask(1)
        gl.glEnable(GL_DEPTH_TEST)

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
