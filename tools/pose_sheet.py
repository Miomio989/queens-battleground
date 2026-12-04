"""Developer tool: render in-game animation contact sheets (real OpenGL renderer, not retouched).

    xvfb-run -a python tools/pose_sheet.py OUT.png CHARACTER STATE [STATE ...] [--frames=N] [--view=front|side]

Each STATE gets one row of N evenly spaced animation phases (0..1), so choreography can be
reviewed frame-by-frame (anticipation -> strike -> follow-through -> recovery).
Output is never stored in visuals-preview (that folder is reserved for T-pose / stage renders).
"""
import ctypes
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from PIL import Image  # noqa: E402


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = {a.split("=")[0]: (a.split("=")[1] if "=" in a else "1") for a in argv if a.startswith("--")}
    out_path, cid, states = args[0], args[1], args[2:]
    n_frames = int(flags.get("--frames", 6))
    view = flags.get("--view", "front")
    import pygame
    from engine.combat import CombatEngine
    from engine.math3d import Camera3D, mat4_to_gl_colmajor
    from engine.mesh import load_character_models
    from engine.arena import Arena3D
    from engine.renderer_gl import (OpenGLRenderer, GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_MODELVIEW,
                                    GL_PROJECTION, GL_RGBA, GL_UNSIGNED_BYTE, GL_FOG)
    random.seed(7)
    pygame.init()
    cw, ch = 400, 520
    model, _, sword = load_character_models()
    arena = Arena3D()
    combat = CombatEngine()
    renderer = OpenGLRenderer(cw, ch, model, sword, arena)
    gl = renderer.gl
    gl.glClearColor(0.16, 0.15, 0.20, 1.0)
    gl.glDisable(GL_FOG)
    camera = Camera3D()
    f = combat.p1
    f.set_character(cid)
    f.palette_idx = 0
    f.x = f.z = 0.0
    f.y = 0.0
    f.yaw = f.prev_yaw = 0.0
    sheet = Image.new("RGB", (cw * n_frames, ch * len(states)))
    for row, st in enumerate(states):
        f.set_character(cid)
        total = (f.moves[st]["startup"] + f.moves[st]["active"] + f.moves[st]["recovery"]) if st in f.moves else 40
        for col in range(n_frames):
            norm = col / float(max(1, n_frames - 1)) * 0.999
            f.state = st
            f.state_total = total
            f.state_frames = int(norm * total)
            camera.eye = [4.6, 1.25, 0.2] if view == "side" else [2.2, 1.2, 3.1]
            camera.target = [0.0, 0.88, 0.2]
            camera.fov = 44.0
            camera.update_matrices(cw, ch)
            renderer.cam_eye = tuple(camera.eye)
            for _ in range(2):
                gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
                gl.glMatrixMode(GL_PROJECTION)
                gl.glLoadMatrixf((ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.proj_mat)))
                gl.glMatrixMode(GL_MODELVIEW)
                gl.glLoadMatrixf((ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.view_mat)))
                renderer._draw_fighter_3d(f, False, 1.0 + col, 0.5)
            gl.glFinish()
            pixels = (ctypes.c_ubyte * (cw * ch * 4))()
            gl.glReadPixels.argtypes = [ctypes.c_int] * 4 + [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
            gl.glReadPixels(0, 0, cw, ch, GL_RGBA, GL_UNSIGNED_BYTE, pixels)
            im = Image.frombytes("RGBA", (cw, ch), bytes(pixels)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB")
            sheet.paste(im, (col * cw, row * ch))
    sheet.save(out_path)
    print("saved", out_path, sheet.size)
    pygame.quit()


if __name__ == "__main__":
    main(sys.argv[1:])
