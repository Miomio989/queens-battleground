"""AAA Studio OST Composer, Multi-Bus Mixer & Album Mastering Pipeline for Queen's Battleground.

Generates 4 seamless circular-tail stereo 44.1 kHz OGG Vorbis instrumental tracks in ./data/audio/:
  1. ost_title_pulse.ogg       — "Nocturne Circuit"    (136 BPM | F#m | 32 bars, 56.47s)
  2. ost_battle_assault.ogg    — "Iron Liturgy"        (148 BPM | Dm/Phrygian | 48 bars, 77.84s)
  3. ost_battle_climax.ogg     — "Sovereign Overdrive" (156 BPM | Em/Phrygian | 32 bars, 49.23s)
  4. ost_victory_afterglow.ogg — "Sanctuary Pulse"     (132 BPM | Am/Cmaj7 | 16 bars, 29.09s)

Run from repository root:
    python3 tools/build_ost.py
"""
import gc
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
AUDIO_DIR = os.path.join(BASE_DIR, "data", "audio")


# ==============================================================================
# SHARED MIX & INSTRUMENT HELPERS
# ==============================================================================

def place_mono(bus_st, sample_mono, idx, gain=1.0, pan=0.0):
    n_tot = len(bus_st)
    if idx < 0 or idx >= n_tot:
        return
    end = min(n_tot, idx + len(sample_mono))
    L = end - idx
    gl, gr = ss.pan_gains(pan)
    s = sample_mono[:L] * gain
    bus_st[idx:end, 0] += s * gl
    bus_st[idx:end, 1] += s * gr


def place_stereo(bus_st, sample_st, idx, gain=1.0):
    n_tot = len(bus_st)
    if idx < 0 or idx >= n_tot:
        return
    end = min(n_tot, idx + len(sample_st))
    L = end - idx
    bus_st[idx:end, 0] += sample_st[:L, 0] * gain
    bus_st[idx:end, 1] += sample_st[:L, 1] * gain


def synth_fm_gothic_bell(notes, step_dur, total_samples, decay_s=0.55, mod_ratio=2.76,
                         mod_index=3.2, pan_spread=0.55, sr=SR):
    """Crystalline metallic cyber-gothic FM bell / cathedral chime motifs."""
    out = np.zeros((total_samples, 2), dtype=np.float64)
    for idx, (st, midi_n, vel, gate_st) in enumerate(notes):
        i0 = int(round(st * step_dur * sr))
        if i0 >= total_samples:
            continue
        dur_s = max(decay_s * 1.4, gate_st * step_dur + 0.35)
        n_samp = min(total_samples - i0, int(round(dur_s * sr)))
        hz = float(ss.midi_to_hz(midi_n))
        t = np.arange(n_samp, dtype=np.float64) / sr
        m_env = np.exp(-t / (decay_s * 0.42))
        mod = np.sin(2.0 * math.pi * (hz * mod_ratio) * t) * (mod_index * m_env)
        car = np.sin(2.0 * math.pi * hz * t + mod)
        harm = 0.28 * np.sin(2.0 * math.pi * hz * 2.0 * t) * np.exp(-t / (decay_s * 0.65))
        env = np.exp(-t / decay_s) * (1.0 - np.exp(-t / 0.0025))
        sig = (car + harm) * env * vel * 0.55
        p = math.sin(idx * 1.37) * pan_spread
        gl, gr = ss.pan_gains(p)
        out[i0:i0 + n_samp, 0] += sig * gl
        out[i0:i0 + n_samp, 1] += sig * gr
    sos = signal.butter(2, 280.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos, out[:, 0])
    out[:, 1] = signal.sosfilt(sos, out[:, 1])
    return out


def synth_gated_stabs(chords, step_dur, total_samples, gate_pattern, cutoff_base=2100.0,
                      detune=22.0, sr=SR):
    """Hypnotic 16th-note Trance-Gated Hypersaw Chord Stabs."""
    out = np.zeros((total_samples, 2), dtype=np.float64)
    for c_idx, (bar_st, midi_notes, vel, length_steps) in enumerate(chords):
        for rel_st in range(length_steps):
            g_vel = gate_pattern[rel_st % len(gate_pattern)]
            if g_vel <= 0.01:
                continue
            st = bar_st + rel_st
            i0 = int(round(st * step_dur * sr))
            if i0 >= total_samples:
                continue
            dur_s = step_dur * 0.72
            n_samp = min(total_samples - i0, max(64, int(round((dur_s + 0.07) * sr))))
            t = np.arange(n_samp, dtype=np.float64) / sr
            acc = np.zeros((n_samp, 2), dtype=np.float64)
            inv_n = 1.0 / max(1, len(midi_notes))
            for ni, mn in enumerate(midi_notes):
                f_arr = np.full(n_samp, float(ss.midi_to_hz(mn)), dtype=np.float64)
                acc += ss.osc_supersaw_stereo(f_arr, detune_cents=detune, mix=0.78,
                                              stereo_spread=0.92, sr=sr, seed=c_idx * 11 + ni + rel_st) * inv_n
            fc = np.clip(cutoff_base + 4600.0 * g_vel * np.exp(-t / 0.065), 250.0, 14500.0)
            flt = ss.zdf_svf_stereo(acc, fc, q=1.25, mode=0, sr=sr)
            env = ss.adsr_env(n_samp, 0.002, 0.055, 0.55, 0.055, gate_samples=int(round(dur_s * sr)), sr=sr)
            out[i0:i0 + n_samp] += flt * env[:, None] * (vel * g_vel)
    sos = signal.butter(2, 240.0, btype="high", fs=sr, output="sos")
    out[:, 0] = signal.sosfilt(sos, out[:, 0])
    out[:, 1] = signal.sosfilt(sos, out[:, 1])
    return out


def make_tom_fill(start_hz=165.0, end_hz=72.0, decay_s=0.17, sr=SR):
    n = int(sr * (decay_s + 0.05))
    t = np.arange(n, dtype=np.float64) / sr
    freq = end_hz + (start_hz - end_hz) * np.exp(-t / 0.042)
    ph = 2.0 * math.pi * np.cumsum(freq) / sr
    sig = np.sin(ph) * np.exp(-t / decay_s) * (1.0 - np.exp(-t / 0.001))
    return np.tanh(sig * 1.45) * 0.85


def make_macro_curve(total_samples, points):
    xs = np.array([p[0] * total_samples for p in points], dtype=np.float64)
    ys = np.array([p[1] for p in points], dtype=np.float64)
    return np.interp(np.arange(total_samples, dtype=np.float64), xs, ys)


def parallel_drum_smash(drums_st, mix=0.34, sr=SR):
    smashed = ss.fx_bus_compress(drums_st, thresh_db=-19.0, ratio=5.5, attack_ms=9.0,
                                 release_ms=72.0, makeup_db=6.0, sr=sr)
    smashed = np.tanh(smashed * 1.32) * 0.82
    return drums_st * (1.0 - mix * 0.35) + smashed * mix


def route_stem(mix, delay_in, reverb_in, stem, target_db, sc_env=None, sc_amt=0.0,
               dly_send=0.0, rev_send=0.0):
    """Studio console channel strip: gain-stage -> sidechain -> route to master & FX sends."""
    s = ss.gain_stage_active(stem, target_rms_db=target_db)
    if sc_env is not None and sc_amt > 0.0:
        s = ss.apply_sidechain(s, sc_env, amount=sc_amt)
    mix += s
    if dly_send > 0.0:
        delay_in += s * dly_send
    if rev_send > 0.0:
        reverb_in += s * rev_send


# ==============================================================================
# TRACK 1: "NOCTURNE CIRCUIT" — 136 BPM | F# Minor | 32 Bars (Title / Menu)
# Daft Punk x Lazerhawk x Gothic Cathedral Dark Analog Synth-Techno
# ==============================================================================

