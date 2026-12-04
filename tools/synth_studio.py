"""Studio-Grade 64-bit Modular Synthesizer, Drum Machine, Spatial FX Rack & Mastering Engine.

Designed for Queen's Battleground OST & Combat SFX production at AAA studio standards:
  - PolyBLEP band-limited anti-aliased oscillators (Saw, Pulse/PWM, Tri, Sine)
  - 7-Voice Stereo Unison Hypersaw / Supersaw (Roland JP-8000 / Access Virus detune curves)
  - Through-Zero FM synthesis (Lately Bass, gothic FM bells/organs, metallic industrial tones)
  - Zero-Delay Feedback (ZDF) 4-pole 24 dB/oct Transistor Ladder Filter (Moog / TB-303 acid)
  - Zero-Delay Feedback (ZDF) 2-pole State-Variable Filter (LP / BP / HP / Notch)
  - TR-909/808 & Industrial Breakbeat drum synthesizers (metallic 6-osc hi-hats, tuned kicks,
    multi-layered snappy snares, staggered 909 claps, breakbeat ghost percussion, anvil clangs)
  - 8-Line Hadamard Feedback Delay Network (FDN) Modulated Stereo Hall/Plate Reverb
  - Tempo-Synced Analog BBD Ping-Pong Stereo Delay, Dual-Voice Ensemble Chorus, Stereo Phaser
  - Oversampled Tube/Tape Saturation, Industrial Amp Stack, Sidechain Compressor/Ducker
  - Full Mastering Chain: Sub-sonic HPF, Mid/Side EQ & Bass Mono-Maker, SSL-style Glue Bus
    Compressor, Multiband Exciter, 4x-Oversampled True-Peak Lookahead Brickwall Limiter
  - Circular-Tail Seamless Looping (zero click, zero truncated reverb/delay tails!)
"""
import math
import numpy as np
from numba import njit
from scipy import signal
import soundfile as sf

SR = 44100


# ==============================================================================
# PITCH & TIMING UTILITIES
# ==============================================================================

def midi_to_hz(note):
    """Convert MIDI note number (int, float, or ndarray) to Hz (A4=440)."""
    return 440.0 * (2.0 ** ((np.asarray(note, dtype=np.float64) - 69.0) / 12.0))


def db_to_lin(db):
    return 10.0 ** (db / 20.0)


def lin_to_db(lin):
    return 20.0 * math.log10(max(1e-12, float(lin)))


def pan_gains(pan):
    """Equal-power stereo panning (-1.0 left .. +1.0 right)."""
    p = max(-1.0, min(1.0, float(pan)))
    ang = (p + 1.0) * (math.pi * 0.25)
    return math.cos(ang), math.sin(ang)


def make_stereo(mono, pan=0.0):
    gl, gr = pan_gains(pan)
    out = np.empty((len(mono), 2), dtype=np.float64)
    out[:, 0] = mono * gl
    out[:, 1] = mono * gr
    return out


# ==============================================================================
# NUMBA-JIT ANTI-ALIASED OSCILLATORS (POLYBLEP)
# ==============================================================================

@njit(cache=True)
def _polyblep(t, dt):
    if dt <= 0.0:
        return 0.0
    if t < dt:
        x = t / dt
        return x + x - x * x - 1.0
    elif t > 1.0 - dt:
        x = (t - 1.0) / dt
        return x * x + x + x + 1.0
    return 0.0


@njit(cache=True)
def osc_saw_array(freq_arr, sr=SR, init_phase=0.0):
    """Band-limited PolyBLEP sawtooth oscillator with per-sample frequency array."""
    n = len(freq_arr)
    out = np.empty(n, dtype=np.float64)
    ph = init_phase % 1.0
    inv_sr = 1.0 / sr
    for i in range(n):
        dt = freq_arr[i] * inv_sr
        if dt > 0.45:
            dt = 0.45
        v = 2.0 * ph - 1.0
        v -= _polyblep(ph, dt)
        out[i] = v
        ph += dt
        if ph >= 1.0:
            ph -= int(ph)
    return out


@njit(cache=True)
def osc_pulse_array(freq_arr, pw_arr, sr=SR, init_phase=0.0):
    """Band-limited PolyBLEP pulse/PWM oscillator with per-sample freq & pulse-width."""
    n = len(freq_arr)
    out = np.empty(n, dtype=np.float64)
    ph = init_phase % 1.0
    inv_sr = 1.0 / sr
    for i in range(n):
        dt = freq_arr[i] * inv_sr
        if dt > 0.45:
            dt = 0.45
        pw = pw_arr[i]
        if pw < 0.05:
            pw = 0.05
        elif pw > 0.95:
            pw = 0.95
        v = 1.0 if ph < pw else -1.0
        v += _polyblep(ph, dt)
        ph2 = ph - pw
        if ph2 < 0.0:
            ph2 += 1.0
        v -= _polyblep(ph2, dt)
        out[i] = v
        ph += dt
        if ph >= 1.0:
            ph -= int(ph)
    return out


@njit(cache=True)
def osc_tri_array(freq_arr, sr=SR, init_phase=0.0):
    """Warm band-limited triangle via leaky integration of PolyBLEP square."""
    n = len(freq_arr)
    out = np.empty(n, dtype=np.float64)
    ph = init_phase % 1.0
    inv_sr = 1.0 / sr
    acc = 0.0
    for i in range(n):
        dt = freq_arr[i] * inv_sr
        if dt > 0.45:
            dt = 0.45
        sq = 1.0 if ph < 0.5 else -1.0
        sq += _polyblep(ph, dt)
        ph2 = ph - 0.5
        if ph2 < 0.0:
            ph2 += 1.0
        sq -= _polyblep(ph2, dt)
        acc = (1.0 - dt * 0.05) * acc + 4.0 * dt * sq
        if acc > 1.2:
            acc = 1.2
        elif acc < -1.2:
            acc = -1.2
        out[i] = acc
        ph += dt
        if ph >= 1.0:
            ph -= int(ph)
    return out


@njit(cache=True)
def osc_supersaw_stereo(freq_arr, detune_cents=18.0, mix=0.72, stereo_spread=0.88, sr=SR, seed=1):
    """Roland JP-8000 / Access Virus 7-Voice Stereo Unison Supersaw."""
    n = len(freq_arr)
    out = np.zeros((n, 2), dtype=np.float64)
    # Authentic asymmetric JP-8000 detune offsets & panoramic spread
    offsets = np.array([-1.0, -0.56, -0.22, 0.0, 0.21, 0.58, 1.02], dtype=np.float64)
    pans = np.array([-1.0, 0.72, -0.42, 0.0, 0.44, -0.74, 1.0], dtype=np.float64) * stereo_spread
    # Deterministic phase dispersion (prevents comb-flanging laser start!)
    phases = np.array([0.13, 0.41, 0.77, 0.0, 0.29, 0.63, 0.89], dtype=np.float64)
    inv_sr = 1.0 / sr

    for v_idx in range(7):
        ratio = 2.0 ** ((offsets[v_idx] * detune_cents) / 1200.0)
        amp = 1.0 if v_idx == 3 else (mix * 0.52)
        p = pans[v_idx]
        ang = (p + 1.0) * (math.pi * 0.25)
        gl = math.cos(ang) * amp * 0.36
        gr = math.sin(ang) * amp * 0.36
        ph = (phases[v_idx] + seed * 0.173 * (v_idx + 1)) % 1.0
        for i in range(n):
            dt = freq_arr[i] * ratio * inv_sr
            if dt > 0.45:
                dt = 0.45
            val = 2.0 * ph - 1.0 - _polyblep(ph, dt)
            out[i, 0] += val * gl
            out[i, 1] += val * gr
            ph += dt
            if ph >= 1.0:
                ph -= int(ph)
    return out


# ==============================================================================
# NUMBA-JIT ZERO-DELAY FEEDBACK (ZDF) ANALOG FILTERS
# ==============================================================================

@njit(cache=True)
def zdf_ladder_lp(x, cutoff_arr, res=0.45, drive=1.35, sr=SR):
    """Non-linear 4-pole 24 dB/oct Transistor Ladder Filter (Moog / TB-303 Acid).

    Uses 2x internal oversampling with per-stage tanh saturation for authentic
    warmth, liquid acid resonance, and total stability across wild sweeps!
    """
    n = len(x)
    out = np.empty(n, dtype=np.float64)
    s1 = 0.0
    s2 = 0.0
    s3 = 0.0
    s4 = 0.0
    inv_sr2 = 0.5 / sr
    prev_in = 0.0
    k_res = min(3.75, max(0.0, res * 3.65))
    comp = 1.0 + k_res * 0.28  # Bass passband compensation

    for i in range(n):
        fc = cutoff_arr[i]
        if fc < 25.0:
            fc = 25.0
        elif fc > sr * 0.44:
            fc = sr * 0.44
        g = math.tan(math.pi * fc * inv_sr2)
        G = g / (1.0 + g)
        G2 = G * G
        G3 = G2 * G
        G4 = G2 * G2
        in_cur = x[i]

        # 2x oversampled ZDF Newton-free exact linear estimate + nonlinear stages
        for sub in range(2):
            u_in = (0.5 * (prev_in + in_cur) if sub == 0 else in_cur) * drive
            S = G3 * s1 + G2 * s2 + G * s3 + s4
            u = (u_in * comp - k_res * S) / (1.0 + k_res * G4)
            u = math.tanh(u)

            v1 = (u - s1) * G
            y1 = math.tanh(v1 + s1)
            s1 = y1 + v1

            v2 = (y1 - s2) * G
            y2 = math.tanh(v2 + s2)
            s2 = y2 + v2

            v3 = (y2 - s3) * G
            y3 = math.tanh(v3 + s3)
            s3 = y3 + v3

            v4 = (y3 - s4) * G
            y4 = v4 + s4
            s4 = y4 + v4

        out[i] = y4 / max(1.0, math.tanh(drive))
        prev_in = in_cur
    return out


@njit(cache=True)
def zdf_svf(x, cutoff_arr, q=0.707, mode=0, sr=SR):
    """Zero-Delay Feedback 2-pole State-Variable Filter (Oberheim SEM / Roland Juno).
    mode: 0=LP, 1=BP, 2=HP, 3=Notch
    """
    n = len(x)
    out = np.empty(n, dtype=np.float64)
    ic1 = 0.0
    ic2 = 0.0
    inv_sr = 1.0 / sr
    k = 1.0 / max(0.5, q)
    for i in range(n):
        fc = cutoff_arr[i]
        if fc < 20.0:
            fc = 20.0
        elif fc > sr * 0.45:
            fc = sr * 0.45
        g = math.tan(math.pi * fc * inv_sr)
        a1 = 1.0 / (1.0 + g * (g + k))
        a2 = g * a1
        a3 = g * a2
        v0 = x[i]
        v3 = v0 - ic2
        v1 = a1 * ic1 + a2 * v3
        v2 = ic2 + a2 * ic1 + a3 * v3
        ic1 = 2.0 * v1 - ic1
        ic2 = 2.0 * v2 - ic2
        if mode == 0:
            out[i] = v2
        elif mode == 1:
            out[i] = v1
        elif mode == 2:
            out[i] = v0 - k * v1 - v2
        else:
            out[i] = v0 - k * v1
    return out


def zdf_svf_stereo(st, cutoff_arr, q=0.707, mode=0, sr=SR):
    out = np.empty_like(st)
    out[:, 0] = zdf_svf(st[:, 0], cutoff_arr, q=q, mode=mode, sr=sr)
    out[:, 1] = zdf_svf(st[:, 1], cutoff_arr, q=q, mode=mode, sr=sr)
    return out


def zdf_ladder_stereo(st, cutoff_arr, res=0.35, drive=1.2, sr=SR):
    out = np.empty_like(st)
    out[:, 0] = zdf_ladder_lp(st[:, 0], cutoff_arr, res=res, drive=drive, sr=sr)
    out[:, 1] = zdf_ladder_lp(st[:, 1], cutoff_arr, res=res, drive=drive, sr=sr)
    return out


