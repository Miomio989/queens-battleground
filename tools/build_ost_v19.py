"""v0.00.0.19 OST: two new full-length battle themes for the 'dark, energetic, hypnotic' direction.

  python tools/build_ost_v19.py [--quick]

* VOIDBREAKER (152 BPM, hard dark trance): driving rolling-bass trance - 'trance' style of the hypno studio (gated
  supersaw chords with a 16th gate, offbeat bass, big risers/impacts), Phrygian-flavoured minor progression in E with a
  descending bVI-bVII-i turn-around.
* NEON REQUIEM (118 BPM, dark synthwave / outrun): 'wave' style (arpeggiated analog voices, gated snare + reverb
  tail, side-chained pad, 80s toms), A minor i-VI-III-VII progression.
Both are rendered straight through the v17 master chain (tools/master_ost_v17.master), so they are a single lossy
generation like the rest of the album.  Deterministic (seeded).
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ost_hypno as hy  # noqa: E402
import build_ost_dark as bd  # noqa: E402
import master_ost_v17 as m17  # noqa: E402

NEW = {
    "voidbreaker": dict(file="ost_battle_voidbreaker.ogg", title="VOIDBREAKER (152 BPM)", bpm=152, root=28,
                        prog=[0, 0, -4, -2, 0, 0, -4, -5], style="trance", seed=1919, replaces=""),
    "neon_requiem": dict(file="ost_battle_neon_requiem.ogg", title="NEON REQUIEM (118 BPM)", bpm=118, root=33,
                         prog=[0, -4, -9, -5, 0, -4, -9, -7], style="wave", seed=1920, replaces=""),
}
hy.TRACKS.update(NEW)

if __name__ == "__main__":
    quick = "--quick" in sys.argv
    for k, cfg in NEW.items():
        y, cfg = hy.build(k, quick)
        y = m17.master(y.astype(np.float32), cfg["bpm"])
        path = hy.AUDIO / ((("_quick_") if quick else "") + cfg["file"])
        bd.write_ogg(path, y, 0.56)
        if not quick:
            mp = hy.AUDIO / ".remaster_v17.json"
            man = json.loads(mp.read_text()) if mp.exists() else {}
            man[cfg["file"]] = hashlib.sha1(path.read_bytes()).hexdigest()   # already mastered with the v17 chain
            mp.write_text(json.dumps(man, indent=1, sort_keys=True))
        print("built", path.name, f"{len(y) / bd.SR:.1f}s", f"rms {m17.rms_db(y):.1f} dB",
              f"peak {20 * math.log10(float(np.abs(y).max())):.2f} dB", f"{path.stat().st_size / 1e6:.2f} MB", flush=True)
