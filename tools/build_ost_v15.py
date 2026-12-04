"""v0.00.0.15 OST additions: the three fighter themes engine/audio.py already references.

  python tools/build_ost_v15.py [umbral_dance willow_hex vigil_of_embers] [--quick]

  UMBRAL DANCE    150 BPM  acid hard techno, F phrygian-flavoured progression (Zaelith's stage / theme)
  WILLOW HEX      134 BPM  industrial trance, gated super-saw + choir break (Marazel)
  VIGIL OF EMBERS 140 BPM  dark synthwave, octave-arp bass + gated snare (Caelithe)

Same studio, arranger and master chain as tools/build_ost_hypno.py (kick-grid side-chaining, section dynamics,
risers, seamless loop) plus a 'studio finish' stage that is new in this release:
  * mono bass: the side channel is high-passed at 150 Hz so the low end is phase-coherent on any speaker/headphone,
  * sub guard: 24 dB/oct infrasonic cut at 28 Hz so the limiter does not waste headroom on inaudible energy,
  * air: a gentle 10 kHz shelf on the side channel only for width without harshness,
  * loudness re-match to about -11 dB RMS and a limiter ceiling of 0.89 (-1.0 dBFS sample peak).
Deterministic (seeded).
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ost_hypno as hy  # noqa: E402
import build_ost_dark as bd  # noqa: E402

SR = bd.SR
NEW = {
    "umbral_dance": dict(file="ost_battle_umbral_dance.ogg", title="UMBRAL DANCE (150 BPM)", bpm=150, root=29,
                         prog=[0, 0, 1, -2, 0, 0, 3, 1], style="acid", seed=701, replaces=""),
    "willow_hex": dict(file="ost_battle_willow_hex.ogg", title="WILLOW HEX (134 BPM)", bpm=134, root=35,
                       prog=[0, -2, -4, -5, 0, -2, 3, -4], style="trance", seed=702, replaces=""),
    "vigil_of_embers": dict(file="ost_battle_vigil_of_embers.ogg", title="VIGIL OF EMBERS (140 BPM)", bpm=140, root=31,
                            prog=[0, -4, 3, -2, 0, -4, -7, -2], style="wave", seed=703, replaces=""),
}
hy.TRACKS.update(NEW)


def studio_finish(y):
    y = y.astype(np.float64)
    m, s = (y[:, 0] + y[:, 1]) * 0.5, (y[:, 0] - y[:, 1]) * 0.5
    s = signal.sosfilt(signal.butter(4, 150.0, "hp", fs=SR, output="sos"), s)
    air = signal.sosfilt(signal.butter(2, 10000.0, "hp", fs=SR, output="sos"), s)
    s = s + 0.25 * air
    out = np.stack([m + s, m - s], 1)
    sub = signal.butter(4, 28.0, "hp", fs=SR, output="sos")
    out = np.stack([signal.sosfilt(sub, out[:, 0]), signal.sosfilt(sub, out[:, 1])], 1)
    # loudness re-match (the M/S + sub cleanup frees headroom) and ceiling at 0.89 (-1.0 dBFS sample peak)
    out = out.astype(np.float32)
    for _ in range(2):
        g = 10 ** ((-11.0 - bd.rms_db(out)) / 20.0)
        out = bd.limiter(out * g, 0.89)
    return out.astype(np.float32)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    quick = "--quick" in sys.argv
    keys = [a for a in args if a in NEW] or list(NEW)
    man_p = hy.AUDIO / ".remaster.json"
    man = json.loads(man_p.read_text()) if man_p.exists() else {}
    for k in keys:
        y, cfg = hy.build(k, quick)
        y = studio_finish(y)
        path = hy.AUDIO / (("_quick_" + cfg["file"]) if quick else cfg["file"])
        bd.write_ogg(path, y, 0.62)
        if not quick:
            man[cfg["file"]] = hashlib.sha1(path.read_bytes()).hexdigest()
            man_p.write_text(json.dumps(man, indent=1, sort_keys=True))
        print("built", path.name, f"{len(y) / SR:.1f}s", f"rms {bd.rms_db(y):.1f} dB", f"peak {20 * math.log10(float(np.abs(y).max())):.2f} dB",
              f"{path.stat().st_size / 1e6:.2f} MB", flush=True)
