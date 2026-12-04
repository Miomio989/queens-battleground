"""AAA Studio Combat, Foley, Cathedral Bell, UI & Belfry Ambience SFX Synthesis Pipeline.

Generates 34 studio-mastered 44.1 kHz stereo OGG Vorbis SFX assets in ./data/audio/sfx/:
  - Multi-variant weapon swings (slash_light_0..2, slash_heavy_0..2, slash_thrust, slash_launcher)
  - Visceral impacts (hit_light_0..2, hit_heavy_0..2, hit_counter, kick_0..1)
  - Metallurgy & defense (guard_0..2, parry, guard_crush, clash)
  - Special arts & finishers (wave, super, ko, ring_out)
  - Movement & wet-flagstone foley (dash, jump, land, knockdown)
  - Round flow & Japanese arcade UI (round, bell, victory, ui_move, ui_confirm, ui_cancel, ui_palette)
  - Seamless nocturnal cathedral ambience (belfry_ambience)

Run from repository root:
    python3 tools/build_sfx.py
"""
import math
import os
import sys
import time
import numpy as np
from scipy import signal

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from tools import synth_studio as ss

SR = ss.SR
SFX_DIR = os.path.join(BASE_DIR, "data", "audio", "sfx")


def _finalize_sfx(st, peak_db=-2.4, hp_hz=28.0, fade_out_ms=14.0, sr=SR):
    """DC clean, ultrasonic anti-codec rolloff, gentle peak normalize, smooth click-free tail."""
    x = np.asarray(st, dtype=np.float64)
    if x.ndim == 1:
        x = np.column_stack((x, x))
    x = x - np.mean(x, axis=0, keepdims=True)

    if hp_hz > 15.0:
        sos_hp = signal.butter(2, hp_hz, btype="high", fs=sr, output="sos")
        x[:, 0] = signal.sosfilt(sos_hp, x[:, 0])
        x[:, 1] = signal.sosfilt(sos_hp, x[:, 1])

    sos_lp = signal.butter(3, 17500.0, btype="low", fs=sr, output="sos")
    x[:, 0] = signal.sosfilt(sos_lp, x[:, 0])
    x[:, 1] = signal.sosfilt(sos_lp, x[:, 1])

    # Smooth micro fade-in (0.8 ms) & clean tail fade-out
    fi = min(len(x) // 8, max(8, int(0.0008 * sr)))
    fo = min(len(x) // 3, max(32, int(fade_out_ms * 0.001 * sr)))
    if fi > 2:
        x[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
    if fo > 4:
        x[-fo:] *= (np.linspace(1.0, 0.0, fo) ** 1.5)[:, None]

    # Soft ceiling & normalize to target peak_db
    pk = float(np.max(np.abs(x))) + 1e-12
    target = ss.db_to_lin(min(peak_db, -3.2))
    x *= (target / pk)
    return x


def _add_stone_room(st, wet_amt=0.18, rt60=0.65, hp_hz=380.0):
    """Subtle Saint Veronika's Belfry stone cathedral early reflections & stereo bloom."""
    wet = ss.fx_reverb_stereo(st, rt60=rt60, damp=0.48, predelay_ms=11.0, hp_hz=hp_hz)
    return st + wet * wet_amt


def _modal_metal(n, freqs, amps, decays, rng, phase_jitter=True, sr=SR):
    """Synthesize physically-modeled inharmonic steel/bronze modal resonance."""
    t = np.arange(n, dtype=np.float64) / sr
    out = np.zeros(n, dtype=np.float64)
    for f, a, dec in zip(freqs, amps, decays):
        ph = rng.uniform(0.0, 2.0 * math.pi) if phase_jitter else 0.0
        # Dual micro-detuned mode pair produces natural steel/bell shimmer beating!
        out += a * (0.62 * np.sin(2.0 * math.pi * f * t + ph)
                    + 0.38 * np.sin(2.0 * math.pi * (f * 1.0032) * t + ph + 0.7)) * np.exp(-t / max(0.005, dec))
    return out


# ==============================================================================
# 1. WEAPON SWINGS (CARILLON ZWEIHANDER)
# ==============================================================================

def sfx_slash_light(variant=0):
    dur = 0.21 + 0.015 * variant
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    rng = np.random.default_rng(1000 + variant * 37)
    pitch_mul = (0.94, 1.0, 1.09)[variant]

    # Sweeping Doppler air shear (stereo L->R or R->L swipe!)
    env = (np.sin(np.clip(u * 1.15, 0.0, 1.0) * math.pi) ** 1.35) * np.exp(-u * 1.6)
    fc_air = (2400.0 * np.exp(-u * 2.2) + 340.0) * pitch_mul
    n_l = ss.zdf_svf(rng.standard_normal(n), fc_air, q=1.8, mode=1)
    n_r = ss.zdf_svf(rng.standard_normal(n), fc_air * 1.06, q=1.8, mode=1)

    # Cold Damascus steel edge sing
    f_edge = (1650.0 - 780.0 * u) * pitch_mul
    edge = np.sin(2.0 * math.pi * np.cumsum(f_edge) / SR) * np.exp(-t / 0.065) * 0.22
    edge2 = np.sin(2.0 * math.pi * np.cumsum(f_edge * 2.38) / SR) * np.exp(-t / 0.042) * 0.12

    # Crisp gauntlet/cloth whip onset
    whip = ss.zdf_svf(rng.standard_normal(n), np.full(n, 4800.0), q=1.2, mode=1) * np.exp(-t / 0.018) * 0.35

    pan_traj = np.linspace(-0.45, 0.45, n) * (1.0 if variant % 2 == 0 else -1.0)
    ang = (pan_traj + 1.0) * (math.pi * 0.25)
    body = (edge + edge2 + whip) * env
    st = np.column_stack((
        n_l * env * 0.85 + body * np.cos(ang),
        n_r * env * 0.85 + body * np.sin(ang),
    ))
    st = _add_stone_room(st, wet_amt=0.14, rt60=0.45)
    return _finalize_sfx(st, peak_db=-2.2, hp_hz=120.0)


def sfx_slash_heavy(variant=0):
    dur = 0.36 + 0.02 * variant
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    rng = np.random.default_rng(1100 + variant * 41)
    pitch_mul = (0.93, 1.0, 1.07)[variant]

    env = (np.sin(np.clip(u * 1.08, 0.0, 1.0) * math.pi) ** 1.1) * (1.0 - 0.35 * u)
    # Massive low air pressure whoosh (Zweihander weight!)
    fc_lo = (420.0 * np.exp(-u * 1.8) + 95.0) * pitch_mul
    fc_hi = (1900.0 * np.exp(-u * 2.4) + 260.0) * pitch_mul
    air_l = (ss.zdf_svf(rng.standard_normal(n), fc_lo, q=1.4, mode=1) * 0.85
             + ss.zdf_svf(rng.standard_normal(n), fc_hi, q=2.1, mode=1) * 0.65)
    air_r = (ss.zdf_svf(rng.standard_normal(n), fc_lo * 1.03, q=1.4, mode=1) * 0.85
             + ss.zdf_svf(rng.standard_normal(n), fc_hi * 0.96, q=2.1, mode=1) * 0.65)

    # Sub-air pressure sweep + ringing steel fuller whistle
    sub_f = (138.0 - 76.0 * u) * pitch_mul
    sub = np.sin(2.0 * math.pi * np.cumsum(sub_f) / SR) * 0.42
    whistle_f = (760.0 - 410.0 * u) * pitch_mul
    whistle = (np.sin(2.0 * math.pi * np.cumsum(whistle_f) / SR) * 0.24
               + np.sin(2.0 * math.pi * np.cumsum(whistle_f * 2.71) / SR) * 0.14 * np.exp(-t / 0.11))

    pan_traj = np.linspace(-0.55, 0.55, n) * (1.0 if variant % 2 == 0 else -1.0)
    ang = (pan_traj + 1.0) * (math.pi * 0.25)
    core = np.tanh((sub + whistle) * 1.3) * env
    st = np.column_stack((
        air_l * env * 0.82 + core * np.cos(ang),
        air_r * env * 0.82 + core * np.sin(ang),
    ))
    st = _add_stone_room(st, wet_amt=0.20, rt60=0.65)
    return _finalize_sfx(st, peak_db=-1.6, hp_hz=45.0)


def sfx_slash_thrust():
    dur = 0.28
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    rng = np.random.default_rng(1201)

    # Needle-sharp piercing air rip + metallic steel draw zing!
    fc = 4200.0 * np.exp(-u * 3.0) + 480.0
    rip_l = ss.zdf_svf(rng.standard_normal(n), fc, q=2.6, mode=1) * np.exp(-t / 0.085)
    rip_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.05, q=2.6, mode=1) * np.exp(-t / 0.085)
    zing = _modal_metal(n, [1480.0, 2760.0, 4420.0, 6180.0], [0.28, 0.24, 0.18, 0.12],
                        [0.12, 0.09, 0.07, 0.05], rng)
    sub = np.sin(2.0 * math.pi * np.cumsum(165.0 - 100.0 * u) / SR) * np.exp(-t / 0.07) * 0.35
    st = np.column_stack((rip_l * 0.85 + zing * 0.65 + sub, rip_r * 0.85 + zing * 0.58 + sub))
    st = _add_stone_room(st, wet_amt=0.18, rt60=0.55)
    return _finalize_sfx(st, peak_db=-1.8, hp_hz=60.0)


def sfx_slash_launcher():
    dur = 0.34
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    rng = np.random.default_rng(1202)

    # Ascending air-shear sweep (visual upward lift!)
    env = (np.sin(u * math.pi) ** 0.9) * (1.0 - 0.2 * u)
    fc = 320.0 + 3600.0 * (u ** 1.3)
    w_l = ss.zdf_svf(rng.standard_normal(n), fc, q=2.2, mode=1)
    w_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.08, q=2.2, mode=1)
    rise_f = 240.0 + 980.0 * (u ** 1.4)
    shimmer = (np.sin(2.0 * math.pi * np.cumsum(rise_f) / SR) * 0.28
               + np.sin(2.0 * math.pi * np.cumsum(rise_f * 1.5) / SR) * 0.18)
    st = np.column_stack(((w_l * 0.58 + shimmer) * env, (w_r * 0.58 + shimmer) * env))
    st = _add_stone_room(st, wet_amt=0.20, rt60=0.65)
    return _finalize_sfx(st, peak_db=-1.8, hp_hz=80.0)


# ==============================================================================
# 2. WEAPON & MARTIAL IMPACTS (SAMURAI SHODOWN / SOULCALIBUR WEIGHT)
# ==============================================================================

def sfx_hit_light(variant=0):
    dur = 0.22
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(2000 + variant * 53)
    pm = (0.94, 1.0, 1.08)[variant]

    # Tight punchy torso body thump
    f_body = (225.0 * pm) * np.exp(-t / 0.016) + 56.0
    body = np.sin(2.0 * math.pi * np.cumsum(f_body) / SR) * np.exp(-t / 0.048)

    # Crisp blade-bite high-mid transient + leather slap
    noise = rng.standard_normal(n)
    bite_l = ss.zdf_svf(noise, np.full(n, 3200.0 * pm), q=1.1, mode=1) * np.exp(-t / 0.022)
    bite_r = ss.zdf_svf(rng.standard_normal(n), np.full(n, 3450.0 * pm), q=1.1, mode=1) * np.exp(-t / 0.024)

    # Razor steel slice ring
    steel = _modal_metal(n, [1750.0 * pm, 3420.0 * pm], [0.22, 0.14], [0.055, 0.038], rng)

    st = np.column_stack((
        np.tanh((body * 0.95 + bite_l * 0.85 + steel) * 1.55),
        np.tanh((body * 0.95 + bite_r * 0.85 + steel * 0.92) * 1.55),
    ))
    st = _add_stone_room(st, wet_amt=0.14, rt60=0.45)
    return _finalize_sfx(st, peak_db=-2.4, hp_hz=35.0)


def sfx_hit_heavy(variant=0):
    dur = 0.42
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(2100 + variant * 59)
    pm = (0.93, 1.0, 1.06)[variant]

    # Seismic sub-impact boom (chest slam!)
    f_sub = (180.0 * pm) * np.exp(-t / 0.024) + 42.0
    sub = np.sin(2.0 * math.pi * np.cumsum(f_sub) / SR) * np.exp(-t / 0.13)

    # Visceral saturated flesh/armor rending crunch
    cr_l = ss.zdf_svf(rng.standard_normal(n), np.linspace(3800.0, 680.0, n), q=1.0, mode=0) * np.exp(-t / 0.055)
    cr_r = ss.zdf_svf(rng.standard_normal(n), np.linspace(3550.0, 720.0, n), q=1.0, mode=0) * np.exp(-t / 0.058)

    # Samurai Shodown cold steel rending edge shimmer
    steel = _modal_metal(n, [1180.0 * pm, 2340.0 * pm, 3920.0 * pm, 5850.0 * pm],
                         [0.24, 0.22, 0.16, 0.10], [0.14, 0.10, 0.075, 0.048], rng)

    st = np.column_stack((
        np.tanh((sub * 1.10 + cr_l * 0.92 + steel * 0.58) * 1.75),
        np.tanh((sub * 1.10 + cr_r * 0.92 + steel * 0.68) * 1.75),
    ))
    st = _add_stone_room(st, wet_amt=0.22, rt60=0.75)
    return _finalize_sfx(st, peak_db=-1.0, hp_hz=30.0)


def sfx_hit_counter():
    """BlazBlue / Tekken unmistakable FATAL COUNTER whip-crack + electric chime accent."""
    dur = 0.44
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(2201)

    # Razor whip-crack transient
    crack_l = ss.zdf_svf(rng.standard_normal(n), np.full(n, 4400.0), q=1.6, mode=1) * np.exp(-t / 0.015)
    crack_r = ss.zdf_svf(rng.standard_normal(n), np.full(n, 4800.0), q=1.6, mode=1) * np.exp(-t / 0.015)
    # Punchy octave sub-hit
    sub = np.sin(2.0 * math.pi * np.cumsum(260.0 * np.exp(-t / 0.015) + 48.0) / SR) * np.exp(-t / 0.12)
    # Blazing counter metallic chime (F#5 + C#6 + F#6)
    chime = _modal_metal(n, [740.0, 1108.7, 1480.0, 2217.5, 2960.0],
                         [0.32, 0.30, 0.26, 0.20, 0.14], [0.26, 0.22, 0.18, 0.14, 0.10], rng)
    st = np.column_stack((
        np.tanh((sub * 0.95 + crack_l * 0.90 + chime * 0.75) * 1.5),
        np.tanh((sub * 0.95 + crack_r * 0.90 + chime * 0.80) * 1.5),
    ))
    st = _add_stone_room(st, wet_amt=0.25, rt60=0.85)
    return _finalize_sfx(st, peak_db=-1.1, hp_hz=32.0)


def sfx_kick(variant=0):
    dur = 0.26
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(2300 + variant * 47)
    pm = (0.95, 1.06)[variant]

    # Heavy heel-boot chest slam + leather snap + subtle gothic poleyn steel clink
    f_body = (210.0 * pm) * np.exp(-t / 0.018) + 48.0
    body = np.sin(2.0 * math.pi * np.cumsum(f_body) / SR) * np.exp(-t / 0.072)
    slap_l = ss.zdf_svf(rng.standard_normal(n), np.full(n, 1650.0 * pm), q=1.0, mode=1) * np.exp(-t / 0.025)
    slap_r = ss.zdf_svf(rng.standard_normal(n), np.full(n, 1820.0 * pm), q=1.0, mode=1) * np.exp(-t / 0.025)
    clink = _modal_metal(n, [980.0 * pm, 2410.0 * pm], [0.12, 0.09], [0.05, 0.035], rng)
    st = np.column_stack((
        np.tanh((body * 1.1 + slap_l * 0.58 + clink) * 1.55),
        np.tanh((body * 1.1 + slap_r * 0.58 + clink * 0.9) * 1.55),
    ))
    st = _add_stone_room(st, wet_amt=0.16, rt60=0.50)
    return _finalize_sfx(st, peak_db=-1.3, hp_hz=32.0)


# ==============================================================================
# 3. METALLURGY: GUARD CLANG, IRON REPEL PARRY, GUARD SHATTER, BLADE CLASH
# ==============================================================================

def sfx_guard(variant=0):
    dur = 0.30
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(3000 + variant * 61)
    pm = (0.93, 1.0, 1.08)[variant]

    # Real Euler-Bernoulli steel sword bar partials (1.0, 2.756, 5.404, 8.933)
    f0 = 640.0 * pm
    clang_l = _modal_metal(n, [f0, f0 * 1.84, f0 * 2.756, f0 * 4.18, f0 * 5.404, f0 * 7.82],
                           [0.40, 0.34, 0.30, 0.22, 0.16, 0.10],
                           [0.14, 0.11, 0.09, 0.07, 0.055, 0.04], rng)
    clang_r = _modal_metal(n, [f0 * 1.01, f0 * 1.82, f0 * 2.77, f0 * 4.14, f0 * 5.44, f0 * 7.75],
                           [0.40, 0.34, 0.30, 0.22, 0.16, 0.10],
                           [0.14, 0.11, 0.09, 0.07, 0.055, 0.04], rng)
    # Stopping impact thud + hot spark burst
    thud = np.sin(2.0 * math.pi * (145.0 * pm) * t) * np.exp(-t / 0.025) * 0.48
    sparks = ss.zdf_svf(rng.standard_normal(n), np.full(n, 6800.0), q=1.2, mode=1) * np.exp(-t / 0.014) * 0.45

    st = np.column_stack((np.tanh((clang_l + thud + sparks) * 1.35),
                          np.tanh((clang_r + thud + sparks * 0.85) * 1.35)))
    st = _add_stone_room(st, wet_amt=0.22, rt60=0.65)
    return _finalize_sfx(st, peak_db=-1.5, hp_hz=48.0)


def sfx_parry():
    """IRON REPEL! Soulcalibur Guard Impact / Sekiro Deflect blazing harmonic steel bloom!"""
    dur = 0.58
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(3101)

    # Luminous pure resonant harmonic ring (F#5, C#6, F#6, A#6, C#7!)
    ring_l = _modal_metal(n, [739.99, 1108.73, 1479.98, 1864.66, 2217.46, 3322.44, 4434.92],
                          [0.34, 0.36, 0.32, 0.24, 0.22, 0.16, 0.12],
                          [0.42, 0.38, 0.34, 0.26, 0.22, 0.16, 0.11], rng)
    ring_r = _modal_metal(n, [741.5, 1106.5, 1483.2, 1861.0, 2221.8, 3317.0, 4442.0],
                          [0.34, 0.36, 0.32, 0.24, 0.22, 0.16, 0.12],
                          [0.42, 0.38, 0.34, 0.26, 0.22, 0.16, 0.11], rng)

    # Sharp metallic strike transient + resonant vacuum air pulse
    strike = ss.zdf_svf(rng.standard_normal(n), np.full(n, 5800.0), q=1.4, mode=1) * np.exp(-t / 0.016) * 0.65
    punch = np.sin(2.0 * math.pi * np.cumsum(310.0 * np.exp(-t / 0.015) + 65.0) / SR) * np.exp(-t / 0.09) * 0.55

    st = np.column_stack((np.tanh((ring_l + strike + punch) * 1.28),
                          np.tanh((ring_r + strike * 0.92 + punch) * 1.28)))
    st = _add_stone_room(st, wet_amt=0.35, rt60=1.25)
    return _finalize_sfx(st, peak_db=-1.1, hp_hz=40.0)


def sfx_guard_crush():
    """GUARD SHATTER! Violent crystalline-steel shield fracture + pitch-diving collapse + sub boom."""
    dur = 0.68
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(3201)

    # Deep earth-shaking shatter sub-drop
    f_sub = 160.0 * np.exp(-t / 0.06) + 34.0
    sub = np.sin(2.0 * math.pi * np.cumsum(f_sub) / SR) * np.exp(-t / 0.24) * 0.95

    # Descending broken steel resonance
    f_col = 820.0 * np.exp(-t / 0.14) + 210.0
    collapse = (np.sin(2.0 * math.pi * np.cumsum(f_col) / SR) * 0.35
                + np.sin(2.0 * math.pi * np.cumsum(f_col * 1.63) / SR) * 0.26) * np.exp(-t / 0.22)

    # Multi-shard crystalline glass-steel debris scatter across stereo field!
    shards_l = np.zeros(n, dtype=np.float64)
    shards_r = np.zeros(n, dtype=np.float64)
    for k in range(18):
        onset = int(rng.uniform(0.0, 0.16) * SR)
        if onset >= n - 64:
            continue
        rem = n - onset
        lt = np.arange(rem, dtype=np.float64) / SR
        f_sh = rng.uniform(1800.0, 7600.0)
        shard = (np.sin(2.0 * math.pi * f_sh * lt) * 0.5
                 + np.sin(2.0 * math.pi * f_sh * 1.47 * lt) * 0.35
                 + rng.standard_normal(rem) * 0.25 * np.exp(-lt / 0.004)) * np.exp(-lt / rng.uniform(0.03, 0.11))
        gl, gr = ss.pan_gains(rng.uniform(-0.9, 0.9))
        amp = rng.uniform(0.14, 0.30) * math.exp(-onset / (0.14 * SR))
        shards_l[onset:] += shard * amp * gl
        shards_r[onset:] += shard * amp * gr

    burst = ss.zdf_svf(rng.standard_normal(n), np.full(n, 3800.0), q=1.0, mode=1) * np.exp(-t / 0.032) * 0.58
    st = np.column_stack((np.tanh((sub + collapse + burst + shards_l) * 1.42),
                          np.tanh((sub + collapse + burst * 0.9 + shards_r) * 1.42)))
    st = _add_stone_room(st, wet_amt=0.32, rt60=1.15)
    return _finalize_sfx(st, peak_db=-1.0, hp_hz=28.0)


def sfx_clash():
    """BLADE CLASH! Twin Zweihanders violently colliding with blazing spark shower!"""
    dur = 0.78
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(3301)

    # Dual staggered blade impact rings (P1 & P2 steel blades!)
    blade1 = _modal_metal(n, [698.0, 1175.0, 1920.0, 3140.0, 4880.0],
                          [0.36, 0.34, 0.28, 0.22, 0.16], [0.42, 0.34, 0.26, 0.19, 0.13], rng)
    blade2_raw = _modal_metal(n, [784.0, 1340.0, 2190.0, 3580.0, 5420.0],
                              [0.34, 0.32, 0.28, 0.20, 0.14], [0.40, 0.32, 0.25, 0.18, 0.12], rng)
    # 7ms micro-stagger between blades creates monstrous scrape realism!
    d7 = int(0.007 * SR)
    blade2 = np.zeros(n, dtype=np.float64)
    blade2[d7:] = blade2_raw[:-d7]

    # Intense white-hot spark crackle & sub-collision shock
    sub = np.sin(2.0 * math.pi * np.cumsum(210.0 * np.exp(-t / 0.022) + 52.0) / SR) * np.exp(-t / 0.14) * 0.65
    scrape_l = ss.zdf_svf(rng.standard_normal(n), np.linspace(6200.0, 2200.0, n), q=2.2, mode=1) * np.exp(-t / 0.055) * 0.58
    scrape_r = ss.zdf_svf(rng.standard_normal(n), np.linspace(5800.0, 2600.0, n), q=2.2, mode=1) * np.exp(-t / 0.060) * 0.58

    st = np.column_stack((
        np.tanh((blade1 * 0.85 + blade2 * 0.55 + sub + scrape_l) * 1.45),
        np.tanh((blade1 * 0.55 + blade2 * 0.85 + sub + scrape_r) * 1.45),
    ))
    st = _add_stone_room(st, wet_amt=0.38, rt60=1.35)
    return _finalize_sfx(st, peak_db=-1.0, hp_hz=35.0)


# ==============================================================================
# 4. SPECIAL ARTS, SUPER FLASH, K.O., RING OUT
# ==============================================================================

def sfx_wave():
    """CHOIR CRESCENT — Dark arcane plasma blade-wave projectile launch."""
    dur = 0.46
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    rng = np.random.default_rng(4001)

    env = (np.sin(np.clip(u * 1.15, 0.0, 1.0) * math.pi) ** 0.8) * np.exp(-u * 1.2)
    # FM dark plasma sweep + resonant supersaw crescent beam
    f_arr = 220.0 + 540.0 * np.sin(u * math.pi) * np.exp(-u * 0.6)
    ssaw = ss.osc_supersaw_stereo(f_arr, detune_cents=28.0, mix=0.85, stereo_spread=0.95, sr=SR, seed=40)
    fc = 420.0 + 4800.0 * np.sin(u * math.pi)
    beam = ss.zdf_svf_stereo(ssaw, fc, q=2.8, mode=1)
    # Sharp release wind-blade hiss + bass pulse
    hiss = ss.zdf_svf(rng.standard_normal(n), fc * 1.35, q=2.0, mode=1) * np.exp(-t / 0.14) * 0.45
    sub = np.sin(2.0 * math.pi * np.cumsum(140.0 - 75.0 * u) / SR) * np.exp(-t / 0.14) * 0.55

    st = np.column_stack((
        np.tanh((beam[:, 0] * 0.95 + hiss + sub) * env * 1.45),
        np.tanh((beam[:, 1] * 0.95 - hiss * 0.85 + sub) * env * 1.45),
    ))
    st = _add_stone_room(st, wet_amt=0.28, rt60=0.95)
    return _finalize_sfx(st, peak_db=-2.4, hp_hz=35.0)


def sfx_super():
    """LAST RITES — Anime-fighter stop-time Super Flash activation!
    Reversed vacuum inhale (0..130ms) -> seismic sub drop + dark gothic power-chord blast!
    """
    dur = 1.08
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(4101)

    drop_idx = int(0.13 * SR)
    st = np.zeros((n, 2), dtype=np.float64)

    # Phase 1: Reversed vacuum suction riser (0..130ms)
    nr = drop_idx
    tr = np.arange(nr, dtype=np.float64) / SR
    ur = tr / 0.13
    fc_r = 280.0 * ((6800.0 / 280.0) ** (ur ** 1.4))
    rev_l = ss.zdf_svf(rng.standard_normal(nr), fc_r, q=2.6, mode=1) * (ur ** 2.2) * 0.58
    rev_r = ss.zdf_svf(rng.standard_normal(nr), fc_r * 1.08, q=2.6, mode=1) * (ur ** 2.2) * 0.58
    st[:nr, 0] += rev_l
    st[:nr, 1] += rev_r

    # Phase 2: Colossal Sub Drop + Gothic Hypersaw Power Chord (D2 + A2 + D3 + F3 + A3 + D4) + Belfry Halo!
    nd = n - drop_idx
    td = np.arange(nd, dtype=np.float64) / SR
    f_sub = 135.0 * np.exp(-td / 0.085) + 36.7
    sub = np.sin(2.0 * math.pi * np.cumsum(f_sub) / SR) * np.exp(-td / 0.44) * 0.92

    chord_st = np.zeros((nd, 2), dtype=np.float64)
    for idx_n, mn in enumerate((50, 57, 62, 65, 69, 74)):
        f_arr = np.full(nd, float(ss.midi_to_hz(mn)), dtype=np.float64)
        chord_st += ss.osc_supersaw_stereo(f_arr, detune_cents=26.0, mix=0.82, stereo_spread=0.95, sr=SR, seed=idx_n + 7) / 6.0
    fc_c = 5600.0 * np.exp(-td / 0.24) + 540.0
    chord_st = ss.zdf_svf_stereo(chord_st, fc_c, q=1.3, mode=0) * (np.exp(-td / 0.48)[:, None] * 1.45)

    bell_halo = _modal_metal(nd, [293.66, 587.33, 880.0, 1174.66], [0.22, 0.24, 0.16, 0.12],
                             [0.65, 0.52, 0.36, 0.25], rng)
    impact_cr = ss.zdf_svf(rng.standard_normal(nd), np.full(nd, 2800.0), q=1.0, mode=1) * np.exp(-td / 0.03) * 0.55

    st[drop_idx:, 0] += np.tanh((sub + chord_st[:, 0] + bell_halo + impact_cr) * 1.38)
    st[drop_idx:, 1] += np.tanh((sub + chord_st[:, 1] + bell_halo * 0.92 + impact_cr * 0.9) * 1.38)
    st = _add_stone_room(st, wet_amt=0.38, rt60=1.55)
    return _finalize_sfx(st, peak_db=-0.9, hp_hz=28.0, fade_out_ms=35.0)


def sfx_ko():
    """K.O. / FATAL FINISH! Seismic slow-mo time-dilation sub drop + metallic shockwave + belfry toll."""
    dur = 1.25
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(4201)

    # Colossal slowing pitch-drop boom
    f_sub = 148.0 * np.exp(-t / 0.11) + 32.0
    sub = np.sin(2.0 * math.pi * np.cumsum(f_sub) / SR) * np.exp(-t / 0.55) * 1.05

    # Explosive initial fatal strike crunch
    cr_l = ss.zdf_svf(rng.standard_normal(n), np.linspace(4200.0, 320.0, n), q=1.0, mode=0) * np.exp(-t / 0.085) * 0.85
    cr_r = ss.zdf_svf(rng.standard_normal(n), np.linspace(3900.0, 360.0, n), q=1.0, mode=0) * np.exp(-t / 0.090) * 0.85

    # Ominous low cathedral bronze bell tolling beneath the slow-mo!
    f0 = 146.83  # D3
    bell = _modal_metal(n, [f0 * 0.5, f0, f0 * 1.189, f0 * 1.498, f0 * 2.0, f0 * 2.996],
                        [0.32, 0.44, 0.26, 0.20, 0.22, 0.12],
                        [0.95, 0.78, 0.60, 0.48, 0.36, 0.22], rng)

    st = np.column_stack((
        np.tanh((sub + cr_l + bell * 0.65) * 1.45),
        np.tanh((sub + cr_r + bell * 0.62) * 1.45),
    ))
    st = _add_stone_room(st, wet_amt=0.40, rt60=1.70)
    return _finalize_sfx(st, peak_db=-0.9, hp_hz=26.0, fade_out_ms=45.0)


def sfx_ring_out():
    """RING OUT! Abyssal wind plunge + descending dark chime + hollow belfry toll."""
    dur = 1.05
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    rng = np.random.default_rng(4301)

    fc = 2400.0 * np.exp(-u * 2.5) + 180.0
    wind_l = ss.zdf_svf(rng.standard_normal(n), fc, q=2.6, mode=1) * np.sin(u * math.pi) * 0.58
    wind_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.08, q=2.6, mode=1) * np.sin(u * math.pi) * 0.58
    f_fall = 660.0 * np.exp(-t / 0.32) + 110.0
    fall = np.sin(2.0 * math.pi * np.cumsum(f_fall) / SR) * np.exp(-t / 0.45) * 0.42
    bell = _modal_metal(n, [146.83, 174.61, 293.66], [0.35, 0.22, 0.18], [0.75, 0.55, 0.38], rng)
    st = np.column_stack((wind_l + fall + bell * 0.55, wind_r + fall + bell * 0.52))
    st = _add_stone_room(st, wet_amt=0.42, rt60=1.55)
    return _finalize_sfx(st, peak_db=-1.3, hp_hz=32.0, fade_out_ms=40.0)