# ==============================================================================
# ENVELOPES & MODULATORS
# ==============================================================================

def adsr_env(n, a_sec, d_sec, s_lvl, r_sec, gate_samples=None, sr=SR):
    """Smooth exponential-decay studio ADSR envelope."""
    if gate_samples is None:
        gate_samples = max(1, n - int(r_sec * sr))
    a_n = max(1, int(a_sec * sr))
    d_n = max(1, int(d_sec * sr))
    r_n = max(1, int(r_sec * sr))
    env = np.zeros(n, dtype=np.float64)

    # Attack
    end_a = min(gate_samples, a_n, n)
    if end_a > 0:
        env[:end_a] = np.linspace(0.0, 1.0, end_a, endpoint=False)

    # Decay -> Sustain
    if gate_samples > end_a and end_a < n:
        end_d = min(gate_samples, end_a + d_n, n)
        t_d = np.linspace(0.0, 1.0, max(1, end_d - end_a))
        env[end_a:end_d] = s_lvl + (1.0 - s_lvl) * np.exp(-5.0 * t_d)
        if gate_samples > end_d and end_d < n:
            end_s = min(gate_samples, n)
            env[end_d:end_s] = s_lvl

    # Release
    if gate_samples < n:
        start_val = env[gate_samples - 1] if gate_samples > 0 else s_lvl
        rel_len = min(r_n, n - gate_samples)
        t_r = np.linspace(0.0, 1.0, rel_len)
        env[gate_samples:gate_samples + rel_len] = start_val * np.exp(-6.2 * t_r) * (1.0 - t_r)
    return env


def exp_decay(n, tau_sec, attack_ms=1.5, sr=SR):
    t = np.arange(n, dtype=np.float64) / sr
    env = np.exp(-t / max(1e-4, tau_sec))
    a_n = max(1, int(attack_ms * 0.001 * sr))
    if a_n < n:
        env[:a_n] *= np.linspace(0.0, 1.0, a_n)
    return env


# ==============================================================================
# STUDIO INSTRUMENT SYNTHESIZERS
# ==============================================================================

def synth_tb303_acid(notes, step_dur, total_samples, cutoff_base=420.0, env_mod=2400.0,
                     res=0.72, decay_s=0.16, drive=2.2, waveform="saw",
                     cutoff_macro=None, sr=SR):
    """Authentic Roland TB-303 Acid Bassline with pitch slides, accents, and ZDF ladder squelch.

    notes: list of tuples (step_idx, midi_note, accent_bool, slide_bool, gate_steps)
    """
    freq_arr = np.full(total_samples, 55.0, dtype=np.float64)
    cutoff_arr = np.full(total_samples, cutoff_base, dtype=np.float64)
    amp_arr = np.zeros(total_samples, dtype=np.float64)

    # Sort events by step
    events = sorted(notes, key=lambda e: e[0])
    prev_hz = None
    for idx, (st, midi_n, accent, slide, gate_st) in enumerate(events):
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(64, int(round((dur_s + 0.04) * sr))))
        hz = float(midi_to_hz(midi_n))

        # Pitch array with authentic 60ms RC portamento slide
        if slide and prev_hz is not None:
            t_loc = np.arange(n_samp, dtype=np.float64) / sr
            slide_curve = prev_hz + (hz - prev_hz) * (1.0 - np.exp(-t_loc / 0.032))
            freq_arr[i0:i0 + n_samp] = slide_curve
        else:
            freq_arr[i0:i0 + n_samp] = hz
        prev_hz = hz

        # Filter & amplitude envelope (accent tightens decay & boosts squelch!)
        t_loc = np.arange(n_samp, dtype=np.float64) / sr
        dec = decay_s * (0.68 if accent else 1.0)
        mod_amt = env_mod * (1.68 if accent else 1.0)
        f_env = np.exp(-t_loc / max(0.02, dec))
        # Soft attack 2.5ms
        att = np.minimum(1.0, t_loc / 0.0025)
        cutoff_arr[i0:i0 + n_samp] = np.maximum(
            cutoff_arr[i0:i0 + n_samp],
            cutoff_base + mod_amt * f_env * att
        )

        gate_n = min(n_samp, max(32, int(round(dur_s * sr))))
        a_env = np.zeros(n_samp, dtype=np.float64)
        a_env[:gate_n] = np.minimum(1.0, np.arange(gate_n) / (0.002 * sr)) * (
            0.78 + 0.22 * np.exp(-t_loc[:gate_n] / (dec * 1.4))
        )
        if n_samp > gate_n:
            rel_n = n_samp - gate_n
            a_env[gate_n:] = a_env[gate_n - 1] * np.linspace(1.0, 0.0, rel_n) ** 2
        amp_arr[i0:i0 + n_samp] = np.maximum(amp_arr[i0:i0 + n_samp], a_env * (1.28 if accent else 0.92))

    if cutoff_macro is not None:
        cutoff_arr *= cutoff_macro[:total_samples]

    if waveform == "square":
        pw = np.full(total_samples, 0.5, dtype=np.float64)
        raw = osc_pulse_array(freq_arr, pw, sr=sr)
    else:
        raw = osc_saw_array(freq_arr, sr=sr)

    filt = zdf_ladder_lp(raw, cutoff_arr, res=res, drive=drive, sr=sr)
    # Acid distortion pedal warmth (asymmetric diode clipper)
    sig = filt * amp_arr
    sig = np.tanh(sig * 1.45 + 0.12 * sig * sig) * 0.82
    # High-pass rumble below 38 Hz
    sos = signal.butter(2, 38.0, btype="high", fs=sr, output="sos")
    sig = signal.sosfilt(sos, sig)
    return sig


def synth_rolling_bass(notes, step_dur, total_samples, cutoff_base=240.0, env_mod=1100.0,
                       sub_mix=0.58, res=0.22, drive=1.45, cutoff_macro=None, sr=SR):
    """Tight punchy Psy/Techno/Trance SH-101 / Moog rolling 16th-note bassline."""
    out = np.zeros(total_samples, dtype=np.float64)
    for st, midi_n, vel, gate_st in notes:
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(64, int(round((dur_s + 0.03) * sr))))
        hz = float(midi_to_hz(midi_n))
        t = np.arange(n_samp, dtype=np.float64) / sr

        # Subtle transient pitch punch on first 8ms (adds club punch!)
        f_arr = hz * (1.0 + 0.04 * np.exp(-t / 0.005))
        saw1 = osc_saw_array(f_arr, sr=sr, init_phase=0.0)
        saw2 = osc_saw_array(f_arr * 1.0035, sr=sr, init_phase=0.37)
        sub = np.sin(2.0 * math.pi * hz * t)

        macro_val = float(cutoff_macro[min(i0, len(cutoff_macro) - 1)]) if cutoff_macro is not None else 1.0
        f_env = cutoff_base * macro_val + env_mod * macro_val * np.exp(-t / 0.055)
        body = zdf_ladder_lp(0.55 * saw1 + 0.45 * saw2, f_env, res=res, drive=drive, sr=sr)
        mix = body * (1.0 - sub_mix * 0.45) + sub * sub_mix

        env = adsr_env(n_samp, 0.0018, 0.075, 0.55, 0.025, gate_samples=int(round(dur_s * sr)), sr=sr)
        out[i0:i0 + n_samp] += mix * env * vel

    sos = signal.butter(2, 32.0, btype="high", fs=sr, output="sos")
    return signal.sosfilt(sos, out)


def synth_industrial_riff(notes, step_dur, total_samples, cutoff_base=1800.0,
                          drive=4.2, stereo_width=0.82, sr=SR):
    """Frank Klepacki / Quake 3 Sonic Mayhem distorted power-chord industrial guitar-synth riff."""
    out = np.zeros((total_samples, 2), dtype=np.float64)
    for st, midi_n, vel, gate_st in notes:
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(64, int(round((dur_s + 0.045) * sr))))
        hz = float(midi_to_hz(midi_n))
        t = np.arange(n_samp, dtype=np.float64) / sr

        # Power chord stack: root + perfect fifth + octave (double-tracked L/R!)
        for ch, det in ((0, -0.0045), (1, 0.0052)):
            f_root = np.full(n_samp, hz * (1.0 + det), dtype=np.float64)
            f_fifth = f_root * 1.4983
            f_oct = f_root * 2.002
            pw = 0.28 + 0.14 * np.sin(2.0 * math.pi * 4.2 * t + ch * 1.3)
            # Pick transient noise burst (palm-mute chug!)
            rng = np.random.default_rng(int(st * 13 + ch * 7 + 1))
            pick = rng.standard_normal(n_samp) * np.exp(-t / 0.008) * 0.35

            raw = (0.48 * osc_saw_array(f_root, sr=sr, init_phase=0.1 * ch)
                   + 0.32 * osc_pulse_array(f_fifth, pw, sr=sr, init_phase=0.33 * ch)
                   + 0.22 * osc_saw_array(f_oct, sr=sr, init_phase=0.61 * ch)
                   + pick)
            # Guitar amp multi-stage asymmetric distortion
            sat = np.tanh(raw * drive + 0.25 * (raw ** 2))
            sat = np.tanh(sat * 1.75)
            # Cabinet filter sweep (palm mute chug envelope)
            fc = np.full(n_samp, cutoff_base, dtype=np.float64) + 2100.0 * np.exp(-t / 0.06)
            cab = zdf_svf(sat, fc, q=1.15, mode=0, sr=sr)
            env = adsr_env(n_samp, 0.002, 0.09, 0.72, 0.035, gate_samples=int(round(dur_s * sr)), sr=sr)
            out[i0:i0 + n_samp, ch] += cab * env * vel * 0.58

    # Guitar cabinet presence EQ (carve mud < 150 Hz, boost bite @ 2.2 kHz)
    sos_hp = signal.butter(2, 145.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_hp, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_hp, out[:, 1])
    if stereo_width < 1.0:
        mid = 0.5 * (out[:, 0] + out[:, 1])
        side = 0.5 * (out[:, 0] - out[:, 1]) * stereo_width
        out[:, 0] = mid + side
        out[:, 1] = mid - side
    return out


def synth_supersaw_lead(notes, step_dur, total_samples, detune=20.0, cutoff=4200.0,
                        env_mod=3600.0, res=0.26, attack=0.005, release=0.14,
                        glide_ms=22.0, vibrato_hz=5.4, vibrato_cents=9.0,
                        cutoff_macro=None, sr=SR):
    """Tekken 6 / Trance / Lazerhawk 7-Voice Stereo Unison Hypersaw Lead."""
    out = np.zeros((total_samples, 2), dtype=np.float64)
    events = sorted(notes, key=lambda e: e[0])
    prev_hz = None
    for idx, (st, midi_n, vel, gate_st) in enumerate(events):
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(64, int(round((dur_s + release + 0.04) * sr))))
        hz = float(midi_to_hz(midi_n))
        t = np.arange(n_samp, dtype=np.float64) / sr

        if prev_hz is not None and glide_ms > 0.0:
            tau = glide_ms * 0.001
            f_arr = prev_hz + (hz - prev_hz) * (1.0 - np.exp(-t / tau))
        else:
            f_arr = np.full(n_samp, hz, dtype=np.float64)
        prev_hz = hz

        # Expressive delayed vibrato on sustained notes
        if vibrato_cents > 0.0:
            vib_env = np.clip((t - 0.12) / 0.18, 0.0, 1.0)
            f_arr = f_arr * (2.0 ** ((vib_env * vibrato_cents * np.sin(2.0 * math.pi * vibrato_hz * t)) / 1200.0))

        raw_st = osc_supersaw_stereo(f_arr, detune_cents=detune, mix=0.78, stereo_spread=0.90, sr=sr, seed=idx + 1)
        macro_v = float(cutoff_macro[min(i0, len(cutoff_macro) - 1)]) if cutoff_macro is not None else 1.0
        fc = np.clip(cutoff * macro_v + env_mod * macro_v * np.exp(-t / 0.11), 160.0, 14000.0)
        flt = zdf_svf_stereo(raw_st, fc, q=0.707 + res * 2.2, mode=0, sr=sr)
        env = adsr_env(n_samp, attack, 0.14, 0.72, release, gate_samples=int(round(dur_s * sr)), sr=sr)
        out[i0:i0 + n_samp, 0] += flt[:, 0] * env * vel
        out[i0:i0 + n_samp, 1] += flt[:, 1] * env * vel

    sos_hp = signal.butter(2, 190.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_hp, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_hp, out[:, 1])
    return out


