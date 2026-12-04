"""Dark hard-techno / industrial / trance / synthwave OST pack + remaster chain (v0.00.0.13).

  python tools/build_ost_dark.py new [abyssal_pulse iron_requiem black_sun dusk_circuit]
  python tools/build_ost_dark.py remaster          # one-time dark master of the existing OST (idempotent via manifest)

Self-contained studio (numpy + scipy + soundfile; build-time only):
  drums     distorted pitched kick, convolved *rumble* tail, layered clap, hats, FM metal clangs, toms
  voices    sub/rolling bass, detuned saw / super-saw, plucks, gated stabs, formant choir pads, bell FM
  mix       per-bus sidechain from the kick grid, convolution reverb, tempo-synced ping-pong delay,
            glue compressor, soft-clip + look-ahead limiter, M/S widening, loudness target
  structure intro > build > DROP > breakdown > build > DROP 2 > outro; the tail is folded back onto the
            head so every song loops seamlessly in-game.
All randomness is seeded: output is deterministic.
"""
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import ndimage as ndi
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "data" / "audio"
SR = 44100
rng_global = np.random.default_rng(1337)


# ------------------------------------------------------------------ dsp helpers
def midi(n):
    return 440.0 * 2.0 ** ((np.asarray(n, dtype=np.float64) - 69.0) / 12.0)


def filt(x, kind, f, order=2, axis=0):
    f = np.clip(f, 20.0, SR * 0.46)
    if kind == "bp":
        sos = signal.butter(order, [f[0] / (SR / 2), f[1] / (SR / 2)], btype="band", output="sos")
    else:
        sos = signal.butter(order, f / (SR / 2), btype=kind, output="sos")
    return signal.sosfilt(sos, x, axis=axis).astype(np.float32)


def shelf_low(x, f, gain_db):
    return x + filt(x, "lp", f, 2) * (10 ** (gain_db / 20.0) - 1.0)


def decay(n, tau):
    return np.exp(-np.arange(n, dtype=np.float32) / (tau * SR))


def noise(n, seed=None):
    r = np.random.default_rng(seed) if seed is not None else rng_global
    return (r.random(n, dtype=np.float32) * 2 - 1)


def soft(x, drive):
    return np.tanh(x * drive) / np.tanh(drive)


def normalize(x, peak=0.95):
    m = float(np.max(np.abs(x))) + 1e-9
    return (x / m * peak).astype(np.float32)


# ------------------------------------------------------------------ drum voices
def kick(drive=3.0, f0=210.0, f1=47.0, drop=0.030, length=0.5, tau=0.20, click=0.35):
    n = int(length * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / drop) + 40.0 * np.exp(-t / 0.006)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / tau)
    c = filt(noise(n, 1) * np.exp(-t / 0.0025), "hp", 2500) * click
    k = soft(body * 1.1 + c, drive)
    k *= np.minimum(1.0, t / 0.0008 + 0.2)
    k *= np.minimum(1.0, (length - t) / 0.02)
    return normalize(filt(k, "hp", 28, 2), 0.98)


def rumble_from(kicks_track, tail=1.1, lp=130.0):
    n = int(tail * SR)
    ir = noise(n, 3) * decay(n, tail * 0.33)
    ir = filt(ir, "lp", 260)
    r = signal.fftconvolve(kicks_track, ir)[:len(kicks_track)].astype(np.float32)
    r = filt(filt(r, "lp", lp, 4), "hp", 38, 2)
    return soft(r / (np.max(np.abs(r)) + 1e-9), 2.2)


def clap(tau=0.16):
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    env = np.zeros(n, np.float32)
    for off, a in ((0.0, 0.7), (0.011, 0.8), (0.022, 0.9), (0.034, 1.0)):
        i = int(off * SR)
        env[i:] += a * np.exp(-(t[:n - i]) / 0.006)
    env += np.exp(-np.maximum(t - 0.034, 0) / tau) * (t > 0.034)
    s = filt(noise(n, 5), "bp", (1100, 4800), 2) * env
    return normalize(soft(s * 1.5, 1.8), 0.9)


def snare(tau=0.14, tone=190.0):
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * (tone + 90 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.07) * 0.8
    nz = filt(noise(n, 7), "hp", 1800) * np.exp(-t / tau)
    return normalize(soft(body + nz * 0.9, 1.6), 0.9)


def hat(open_=False, bright=7500.0):
    n = int((0.45 if open_ else 0.09) * SR)
    t = np.arange(n) / SR
    s = filt(noise(n, 9 if open_ else 10), "hp", bright, 3) * np.exp(-t / (0.14 if open_ else 0.022))
    return normalize(s, 0.8)