# ==============================================================================
# 5. MOVEMENT & WET-FLAGSTONE FOLEY (DASH, JUMP, LAND, KNOCKDOWN)
# ==============================================================================

def sfx_dash():
    dur = 0.20
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    rng = np.random.default_rng(5001)

    # Crisp gothic cloak air-burst + boot heel wet-stone scrape
    env = (np.sin(u * math.pi) ** 0.85) * np.exp(-u * 1.5)
    fc = 1400.0 * np.exp(-u * 1.8) + 320.0
    whoosh_l = ss.zdf_svf(rng.standard_normal(n), fc, q=1.5, mode=1) * env * 0.75
    whoosh_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.08, q=1.5, mode=1) * env * 0.75
    scrape = ss.zdf_svf(rng.standard_normal(n), np.full(n, 3600.0), q=2.0, mode=1) * np.exp(-t / 0.032) * 0.42
    sub = np.sin(2.0 * math.pi * np.cumsum(135.0 - 65.0 * u) / SR) * np.exp(-t / 0.05) * 0.35
    st = np.column_stack((whoosh_l + scrape + sub, whoosh_r + scrape * 0.85 + sub))
    st = _add_stone_room(st, wet_amt=0.14, rt60=0.42)
    return _finalize_sfx(st, peak_db=-2.8, hp_hz=60.0)


