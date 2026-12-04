"""AAA Fighting-Game Combat Mechanics, Razor Blade-Cut, Foley, UI & Multi-Stage Ambience SFX Builder.

Generates 22 brand-new stereo 44.1 kHz OGG Vorbis SFX cues plus 4 circular-looping stage ambience beds
in ./data/audio/sfx/:
  - Dramatic arcade combat mechanics: super_flash, super_ready, armor_absorb, chill_proc, lifesteal
  - Razor weapon-cut hits & aerial combos: hit_slash_0..2, air_launch, combo_finish
  - Extra round-robin & foley takes: kick_2, dash_1, land_1, footstep_0..2
  - Distinct Japanese gothic UI cues: ui_char_select, ui_stage, ui_track
  - 4 Stage Ambience beds covering all 10 arenas:
      belfry_ambience.ogg, storm_sea_ambience.ogg, crypt_wind_ambience.ogg, astral_sanctum_ambience.ogg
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
SFX_Q = 0.58
AMB_Q = 0.88


def _finalize(st, peak_db=-1.6, hp_hz=28.0, fade_in_ms=2.0, fade_out_ms=16.0):
    x = st.astype(np.float64, copy=True)
    x -= np.mean(x, axis=0, keepdims=True)
    if hp_hz > 0.0:
        sos_hp = signal.butter(2, hp_hz, btype="high", fs=SR, output="sos")
        x[:, 0] = signal.sosfilt(sos_hp, x[:, 0])
        x[:, 1] = signal.sosfilt(sos_hp, x[:, 1])
    sos_lp = signal.butter(3, 17400.0, btype="low", fs=SR, output="sos")
    x[:, 0] = signal.sosfilt(sos_lp, x[:, 0])
    x[:, 1] = signal.sosfilt(sos_lp, x[:, 1])
    x = np.tanh(x * 1.15) / math.tanh(1.15)
    fi = min(len(x) // 6, max(4, int(fade_in_ms * 0.001 * SR)))
    fo = min(len(x) // 3, max(8, int(fade_out_ms * 0.001 * SR)))
    x[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
    x[-fo:] *= (np.linspace(1.0, 0.0, fo) ** 1.4)[:, None]
    pk = float(np.max(np.abs(x))) + 1e-12
    x *= ss.db_to_lin(min(peak_db, -3.2)) / pk
    return x


def _add_room(st, wet=0.22, rt60=0.85, hp_hz=360.0):
    rev = ss.fx_reverb_stereo(st, rt60=rt60, damp=0.40, predelay_ms=9.0, hp_hz=hp_hz)
    return st + rev * wet


def sfx_super_flash():
    """BlazBlue / DMC / Tekken Iconic Super Art Cut-In Time-Stop Freeze!"""
    dur = 0.78
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7001)

    # 1. Reverse vacuum suck-in (0.00 -> 0.14s)
    suck_mask = (t < 0.145)
    u = np.clip(t / 0.145, 0.0, 1.0)
    fc_suck = 240.0 + 5800.0 * (u ** 2.2)
    suck_l = ss.zdf_svf(rng.standard_normal(n), fc_suck, q=3.2, mode=1) * (u ** 2.0) * suck_mask
    suck_r = ss.zdf_svf(rng.standard_normal(n), fc_suck * 1.07, q=3.2, mode=1) * (u ** 2.0) * suck_mask

    # 2. Time-stop gravity shockwave drop at t = 0.14s
    dt = np.maximum(0.0, t - 0.14)
    m = (t >= 0.14).astype(np.float64)
    sub_f = 34.0 + 185.0 * np.exp(-dt / 0.048)
    sub = np.sin(math.tau * np.cumsum(sub_f) / SR) * np.exp(-dt / 0.24) * m * 1.15
    # Sharp crystalline time-freeze arrest chime
    shimmer = ss.synth_modal_bank(
        n,
        [587.33, 880.0, 1174.66, 1760.0, 2637.02, 4186.0],
        [0.42, 0.36, 0.38, 0.32, 0.24, 0.18],
        [0.42, 0.36, 0.32, 0.26, 0.20, 0.14],
        rng, stereo_detune=1.006,
    ) * np.exp(-np.maximum(0.0, 0.14 - t) * 400.0)[:, None] * m[:, None]
    # Glassy snap transient at 0.14s
    snap = ss.zdf_svf(rng.standard_normal(n), np.full(n, 4600.0), q=1.8, mode=1) * np.exp(-dt / 0.012) * m * 0.85

    st = np.column_stack((suck_l * 0.58 + sub + snap * 0.65, suck_r * 0.58 + sub + snap * 0.65)) + shimmer * 0.95
    st = _add_room(st, wet=0.34, rt60=1.25, hp_hz=320.0)
    return _finalize(st, peak_db=-1.0, fade_out_ms=35.0)


def sfx_super_ready():
    """Exhilarating Japanese Fighting Game Super Meter 100% FULL Ignition Chime."""
    dur = 0.62
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7002)

    st = np.zeros((n, 2), dtype=np.float64)
    # Rapid ascending crystalline D-minor9 radiant arpeggio
    notes = ((0.00, 587.33, -0.45), (0.045, 880.00, 0.45), (0.090, 1174.66, -0.35), (0.135, 1760.0, 0.35), (0.180, 2349.32, 0.0))
    for t0, hz, pn in notes:
        dt = np.maximum(0.0, t - t0)
        m = (t >= t0).astype(np.float64)
        fm = np.sin(math.tau * hz * dt + 1.8 * np.exp(-dt / 0.06) * np.sin(math.tau * hz * 2.0 * dt))
        env = np.exp(-dt / 0.24) * (1.0 - np.exp(-dt / 0.002)) * m
        st += ss.make_stereo(fm * env * 0.48, pn)

    # Radiant harmonic plasma swell
    fc = 600.0 + 4800.0 * np.sin(np.clip(t / 0.28, 0.0, 1.0) * math.pi * 0.5)
    sw = ss.zdf_svf(rng.standard_normal(n), fc, q=2.5, mode=1) * np.exp(-((t - 0.18) / 0.11) ** 2) * 0.42
    st += np.column_stack((sw, sw * 0.96))
    st = _add_room(st, wet=0.30, rt60=0.95, hp_hz=420.0)
    return _finalize(st, peak_db=-1.8, fade_out_ms=30.0)


def sfx_armor_absorb():
    """Akane's Oni Super Armor — Heavy Cast-Iron Anvil Deflection & Volcanic Shock."""
    dur = 0.46
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7003)

    # Forged cast-iron body thud + sub boom
    f_sub = 44.0 + 130.0 * np.exp(-t / 0.016)
    sub = np.sin(math.tau * np.cumsum(f_sub) / SR) * np.exp(-t / 0.14) * 1.15
    # Heavy inharmonic iron anvil plate ring
    anvil = ss.synth_modal_bank(
        n,
        [295.0, 472.0, 745.0, 1180.0, 1890.0, 2940.0, 4420.0],
        [0.48, 0.44, 0.36, 0.30, 0.22, 0.15, 0.10],
        [0.26, 0.22, 0.18, 0.14, 0.10, 0.07, 0.05],
        rng, stereo_detune=1.007,
    )
    # Glowing ember spark hiss
    sparks = ss.zdf_svf(rng.standard_normal(n), np.full(n, 3200.0), q=1.4, mode=1) * np.exp(-t / 0.045) * 0.65
    st = np.column_stack((sub + sparks, sub + sparks * 0.92)) + anvil * 1.1
    st = np.tanh(st * 1.45)
    st = _add_room(st, wet=0.22, rt60=0.75, hp_hz=300.0)
    return _finalize(st, peak_db=-1.2, fade_out_ms=24.0)


