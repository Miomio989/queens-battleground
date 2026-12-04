"""SFX for the v0.00.0.15 fighters only (existing cues are untouched):

  python tools/build_char_sfx_v15.py

zaelith  : twin-sabre double-whistle swings, seven-cut 'thousand veiled petals' super, dark crescent projectile
marazel  : weighted willow staff swings (wood thump + air + ring chime), wind-vortex super, ember-bloom projectile
caelithe : clean spear thrust swings (tight air + steel ring), seven-lance volley super, bright javelin projectile
Re-uses the mastering chain of tools/build_char_sfx.py (reverb, DC/HP, soft-clip, normalise, Vorbis q0.66).
"""
import math
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools import synth_studio as ss  # noqa: E402
from tools.build_char_sfx import SR, SFX_DIR, _bp, _master_and_save  # noqa: E402


def whistle(n, f0, f1, decay, amp):
    t = np.arange(n) / SR
    f = f0 + (f1 - f0) * (t / (n / SR))
    return np.sin(math.tau * np.cumsum(f) / SR) * np.exp(-t * decay) * amp


def build():
    os.makedirs(SFX_DIR, exist_ok=True)
    rng = np.random.default_rng(20261215)
    tot = 0

    # ---- ZAELITH --------------------------------------------------------------------------
    for ps, fname in ((1.0, "zaelith_swing.ogg"), (1.12, "zaelith_swing_1.ogg")):
        n = int(SR * 0.30)
        t = np.arange(n) / SR
        a = whistle(n, 3100 * ps, 1500 * ps, 15.0, 0.34)
        b = np.roll(whistle(n, 2500 * ps, 1200 * ps, 15.0, 0.30), int(SR * 0.045))   # second blade trails by 45 ms
        air_l = _bp(rng.standard_normal(n), 1800 * ps, 9000) * np.exp(-t * 13.0) * 0.55
        air_r = np.roll(_bp(rng.standard_normal(n), 1600 * ps, 8600), int(SR * 0.045)) * np.exp(-t * 13.0) * 0.55
        steel = ss.synth_modal_bank(n, [1397 * ps, 2093 * ps, 3322 * ps], [0.34, 0.26, 0.18], [0.10, 0.08, 0.05], rng, stereo_detune=1.006)
        tot += _master_and_save(np.column_stack((a + air_l, b + air_r)) + steel, fname, room_wet=0.20, room_rt60=0.75)
    n = int(SR * 1.15)
    t = np.arange(n) / SR
    st = np.zeros((n, 2))
    for i in range(7):
        t0 = 0.02 + 0.075 * i
        dt = np.maximum(0.0, t - t0)
        m = (t >= t0).astype(float)
        pan = -0.6 if i % 2 == 0 else 0.6
        sl = _bp(rng.standard_normal(n), 2200, 9200) * np.exp(-dt * 24.0) * m * 0.7
        ring = ss.synth_modal_bank(n, [1568 * (1 + 0.05 * i), 2637 * (1 + 0.05 * i)], [0.4, 0.3], [0.09, 0.07], rng) * m[:, None]
        st += ss.make_stereo(sl, pan) + ring
    dt = np.maximum(0.0, t - 0.58)
    m = (t >= 0.58).astype(float)
    choir = ss.synth_modal_bank(n, [233.08, 277.18, 349.23, 466.16, 698.46], [0.42, 0.36, 0.3, 0.24, 0.16], [0.55, 0.5, 0.42, 0.34, 0.26], rng, stereo_detune=1.01) * m[:, None]
    sub = np.sin(math.tau * np.cumsum(46 + 150 * np.exp(-dt / 0.03)) / SR) * np.exp(-dt / 0.3) * m * 0.9
    tot += _master_and_save(st + choir + np.column_stack((sub, sub)), "zaelith_super.ogg", peak_db=-1.0, room_wet=0.36, room_rt60=1.35)
    n = int(SR * 0.42)
    t = np.arange(n) / SR
    fc = 900 + 2400 * np.exp(-t / 0.12)
    sw = ss.zdf_svf(rng.standard_normal(n), fc, q=3.0, mode=1) * np.sin(np.pi * t / t[-1]) * 0.8
    bell = ss.synth_modal_bank(n, [293.66, 349.23, 587.33, 880.0], [0.4, 0.34, 0.26, 0.18], [0.22, 0.18, 0.14, 0.1], rng, stereo_detune=1.007)
    sub = np.sin(math.tau * np.cumsum(60 + 110 * np.exp(-t / 0.03)) / SR) * np.exp(-t / 0.1) * 0.5
    tot += _master_and_save(np.tanh((np.column_stack((sw + sub, sw * 0.95 + sub)) + bell) * 1.1), "proj_zaelith.ogg", peak_db=-1.6, room_wet=0.26, room_rt60=0.9)

    # ---- MARAZEL --------------------------------------------------------------------------
    for ps, fname in ((1.0, "marazel_swing.ogg"), (0.9, "marazel_swing_1.ogg")):
        n = int(SR * 0.44)
        t = np.arange(n) / SR
        u = t / (n / SR)
        fc = 1100 * ps * np.exp(-t / 0.15) + 220
        air_l = ss.zdf_svf(rng.standard_normal(n), fc, q=2.2, mode=1) * np.sin(u * math.pi) ** 0.9 * 0.9
        air_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.08, q=2.2, mode=1) * np.sin(u * math.pi) ** 0.9 * 0.9
        wood = np.sin(math.tau * np.cumsum(120 * ps + 60 * np.exp(-t / 0.04)) / SR) * np.exp(-t / 0.07) * 0.6
        ring = ss.synth_modal_bank(n, [523.25 * ps, 783.99 * ps, 1318.5 * ps], [0.3, 0.24, 0.16], [0.2, 0.15, 0.1], rng, stereo_detune=1.005)
        tot += _master_and_save(np.column_stack((air_l + wood, air_r + wood)) + ring, fname, room_wet=0.24, room_rt60=0.95)
    n = int(SR * 1.25)
    t = np.arange(n) / SR
    fc = 260 + 3000 * np.sin(math.pi * t / t[-1]) ** 1.2
    vl = ss.zdf_svf(rng.standard_normal(n), fc, q=3.4, mode=1) * np.sin(math.pi * t / t[-1]) * 0.8
    vr = ss.zdf_svf(rng.standard_normal(n), fc * 1.12, q=3.4, mode=1) * np.sin(math.pi * t / t[-1]) * 0.8
    knock = np.zeros(n)
    for k in range(4):
        i0 = int(SR * (0.1 + 0.2 * k))
        seg = np.sin(math.tau * 95 * np.arange(n - i0) / SR) * np.exp(-np.arange(n - i0) / SR / 0.06)
        knock[i0:] += seg * 0.7
    bell = ss.synth_modal_bank(n, [196.0, 293.66, 392.0, 587.33, 784.0], [0.44, 0.38, 0.32, 0.24, 0.16], [0.7, 0.6, 0.5, 0.4, 0.3], rng, stereo_detune=1.008)
    tot += _master_and_save(bell + np.column_stack((vl + knock, vr + knock)), "marazel_super.ogg", peak_db=-6.0, room_wet=0.38, room_rt60=1.5)
    n = int(SR * 0.40)
    t = np.arange(n) / SR
    fc = 500 + 2600 * (1 - np.exp(-t / 0.05)) * np.exp(-t / 0.2)
    sw = ss.zdf_svf(rng.standard_normal(n), fc, q=2.4, mode=1) * np.sin(np.pi * t / t[-1]) ** 0.8 * 0.8
    crack = _bp(rng.standard_normal(n), 3000, 9000) * np.exp(-t / 0.02) * 0.4
    ring = ss.synth_modal_bank(n, [392.0, 587.33, 987.77, 1568.0], [0.38, 0.3, 0.24, 0.16], [0.18, 0.14, 0.1, 0.07], rng, stereo_detune=1.006)
    tot += _master_and_save(np.tanh((np.column_stack((sw + crack, sw + crack * 0.9)) + ring) * 1.05), "proj_marazel.ogg", peak_db=-1.6, room_wet=0.24, room_rt60=0.85)

    # ---- CAELITHE -------------------------------------------------------------------------
    for ps, fname in ((1.0, "caelithe_swing.ogg"), (1.08, "caelithe_swing_1.ogg")):
        n = int(SR * 0.26)
        t = np.arange(n) / SR
        thrust = whistle(n, 900 * ps, 3300 * ps, 17.0, 0.34)
        air = _bp(rng.standard_normal(n), 2600 * ps, 9400) * np.exp(-t * 18.0) * 0.6
        steel = ss.synth_modal_bank(n, [1760 * ps, 2794 * ps, 4186 * ps], [0.4, 0.3, 0.2], [0.12, 0.09, 0.06], rng, stereo_detune=1.005)
        tot += _master_and_save(ss.make_stereo(thrust + air, 0.14) + steel, fname, room_wet=0.18, room_rt60=0.7)
    n = int(SR * 1.2)
    t = np.arange(n) / SR
    st = np.zeros((n, 2))
    for i in range(7):
        t0 = 0.02 + 0.085 * i
        dt = np.maximum(0.0, t - t0)
        m = (t >= t0).astype(float)
        sl = _bp(rng.standard_normal(n), 2400, 9000) * np.exp(-dt * 22.0) * m * 0.7
        ring = ss.synth_modal_bank(n, [1760 * (1 + 0.04 * i), 2794 * (1 + 0.04 * i), 4186], [0.42, 0.3, 0.2], [0.1, 0.07, 0.05], rng) * m[:, None]
        st += ss.make_stereo(sl, -0.5 + 1.0 * i / 6) + ring
    dt = np.maximum(0.0, t - 0.65)
    m = (t >= 0.65).astype(float)
    horn = ss.synth_modal_bank(n, [261.63, 329.63, 392.0, 523.25, 784.0], [0.44, 0.38, 0.32, 0.26, 0.18], [0.6, 0.52, 0.44, 0.36, 0.28], rng, stereo_detune=1.009) * m[:, None]
    sub = np.sin(math.tau * np.cumsum(50 + 140 * np.exp(-dt / 0.03)) / SR) * np.exp(-dt / 0.26) * m * 0.9
    tot += _master_and_save(st + horn + np.column_stack((sub, sub)), "caelithe_super.ogg", peak_db=-1.0, room_wet=0.34, room_rt60=1.3)
    n = int(SR * 0.34)
    t = np.arange(n) / SR
    pierce = whistle(n, 1200, 5200, 9.0, 0.34)
    sw = _bp(rng.standard_normal(n), 2000, 9000) * np.exp(-t / 0.08) * 0.7
    ring = ss.synth_modal_bank(n, [1046.5, 1568.0, 2349.3, 3951.0], [0.4, 0.32, 0.24, 0.16], [0.16, 0.12, 0.09, 0.06], rng, stereo_detune=1.007)
    tot += _master_and_save(np.tanh((np.column_stack((pierce + sw, pierce * 0.95 + sw)) + ring) * 1.05), "proj_caelithe.ogg", peak_db=-1.6, room_wet=0.22, room_rt60=0.8)
    print(f"v15 SFX total: {tot / 1024:.1f} KB")


if __name__ == "__main__":
    t0 = time.time()
    build()
    print(f"done in {time.time() - t0:.1f}s")
