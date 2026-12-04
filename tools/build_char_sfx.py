"""AAA Studio 64-bit DSP Synthesizer for All 7 Fighters' Weapons, Supers & Elemental Projectiles.

Generates 29 studio-mastered stereo 44.1 kHz OGG Vorbis assets in data/audio/sfx/:
  - Multi-take weapon swings (anti-repetition round-robin for every fighter):
      mireille_swing_0/1, lisette_swing (+ _1), isolde_swing (+ _1), akane_swing (+ _1),
      seraphine_swing (+ _1), nyx_swing (+ _1), vesper_swing (+ _1)
  - Cinematic FDN-reverbed Sovereign Art super unleashes for all 7 fighters:
      mireille_super, lisette_super, isolde_super, akane_super, seraphine_super, nyx_super, vesper_super
  - Bespoke elemental projectile launch cues + arcane detonation:
      proj_mireille, proj_lisette, proj_isolde, proj_akane, proj_seraphine, proj_nyx, proj_vesper, proj_impact
"""
import math
import os
import sys
import time
import numpy as np
from scipy import signal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools import synth_studio as ss

SFX_DIR = os.path.join(ROOT, "data", "audio", "sfx")
SR = ss.SR
CHAR_SFX_Q = 0.66


def _bp(x, lo, hi, order=2):
    sos = signal.butter(order, [max(20.0, lo), min(SR * 0.46, hi)], btype="band", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def _hp(x, cutoff, order=2):
    sos = signal.butter(order, max(20.0, cutoff), btype="high", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def _master_and_save(st, fname, peak_db=-1.5, room_wet=0.22, room_rt60=0.82):
    x = st.astype(np.float64, copy=True)
    if room_wet > 0.0:
        x = x + ss.fx_reverb_stereo(x, rt60=room_rt60, damp=0.38, predelay_ms=10.0, hp_hz=360.0) * room_wet
    x[:, 0] = _hp(x[:, 0], 26.0, 2)
    x[:, 1] = _hp(x[:, 1], 26.0, 2)
    sos_lp = signal.butter(3, 17400.0, btype="low", fs=SR, output="sos")
    x[:, 0] = signal.sosfilt(sos_lp, x[:, 0])
    x[:, 1] = signal.sosfilt(sos_lp, x[:, 1])
    x = np.tanh(x * 1.18) / math.tanh(1.18)
    fi = min(len(x) // 6, int(SR * 0.0025))
    fo = min(len(x) // 3, int(SR * 0.024))
    if fi > 1:
        x[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
    if fo > 1:
        x[-fo:] *= (np.linspace(1.0, 0.0, fo) ** 1.4)[:, None]
    x -= np.mean(x, axis=0, keepdims=True)
    pk = float(np.max(np.abs(x))) + 1e-12
    x *= ss.db_to_lin(min(peak_db, -3.4)) / pk
    out_path = os.path.join(SFX_DIR, fname)
    ss.save_ogg_vorbis(out_path, x, quality=CHAR_SFX_Q)
    sz = os.path.getsize(out_path)
    print(f"  + {fname:24s} | {len(x)/SR:.2f}s | {sz/1024:5.1f} KB")
    return sz


def build_all_character_sfx():
    os.makedirs(SFX_DIR, exist_ok=True)
    rng = np.random.default_rng(20261204)
    tot = 0

    # ------------------------------------------------------------------
    # 0. MIREILLE — Carillon Cathedral Bell-Sword Swings & Sovereign Eclipse
    # ------------------------------------------------------------------
    for vi, (ps, fname) in enumerate(((1.0, "mireille_swing_0.ogg"), (1.09, "mireille_swing_1.ogg"))):
        n = int(SR * 0.30)
        t = np.arange(n, dtype=np.float64) / SR
        u = t / (n / SR)
        fc = (2200.0 * ps) * np.exp(-t / 0.09) + 420.0
        air_l = ss.zdf_svf(rng.standard_normal(n), fc, q=2.1, mode=1) * (np.sin(u * math.pi) ** 1.05) * 0.85
        air_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.08, q=2.1, mode=1) * (np.sin(u * math.pi) ** 1.05) * 0.85
        bell_ring = ss.synth_modal_bank(
            n, [587.33 * ps, 1174.66 * ps, 1760.0 * ps, 2936.65 * ps],
            [0.32, 0.28, 0.22, 0.16], [0.18, 0.14, 0.10, 0.07], rng, stereo_detune=1.005
        )
        tot += _master_and_save(np.column_stack((air_l, air_r)) + bell_ring * 0.85, fname, room_wet=0.18, room_rt60=0.65)

    n = int(SR * 1.10)
    t = np.arange(n, dtype=np.float64) / SR
    st = np.zeros((n, 2), dtype=np.float64)
    # Deep cathedral bell toll + crimson eclipse sub-drop + twin steel cleaves
    bell = ss.synth_modal_bank(
        n, [146.83, 293.66, 349.23, 587.33, 880.0, 1479.98],
        [0.52, 0.45, 0.36, 0.34, 0.24, 0.16], [0.75, 0.62, 0.48, 0.42, 0.30, 0.20], rng, stereo_detune=1.004
    )
    st += bell * 1.15
    for t0, pan in ((0.10, -0.60), (0.34, 0.60), (0.66, 0.0)):
        dt = np.maximum(0.0, t - t0)
        m = (t >= t0).astype(np.float64)
        sub = np.sin(math.tau * np.cumsum(42.0 + 150.0 * np.exp(-dt / 0.03)) / SR) * np.exp(-dt / 0.16) * m * 0.90
        tear = _bp(rng.standard_normal(n), 1400, 6800) * np.exp(-dt / 0.065) * m * 0.66
        st += ss.make_stereo(tear, pan) + np.column_stack((sub, sub))
    tot += _master_and_save(st, "mireille_super.ogg", peak_db=-1.0, room_wet=0.34, room_rt60=1.35)

    # ------------------------------------------------------------------
    # 1. LISETTE — Silver Seam Tailoring Shears Snip (2 takes) & Gilded Guillotine
    # ------------------------------------------------------------------
    for vi, (ps, fname) in enumerate(((1.0, "lisette_swing.ogg"), (1.11, "lisette_swing_1.ogg"))):
        n = int(SR * 0.30)
        t = np.arange(n, dtype=np.float64) / SR
        noise = rng.standard_normal(n)
        scrape = _bp(noise, 2100 * ps, 6600 * ps) * np.exp(-((t - 0.048) / 0.042) ** 2) * 0.78
        snip_t = np.maximum(0.0, t - 0.082)
        m = (t >= 0.082).astype(np.float64)
        snip = ss.synth_modal_bank(
            n, [1980 * ps, 3140 * ps, 4890 * ps, 7420 * ps],
            [0.55, 0.48, 0.36, 0.24], [0.032, 0.025, 0.019, 0.014], rng, stereo_detune=1.006
        ) * np.exp(-np.maximum(0.0, 0.082 - t) * 400.0)[:, None] * m[:, None]
        # Crisp mechanical shear snap
        snap = _bp(rng.standard_normal(n), 3200, 9500) * np.exp(-snip_t / 0.008) * m * 0.65
        silk = _bp(noise, 950, 3400) * np.exp(-t * 11.0) * 0.38
        tot += _master_and_save(ss.make_stereo(scrape + silk + snap, -0.18 if vi == 0 else 0.18) + snip * 1.30, fname, room_wet=0.16, room_rt60=0.55)

    n = int(SR * 0.96)
    t = np.arange(n, dtype=np.float64) / SR
    st = np.zeros((n, 2), dtype=np.float64)
    for idx, (t0, pan) in enumerate(((0.02, -0.68), (0.14, 0.68), (0.26, -0.66), (0.38, 0.66), (0.50, 0.0))):
        dt = np.maximum(0.0, t - t0)
        m = (t >= t0).astype(np.float64)
        pitch = 1.0 + idx * 0.075
        ring = ss.synth_modal_bank(
            n, [1850 * pitch, 2980 * pitch, 4620 * pitch, 6900 * pitch],
            [0.50, 0.42, 0.32, 0.22], [0.042, 0.034, 0.026, 0.018], rng, stereo_detune=1.007
        ) * m[:, None]
        swish = _bp(rng.standard_normal(n), 1400, 5600) * np.exp(-dt * 18.0) * m * 0.55
        st += ring * (1.0 if idx < 4 else 1.55) + ss.make_stereo(swish, pan)
    dt = np.maximum(0.0, t - 0.50)
    m = (t >= 0.50).astype(np.float64)
    sub = np.sin(math.tau * np.cumsum(46.0 + 130.0 * np.exp(-dt / 0.025)) / SR) * np.exp(-dt / 0.18) * m * 0.85
    chime = ss.synth_modal_bank(n, [1174.7, 1760.0, 2349.3, 3520.0], [0.42, 0.35, 0.28, 0.20], [0.22, 0.19, 0.15, 0.12], rng) * m[:, None]
    st += chime + np.column_stack((sub, sub))
    tot += _master_and_save(st, "lisette_super.ogg", peak_db=-1.0, room_wet=0.28, room_rt60=1.05)

    # ------------------------------------------------------------------
    # 2. ISOLDE — Glacial Estoc Whistle (2 takes) & Whiteout Ice Spire
    # ------------------------------------------------------------------
    for vi, (ps, fname) in enumerate(((1.0, "isolde_swing.ogg"), (0.92, "isolde_swing_1.ogg"))):
        n = int(SR * 0.36)
        t = np.arange(n, dtype=np.float64) / SR
        noise = rng.standard_normal(n)
        whistle = np.sin(math.tau * (1850.0 * ps * t - 920.0 * ps * t * t)) * np.exp(-t * 13.5) * 0.40
        frost = _bp(noise, 3200, 9800) * np.exp(-t * 9.2) * 0.66
        crystal = ss.synth_modal_bank(
            n, [2093.0 * ps, 2793.8 * ps, 3729.3 * ps, 5274.0 * ps, 6644.9 * ps],
            [0.44, 0.38, 0.32, 0.24, 0.16], [0.085, 0.068, 0.052, 0.040, 0.030], rng, stereo_detune=1.008
        )
        tot += _master_and_save(ss.make_stereo(whistle + frost, 0.14 if vi == 0 else -0.14) + crystal, fname, room_wet=0.24, room_rt60=0.80)

    n = int(SR * 1.05)
    t = np.arange(n, dtype=np.float64) / SR
    blizz_l = _bp(rng.standard_normal(n), 750, 5200) * (np.sin(math.pi * t / t[-1]) ** 0.7) * 0.50
    blizz_r = _bp(rng.standard_normal(n), 920, 6000) * (np.sin(math.pi * t / t[-1]) ** 0.7) * 0.50
    st = np.column_stack((blizz_l, blizz_r))
    for t0, bf, pan in ((0.06, 1568.0, -0.55), (0.28, 1975.5, 0.55), (0.50, 2349.3, 0.0)):
        dt = np.maximum(0.0, t - t0)
        m = (t >= t0).astype(np.float64)
        crack = _bp(rng.standard_normal(n), 1800, 9200) * np.exp(-dt * 24.0) * m * 0.80
        sub = np.sin(math.tau * np.cumsum(42.0 + 135.0 * np.exp(-dt / 0.025)) / SR) * np.exp(-dt / 0.16) * m * 0.78
        spires = ss.synth_modal_bank(
            n, [bf, bf * 1.335, bf * 1.78, bf * 2.52], [0.46, 0.38, 0.30, 0.22], [0.22, 0.18, 0.14, 0.10], rng, stereo_detune=1.009
        ) * m[:, None]
        st += ss.make_stereo(crack + sub, pan) + spires
    tot += _master_and_save(st, "isolde_super.ogg", peak_db=-1.0, room_wet=0.34, room_rt60=1.25)

    # ------------------------------------------------------------------
    # 3. AKANE — Cinderfall Heavy War-Maul (2 takes) & Volcanic Slam
    # ------------------------------------------------------------------
    for vi, (ps, fname) in enumerate(((1.0, "akane_swing.ogg"), (0.91, "akane_swing_1.ogg"))):
        n = int(SR * 0.42)
        t = np.arange(n, dtype=np.float64) / SR
        u = t / (n / SR)
        fc = (480.0 * ps) * np.exp(-t / 0.14) + 120.0
        whoosh_l = ss.zdf_svf(rng.standard_normal(n), fc, q=1.8, mode=1) * (np.sin(u * math.pi) ** 0.9) * 1.05
        whoosh_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.12, q=1.8, mode=1) * (np.sin(u * math.pi) ** 0.9) * 1.05
        sub = np.sin(math.tau * np.cumsum((55.0 + 125.0 * np.exp(-t / 0.08)) * ps) / SR) * np.sin(u * math.pi) * 0.66
        fire = _bp(rng.standard_normal(n), 800, 3400) * np.exp(-((t - 0.16) / 0.085) ** 2) * 0.55
        iron = ss.synth_modal_bank(n, [320 * ps, 515 * ps, 840 * ps], [0.28, 0.22, 0.16], [0.12, 0.09, 0.06], rng)
        tot += _master_and_save(np.column_stack((whoosh_l + sub + fire, whoosh_r + sub + fire)) + iron, fname, room_wet=0.18, room_rt60=0.70)

    n = int(SR * 1.12)
    t = np.arange(n, dtype=np.float64) / SR
    st = np.zeros((n, 2), dtype=np.float64)
    # Charging magma roar -> tectonic war-maul slam at t=0.22s!
    charge = _bp(rng.standard_normal(n), 180, 1400) * np.clip(t / 0.22, 0.0, 1.0) * (t < 0.24) * 0.66
    dt = np.maximum(0.0, t - 0.22)
    m = (t >= 0.22).astype(np.float64)
    quake = np.sin(math.tau * np.cumsum(34.0 + 165.0 * np.exp(-dt / 0.045)) / SR) * np.exp(-dt / 0.34) * m * 1.35
    eruption_l = _bp(rng.standard_normal(n), 120, 2600) * np.exp(-dt / 0.28) * m * 0.95
    eruption_r = _bp(rng.standard_normal(n), 150, 2900) * np.exp(-dt / 0.28) * m * 0.95
    anvil = ss.synth_modal_bank(n, [210, 348, 592, 960, 1520], [0.55, 0.45, 0.34, 0.24, 0.16], [0.35, 0.28, 0.22, 0.15, 0.10], rng) * m[:, None]
    st = np.column_stack((charge + quake + eruption_l, charge + quake + eruption_r)) + anvil
    tot += _master_and_save(st, "akane_super.ogg", peak_db=-0.9, room_wet=0.30, room_rt60=1.20)

    # ------------------------------------------------------------------
    # 4. SERAPHINE — Daybreak Winged Holy Greatsword (2 takes) & Celestial Judgment
    # ------------------------------------------------------------------
    for vi, (ps, fname) in enumerate(((1.0, "seraphine_swing.ogg"), (1.08, "seraphine_swing_1.ogg"))):
        n = int(SR * 0.36)
        t = np.arange(n, dtype=np.float64) / SR
        u = t / (n / SR)
        # Feathered angel wing-gust + golden harmonic blade hum
        gust_l = ss.zdf_svf(rng.standard_normal(n), 320.0 + 1800.0 * np.sin(u * math.pi), q=1.9, mode=1) * (np.sin(u * math.pi) ** 1.1) * 0.85
        gust_r = ss.zdf_svf(rng.standard_normal(n), 360.0 + 1950.0 * np.sin(u * math.pi), q=1.9, mode=1) * (np.sin(u * math.pi) ** 1.1) * 0.85
        halo = ss.synth_modal_bank(
            n, [523.25 * ps, 659.25 * ps, 783.99 * ps, 1046.5 * ps, 1567.98 * ps],
            [0.36, 0.32, 0.30, 0.26, 0.18], [0.22, 0.19, 0.16, 0.13, 0.10], rng, stereo_detune=1.005
        )
        tot += _master_and_save(np.column_stack((gust_l, gust_r)) + halo * 0.92, fname, room_wet=0.26, room_rt60=0.90)

    n = int(SR * 1.10)
    t = np.arange(n, dtype=np.float64) / SR
    # Radiant harmonic beam chord + celestial solar pillar impact
    choir = ss.synth_modal_bank(
        n, [261.63, 392.0, 523.25, 659.25, 783.99, 1046.5, 1318.5, 2093.0],
        [0.42, 0.38, 0.44, 0.36, 0.32, 0.28, 0.22, 0.16],
        [0.65, 0.66, 0.54, 0.46, 0.40, 0.32, 0.26, 0.18], rng, stereo_detune=1.004
    )
    dt = np.maximum(0.0, t - 0.18)
    m = (t >= 0.18).astype(np.float64)
    beam = _bp(rng.standard_normal(n), 900, 7400) * np.exp(-dt / 0.26) * m * 0.66
    sub = np.sin(math.tau * np.cumsum(48.0 + 150.0 * np.exp(-dt / 0.03)) / SR) * np.exp(-dt / 0.24) * m * 0.95
    st = choir * 1.15 + np.column_stack((beam + sub, beam * 0.96 + sub))
    tot += _master_and_save(st, "seraphine_super.ogg", peak_db=-1.0, room_wet=0.38, room_rt60=1.45)

    # ------------------------------------------------------------------
    # 5. NYX — Mourning Star Amethyst Skull Scythe (2 takes) & Spectral Requiem
    # ------------------------------------------------------------------
    for vi, (ps, fname) in enumerate(((1.0, "nyx_swing.ogg"), (0.93, "nyx_swing_1.ogg"))):
        n = int(SR * 0.40)
        t = np.arange(n, dtype=np.float64) / SR
        u = t / (n / SR)
        # Wide sweeping curved scythe reap + eerie amethyst void whistle
        fc = (1650.0 * ps) * np.exp(-t / 0.13) + 260.0
        reap_l = ss.zdf_svf(rng.standard_normal(n), fc, q=2.6, mode=1) * (np.sin(u * math.pi) ** 0.95) * 0.92
        reap_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.10, q=2.6, mode=1) * (np.sin(u * math.pi) ** 0.95) * 0.92
        wail = np.sin(math.tau * (440.0 * ps * t + 35.0 * np.sin(math.tau * 7.5 * t) / 45.0)) * np.sin(u * math.pi) * 0.36
        steel = ss.synth_modal_bank(n, [622.25 * ps, 932.33 * ps, 1480.0 * ps], [0.34, 0.28, 0.20], [0.16, 0.12, 0.08], rng)
        tot += _master_and_save(np.column_stack((reap_l + wail, reap_r + wail * 0.92)) + steel, fname, room_wet=0.25, room_rt60=0.95)

    n = int(SR * 1.10)
    t = np.arange(n, dtype=np.float64) / SR
    # Haunting dissonant tritone void bell + spectral amethyst vortex
    void_bell = ss.synth_modal_bank(
        n, [155.56, 220.0, 311.13, 440.0, 622.25, 932.33, 1318.5],
        [0.48, 0.44, 0.40, 0.34, 0.28, 0.22, 0.15],
        [0.68, 0.56, 0.48, 0.38, 0.30, 0.22, 0.16], rng, stereo_detune=1.008
    )
    fc_v = 340.0 + 2600.0 * np.sin(math.pi * t / t[-1])
    vort_l = ss.zdf_svf(rng.standard_normal(n), fc_v, q=3.8, mode=1) * np.sin(math.pi * t / t[-1]) * 0.66
    vort_r = ss.zdf_svf(rng.standard_normal(n), fc_v * 1.14, q=3.8, mode=1) * np.sin(math.pi * t / t[-1]) * 0.66
    sub = np.sin(math.tau * np.cumsum(38.0 + 130.0 * np.exp(-t / 0.06)) / SR) * np.exp(-t / 0.36) * 0.92
    st = void_bell * 1.12 + np.column_stack((vort_l + sub, vort_r + sub))
    tot += _master_and_save(st, "nyx_super.ogg", peak_db=-1.0, room_wet=0.38, room_rt60=1.45)

    # ------------------------------------------------------------------
    # 6. VESPER — Rosethorn Aristocratic Rapier (2 takes) & Crimson Rose Maelstrom
    # ------------------------------------------------------------------
    for vi, (ps, fname) in enumerate(((1.0, "vesper_swing.ogg"), (1.10, "vesper_swing_1.ogg"))):
        n = int(SR * 0.28)
        t = np.arange(n, dtype=np.float64) / SR
        # Ultra-fast whistling steel foil whip + crimson satin snap
        whip = np.sin(math.tau * (2400.0 * ps * t - 1350.0 * ps * t * t)) * np.exp(-t * 16.5) * 0.46
        air = _bp(rng.standard_normal(n), 2400 * ps, 8800 * ps) * np.exp(-t * 14.0) * 0.65
        foil = ss.synth_modal_bank(
            n, [1480.0 * ps, 2349.3 * ps, 3951.0 * ps, 6271.9 * ps],
            [0.44, 0.38, 0.28, 0.18], [0.095, 0.072, 0.052, 0.036], rng, stereo_detune=1.006
        )
        tot += _master_and_save(ss.make_stereo(whip + air, 0.16 if vi == 0 else -0.16) + foil, fname, room_wet=0.18, room_rt60=0.65)

    n = int(SR * 1.04)
    t = np.arange(n, dtype=np.float64) / SR
    st = np.zeros((n, 2), dtype=np.float64)
    # 5 lightning aristocratic rapier fleches panning L/R -> crimson blood-rose blossom finale!
    for idx, (t0, pan) in enumerate(((0.02, -0.66), (0.11, 0.66), (0.20, -0.60), (0.29, 0.60), (0.38, -0.30), (0.48, 0.0))):
        dt = np.maximum(0.0, t - t0)
        m = (t >= t0).astype(np.float64)
        sc = 1.0 + idx * 0.06
        foil = ss.synth_modal_bank(n, [1480 * sc, 2489 * sc, 4186 * sc], [0.46, 0.38, 0.28], [0.07, 0.05, 0.035], rng) * m[:, None]
        slash = _bp(rng.standard_normal(n), 2000, 8200) * np.exp(-dt * 20.0) * m * 0.66
        st += foil * (0.95 if idx < 5 else 1.45) + ss.make_stereo(slash, pan)
    dt = np.maximum(0.0, t - 0.48)
    m = (t >= 0.48).astype(np.float64)
    rose_ch = ss.synth_modal_bank(n, [329.63, 493.88, 659.25, 987.77, 1318.5], [0.44, 0.36, 0.34, 0.26, 0.18], [0.36, 0.30, 0.26, 0.20, 0.15], rng) * m[:, None]
    sub = np.sin(math.tau * np.cumsum(44.0 + 140.0 * np.exp(-dt / 0.03)) / SR) * np.exp(-dt / 0.22) * m * 0.90
    st += rose_ch + np.column_stack((sub, sub))
    tot += _master_and_save(st, "vesper_super.ogg", peak_db=-1.0, room_wet=0.32, room_rt60=1.20)

    # ------------------------------------------------------------------
    # 7. ALL 7 ELEMENTAL PROJECTILE LAUNCH CUES + ARCANE DETONATION
    # ------------------------------------------------------------------
    proj_specs = [
        ("proj_mireille.ogg",  [293.66, 587.33, 880.0, 1479.98], 1200.0, 3800.0, 0.34, 1.0),
        ("proj_lisette.ogg",   [1760.0, 2637.0, 3951.0, 5873.0], 2400.0, 7200.0, 0.30, 1.15),
        ("proj_isolde.ogg",    [2093.0, 2960.0, 4186.0, 6271.9], 2800.0, 8800.0, 0.34, 1.0),
        ("proj_akane.ogg",     [110.0, 220.0, 370.0, 620.0],     260.0,  2200.0, 0.38, 1.35),
        ("proj_seraphine.ogg", [523.25, 783.99, 1046.5, 2093.0], 1600.0, 6200.0, 0.36, 1.0),
        ("proj_nyx.ogg",       [311.13, 440.0, 622.25, 932.33],  600.0,  3400.0, 0.40, 1.1),
        ("proj_vesper.ogg",    [659.25, 987.77, 1479.98, 2637.0], 1800.0, 6600.0, 0.32, 1.0),
    ]
    for fname, freqs, f_lo, f_hi, dur, drive in proj_specs:
        n = int(SR * dur)
        t = np.arange(n, dtype=np.float64) / SR
        u = t / dur
        env = (np.sin(u * math.pi) ** 0.8) * np.exp(-t / (dur * 0.66))
        fc = f_lo + (f_hi - f_lo) * (1.0 - np.exp(-t / 0.045)) * np.exp(-t / 0.18)
        sw_l = ss.zdf_svf(rng.standard_normal(n), fc, q=2.5, mode=1) * env * 0.85
        sw_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.10, q=2.5, mode=1) * env * 0.85
        ring = ss.synth_modal_bank(n, freqs, [0.42, 0.34, 0.26, 0.18], [0.16, 0.13, 0.10, 0.07], rng, stereo_detune=1.007)
        sub = np.sin(math.tau * np.cumsum(55.0 + 130.0 * np.exp(-t / 0.02)) / SR) * np.exp(-t / 0.09) * 0.55
        st = np.tanh((np.column_stack((sw_l + sub, sw_r + sub)) + ring * 0.95) * drive)
        tot += _master_and_save(st, fname, peak_db=-1.6, room_wet=0.24, room_rt60=0.80)

    # Shared Elemental Projectile Impact Detonation
    n = int(SR * 0.36)
    t = np.arange(n, dtype=np.float64) / SR
    sub = np.sin(math.tau * np.cumsum(42.0 + 185.0 * np.exp(-t / 0.018)) / SR) * np.exp(-t / 0.13) * 1.15
    burst_l = _bp(rng.standard_normal(n), 500, 6200) * np.exp(-t / 0.055) * 0.88
    burst_r = _bp(rng.standard_normal(n), 620, 6800) * np.exp(-t / 0.055) * 0.88
    shimmer = ss.synth_modal_bank(n, [880.0, 1479.98, 2349.3, 3951.0], [0.38, 0.30, 0.24, 0.16], [0.16, 0.12, 0.09, 0.06], rng)
    tot += _master_and_save(np.column_stack((sub + burst_l, sub + burst_r)) + shimmer, "proj_impact.ogg", peak_db=-1.2, room_wet=0.25, room_rt60=0.85)

    print(f"Total character & projectile SFX subtotal: {tot / 1024:.1f} KB")
    return tot


if __name__ == "__main__":
    t0 = time.time()
    print("=== Queen's Battleground — AAA 7-Fighter Weapon, Super & Elemental Projectile SFX ===")
    build_all_character_sfx()
    print(f"Completed in {time.time() - t0:.2f}s")
