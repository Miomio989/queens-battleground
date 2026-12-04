"""Dev tool: CPU-rendered contact sheet of IK-solved combat choreography (no GPU / display needed).

    python tools/move_sheet.py OUT.jpg CHARACTER MOVE [MOVE ...] [--frames=6]
One row per move, N evenly spaced phases from anticipation to recovery, three-quarter view, fixed camera.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from PIL import Image  # noqa: E402
from engine.combat import MOVES  # noqa: E402
from engine.combat_style import StyleLibrary  # noqa: E402
from engine.mesh import RiggedModel  # noqa: E402
from engine.roster import ROSTER, build_moves  # noqa: E402
from tools.render_previews import render_model_gl11_sw  # noqa: E402


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = dict(a[2:].split("=") for a in argv if a.startswith("--") and "=" in a)
    out, cid, moves = args[0], args[1], args[2:]
    n = int(flags.get("frames", 6))
    size = int(flags.get("size", 380))
    model = RiggedModel(str(ROOT / "data" / "models" / f"{cid}_lod0.qbm"))
    mv = build_moves(MOVES, cid)
    lib = StyleLibrary(cid)
    acc = tuple(c / 255.0 for c in ROSTER[cid]["color"])
    sheet = Image.new("RGB", (size * n, size * len(moves)))
    for r, m in enumerate(moves):
        md = mv[m]
        total = md["startup"] + md["active"] + md["recovery"]
        for c in range(n):
            fr = c / float(n - 1) * total
            pose, off = lib.move_pose(m, md, fr)
            im = render_model_gl11_sw(model, size, size, accent=acc, pose=pose, root_offset=off, yaw_deg=0.0,
                                      eye=(1.9, 1.2, 2.6), target=(0.0, 0.9, 0.25), fov=40.0)
            sheet.paste(im, (c * size, r * size))
    sheet.save(out, quality=86)


if __name__ == "__main__":
    main(sys.argv[1:])
