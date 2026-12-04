"""Developer tool: capture in-game CPU-vs-CPU frames from the real OpenGL renderer.

    xvfb-run -a python tools/capture_match.py OUT_PREFIX P1 P2 [--stage=ID] [--frames=240,420] [--seed=3]
Output is for review only and is never written to visuals-preview.
"""
import ctypes
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = {a.split("=")[0]: a.split("=")[1] for a in argv if a.startswith("--") and "=" in a}
    prefix, p1, p2 = args[0], args[1], args[2]
    frames = [int(x) for x in flags.get("--frames", "240,420").split(",")]
    random.seed(int(flags.get("--seed", 3)))
    from PIL import Image
    import pygame
    from engine.game import QueensBattlegroundApp
    from engine.renderer_gl import GL_RGBA, GL_UNSIGNED_BYTE
    app = QueensBattlegroundApp(force_res="720p", force_backend="gl", force_mute=True)
    app.ui_state["p1_char"], app.ui_state["p2_char"] = p1, p2
    app.ui_state["menu_sel"] = 1
    if "--stage" in flags:
        app.ui_state["stage"] = flags["--stage"]
    app._start_selected_mode()
    gl = app.renderer.gl
    gl.glReadPixels.argtypes = [ctypes.c_int] * 4 + [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
    gl.glReadPixels.restype = None
    w, h = app.width, app.height
    for i in range(1, max(frames) + 1):
        app.step_once(1 / 60.0)
        if i in frames:
            px = (ctypes.c_ubyte * (w * h * 4))()
            gl.glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, px)
            im = Image.frombytes("RGBA", (w, h), bytes(px)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB")
            im.save("%s_%d.png" % (prefix, i))
            print("saved", i, app.combat.p1.state, app.combat.p2.state)


if __name__ == "__main__":
    main(sys.argv[1:])
