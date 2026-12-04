"""Studio 64-bit DSP synthesizer & mastering builder for the 6 new fighters' signature SFX.

Generates 12 compact stereo 44.1 kHz OGG Vorbis assets in data/audio/sfx/ matching engine/roster.py:
  - lisette_swing.ogg / lisette_super.ogg     (metallic tailoring shears snip & golden thread flurry)
  - isolde_swing.ogg / isolde_super.ogg       (glacial estoc whistle, frost chimes & ice spire eruption)
  - akane_swing.ogg / akane_super.ogg         (heavy iron war-maul sweep, fire roar & tectonic slam)
  - seraphine_swing.ogg / seraphine_super.ogg (angelic wing-gust, solar blade & celestial judgment)
  - nyx_swing.ogg / nyx_super.ogg             (curved spectral scythe reap & amethyst skull requiem)
  - vesper_swing.ogg / vesper_super.ogg       (aristocratic rapier fleche & crimson rose maelstrom)
"""
import math
import os
import sys
import numpy as np
from scipy.signal import butter, sosfilt
import soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX_DIR = os.path.join(ROOT, "data", "audio", "sfx")
SR = 44100


def _bp(x, lo, hi, order=2):
    sos = butter(order, [max(20.0, lo) / (SR * 0.5), min(SR * 0.48, hi) / (SR * 0.5)], btype="band", output="sos")
    return sosfilt(sos, x)


def _lp(x, cutoff, order=2):
    sos = butter(order, min(SR * 0.48, cutoff) / (SR * 0.5), btype="low", output="sos")
    return sosfilt(sos, x)


def _hp(x, cutoff, order=2):
    sos = butter(order, max(20.0, cutoff) / (SR * 0.5), btype="high", output="sos")
    return sosfilt(sos, x)


def _stereo_pan(mono, pan=0.0):
    a = (pan + 1.0) * math.pi * 0.25
    return np.stack([mono * math.cos(a), mono * math.sin(a)], axis=1)