def synth_arp_pluck(notes, step_dur, total_samples, cutoff_base=900.0, env_mod=4800.0,
                    decay_s=0.11, fm_amt=0.35, pan_swing=0.65, cutoff_macro=None, sr=SR):
    """Crisp crystalline cyber-gothic 16th-note arpeggio pluck (Daft Punk / Cytus / Trance)."""
    out = np.zeros((total_samples, 2), dtype=np.float64)
    for idx, (st, midi_n, vel, gate_st) in enumerate(notes):
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(64, int(round((dur_s + 0.18) * sr))))
        hz = float(midi_to_hz(midi_n))
        t = np.arange(n_samp, dtype=np.float64) / sr

        f_arr = np.full(n_samp, hz, dtype=np.float64)
        saw = osc_saw_array(f_arr, sr=sr, init_phase=0.17 * idx)
        # FM metallic bell-pluck attack transient (2:1 + 3:1 ratios)
        fm_env = np.exp(-t / 0.045)
        fm_mod = np.sin(2.0 * math.pi * hz * 3.0 * t) * (fm_amt * 2.6 * fm_env)
        fm_car = np.sin(2.0 * math.pi * hz * t + fm_mod)
        mix = 0.62 * saw + 0.38 * fm_car

        macro_v = float(cutoff_macro[min(i0, len(cutoff_macro) - 1)]) if cutoff_macro is not None else 1.0
        fc = np.clip(cutoff_base * macro_v + env_mod * macro_v * np.exp(-t / decay_s), 220.0, 15500.0)
        flt = zdf_svf(mix, fc, q=1.35, mode=0, sr=sr)
        env = exp_decay(n_samp, decay_s * 1.45, attack_ms=1.5, sr=sr)
        # Alternating subtle stereo auto-pan for hypnotic movement!
        p = math.sin(idx * 0.92) * pan_swing
        gl, gr = pan_gains(p)
        sig = flt * env * vel * 0.62
        out[i0:i0 + n_samp, 0] += sig * gl
        out[i0:i0 + n_samp, 1] += sig * gr

    sos_hp = signal.butter(2, 220.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_hp, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_hp, out[:, 1])
    return out


def synth_gothic_pad(chords, step_dur, total_samples, cutoff_base=1350.0, organ_mix=0.35,
                     detune=14.0, attack=0.18, release=0.38, cutoff_macro=None, sr=SR):
    """Lush wide nocturnal dark cathedral supersaw + pipe-organ harmonic pad."""
    out = np.zeros((total_samples, 2), dtype=np.float64)
    for c_idx, (st, midi_notes, vel, gate_st) in enumerate(chords):
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(128, int(round((dur_s + release) * sr))))
        t = np.arange(n_samp, dtype=np.float64) / sr
        chord_st = np.zeros((n_samp, 2), dtype=np.float64)
        inv_n = 1.0 / max(1, len(midi_notes))
        for n_i, mn in enumerate(midi_notes):
            hz = float(midi_to_hz(mn))
            f_arr = np.full(n_samp, hz, dtype=np.float64)
            ss = osc_supersaw_stereo(f_arr, detune_cents=detune, mix=0.72, stereo_spread=0.95, sr=sr, seed=c_idx * 7 + n_i)
            # Gothic pipe-organ harmonic drawbars (8', 4', 2-2/3', 2')
            org = (0.45 * np.sin(2.0 * math.pi * hz * t)
                   + 0.28 * np.sin(2.0 * math.pi * hz * 2.0 * t + 0.4)
                   + 0.16 * np.sin(2.0 * math.pi * hz * 3.0 * t + 1.1)
                   + 0.11 * np.sin(2.0 * math.pi * hz * 4.0 * t + 2.0))
            p = ((n_i / max(1, len(midi_notes) - 1)) * 2.0 - 1.0) * 0.55 if len(midi_notes) > 1 else 0.0
            gl, gr = pan_gains(p)
            chord_st[:, 0] += (ss[:, 0] * (1.0 - organ_mix) + org * organ_mix * gl * 0.65) * inv_n
            chord_st[:, 1] += (ss[:, 1] * (1.0 - organ_mix) + org * organ_mix * gr * 0.65) * inv_n

        # Slow breathing filter LFO
        macro_v = cutoff_macro[i0:i0 + n_samp] if cutoff_macro is not None else np.ones(n_samp)
        fc = np.clip(cutoff_base * macro_v * (0.82 + 0.28 * np.sin(2.0 * math.pi * 0.35 * t + c_idx)), 240.0, 9500.0)
        flt = zdf_svf_stereo(chord_st, fc, q=0.85, mode=0, sr=sr)
        env = adsr_env(n_samp, attack, 0.35, 0.85, release, gate_samples=int(round(dur_s * sr)), sr=sr)
        out[i0:i0 + n_samp, 0] += flt[:, 0] * env * vel
        out[i0:i0 + n_samp, 1] += flt[:, 1] * env * vel

    sos_hp = signal.butter(2, 165.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_hp, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_hp, out[:, 1])
    return out


def synth_reese_bass(notes, step_dur, total_samples, cutoff_base=650.0, detune_cents=28.0,
                     drive=2.4, sr=SR):
    """Neuro-industrial / Payday 2 Assault roaring Reese bass with beating phase cancellation."""
    out = np.zeros((total_samples, 2), dtype=np.float64)
    for idx, (st, midi_n, vel, gate_st) in enumerate(notes):
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(64, int(round((dur_s + 0.08) * sr))))
        hz = float(midi_to_hz(midi_n))
        t = np.arange(n_samp, dtype=np.float64) / sr
        f_arr = np.full(n_samp, hz, dtype=np.float64)

        # Dual detuned saws + sub + subtle mid-range stereo chorus width
        r_up = 2.0 ** (detune_cents / 1200.0)
        r_dn = 2.0 ** (-detune_cents / 1200.0)
        s1 = osc_saw_array(f_arr * r_up, sr=sr, init_phase=0.11 * idx)
        s2 = osc_saw_array(f_arr * r_dn, sr=sr, init_phase=0.57 * idx)
        s3 = osc_saw_array(f_arr * 2.004, sr=sr, init_phase=0.29 * idx)
        sub = np.sin(2.0 * math.pi * hz * t)

        raw_l = 0.45 * s1 + 0.35 * s2 + 0.25 * s3
        raw_r = 0.35 * s1 + 0.45 * s2 - 0.25 * s3
        fc = np.clip(cutoff_base + 1200.0 * (0.5 + 0.5 * np.sin(2.0 * math.pi * 1.8 * t)) * np.exp(-t / 0.6), 180.0, 5200.0)
        fl = np.tanh(zdf_ladder_lp(raw_l, fc, res=0.38, drive=drive, sr=sr) * 1.6)
        fr = np.tanh(zdf_ladder_lp(raw_r, fc, res=0.38, drive=drive, sr=sr) * 1.6)
        env = adsr_env(n_samp, 0.008, 0.12, 0.82, 0.06, gate_samples=int(round(dur_s * sr)), sr=sr)
        out[i0:i0 + n_samp, 0] += (fl * 0.68 + sub * 0.52) * env * vel
        out[i0:i0 + n_samp, 1] += (fr * 0.68 + sub * 0.52) * env * vel

    sos_hp = signal.butter(2, 34.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_hp, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_hp, out[:, 1])
    return out




def synth_hoover_stab(notes, step_dur, total_samples, cutoff_base=1650.0, pitch_env_semi=6.5,
                      detune_cents=34.0, res=0.35, drive=2.1, sr=SR):
    """Roland Alpha Juno / 90s Rave 'Hoover' PWM-Chorus Techno Stab (Payday 2 / Tekken energy)."""
    out = np.zeros((total_samples, 2), dtype=np.float64)
    offsets = (-1.0, -0.48, 0.0, 0.52, 1.0)
    pans = (-0.82, -0.40, 0.0, 0.42, 0.82)
    for idx, (st, midi_n, vel, gate_st) in enumerate(notes):
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(64, int(round((dur_s + 0.14) * sr))))
        hz = float(midi_to_hz(midi_n))
        t = np.arange(n_samp, dtype=np.float64) / sr

        # Signature Hoover pitch-drop + rapid chorus-vibrato sweep
        pitch_sweep = 2.0 ** ((pitch_env_semi * np.exp(-t / 0.055) + 0.18 * np.sin(2.0 * math.pi * 6.8 * t)) / 12.0)
        f_base = hz * pitch_sweep
        acc = np.zeros((n_samp, 2), dtype=np.float64)
        for vi, (off, pn) in enumerate(zip(offsets, pans)):
            f_v = f_base * (2.0 ** ((off * detune_cents) / 1200.0))
            pw = 0.50 + 0.36 * np.sin(2.0 * math.pi * (3.6 + 0.45 * vi) * t + vi * 1.1)
            v = 0.65 * osc_pulse_array(f_v, pw, sr=sr, init_phase=0.17 * vi) + 0.35 * osc_saw_array(f_v * 0.5, sr=sr, init_phase=0.23 * vi)
            gl, gr = pan_gains(pn)
            acc[:, 0] += v * gl * 0.28
            acc[:, 1] += v * gr * 0.28

        fc = np.clip(cutoff_base + 3200.0 * np.exp(-t / 0.095), 220.0, 13500.0)
        flt = zdf_svf_stereo(acc, fc, q=0.9 + res * 2.4, mode=0, sr=sr)
        flt = np.tanh(flt * drive) / math.tanh(drive)
        env = adsr_env(n_samp, 0.004, 0.12, 0.78, 0.10, gate_samples=int(round(dur_s * sr)), sr=sr)
        out[i0:i0 + n_samp] += flt * env[:, None] * vel

    sos_hp = signal.butter(2, 135.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_hp, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_hp, out[:, 1])
    return out


def synth_psy_bass(notes, step_dur, total_samples, cutoff_base=185.0, env_mod=2450.0,
                   decay_s=0.042, sub_mix=0.52, res=0.26, drive=1.55, cutoff_macro=None, sr=SR):
    """Phase-locked 16th-note Psy-Trance / Tekken Synthetic Pulse Rolling K-B-B-B Bassline."""
    out = np.zeros(total_samples, dtype=np.float64)
    for st, midi_n, vel, gate_st in notes:
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(48, int(round((dur_s + 0.022) * sr))))
        hz = float(midi_to_hz(midi_n))
        t = np.arange(n_samp, dtype=np.float64) / sr

        # Phase-locked sawtooth + ultra-fast transient chirp for razor club articulation
        f_arr = hz * (1.0 + 0.08 * np.exp(-t / 0.0032))
        saw = osc_saw_array(f_arr, sr=sr, init_phase=0.0)
        sub = np.sin(2.0 * math.pi * hz * t)
        click = np.sin(2.0 * math.pi * (hz * 8.0) * t) * np.exp(-t / 0.0035) * 0.14

        macro_val = float(cutoff_macro[min(i0, len(cutoff_macro) - 1)]) if cutoff_macro is not None else 1.0
        f_env = np.clip(cutoff_base * macro_val + env_mod * macro_val * np.exp(-t / max(0.015, decay_s)), 90.0, 12000.0)
        body = zdf_ladder_lp(saw, f_env, res=res, drive=drive, sr=sr)
        sig = body * (1.0 - sub_mix * 0.42) + sub * sub_mix + click

        env = adsr_env(n_samp, 0.0012, 0.045, 0.48, 0.016, gate_samples=int(round(dur_s * sr)), sr=sr)
        out[i0:i0 + n_samp] += np.tanh(sig * 1.18) * env * vel

    sos_hp = signal.butter(2, 34.0, btype="high", fs=sr, output="sos")
    return signal.sosfilt(sos_hp, out)


