"""v0.00.0.17 OST remaster: one production-style mastering chain for every track in data/audio (23 files).

    python tools/master_ost_v17.py [file_stem ...] [--force] [--dry]

Why a post chain instead of re-rendering: the arrangements (tools/build_ost*.py) are unchanged, so every title,
tempo, stage slot and jukebox entry stays valid; what changes is the *sound* - the legacy tracks were mastered with
several slightly different chains (v4 / dark / v15 / v16), so the loudness, punch and width of the OST was uneven.

Chain (processed in float32, 3 s of the loop wrapped on both sides so the loop seam is rebuilt exactly):
  1. 28 Hz infrasonic guard (4th order)
  2. 3-band zero-phase LR4-style split  (low < 120 Hz | mid 120 Hz - 3.6 kHz | high > 3.6 kHz)
  3. LOW   : tanh bass-harmonic enrichment (drive 1.7, blended 20 %), summed to mono below 120 Hz
     MID   : parallel 'dark glue' saturation (tanh, 11 %) + 800 Hz - 3 kHz presence lift (+0.7 dB)
     HIGH  : side channel +1.2 dB with slow 'width breathing' (+-14 %, whole cycles per loop so it stays seamless)
  4. Kick-keyed sidechain pump: the track's own sub band drives a fast envelope follower that ducks mid+high
     by up to 2.0 dB (5 ms attack / 130 ms release) - the hard-techno / trance 'breathing' that locks the groove
  5. 17 kHz low-pass (encoder-friendly) -> soft-clip stage (tanh knee above 0.62) -> loudness match to -10.3 dB RMS -> look-ahead limiter at -1 dBFS
Deterministic. A manifest (data/audio/.remaster_v17.json) records the SHA-1 of every output so re-running the tool
never processes a file twice (use --force to override).
"""
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from numba import njit
from scipy import ndimage as ndi
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "data" / "audio"
SR = 44100
TARGET_RMS_DB = -10.3
CEILING = 0.89
WRAP_S = 3.0
ENCODE_Q = 0.70     # libsndfile Vorbis 'compression level' (higher = smaller): keeps the OST inside the 32 MB footprint cap


# ------------------------------------------------------------------------------------------------ helpers
def _sos(kind, fc, order=2):
    return signal.butter(order, fc, kind, fs=SR, output="sos")


def _zp(sos, x):
    """Zero-phase filtering (|H|^2 of the Butterworth = Linkwitz-Riley-style complementary skirts)."""
    return signal.sosfiltfilt(sos, x, axis=0).astype(np.float32)


@njit(cache=True)
def _follow(x, att, rel):
    env = np.empty_like(x)
    e = 0.0
    for i in range(x.shape[0]):
        v = abs(x[i])
        k = att if v > e else rel
        e = k * e + (1.0 - k) * v
        env[i] = e
    return env


def rms_db(y):
    return 20.0 * math.log10(math.sqrt(float(np.mean(np.square(y, dtype=np.float64)))) + 1e-12)


def _ms(y):
    return (y[:, 0] + y[:, 1]) * 0.5, (y[:, 0] - y[:, 1]) * 0.5


def _lr(m, s):
    return np.stack([m + s, m - s], 1).astype(np.float32)


def limiter(x, ceiling=CEILING, look_ms=2.5):
    peak = np.max(np.abs(x), axis=1)
    need = np.minimum(1.0, ceiling / (peak + 1e-9))
    w = max(3, int(look_ms * SR / 1000))
    g = ndi.minimum_filter1d(need, w * 2)
    g = ndi.uniform_filter1d(g, w * 2)
    g = np.minimum(g, need)
    return (x * g[:, None]).astype(np.float32)


def soft_clip(x, knee=0.62):
    a = np.abs(x)
    over = np.maximum(a - knee, 0.0)
    return np.sign(x) * (np.minimum(a, knee) + (1.0 - knee) * np.tanh(over / (1.0 - knee)))