def sfx_jump():
    dur = 0.16
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    rng = np.random.default_rng(5002)

    # Stone push-off tap + upward pleated-skirt cloth lift
    tap = np.sin(2.0 * math.pi * 165.0 * t) * np.exp(-t / 0.018) * 0.45
    fc = 650.0 + 1850.0 * u
    cloth_l = ss.zdf_svf(rng.standard_normal(n), fc, q=1.4, mode=1) * np.sin(u * math.pi) * 0.55
    cloth_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.06, q=1.4, mode=1) * np.sin(u * math.pi) * 0.55
    st = np.column_stack((tap + cloth_l, tap + cloth_r))
    return _finalize_sfx(st, peak_db=-3.4, hp_hz=75.0)


def sfx_land():
    dur = 0.18
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(5003)

    # Chunky block-heel combat boots hitting wet cathedral stone flagstone
    thud = np.sin(2.0 * math.pi * np.cumsum(145.0 * np.exp(-t / 0.015) + 52.0) / SR) * np.exp(-t / 0.042) * 0.82
    grit_l = ss.zdf_svf(rng.standard_normal(n), np.full(n, 2400.0), q=1.2, mode=1) * np.exp(-t / 0.020) * 0.42
    grit_r = ss.zdf_svf(rng.standard_normal(n), np.full(n, 2750.0), q=1.2, mode=1) * np.exp(-t / 0.022) * 0.42
    # Subtle wet flagstone splash sheen
    splash = ss.zdf_svf(rng.standard_normal(n), np.full(n, 6200.0), q=1.4, mode=1) * np.exp(-t / 0.032) * 0.24
    st = np.column_stack((np.tanh((thud + grit_l + splash) * 1.3),
                          np.tanh((thud + grit_r + splash * 0.9) * 1.3)))
    st = _add_stone_room(st, wet_amt=0.16, rt60=0.45)
    return _finalize_sfx(st, peak_db=-2.8, hp_hz=35.0)


