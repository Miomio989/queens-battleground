"""v0.00.0.18 OST: NULL SIGNAL (148 BPM) - dark industrial hard techno, new full-length battle theme.

  python tools/build_ost_v18.py [--quick]

Same studio / arranger as tools/build_ost_hypno.py (distorted pitched kick, 303-style resonant acid voice with accents and
slides, rolling off-beat sub, clang percussion, tom fills, kick-keyed side-chaining), phrygian progression in D with
semitone-up tension chords.  The rendering goes straight through the v17 master chain (tools/master_ost_v17.master:
3-band zero-phase split, mono bass harmonics, dark glue, presence, kick-keyed pump, soft clip, -10.3 dB RMS / -1 dBFS)
so the new track is a single lossy generation, like the rest of the album.  Deterministic (seeded).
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
    "null_signal": dict(file="ost_battle_null_signal.ogg", title="NULL SIGNAL (148 BPM)", bpm=148, root=26,
                        prog=[0, 0, 1, 0, -2, 0, 3, 1], style="acid", seed=1818, replaces=""),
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