def sfx_chill_proc():
    """Isolde's Glacial Chill — Shattering Crystalline Ice Lattice & Sub-Zero Wind Chime."""
    dur = 0.52
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7004)

    # Crisp cracking ice shards (multiple staggered high-frequency impulses)
    st = np.zeros((n, 2), dtype=np.float64)
    for idx, (t0, pan) in enumerate(((0.00, -0.55), (0.028, 0.45), (0.062, -0.25), (0.105, 0.50), (0.150, 0.0))):
        dt = np.maximum(0.0, t - t0)
        m = (t >= t0).astype(np.float64)
        sc = 1.0 + 0.11 * idx
        shard = ss.synth_modal_bank(
            n,
            [2093.0 * sc, 2960.0 * sc, 4186.0 * sc, 5919.0 * sc, 7902.0 * sc],
            [0.36, 0.32, 0.28, 0.22, 0.14],
            [0.16, 0.12, 0.09, 0.06, 0.04],
            rng, stereo_detune=1.009,
        ) * m[:, None]
        crackle = ss.zdf_svf(rng.standard_normal(n), np.full(n, 5800.0), q=1.6, mode=1) * np.exp(-dt / 0.012) * m * 0.55
        st += shard * 0.58 + ss.make_stereo(crackle, pan)

    # Sub-zero freezing wind bite
    fc = 4200.0 - 2600.0 * np.clip(t / dur, 0.0, 1.0)
    wind_l = ss.zdf_svf(rng.standard_normal(n), fc, q=2.8, mode=1) * np.exp(-t / 0.20) * 0.48
    wind_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.09, q=2.8, mode=1) * np.exp(-t / 0.20) * 0.48
    st += np.column_stack((wind_l, wind_r))
    st = _add_room(st, wet=0.28, rt60=0.95, hp_hz=600.0)
    return _finalize(st, peak_db=-1.6, fade_out_ms=26.0)