def sfx_knockdown():
    dur = 0.36
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(5004)

    # Heavy body slam on wet stone + secondary sword-on-stone metallic clatter!
    thud = np.sin(2.0 * math.pi * np.cumsum(135.0 * np.exp(-t / 0.024) + 38.0) / SR) * np.exp(-t / 0.095) * 0.95
    stone_l = ss.zdf_svf(rng.standard_normal(n), np.full(n, 920.0), q=1.0, mode=1) * np.exp(-t / 0.045) * 0.65
    stone_r = ss.zdf_svf(rng.standard_normal(n), np.full(n, 1080.0), q=1.0, mode=1) * np.exp(-t / 0.048) * 0.65

    # Secondary steel clatter 55ms later
    cl_off = int(0.055 * SR)
    clatter = np.zeros(n, dtype=np.float64)
    clatter[cl_off:] = _modal_metal(n - cl_off, [740.0, 1620.0, 2940.0], [0.22, 0.16, 0.10],
                                    [0.09, 0.06, 0.04], rng)
    st = np.column_stack((np.tanh((thud + stone_l + clatter * 0.65) * 1.4),
                          np.tanh((thud + stone_r + clatter * 0.85) * 1.4)))
    st = _add_stone_room(st, wet_amt=0.25, rt60=0.80)
    return _finalize_sfx(st, peak_db=-1.6, hp_hz=28.0)