def _master_and_save(st, fname, target_peak=0.78):
    # High-pass sub-25 Hz to eliminate DC drift
    st = np.stack([_hp(st[:, 0], 26.0, 2), _hp(st[:, 1], 26.0, 2)], axis=1)
    # Soft analog saturation glue
    st = np.tanh(st * 1.18) / math.tanh(1.18)
    # Clean fade-in (3 ms) & fade-out (25 ms) for zero click
    fi = min(len(st) // 4, int(SR * 0.003))
    fo = min(len(st) // 3, int(SR * 0.028))
    if fi > 1:
        st[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
    if fo > 1:
        st[-fo:] *= np.linspace(1.0, 0.0, fo)[:, None]
    # Remove any residual mean DC & normalize cleanly
    st -= np.mean(st, axis=0, keepdims=True)
    pk = float(np.max(np.abs(st)))
    if pk > 1e-6:
        st = st * (target_peak / pk)
    out_path = os.path.join(SFX_DIR, fname)
    sf.write(out_path, st.astype(np.float32), SR, format="OGG", subtype="VORBIS")
    print(f"Mastered {fname:22s} | {len(st)/SR:.2f}s | {os.path.getsize(out_path):6d} bytes")


def _modal_ring(t, freqs, decays, amps, detune=1.003):
    L = np.zeros_like(t)
    R = np.zeros_like(t)
    for f, d, a in zip(freqs, decays, amps):
        env = np.exp(-t * d)
        L += np.sin(math.tau * f * t) * env * a
        R += np.sin(math.tau * f * detune * t + 0.35) * env * a
    return np.stack([L, R], axis=1)


def build_all_character_sfx():
    os.makedirs(SFX_DIR, exist_ok=True)
    rng = np.random.default_rng(20261204)

    # 1. LISETTE — Tailoring Shears Snip & Gilded Guillotine Flurry
    t = np.arange(int(SR * 0.30)) / SR
    n = rng.standard_normal(len(t))
    scrape = _bp(n, 2200, 6400) * np.exp(-((t - 0.05) / 0.045) ** 2) * 0.75
    snip_t = np.maximum(0.0, t - 0.085)
    snip_env = (t >= 0.085).astype(np.float64)
    snip_click = _modal_ring(snip_t, [1980, 3140, 4890, 7420], [34, 42, 55, 72], [0.55, 0.48, 0.36, 0.24]) * snip_env[:, None]
    silk = _bp(n, 900, 3200) * np.exp(-t * 11.0) * 0.35
    _master_and_save(_stereo_pan(scrape + silk, -0.15) + snip_click * 1.25, "lisette_swing.ogg")

    t = np.arange(int(SR * 0.92)) / SR
    st = np.zeros((len(t), 2))
    for idx, (t0, pan) in enumerate(((0.02, -0.65), (0.14, 0.65), (0.26, -0.55), (0.38, 0.55), (0.50, 0.0))):
        dt = np.maximum(0.0, t - t0)
        m = (t >= t0).astype(np.float64)
        pitch = 1.0 + idx * 0.07
        ring = _modal_ring(dt, [1850 * pitch, 2980 * pitch, 4620 * pitch, 6900 * pitch],
                           [28, 36, 44, 58], [0.5, 0.42, 0.32, 0.22]) * m[:, None]
        swish = _bp(rng.standard_normal(len(t)), 1400, 5200) * np.exp(-dt * 18.0) * m * 0.45
        st += ring * (1.0 if idx < 4 else 1.55) + _stereo_pan(swish, pan)
    # Gilded shimmering finale chime
    dt = np.maximum(0.0, t - 0.50)
    m = (t >= 0.50).astype(np.float64)
    st += _modal_ring(dt, [1174.7, 1760.0, 2349.3, 3520.0], [5.5, 6.2, 7.5, 9.0], [0.42, 0.35, 0.28, 0.20]) * m[:, None]
    _master_and_save(st, "lisette_super.ogg")

    # 2. ISOLDE — Glacial Estoc Whistle & Whiteout Ice Spire Coronation
    t = np.arange(int(SR * 0.36)) / SR
    n = rng.standard_normal(len(t))
    whistle = np.sin(math.tau * (1850.0 * t - 950.0 * t * t)) * np.exp(-t * 14.0) * 0.38
    frost_air = _bp(n, 3200, 9600) * np.exp(-t * 9.5) * 0.55
    crystal = _modal_ring(t, [2093.0, 2793.8, 3729.3, 5274.0, 6644.9], [14, 18, 22, 28, 35], [0.45, 0.38, 0.32, 0.24, 0.16], detune=1.006)
    _master_and_save(_stereo_pan(whistle + frost_air, 0.12) + crystal, "isolde_swing.ogg")

    t = np.arange(int(SR * 1.00)) / SR
    n = rng.standard_normal(len(t))
    blizz_l = _bp(n, 700, 4800) * np.sin(math.pi * t / t[-1]) ** 0.7 * 0.45
    blizz_r = _bp(rng.standard_normal(len(t)), 900, 5600) * np.sin(math.pi * t / t[-1]) ** 0.7 * 0.45
    st = np.stack([blizz_l, blizz_r], axis=1)
    # 3 surging crystalline ice-spire eruptions!
    for t0, base_f, pan in ((0.06, 1568.0, -0.5), (0.28, 1975.5, 0.5), (0.50, 2349.3, 0.0)):
        dt = np.maximum(0.0, t - t0)
        m = (t >= t0).astype(np.float64)
        crack = _bp(rng.standard_normal(len(t)), 1600, 8200) * np.exp(-dt * 26.0) * m * 0.75
        sub = np.sin(math.tau * (120.0 * dt - 65.0 * dt * dt)) * np.exp(-dt * 12.0) * m * 0.65
        spires = _modal_ring(dt, [base_f, base_f * 1.498, base_f * 2.12, base_f * 2.98],
                             [7.5, 9.5, 12.0, 16.0], [0.48, 0.38, 0.28, 0.20], detune=1.008) * m[:, None]
        st += spires + _stereo_pan(crack + sub, pan)
    _master_and_save(st, "isolde_super.ogg")

    # 3. AKANE — Heavy Iron War-Maul Sweep & Volcanic Cataclysm Smash
    t = np.arange(int(SR * 0.40)) / SR
    n = rng.standard_normal(len(t))
    maul_air = _bp(n, 90, 520) * np.exp(-((t - 0.10) / 0.085) ** 2) * 1.25
    fire = _bp(n, 450, 3200) * np.exp(-t * 6.5) * 0.55
    iron_thud = np.sin(math.tau * (155.0 * t - 120.0 * t * t)) * np.exp(-t * 11.5) * 0.85
    iron_ring = _modal_ring(t, [295.0, 512.0, 842.0], [12, 16, 22], [0.42, 0.28, 0.16])
    _master_and_save(_stereo_pan(maul_air + fire + iron_thud, 0.0) + iron_ring, "akane_swing.ogg")

    t = np.arange(int(SR * 1.04)) / SR
    n1 = rng.standard_normal(len(t))
    n2 = rng.standard_normal(len(t))
    # Rising forge charge (0..0.32s) -> Cataclysmic seismic slam at t=0.32s!
    charge = _bp(n1, 180, 1400) * np.clip(t / 0.32, 0.0, 1.0) * (t < 0.34) * 0.55
    dt = np.maximum(0.0, t - 0.30)
    m = (t >= 0.30).astype(np.float64)
    seismic = np.sin(math.tau * (135.0 * dt - 85.0 * np.minimum(dt, 0.45) ** 2)) * np.exp(-dt * 4.8) * m * 1.35
    roar_l = _bp(n1, 120, 2400) * np.exp(-dt * 3.8) * m * 0.95
    roar_r = _bp(n2, 160, 2800) * np.exp(-dt * 3.6) * m * 0.95
    gong = _modal_ring(dt, [196.0, 311.1, 478.0, 740.0], [4.0, 5.2, 7.0, 10.0], [0.50, 0.35, 0.24, 0.15]) * m[:, None]
    st = _stereo_pan(charge + seismic, 0.0) + np.stack([roar_l, roar_r], axis=1) + gong
    _master_and_save(st, "akane_super.ogg")

    # 4. SERAPHINE — Wing-Gust Solar Blade & Celestial Judgment Halo
    t = np.arange(int(SR * 0.38)) / SR
    n = rng.standard_normal(len(t))
    wing_gust = _bp(n, 280, 1800) * np.exp(-((t - 0.07) / 0.065) ** 2) * 0.72
    solar_slice = _modal_ring(t, [587.3, 880.0, 1318.5, 1760.0, 2637.0], [10, 12, 15, 18, 24], [0.35, 0.42, 0.36, 0.28, 0.18], detune=1.004)
    _master_and_save(_stereo_pan(wing_gust, 0.0) + solar_slice, "seraphine_swing.ogg")

    t = np.arange(int(SR * 1.05)) / SR
    # Radiant celestial judgment chord bloom + descending holy light pillar burst
    env_pad = np.sin(math.pi * np.clip(t / 1.02, 0.0, 1.0)) ** 0.8
    choir = _modal_ring(t, [293.66, 440.0, 587.33, 739.99, 880.0, 1174.66, 1479.98],
                        [2.2, 2.5, 2.8, 3.2, 3.6, 4.4, 5.4],
                        [0.36, 0.42, 0.40, 0.34, 0.30, 0.22, 0.16], detune=1.005) * (0.45 + 0.55 * env_pad[:, None])
    dt = np.maximum(0.0, t - 0.24)
    m = (t >= 0.24).astype(np.float64)
    pillar = np.sin(math.tau * (165.0 * dt - 80.0 * np.minimum(dt, 0.4) ** 2)) * np.exp(-dt * 6.5) * m * 0.85
    shimmer = _bp(rng.standard_normal(len(t)), 2600, 9200) * np.exp(-dt * 4.5) * m * 0.45
    _master_and_save(choir + _stereo_pan(pillar, 0.0) + _stereo_pan(shimmer, 0.18), "seraphine_super.ogg")

    # 5. NYX — Spectral Scythe Reap & Requiem of Twin Skulls
    t = np.arange(int(SR * 0.40)) / SR
    n = rng.standard_normal(len(t))
    # Sweeping hollow scythe whoosh + spectral violet crackle
    reap = _bp(n, 260, 1350) * np.exp(-((t - 0.11) / 0.085) ** 2) * 1.05
    wisp = _modal_ring(t, [311.1, 466.2, 659.3, 1244.5], [8.5, 11.0, 14.0, 19.0], [0.42, 0.34, 0.26, 0.18], detune=1.012)
    crackle = _bp(n, 2400, 7200) * (np.abs(np.sin(t * 95.0)) ** 3) * np.exp(-t * 7.0) * 0.42
    _master_and_save(_stereo_pan(reap + crackle, -0.10) + wisp, "nyx_swing.ogg")

    t = np.arange(int(SR * 1.05)) / SR
    n1 = rng.standard_normal(len(t))
    n2 = rng.standard_normal(len(t))
    # Haunting gothic pentagram tritone drone + swirling ghostly skull wails L & R!
    drone = _modal_ring(t, [146.83, 207.65, 293.66, 415.30], [2.4, 2.8, 3.4, 4.2], [0.46, 0.40, 0.34, 0.25], detune=1.009)
    wail_l = np.sin(math.tau * (520.0 * t + 65.0 * np.sin(t * 14.0))) * np.exp(-((t - 0.34) / 0.22) ** 2) * 0.36
    wail_r = np.sin(math.tau * (585.0 * t - 70.0 * np.cos(t * 12.5))) * np.exp(-((t - 0.56) / 0.24) ** 2) * 0.36
    soul_fire = np.stack([_bp(n1, 500, 3800), _bp(n2, 650, 4400)], axis=1) * np.exp(-((t - 0.48) / 0.34) ** 2)[:, None] * 0.52
    _master_and_save(drone + np.stack([wail_l, wail_r], axis=1) + soul_fire, "nyx_super.ogg")

    # 6. VESPER — Aristocratic Rapier Fleche & Crimson Rose Maelstrom
    t = np.arange(int(SR * 0.34)) / SR
    n = rng.standard_normal(len(t))
    zip_f = np.sin(math.tau * (2600.0 * t - 1900.0 * t * t)) * np.exp(-t * 18.0) * 0.48
    petal_wind = _bp(n, 1100, 5400) * np.exp(-t * 10.5) * 0.65
    steel_ping = _modal_ring(t, [1396.9, 2217.5, 3520.0], [16, 22, 30], [0.42, 0.34, 0.24], detune=1.004)
    _master_and_save(_stereo_pan(zip_f + petal_wind, 0.14) + steel_ping, "vesper_swing.ogg")

    t = np.arange(int(SR * 1.00)) / SR
    n1 = rng.standard_normal(len(t))
    n2 = rng.standard_normal(len(t))
    # Swirling stereo-rotating crimson vortex + baroque minor stinger chords!
    rot_l = 0.5 + 0.5 * np.sin(t * math.tau * 4.5)
    rot_r = 0.5 + 0.5 * np.cos(t * math.tau * 4.5)
    vortex = np.stack([
        _bp(n1, 360, 2600) * rot_l,
        _bp(n2, 420, 3100) * rot_r,
    ], axis=1) * (np.sin(math.pi * t / t[-1]) ** 0.65)[:, None] * 0.78
    baroque = _modal_ring(t, [220.0, 261.63, 329.63, 415.30, 659.25], [2.8, 3.2, 3.6, 4.2, 5.5], [0.40, 0.36, 0.34, 0.28, 0.22], detune=1.006)
    dt = np.maximum(0.0, t - 0.52)
    m = (t >= 0.52).astype(np.float64)
    bloom = np.sin(math.tau * (145.0 * dt - 80.0 * np.minimum(dt, 0.35) ** 2)) * np.exp(-dt * 8.0) * m * 0.90
    _master_and_save(vortex + baroque + _stereo_pan(bloom, 0.0), "vesper_super.ogg")


if __name__ == "__main__":
    build_all_character_sfx()