def sfx_lifesteal():
    """Vesper's Vampiric Blood Drain — Crimson Spectral Siphon & Velvety Choir Shimmer."""
    dur = 0.50
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7005)

    # Velvety rising spectral siphon sweep (eerie dark minor sixth)
    u = t / dur
    env_rise = np.sin(u * math.pi) ** 1.15
    f1 = 220.0 + 360.0 * (u ** 1.4)
    f2 = f1 * 1.5874  # Minor sixth gothic vampire harmony
    ph1 = math.tau * np.cumsum(f1) / SR
    ph2 = math.tau * np.cumsum(f2) / SR
    siphon_l = (np.sin(ph1) * 0.55 + np.sin(ph2 + 0.4) * 0.45) * env_rise
    siphon_r = (np.sin(ph1 * 1.005 + 0.3) * 0.45 + np.sin(ph2 * 0.996) * 0.55) * env_rise

    # Ethereal airy whisper sweep
    fc = 550.0 + 2900.0 * (u ** 1.2)
    air_l = ss.zdf_svf(rng.standard_normal(n), fc, q=3.5, mode=1) * env_rise * 0.48
    air_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.12, q=3.5, mode=1) * env_rise * 0.48

    # Subtle twin cardiac pulse
    pulse = (np.sin(math.tau * 78.0 * t) * np.exp(-((t - 0.08) / 0.032) ** 2) * 0.65
             + np.sin(math.tau * 68.0 * t) * np.exp(-((t - 0.22) / 0.038) ** 2) * 0.50)

    st = np.column_stack((siphon_l + air_l + pulse, siphon_r + air_r + pulse))
    st = _add_room(st, wet=0.30, rt60=1.05, hp_hz=300.0)
    return _finalize(st, peak_db=-1.6, fade_out_ms=26.0)