# ==============================================================================
# 6. ROUND FLOW, CAST-BRONZE BELFRY BELL & JAPANESE ARCADE UI
# ==============================================================================

def sfx_round():
    """ROUND START! Sleek Japanese cyber-gothic synth swell + radiant bronze chime."""
    dur = 0.88
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(6001)

    # Ascending filtered supersaw triad (D4 + A4 + D5) + metallic crystal bell ping
    st_syn = np.zeros((n, 2), dtype=np.float64)
    for i, mn in enumerate((62, 69, 74)):
        f_arr = np.full(n, float(ss.midi_to_hz(mn)), dtype=np.float64)
        st_syn += ss.osc_supersaw_stereo(f_arr, detune_cents=18.0, mix=0.75, stereo_spread=0.9, sr=SR, seed=i + 1) / 3.0
    fc = 550.0 + 4600.0 * np.exp(-((t - 0.12) ** 2) / 0.035)
    st_syn = ss.zdf_svf_stereo(st_syn, fc, q=1.5, mode=0) * ((1.0 - np.exp(-t / 0.035)) * np.exp(-t / 0.34))[:, None]

    chime = _modal_metal(n, [587.33, 880.0, 1174.66, 1760.0], [0.34, 0.28, 0.24, 0.16],
                         [0.48, 0.40, 0.32, 0.22], rng)
    sub = np.sin(2.0 * math.pi * 73.42 * t) * np.exp(-t / 0.22) * 0.38
    st = np.column_stack((st_syn[:, 0] * 0.85 + chime * 0.62 + sub,
                          st_syn[:, 1] * 0.85 + chime * 0.58 + sub))
    st = _add_stone_room(st, wet_amt=0.36, rt60=1.35)
    return _finalize_sfx(st, peak_db=-1.5, hp_hz=35.0, fade_out_ms=35.0)