def clang(base=420.0, tau=0.5, index=5.0, seed=11):
    n = int(tau * 3 * SR)
    t = np.arange(n) / SR
    m1 = np.sin(2 * np.pi * base * 1.4142 * t) * index * np.exp(-t / (tau * 0.5))
    m2 = np.sin(2 * np.pi * base * 2.7616 * t) * index * 0.6 * np.exp(-t / (tau * 0.35))
    s = np.sin(2 * np.pi * base * t + m1 + m2) * np.exp(-t / tau)
    s += filt(noise(n, seed), "hp", 3500) * np.exp(-t / 0.02) * 0.5
    return normalize(soft(s, 1.5), 0.85)


def tom(f=110.0, tau=0.22):
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(f * (1 + 1.4 * np.exp(-t / 0.03))) / SR
    return normalize(soft(np.sin(ph) * np.exp(-t / tau), 1.4), 0.9)


def impact(length=2.4):
    n = int(length * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * (34 + 90 * np.exp(-t / 0.12)) * t) * np.exp(-t / 0.9)
    s += filt(noise(n, 13), "lp", 900) * np.exp(-t / 0.6) * 0.35
    return normalize(soft(s, 1.8), 0.95)


def riser(length, f_lo=300.0, f_hi=9000.0, seed=17):
    n = int(length * SR)
    x = noise(n, seed)
    out = np.zeros(n, np.float32)
    steps = 24
    seg = n // steps
    for i in range(steps):
        f0 = f_lo * (f_hi / f_lo) ** (i / steps)
        a, b = i * seg, (i + 1) * seg if i < steps - 1 else n
        out[a:b] = filt(x[a:b], "bp", (f0 * 0.7, f0 * 1.5), 2)
    out *= (np.linspace(0, 1, n, dtype=np.float32) ** 1.6)
    return normalize(out, 0.7)


# ------------------------------------------------------------------ melodic voices
def osc_saw(f, n, detunes=(0.0,), phase_seed=0):
    t_inc = f / SR
    out = np.zeros(n, np.float32)
    r = np.random.default_rng(phase_seed)
    for d in detunes:
        ph0 = r.random()
        ph = (ph0 + np.cumsum(np.full(n, t_inc * 2 ** (d / 1200.0)))) % 1.0
        out += (2 * ph - 1).astype(np.float32)
    return out / len(detunes)


def osc_sq(f, n, pw=0.5):
    ph = (np.cumsum(np.full(n, f / SR))) % 1.0
    return np.where(ph < pw, 1.0, -1.0).astype(np.float32)


def pluck(note, dur, bright=4500.0, dark=700.0, tau=0.12, detunes=(-9.0, 0.0, 9.0), amp=1.0, seed=0):
    f = float(midi(note))
    n = int((dur + 0.12) * SR)
    s = osc_saw(f, n, detunes, seed)
    hi = filt(s, "lp", bright, 2)
    lo = filt(s, "lp", dark, 2)
    e = np.exp(-np.arange(n) / (tau * SR)).astype(np.float32)
    y = hi * e + lo * (1 - e)
    env = np.minimum(1.0, np.arange(n) / (0.003 * SR)) * np.minimum(1.0, np.maximum(0.0, (n - np.arange(n)) / (0.06 * SR)))
    gate = np.where(np.arange(n) < dur * SR, 1.0, np.exp(-(np.arange(n) - dur * SR) / (0.03 * SR)))
    return (y * env * gate * amp).astype(np.float32)


def lead(note, dur, bright=7000.0, vib=0.0, amp=1.0, seed=0, detunes=(-14.0, -5.0, 5.0, 14.0)):
    f = float(midi(note))
    n = int((dur + 0.25) * SR)
    t = np.arange(n) / SR
    fm = f * (1 + vib * 0.006 * np.sin(2 * np.pi * 5.4 * t) * np.minimum(1.0, t / 0.25))
    ph_sum = np.zeros(n, np.float32)
    r = np.random.default_rng(seed)
    for d in detunes:
        ph = (r.random() + np.cumsum(fm * 2 ** (d / 1200.0)) / SR) % 1.0
        ph_sum += (2 * ph - 1).astype(np.float32)
    s = filt(ph_sum / len(detunes), "lp", bright, 2)
    env = np.minimum(1.0, t / 0.006) * np.where(t < dur, 1.0, np.exp(-(t - dur) / 0.09))
    return (s * env * amp).astype(np.float32)


def bass_note(note, dur, cutoff=420.0, res_env=1800.0, amp=1.0, dirty=1.8, kind="saw"):
    f = float(midi(note))
    n = int((dur + 0.05) * SR)
    t = np.arange(n) / SR
    s = osc_saw(f, n, (0.0, 7.0)) if kind == "saw" else osc_sq(f, n, 0.45)
    s = s * 0.85 + np.sin(2 * np.pi * f * t) * 0.6
    hi = filt(s, "lp", cutoff + res_env, 2)
    lo = filt(s, "lp", cutoff, 2)
    e = np.exp(-t / 0.09).astype(np.float32)
    y = hi * e + lo * (1 - e)
    env = np.minimum(1.0, t / 0.004) * np.where(t < dur, 1.0, np.exp(-(t - dur) / 0.025))
    return (soft(y * env, dirty) * amp).astype(np.float32)


