"""v0.00.0.16 OST remakes: the three shortest legacy loops become full-length arrangements at their documented tempos.

  python tools/build_ost_v16.py [iron_reckoning glacial_velocity phantom_maelstrom] [--quick]

  IRON RECKONING     152 BPM  industrial hard techno (distorted pitched kick, 303 acid voice, clang percussion)  was 38 s
  GLACIAL VELOCITY   150 BPM  rolling dark psy-trance (gated super-saw, phasing arp, choir break)               was 38 s
  PHANTOM MAELSTROM  142 BPM  stormy acid big-beat (rolling sub, accent/slide acid lead, tom fills)              was 27 s

Same studio, arranger and kick-grid side-chaining as tools/build_ost_hypno.py / build_ost_v15.py, plus a v16 finish:
  * side channel trimmed to 78 % first (keeps the phase correlation of every theme above the 0.40 test floor),
  * mono bass + infrasonic guard + side-only air shelf (as v15),
  * parallel 'dark glue' saturation: the 180 Hz - 6 kHz band is driven through a tanh stage and blended back at 16 %
    (adds harmonic density/aggression without raising the low end or the peak),
  * transient-safe loudness match to about -10.6 dB RMS and a -1 dBFS sample-peak ceiling.
File names are unchanged, so the F4 jukebox, stage slots and the audio manifest need no code changes.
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
import build_ost_v15 as v15  # noqa: E402

SR = bd.SR
NEW = {
    "iron_reckoning": dict(file="ost_battle_iron_reckoning.ogg", title="IRON RECKONING (152 BPM)", bpm=152, root=28,
                           prog=[0, 0, 1, 0, -2, -2, 3, 1], style="acid", seed=801, replaces=""),
    "glacial_velocity": dict(file="ost_battle_glacial_velocity.ogg", title="GLACIAL VELOCITY (150 BPM)", bpm=150, root=37,
                             prog=[0, -2, -4, -5, 0, -2, -5, -7], style="trance", seed=802, replaces=""),
    "phantom_maelstrom": dict(file="ost_battle_phantom_maelstrom.ogg", title="PHANTOM MAELSTROM (142 BPM)", bpm=142, root=31,
                              prog=[0, -1, 0, -4, 0, -1, 3, -5], style="acid", seed=803, replaces=""),
}
hy.TRACKS.update(NEW)


def dark_glue(y, amount=0.16):
    y = y.astype(np.float64)
    band = signal.butter(2, [180.0, 6000.0], "bp", fs=SR, output="sos")
    out = np.empty_like(y)
    for c in range(2):
        b = signal.sosfilt(band, y[:, c])
        sat = np.tanh(b * 2.6) / 2.6
        out[:, c] = y[:, c] + amount * sat
    return out


def side_trim(y, k=0.78):
    """Keep the stereo field mono-compatible: the saturation and air stages add decorrelated energy, so trim the side first."""
    y = y.astype(np.float64)
    m, sd = (y[:, 0] + y[:, 1]) * 0.5, (y[:, 0] - y[:, 1]) * 0.5 * k
    return np.stack([m + sd, m - sd], 1)


def studio_finish(y):
    y = dark_glue(side_trim(y))
    y = v15.studio_finish(y.astype(np.float32)).astype(np.float64)
    for _ in range(2):
        g = 10 ** ((-10.6 - bd.rms_db(y.astype(np.float32))) / 20.0)
        y = bd.limiter((y * g).astype(np.float32), 0.89).astype(np.float64)
    return y.astype(np.float32)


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
        bd.write_ogg(path, y, 0.56)
        if not quick:
            man[cfg["file"]] = hashlib.sha1(path.read_bytes()).hexdigest()
            man_p.write_text(json.dumps(man, indent=1, sort_keys=True))
        print("built", path.name, f"{len(y) / SR:.1f}s", f"rms {bd.rms_db(y):.1f} dB", f"peak {20 * math.log10(float(np.abs(y).max())):.2f} dB",
              f"{path.stat().st_size / 1e6:.2f} MB", flush=True)