def sfx_bell():
    """SAINT VERONIKA'S BELFRY CAST-BRONZE BELL (ENGAGE!).
    Authentic English/European minor-third church bell partial series (D3 = 146.83 Hz):
      Hum (0.5x), Prime (1.0x), Tierce minor 3rd (1.189x), Quint (1.498x),
      Nominal (2.0x), Superquint (2.996x), Double Octave (4.0x) + iron clapper strike!
    """
    dur = 1.65
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(6002)

    f0 = 146.83  # Low D3 cathedral bronze bell
    ratios = [0.50, 1.00, 1.189, 1.498, 2.00, 2.51, 2.996, 4.01, 5.42]
    amps =   [0.34, 0.46, 0.32,  0.22,  0.30, 0.14, 0.16,  0.11, 0.07]
    decs =   [1.35, 1.05, 0.82,  0.65,  0.54, 0.38, 0.32,  0.22, 0.14]

    bell_l = _modal_metal(n, [f0 * r for r in ratios], amps, decs, rng, phase_jitter=False)
    bell_r = _modal_metal(n, [f0 * r * 1.0022 for r in ratios], amps, decs, rng, phase_jitter=False)

    # Heavy iron clapper strike onset (first 12ms)
    clapper = (ss.zdf_svf(rng.standard_normal(n), np.full(n, 1600.0), q=1.5, mode=1) * np.exp(-t / 0.012) * 0.55
               + np.sin(2.0 * math.pi * 620.0 * t) * np.exp(-t / 0.016) * 0.30)

    env_attack = 1.0 - np.exp(-t / 0.0022)
    st = np.column_stack((
        np.tanh((bell_l + clapper) * env_attack * 1.18),
        np.tanh((bell_r + clapper * 0.92) * env_attack * 1.18),
    ))
    st = _add_stone_room(st, wet_amt=0.38, rt60=1.80, hp_hz=200.0)
    return _finalize_sfx(st, peak_db=-1.2, hp_hz=32.0, fade_out_ms=80.0)