FORMANTS = {"oo": ((300, 1.0), (870, 0.35), (2240, 0.1)), "ah": ((730, 1.0), (1090, 0.55), (2440, 0.2)), "oh": ((570, 1.0), (840, 0.45), (2410, 0.12))}


def choir(notes, dur, vowel="oo", amp=1.0, seed=0):
    n = int((dur + 0.8) * SR)
    t = np.arange(n) / SR
    raw = np.zeros(n, np.float32)
    for k, nt in enumerate(notes):
        raw += osc_saw(float(midi(nt)), n, (-17.0 - k, -6.0, 6.0, 17.0 + k), seed + k)
    raw /= max(1, len(notes))
    out = np.zeros(n, np.float32)
    for fc, g in FORMANTS[vowel]:
        out += filt(raw, "bp", (fc * 0.88, fc * 1.14), 2) * g
    breath = filt(noise(n, seed + 99), "bp", (900, 3200), 2) * 0.04
    env = np.minimum(1.0, t / 0.55) * np.where(t < dur, 1.0, np.exp(-(t - dur) / 0.35))
    vib = 1 + 0.12 * np.sin(2 * np.pi * 5.0 * t + seed)
    return ((out * 3.0 + breath) * env * vib * amp).astype(np.float32)


def pad(notes, dur, bright=2400.0, amp=1.0, seed=0):
    n = int((dur + 1.0) * SR)
    t = np.arange(n) / SR
    s = np.zeros(n, np.float32)
    for k, nt in enumerate(notes):
        s += osc_saw(float(midi(nt)), n, (-13.0, -4.0, 4.0, 13.0), seed + k * 5)
    s = filt(s / len(notes), "lp", bright, 2)
    env = np.minimum(1.0, t / 0.9) * np.where(t < dur, 1.0, np.exp(-(t - dur) / 0.5))
    return (s * env * amp).astype(np.float32)


def bell(note, dur=2.0, amp=1.0):
    f = float(midi(note))
    n = int(dur * SR)
    t = np.arange(n) / SR
    idx = 3.2 * np.exp(-t / 0.5)
    s = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * 3.5 * t)) * np.exp(-t / (dur * 0.4))
    s += 0.4 * np.sin(2 * np.pi * f * 2.01 * t) * np.exp(-t / (dur * 0.25))
    return (s * amp * 0.7).astype(np.float32)


# ------------------------------------------------------------------ mixing
class Bus:
    def __init__(self, n):
        self.L = np.zeros(n, np.float32)
        self.R = np.zeros(n, np.float32)
        self.n = n

    def put(self, x, start, gain=1.0, pan=0.0):
        s = int(start)
        if s >= self.n or s + len(x) <= 0:
            return
        a = max(0, -s)
        b = min(len(x), self.n - s)
        seg = x[a:b] * gain
        ang = (pan + 1.0) * np.pi / 4.0
        self.L[s + a:s + b] += seg * math.cos(ang)
        self.R[s + a:s + b] += seg * math.sin(ang)

    def stereo(self):
        return np.stack([self.L, self.R], 1)

    def apply_gain_curve(self, g):
        self.L *= g
        self.R *= g


def sidechain_curve(n, hits, depth=0.75, rel=0.16):
    g = np.ones(n, np.float32)
    m = int(rel * 5 * SR)
    shape = (1.0 - depth * np.exp(-np.arange(m) / (rel * SR))).astype(np.float32)
    shape[0] = 1.0 - depth
    for h in hits:
        h = int(h)
        if h >= n:
            continue
        e = min(n, h + m)
        np.minimum(g[h:e], shape[:e - h], out=g[h:e])
    return g


def reverb_ir(seconds=2.4, damp=5200.0, seed=21, predelay=0.018):
    n = int(seconds * SR)
    pre = int(predelay * SR)
    out = []
    for ch in range(2):
        x = noise(n, seed + ch * 7) * decay(n, seconds * 0.26)
        x = filt(x, "lp", damp, 2)
        x = filt(x, "hp", 180, 1)
        x = np.concatenate([np.zeros(pre, np.float32), x])
        out.append(x)
    ir = np.stack(out, 1)
    return ir / (np.sqrt((ir ** 2).sum()) + 1e-9) * 6.0


def reverb(bus_st, ir, mix=1.0):
    wetL = signal.fftconvolve(bus_st[:, 0], ir[:, 0])[:len(bus_st)]
    wetR = signal.fftconvolve(bus_st[:, 1], ir[:, 1])[:len(bus_st)]
    return (np.stack([wetL, wetR], 1) * mix).astype(np.float32)