def synth_formant_lead(notes, step_dur, total_samples, vowel_seq=(0, 1, 2, 3), drive=1.9,
                       vibrato_hz=5.6, stereo_spread=0.68, sr=SR):
    """Instrumental Daft Punk / Lazerhawk Talking Formant-Filter Electro Synth (zero vocals)."""
    # Classic 3-formant resonant filter frequencies (Hz): A, E, I, O, U
    formants = (
        (730.0, 1090.0, 2440.0),
        (530.0, 1840.0, 2480.0),
        (390.0, 2290.0, 3010.0),
        (570.0, 840.0, 2410.0),
        (440.0, 1020.0, 2240.0),
    )
    out = np.zeros((total_samples, 2), dtype=np.float64)
    events = sorted(notes, key=lambda e: e[0])
    prev_hz = None
    for idx, (st, midi_n, vel, gate_st) in enumerate(events):
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(64, int(round((dur_s + 0.14) * sr))))
        hz = float(midi_to_hz(midi_n))
        t = np.arange(n_samp, dtype=np.float64) / sr

        if prev_hz is not None:
            f_arr = prev_hz + (hz - prev_hz) * (1.0 - np.exp(-t / 0.022))
        else:
            f_arr = np.full(n_samp, hz, dtype=np.float64)
        prev_hz = hz
        vib = np.clip((t - 0.08) / 0.14, 0.0, 1.0) * 11.0 * np.sin(2.0 * math.pi * vibrato_hz * t)
        f_arr = f_arr * (2.0 ** (vib / 1200.0))

        # Harmonically rich buzz excitation (saw + narrow pulse)
        pw = np.full(n_samp, 0.24, dtype=np.float64)
        exc = 0.58 * osc_saw_array(f_arr, sr=sr, init_phase=0.1 * idx) + 0.42 * osc_pulse_array(f_arr, pw, sr=sr, init_phase=0.3 * idx)
        exc = np.tanh(exc * drive)

        v0 = formants[vowel_seq[idx % len(vowel_seq)] % len(formants)]
        v1 = formants[vowel_seq[(idx + 1) % len(vowel_seq)] % len(formants)]
        morph = np.clip(t / max(0.08, dur_s * 0.85), 0.0, 1.0)
        f1 = v0[0] + (v1[0] - v0[0]) * morph
        f2 = v0[1] + (v1[1] - v0[1]) * morph
        f3 = v0[2] + (v1[2] - v0[2]) * morph

        b1 = zdf_svf(exc, f1, q=4.5, mode=1, sr=sr) * 0.95
        b2 = zdf_svf(exc, f2, q=5.8, mode=1, sr=sr) * 0.78
        b3 = zdf_svf(exc, f3, q=6.5, mode=1, sr=sr) * 0.45
        raw_l = b1 + b2 * 1.15 + b3 * 0.75 + exc * 0.14
        raw_r = b1 + b2 * 0.78 + b3 * 1.18 + exc * 0.14

        env = adsr_env(n_samp, 0.005, 0.10, 0.78, 0.11, gate_samples=int(round(dur_s * sr)), sr=sr)
        p = math.sin(idx * 0.9) * stereo_spread * 0.35
        gl, gr = pan_gains(p)
        out[i0:i0 + n_samp, 0] += raw_l * env * vel * gl
        out[i0:i0 + n_samp, 1] += raw_r * env * vel * gr

    sos_hp = signal.butter(2, 220.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_hp, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_hp, out[:, 1])
    return out


def synth_cyber_metal_riff(notes, step_dur, total_samples, cutoff_base=2200.0,
                           drive=5.2, fm_grit=1.35, stereo_width=0.92, sr=SR):
    """Quake 3 / Sonic Mayhem / Frontline Assembly Crushed FM Industrial Cyber-Metal Riff."""
    out = np.zeros((total_samples, 2), dtype=np.float64)
    for st, midi_n, vel, gate_st in notes:
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(64, int(round((dur_s + 0.05) * sr))))
        hz = float(midi_to_hz(midi_n))
        t = np.arange(n_samp, dtype=np.float64) / sr

        for ch, det in ((0, -0.0055), (1, 0.0061)):
            f_root = np.full(n_samp, hz * (1.0 + det), dtype=np.float64)
            f_fifth = f_root * 1.4983
            f_sub = f_root * 0.5
            # Aggressive through-zero FM metallic edge
            fm_mod = np.sin(2.0 * math.pi * (hz * 2.005) * t) * (fm_grit * np.exp(-t / 0.14))
            fm_car = np.sin(2.0 * math.pi * hz * (1.0 + det) * t + fm_mod)
            rng = np.random.default_rng(int(st * 19 + ch * 11 + 3))
            pick = rng.standard_normal(n_samp) * np.exp(-t / 0.006) * 0.48
            raw = (0.42 * osc_saw_array(f_root, sr=sr, init_phase=0.13 * ch)
                   + 0.30 * osc_saw_array(f_fifth, sr=sr, init_phase=0.41 * ch)
                   + 0.24 * fm_car + 0.18 * osc_saw_array(f_sub, sr=sr, init_phase=0.7 * ch) + pick)
            # Asymmetric wavefolder + high-gain metal cabinet distortion
            sat = np.tanh(raw * drive + 0.30 * np.sin(raw * 3.1))
            sat = np.tanh(sat * 1.9 + 0.22 * sat * sat)
            fc = np.clip(cutoff_base + 2800.0 * np.exp(-t / 0.055), 350.0, 9500.0)
            cab = zdf_svf(sat, fc, q=1.25, mode=0, sr=sr)
            env = adsr_env(n_samp, 0.0018, 0.075, 0.76, 0.032, gate_samples=int(round(dur_s * sr)), sr=sr)
            out[i0:i0 + n_samp, ch] += cab * env * vel * 0.54

    sos_hp = signal.butter(2, 130.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_hp, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_hp, out[:, 1])
    if stereo_width < 1.0:
        mid = 0.5 * (out[:, 0] + out[:, 1])
        side = 0.5 * (out[:, 0] - out[:, 1]) * stereo_width
        out[:, 0] = mid + side
        out[:, 1] = mid - side
    return out


def synth_gothic_clav(notes, step_dur, total_samples, bright=1.0, pan_spread=0.62, sr=SR):
    """Castlevania / Soulcalibur Baroque FM Harpsichord & Cyber-Clavinet Counter-Melody."""
    out = np.zeros((total_samples, 2), dtype=np.float64)
    for idx, (st, midi_n, vel, gate_st) in enumerate(notes):
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = max(0.18, gate_st * step_dur + 0.14)
        n_samp = min(total_samples - i0, int(round(dur_s * sr)))
        hz = float(midi_to_hz(midi_n))
        t = np.arange(n_samp, dtype=np.float64) / sr
        f_arr = np.full(n_samp, hz, dtype=np.float64)
        pw = np.full(n_samp, 0.14, dtype=np.float64)

        # Thin quill-plucked harpsichord string + FM harmonic brilliance
        str1 = osc_pulse_array(f_arr, pw, sr=sr, init_phase=0.0)
        str2 = osc_pulse_array(f_arr * 2.0015, pw, sr=sr, init_phase=0.25)
        fm = np.sin(2.0 * math.pi * hz * t + 2.4 * np.exp(-t / 0.045) * np.sin(2.0 * math.pi * hz * 3.0 * t))
        raw = 0.45 * str1 + 0.30 * str2 + 0.35 * fm
        fc = np.clip((1100.0 + 7800.0 * np.exp(-t / 0.075)) * bright, 350.0, 14500.0)
        flt = zdf_svf(raw, fc, q=1.1, mode=0, sr=sr)
        env = np.exp(-t / 0.24) * (1.0 - np.exp(-t / 0.0014))
        p = max(-0.85, min(0.85, ((midi_n - 66.0) / 18.0) * pan_spread))
        gl, gr = pan_gains(p)
        sig = flt * env * vel * 0.56
        out[i0:i0 + n_samp, 0] += sig * gl
        out[i0:i0 + n_samp, 1] += sig * gr

    sos_hp = signal.butter(2, 260.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_hp, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_hp, out[:, 1])
    return out


def synth_cathedral_choir(chords, step_dur, total_samples, cutoff_base=1850.0,
                          attack=0.14, release=0.32, sr=SR):
    """Instrumental Dark-Gothic Analog String-Machine & Pipe-Organ Ensemble (zero vocals)."""
    out = np.zeros((total_samples, 2), dtype=np.float64)
    for c_idx, (st, midi_notes, vel, gate_st) in enumerate(chords):
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = gate_st * step_dur
        n_samp = min(total_samples - i0, max(128, int(round((dur_s + release + 0.06) * sr))))
        t = np.arange(n_samp, dtype=np.float64) / sr
        acc = np.zeros((n_samp, 2), dtype=np.float64)
        inv_n = 1.0 / max(1, len(midi_notes))
        for ni, mn in enumerate(midi_notes):
            hz = float(midi_to_hz(mn))
            f_arr = np.full(n_samp, hz, dtype=np.float64)
            saw_st = osc_supersaw_stereo(f_arr, detune_cents=16.0, mix=0.72, stereo_spread=0.92, sr=sr, seed=c_idx * 17 + ni)
            # Drawbar pipe-organ harmonics (16', 8', 4', 2-2/3')
            org = (0.38 * np.sin(2.0 * math.pi * hz * t)
                   + 0.28 * np.sin(2.0 * math.pi * hz * 2.0 * t)
                   + 0.16 * np.sin(2.0 * math.pi * hz * 3.0 * t)
                   + 0.10 * np.sin(2.0 * math.pi * hz * 4.0 * t))
            acc[:, 0] += (saw_st[:, 0] * 0.62 + org * 0.42) * inv_n
            acc[:, 1] += (saw_st[:, 1] * 0.62 + org * 0.42) * inv_n

        # Dual-peak cathedral resonant arch coloration
        f_a = np.full(n_samp, 620.0 + 180.0 * np.sin(2.0 * math.pi * 0.35 * t), dtype=np.float64)
        f_b = np.full(n_samp, cutoff_base + 550.0 * np.sin(2.0 * math.pi * 0.22 * t + 1.2), dtype=np.float64)
        body = zdf_svf_stereo(acc, f_b, q=0.95, mode=0, sr=sr)
        arch = zdf_svf_stereo(acc, f_a, q=2.6, mode=1, sr=sr)
        env = adsr_env(n_samp, attack, 0.20, 0.84, release, gate_samples=int(round(dur_s * sr)), sr=sr)
        out[i0:i0 + n_samp] += (body * 0.72 + arch * 0.36) * env[:, None] * vel

    sos_hp = signal.butter(2, 185.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_hp, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_hp, out[:, 1])
    return out


# ==============================================================================
# STUDIO DRUM & BREAKBEAT SYNTHESIS ENGINE
# ==============================================================================

def make_kick_909(root_hz=48.0, punch=1.0, decay_s=0.26, drive=1.55, sr=SR):
    """Club-ready tuned TR-909 / Hard Techno Punch Kick."""
    n = int(sr * (decay_s + 0.08))
    t = np.arange(n, dtype=np.float64) / sr
    # Dual-exponential pitch drop: razor punch (290Hz) -> chest thump (95Hz) -> tuned root
    freq = root_hz + 82.0 * np.exp(-t / 0.022) + (195.0 * punch) * np.exp(-t / 0.0038)
    phase = 2.0 * math.pi * np.cumsum(freq) / sr
    body = np.sin(phase)

    # Crisp beater transient click (translates cleanly on laptops AND subwoofers!)
    rng = np.random.default_rng(909)
    click_noise = rng.standard_normal(n) * np.exp(-t / 0.0022)
    sos_bp = signal.butter(2, [1600.0, 5800.0], btype="band", fs=sr, output="sos")
    click = signal.sosfilt(sos_bp, click_noise) * 0.55 * punch
    click_tone = np.sin(2.0 * math.pi * 2400.0 * t) * np.exp(-t / 0.0018) * 0.28 * punch

    env = np.exp(-t / decay_s) * (1.0 - np.exp(-t / 0.0005))
    # Fade tail smoothly to zero
    fade = np.linspace(1.0, 0.0, min(n, int(0.025 * sr)))
    env[-len(fade):] *= fade

    sig = (body * env + click + click_tone)
    sig = np.tanh(sig * drive + 0.08 * sig * sig) / math.tanh(drive)
    sos_hp = signal.butter(2, 28.0, btype="high", fs=sr, output="sos")
    return signal.sosfilt(sos_hp, sig)