def sfx_victory():
    """Stylish East-Asian arcade match victory fanfare stinger."""
    dur = 1.15
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(6003)

    # Arpeggiated radiant Am9 -> Cmaj7 bloom (A4, C5, E5, G5, B5, E6)
    st = np.zeros((n, 2), dtype=np.float64)
    notes = [(0.00, 69, -0.35), (0.045, 72, 0.35), (0.09, 76, -0.25),
             (0.135, 79, 0.25), (0.18, 83, -0.15), (0.225, 88, 0.15)]
    for onset_s, mn, pan in notes:
        i0 = int(onset_s * SR)
        rem = n - i0
        lt = np.arange(rem, dtype=np.float64) / SR
        hz = float(ss.midi_to_hz(mn))
        mod = np.sin(2.0 * math.pi * (hz * 2.0) * lt) * (2.4 * np.exp(-lt / 0.18))
        car = (np.sin(2.0 * math.pi * hz * lt + mod) * 0.65
               + np.sin(2.0 * math.pi * hz * 2.0 * lt) * 0.25) * np.exp(-lt / 0.52) * (1.0 - np.exp(-lt / 0.004))
        gl, gr = ss.pan_gains(pan)
        st[i0:, 0] += car * gl * 0.42
        st[i0:, 1] += car * gr * 0.42

    # Warm supersaw pad swell underneath
    pad = np.zeros((n, 2), dtype=np.float64)
    for i, mn in enumerate((57, 64, 71, 76)):
        pad += ss.osc_supersaw_stereo(np.full(n, float(ss.midi_to_hz(mn))), detune_cents=16.0, sr=SR, seed=i + 15) / 4.0
    pad = ss.zdf_svf_stereo(pad, 3400.0 * np.exp(-t / 0.5) + 900.0, q=0.9) * ((1.0 - np.exp(-t / 0.06)) * np.exp(-t / 0.62))[:, None]
    st += pad * 0.62
    st = _add_stone_room(st, wet_amt=0.38, rt60=1.55)
    return _finalize_sfx(st, peak_db=-1.6, hp_hz=60.0, fade_out_ms=60.0)


def sfx_ui_move():
    """Ultra-crisp Japanese PS3/Arcade glass-metal menu cursor tick."""
    dur = 0.068
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    # Clean harmonic crystal blip (E5 + B5 + E6)
    s = (0.45 * np.sin(2.0 * math.pi * 659.25 * t)
         + 0.35 * np.sin(2.0 * math.pi * 987.77 * t)
         + 0.20 * np.sin(2.0 * math.pi * 1318.51 * t)) * np.exp(-t / 0.015)
    # Soft stereo shimmer
    st = np.column_stack((s, s * (0.94 + 0.06 * np.sin(2.0 * math.pi * 1975.0 * t))))
    return _finalize_sfx(st, peak_db=-5.0, hp_hz=200.0, fade_out_ms=8.0)


def sfx_ui_confirm():
    """Satisfying Japanese console gothic confirmation chime."""
    dur = 0.28
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(6101)
    # Two micro-arpeggiated crystalline fifth tones (F#5 -> C#6 -> F#6)
    st = np.zeros((n, 2), dtype=np.float64)
    for onset_s, hz, pan in ((0.0, 739.99, -0.22), (0.028, 1108.73, 0.22), (0.056, 1479.98, 0.0)):
        i0 = int(onset_s * SR)
        rem = n - i0
        lt = np.arange(rem, dtype=np.float64) / SR
        mod = np.sin(2.0 * math.pi * (hz * 2.0) * lt) * (1.6 * np.exp(-lt / 0.04))
        v = np.sin(2.0 * math.pi * hz * lt + mod) * np.exp(-lt / 0.075) * (1.0 - np.exp(-lt / 0.0015))
        gl, gr = ss.pan_gains(pan)
        st[i0:, 0] += v * gl * 0.58
        st[i0:, 1] += v * gr * 0.58
    click = np.sin(2.0 * math.pi * 180.0 * t) * np.exp(-t / 0.012) * 0.25
    st[:, 0] += click
    st[:, 1] += click
    st = _add_stone_room(st, wet_amt=0.22, rt60=0.65)
    return _finalize_sfx(st, peak_db=-3.2, hp_hz=90.0, fade_out_ms=18.0)


def sfx_ui_cancel():
    """Crisp downward glass-slate cancel/back click."""
    dur = 0.14
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    f = 740.0 * np.exp(-t / 0.032) + 330.0
    s = (0.65 * np.sin(2.0 * math.pi * np.cumsum(f) / SR)
         + 0.35 * np.sin(2.0 * math.pi * np.cumsum(f * 1.5) / SR)) * np.exp(-t / 0.030)
    st = np.column_stack((s * 0.96, s * 1.04))
    return _finalize_sfx(st, peak_db=-4.5, hp_hz=160.0, fade_out_ms=12.0)


def sfx_ui_palette():
    """Shimmering livery swap crystal-silk sparkle."""
    dur = 0.20
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    st = np.zeros((n, 2), dtype=np.float64)
    for idx, (ons, hz, p) in enumerate(((0.0, 880.0, -0.38), (0.032, 1318.5, 0.38))):
        i0 = int(ons * SR)
        lt = np.arange(n - i0, dtype=np.float64) / SR
        v = (0.7 * np.sin(2.0 * math.pi * hz * lt) + 0.3 * np.sin(2.0 * math.pi * hz * 2.0 * lt)) * np.exp(-lt / 0.048)
        gl, gr = ss.pan_gains(p)
        st[i0:, 0] += v * gl
        st[i0:, 1] += v * gr
    st = _add_stone_room(st, wet_amt=0.20, rt60=0.55)
    return _finalize_sfx(st, peak_db=-4.2, hp_hz=200.0, fade_out_ms=15.0)