def build_ost_title():
    bpm = 136.0
    n_bars = 32
    tail_bars = 3
    step_dur = 60.0 / bpm / 4.0
    loop_samples = int(round(n_bars * 16 * step_dur * SR))
    total_samples = int(round((n_bars + tail_bars) * 16 * step_dur * SR))

    roots = [42, 38, 35, 37]  # F#2, D2, B1, C#2
    chord_voicings = [
        [54, 57, 61, 66],  # F#m
        [50, 54, 57, 61],  # Dmaj7
        [47, 50, 54, 57],  # Bm7
        [49, 53, 56, 61],  # C#7
    ]

    kick = ss.make_kick_909(root_hz=46.25, punch=1.08, decay_s=0.19, drive=1.55)
    snare = ss.make_snare_industrial(pitch_hz=192.0, decay_s=0.20, crisp=1.12, seed=11)
    clap = ss.make_clap_909(decay_s=0.22, seed=12)
    chh = ss.make_hat_metallic(open_hat=False, decay_s=0.044, pitch_scale=1.02, seed=13)
    ohh = ss.make_hat_metallic(open_hat=True, decay_s=0.26, pitch_scale=1.0, seed=14)
    ghost = ss.make_break_ghost(pitch_hz=260.0, decay_s=0.068, seed=15)
    metal = ss.make_metallic_perc(base_hz=370.0, decay_s=0.16, seed=16)
    crash = ss.make_crash_cymbal(decay_s=1.45, seed=17)

    mix = np.zeros((total_samples, 2), dtype=np.float64)
    delay_in = np.zeros((total_samples, 2), dtype=np.float64)
    reverb_in = np.zeros((total_samples, 2), dtype=np.float64)

    # --- 1. KICK & DRUMS + FX ---
    kick_bus = np.zeros((total_samples, 2), dtype=np.float64)
    drum_bus = np.zeros((total_samples, 2), dtype=np.float64)
    fx_bus = np.zeros((total_samples, 2), dtype=np.float64)
    kick_indices = []

    for bar in range(n_bars):
        b0 = bar * 16
        if bar in (0, 8, 16, 24):
            place_stereo(fx_bus, crash, int(round(b0 * step_dur * SR)), gain=0.52 if bar == 16 else 0.34)
        for s in range(16):
            st = b0 + s
            swing_off = (0.055 * step_dur) if (s % 2 == 1) else 0.0
            i0 = int(round((st * step_dur + swing_off) * SR))
            i0_st = int(round(st * step_dur * SR))

            if s % 4 == 0 and not (bar in (15, 31) and s == 12):
                place_mono(kick_bus, kick, i0_st, gain=1.0)
                kick_indices.append(i0_st)
            if bar >= 8 and bar % 4 == 3 and s == 14:
                place_mono(kick_bus, kick, i0_st, gain=0.72)
                kick_indices.append(i0_st)

            if s in (4, 12):
                if bar >= 4:
                    place_mono(drum_bus, snare, i0_st, gain=0.78 if bar >= 8 else 0.52, pan=-0.05)
                    place_stereo(drum_bus, clap, i0_st, gain=0.72 if bar >= 8 else 0.48)
                elif s == 12:
                    place_stereo(drum_bus, clap, i0_st, gain=0.38)

            if s % 4 == 2:
                place_mono(drum_bus, ohh, i0, gain=0.62 if bar >= 8 else 0.38, pan=0.22)
            else:
                v = 0.48 if s % 2 == 0 else 0.28
                place_mono(drum_bus, chh, i0, gain=v * (0.68 if bar < 4 else 1.0), pan=-0.20 if s % 2 == 0 else 0.24)

            if bar >= 8 and s in (7, 9, 15):
                place_mono(drum_bus, ghost, i0, gain=0.36 if s == 15 else 0.28, pan=-0.30)
            if bar >= 16 and s in (3, 11):
                place_mono(drum_bus, metal, i0, gain=0.28, pan=0.42 if s == 3 else -0.42)
            if bar in (7, 15, 23, 31) and s >= 12:
                place_mono(drum_bus, snare, i0_st, gain=0.52 + 0.14 * (s - 12), pan=(s - 13.5) * 0.16)

    place_stereo(fx_bus, ss.make_riser_sweep(8 * step_dur, 260.0, 7400.0, seed=71),
                 int(round((16 * 16 - 8) * step_dur * SR)), gain=0.44)
    place_stereo(fx_bus, ss.make_riser_sweep(8 * step_dur, 220.0, 6400.0, seed=72),
                 int(round((32 * 16 - 8) * step_dur * SR)), gain=0.32)
    place_mono(fx_bus, ss.make_sub_drop(110.0, 38.0, 0.72), int(round(16 * 16 * step_dur * SR)), gain=0.65)

    sc_env = ss.make_sidechain_envelope(kick_indices, total_samples, release_sec=0.14, depth=0.72)

    kick_bus = ss.biquad_peaking(kick_bus, 230.0, -3.2, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 2800.0, 2.8, q=1.1)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-14.2)
    del kick_bus

    drum_bus = parallel_drum_smash(drum_bus, mix=0.32)
    drum_bus = ss.biquad_highshelf(drum_bus, 6500.0, 2.4, q=0.7)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-14.0, rev_send=0.18)
    del drum_bus

    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-20.0, rev_send=0.35)
    del fx_bus

    # --- 2. ROLLING SH-101 OCTAVE BASS ---
    bass_notes = []
    b_pat = [0, 0, 12, 0,  0, 12, 0, 7,  0, 0, 12, 0,  10, 0, 12, 7]
    for bar in range(n_bars):
        root = roots[bar % 4]
        for s in range(16):
            vel = 0.58 if s % 4 == 0 else (0.98 if s % 4 == 2 else 0.84)
            note = root + (b_pat[s] if not (bar % 4 == 3 and s >= 12) else [0, 7, 10, 12][s - 12])
            bass_notes.append((bar * 16 + s, note, vel, 0.78))
    bass_macro = make_macro_curve(total_samples, [(0.0, 0.72), (0.25, 1.08), (0.50, 1.42), (0.75, 1.25), (1.0, 0.75)])
    bass_st = ss.make_stereo(ss.synth_rolling_bass(
        bass_notes, step_dur, total_samples,
        cutoff_base=240.0, env_mod=1420.0, sub_mix=0.42, res=0.30, drive=1.65, cutoff_macro=bass_macro
    ), 0.0)
    bass_st = ss.biquad_peaking(bass_st, 680.0, 2.2, q=0.9)
    route_stem(mix, delay_in, reverb_in, bass_st, target_db=-14.6, sc_env=sc_env, sc_amt=0.84)
    del bass_st, bass_macro

    # --- 3. DARK ACID TB-303 COUNTER-GROOVE (Bars 8..31) ---
    acid_notes = []
    acid_seq = [
        (0, 0, True, False, 1.0), (2, 12, False, True, 1.0), (3, 7, False, False, 0.8),
        (6, 10, True, False, 1.2), (8, 0, False, False, 0.9), (10, 12, True, True, 1.2),
        (11, 15, False, False, 0.9), (14, 7, True, False, 1.0),
    ]
    for bar in range(8, n_bars):
        root = roots[bar % 4] + 12
        for rel, semi, acc, sld, gate in acid_seq:
            acid_notes.append((bar * 16 + rel, root + semi, acc, sld, gate))
    acid_macro = make_macro_curve(total_samples, [(0.0, 0.60), (0.25, 0.82), (0.50, 1.38), (0.75, 1.58), (1.0, 0.72)])
    acid_mono = ss.synth_tb303_acid(
        acid_notes, step_dur, total_samples,
        cutoff_base=440.0, env_mod=2450.0, res=0.68, decay_s=0.14, drive=2.15, cutoff_macro=acid_macro
    )
    sos_a = signal.butter(2, 175.0, btype="high", fs=SR, output="sos")
    acid_st = ss.fx_chorus(ss.make_stereo(signal.sosfilt(sos_a, acid_mono), 0.0), mix=0.45, rate_hz=0.48, depth_ms=3.0)
    route_stem(mix, delay_in, reverb_in, acid_st, target_db=-16.0, sc_env=sc_env, sc_amt=0.52, dly_send=0.35)
    del acid_mono, acid_st, acid_macro

    # --- 4. HYPNOTIC 16TH-NOTE CRYSTAL ARPEGGIATOR ---
    arp_notes = []
    arp_shapes = [
        [0, 1, 2, 3, 2, 1, 3, 2,  0, 1, 2, 3, 2, 3, 1, 2],
        [0, 2, 1, 3, 2, 0, 3, 1,  0, 2, 3, 2, 1, 3, 2, 1],
    ]
    for bar in range(n_bars):
        ch = chord_voicings[bar % 4]
        shp = arp_shapes[(bar // 4) % 2]
        for s in range(16):
            mn = ch[shp[s]] + (12 if (s % 8 == 6 or (bar >= 16 and s % 4 == 3)) else 0)
            vel = 0.90 if s % 4 == 0 else (0.75 if s % 2 == 0 else 0.58)
            arp_notes.append((bar * 16 + s, mn, vel, 0.68))
    arp_macro = make_macro_curve(total_samples, [(0.0, 0.72), (0.25, 1.02), (0.50, 1.42), (0.75, 1.22), (1.0, 0.72)])
    arp_st = ss.synth_arp_pluck(
        arp_notes, step_dur, total_samples,
        cutoff_base=980.0, env_mod=4800.0, decay_s=0.11, fm_amt=0.45, pan_swing=0.75, cutoff_macro=arp_macro
    )
    route_stem(mix, delay_in, reverb_in, arp_st, target_db=-15.4, sc_env=sc_env, sc_amt=0.42, dly_send=0.55, rev_send=0.25)
    del arp_st, arp_macro

    # --- 5. WIDE GOTHIC CATHEDRAL PAD & PIPE-ORGAN ---
    pad_chords = [(bar * 16, chord_voicings[bar % 4], 0.85 if bar >= 16 else (0.64 if bar >= 8 else 0.48), 15.2)
                  for bar in range(n_bars)]
    pad_macro = make_macro_curve(total_samples, [(0.0, 0.80), (0.50, 1.32), (0.75, 1.45), (1.0, 0.80)])
    pad_st = ss.fx_chorus(ss.synth_gothic_pad(
        pad_chords, step_dur, total_samples,
        cutoff_base=1650.0, organ_mix=0.38, detune=17.0, attack=0.14, release=0.35, cutoff_macro=pad_macro
    ), mix=0.42, rate_hz=0.42, depth_ms=3.4)
    route_stem(mix, delay_in, reverb_in, pad_st, target_db=-16.4, sc_env=sc_env, sc_amt=0.86, rev_send=0.48)
    del pad_st, pad_macro

    # --- 6. HEROIC EAST-ASIAN ARCADE HYPERSAW LEAD (Bars 16..23) ---
    lead_phrase_a = [
        (0, 73, 0.95, 3.0), (3, 71, 0.85, 2.5), (6, 69, 0.92, 4.0), (10, 66, 0.86, 2.5), (13, 68, 0.82, 2.5),
        (16, 69, 0.96, 5.0), (22, 73, 0.92, 3.5), (26, 74, 0.96, 4.5), (31, 73, 0.82, 1.0),
        (32, 71, 0.95, 4.5), (37, 69, 0.86, 2.5), (40, 66, 0.92, 4.0), (44, 69, 0.88, 3.5),
        (48, 68, 0.95, 5.0), (54, 73, 0.94, 3.5), (58, 77, 1.00, 3.5), (62, 73, 0.88, 2.0),
    ]
    lead_phrase_b = [
        (0, 78, 1.00, 3.5), (4, 76, 0.92, 2.5), (7, 74, 0.92, 2.5), (10, 73, 0.95, 4.0), (14, 71, 0.86, 2.0),
        (16, 74, 0.98, 4.5), (21, 73, 0.88, 2.5), (24, 69, 0.94, 4.5), (29, 73, 0.90, 2.5),
        (32, 71, 0.96, 3.5), (36, 74, 0.94, 3.5), (40, 73, 0.92, 4.0), (44, 71, 0.88, 3.5),
        (48, 73, 0.96, 6.0), (54, 71, 0.90, 3.0), (58, 68, 0.94, 5.5),
    ]
    lead_notes = ([(16 * 16 + r, m, v, g) for r, m, v, g in lead_phrase_a]
                  + [(20 * 16 + r, m, v, g) for r, m, v, g in lead_phrase_b])
    lead_st = ss.synth_supersaw_lead(
        lead_notes, step_dur, total_samples,
        detune=22.0, cutoff=4400.0, env_mod=4000.0, res=0.25,
        attack=0.007, release=0.18, glide_ms=24.0, vibrato_hz=5.3, vibrato_cents=11.0
    )
    lead_st = ss.biquad_peaking(lead_st, 2800.0, 2.4, q=0.9)
    route_stem(mix, delay_in, reverb_in, lead_st, target_db=-12.8, sc_env=sc_env, sc_amt=0.30, dly_send=0.58, rev_send=0.40)
    del lead_st

    # --- 7. CATHEDRAL FM CHIME MOTIF (Bars 8..15 & 24..31) ---
    bell_pat = [(0, 78, 0.72, 4.0), (6, 73, 0.64, 3.0), (12, 81, 0.68, 3.5),
                (16, 74, 0.70, 4.0), (22, 69, 0.62, 3.0), (28, 73, 0.68, 3.5),
                (32, 71, 0.70, 4.0), (38, 74, 0.64, 3.0), (44, 78, 0.68, 3.5),
                (48, 77, 0.74, 5.0), (56, 73, 0.66, 5.0)]
    bell_notes = [(b * 16 + r, m, v, g) for b in (8, 12, 24, 28) for r, m, v, g in bell_pat]
    bell_st = synth_fm_gothic_bell(bell_notes, step_dur, total_samples, decay_s=0.65, mod_ratio=2.76, mod_index=2.8)
    route_stem(mix, delay_in, reverb_in, bell_st, target_db=-17.5, sc_env=sc_env, sc_amt=0.25, dly_send=0.50, rev_send=0.55)
    del bell_st

    # --- 8. SPATIAL SENDS & SEAMLESS MASTERING ---
    dly_wet = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.40, damp=0.34, hp_hz=360.0)
    del delay_in
    mix += ss.apply_sidechain(dly_wet, sc_env, amount=0.52) * 0.42
    del dly_wet

    rev_wet = ss.fx_reverb_stereo(reverb_in, rt60=2.30, damp=0.38, predelay_ms=26.0, hp_hz=280.0)
    del reverb_in
    mix += ss.apply_sidechain(rev_wet, sc_env, amount=0.65) * 0.44
    del rev_wet, sc_env

    mastered = ss.master_seamless_loop(
        mix, loop_samples,
        target_rms_db=-10.2, ceiling_db=-2.2, stereo_width=1.24,
        mono_bass_hz=115.0, bright_db=0.4, mid_carve_db=-2.6, sub_boost_db=1.2, pres_db=1.4
    )
    del mix
    out_path = os.path.join(AUDIO_DIR, "ost_title_pulse.ogg")
    ss.save_ogg_vorbis(out_path, mastered, quality=0.90)
    ss.analyze_audio(mastered, label="ost_title_pulse (Nocturne Circuit 136 BPM)")
    del mastered
    gc.collect()
    return out_path


# ==============================================================================
# TRACK 2: "IRON LITURGY" — 148 BPM | D Minor / Phrygian | 48 Bars (Main Battle)
# Payday 2 Beta Assault x Quake 3 (Sonic Mayhem) x Frank Klepacki x Tekken 6
# ==============================================================================

def build_ost_battle():
    bpm = 148.0
    n_bars = 48
    tail_bars = 3
    step_dur = 60.0 / bpm / 4.0
    loop_samples = int(round(n_bars * 16 * step_dur * SR))
    total_samples = int(round((n_bars + tail_bars) * 16 * step_dur * SR))

    roots_a = [38, 38, 34, 33]   # D2, D2, Bb1, A1
    roots_b = [38, 39, 36, 33]   # D2, Eb2, C2, A1
    chords_a = [[50, 53, 57, 62], [50, 55, 57, 62], [46, 50, 53, 58], [45, 49, 52, 58]]
    chords_b = [[50, 53, 57, 62], [51, 55, 58, 63], [48, 52, 55, 60], [45, 49, 55, 58]]

    kick = ss.make_kick_909(root_hz=49.0, punch=1.22, decay_s=0.18, drive=1.75)
    snare = ss.make_snare_industrial(pitch_hz=208.0, decay_s=0.19, crisp=1.24, seed=21)
    snare_roll = ss.make_snare_industrial(pitch_hz=234.0, decay_s=0.10, crisp=1.28, seed=22)
    clap = ss.make_clap_909(decay_s=0.18, seed=23)
    chh = ss.make_hat_metallic(open_hat=False, decay_s=0.038, pitch_scale=1.08, seed=24)
    ohh = ss.make_hat_metallic(open_hat=True, decay_s=0.22, pitch_scale=1.04, seed=25)
    ghost1 = ss.make_break_ghost(pitch_hz=280.0, decay_s=0.065, seed=26)
    ghost2 = ss.make_break_ghost(pitch_hz=318.0, decay_s=0.052, seed=27)
    anvil = ss.make_metallic_perc(base_hz=493.0, decay_s=0.16, seed=28)
    tom_hi = make_tom_fill(185.0, 92.0, 0.14)
    tom_lo = make_tom_fill(125.0, 58.0, 0.17)
    crash = ss.make_crash_cymbal(decay_s=1.50, seed=29)

    mix = np.zeros((total_samples, 2), dtype=np.float64)
    delay_in = np.zeros((total_samples, 2), dtype=np.float64)
    reverb_in = np.zeros((total_samples, 2), dtype=np.float64)

    # --- 1. KICK & INDUSTRIAL BREAKBEAT DRUMS + FX ---
    kick_bus = np.zeros((total_samples, 2), dtype=np.float64)
    drum_bus = np.zeros((total_samples, 2), dtype=np.float64)
    fx_bus = np.zeros((total_samples, 2), dtype=np.float64)
    kick_indices = []

    for bar in range(n_bars):
        b0 = bar * 16
        in_breakdown = (24 <= bar <= 31)
        in_breakbeat = (16 <= bar <= 23) or (32 <= bar <= 39)

        if bar in (0, 8, 16, 32, 40):
            place_stereo(fx_bus, crash, int(round(b0 * step_dur * SR)), gain=0.58 if bar == 32 else 0.42)
        if bar in (0, 16, 32):
            place_mono(fx_bus, ss.make_sub_drop(125.0, 38.0, 0.72), int(round(b0 * step_dur * SR)), gain=0.68)

        for s in range(16):
            st = b0 + s
            swing_off = (0.052 * step_dur) if (s % 2 == 1) else 0.0
            i0 = int(round((st * step_dur + swing_off) * SR))
            i0_st = int(round(st * step_dur * SR))

            if in_breakdown:
                if bar < 28:
                    if s == 0 and bar % 2 == 0:
                        place_mono(drum_bus, anvil, i0_st, gain=0.50, pan=-0.28)
                    if s % 4 == 2:
                        place_mono(drum_bus, chh, i0, gain=0.25, pan=0.22)
                else:
                    prog = ((bar - 28) * 16 + s) / 64.0
                    vel_r = 0.36 + 0.70 * prog
                    if bar == 28 and s % 4 == 0:
                        place_mono(drum_bus, snare_roll, i0_st, gain=vel_r)
                    elif bar == 29 and s % 2 == 0:
                        place_mono(drum_bus, snare_roll, i0_st, gain=vel_r, pan=math.sin(s) * 0.22)
                    elif bar == 30:
                        place_mono(drum_bus, snare_roll, i0_st, gain=vel_r, pan=math.sin(s * 0.9) * 0.32)
                    elif bar == 31:
                        if s < 14:
                            place_mono(drum_bus, snare_roll, i0_st, gain=vel_r, pan=math.sin(s * 1.4) * 0.35)
                            if s >= 8:
                                place_mono(drum_bus, snare_roll, i0_st + int(0.5 * step_dur * SR),
                                           gain=vel_r * 0.92, pan=-math.sin(s * 1.4) * 0.35)
                        elif s == 14:
                            place_mono(drum_bus, anvil, i0_st, gain=0.72)
                continue

            if 16 <= bar <= 23:
                if s in (0, 3, 6, 10) or (bar % 2 == 1 and s == 14):
                    place_mono(kick_bus, kick, i0_st, gain=1.0 if s in (0, 10) else 0.84)
                    kick_indices.append(i0_st)
            else:
                if s % 4 == 0 and not (bar in (7, 15, 47) and s == 12):
                    place_mono(kick_bus, kick, i0_st, gain=1.0)
                    kick_indices.append(i0_st)
                if bar % 2 == 1 and s == 14:
                    place_mono(kick_bus, kick, i0_st, gain=0.76)
                    kick_indices.append(i0_st)

            if s in (4, 12):
                place_mono(drum_bus, snare, i0_st, gain=0.90, pan=-0.03)
                place_stereo(drum_bus, clap, i0_st, gain=0.72 if bar >= 8 else 0.50)

            if in_breakbeat or bar >= 8:
                if s in (7, 9):
                    place_mono(drum_bus, ghost1, i0, gain=0.48 if in_breakbeat else 0.32, pan=-0.28)
                if s in (11, 15) and (in_breakbeat or bar % 2 == 1):
                    place_mono(drum_bus, ghost2, i0, gain=0.44 if s == 15 else 0.34, pan=0.30)
                if s in (6, 14) and bar >= 32:
                    place_mono(drum_bus, anvil, i0_st, gain=0.32, pan=0.44 if s == 6 else -0.44)
            elif s in (7, 15):
                place_mono(drum_bus, ghost1, i0, gain=0.28, pan=-0.24)

            if s % 4 == 2:
                place_mono(drum_bus, ohh, i0, gain=0.66 if bar >= 8 else 0.52, pan=0.20)
            else:
                place_mono(drum_bus, chh, i0, gain=0.50 if s % 2 == 0 else 0.32, pan=-0.20 if s % 2 == 0 else 0.24)

            if bar in (7, 15, 23, 39, 47) and s >= 12:
                if s == 12:
                    place_mono(drum_bus, snare, i0_st, gain=0.90, pan=-0.18)
                elif s == 13:
                    place_mono(drum_bus, tom_hi, i0_st, gain=0.78, pan=-0.30)
                elif s == 14:
                    place_mono(drum_bus, tom_hi, i0_st, gain=0.84, pan=0.15)
                elif s == 15:
                    place_mono(drum_bus, tom_lo, i0_st, gain=0.92, pan=0.35)
                    place_mono(drum_bus, snare, i0_st, gain=0.68)

    place_stereo(fx_bus, ss.make_riser_sweep(64 * step_dur, 210.0, 11200.0, seed=81),
                 int(round(28 * 16 * step_dur * SR)), gain=0.62)
    place_stereo(fx_bus, ss.make_riser_sweep(16 * step_dur, 320.0, 7600.0, seed=82),
                 int(round(15 * 16 * step_dur * SR)), gain=0.40)

    sc_env = ss.make_sidechain_envelope(kick_indices, total_samples, release_sec=0.122, depth=0.76)

    kick_bus = ss.biquad_peaking(kick_bus, 220.0, -3.5, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 3100.0, 3.0, q=1.0)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-13.8)
    del kick_bus

    drum_bus = parallel_drum_smash(drum_bus, mix=0.40)
    drum_bus = ss.biquad_highshelf(drum_bus, 6200.0, 2.5, q=0.7)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-12.8, rev_send=0.16)
    del drum_bus

    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-18.5, rev_send=0.32)
    del fx_bus

    # --- 2. ROLLING HARD-TECHNO BASS ---
    bass_notes = []
    b_pat = [0, 0, 12, 0,  0, 12, 0, 7,  0, 12, 0, 1,  0, 12, 10, 7]
    for bar in range(n_bars):
        if 24 <= bar <= 31:
            continue
        root = roots_b[bar % 4] if (16 <= bar <= 23 or 32 <= bar <= 39) else roots_a[bar % 4]
        for s in range(16):
            vel = 0.54 if s % 4 == 0 else (0.98 if s % 4 == 2 else 0.84)
            semi = [0, 7, 10, 12][s - 12] if (bar % 4 == 3 and s >= 12) else b_pat[s]
            bass_notes.append((bar * 16 + s, root + semi, vel, 0.76))
    bass_macro = make_macro_curve(total_samples, [(0.0, 0.85), (0.17, 1.18), (0.35, 1.30), (0.67, 1.48), (1.0, 0.88)])
    bass_st = ss.make_stereo(ss.synth_rolling_bass(
        bass_notes, step_dur, total_samples,
        cutoff_base=260.0, env_mod=1560.0, sub_mix=0.40, res=0.30, drive=1.80, cutoff_macro=bass_macro
    ), 0.0)
    bass_st = ss.biquad_peaking(bass_st, 720.0, 2.6, q=0.9)
    route_stem(mix, delay_in, reverb_in, bass_st, target_db=-14.6, sc_env=sc_env, sc_amt=0.84)
    del bass_st, bass_macro

    # --- 3. SCREAMING TB-303 ACID LINE ---
    acid_notes = []
    acid_pat = [
        (0, 0, True, False, 1.0), (1, 0, False, False, 0.7), (2, 12, True, True, 1.1),
        (3, 13, False, False, 0.8), (5, 7, True, False, 1.0), (6, 10, False, True, 1.1),
        (8, 0, True, False, 0.9), (10, 12, True, False, 1.0), (11, 15, False, True, 1.0),
        (12, 13, True, False, 1.0), (14, 10, False, True, 1.0), (15, 7, True, False, 0.8),
    ]
    for bar in range(4, n_bars):
        root = (roots_b[bar % 4] if (16 <= bar <= 23 or 32 <= bar <= 39) else roots_a[bar % 4]) + 12
        for rel, semi, acc, sld, gate in acid_pat:
            acid_notes.append((bar * 16 + rel, root + semi, acc, sld, gate))
    acid_macro = make_macro_curve(total_samples, [
        (0.0, 0.50), (0.16, 1.00), (0.33, 1.32), (0.50, 0.62), (0.65, 2.25), (0.67, 1.62), (0.85, 1.40), (1.0, 0.90)
    ])
    acid_mono = ss.synth_tb303_acid(
        acid_notes, step_dur, total_samples,
        cutoff_base=490.0, env_mod=2850.0, res=0.76, decay_s=0.14, drive=2.60, cutoff_macro=acid_macro
    )
    sos_a = signal.butter(2, 185.0, btype="high", fs=SR, output="sos")
    acid_st = ss.fx_chorus(ss.make_stereo(signal.sosfilt(sos_a, acid_mono), 0.0), mix=0.38, rate_hz=0.64, depth_ms=2.6)
    route_stem(mix, delay_in, reverb_in, acid_st, target_db=-14.2, sc_env=sc_env, sc_amt=0.46, dly_send=0.28)
    del acid_mono, acid_st, acid_macro

    # --- 4. FRANK KLEPACKI / QUAKE 3 DISTORTED INDUSTRIAL RIFF ---
    riff_notes = []
    riff_bar_0 = [(0, 38, 0.96, 1.5), (2, 38, 0.78, 0.8), (3, 39, 0.95, 1.5), (6, 38, 0.90, 1.2),
                  (8, 38, 0.96, 1.5), (10, 41, 0.92, 1.5), (12, 39, 0.95, 1.5), (14, 38, 0.88, 1.2)]
    riff_bar_1 = [(0, 38, 0.96, 1.5), (3, 45, 0.95, 2.0), (6, 44, 0.94, 1.5), (8, 43, 0.96, 1.5),
                  (10, 41, 0.92, 1.5), (12, 39, 0.98, 2.0), (14, 37, 0.95, 1.8)]
    for bar in range(n_bars):
        if 24 <= bar <= 31 or (8 <= bar <= 15 and bar % 2 == 0):
            continue
        pat = riff_bar_0 if bar % 2 == 0 else riff_bar_1
        trans = (0 if bar % 2 == 0 else 1) if (16 <= bar <= 23) else (0 if bar % 4 < 2 else (-4 if bar % 4 == 2 else -5))
        v_s = 0.95 if (16 <= bar <= 23 or 32 <= bar <= 39) else 0.78
        for rel, mn, vel, gate in pat:
            riff_notes.append((bar * 16 + rel, mn + trans, vel * v_s, gate))
    riff_st = ss.synth_industrial_riff(riff_notes, step_dur, total_samples, cutoff_base=2400.0, drive=4.5, stereo_width=0.92)
    riff_st = ss.biquad_peaking(riff_st, 2200.0, 2.4, q=0.85)
    route_stem(mix, delay_in, reverb_in, riff_st, target_db=-13.8, sc_env=sc_env, sc_amt=0.40, rev_send=0.14)
    del riff_st

    # --- 5. SOARING TEKKEN 6 / TRANCE HYPERSAW LEAD ANTHEM ---
    hook_a = [
        (0, 74, 0.96, 2.5), (3, 77, 0.92, 2.5), (6, 81, 0.98, 3.5), (10, 79, 0.90, 2.0), (12, 77, 0.92, 3.0),
        (16, 75, 0.96, 3.0), (20, 74, 0.90, 2.0), (22, 72, 0.88, 2.5), (25, 74, 0.95, 3.5), (29, 77, 0.92, 2.5),
        (32, 82, 1.00, 3.5), (36, 81, 0.92, 2.0), (38, 79, 0.94, 3.0), (42, 77, 0.92, 2.5), (45, 74, 0.88, 2.5),
        (48, 73, 0.96, 3.5), (52, 76, 0.94, 2.5), (55, 79, 0.98, 3.0), (58, 81, 1.00, 3.5), (62, 82, 0.92, 2.0),
    ]
    hook_climax = [
        (0, 86, 1.00, 3.0), (3, 85, 0.94, 2.0), (5, 86, 0.98, 2.5), (8, 81, 0.96, 3.0), (11, 82, 0.94, 2.0), (13, 81, 0.92, 2.5),
        (16, 87, 1.00, 3.5), (20, 86, 0.94, 2.0), (22, 82, 0.95, 3.5), (26, 79, 0.94, 3.0), (30, 82, 0.92, 2.0),
        (32, 84, 0.98, 3.5), (36, 82, 0.92, 2.0), (38, 81, 0.96, 3.0), (42, 79, 0.94, 2.5), (45, 77, 0.92, 2.5),
        (48, 81, 1.00, 4.0), (52, 79, 0.92, 2.0), (54, 77, 0.94, 2.0), (56, 76, 0.96, 2.5), (59, 73, 0.98, 4.5),
    ]
    lead_notes = []
    for base_bar in (8, 12):
        for rel, mn, vel, gate in hook_a:
            lead_notes.append((base_bar * 16 + rel, mn + (12 if base_bar == 12 and mn <= 77 else 0), vel * 0.96, gate))
    for rel, mn, vel, gate in hook_a:
        lead_notes.append((32 * 16 + rel, mn, vel, gate))
    for rel, mn, vel, gate in hook_climax:
        lead_notes.append((36 * 16 + rel, mn, vel, gate))

    lead_st = ss.synth_supersaw_lead(
        lead_notes, step_dur, total_samples,
        detune=24.0, cutoff=5000.0, env_mod=4400.0, res=0.28,
        attack=0.004, release=0.14, glide_ms=18.0, vibrato_hz=5.8, vibrato_cents=10.0
    )
    lead_st = ss.biquad_peaking(lead_st, 3200.0, 2.5, q=0.85)
    route_stem(mix, delay_in, reverb_in, lead_st, target_db=-12.2, sc_env=sc_env, sc_amt=0.28, dly_send=0.55, rev_send=0.35)
    del lead_st

    # --- 6. FRANTIC TRANCE 16TH-NOTE ARPEGGIATOR ---
    arp_notes = []
    arp_idx_pat = [0, 2, 1, 3, 2, 3, 1, 2,  0, 3, 2, 1, 3, 2, 3, 1]
    for bar in range(4, n_bars):
        ch = chords_b[bar % 4] if (16 <= bar <= 23 or 32 <= bar <= 39) else chords_a[bar % 4]
        v_s = 0.92 if (24 <= bar <= 39) else 0.74
        for s in range(16):
            mn = ch[arp_idx_pat[s]] + (12 if s % 4 == 2 else 0)
            arp_notes.append((bar * 16 + s, mn, v_s * (0.96 if s % 4 == 0 else 0.74), 0.65))
    arp_macro = make_macro_curve(total_samples, [(0.0, 0.80), (0.33, 1.15), (0.50, 0.68), (0.66, 1.72), (0.70, 1.42), (1.0, 0.98)])
    arp_st = ss.synth_arp_pluck(
        arp_notes, step_dur, total_samples,
        cutoff_base=1120.0, env_mod=5400.0, decay_s=0.095, fm_amt=0.46, pan_swing=0.76, cutoff_macro=arp_macro
    )
    route_stem(mix, delay_in, reverb_in, arp_st, target_db=-15.4, sc_env=sc_env, sc_amt=0.44, dly_send=0.45, rev_send=0.22)
    del arp_st, arp_macro

    # --- 7. CATHEDRAL ORGAN/SUPERSAW PAD & BRONZE BELL ACCENTS ---
    pad_chords = [
        (bar * 16, chords_b[bar % 4] if bar >= 32 else chords_a[bar % 4],
         0.92 if (24 <= bar <= 31) else (0.78 if bar >= 32 else 0.52), 15.2)
        for bar in range(n_bars) if (24 <= bar <= 39 or 8 <= bar <= 15)
    ]
    pad_macro = make_macro_curve(total_samples, [(0.0, 0.78), (0.50, 0.88), (0.66, 1.80), (0.72, 1.40), (1.0, 0.85)])
    pad_st = ss.synth_gothic_pad(
        pad_chords, step_dur, total_samples,
        cutoff_base=1850.0, organ_mix=0.44, detune=19.0, attack=0.10, release=0.28, cutoff_macro=pad_macro
    )
    route_stem(mix, delay_in, reverb_in, pad_st, target_db=-16.2, sc_env=sc_env, sc_amt=0.84, rev_send=0.44)
    del pad_st, pad_macro

    bell_notes = [
        (24 * 16, 62, 0.92, 8.0), (25 * 16, 65, 0.84, 8.0),
        (26 * 16, 67, 0.88, 8.0), (27 * 16, 61, 0.95, 8.0),
        (32 * 16, 74, 0.82, 6.0), (36 * 16, 74, 0.86, 6.0),
    ]
    bell_st = synth_fm_gothic_bell(bell_notes, step_dur, total_samples, decay_s=0.95, mod_ratio=2.41, mod_index=3.6)
    route_stem(mix, delay_in, reverb_in, bell_st, target_db=-17.0, rev_send=0.58, dly_send=0.40)
    del bell_st

    # --- 8. SPATIAL SENDS & SEAMLESS MASTERING ---
    dly_wet = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.38, damp=0.35, hp_hz=400.0)
    del delay_in
    mix += ss.apply_sidechain(dly_wet, sc_env, amount=0.50) * 0.36
    del dly_wet

    rev_wet = ss.fx_reverb_stereo(reverb_in, rt60=2.05, damp=0.42, predelay_ms=22.0, hp_hz=300.0)
    del reverb_in
    mix += ss.apply_sidechain(rev_wet, sc_env, amount=0.60) * 0.36
    del rev_wet, sc_env

    mastered = ss.master_seamless_loop(
        mix, loop_samples,
        target_rms_db=-9.6, ceiling_db=-2.2, stereo_width=1.22,
        mono_bass_hz=118.0, bright_db=0.5, mid_carve_db=-2.6, sub_boost_db=1.4, pres_db=1.5, glue_thresh_db=-10.5
    )
    del mix
    out_path = os.path.join(AUDIO_DIR, "ost_battle_assault.ogg")
    ss.save_ogg_vorbis(out_path, mastered, quality=0.90)
    ss.analyze_audio(mastered, label="ost_battle_assault (Iron Liturgy 148 BPM)")
    del mastered
    gc.collect()
    return out_path