def sfx_hit_slash(variant=0):
    """Razor-Sharp Soulcalibur / Samurai Shodown Blade-Cut Impact Layer (3 takes)."""
    dur = 0.24
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7100 + variant * 37)
    ps = (1.0, 1.09, 0.93)[variant % 3]

    # 1. Visceral razor tear transient (high-velocity slicing air & cloth)
    fc = (5600.0 * ps) * np.exp(-t / 0.035) + 1200.0
    tear_l = ss.zdf_svf(rng.standard_normal(n), fc, q=1.9, mode=1) * np.exp(-t / 0.042) * 0.92
    tear_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.08, q=1.9, mode=1) * np.exp(-t / 0.042) * 0.92

    # 2. Sharp steel edge flex zing
    zing = ss.synth_modal_bank(
        n,
        [1680.0 * ps, 2890.0 * ps, 4520.0 * ps, 6840.0 * ps],
        [0.36, 0.34, 0.26, 0.18],
        [0.09, 0.07, 0.05, 0.035],
        rng, stereo_detune=1.008,
    )
    # 3. Tight kinetic impact punch
    f_p = 56.0 + 185.0 * np.exp(-t / 0.009)
    punch = np.sin(math.tau * np.cumsum(f_p) / SR) * np.exp(-t / 0.068) * 0.88

    st = np.column_stack((tear_l + punch, tear_r + punch)) + zing * 0.85
    st = _add_room(st, wet=0.14, rt60=0.45, hp_hz=450.0)
    return _finalize(st, peak_db=-1.2, fade_out_ms=14.0)


def sfx_air_launch():
    """Dramatic Upward Launcher Vortex Whoosh + Kinetic Sub-Lift."""
    dur = 0.34
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7201)
    u = t / dur
    env = (np.sin(u * math.pi) ** 0.85) * (1.0 - 0.25 * u)

    fc = 260.0 + 3400.0 * (u ** 1.35)
    wh_l = ss.zdf_svf(rng.standard_normal(n), fc, q=2.4, mode=1) * env * 0.95
    wh_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.10, q=2.4, mode=1) * env * 0.95
    f_up = 95.0 + 340.0 * (u ** 1.6)
    lift = np.sin(math.tau * np.cumsum(f_up) / SR) * np.exp(-t / 0.16) * 0.58
    st = np.column_stack((wh_l + lift, wh_r + lift))
    st = _add_room(st, wet=0.18, rt60=0.65, hp_hz=350.0)
    return _finalize(st, peak_db=-1.5, fade_out_ms=18.0)


def sfx_combo_finish():
    """Stylish 3+ Hit Combo Escalation Accent — Bright Steel Chord & Kinetic Burst."""
    dur = 0.38
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7202)

    chime = ss.synth_modal_bank(
        n,
        [880.0, 1318.51, 1760.0, 2637.02, 3520.0],
        [0.44, 0.38, 0.34, 0.26, 0.18],
        [0.24, 0.20, 0.17, 0.13, 0.09],
        rng, stereo_detune=1.005,
    )
    burst = ss.zdf_svf(rng.standard_normal(n), np.full(n, 3800.0), q=1.5, mode=1) * np.exp(-t / 0.026) * 0.55
    sub = np.sin(math.tau * (110.0 + 90.0 * np.exp(-t / 0.014)) * t) * np.exp(-t / 0.09) * 0.65
    st = chime * 0.95 + np.column_stack((burst + sub, burst * 0.94 + sub))
    st = _add_room(st, wet=0.25, rt60=0.80, hp_hz=450.0)
    return _finalize(st, peak_db=-1.5, fade_out_ms=20.0)


def sfx_kick_take3():
    """3rd Round-Robin Martial Kick Variant (crisper boot-snap + chest thump)."""
    dur = 0.22
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7203)
    f = 48.0 + 175.0 * np.exp(-t / 0.011)
    body = np.sin(math.tau * np.cumsum(f) / SR) * np.exp(-t / 0.085) * 1.10
    snap = ss.zdf_svf(rng.standard_normal(n), np.full(n, 2350.0), q=1.4, mode=1) * np.exp(-t / 0.016) * 0.82
    wh = ss.zdf_svf(rng.standard_normal(n), np.full(n, 720.0), q=1.8, mode=1) * np.exp(-t / 0.042) * 0.55
    st = np.column_stack((body + snap + wh * 0.9, body + snap * 0.92 + wh))
    return _finalize(st, peak_db=-1.2, fade_out_ms=14.0)


