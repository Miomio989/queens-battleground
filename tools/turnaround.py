"""Dev tool: render a multi-angle turnaround sheet (front / 3-4 / side / upper-body close-up) of one or more fighters
with the exact in-game OpenGL 1.1 CPU rasteriser.  Not a shipped preview; output goes to a scratch path.

    python tools/turnaround.py nyx /tmp/out/{c}_sheet.jpg
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from PIL import Image  # noqa: E402
from engine.mesh import RiggedModel  # noqa: E402
from engine.roster import ROSTER  # noqa: E402
from tools.render_previews import render_model_gl11_sw  # noqa: E402


def sheet(cid, out, pose=None, size=560):
    m = RiggedModel(str(ROOT / "data" / "models" / f"{cid}_lod0.qbm"))
    acc = tuple(c / 255.0 for c in ROSTER[cid]["color"])
    views = [
        dict(yaw_deg=0.0),
        dict(yaw_deg=38.0),
        dict(yaw_deg=90.0),
        dict(yaw_deg=18.0, eye=(0.0, 1.38, 1.05), target=(0.0, 1.30, 0.0), fov=34.0),
    ]
    ims = [render_model_gl11_sw(m, size, size, accent=acc, pose=pose, **v) for v in views]
    sh = Image.new("RGB", (size * len(ims), size))
    for i, im in enumerate(ims):
        sh.paste(im, (i * size, 0))
    sh.save(out, quality=88)


if __name__ == "__main__":
    for cid in sys.argv[1].split(","):
        sheet(cid, sys.argv[2].replace("{c}", cid))
