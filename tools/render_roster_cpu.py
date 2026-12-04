"""Render T-pose previews and HUD portraits with the CPU OpenGL 1.1 rasteriser (no GPU / display needed).

    python tools/render_roster_cpu.py [id,id,...] [--portraits] [--no-tpose]

* visuals-preview/<id>_tpose.jpg  - one front T-pose view, textured and lit like in game
* data/ui/portrait_<id>.png       - 256 px head-and-shoulders crop (only with --portraits)
Same renderer as tools/render_previews.py, so the output is consistent with the existing previews.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from engine.mesh import RiggedModel  # noqa: E402
from engine.roster import CHARACTER_IDS, ROSTER  # noqa: E402
from tools.render_previews import render_model_gl11_sw  # noqa: E402


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ids = args[0].split(",") if args else list(CHARACTER_IDS)
    for cid in ids:
        m = RiggedModel(str(ROOT / "data" / "models" / f"{cid}_lod0.qbm"))
        acc = tuple(c / 255.0 for c in ROSTER[cid]["color"])
        if "--no-tpose" not in sys.argv:
            im = render_model_gl11_sw(m, 960, 960, accent=acc)
            out = ROOT / "visuals-preview" / f"{cid}_tpose.jpg"
            im.save(out, quality=93, subsampling=0, optimize=True)
            print("tpose", out.name, out.stat().st_size)
        if "--portraits" in sys.argv:
            im = render_model_gl11_sw(m, 512, 512, accent=acc, yaw_deg=8.0, eye=(0.0, 1.57, 0.95), target=(0.0, 1.50, 0.0), fov=27.0)
            out = ROOT / "data" / "ui" / f"portrait_{cid}.png"
            im.resize((256, 256)).save(out, optimize=True)
            print("portrait", out.name, out.stat().st_size)


if __name__ == "__main__":
    main()