def sfx_dash_take2():
    """2nd Round-Robin High-Speed Gothic Step-Dash Whoosh."""
    dur = 0.22
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7204)
    u = t / dur
    env = np.sin(u * math.pi) ** 1.1
    fc = 1700.0 - 1150.0 * u
    w_l = ss.zdf_svf(rng.standard_normal(n), fc, q=2.1, mode=1) * env
    w_r = ss.zdf_svf(rng.standard_normal(n), fc * 1.12, q=2.1, mode=1) * env
    heel = np.sin(math.tau * 145.0 * t) * np.exp(-t / 0.018) * 0.52
    return _finalize(np.column_stack((w_l + heel, w_r + heel)), peak_db=-2.2, fade_out_ms=14.0)


def sfx_land_take2():
    """2nd Round-Robin Stone Boot Landing Foley."""
    dur = 0.16
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7205)
    f = 58.0 + 95.0 * np.exp(-t / 0.010)
    thud = np.sin(math.tau * np.cumsum(f) / SR) * np.exp(-t / 0.042) * 0.95
    grit = ss.zdf_svf(rng.standard_normal(n), np.full(n, 1650.0), q=1.5, mode=1) * np.exp(-t / 0.022) * 0.58
    return _finalize(np.column_stack((thud + grit, thud + grit * 0.94)), peak_db=-2.2, fade_out_ms=12.0)


def sfx_footstep(variant=0):
    """Crisp Gothic Flagstone Boot-Heel Footstep Foley (3 subtle takes)."""
    dur = 0.095
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7210 + variant * 19)
    ps = (1.0, 1.12, 0.91)[variant % 3]
    heel = np.sin(math.tau * (115.0 * ps) * t) * np.exp(-t / 0.016) * 0.65
    click = ss.zdf_svf(rng.standard_normal(n), np.full(n, 2200.0 * ps), q=2.0, mode=1) * np.exp(-t / 0.012) * 0.60
    st = np.column_stack((heel + click, heel + click * 0.92))
    return _finalize(st, peak_db=-3.8, fade_out_ms=10.0)


def sfx_ui_char_select():
    """Aristocratic Steel-Unsheathe Ring + Dark Crystal Chime for Fighter Roster Cycling."""
    dur = 0.24
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7301)
    # Crisp blade draw hiss + bright gothic fifth chime
    draw = ss.zdf_svf(rng.standard_normal(n), 2800.0 + 3600.0 * (t / dur), q=3.0, mode=1) * np.exp(-t / 0.055) * 0.55
    chime = ss.synth_modal_bank(
        n, [739.99, 1108.73, 1479.98, 2217.46], [0.42, 0.36, 0.28, 0.20], [0.16, 0.13, 0.11, 0.08], rng
    )
    st = chime + np.column_stack((draw, draw * 0.92))
    st = _add_room(st, wet=0.22, rt60=0.65, hp_hz=500.0)
    return _finalize(st, peak_db=-2.4, fade_out_ms=16.0)


def sfx_ui_stage():
    """Resonant Bronze Cathedral-Arch Chime for Stage Selection Cycling."""
    dur = 0.30
    n = int(SR * dur)
    rng = np.random.default_rng(7302)
    chime = ss.synth_modal_bank(
        n, [440.0, 659.25, 987.77, 1318.51, 1975.53], [0.45, 0.36, 0.30, 0.24, 0.16],
        [0.24, 0.20, 0.17, 0.13, 0.09], rng, stereo_detune=1.005,
    )
    st = _add_room(chime, wet=0.28, rt60=0.85, hp_hz=380.0)
    return _finalize(st, peak_db=-2.4, fade_out_ms=20.0)


