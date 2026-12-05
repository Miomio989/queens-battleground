"""v0.00.0.20 OST: full-length remakes of the two oldest, shortest loops (same file names / jukebox keys).

  python tools/build_ost_v20.py [--quick]

* NEON GUILLOTINE  (146 BPM, dark acid-industrial hard techno): was a 39 s loop from the very first synth; rebuilt with the
  hypno studio's 'acid' style - distorted pitched kick, 303 acid phrases with accents and slides, rolling off-beat sub,
  clang percussion, risers and impacts - in C with a Phrygian bII turn (i - bII - i - bVII - bII - bVI).
* OBSIDIAN PROTOCOL (new, 162 BPM, driving dark hard techno): 'acid' style in G with a Phrygian bII lift - the fastest and
  hardest battle theme of the album (pitched distorted kick, relentless 303 phrases, clang percussion, tom fills).
* SOVEREIGN OVERDRIVE (156 BPM, hard dark trance, the Match-Point / final-round theme): was a 49 s loop; rebuilt with the
  'trance' style - gated supersaw stabs on a 16th gate, driving bass, big risers and impacts - in E Phrygian-minor.
Both go straight through the v17 master chain (tools/master_ost_v17.master): one lossy generation, -10.3 dB RMS,
-1 dBFS peak, seamless loop wrap.  Deterministic (seeded).  The old files are replaced in place.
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

REMAKE = {
    "neon_guillotine": dict(file="ost_battle_neon_guillotine.ogg", title="NEON GUILLOTINE (146 BPM)", bpm=146, root=36,
                            prog=[0, 0, 1, 0, -2, -2, 1, -4], style="acid", seed=2020, replaces=""),
    "sovereign_overdrive": dict(file="ost_battle_climax.ogg", title="SOVEREIGN OVERDRIVE (156 BPM)", bpm=156, root=28,
                                prog=[0, 1, 0, -4, 0, 1, -2, -4], style="trance", seed=2021, replaces=""),
}
NEW = {
    "obsidian_protocol": dict(file="ost_battle_obsidian_protocol.ogg", title="OBSIDIAN PROTOCOL (162 BPM)", bpm=162, root=31,
                              prog=[0, 0, 1, 0, 0, -2, 1, -5], style="acid", seed=2022, replaces=""),
}
hy.TRACKS.update(REMAKE)
hy.TRACKS.update(NEW)

if __name__ == "__main__":
    quick = "--quick" in sys.argv
    for k, cfg in {**REMAKE, **NEW}.items():
        y, cfg = hy.build(k, quick)
        y = m17.master(y.astype(np.float32), cfg["bpm"])
        path = hy.AUDIO / (("_quick_" if quick else "") + cfg["file"])
        bd.write_ogg(path, y, 0.56)
        if not quick:
            mp = hy.AUDIO / ".remaster_v17.json"
            man = json.loads(mp.read_text()) if mp.exists() else {}
            man[cfg["file"]] = hashlib.sha1(path.read_bytes()).hexdigest()   # already mastered with the v17 chain
            mp.write_text(json.dumps(man, indent=1, sort_keys=True))
        print("built", path.name, f"{len(y) / bd.SR:.1f}s", f"rms {m17.rms_db(y):.1f} dB",
              f"peak {20 * math.log10(float(np.abs(y).max())):.2f} dB", f"{path.stat().st_size / 1e6:.2f} MB", flush=True)