def make_snare_industrial(pitch_hz=195.0, decay_s=0.22, crisp=1.0, seed=101, sr=SR):
    """Punchy Payday 2 / Tekken 6 / Breakbeat layered industrial snare."""
    n = int(sr * (decay_s + 0.10))
    t = np.arange(n, dtype=np.float64) / sr
    rng = np.random.default_rng(seed)

    # Dual-shell pitched drum body
    f1 = pitch_hz + 145.0 * np.exp(-t / 0.008)
    f2 = pitch_hz * 1.54 + 90.0 * np.exp(-t / 0.006)
    body = (0.68 * np.sin(2.0 * math.pi * np.cumsum(f1) / sr) * np.exp(-t / 0.055)
            + 0.32 * np.sin(2.0 * math.pi * np.cumsum(f2) / sr) * np.exp(-t / 0.032))

    # Crisp snare wires (dual-band shaped noise)
    raw_n = rng.standard_normal(n)
    sos_wire = signal.butter(2, [1300.0, 9800.0], btype="band", fs=sr, output="sos")
    wire = signal.sosfilt(sos_wire, raw_n) * np.exp(-t / (decay_s * 0.72)) * 0.92 * crisp
    sos_snap = signal.butter(2, [3400.0, 7200.0], btype="band", fs=sr, output="sos")
    snap = signal.sosfilt(sos_snap, raw_n) * np.exp(-t / 0.018) * 0.65 * crisp

    # Subtle metallic industrial ring
    ring = np.sin(2.0 * math.pi * 785.0 * t) * np.exp(-t / 0.042) * 0.14
    sig = np.tanh((body * 1.05 + wire + snap + ring) * 1.45)
    fade = np.linspace(1.0, 0.0, min(n, int(0.02 * sr)))
    sig[-len(fade):] *= fade
    return sig


def make_clap_909(decay_s=0.21, seed=202, sr=SR):
    """Authentic 4-tap micro-staggered TR-909 / Daft Punk stereo handclap."""
    n = int(sr * (decay_s + 0.08))
    t = np.arange(n, dtype=np.float64) / sr
    out = np.zeros((n, 2), dtype=np.float64)
    sos = signal.butter(2, [850.0, 3800.0], btype="band", fs=sr, output="sos")
    sos_air = signal.butter(2, 4200.0, btype="high", fs=sr, output="sos")

    for ch in range(2):
        rng = np.random.default_rng(seed + ch * 19)
        raw = rng.standard_normal(n)
        bp = signal.sosfilt(sos, raw)
        air = signal.sosfilt(sos_air, raw)
        env = np.zeros(n, dtype=np.float64)
        # 3 tight pre-flam micro-bursts (0ms, 10.5ms, 21ms) + main reverb tail at 30ms
        for delay_ms, amp, tau in ((0.0, 0.85, 0.006), (10.5 + ch * 0.7, 0.78, 0.006),
                                   (21.0 - ch * 0.5, 0.82, 0.007), (30.0, 1.0, decay_s * 0.58)):
            idx = int(delay_ms * 0.001 * sr)
            if idx < n:
                lt = np.arange(n - idx, dtype=np.float64) / sr
                env[idx:] += amp * np.exp(-lt / tau)
        sig = (bp * 1.15 + air * 0.35) * env
        out[:, ch] = np.tanh(sig * 1.35) * 0.72
    fade = np.linspace(1.0, 0.0, min(n, int(0.02 * sr)))
    out[-len(fade):] *= fade[:, None]
    return out


def make_hat_metallic(open_hat=False, decay_s=None, pitch_scale=1.0, seed=303, sr=SR):
    """Authentic TR-808/909 6-Oscillator Metallic Cluster Hi-Hat (NOT raw white noise!)."""
    if decay_s is None:
        decay_s = 0.32 if open_hat else 0.048
    n = int(sr * (decay_s + 0.04))
    t = np.arange(n, dtype=np.float64) / sr
    rng = np.random.default_rng(seed)

    # Classic Roland 6-inharmonic square-wave metallic cluster ratios
    base_freqs = np.array([205.3, 304.4, 369.6, 522.7, 540.0, 800.0]) * pitch_scale
    metal = np.zeros(n, dtype=np.float64)
    for f in base_freqs:
        metal += np.sign(np.sin(2.0 * math.pi * f * t + rng.uniform(0, 6.28)))
    metal /= 6.0
    # Blend with finely sizzled high-frequency shimmer
    sizzle = metal * 0.62 + rng.standard_normal(n) * 0.38
    sos_bp = signal.butter(3, [6200.0, 15200.0], btype="band", fs=sr, output="sos")
    sig = signal.sosfilt(sos_bp, sizzle)
    env = np.exp(-t / decay_s) * (1.0 - np.exp(-t / 0.0006))
    sig *= env
    fade = np.linspace(1.0, 0.0, min(n, int(0.01 * sr)))
    sig[-len(fade):] *= fade
    return sig * (0.72 if open_hat else 0.85)


def make_break_ghost(pitch_hz=265.0, decay_s=0.075, seed=404, sr=SR):
    """Tight dry funk-breakbeat ghost snare / rim tick for Amen/Think-style percussion."""
    n = int(sr * (decay_s + 0.03))
    t = np.arange(n, dtype=np.float64) / sr
    rng = np.random.default_rng(seed)
    body = np.sin(2.0 * math.pi * (pitch_hz + 95.0 * np.exp(-t / 0.005)) * t) * np.exp(-t / 0.024)
    sos = signal.butter(2, [1900.0, 8200.0], btype="band", fs=sr, output="sos")
    wire = signal.sosfilt(sos, rng.standard_normal(n)) * np.exp(-t / (decay_s * 0.6))
    sig = np.tanh((body * 0.72 + wire * 0.82) * 1.4)
    fade = np.linspace(1.0, 0.0, min(n, int(0.008 * sr)))
    sig[-len(fade):] *= fade
    return sig


def make_metallic_perc(base_hz=440.0, decay_s=0.18, seed=505, sr=SR):
    """Industrial anvil / cathedral sword-steel percussion accent (Quake 3 / Gothic signature!)."""
    n = int(sr * (decay_s + 0.06))
    t = np.arange(n, dtype=np.float64) / sr
    rng = np.random.default_rng(seed)
    # Inharmonic struck metal bar modes
    ratios = (1.0, 1.414, 2.31, 3.17, 4.52, 6.18)
    amps = (0.38, 0.30, 0.26, 0.20, 0.14, 0.09)
    sig = np.zeros(n, dtype=np.float64)
    for idx, (r, a) in enumerate(zip(ratios, amps)):
        sig += a * np.sin(2.0 * math.pi * (base_hz * r) * t) * np.exp(-t / (decay_s / (1.0 + 0.55 * idx)))
    click = rng.standard_normal(n) * np.exp(-t / 0.003) * 0.35
    sig = np.tanh((sig + click) * 1.45) * 0.78
    sos_hp = signal.butter(2, 320.0, btype="high", fs=sr, output="sos")
    return signal.sosfilt(sos_hp, sig)


def make_crash_cymbal(decay_s=1.45, seed=606, sr=SR):
    """Wide stereo metallic crash cymbal for dramatic section drops."""
    n = int(sr * (decay_s + 0.15))
    t = np.arange(n, dtype=np.float64) / sr
    out = np.zeros((n, 2), dtype=np.float64)
    sos_hp = signal.butter(3, 3800.0, btype="high", fs=sr, output="sos")
    sos_sh = signal.butter(2, [7200.0, 14500.0], btype="band", fs=sr, output="sos")
    for ch in range(2):
        rng = np.random.default_rng(seed + ch * 31)
        freqs = np.array([311.0, 443.0, 587.0, 769.0, 991.0, 1327.0, 1789.0]) * (1.0 + 0.008 * ch)
        metal = np.zeros(n, dtype=np.float64)
        for f in freqs:
            metal += np.sign(np.sin(2.0 * math.pi * f * t + rng.uniform(0, 6.28)))
        raw = (metal / len(freqs)) * 0.45 + rng.standard_normal(n) * 0.55
        s1 = signal.sosfilt(sos_hp, raw) * np.exp(-t / (decay_s * 0.62))
        s2 = signal.sosfilt(sos_sh, raw) * np.exp(-t / (decay_s * 0.95))
        env = 1.0 - np.exp(-t / 0.003)
        out[:, ch] = (s1 * 0.55 + s2 * 0.65) * env * 0.52
    fade = np.linspace(1.0, 0.0, min(n, int(0.06 * sr)))
    out[-len(fade):] *= fade[:, None]
    return out


def make_riser_sweep(dur_sec, start_hz=240.0, end_hz=9200.0, seed=707, sr=SR):
    """Stereo jet-noise + pitch-climbing synth tension riser for breakdown drops."""
    n = int(sr * dur_sec)
    t = np.arange(n, dtype=np.float64) / sr
    u = t / max(1e-6, dur_sec)
    out = np.zeros((n, 2), dtype=np.float64)
    fc = start_hz * ((end_hz / start_hz) ** (u ** 1.35))
    # Synth pitch climb
    f_syn = 110.0 * (2.0 ** (3.0 * (u ** 1.6)))
    syn_st = osc_supersaw_stereo(f_syn, detune_cents=26.0, mix=0.8, stereo_spread=0.95, sr=sr, seed=seed)
    env = (u ** 1.8) * np.minimum(1.0, (1.0 - u) / 0.015)

    for ch in range(2):
        rng = np.random.default_rng(seed + ch * 17)
        noise = rng.standard_normal(n)
        bp = zdf_svf(noise, fc, q=2.8, mode=1, sr=sr)
        out[:, ch] = (bp * 0.72 + syn_st[:, ch] * 0.42) * env
    return out


def make_sub_drop(start_hz=115.0, end_hz=32.0, dur_sec=0.85, sr=SR):
    """Massive cinematic bass drop for section downbeats."""
    n = int(sr * dur_sec)
    t = np.arange(n, dtype=np.float64) / sr
    freq = end_hz + (start_hz - end_hz) * np.exp(-t / 0.16)
    ph = 2.0 * math.pi * np.cumsum(freq) / sr
    sig = np.sin(ph) * np.exp(-t / 0.42) * (1.0 - np.exp(-t / 0.002))
    fade = np.linspace(1.0, 0.0, min(n, int(0.05 * sr)))
    sig[-len(fade):] *= fade
    return np.tanh(sig * 1.3) * 0.88




def make_kick_hard_techno(root_hz=46.0, punch=1.25, decay_s=0.25, grit=2.4, sr=SR):
    """Massive Berlin / Payday 2 Hard-Techno Rumble Kick with separate distorted top-punch & clean sub."""
    n = int(sr * (decay_s + 0.09))
    t = np.arange(n, dtype=np.float64) / sr
    freq = root_hz + 95.0 * np.exp(-t / 0.020) + (240.0 * punch) * np.exp(-t / 0.0032)
    ph = 2.0 * math.pi * np.cumsum(freq) / sr
    sub = np.sin(ph) * np.exp(-t / decay_s) * (1.0 - np.exp(-t / 0.0005))

    # Overdriven mid-punch crunch layer
    sos_hp = signal.butter(2, 130.0, btype="high", fs=sr, output="sos")
    top = np.tanh(signal.sosfilt(sos_hp, sub) * grit * 2.2) * 0.55
    rng = np.random.default_rng(9099)
    click = signal.sosfilt(signal.butter(2, [1900.0, 6800.0], btype="band", fs=sr, output="sos"),
                           rng.standard_normal(n) * np.exp(-t / 0.0020)) * 0.65 * punch
    sig = np.tanh((sub * 0.92 + top + click) * 1.45)
    fade = np.linspace(1.0, 0.0, min(n, int(0.024 * sr)))
    sig[-len(fade):] *= fade
    return signal.sosfilt(signal.butter(2, 28.0, btype="high", fs=sr, output="sos"), sig)