def sfx_ui_track():
    """Crisp Analog Synth Pulse & Vinyl Switch Cue for Live OST Track Cycling."""
    dur = 0.18
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    f = 440.0 * (2.0 ** (np.where(t < 0.055, 0.0, 7.0) / 12.0))
    sig = np.sin(math.tau * np.cumsum(f) / SR) * np.exp(-t / 0.075)
    sig2 = np.sin(math.tau * np.cumsum(f * 2.0) / SR) * np.exp(-t / 0.045) * 0.35
    st = np.column_stack((sig + sig2, (sig - sig2 * 0.5) * 0.96))
    return _finalize(st, peak_db=-2.6, fade_out_ms=14.0)


# ==============================================================================
# 4 SEAMLESS CIRCULAR-LOOPING STAGE AMBIENCE BEDS (Covering all 10 Stages!)
# ==============================================================================

def _finalize_ambience(st, n_loop, hp_hz=60.0):
    looped = ss.wrap_circular_loop(st, n_loop, xfade_ms=30.0)
    looped -= np.mean(looped, axis=0, keepdims=True)
    sos_hp = signal.butter(2, hp_hz, btype="high", fs=SR, output="sos")
    looped[:, 0] = signal.sosfilt(sos_hp, looped[:, 0])
    looped[:, 1] = signal.sosfilt(sos_hp, looped[:, 1])
    mt = int(0.004 * SR)
    w = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, mt)))[:, None]
    looped[:mt] *= w
    looped[-mt:] *= w[::-1]
    pk = float(np.max(np.abs(looped))) + 1e-12
    looped *= ss.db_to_lin(-5.5) / pk
    return looped


def sfx_belfry_ambience_v2():
    """Nocturnal Cathedral Rain, Stone Wind Draft & Hearth Brazier Embers (8.5s circular)."""
    dur = 7.0
    n_loop = int(SR * dur)
    n_tot = int(SR * (dur + 1.5))
    t = np.arange(n_tot, dtype=np.float64) / SR
    rng = np.random.default_rng(8001)

    sos_rain = signal.butter(2, [950.0, 6800.0], btype="band", fs=SR, output="sos")
    breeze_l = 0.78 + 0.22 * np.sin(math.tau * (1.0 / dur) * t)
    breeze_r = 0.78 + 0.22 * np.sin(math.tau * (1.0 / dur) * t + 1.4)
    rain_l = signal.sosfilt(sos_rain, rng.standard_normal(n_tot)) * breeze_l * 0.26
    rain_r = signal.sosfilt(sos_rain, rng.standard_normal(n_tot)) * breeze_r * 0.26

    fc_w = 215.0 + 70.0 * np.sin(math.tau * (1.0 / dur) * t)
    wind_l = ss.zdf_svf(rng.standard_normal(n_tot), fc_w, q=3.2, mode=1) * 0.24
    wind_r = ss.zdf_svf(rng.standard_normal(n_tot), fc_w * 1.12, q=3.2, mode=1) * 0.24

    # Subtle distant rolling thunder rumble once per cycle
    th_env = np.exp(-((t - 4.2) / 1.15) ** 2) * 0.26
    sos_th = signal.butter(2, [45.0, 145.0], btype="band", fs=SR, output="sos")
    th = signal.sosfilt(sos_th, rng.standard_normal(n_tot)) * th_env

    drops = np.zeros((n_tot, 2), dtype=np.float64)
    for _ in range(95):
        idx = int(rng.integers(0, n_loop))
        dlen = int(rng.uniform(0.008, 0.022) * SR)
        if idx + dlen >= n_tot:
            continue
        lt = np.arange(dlen, dtype=np.float64) / SR
        v = (np.sin(math.tau * rng.uniform(1500.0, 5200.0) * lt) * 0.5 + rng.standard_normal(dlen) * 0.5) * np.exp(-lt / 0.005)
        gl, gr = ss.pan_gains(rng.uniform(-0.9, 0.9))
        a = rng.uniform(0.03, 0.09)
        drops[idx:idx + dlen, 0] += v * a * gl
        drops[idx:idx + dlen, 1] += v * a * gr

    return _finalize_ambience(np.column_stack((rain_l + wind_l + th, rain_r + wind_r + th * 0.92)) + drops, n_loop, hp_hz=48.0)