# ==============================================================================
# TRACK 3: "SOVEREIGN OVERDRIVE" — 156 BPM | E Phrygian / Harm Minor | 32 Bars
# Final Round / Match Point Hyper-Assault (Payday 2 Final Wave x Tekken 6 x DnB)
# ==============================================================================

def build_ost_climax():
    bpm = 156.0
    n_bars = 32
    tail_bars = 3
    step_dur = 60.0 / bpm / 4.0
    loop_samples = int(round(n_bars * 16 * step_dur * SR))
    total_samples = int(round((n_bars + tail_bars) * 16 * step_dur * SR))

    roots = [40, 41, 38, 35]  # E2, F2, D2, B1
    chords = [[52, 55, 59, 64], [53, 57, 60, 64], [50, 53, 57, 62], [47, 51, 54, 62]]

    kick = ss.make_kick_909(root_hz=51.9, punch=1.26, decay_s=0.17, drive=1.82)
    snare = ss.make_snare_industrial(pitch_hz=218.0, decay_s=0.17, crisp=1.28, seed=31)
    clap = ss.make_clap_909(decay_s=0.17, seed=32)
    chh = ss.make_hat_metallic(open_hat=False, decay_s=0.035, pitch_scale=1.12, seed=33)
    ohh = ss.make_hat_metallic(open_hat=True, decay_s=0.20, pitch_scale=1.08, seed=34)
    ghost = ss.make_break_ghost(pitch_hz=298.0, decay_s=0.056, seed=35)
    anvil = ss.make_metallic_perc(base_hz=554.0, decay_s=0.15, seed=36)
    tom = make_tom_fill(190.0, 76.0, 0.13)
    crash = ss.make_crash_cymbal(decay_s=1.40, seed=37)

    mix = np.zeros((total_samples, 2), dtype=np.float64)
    delay_in = np.zeros((total_samples, 2), dtype=np.float64)
    reverb_in = np.zeros((total_samples, 2), dtype=np.float64)

    # --- 1. KICK & HYPER-SPEED DRUMS + FX ---
    kick_bus = np.zeros((total_samples, 2), dtype=np.float64)
    drum_bus = np.zeros((total_samples, 2), dtype=np.float64)
    fx_bus = np.zeros((total_samples, 2), dtype=np.float64)
    kick_indices = []

    for bar in range(n_bars):
        b0 = bar * 16
        in_dnb = (16 <= bar <= 23)
        if bar in (0, 8, 16, 24):
            place_stereo(fx_bus, crash, int(round(b0 * step_dur * SR)), gain=0.52)
            place_mono(fx_bus, ss.make_sub_drop(130.0, 41.2, 0.68), int(round(b0 * step_dur * SR)), gain=0.66)

        for s in range(16):
            st = b0 + s
            i0 = int(round(st * step_dur * SR))

            if in_dnb:
                if s in (0, 10) or (bar % 2 == 1 and s == 6):
                    place_mono(kick_bus, kick, i0, gain=1.0)
                    kick_indices.append(i0)
                if s in (4, 12):
                    place_mono(drum_bus, snare, i0, gain=0.96)
                    place_stereo(drum_bus, clap, i0, gain=0.62)
                if s in (7, 9, 14, 15):
                    place_mono(drum_bus, ghost, i0, gain=0.48 if s in (7, 15) else 0.38, pan=-0.30 if s % 2 == 1 else 0.30)
            else:
                if s % 4 == 0 and not (bar in (7, 15, 31) and s == 12):
                    place_mono(kick_bus, kick, i0, gain=1.0)
                    kick_indices.append(i0)
                if bar >= 24 and s == 14:
                    place_mono(kick_bus, kick, i0, gain=0.80)
                    kick_indices.append(i0)
                if s in (4, 12):
                    place_mono(drum_bus, snare, i0, gain=0.88, pan=-0.04)
                    place_stereo(drum_bus, clap, i0, gain=0.72)
                if s in (7, 9, 15):
                    place_mono(drum_bus, ghost, i0, gain=0.42, pan=0.28 if s == 9 else -0.28)

            if s % 4 == 2:
                place_mono(drum_bus, ohh, i0, gain=0.64, pan=0.22)
            else:
                place_mono(drum_bus, chh, i0, gain=0.50 if s % 2 == 0 else 0.34, pan=-0.22 if s % 2 == 0 else 0.22)
            if s in (2, 10) and bar >= 8:
                place_mono(drum_bus, anvil, i0, gain=0.28, pan=-0.44 if s == 2 else 0.44)
            if bar in (7, 15, 23, 31) and s >= 12:
                place_mono(drum_bus, snare, i0, gain=0.74 + 0.08 * (s - 12), pan=(s - 13.5) * 0.22)
                if s >= 14:
                    place_mono(drum_bus, tom, i0 + int(0.5 * step_dur * SR), gain=0.80)

    place_stereo(fx_bus, ss.make_riser_sweep(16 * step_dur, 260.0, 9600.0, seed=91),
                 int(round(15 * 16 * step_dur * SR)), gain=0.50)
    place_stereo(fx_bus, ss.make_riser_sweep(16 * step_dur, 280.0, 11400.0, seed=92),
                 int(round(23 * 16 * step_dur * SR)), gain=0.58)

    sc_env = ss.make_sidechain_envelope(kick_indices, total_samples, release_sec=0.112, depth=0.78)

    kick_bus = ss.biquad_peaking(kick_bus, 220.0, -3.5, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 3200.0, 3.2, q=1.0)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-13.8)
    del kick_bus

    drum_bus = parallel_drum_smash(drum_bus, mix=0.44)
    drum_bus = ss.biquad_highshelf(drum_bus, 6400.0, 2.5, q=0.7)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-12.6, rev_send=0.14)
    del drum_bus

    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-18.5, rev_send=0.30)
    del fx_bus

    # --- 2. HYPER-SPEED ROLLING BASS & NEURO REESE ---
    bass_notes = []
    b_pat = [0, 0, 12, 0,  12, 0, 1, 0,  0, 12, 0, 7,  12, 0, 10, 7]
    for bar in range(n_bars):
        if 16 <= bar <= 23:
            continue
        root = roots[bar % 4]
        for s in range(16):
            bass_notes.append((bar * 16 + s, root + b_pat[s], 0.52 if s % 4 == 0 else (0.98 if s % 4 == 2 else 0.85), 0.72))
    bass_st = ss.make_stereo(ss.synth_rolling_bass(
        bass_notes, step_dur, total_samples, cutoff_base=280.0, env_mod=1640.0, sub_mix=0.40, res=0.32, drive=1.88
    ), 0.0)
    bass_st = ss.biquad_peaking(bass_st, 760.0, 2.6, q=0.9)
    route_stem(mix, delay_in, reverb_in, bass_st, target_db=-14.6, sc_env=sc_env, sc_amt=0.84)
    del bass_st

    reese_notes = []
    for bar in range(16, 24):
        r = roots[bar % 4]
        reese_notes.append((bar * 16, r, 0.96, 7.5))
        reese_notes.append((bar * 16 + 8, r + (1 if bar % 2 == 0 else 7), 0.94, 4.0))
        reese_notes.append((bar * 16 + 12, r + 12, 0.90, 3.6))
    reese_st = ss.synth_reese_bass(reese_notes, step_dur, total_samples, cutoff_base=820.0, detune_cents=32.0, drive=2.6)
    route_stem(mix, delay_in, reverb_in, reese_st, target_db=-14.0, sc_env=sc_env, sc_amt=0.72)
    del reese_st

    # --- 3. SCREAMING 156 BPM ACID 303 ---
    acid_notes = []
    a_seq = [
        (0, 0, True, False, 0.9), (2, 12, True, True, 1.0), (3, 13, False, False, 0.8),
        (4, 7, False, False, 0.8), (6, 15, True, True, 1.1), (7, 12, False, False, 0.8),
        (9, 10, True, False, 0.9), (10, 12, False, True, 1.0), (12, 13, True, False, 1.0),
        (14, 15, True, True, 1.0), (15, 19, False, False, 0.8),
    ]
    for bar in range(n_bars):
        r = roots[bar % 4] + 12
        for rel, semi, acc, sld, gate in a_seq:
            acid_notes.append((bar * 16 + rel, r + semi, acc, sld, gate))
    acid_macro = make_macro_curve(total_samples, [(0.0, 0.95), (0.25, 1.38), (0.50, 1.58), (0.75, 1.85), (1.0, 1.12)])
    acid_mono = ss.synth_tb303_acid(
        acid_notes, step_dur, total_samples,
        cutoff_base=520.0, env_mod=3100.0, res=0.78, decay_s=0.12, drive=2.75, cutoff_macro=acid_macro
    )
    sos_a = signal.butter(2, 190.0, btype="high", fs=SR, output="sos")
    acid_st = ss.fx_chorus(ss.make_stereo(signal.sosfilt(sos_a, acid_mono), 0.0), mix=0.35, rate_hz=0.75, depth_ms=2.3)
    route_stem(mix, delay_in, reverb_in, acid_st, target_db=-14.2, sc_env=sc_env, sc_amt=0.45, dly_send=0.24)
    del acid_mono, acid_st, acid_macro

    # --- 4. TRANCE-GATED HYPERSAW CHORD STABS ---
    gate_pat = [1.0, 0.0, 0.85, 0.65,  0.0, 0.92, 0.0, 0.78,  1.0, 0.0, 0.88, 0.0,  0.95, 0.62, 0.85, 0.0]
    stab_chords = [(bar * 16, chords[bar % 4], 0.90 if bar >= 24 else 0.78, 16)
                   for bar in range(n_bars) if (bar < 8 or bar >= 24)]
    stabs_st = synth_gated_stabs(stab_chords, step_dur, total_samples, gate_pat, cutoff_base=2400.0, detune=24.0)
    route_stem(mix, delay_in, reverb_in, stabs_st, target_db=-13.8, sc_env=sc_env, sc_amt=0.64, dly_send=0.36, rev_send=0.40)
    del stabs_st

    # --- 5. BLISTERING FINAL-ROUND BATTLE LEAD ANTHEM ---
    lead_seq = [
        (0, 76, 0.98, 2.0), (2, 79, 0.92, 2.0), (4, 83, 1.00, 3.0), (7, 84, 0.94, 2.0), (9, 83, 0.95, 3.0), (12, 79, 0.92, 3.0),
        (16, 84, 1.00, 3.0), (19, 83, 0.94, 2.0), (21, 81, 0.96, 3.0), (24, 79, 0.94, 2.5), (27, 77, 0.96, 4.0),
        (32, 81, 0.98, 3.0), (35, 84, 0.96, 2.5), (38, 86, 1.00, 3.0), (41, 84, 0.94, 2.5), (44, 81, 0.95, 3.5),
        (48, 83, 1.00, 3.0), (51, 87, 0.98, 2.5), (54, 88, 1.00, 3.5), (58, 87, 0.96, 2.5), (61, 83, 0.95, 2.8),
    ]
    lead_notes = [(b * 16 + r, m + (12 if b == 28 and m <= 79 else 0), v, g)
                  for b in (8, 12, 24, 28) for r, m, v, g in lead_seq]
    lead_st = ss.synth_supersaw_lead(
        lead_notes, step_dur, total_samples,
        detune=25.0, cutoff=5400.0, env_mod=4600.0, res=0.30,
        attack=0.003, release=0.12, glide_ms=15.0, vibrato_hz=6.2, vibrato_cents=11.0
    )
    lead_st = ss.biquad_peaking(lead_st, 3200.0, 2.6, q=0.85)
    route_stem(mix, delay_in, reverb_in, lead_st, target_db=-12.0, sc_env=sc_env, sc_amt=0.28, dly_send=0.52, rev_send=0.34)
    del lead_st

    # --- 6. DOUBLE-TIME CRYSTALLINE ARPEGGIO ---
    arp_notes = [(bar * 16 + s, chords[bar % 4][(s * 3 + bar) % 4] + (12 if s % 2 == 1 else 0),
                  0.80 if s % 4 == 0 else 0.60, 0.55)
                 for bar in range(n_bars) for s in range(16)]
    arp_st = ss.synth_arp_pluck(
        arp_notes, step_dur, total_samples, cutoff_base=1250.0, env_mod=5600.0, decay_s=0.08, fm_amt=0.50, pan_swing=0.80
    )
    route_stem(mix, delay_in, reverb_in, arp_st, target_db=-15.6, sc_env=sc_env, sc_amt=0.42, dly_send=0.42, rev_send=0.22)
    del arp_st

    # --- 7. SPATIAL SENDS & SEAMLESS MASTERING ---
    dly_wet = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.36, damp=0.36, hp_hz=420.0)
    del delay_in
    mix += ss.apply_sidechain(dly_wet, sc_env, amount=0.50) * 0.34
    del dly_wet

    rev_wet = ss.fx_reverb_stereo(reverb_in, rt60=1.85, damp=0.44, predelay_ms=18.0, hp_hz=320.0)
    del reverb_in
    mix += ss.apply_sidechain(rev_wet, sc_env, amount=0.58) * 0.34
    del rev_wet, sc_env

    mastered = ss.master_seamless_loop(
        mix, loop_samples,
        target_rms_db=-9.4, ceiling_db=-2.2, stereo_width=1.24,
        mono_bass_hz=120.0, bright_db=0.5, mid_carve_db=-2.4, sub_boost_db=1.4, pres_db=1.4, glue_thresh_db=-10.0
    )
    del mix
    out_path = os.path.join(AUDIO_DIR, "ost_battle_climax.ogg")
    ss.save_ogg_vorbis(out_path, mastered, quality=0.90)
    ss.analyze_audio(mastered, label="ost_battle_climax (Sovereign Overdrive 156 BPM)")
    del mastered
    gc.collect()
    return out_path