def make_kick_psy(root_hz=51.91, decay_s=0.135, sr=SR):
    """Razor-fast, surgical 150 BPM Psy-Trance Laser-Click Kick (leaves ultra-clean room for 16th rolling bass)."""
    n = int(sr * (decay_s + 0.04))
    t = np.arange(n, dtype=np.float64) / sr
    # Classic continuous exponential laser pitch sweep from 650 Hz -> fundamental in 14 ms
    freq = root_hz + 580.0 * np.exp(-t / 0.0048) + 95.0 * np.exp(-t / 0.018)
    ph = 2.0 * math.pi * np.cumsum(freq) / sr
    env = np.exp(-t / decay_s) * (1.0 - np.exp(-t / 0.0004))
    fade = np.linspace(1.0, 0.0, min(n, int(0.018 * sr)))
    env[-len(fade):] *= fade
    sig = np.tanh(np.sin(ph) * env * 1.38) / math.tanh(1.38)
    return signal.sosfilt(signal.butter(2, 32.0, btype="high", fs=sr, output="sos"), sig)


def make_snare_breakbeat(pitch_hz=238.0, decay_s=0.155, seed=808, sr=SR):
    """Tight, snappy Amen / Neurofunk Chopped Breakbeat Snare with crisp wooden ring."""
    n = int(sr * (decay_s + 0.06))
    t = np.arange(n, dtype=np.float64) / sr
    rng = np.random.default_rng(seed)
    f1 = pitch_hz + 175.0 * np.exp(-t / 0.0055)
    body = (0.65 * np.sin(2.0 * math.pi * np.cumsum(f1) / sr) * np.exp(-t / 0.036)
            + 0.35 * np.sin(2.0 * math.pi * (pitch_hz * 1.62) * t) * np.exp(-t / 0.022))
    raw = rng.standard_normal(n)
    wire = signal.sosfilt(signal.butter(2, [1750.0, 10800.0], btype="band", fs=sr, output="sos"), raw) * np.exp(-t / (decay_s * 0.58))
    crack = signal.sosfilt(signal.butter(2, [3800.0, 8200.0], btype="band", fs=sr, output="sos"), raw) * np.exp(-t / 0.011) * 0.9
    sig = np.tanh((body * 1.18 + wire * 0.95 + crack) * 1.62)
    fade = np.linspace(1.0, 0.0, min(n, int(0.014 * sr)))
    sig[-len(fade):] *= fade
    return sig


def make_anvil_clang(base_hz=520.0, decay_s=0.34, seed=911, sr=SR):
    """Heavy Forged Steel Anvil / Quake 3 Industrial Piston Clang (stereo)."""
    n = int(sr * (decay_s + 0.08))
    t = np.arange(n, dtype=np.float64) / sr
    out = np.zeros((n, 2), dtype=np.float64)
    ratios = (1.0, 1.586, 2.341, 3.19, 4.41, 5.87, 7.62)
    amps = (0.42, 0.36, 0.30, 0.24, 0.18, 0.12, 0.08)
    for ch in range(2):
        rng = np.random.default_rng(seed + ch * 41)
        det = 1.0 + (0.0055 if ch == 1 else -0.0045)
        sig = np.zeros(n, dtype=np.float64)
        for i, (r, a) in enumerate(zip(ratios, amps)):
            sig += a * np.sin(2.0 * math.pi * (base_hz * r * det) * t + rng.uniform(0, 6.28)) * np.exp(-t / (decay_s / (1.0 + 0.45 * i)))
        hit = rng.standard_normal(n) * np.exp(-t / 0.0035) * 0.55
        out[:, ch] = np.tanh((sig + hit) * 1.65) * 0.78
    sos_hp = signal.butter(2, 240.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_hp, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_hp, out[:, 1])
    return out


def make_laser_zap(start_hz=1950.0, end_hz=110.0, decay_s=0.14, sr=SR):
    """Classic Acid-Techno / Rave FM Laser Percussion Zap."""
    n = int(sr * (decay_s + 0.03))
    t = np.arange(n, dtype=np.float64) / sr
    freq = end_hz + (start_hz - end_hz) * np.exp(-t / (decay_s * 0.24))
    ph = 2.0 * math.pi * np.cumsum(freq) / sr
    sig = np.sin(ph + 1.4 * np.sin(ph * 1.5) * np.exp(-t / 0.03)) * np.exp(-t / (decay_s * 0.65))
    return np.tanh(sig * 1.5) * 0.78


def synth_modal_bank(n, freqs, amps, decays, rng, stereo_detune=1.0042, sr=SR):
    """Physically-modeled Stereo Modal Resonator Bank for AAA blades, ice, bells, and steel impacts."""
    t = np.arange(n, dtype=np.float64) / sr
    L = np.zeros(n, dtype=np.float64)
    R = np.zeros(n, dtype=np.float64)
    for f, a, d in zip(freqs, amps, decays):
        ph_l = float(rng.uniform(0.0, math.tau))
        ph_r = ph_l + float(rng.uniform(0.15, 0.95))
        env = np.exp(-t / max(0.002, d)) * (1.0 - np.exp(-t / 0.0007))
        L += a * np.sin(math.tau * f * t + ph_l) * env
        R += a * np.sin(math.tau * (f * stereo_detune) * t + ph_r) * env
    return np.column_stack((L, R))


# ==============================================================================
# SPATIAL FX RACK (FDN REVERB, PING-PONG DELAY, CHORUS, PHASER, SIDECHAIN)
# ==============================================================================

@njit(cache=True)
def _fdn8_reverb_kernel(in_l, in_r, rt60=2.2, damp=0.38, predelay_samps=882, sr=SR):
    """8-Line Hadamard Feedback Delay Network (FDN) Modulated Stereo Reverb.

    Mutually prime delay lengths + orthogonal Householder/Hadamard feedback matrix +
    1-pole low-pass damping inside every delay line = lush Lexicon/Valhalla studio tail!
    """
    n = len(in_l)
    out_l = np.zeros(n, dtype=np.float64)
    out_r = np.zeros(n, dtype=np.float64)

    # Mutually prime delay lengths (~29ms .. 68ms @ 44.1 kHz)
    lens = np.array([1297, 1543, 1789, 2053, 2297, 2549, 2791, 3041], dtype=np.int64)
    max_len = 3100
    buf = np.zeros((8, max_len), dtype=np.float64)
    pos = np.zeros(8, dtype=np.int64)
    lp = np.zeros(8, dtype=np.float64)

    # Pre-delay circular buffer
    pd_len = max(16, predelay_samps)
    pd_l = np.zeros(pd_len, dtype=np.float64)
    pd_r = np.zeros(pd_len, dtype=np.float64)
    pd_pos = 0

    # Compute exact per-line decay gain for target RT60
    gains = np.empty(8, dtype=np.float64)
    for k in range(8):
        gains[k] = 10.0 ** (-3.0 * (lens[k] / float(sr)) / max(0.15, rt60))

    d_coef = max(0.02, min(0.88, damp))
    inv_d = 1.0 - d_coef
    y = np.empty(8, dtype=np.float64)
    fb = np.empty(8, dtype=np.float64)
    inv_sqrt8 = 1.0 / math.sqrt(8.0)

    # Subtle modulation LFOs to prevent metallic comb ringing
    lfo_inc = np.array([0.41, 0.53, 0.67, 0.79, 0.89, 1.03, 1.17, 1.31], dtype=np.float64) * (2.0 * math.pi / sr)
    lfo_ph = np.array([0.0, 0.8, 1.6, 2.4, 3.2, 4.0, 4.8, 5.6], dtype=np.float64)

    for i in range(n):
        # Pre-delay fetch/store
        xl = pd_l[pd_pos]
        xr = pd_r[pd_pos]
        pd_l[pd_pos] = in_l[i]
        pd_r[pd_pos] = in_r[i]
        pd_pos += 1
        if pd_pos >= pd_len:
            pd_pos = 0

        # Read modulated tapped outputs from each delay line
        for k in range(8):
            L = lens[k]
            mod = 3.2 * math.sin(lfo_ph[k])
            lfo_ph[k] += lfo_inc[k]
            r_idx = float(pos[k]) - 4.0 + mod
            while r_idx < 0.0:
                r_idx += L
            while r_idx >= L:
                r_idx -= L
            i0 = int(r_idx)
            frac = r_idx - i0
            i1 = i0 + 1
            if i1 >= L:
                i1 = 0
            val = buf[k, i0] * (1.0 - frac) + buf[k, i1] * frac
            # Damping low-pass filter
            lp[k] = val * inv_d + lp[k] * d_coef
            y[k] = lp[k] * gains[k]

        # Fast 8x8 Walsh-Hadamard orthogonal mixing matrix (O(N) butterfly!)
        a0 = y[0] + y[1]; a1 = y[0] - y[1]
        a2 = y[2] + y[3]; a3 = y[2] - y[3]
        a4 = y[4] + y[5]; a5 = y[4] - y[5]
        a6 = y[6] + y[7]; a7 = y[6] - y[7]

        b0 = a0 + a2; b1 = a1 + a3; b2 = a0 - a2; b3 = a1 - a3
        b4 = a4 + a6; b5 = a5 + a7; b6 = a4 - a6; b7 = a5 - a7

        fb[0] = (b0 + b4) * inv_sqrt8
        fb[1] = (b1 + b5) * inv_sqrt8
        fb[2] = (b2 + b6) * inv_sqrt8
        fb[3] = (b3 + b7) * inv_sqrt8
        fb[4] = (b0 - b4) * inv_sqrt8
        fb[5] = (b1 - b5) * inv_sqrt8
        fb[6] = (b2 - b6) * inv_sqrt8
        fb[7] = (b3 - b7) * inv_sqrt8

        # Stereo decorrelated injection + output tap matrix
        inj = (xl, xr, xl * 0.7 + xr * 0.3, xr * 0.7 + xl * 0.3,
               xl - xr * 0.3, xr - xl * 0.3, xl * 0.5 + xr * 0.5, xr * 0.5 - xl * 0.5)
        for k in range(8):
            buf[k, pos[k]] = fb[k] + inj[k] * 0.36
            pos[k] += 1
            if pos[k] >= lens[k]:
                pos[k] = 0

        out_l[i] = (y[0] + y[2] - y[4] + y[6]) * 0.42
        out_r[i] = (y[1] - y[3] + y[5] + y[7]) * 0.42

    return out_l, out_r


def fx_reverb_stereo(st, rt60=2.2, damp=0.40, predelay_ms=22.0, hp_hz=260.0, sr=SR):
    """Return 100% wet lush stereo FDN reverb send (high-passed to keep low-end razor clean!)."""
    pd_samps = max(16, int(predelay_ms * 0.001 * sr))
    wl, wr = _fdn8_reverb_kernel(st[:, 0], st[:, 1], rt60=rt60, damp=damp, predelay_samps=pd_samps, sr=sr)
    wet = np.column_stack((wl, wr))
    if hp_hz > 20.0:
        sos = signal.butter(2, hp_hz, btype="high", fs=sr, output="sos")
        wet[:, 0] = signal.sosfilt(sos, wet[:, 0])
        wet[:, 1] = signal.sosfilt(sos, wet[:, 1])
    return wet