def sfx_storm_sea_ambience():
    """Cursed Ocean Gale, Crashing Surf & Ship Timber Creaks (Brigantine & Tidewater Pier, 8.5s)."""
    dur = 7.0
    n_loop = int(SR * dur)
    n_tot = int(SR * (dur + 1.5))
    t = np.arange(n_tot, dtype=np.float64) / SR
    rng = np.random.default_rng(8002)

    # Periodic ocean surf swell (2 waves per 8.5s cycle)
    wave_l = 0.55 + 0.45 * np.sin(math.tau * (2.0 / dur) * t)
    wave_r = 0.55 + 0.45 * np.sin(math.tau * (2.0 / dur) * t + 0.8)
    sos_surf = signal.butter(2, [140.0, 1450.0], btype="band", fs=SR, output="sos")
    surf_l = signal.sosfilt(sos_surf, rng.standard_normal(n_tot)) * wave_l * 0.36
    surf_r = signal.sosfilt(sos_surf, rng.standard_normal(n_tot)) * wave_r * 0.36

    # Howling storm mast wind
    fc_gale = 420.0 + 210.0 * np.sin(math.tau * (1.0 / dur) * t + 0.5)
    gale_l = ss.zdf_svf(rng.standard_normal(n_tot), fc_gale, q=4.2, mode=1) * 0.28
    gale_r = ss.zdf_svf(rng.standard_normal(n_tot), fc_gale * 1.14, q=4.2, mode=1) * 0.28

    # Sea spray mist
    sos_sp = signal.butter(2, [2400.0, 8200.0], btype="band", fs=SR, output="sos")
    sp_l = signal.sosfilt(sos_sp, rng.standard_normal(n_tot)) * wave_l * 0.16
    sp_r = signal.sosfilt(sos_sp, rng.standard_normal(n_tot)) * wave_r * 0.16

    return _finalize_ambience(np.column_stack((surf_l + gale_l + sp_l, surf_r + gale_r + sp_r)), n_loop, hp_hz=55.0)


def sfx_crypt_wind_ambience():
    """Subterranean Ossuary Resonance, Torch Draft & Arctic Frost Whisper (Ossuary & Boreal Abbey, 8.5s)."""
    dur = 7.0
    n_loop = int(SR * dur)
    n_tot = int(SR * (dur + 1.5))
    t = np.arange(n_tot, dtype=np.float64) / SR
    rng = np.random.default_rng(8003)

    # Hollow subterranean stone wind resonance
    fc1 = 185.0 + 55.0 * np.sin(math.tau * (1.0 / dur) * t)
    fc2 = 540.0 + 160.0 * np.sin(math.tau * (2.0 / dur) * t + 1.1)
    w1_l = ss.zdf_svf(rng.standard_normal(n_tot), fc1, q=4.5, mode=1) * 0.30
    w1_r = ss.zdf_svf(rng.standard_normal(n_tot), fc1 * 1.09, q=4.5, mode=1) * 0.30
    w2_l = ss.zdf_svf(rng.standard_normal(n_tot), fc2, q=5.2, mode=1) * 0.18
    w2_r = ss.zdf_svf(rng.standard_normal(n_tot), fc2 * 1.12, q=5.2, mode=1) * 0.18

    # Torch crackle & icy shimmer speckles
    specks = np.zeros((n_tot, 2), dtype=np.float64)
    for _ in range(75):
        idx = int(rng.integers(0, n_loop))
        dlen = int(rng.uniform(0.010, 0.030) * SR)
        if idx + dlen >= n_tot:
            continue
        lt = np.arange(dlen, dtype=np.float64) / SR
        v = np.sin(math.tau * rng.uniform(2200.0, 6400.0) * lt) * np.exp(-lt / 0.008)
        gl, gr = ss.pan_gains(rng.uniform(-0.88, 0.88))
        a = rng.uniform(0.025, 0.075)
        specks[idx:idx + dlen, 0] += v * a * gl
        specks[idx:idx + dlen, 1] += v * a * gr

    return _finalize_ambience(np.column_stack((w1_l + w2_l, w1_r + w2_r)) + specks, n_loop, hp_hz=62.0)