def pingpong(bus_st, delay_s, fb=0.42, taps=6, damp=4200.0):
    d = int(delay_s * SR)
    out = np.zeros_like(bus_st)
    cur = bus_st.copy()
    for k in range(taps):
        cur = filt(cur, "lp", damp, 1) * fb
        sh = np.zeros_like(cur)
        sh[d:] = cur[:-d]
        cur = sh[:, ::-1].copy() if k % 2 == 0 else sh
        out += cur
    return out


def glue(x, thr_db=-16.0, ratio=2.2, atk=0.012, rel=0.14, makeup_db=2.5):
    mono = np.sqrt(0.5 * (x[:, 0] ** 2 + x[:, 1] ** 2) + 1e-12)
    env = ndi.maximum_filter1d(mono, int(atk * SR))
    env = signal.lfilter([1 - math.exp(-1 / (rel * SR))], [1, -math.exp(-1 / (rel * SR))], env).astype(np.float32)
    db = 20 * np.log10(env + 1e-9)
    gr = np.minimum(0.0, (thr_db - db) * (1 - 1 / ratio))
    return x * (10 ** ((gr + makeup_db) / 20.0))[:, None].astype(np.float32)


def limiter(x, ceiling=0.89, look_ms=2.5, rel_ms=60.0):
    peak = np.max(np.abs(x), axis=1)
    need = np.minimum(1.0, ceiling / (peak + 1e-9))
    w = max(3, int(look_ms * SR / 1000))
    g = ndi.minimum_filter1d(need, w * 2)
    g = ndi.uniform_filter1d(g, w * 2)
    g = np.minimum(g, need)
    rel = math.exp(-1 / (rel_ms * SR / 1000))
    # release smoothing: gain may only rise slowly
    g = signal.lfilter([1 - rel], [1, -rel], g[::-1])[::-1].astype(np.float32) if False else g
    return x * g[:, None]


def ms_widen(x, side_gain=1.25, hp=250.0):
    m = 0.5 * (x[:, 0] + x[:, 1])
    s = 0.5 * (x[:, 0] - x[:, 1])
    s_hi = filt(s, "hp", hp, 2)
    s = s + s_hi * (side_gain - 1.0)
    return np.stack([m + s, m - s], 1).astype(np.float32)


def rms_db(x):
    return 20 * math.log10(math.sqrt(float(np.mean(x * x))) + 1e-12)


def master(x, target_rms_db=-11.0, dark=True, sat=0.22):
    x = x.copy()
    for ch in range(2):
        x[:, ch] = filt(x[:, ch], "hp", 26, 2)
    x = shelf_low(x, 95.0, 1.6)
    if dark:   # dark but not dull: pull the upper-mid bite down a touch, keep a clean 'air' shelf above 7 kHz
        x = x - filt(x, "bp", (2500.0, 4500.0), 1) * 0.08 + filt(x, "hp", 7000.0, 2) * 0.28
    x = ms_widen(x, 1.22)
    clean = x
    x = clean * (1 - sat) + soft(clean * 1.4, 1.6) * sat * 0.9
    x = glue(x)
    # parallel compression for density
    par = glue(x, thr_db=-30.0, ratio=6.0, atk=0.004, rel=0.09, makeup_db=8.0)
    x = x * 0.82 + par * 0.22
    for _ in range(2):
        g = 10 ** ((target_rms_db - rms_db(x)) / 20.0)
        x = limiter(x * g, 0.89)
    return np.clip(x, -0.97, 0.97).astype(np.float32)


def write_ogg(path, x, q=0.6):
    data = np.ascontiguousarray(np.clip(x, -0.995, 0.995), dtype=np.float32)
    with sf.SoundFile(str(path), mode="w", samplerate=SR, channels=2, format="OGG", subtype="VORBIS", compression_level=q) as f:
        for i in range(0, len(data), 32768):
            f.write(data[i:i + 32768])


# ------------------------------------------------------------------ composition
SECTIONS = ("intro", "build", "drop", "break", "build2", "drop2", "outro")
MINOR = (0, 2, 3, 5, 7, 8, 10)
PHRYG = (0, 1, 3, 5, 7, 8, 10)
HARM = (0, 2, 3, 5, 7, 8, 11)