@njit(cache=True)
def _pingpong_kernel(in_l, in_r, delay_l, delay_r, fb=0.42, damp=0.32):
    n = len(in_l)
    out_l = np.zeros(n, dtype=np.float64)
    out_r = np.zeros(n, dtype=np.float64)
    bl = np.zeros(delay_l, dtype=np.float64)
    br = np.zeros(delay_r, dtype=np.float64)
    pl = 0
    pr = 0
    lpl = 0.0
    lpr = 0.0
    inv_d = 1.0 - damp
    for i in range(n):
        rl = bl[pl]
        rr = br[pr]
        lpl = rl * inv_d + lpl * damp
        lpr = rr * inv_d + lpr * damp
        out_l[i] = lpl
        out_r[i] = lpr
        mono_in = 0.5 * (in_l[i] + in_r[i])
        bl[pl] = mono_in + lpr * fb
        br[pr] = lpl * fb
        pl += 1
        if pl >= delay_l:
            pl = 0
        pr += 1
        if pr >= delay_r:
            pr = 0
    return out_l, out_r


def fx_pingpong_delay(st, bpm, div_beats=0.75, feedback=0.42, damp=0.35, hp_hz=340.0, sr=SR):
    """Tempo-synced analog BBD Ping-Pong Stereo Delay (default 0.75 = dotted 8th!)."""
    dl = max(64, int(round((60.0 / bpm) * div_beats * sr)))
    dr = max(64, int(round(dl * 1.0)))
    wl, wr = _pingpong_kernel(st[:, 0], st[:, 1], dl, dr, fb=feedback, damp=damp)
    wet = np.column_stack((wl, wr))
    if hp_hz > 20.0:
        sos = signal.butter(2, hp_hz, btype="high", fs=sr, output="sos")
        wet[:, 0] = signal.sosfilt(sos, wet[:, 0])
        wet[:, 1] = signal.sosfilt(sos, wet[:, 1])
    return wet


@njit(cache=True)
def _chorus_kernel(in_l, in_r, rate_hz=0.55, depth_ms=3.2, base_ms=9.5, sr=SR):
    """Roland Juno-60 style Dual-Voice BBD Stereo Ensemble Chorus."""
    n = len(in_l)
    out_l = np.empty(n, dtype=np.float64)
    out_r = np.empty(n, dtype=np.float64)
    max_d = int((base_ms + depth_ms + 5.0) * 0.001 * sr) + 8
    bl = np.zeros(max_d, dtype=np.float64)
    br = np.zeros(max_d, dtype=np.float64)
    pos = 0
    base_s = base_ms * 0.001 * sr
    depth_s = depth_ms * 0.001 * sr
    w = 2.0 * math.pi * rate_hz / sr

    for i in range(n):
        bl[pos] = in_l[i]
        br[pos] = in_r[i]
        # Quadrature LFOs for lush wide stereo chorus
        dl = base_s + depth_s * math.sin(w * i)
        dr = base_s + depth_s * math.cos(w * i)

        for is_r in range(2):
            d = dr if is_r else dl
            r_idx = float(pos) - d
            while r_idx < 0.0:
                r_idx += max_d
            i0 = int(r_idx)
            frac = r_idx - i0
            i1 = i0 + 1
            if i1 >= max_d:
                i1 = 0
            if is_r == 0:
                out_l[i] = bl[i0] * (1.0 - frac) + bl[i1] * frac
            else:
                out_r[i] = br[i0] * (1.0 - frac) + br[i1] * frac
        pos += 1
        if pos >= max_d:
            pos = 0
    return out_l, out_r


def fx_chorus(st, mix=0.45, rate_hz=0.55, depth_ms=3.2, sr=SR):
    wl, wr = _chorus_kernel(st[:, 0], st[:, 1], rate_hz=rate_hz, depth_ms=depth_ms, sr=sr)
    out = np.empty_like(st)
    out[:, 0] = st[:, 0] * (1.0 - mix * 0.5) + wl * mix
    out[:, 1] = st[:, 1] * (1.0 - mix * 0.5) + wr * mix
    return out


def make_sidechain_envelope(kick_sample_indices, total_samples, release_sec=0.14, depth=0.72, sr=SR):
    """Generate smooth kick-triggered rhythmic sidechain pumping gain curve."""
    env = np.ones(total_samples, dtype=np.float64)
    att_n = max(1, int(0.003 * sr))
    rel_n = max(16, int(release_sec * sr))
    att_curve = np.linspace(1.0, 1.0 - depth, att_n)
    # Musical exponential recovery curve (concave club pump!)
    t_r = np.linspace(0.0, 1.0, rel_n)
    rel_curve = (1.0 - depth) + depth * (1.0 - np.exp(-4.2 * t_r)) / (1.0 - math.exp(-4.2))
    duck_shape = np.concatenate((att_curve, rel_curve))
    d_len = len(duck_shape)

    for idx in kick_sample_indices:
        if 0 <= idx < total_samples:
            end = min(total_samples, idx + d_len)
            env[idx:end] = np.minimum(env[idx:end], duck_shape[:end - idx])
    return env


def apply_sidechain(st, duck_env, amount=1.0):
    g = 1.0 - amount * (1.0 - duck_env)
    return st * g[:, None]




def fx_trance_gate(st, step_dur, pattern, smooth_ms=4.5, depth=0.92, sr=SR):
    """Sample-accurate rhythmic 16th-note Trance Gate / Stutter Chopper."""
    n = len(st)
    step_samps = step_dur * sr
    idx = np.arange(n, dtype=np.float64)
    step_num = (idx / step_samps).astype(np.int64)
    pat = np.asarray(pattern, dtype=np.float64)
    gate = pat[step_num % len(pat)]
    # Smooth micro-ramp eliminates clicks at gate boundaries
    sm_n = max(4, int(smooth_ms * 0.001 * sr))
    kernel = np.ones(sm_n, dtype=np.float64) / sm_n
    gate_s = np.convolve(gate, kernel, mode="same")
    gain = (1.0 - depth) + depth * gate_s
    return st * gain[:, None]


def fx_industrial_crush(st, drive=2.2, fold=0.25, mix=0.45, sr=SR):
    """Warm analog wavefolder & harmonic exciter for industrial techno / Quake 3 texture."""
    w = np.tanh(st * drive + fold * np.sin(st * drive * 2.6))
    sos = signal.butter(2, 13500.0, btype="low", fs=sr, output="sos")
    w[:, 0] = signal.sosfilt(sos, w[:, 0])
    w[:, 1] = signal.sosfilt(sos, w[:, 1])
    return st * (1.0 - mix * 0.5) + w * mix


# ==============================================================================
# DYNAMICS, BUS COMPRESSION & ALBUM MASTERING CHAIN
# ==============================================================================

@njit(cache=True)
def _bus_compressor_kernel(l_in, r_in, thresh_lin, ratio, att_c, rel_c, makeup_lin):
    """Linked stereo SSL-style VCA Glue Bus Compressor."""
    n = len(l_in)
    out_l = np.empty(n, dtype=np.float64)
    out_r = np.empty(n, dtype=np.float64)
    env = 0.0
    inv_ratio = 1.0 / ratio
    for i in range(n):
        det = max(abs(l_in[i]), abs(r_in[i]))
        if det > env:
            env = att_c * env + (1.0 - att_c) * det
        else:
            env = rel_c * env + (1.0 - rel_c) * det
        if env > thresh_lin:
            gain = (thresh_lin * ((env / thresh_lin) ** inv_ratio)) / env
        else:
            gain = 1.0
        g = gain * makeup_lin
        out_l[i] = l_in[i] * g
        out_r[i] = r_in[i] * g
    return out_l, out_r


def fx_bus_compress(st, thresh_db=-12.0, ratio=2.4, attack_ms=22.0, release_ms=110.0, makeup_db=1.8, sr=SR):
    att_c = math.exp(-1.0 / max(1.0, attack_ms * 0.001 * sr))
    rel_c = math.exp(-1.0 / max(1.0, release_ms * 0.001 * sr))
    ol, or_ = _bus_compressor_kernel(
        st[:, 0], st[:, 1], db_to_lin(thresh_db), float(ratio), att_c, rel_c, db_to_lin(makeup_db)
    )
    return np.column_stack((ol, or_))


def biquad_peaking(st, freq_hz, gain_db, q=1.0, sr=SR):
    """Cookbook audio peaking EQ filter (stereo)."""
    if abs(gain_db) < 1e-3:
        return st
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * freq_hz / sr
    alpha = math.sin(w0) / (2.0 * q)
    cosw = math.cos(w0)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * cosw
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * cosw
    a2 = 1.0 - alpha / A
    sos = np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)
    out = np.empty_like(st)
    out[:, 0] = signal.sosfilt(sos, st[:, 0])
    out[:, 1] = signal.sosfilt(sos, st[:, 1])
    return out


def biquad_highshelf(st, freq_hz, gain_db, q=0.707, sr=SR):
    if abs(gain_db) < 1e-3:
        return st
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * freq_hz / sr
    cosw = math.cos(w0)
    sinw = math.sin(w0)
    alpha = sinw / (2.0 * q)
    sqA = 2.0 * math.sqrt(A) * alpha
    b0 = A * ((A + 1.0) + (A - 1.0) * cosw + sqA)
    b1 = -2.0 * A * ((A - 1.0) + (A + 1.0) * cosw)
    b2 = A * ((A + 1.0) + (A - 1.0) * cosw - sqA)
    a0 = (A + 1.0) - (A - 1.0) * cosw + sqA
    a1 = 2.0 * ((A - 1.0) - (A + 1.0) * cosw)
    a2 = (A + 1.0) - (A - 1.0) * cosw - sqA
    sos = np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)
    out = np.empty_like(st)
    out[:, 0] = signal.sosfilt(sos, st[:, 0])
    out[:, 1] = signal.sosfilt(sos, st[:, 1])
    return out


def biquad_lowshelf(st, freq_hz, gain_db, q=0.707, sr=SR):
    if abs(gain_db) < 1e-3:
        return st
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * freq_hz / sr
    cosw = math.cos(w0)
    sinw = math.sin(w0)
    alpha = sinw / (2.0 * q)
    sqA = 2.0 * math.sqrt(A) * alpha
    b0 = A * ((A + 1.0) - (A - 1.0) * cosw + sqA)
    b1 = 2.0 * A * ((A - 1.0) - (A + 1.0) * cosw)
    b2 = A * ((A + 1.0) - (A - 1.0) * cosw - sqA)
    a0 = (A + 1.0) + (A - 1.0) * cosw + sqA
    a1 = -2.0 * ((A - 1.0) + (A + 1.0) * cosw)
    a2 = (A + 1.0) + (A - 1.0) * cosw - sqA
    sos = np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)
    out = np.empty_like(st)
    out[:, 0] = signal.sosfilt(sos, st[:, 0])
    out[:, 1] = signal.sosfilt(sos, st[:, 1])
    return out


@njit(cache=True)
def _lookahead_limiter_kernel(l_in, r_in, ceiling, lookahead_n, rel_c):
    """Transparent lookahead brickwall mastering limiter."""
    n = len(l_in)
    out_l = np.empty(n, dtype=np.float64)
    out_r = np.empty(n, dtype=np.float64)

    # First compute required instantaneous gain curve
    req_g = np.ones(n, dtype=np.float64)
    for i in range(n):
        pk = max(abs(l_in[i]), abs(r_in[i]))
        if pk > ceiling:
            req_g[i] = ceiling / pk

    # Sliding window minimum over [i .. i + lookahead_n] using fast monotonic deque
    dq_idx = np.empty(n, dtype=np.int64)
    head = 0
    tail = 0
    min_g = np.ones(n, dtype=np.float64)
    for i in range(n - 1, -1, -1):
        val = req_g[i]
        while tail > head and req_g[dq_idx[tail - 1]] >= val:
            tail -= 1
        dq_idx[tail] = i
        tail += 1
        while dq_idx[head] > i + lookahead_n:
            head += 1
        min_g[i] = req_g[dq_idx[head]]

    # Smooth FabFilter-style release followed by symmetric lookahead FIR smoothing
    # Guarantees smooth gain reduction BEFORE peak arrives with ZERO 1-sample clipping notches!
    env_g = np.empty(n, dtype=np.float64)
    g_cur = 1.0
    for i in range(n):
        target = min_g[i]
        if target < g_cur:
            g_cur = target
        else:
            g_cur = rel_c * g_cur + (1.0 - rel_c) * target
        env_g[i] = g_cur

    # Smooth env_g with causal boxcar average over lookahead_n (since min_g already looked ahead!)
    w = max(8, lookahead_n)
    inv_w = 1.0 / float(w)
    acc = float(w)
    ring = np.ones(w, dtype=np.float64)
    rpos = 0
    for i in range(n):
        acc -= ring[rpos]
        v = env_g[i]
        ring[rpos] = v
        acc += v
        rpos += 1
        if rpos >= w:
            rpos = 0
        g_sm = acc * inv_w
        if g_sm > 1.0:
            g_sm = 1.0
        out_l[i] = l_in[i] * g_sm
        out_r[i] = r_in[i] * g_sm
    return out_l, out_r