def sfx_astral_sanctum_ambience():
    """Ethereal Cosmic Cathedral Wind-Choir Drone & Harmonic Glass Shimmer (Astral/Throne/Sylvan, 8.5s)."""
    dur = 7.0
    n_loop = int(SR * dur)
    n_tot = int(SR * (dur + 1.5))
    t = np.arange(n_tot, dtype=np.float64) / SR
    rng = np.random.default_rng(8004)

    # Shimmering resonant harmonic glass-wind drone (E minor pentatonic overtones)
    st = np.zeros((n_tot, 2), dtype=np.float64)
    for idx, hz in enumerate((164.81, 246.94, 329.63, 493.88, 659.25)):
        mod = 0.65 + 0.35 * np.sin(math.tau * ((1.0 + (idx % 2)) / dur) * t + idx * 1.2)
        amp = 0.14 / (1.0 + 0.35 * idx)
        st[:, 0] += np.sin(math.tau * hz * t) * mod * amp
        st[:, 1] += np.sin(math.tau * (hz * 1.003) * t + 0.7) * mod * amp

    # Soft celestial air breeze
    fc = 720.0 + 280.0 * np.sin(math.tau * (1.0 / dur) * t)
    air_l = ss.zdf_svf(rng.standard_normal(n_tot), fc, q=3.8, mode=1) * 0.24
    air_r = ss.zdf_svf(rng.standard_normal(n_tot), fc * 1.11, q=3.8, mode=1) * 0.24
    st[:, 0] += air_l
    st[:, 1] += air_r

    return _finalize_ambience(st, n_loop, hp_hz=70.0)


def build_all_extra_sfx():
    os.makedirs(SFX_DIR, exist_ok=True)
    builders = {
        "super_flash": sfx_super_flash,
        "super_ready": sfx_super_ready,
        "armor_absorb": sfx_armor_absorb,
        "chill_proc": sfx_chill_proc,
        "lifesteal": sfx_lifesteal,
        "hit_slash_0": lambda: sfx_hit_slash(0),
        "hit_slash_1": lambda: sfx_hit_slash(1),
        "hit_slash_2": lambda: sfx_hit_slash(2),
        "air_launch": sfx_air_launch,
        "combo_finish": sfx_combo_finish,
        "kick_2": sfx_kick_take3,
        "dash_1": sfx_dash_take2,
        "land_1": sfx_land_take2,
        "footstep_0": lambda: sfx_footstep(0),
        "footstep_1": lambda: sfx_footstep(1),
        "footstep_2": lambda: sfx_footstep(2),
        "ui_char_select": sfx_ui_char_select,
        "ui_stage": sfx_ui_stage,
        "ui_track": sfx_ui_track,
        "belfry_ambience": sfx_belfry_ambience_v2,
        "storm_sea_ambience": sfx_storm_sea_ambience,
        "crypt_wind_ambience": sfx_crypt_wind_ambience,
        "astral_sanctum_ambience": sfx_astral_sanctum_ambience,
    }
    tot = 0
    for name, fn in builders.items():
        st = fn()
        q = AMB_Q if name.endswith("_ambience") else SFX_Q
        p = os.path.join(SFX_DIR, f"{name}.ogg")
        ss.save_ogg_vorbis(p, st, quality=q)
        sz = os.path.getsize(p)
        tot += sz
        print(f"  + {name}.ogg ({len(st)/SR:.2f}s | {sz/1024:.1f} KB)")
    return tot


if __name__ == "__main__":
    t0 = time.time()
    print("=== Queen's Battleground — AAA Combat Mechanics & Multi-Stage Ambience SFX ===")
    tot = build_all_extra_sfx()
    print(f"Done in {time.time() - t0:.2f}s | Subtotal: {tot / 1024:.1f} KB")
