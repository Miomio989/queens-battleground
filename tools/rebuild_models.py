"""Rebuild the QBM meshes (LOD0/LOD1) of every fighter WITHOUT regenerating the texture set.

    python tools/rebuild_models.py [mireille,nyx,...]
Textures stay exactly as authored (tools/char_textures.py + build_dark_* grade); only geometry is re-sculpted.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import build_characters as bc  # noqa: E402

bc.generate_character_textures = lambda *a, **k: None

if __name__ == "__main__":
    ids = sys.argv[1].split(",") if len(sys.argv) > 1 else ["mireille", "lisette", "isolde", "akane", "seraphine", "nyx", "vesper"]
    for cid in ids:
        bc.build_character_qbm(cid)