def gain_stage_active(st, target_rms_db=-14.0, gate_db=-38.0, max_gain_db=24.0):
    """Studio console channel-strip gain staging calibrated over active (non-silent) signal."""
    if st.size == 0:
        return st
    if st.ndim == 1:
        sq = st * st
    else:
        sq = 0.5 * (st[:, 0] * st[:, 0] + st[:, 1] * st[:, 1])
    pk = math.sqrt(float(np.max(sq)) + 1e-15)
    if pk < 1e-7:
        return st
    # Measure RMS over frames above gate threshold relative to channel peak
    gate_lin_sq = (pk * db_to_lin(gate_db)) ** 2
    active = sq[sq >= gate_lin_sq]
    if len(active) < 64:
        rms = math.sqrt(float(np.mean(sq)) + 1e-15)
    else:
        rms = math.sqrt(float(np.mean(active)) + 1e-15)
    gain = db_to_lin(target_rms_db) / max(1e-9, rms)
    gain = min(db_to_lin(max_gain_db), gain)
    return st * gain


def _measure_true_peak_chunked(st, chunk_size=262144):
    """Memory-efficient 4x oversampled true-peak measurement with padded overlap margins."""
    n = len(st)
    peak = float(np.max(np.abs(st)))
    pad = 128
    for i0 in range(0, n, chunk_size):
        i1 = min(n, i0 + chunk_size)
        p0 = max(0, i0 - pad)
        p1 = min(n, i1 + pad)
        seg = st[p0:p1]
        if len(seg) < 32:
            continue
        ul = signal.resample_poly(seg[:, 0], 4, 1)
        ur = signal.resample_poly(seg[:, 1], 4, 1)
        trim_l = (i0 - p0) * 4 if i0 > 0 else 64
        trim_r = len(ul) - ((p1 - i1) * 4 if i1 < n else 64)
        if trim_r > trim_l:
            cp = float(max(np.max(np.abs(ul[trim_l:trim_r])), np.max(np.abs(ur[trim_l:trim_r]))))
            if cp > peak:
                peak = cp
    return peak


def wrap_circular_loop(st, loop_samples, xfade_ms=10.0, sr=SR):
    """Fold tail samples [loop_samples:] cleanly back onto [0:] for 100% seamless reverb/delay loops!"""
    out = st[:loop_samples].copy()
    if len(st) > loop_samples:
        tail = st[loop_samples:]
        tail_n = min(len(tail), loop_samples)
        f_end = min(tail_n, int(0.06 * sr))
        tail_chunk = tail[:tail_n].copy()
        if f_end > 4:
            tail_chunk[-f_end:] *= np.linspace(1.0, 0.0, f_end)[:, None]
        out[:tail_n] += tail_chunk

    xf = min(loop_samples // 16, max(24, int(xfade_ms * 0.001 * sr)))
    if xf > 8:
        diff = out[0] - out[-1]
        ramp = np.linspace(0.0, 1.0, xf)[:, None] ** 2
        out[-xf:] += diff * ramp * 0.5
        out[:xf] -= diff * (1.0 - ramp) * 0.5
    return out


def master_track(st, target_rms_db=-9.8, ceiling_db=-1.2, stereo_width=1.22,
                 mono_bass_hz=115.0, bright_db=0.6, mid_carve_db=-2.2,
                 sub_boost_db=0.8, pres_db=1.4, glue_thresh_db=-11.0, sr=SR):
    """Full Commercial AAA Techno/Trance Album Mastering Chain (low-RAM float64 DSP)."""
    x = st.astype(np.float64, copy=True)

    # 1. Remove DC & sub-sonic rumble (< 28 Hz) + smooth ultrasonic rolloff (17.2 kHz)
    # Eliminates Nyquist aliasing & lossy Vorbis MDCT pre-ringing overshoot!
    x -= np.mean(x, axis=0, keepdims=True)
    sos_dc = signal.butter(2, 28.0, btype="high", fs=sr, output="sos")
    sos_lp = signal.butter(4, 17200.0, btype="low", fs=sr, output="sos")
    for ch in range(2):
        x[:, ch] = signal.sosfilt(sos_lp, signal.sosfilt(sos_dc, x[:, ch]))

    # 2. Mid/Side Bass Mono-Maker + Upper-Register Stereo Expansion
    mid = 0.5 * (x[:, 0] + x[:, 1])
    side = 0.5 * (x[:, 0] - x[:, 1])
    sos_side_hp = signal.butter(2, mono_bass_hz, btype="high", fs=sr, output="sos")
    side = signal.sosfilt(sos_side_hp, side) * stereo_width
    side_st = biquad_highshelf(np.column_stack((side, side)), 5200.0, 0.9, q=0.7, sr=sr)[:, 0]
    x[:, 0] = mid + side_st
    x[:, 1] = mid - side_st
    del mid, side, side_st

    # 3. Sculptural Mastering EQ (tighten low punch, clear 280 Hz boxiness, silky presence & air)
    x = biquad_lowshelf(x, 65.0, sub_boost_db, q=0.75, sr=sr)
    x = biquad_peaking(x, 300.0, mid_carve_db, q=1.05, sr=sr)
    x = biquad_peaking(x, 2600.0, pres_db, q=0.85, sr=sr)
    x = biquad_highshelf(x, 8500.0, bright_db, q=0.70, sr=sr)

    # 4. SSL-Style Glue Bus Compression
    x = fx_bus_compress(x, thresh_db=glue_thresh_db, ratio=2.4, attack_ms=22.0, release_ms=105.0, makeup_db=1.8, sr=sr)

    # 5. Pre-limiter RMS calibration + transparent mastering soft-clipper
    rms_now = math.sqrt(float(np.mean(x * x)) + 1e-12)
    target_rms = db_to_lin(target_rms_db)
    pre_gain = min(6.0, (target_rms / rms_now) * 1.28)
    x *= pre_gain

    ceiling = db_to_lin(ceiling_db)
    # Gentle soft-knee mastering saturation above 0.84 * ceiling tames ultra-sharp transients cleanly
    knee = ceiling * 0.84
    abs_x = np.abs(x)
    over = abs_x > knee
    if np.any(over):
        sign_x = np.sign(x[over])
        excess = abs_x[over] - knee
        room = ceiling * 1.12 - knee
        x[over] = sign_x * (knee + room * np.tanh(excess / max(1e-6, room)))

    # 6. Lookahead Brickwall Mastering Limiter
    lookahead_n = int(0.0028 * sr)
    rel_c = math.exp(-1.0 / (0.065 * sr))
    ol, or_ = _lookahead_limiter_kernel(x[:, 0], x[:, 1], ceiling, lookahead_n, rel_c)
    del x
    out = np.column_stack((ol, or_))
    del ol, or_

    # 7. Final post-limiter 17.5 kHz clean filter + chunked 4x true-peak ceiling verification
    sos_post = signal.butter(3, 17500.0, btype="low", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos_post, out[:, 0])
    out[:, 1] = signal.sosfilt(sos_post, out[:, 1])
    true_pk = _measure_true_peak_chunked(out)
    if true_pk > ceiling:
        out *= (ceiling / true_pk) * 0.995

    return out


def master_seamless_loop(mix_with_tail, loop_samples, sr=SR, **master_kwargs):
    """Wrap reverb/delay tails circularly, warm up mastering IIR/limiter circularly -> ZERO seam click!"""
    wrapped = wrap_circular_loop(mix_with_tail, loop_samples, xfade_ms=10.0, sr=sr)
    # Prepend last 2.0s and append first 0.25s so filters, bus compressor & lookahead limiter
    # enter sample 0 in exact steady state of sample loop_samples-1!
    pre_n = min(loop_samples // 4, int(2.0 * sr))
    post_n = min(loop_samples // 8, int(0.25 * sr))
    padded = np.concatenate((wrapped[-pre_n:], wrapped, wrapped[:post_n]), axis=0)
    del wrapped
    mastered_pad = master_track(padded, sr=sr, **master_kwargs)
    del padded
    out = mastered_pad[pre_n:pre_n + loop_samples].copy()
    del mastered_pad

    # Final sub-millisecond boundary polish + 2ms cosine micro-taper kills Vorbis MDCT frame boundary jump
    xf = min(loop_samples // 32, int(0.008 * sr))
    if xf > 8:
        diff = out[0] - out[-1]
        ramp = np.linspace(0.0, 1.0, xf)[:, None] ** 2
        out[-xf:] += diff * ramp * 0.5
        out[:xf] -= diff * (1.0 - ramp) * 0.5
    mt = min(loop_samples // 64, int(0.0022 * sr))
    if mt > 4:
        w = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, mt)))[:, None]
        out[:mt] *= w
        out[-mt:] *= w[::-1]
    return out


def save_ogg_vorbis(path, stereo_audio, sr=SR, quality=0.58):
    """Write 44.1 kHz stereo OGG Vorbis safely in streaming chunks with clean peak bounds.

    Note: libsndfile OGG/VORBIS compression_level is inverted (0.0=highest bitrate, 1.0=smallest).
    0.58 yields ~120 kbps transparent stereo VBR; 0.50 yields ~140 kbps for crisp transient SFX.
    """
    data = np.ascontiguousarray(np.clip(stereo_audio, -0.995, 0.995), dtype=np.float32)
    ch = data.shape[1] if data.ndim == 2 else 1
    chunk = 32768
    with sf.SoundFile(path, mode="w", samplerate=sr, channels=ch,
                      format="OGG", subtype="VORBIS", compression_level=quality) as f:
        for i0 in range(0, len(data), chunk):
            f.write(data[i0:i0 + chunk])


def analyze_audio(st, sr=SR, label=""):
    """Print studio metering diagnostics (Peak, RMS, Crest, Correlation, S/M, Spectral Bands, Seam)."""
    L, R = st[:, 0], st[:, 1]
    rms_db = lin_to_db(math.sqrt(float(np.mean(st * st)) + 1e-12))
    peak_db = lin_to_db(float(np.max(np.abs(st))))
    crest = peak_db - rms_db
    corr = float(np.corrcoef(L, R)[0, 1]) if np.std(L) > 1e-9 and np.std(R) > 1e-9 else 1.0
    mid = 0.5 * (L + R)
    side = 0.5 * (L - R)
    sm = float(np.sqrt(np.mean(side * side)) / (np.sqrt(np.mean(mid * mid)) + 1e-12))
    spec = np.abs(np.fft.rfft(mid))
    freqs = np.fft.rfftfreq(len(mid), 1.0 / sr)
    et = float(np.sum(spec * spec)) + 1e-12
    bands = [(20, 60, "sub"), (60, 200, "bass"), (200, 800, "lmid"),
             (800, 3000, "mid"), (3000, 8000, "pres"), (8000, 20000, "air")]
    bstr = " ".join(f"{n}:{100.0 * float(np.sum(spec[(freqs >= a) & (freqs < b)] ** 2)) / et:.1f}%" for a, b, n in bands)
    seam = float(np.max(np.abs(st[0] - st[-1])))
    dur = len(st) / float(sr)
    print(f"[{label}] dur={dur:.2f}s peak={peak_db:.2f}dB rms={rms_db:.2f}dB crest={crest:.1f}dB "
          f"corr={corr:.3f} S/M={sm:.3f} seam={seam:.5f}")
    print(f"    bands: {bstr}")
    return {"dur": dur, "peak_db": peak_db, "rms_db": rms_db, "crest": crest, "corr": corr, "sm": sm, "seam": seam}