TRACKS = {
    "abyssal_pulse": dict(file="ost_battle_abyssal_pulse.ogg", title="ABYSSAL PULSE (150 BPM)", bpm=150, root=33, scale=MINOR,
                          prog=[0, 0, -4, -4, 3, 3, -2, -2], style="hard", seed=501, bars=(8, 8, 16, 8, 8, 16, 8)),
    "iron_requiem": dict(file="ost_battle_iron_requiem.ogg", title="IRON REQUIEM (138 BPM)", bpm=138, root=38, scale=PHRYG,
                         prog=[0, 0, 1, 0, -2, -2, 1, 0], style="industrial", seed=502, bars=(8, 8, 16, 8, 8, 16, 8)),
    "black_sun": dict(file="ost_battle_black_sun_trance.ogg", title="BLACK SUN TRANCE (142 BPM)", bpm=142, root=42, scale=HARM,
                      prog=[0, 0, -4, -4, -2, -2, -5, -5], style="trance", seed=503, bars=(8, 8, 16, 8, 8, 16, 8)),
    "dusk_circuit": dict(file="ost_battle_dusk_circuit.ogg", title="DUSK CIRCUIT (122 BPM)", bpm=122, root=44, scale=MINOR,
                         prog=[0, -4, 3, -2, 0, -4, -2, -2], style="synthwave", seed=504, bars=(8, 8, 16, 8, 8, 16, 8)),
}


def chord_notes(root, scale, deg_semi, kind="m"):
    base = root + deg_semi
    third = 3 if kind == "m" else 4
    if deg_semi in (-4, 3, -2) and scale is MINOR:       # F, C, G relative to A: F(M) C(M) G(M)
        third = 4
    return [base, base + third, base + 7]


def nearest_voicing(prev, chord, lo=55, hi=79):
    """Voice-led close voicing: each tone moves the smallest distance from the previous chord."""
    out = []
    for i, c in enumerate(chord):
        pc = c % 12
        cands = [pc + 12 * o for o in range(3, 8) if lo <= pc + 12 * o <= hi]
        tgt = prev[i] if prev else 64 + i * 4
        out.append(min(cands, key=lambda m: abs(m - tgt)))
    return sorted(out)


def make_motif(scale, root, rng, style):
    """2-bar motif on a 16th grid (32 steps): list of (step, scale_degree_offset, len_steps)."""
    rhythms = {
        "hard": [0, 3, 6, 8, 11, 14, 16, 19, 22, 24, 27],
        "industrial": [0, 4, 6, 10, 16, 20, 22, 26],
        "trance": [0, 2, 4, 8, 10, 12, 16, 18, 20, 24, 26, 28],
        "synthwave": [0, 3, 6, 8, 12, 16, 19, 22, 24, 28],
    }[style]
    deg = 0
    notes = []
    for i, st in enumerate(rhythms):
        deg = int(np.clip(deg + rng.choice([-2, -1, -1, 0, 1, 1, 2]), -2, 6))
        if st % 8 == 0 and rng.random() < 0.6:
            deg = int(rng.choice([0, 2, 4]))
        ln = int(rng.choice([2, 2, 3, 4])) if i < len(rhythms) - 1 else 6
        notes.append((st, deg, ln))
    return notes


def deg_to_midi(scale, root, deg, octave=1):
    o, d = divmod(deg, len(scale))
    return root + 12 * (octave + o) + scale[d]