# ------------------------------------------------------------------------------------------------ the chain
def master(y, bpm=None):
    n = len(y)
    pad = min(int(WRAP_S * SR), n // 2)
    y = np.concatenate([y[-pad:], y, y[:pad]], 0).astype(np.float32)

    y = _zp(_sos("hp", 28.0, 2), y)                                  # 4th-order effective
    low = _zp(_sos("lp", 120.0, 2), y)
    hi = _zp(_sos("hp", 3600.0, 2), y)
    mid = y - low - hi

    # LOW: bass-harmonic enrichment, then mono
    lm = low.mean(1)
    lm = lm + 0.20 * (np.tanh(lm * 1.7) / 1.7 - lm)
    low = np.stack([lm, lm], 1).astype(np.float32)

    # MID: dark parallel glue + a little more side
    glued = mid + 0.11 * (np.tanh(mid * 2.6) / 2.6 - mid)
    gm, gs = _ms(glued)
    mid = _lr(gm, gs * 1.0)
    mid = mid + 0.16 * _zp(_sos("bp", (800.0, 3000.0), 1), mid)         # vocal-range presence so the lead synths cut through

    # HIGH: wide, with slow breathing (whole cycles over the original loop length => seamless)
    hm, hs = _ms(hi)
    beats = n / SR * (bpm or 140.0) / 60.0
    cycles = max(1, int(round(beats / 32.0)))                       # one breath per ~8 bars
    t = (np.arange(len(hi)) - pad) / float(n)
    breath = 1.0 + 0.14 * np.sin(2.0 * math.pi * cycles * t)
    hi = _lr(hm, hs * 1.14 * breath)
    hi = hi + 0.14 * _zp(_sos("bp", (3600.0, 8000.0), 1), hi) + 0.12 * _zp(_sos("hp", 8000.0, 1), hi)           # presence / bite of hats, claps and lead edges + a touch of air

    # kick-keyed sidechain pump on mid + high
    key = _follow(low[:, 0].astype(np.float64), math.exp(-1.0 / (0.005 * SR)), math.exp(-1.0 / (0.130 * SR)))
    ref = float(np.percentile(key[pad:-pad], 95.0)) + 1e-9
    duck = 1.0 - (1.0 - 10 ** (-2.0 / 20.0)) * np.clip(key / ref, 0.0, 1.0) ** 1.4
    duck = duck.astype(np.float32)[:, None]
    out = low + (mid + hi) * duck

    out = _zp(_sos("lp", 17000.0, 2), out)                          # nothing musical lives above 17 kHz; saves ~12 % bitrate
    out = out[pad:pad + n]
    out = soft_clip(out)
    for _ in range(2):
        g = 10 ** ((TARGET_RMS_DB - rms_db(out)) / 20.0)
        out = limiter((out * g).astype(np.float32))
    return out.astype(np.float32)


def _bpm_of(stem):
    txt = (ROOT / "engine" / "audio.py").read_text(encoding="utf-8", errors="ignore")
    key = stem.replace("ost_", "")
    i = txt.find(key)
    if i < 0:
        i = txt.find(stem)
    if i >= 0:
        m = re.search(r"(\d{2,3}) BPM", txt[i:i + 400])
        if m:
            return float(m.group(1))
    return None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force, dry = "--force" in sys.argv, "--dry" in sys.argv
    files = sorted(AUDIO.glob("ost_*.ogg"))
    if args:
        files = [f for f in files if any(a in f.stem for a in args)]
    man_p = AUDIO / ".remaster_v17.json"
    man = json.loads(man_p.read_text()) if man_p.exists() else {}
    for p in files:
        sha = hashlib.sha1(p.read_bytes()).hexdigest()
        if man.get(p.name) == sha and not force:
            print("skip (already v17)", p.name)
            continue
        y, sr = sf.read(str(p), dtype="float32", always_2d=True)
        assert sr == SR and y.shape[1] == 2, p.name
        before = rms_db(y)
        out = master(y, _bpm_of(p.stem))
        if dry:
            print("dry", p.name, f"{before:.1f} -> {rms_db(out):.1f} dB")
            continue
        q = ENCODE_Q
        data = np.ascontiguousarray(np.clip(out, -0.995, 0.995), dtype=np.float32)
        with sf.SoundFile(str(p), mode="w", samplerate=SR, channels=2, format="OGG", subtype="VORBIS", compression_level=q) as f:
            for i in range(0, len(data), 32768):
                f.write(data[i:i + 32768])
        man[p.name] = hashlib.sha1(p.read_bytes()).hexdigest()
        man_p.write_text(json.dumps(man, indent=1, sort_keys=True))
        print("mastered", p.name, f"{len(y) / SR:.1f}s", f"rms {before:.1f} -> {rms_db(out):.1f} dB",
              f"peak {20 * math.log10(float(np.abs(out).max())):.2f} dB", f"{p.stat().st_size / 1e6:.2f} MB", flush=True)


if __name__ == "__main__":
    main()
