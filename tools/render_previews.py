"""Reproducible, actual OpenGL previews (no AI or image-space retouching).

Run from repository root: python tools/render_previews.py
On a headless Linux machine: xvfb-run -a python tools/render_previews.py
Requires the same pygame/OpenGL environment as the game, plus Pillow to save PNG.
"""
import os, sys, math, ctypes, random
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame
from PIL import Image
from engine.mesh import load_character_models
from engine.arena import Arena3D
from engine.combat import CombatEngine
from engine.math3d import Camera3D, mat4_to_gl_colmajor
from engine.renderer_gl import OpenGLRenderer, GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_MODELVIEW, GL_PROJECTION, GL_LIGHT0, GL_LIGHT1, GL_POSITION, GL_FOG, GL_RGBA, GL_UNSIGNED_BYTE

random.seed(42)
pygame.init()
model, _, sword = load_character_models()
arena = Arena3D()
combat = CombatEngine()
renderer = OpenGLRenderer(1280, 720, model, sword, arena)
gl = renderer.gl
out = ROOT / 'visuals-preview'
out.mkdir(exist_ok=True)

def setup(camera):
    camera.update_matrices(renderer.width, renderer.height)
    gl.glMatrixMode(GL_PROJECTION)
    gl.glLoadMatrixf((ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.proj_mat)))
    gl.glMatrixMode(GL_MODELVIEW)
    gl.glLoadMatrixf((ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.view_mat)))
    gl.glLightfv(GL_LIGHT0, GL_POSITION, (ctypes.c_float * 4)(4.5, 9.5, 6.2, 0.0))
    gl.glLightfv(GL_LIGHT1, GL_POSITION, (ctypes.c_float * 4)(-4.0, 3.8, -7.5, 0.0))

def save(name):
    gl.glFinish.argtypes = []; gl.glFinish.restype = None; gl.glFinish()
    pixels = (ctypes.c_ubyte * (renderer.width * renderer.height * 4))()
    gl.glReadPixels.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
    gl.glReadPixels.restype = None
    gl.glReadPixels(0, 0, renderer.width, renderer.height, GL_RGBA, GL_UNSIGNED_BYTE, pixels)
    gl.glGetError.restype = ctypes.c_uint
    error = gl.glGetError()
    if error: raise RuntimeError('OpenGL error: '+hex(error))
    image = Image.frombytes('RGBA', (renderer.width, renderer.height), bytes(pixels)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert('RGB')
    path = out / name
    image.save(path, optimize=True)
    print('Rendered', path.name, image.size, path.stat().st_size, 'bytes')

camera = Camera3D()
camera.eye = [0.0, 2.3, 6.5]
camera.target = [0.0, 2.2, -4.4]
camera.fov = 56.0
combat.time_now = 2.0
for _ in range(2):
    gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    renderer._draw_sky_backdrop(camera, False)
    setup(camera)
    renderer._draw_arena_3d(combat.time_now)
    renderer._draw_vfx_3d(combat, [], camera)
save('saint_veronikas_belfry.png')

renderer.resize(960, 960)
gl.glClearColor(0.102, 0.106, 0.122, 1.0)
gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
verts = [v for p in model.parts for v in p.pos]
ymin, ymax = min(v[1] for v in verts), max(v[1] for v in verts)
xmin, xmax = min(v[0] for v in verts), max(v[0] for v in verts)
center = (ymin + ymax) * .5
camera.eye = [0.0, center, max(ymax-ymin, xmax-xmin) / (2 * math.tan(math.radians(31/2))) * 1.13]
camera.target = [0.0, center, 0.0]
camera.fov = 31.0
setup(camera)
gl.glDisable(GL_FOG)
fighter = combat.p1
fighter.x, fighter.y, fighter.z = model.bind_heads[0]
fighter.yaw = fighter.prev_yaw = 0.0
class ReferencePose:
    def evaluate(self, *args, **kwargs): return {}, (0, 0, 0)
fighter.animator = ReferencePose()
sword.tris = []  # Asset inspection view: exactly one textured T-pose, no weapon overlay.
renderer._draw_fighter_3d(fighter, False, 0.0, 0.0)
save('mireille_tpose.png')
pygame.quit()