# ==============================================================================
# 7. SEAMLESS SAINT VERONIKA'S BELFRY NOCTURNAL RAIN & BRAZIER AMBIENCE BED
# ==============================================================================

def sfx_belfry_ambience():
    """10-second seamless stereo Heavy Rain / Demon's Souls belfry nocturnal ambience bed.
    Gentle nocturnal drizzle on wet flagstones + distant low belfry wind + soft brazier crackle.
    """
    dur = 10.0
    tail = 1.5
    n_loop = int(SR * dur)
    n_tot = int(SR * (dur + tail))
    t = np.arange(n_tot, dtype=np.float64) / SR
    rng = np.random.default_rng(7001)

    # 1. Soft stereo rain drizzle (band-shaped pink-ish rain bed + subtle breeze modulation)
    breeze_l = 0.85 + 0.15 * np.sin(2.0 * math.pi * 0.20 * t)
    breeze_r = 0.85 + 0.15 * np.cos(2.0 * math.pi * 0.20 * t + 0.7)
    sos_rain = signal.butter(2, [950.0, 8800.0], btype="band", fs=SR, output="sos")
    rain_l = signal.sosfilt(sos_rain, rng.standard_normal(n_tot)) * breeze_l * 0.24
    rain_r = signal.sosfilt(sos_rain, rng.standard_normal(n_tot)) * breeze_r * 0.24

    # 2. Distant gothic belfry stone wind draft (low-mid airy resonance)
    fc_wind = 210.0 + 75.0 * np.sin(2.0 * math.pi * 0.10 * t)
    wind_l = ss.zdf_svf(rng.standard_normal(n_tot), fc_wind, q=3.2, mode=1) * 0.22
    wind_r = ss.zdf_svf(rng.standard_normal(n_tot), fc_wind * 1.12, q=3.2, mode=1) * 0.22

    # 3. Delicate raindrop micro-splashes & hearth brazier ember crackles
    drops = np.zeros((n_tot, 2), dtype=np.float64)
    for _ in range(110):
        idx = int(rng.integers(0, n_loop))
        dlen = int(rng.uniform(0.008, 0.026) * SR)
        if idx + dlen >= n_tot:
            continue
        lt = np.arange(dlen, dtype=np.float64) / SR
        f_d = rng.uniform(1400.0, 5200.0)
        v = (np.sin(2.0 * math.pi * f_d * lt) * 0.5 + rng.standard_normal(dlen) * 0.5) * np.exp(-lt / 0.005)
        gl, gr = ss.pan_gains(rng.uniform(-0.92, 0.92))
        amp = rng.uniform(0.03, 0.09)
        drops[idx:idx + dlen, 0] += v * amp * gl
        drops[idx:idx + dlen, 1] += v * amp * gr

    st = np.column_stack((rain_l + wind_l, rain_r + wind_r)) + drops
    # Circular loop wrap so it loops with zero click forever!
    looped = ss.wrap_circular_loop(st, n_loop, xfade_ms=25.0)
    # Normalize gently (-14 dBFS peak -> subtle atmospheric bed!)
    looped -= np.mean(looped, axis=0, keepdims=True)
    sos_hp = signal.butter(2, 65.0, btype="high", fs=SR, output="sos")
    looped[:, 0] = signal.sosfilt(sos_hp, looped[:, 0])
    looped[:, 1] = signal.sosfilt(sos_hp, looped[:, 1])
    pk = float(np.max(np.abs(looped))) + 1e-12
    looped *= ss.db_to_lin(-5.0) / pk
    return looped


def main():
    os.makedirs(SFX_DIR, exist_ok=True)
    t0 = time.time()
    print("=== Queen's Battleground — AAA Studio Combat & Belfry SFX Pipeline ===")

    builders = {
        "slash_light_0": lambda: sfx_slash_light(0),
        "slash_light_1": lambda: sfx_slash_light(1),
        "slash_light_2": lambda: sfx_slash_light(2),
        "slash_heavy_0": lambda: sfx_slash_heavy(0),
        "slash_heavy_1": lambda: sfx_slash_heavy(1),
        "slash_heavy_2": lambda: sfx_slash_heavy(2),
        "slash_thrust": sfx_slash_thrust,
        "slash_launcher": sfx_slash_launcher,
        "hit_light_0": lambda: sfx_hit_light(0),
        "hit_light_1": lambda: sfx_hit_light(1),
        "hit_light_2": lambda: sfx_hit_light(2),
        "hit_heavy_0": lambda: sfx_hit_heavy(0),
        "hit_heavy_1": lambda: sfx_hit_heavy(1),
        "hit_heavy_2": lambda: sfx_hit_heavy(2),
        "hit_counter": sfx_hit_counter,
        "kick_0": lambda: sfx_kick(0),
        "kick_1": lambda: sfx_kick(1),
        "guard_0": lambda: sfx_guard(0),
        "guard_1": lambda: sfx_guard(1),
        "guard_2": lambda: sfx_guard(2),
        "parry": sfx_parry,
        "guard_crush": sfx_guard_crush,
        "clash": sfx_clash,
        "wave": sfx_wave,
        "super": sfx_super,
        "ko": sfx_ko,
        "ring_out": sfx_ring_out,
        "dash": sfx_dash,
        "jump": sfx_jump,
        "land": sfx_land,
        "knockdown": sfx_knockdown,
        "round": sfx_round,
        "bell": sfx_bell,
        "victory": sfx_victory,
        "ui_move": sfx_ui_move,
        "ui_confirm": sfx_ui_confirm,
        "ui_cancel": sfx_ui_cancel,
        "ui_palette": sfx_ui_palette,
    }

    tot_bytes = 0
    for name, fn in builders.items():
        st = fn()
        q = 0.84 if name == "belfry_ambience" else 0.58
        out_path = os.path.join(SFX_DIR, f"{name}.ogg")
        ss.save_ogg_vorbis(out_path, st, quality=q)
        sz = os.path.getsize(out_path)
        tot_bytes += sz
        pk_db = ss.lin_to_db(float(np.max(np.abs(st))))
        print(f"  + {name}.ogg ({len(st)/SR:.2f}s | pk={pk_db:.1f}dB | {sz/1024:.1f} KB)")

    from tools.build_sfx_extra import build_all_extra_sfx
    from tools.build_char_sfx import build_all_character_sfx
    tot_bytes += build_all_extra_sfx()
    tot_bytes += build_all_character_sfx()
    print(f"\nGenerated full AAA SFX & multi-stage ambience bank in {time.time() - t0:.2f}s | "
          f"Total SFX bank: {tot_bytes / 1024:.1f} KB ({tot_bytes / (1024 * 1024):.2f} MB)")


if __name__ == "__main__":
    main()