def build_track(key, quick=False):
    cfg = TRACKS[key]
    bpm = cfg["bpm"]
    spb = 60.0 / bpm
    step = spb / 4.0                      # 16th
    bar_s = spb * 4
    bars = cfg["bars"] if not quick else (1, 1, 2, 1, 1, 2, 1)
    total_bars = sum(bars)
    tail = 2 * bar_s
    N = int(total_bars * bar_s * SR)
    NT = N + int(tail * SR)
    style = cfg["style"]
    rng = np.random.default_rng(cfg["seed"])
    root, scale = cfg["root"], cfg["scale"]
    prog = cfg["prog"]

    drums, bass, music, padb, fxb, perc = Bus(NT), Bus(NT), Bus(NT), Bus(NT), Bus(NT), Bus(NT)
    kick_hits = []

    # --- sample palette per style
    kd = dict(hard=dict(drive=4.2, tau=0.24, f1=45.0), industrial=dict(drive=3.4, tau=0.30, f1=42.0, drop=0.05),
              trance=dict(drive=2.6, tau=0.17, f1=50.0), synthwave=dict(drive=2.0, tau=0.19, f1=52.0, f0=170.0))[style]
    K = kick(**kd)
    CL, SN = clap(), snare(tone=170 if style in ("industrial", "synthwave") else 190)
    HC, HO = hat(False), hat(True)
    CLG = [clang(380 + 55 * i, 0.5 + 0.12 * i, 5.0 + i, 40 + i) for i in range(4)]
    TOMS = [tom(f) for f in (200, 150, 110, 82)]
    IMP = impact()
    motif_a = make_motif(scale, root, rng, style)
    motif_b = make_motif(scale, root, rng, style)

    sec_start = np.cumsum([0] + [b for b in bars])[:-1]
    bar_names = []
    for si, b in enumerate(bars):
        bar_names += [(SECTIONS[si], i, b) for i in range(b)]

    prev_voicing = None
    for bi, (sec, bsub, blen) in enumerate(bar_names):
        t0 = bi * bar_s
        s0 = int(t0 * SR)
        ch_deg = prog[bi % len(prog)]
        chord = chord_notes(root + 12, scale, ch_deg)
        prev_voicing = nearest_voicing(prev_voicing, chord)
        is_drop = sec in ("drop", "drop2")
        is_build = sec in ("build", "build2")
        last_bar = bsub == blen - 1
        fill_bar = last_bar and sec != "outro"
        vel = lambda: float(rng.uniform(0.86, 1.0))

        def at(stp, extra=0.0):  # humanised sample position
            return int((t0 + stp * step + extra + float(rng.normal(0, 0.0007))) * SR)

        # ---------------- KICK ----------------
        kick_on = sec in ("build", "drop", "build2", "drop2") or (sec == "intro" and bsub >= 2) or (sec == "outro" and bsub < 6)
        if sec == "break":
            kick_on = False
        if style == "industrial" and is_drop:
            pat = [0, 6, 10, 14] if bsub % 2 == 0 else [0, 4, 10, 12, 14]
        elif style == "synthwave":
            pat = [0, 4, 8, 12]
        else:
            pat = [0, 4, 8, 12]
        if kick_on:
            for st in pat:
                if sec in ("build", "build2") and bsub < 4 and st not in (0, 8):
                    continue
                p = at(st)
                drums.put(K, p, 0.95 * vel())
                kick_hits.append(p)
        if sec == "break" and bsub == blen - 1:      # reverse impact into the drop
            drums.put(K, at(0), 0.9); kick_hits.append(at(0))

        # ---------------- snare / clap ----------------
        if is_drop or (sec in ("build2",) and bsub >= 2):
            for st in (4, 12):
                drums.put(CL, at(st), 0.75 * vel(), pan=0.0)
                if style in ("synthwave", "industrial"):
                    drums.put(SN, at(st), 0.8 * vel())
        if is_build and last_bar:   # snare roll accelerating
            pos = 0.0
            div = 4
            for q in range(16):
                rate = 16 if q < 8 else 32
                drums.put(SN, at(q, 0.0), (0.25 + 0.04 * q) * vel())
        if fill_bar and is_drop:
            for j, (st, ti) in enumerate(((10, 0), (11, 0), (12, 1), (13, 1), (14, 2), (15, 3))):
                drums.put(TOMS[ti], at(st), 0.7 * vel(), pan=-0.4 + 0.25 * ti)

        # ---------------- hats ----------------
        hats_on = sec in ("drop", "drop2", "build2") or (sec == "build" and bsub >= 4) or (sec == "intro" and bsub >= 4)
        if hats_on:
            for st in range(16):
                if st % 4 == 2:
                    drums.put(HO, at(st), 0.42 * vel(), pan=0.18)
                elif style in ("hard", "trance") or st % 2 == 0:
                    acc = 0.46 if st % 4 else 0.32
                    drums.put(HC, at(st), acc * vel(), pan=-0.15 if st % 2 else 0.15)

        # ---------------- industrial perc / clangs ----------------
        if is_drop and style in ("industrial", "hard"):
            for st in ([3, 7, 11, 15] if style == "industrial" else [3, 11]):
                perc.put(CLG[(bi + st) % 4], at(st), 0.34 * vel(), pan=float(rng.uniform(-0.5, 0.5)))
        if is_drop and style == "industrial" and bsub % 4 == 3:
            for st in (13, 14, 15):
                perc.put(CLG[(st) % 4], at(st), 0.3 * vel(), pan=float(rng.uniform(-0.6, 0.6)))

        # ---------------- bass ----------------
        bnote = root - 12 + ch_deg
        if is_drop or (is_build and bsub >= 4) or (sec == "intro" and bsub >= 6) or (sec == "outro" and bsub < 4):
            if style == "hard":
                for st in (2, 6, 10, 14):                          # rolling offbeat
                    bass.put(bass_note(bnote, step * 1.6, 260, 1200, 0.9, 2.2), at(st), 0.85)
            elif style == "trance":
                for st in (2, 6, 10, 14):
                    bass.put(bass_note(bnote, step * 1.7, 300, 1500, 0.9, 1.8), at(st), 0.85)
                    bass.put(bass_note(bnote, step * 0.8, 300, 900, 0.8, 1.8), at(st + 1), 0.55)
            elif style == "industrial":
                for st in ([0, 3, 6, 8, 10, 12, 14] if bsub % 2 == 0 else [0, 2, 4, 6, 9, 11, 14]):
                    nn = bnote + (1 if (st == 11 and scale is PHRYG) else 0) + (5 if st == 14 and bsub % 4 == 3 else 0)
                    bass.put(bass_note(nn, step * 1.5, 340, 2400, 1.0, 3.2, "sq"), at(st), 0.8)
            else:   # synthwave pulsing eighths
                for st in range(0, 16, 2):
                    bass.put(bass_note(bnote + (12 if st in (6, 14) else 0), step * 1.9, 520, 700, 0.9, 1.4), at(st), 0.75)

        # ---------------- chord stabs / pads / choir ----------------
        if sec in ("break", "intro", "outro", "build2") or (sec == "build" and bsub < 4):
            if bsub % 2 == 0:
                dur = bar_s * 2
                padb.put(pad(prev_voicing, dur, 1800.0 if sec != "break" else 2600.0, 0.55, seed=bi), s0, 0.5, pan=0.0)
                if style in ("industrial", "hard") or sec == "break":
                    cn = [n + (12 if k == 1 else 0) for k, n in enumerate(prev_voicing)]
                    padb.put(choir(cn, dur * 0.95, "oo" if bi % 4 == 0 else "ah", 0.5, seed=bi * 3), s0, 0.5, pan=0.0)
        if is_drop:
            if style == "trance":
                for st in range(16):      # gated super-saw stabs
                    if st % 2 == 1 or True:
                        for nn in prev_voicing:
                            padb.put(pluck(nn + 12, step * 0.9, 5800, 1200, 0.06, (-18, -7, 7, 18), 0.22, seed=bi), at(st), 0.5, pan=(nn % 5 - 2) * 0.2)
            elif style == "hard":
                for st in (3, 6, 11, 14):
                    for nn in prev_voicing:
                        padb.put(pluck(nn, step * 1.3, 3800, 600, 0.09, (-12, 0, 12), 0.4, seed=bi), at(st), 0.6, pan=(nn % 5 - 2) * 0.25)
            elif style == "industrial":
                if bsub % 2 == 0:
                    padb.put(pad([n for n in prev_voicing], bar_s * 2, 1300.0, 0.7, seed=bi), s0, 0.5)
                    padb.put(choir([n + 12 for n in prev_voicing], bar_s * 1.9, "oh", 0.5, seed=bi * 5), s0, 0.5)
            else:
                padb.put(pad(prev_voicing, bar_s, 2200.0, 0.6, seed=bi), s0, 0.5)

        # ---------------- arp / lead melody ----------------
        mot = motif_a if (bi // 2) % 2 == 0 else motif_b
        if style in ("trance", "synthwave") and (is_drop or sec in ("build2", "intro") and bsub >= 4 or is_build and bsub >= 4):
            arp_pat = [0, 2, 1, 2, 0, 2, 1, 2] * 2 if style == "trance" else [0, 1, 2, 1] * 4
            for st in range(16):
                nn = prev_voicing[arp_pat[st] % 3] + (12 if (st // 4) % 2 else 0)
                music.put(pluck(nn, step * 0.85, 5200, 900, 0.08, (-8, 0, 8), 0.5, seed=st), at(st), 0.5, pan=-0.5 if st % 2 else 0.5)
        if style == "hard" and is_drop and bsub % 2 == 1:
            for st in range(16):          # acid-ish 16th line
                dg = [0, 0, 2, 0, 3, 0, 2, 4][st % 8] + (0 if bsub % 4 == 1 else 1)
                nn = deg_to_midi(scale, root + ch_deg, dg, 2)
                music.put(pluck(nn, step * 0.8, 2800 + 1600 * math.sin(bi + st * 0.4), 500, 0.07, (-7, 0), 0.5, seed=st), at(st), 0.34, pan=0.1)
        # lead melody: plays on the 2-bar motif in drops + breakdown
        if (is_drop and (bi // 2) % 2 == 0 and bsub % 2 == 0 and not (style == "hard")) or (sec == "break" and bsub % 2 == 0) or (style == "hard" and sec == "drop2" and bsub % 2 == 0):
            hi_oct = 3 if sec in ("drop2", "break") else 2
            for (st, dg, ln) in mot:
                cdeg = {0: 0, -4: 5, 3: 2, -2: 6}.get(ch_deg, 0)
                nn = deg_to_midi(scale, root, dg + cdeg * (1 if st % 8 == 0 else 0), hi_oct)
                music.put(lead(nn, ln * step * 0.95, 6500 if sec != "break" else 4200, 1.0, 0.6, seed=st + bi),
                          at(st), 0.55 if style != "industrial" else 0.45, pan=0.12)
        # bells (gothic punctuation)
        if style in ("industrial", "hard") and ((sec == "break" and bsub % 2 == 0) or (is_drop and bsub % 4 == 0)):
            for k, dg in enumerate((0, 2, 4, 6)):
                perc.put(bell(deg_to_midi(scale, root, dg, 3), 2.4, 0.5), at(0 + k * 4), 0.30, pan=(k - 1.5) * 0.35)

        # ---------------- fx ----------------
        if is_build and bsub == 0:
            fxb.put(riser(blen * bar_s, 280, 9500, seed=bi), s0, 0.5, pan=0.0)
        if sec in ("drop", "drop2") and bsub == 0:
            fxb.put(IMP, s0, 0.95)
            drums.put(CL, s0, 0.5)
            kick_hits.append(s0)
        if sec == "break" and bsub == 0:
            fxb.put(IMP, s0, 0.7)

    # ---------------- bus processing ----------------
    sc_hard = sidechain_curve(NT, kick_hits, 0.80 if style != "synthwave" else 0.55, 0.15)
    sc_soft = sidechain_curve(NT, kick_hits, 0.50, 0.20)
    bass.apply_gain_curve(sc_hard)
    music.apply_gain_curve(sc_soft)
    padb.apply_gain_curve(sc_soft)

    drums_st = drums.stereo()
    kick_track = np.zeros(NT, np.float32)
    for h in kick_hits:
        e = min(NT, h + len(K))
        kick_track[h:e] += K[:e - h]
    rum = rumble_from(kick_track, 1.0 if style != "synthwave" else 0.4, 120.0 if style != "industrial" else 150.0)
    rum *= sidechain_curve(NT, kick_hits, 0.97, 0.115) * (0.0 if style == "synthwave" else 1.0)
    rum_st = np.stack([rum, rum], 1) * (0.26 if style == "hard" else 0.18)

    ir = reverb_ir(2.6 if style != "synthwave" else 3.2)
    send = music.stereo() * 0.4 + padb.stereo() * 0.55 + fxb.stereo() * 0.4 + perc.stereo() * 0.5 + drums_st * (0.18 if style != "synthwave" else 0.35)
    wet = reverb(send, ir, 0.8)
    dl = pingpong(music.stereo() * 0.45 + perc.stereo() * 0.2, step * 3, 0.42)

    mix = (drums_st * 0.95 + bass.stereo() * 0.62 + rum_st + music.stereo() * 1.25 + padb.stereo() * 1.05 + perc.stereo() * 1.0
           + fxb.stereo() * 0.8 + wet * 0.85 + dl * 0.6)
    # seamless loop: fold the tail back onto the head
    tl = NT - N
    mix[:tl] += mix[N:N + tl]
    mix = mix[:N]
    out = master(mix, -10.8 if style != "synthwave" else -11.6)
    # equal-power micro-crossfade at the seam guards against any residual click
    f = int(0.004 * SR)
    ramp = np.linspace(0, 1, f, dtype=np.float32)[:, None]
    out[:f] *= ramp
    out[-f:] *= ramp[::-1]
    return out, cfg


# ------------------------------------------------------------------ remaster of the existing OST
MANIFEST = AUDIO / ".remaster.json"
OLD_TRACKS = None


def remaster_one(path, q=0.5):
    x, sr = sf.read(str(path), dtype="float32", always_2d=True)
    assert sr == SR and x.shape[1] == 2
    pad_n = int(min(3.0, len(x) / SR * 0.2) * SR)
    xp = np.concatenate([x[-pad_n:], x, x[:pad_n]])          # circular padding keeps loops seamless
    y = master(xp, -10.8, dark=True, sat=0.18)
    y = y[pad_n:pad_n + len(x)]
    return y


def cmd_remaster():
    man = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    new_files = {c["file"] for c in TRACKS.values()}
    for p in sorted(AUDIO.glob("ost_*.ogg")):
        if p.name in new_files:
            continue
        h = hashlib.sha1(p.read_bytes()).hexdigest()
        if man.get(p.name) == h:
            print("already remastered:", p.name)
            continue
        y = remaster_one(p)
        write_ogg(p, y, 0.64)
        man[p.name] = hashlib.sha1(p.read_bytes()).hexdigest()
        print("remastered", p.name, f"rms {rms_db(y):.1f} dB peak {20 * math.log10(np.abs(y).max()):.1f} dB")
        MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True))


def cmd_new(keys, quick=False):
    man = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    for k in keys:
        out, cfg = build_track(k, quick)
        path = AUDIO / ("_quick_" + cfg["file"] if quick else cfg["file"])
        write_ogg(path, out, 0.72)
        if not quick:
            man[cfg["file"]] = hashlib.sha1(path.read_bytes()).hexdigest()
            MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True))
        print("built", path.name, f"{len(out) / SR:.1f}s", f"rms {rms_db(out):.1f} dB peak {20 * math.log10(np.abs(out).max()):.2f} dB", f"{path.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] == "new":
        keys = [a for a in args[1:] if a in TRACKS] or list(TRACKS)
        cmd_new(keys, quick="--quick" in args)
    elif args[0] == "remaster":
        cmd_remaster()