# ==============================================================================
# TRACK 4: "SANCTUARY PULSE" — 132 BPM | A Minor / C Major Lift | 16 Bars (Victory)
# Daft Punk x Lazerhawk x Rayark Cytus x Tekken 6 Stylish Results Groove
# ==============================================================================

def build_ost_victory():
    bpm = 132.0
    n_bars = 16
    tail_bars = 2
    step_dur = 60.0 / bpm / 4.0
    loop_samples = int(round(n_bars * 16 * step_dur * SR))
    total_samples = int(round((n_bars + tail_bars) * 16 * step_dur * SR))

    roots = [45, 41, 43, 40]
    chords = [[57, 60, 64, 71], [53, 57, 60, 64], [55, 59, 62, 64], [52, 55, 59, 62]]

    kick = ss.make_kick_909(root_hz=55.0, punch=1.04, decay_s=0.19, drive=1.45)
    snare = ss.make_snare_industrial(pitch_hz=196.0, decay_s=0.20, crisp=1.12, seed=41)
    clap = ss.make_clap_909(decay_s=0.22, seed=42)
    chh = ss.make_hat_metallic(open_hat=False, decay_s=0.044, pitch_scale=0.98, seed=43)
    ohh = ss.make_hat_metallic(open_hat=True, decay_s=0.26, pitch_scale=0.96, seed=44)
    ghost = ss.make_break_ghost(pitch_hz=265.0, decay_s=0.064, seed=45)
    crash = ss.make_crash_cymbal(decay_s=1.45, seed=46)

    mix = np.zeros((total_samples, 2), dtype=np.float64)
    delay_in = np.zeros((total_samples, 2), dtype=np.float64)
    reverb_in = np.zeros((total_samples, 2), dtype=np.float64)

    kick_bus = np.zeros((total_samples, 2), dtype=np.float64)
    drum_bus = np.zeros((total_samples, 2), dtype=np.float64)
    fx_bus = np.zeros((total_samples, 2), dtype=np.float64)
    kick_indices = []

    for bar in range(n_bars):
        b0 = bar * 16
        if bar in (0, 8):
            place_stereo(fx_bus, crash, int(round(b0 * step_dur * SR)), gain=0.45)
        for s in range(16):
            st = b0 + s
            swing_off = (0.062 * step_dur) if (s % 2 == 1) else 0.0
            i0 = int(round((st * step_dur + swing_off) * SR))
            i0_st = int(round(st * step_dur * SR))

            if s % 4 == 0:
                place_mono(kick_bus, kick, i0_st, gain=0.96)
                kick_indices.append(i0_st)
            if s in (4, 12):
                place_mono(drum_bus, snare, i0_st, gain=0.74, pan=-0.04)
                place_stereo(drum_bus, clap, i0_st, gain=0.72)
            if s % 4 == 2:
                place_mono(drum_bus, ohh, i0, gain=0.58, pan=0.22)
            else:
                place_mono(drum_bus, chh, i0, gain=0.44 if s % 2 == 0 else 0.26, pan=-0.20 if s % 2 == 0 else 0.24)
            if s in (7, 15):
                place_mono(drum_bus, ghost, i0, gain=0.32, pan=-0.28)

    sc_env = ss.make_sidechain_envelope(kick_indices, total_samples, release_sec=0.14, depth=0.68)

    kick_bus = ss.biquad_peaking(kick_bus, 230.0, -3.0, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 2800.0, 2.5, q=1.1)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-14.6)
    del kick_bus

    drum_bus = parallel_drum_smash(drum_bus, mix=0.28)
    drum_bus = ss.biquad_highshelf(drum_bus, 6200.0, 2.2, q=0.7)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-13.8, rev_send=0.18)
    del drum_bus

    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-20.5, rev_send=0.35)
    del fx_bus

    # Funky French-Electro octave bassline
    b_pat = [0, 0, 12, 0,  0, 7, 12, 0,  0, 0, 12, 10,  7, 0, 12, 7]
    bass_notes = [(bar * 16 + s, (roots[bar % 4] - 12) + b_pat[s],
                   0.60 if s % 4 == 0 else (0.96 if s % 4 == 2 else 0.80), 0.80)
                  for bar in range(n_bars) for s in range(16)]
    bass_st = ss.make_stereo(ss.synth_rolling_bass(
        bass_notes, step_dur, total_samples, cutoff_base=260.0, env_mod=1480.0, sub_mix=0.40, res=0.28, drive=1.55
    ), 0.0)
    bass_st = ss.biquad_peaking(bass_st, 720.0, 2.2, q=0.9)
    route_stem(mix, delay_in, reverb_in, bass_st, target_db=-14.8, sc_env=sc_env, sc_amt=0.80)
    del bass_st

    # Lush Warm Polysynth Chords with BBD Ensemble Chorus
    pad_chords = [(bar * 16, chords[bar % 4], 0.82, 15.2) for bar in range(n_bars)]
    pad_st = ss.fx_chorus(ss.synth_gothic_pad(
        pad_chords, step_dur, total_samples, cutoff_base=2050.0, organ_mix=0.18, detune=15.0, attack=0.12, release=0.35
    ), mix=0.50, rate_hz=0.52, depth_ms=3.4)
    route_stem(mix, delay_in, reverb_in, pad_st, target_db=-15.6, sc_env=sc_env, sc_amt=0.82, rev_send=0.48)
    del pad_st

    # Sparkling Cytus-style crystal arpeggio
    arp_notes = [(bar * 16 + s, chords[bar % 4][[0, 1, 2, 3, 2, 1, 3, 2][s % 8]] + (12 if s >= 8 else 0),
                  0.86 if s % 4 == 0 else 0.66, 0.72)
                 for bar in range(n_bars) for s in range(16)]
    arp_st = ss.synth_arp_pluck(
        arp_notes, step_dur, total_samples, cutoff_base=1200.0, env_mod=4800.0, decay_s=0.12, fm_amt=0.45, pan_swing=0.76
    )
    route_stem(mix, delay_in, reverb_in, arp_st, target_db=-15.2, sc_env=sc_env, sc_amt=0.40, dly_send=0.50, rev_send=0.26)
    del arp_st

    # Triumphant Heroic Lead Melody
    lead_phrase = [
        (0, 76, 0.95, 3.5), (4, 79, 0.92, 2.5), (7, 81, 0.98, 4.5), (12, 79, 0.88, 3.0),
        (16, 76, 0.94, 4.0), (20, 72, 0.90, 3.0), (24, 74, 0.95, 4.5), (29, 76, 0.90, 2.5),
        (32, 79, 0.98, 4.5), (37, 81, 0.96, 3.0), (40, 83, 1.00, 4.5), (45, 79, 0.90, 2.5),
        (48, 76, 0.96, 5.5), (54, 74, 0.90, 3.0), (58, 72, 0.94, 5.0),
    ]
    lead_notes = [(b * 16 + r, m, v * (0.86 if b == 4 else 1.0), g)
                  for b in (4, 8, 12) for r, m, v, g in lead_phrase]
    lead_st = ss.synth_supersaw_lead(
        lead_notes, step_dur, total_samples,
        detune=19.0, cutoff=4600.0, env_mod=3800.0, res=0.22,
        attack=0.008, release=0.20, glide_ms=26.0, vibrato_hz=5.2, vibrato_cents=10.0
    )
    lead_st = ss.biquad_peaking(lead_st, 2800.0, 2.4, q=0.9)
    route_stem(mix, delay_in, reverb_in, lead_st, target_db=-12.4, sc_env=sc_env, sc_amt=0.28, dly_send=0.56, rev_send=0.40)
    del lead_st

    bell_notes = [(bar * 16, chords[bar % 4][-1] + 12, 0.72, 4.0) for bar in range(0, n_bars, 2)]
    bell_st = synth_fm_gothic_bell(bell_notes, step_dur, total_samples, decay_s=0.68, mod_ratio=2.0, mod_index=2.2)
    route_stem(mix, delay_in, reverb_in, bell_st, target_db=-17.5, dly_send=0.46, rev_send=0.54)
    del bell_st

    dly_wet = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.38, damp=0.32, hp_hz=350.0)
    del delay_in
    mix += ss.apply_sidechain(dly_wet, sc_env, amount=0.50) * 0.42
    del dly_wet

    rev_wet = ss.fx_reverb_stereo(reverb_in, rt60=2.35, damp=0.36, predelay_ms=26.0, hp_hz=260.0)
    del reverb_in
    mix += ss.apply_sidechain(rev_wet, sc_env, amount=0.60) * 0.42
    del rev_wet, sc_env

    mastered = ss.master_seamless_loop(
        mix, loop_samples,
        target_rms_db=-10.2, ceiling_db=-2.2, stereo_width=1.26,
        mono_bass_hz=112.0, bright_db=0.4, mid_carve_db=-2.4, sub_boost_db=1.2, pres_db=1.2
    )
    del mix
    out_path = os.path.join(AUDIO_DIR, "ost_victory_afterglow.ogg")
    ss.save_ogg_vorbis(out_path, mastered, quality=0.90)
    ss.analyze_audio(mastered, label="ost_victory_afterglow (Sanctuary Pulse 132 BPM)")
    del mastered
    gc.collect()
    return out_path


def main():
    os.makedirs(AUDIO_DIR, exist_ok=True)
    t0 = time.time()
    print("=== Queen's Battleground — AAA Studio OST Mastering Pipeline ===")
    from tools.build_ost_extra import build_all_extra_ost
    paths = [
        build_ost_title(),
        build_ost_battle(),
        build_ost_climax(),
        build_ost_victory(),
    ] + build_all_extra_ost()
    tot_bytes = sum(os.path.getsize(p) for p in paths)
    print(f"\nAll {len(paths)} OST tracks rendered & mastered in {time.time() - t0:.2f}s | "
          f"Total OST footprint: {tot_bytes / (1024 * 1024):.2f} MB ({tot_bytes:,} bytes)")
    for p in paths:
        print(f"  - {os.path.basename(p)}: {os.path.getsize(p) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
