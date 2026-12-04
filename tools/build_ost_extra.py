"""AAA Studio OST Expansion Pack — 5 Distinctive Techno / Trance / Industrial / Breakbeat / Darksynth Tracks.

Generates 5 seamless circular-tail stereo 44.1 kHz OGG Vorbis instrumental tracks in ./data/audio/:
  5. ost_battle_neon_guillotine.ogg  — "Neon Guillotine"   (146 BPM | Cm | Payday 2 Acid Rave Techno)
  6. ost_battle_iron_reckoning.ogg   — "Iron Reckoning"    (152 BPM | B Phryg | Quake 3 Industrial Cyber-Metal)
  7. ost_battle_glacial_velocity.ogg — "Glacial Velocity"  (150 BPM | G#m | Tekken 6 x Psy-Trance x Cytus)
  8. ost_battle_crimson_protocol.ogg — "Crimson Protocol"  (160 BPM | Fm | Klepacki x Neuro-Breakbeat Techno)
  9. ost_battle_obsidian_motorway.ogg— "Obsidian Motorway" (138 BPM | Am | Lazerhawk x Daft Punk Gothic Darksynth)

Run standalone or via tools/build_ost.py:
    python3 tools/build_ost_extra.py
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
from tools.build_ost import (
    place_mono,
    place_stereo,
    synth_fm_gothic_bell,
    synth_gated_stabs,
    make_tom_fill,
    make_macro_curve,
    parallel_drum_smash,
    route_stem,
)

SR = ss.SR
AUDIO_DIR = os.path.join(BASE_DIR, "data", "audio")
OST_VORBIS_Q = 0.90  # ~92 kbps transparent VBR stereo 44.1 kHz -> ultra-lean & studio crisp


# ==============================================================================
# TRACK 5: "NEON GUILLOTINE" — 146 BPM | C Minor | 24 Bars (~39.45s)
# PayDay 2 Beta Assault x Daft Punk x Screaming TB-303 Acid Rave Techno
# ==============================================================================

def build_ost_neon_guillotine():
    bpm = 146.0
    n_bars = 24
    tail_bars = 2
    step_dur = 60.0 / bpm / 4.0
    loop_samples = int(round(n_bars * 16 * step_dur * SR))
    total_samples = int(round((n_bars + tail_bars) * 16 * step_dur * SR))

    # Progression: Cm -> Ab -> Fm -> G7b9 (classic urgent minor techno tension)
    roots = [36, 36, 32, 31]  # C2, C2, Ab1, G1
    chords = [
        [48, 51, 55, 60],  # Cm
        [48, 51, 55, 58],  # Cm7
        [44, 48, 51, 56],  # Abmaj
        [43, 47, 50, 56],  # G7b9
    ]

    kick = ss.make_kick_hard_techno(root_hz=49.0, punch=1.22, decay_s=0.22, grit=2.1)
    snare = ss.make_snare_industrial(pitch_hz=206.0, decay_s=0.19, crisp=1.20, seed=501)
    clap = ss.make_clap_909(decay_s=0.20, seed=502)
    chh = ss.make_hat_metallic(open_hat=False, decay_s=0.040, pitch_scale=1.08, seed=503)
    ohh = ss.make_hat_metallic(open_hat=True, decay_s=0.22, pitch_scale=1.04, seed=504)
    ghost = ss.make_break_ghost(pitch_hz=275.0, decay_s=0.062, seed=505)
    zap = ss.make_laser_zap(start_hz=2100.0, end_hz=120.0, decay_s=0.12)
    crash = ss.make_crash_cymbal(decay_s=1.35, seed=506)
    tom_hi = make_tom_fill(185.0, 88.0, 0.14)
    tom_lo = make_tom_fill(132.0, 56.0, 0.16)
    riser_4 = ss.make_riser_sweep(4 * 4 * step_dur, start_hz=280.0, end_hz=9600.0, seed=507)
    sub_drop = ss.make_sub_drop(125.0, 32.7, 0.72)

    mix = np.zeros((total_samples, 2), dtype=np.float64)
    delay_in = np.zeros((total_samples, 2), dtype=np.float64)
    reverb_in = np.zeros((total_samples, 2), dtype=np.float64)
    kick_bus = np.zeros((total_samples, 2), dtype=np.float64)
    drum_bus = np.zeros((total_samples, 2), dtype=np.float64)
    fx_bus = np.zeros((total_samples, 2), dtype=np.float64)
    kick_indices = []

    for bar in range(n_bars):
        # Sections: 0-7 Acid Assault Intro, 8-15 Full Rave Drop, 16-19 Tension Filter Break, 20-23 Overdrive Climax
        in_break = (16 <= bar <= 18)
        in_build = (bar == 19)
        intense = (8 <= bar <= 15) or (bar >= 20)

        if bar in (0, 8, 20):
            place_stereo(fx_bus, crash, int(round(bar * 16 * step_dur * SR)), gain=0.72)
            place_mono(fx_bus, sub_drop, int(round(bar * 16 * step_dur * SR)), gain=0.78)
        if bar == 16:
            place_stereo(fx_bus, riser_4, int(round(bar * 16 * step_dur * SR)), gain=0.75)

        for s in range(16):
            st = bar * 16 + s
            i0 = int(round(st * step_dur * SR))

            if in_break:
                # Half-time suspense pulse
                if s in (0, 10):
                    place_mono(kick_bus, kick, i0, gain=0.82)
                    kick_indices.append(i0)
                if s % 2 == 0:
                    place_mono(drum_bus, chh, i0, gain=0.35, pan=-0.22 if s % 4 == 0 else 0.22)
                if s == 8:
                    place_stereo(drum_bus, clap, i0, gain=0.68)
                continue

            if in_build:
                # Payday 2 rapid snare-roll build into final climax
                roll_div = 2 if s < 8 else 1
                if s % roll_div == 0:
                    g = 0.45 + 0.52 * (s / 15.0)
                    place_mono(drum_bus, snare, i0, gain=g, pan=0.14 * math.sin(s))
                if s % 4 == 0:
                    place_mono(kick_bus, kick, i0, gain=0.90)
                    kick_indices.append(i0)
                continue

            # Main Assault 4-on-the-floor + syncopated rave kick pickup
            if s % 4 == 0 or (intense and bar % 2 == 1 and s == 14):
                place_mono(kick_bus, kick, i0, gain=1.0 if s % 4 == 0 else 0.72)
                kick_indices.append(i0)

            # Snare + 909 Clap on 2 & 4
            if s in (4, 12):
                place_mono(drum_bus, snare, i0, gain=0.92, pan=-0.04)
                place_stereo(drum_bus, clap, i0, gain=0.84)
            # Breakbeat ghost snare syncopation
            if s in (7, 9, 15) and (intense or bar >= 4):
                place_mono(drum_bus, ghost, i0, gain=0.52 if s == 7 else 0.42, pan=-0.26 if s == 7 else 0.28)
            # 16th metallic hat propulsion
            if s % 4 == 2:
                place_mono(drum_bus, ohh, i0, gain=0.72, pan=0.22)
            else:
                place_mono(drum_bus, chh, i0, gain=0.52 if s % 2 == 0 else 0.30, pan=-0.20 if s % 2 == 0 else 0.24)
            # Acid laser percussion zaps
            if intense and ((bar % 2 == 0 and s == 6) or (bar % 2 == 1 and s == 11)):
                place_mono(drum_bus, zap, i0, gain=0.56, pan=-0.48 if s == 6 else 0.48)
            # End-of-phrase tom turnaround
            if bar in (7, 15, 23) and s in (12, 13, 14, 15):
                place_mono(drum_bus, tom_hi if s < 14 else tom_lo, i0, gain=0.74, pan=-0.35 + 0.24 * (s - 12))

    sc_env = ss.make_sidechain_envelope(kick_indices, total_samples, release_sec=0.125, depth=0.74)

    kick_bus = ss.biquad_peaking(kick_bus, 240.0, -3.2, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 3100.0, 2.8, q=1.0)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-13.8)
    del kick_bus

    drum_bus = parallel_drum_smash(drum_bus, mix=0.36)
    drum_bus = ss.biquad_highshelf(drum_bus, 6800.0, 2.4, q=0.7)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-13.2, rev_send=0.16)
    del drum_bus

    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-19.0, rev_send=0.35)
    del fx_bus

    # 1. Foundation Rolling Sub-Bass (locks low-end while 303 screams above)
    b_pat = [0, 0, 12, 0,  0, 3, 0, 7,  0, 0, 12, 0,  10, 7, 3, 0]
    bass_notes = [(bar * 16 + s, roots[bar % 4] + (b_pat[s] if s % 4 != 0 else 0),
                   0.62 if s % 4 == 0 else 0.94, 0.78)
                  for bar in range(n_bars) if not (16 <= bar <= 18) for s in range(16)]
    bass_st = ss.make_stereo(ss.synth_rolling_bass(
        bass_notes, step_dur, total_samples, cutoff_base=220.0, env_mod=1180.0, sub_mix=0.62, res=0.24, drive=1.55
    ), 0.0)
    route_stem(mix, delay_in, reverb_in, bass_st, target_db=-14.2, sc_env=sc_env, sc_amt=0.84)
    del bass_st

    # 2. Signature Screaming TB-303 Acid Line (16-step hypnotic motif with slides & accents!)
    acid_motif = [
        (0, 0, True, False, 0.85), (2, 12, False, True, 0.95), (3, 15, True, False, 0.75),
        (5, 12, False, False, 0.75), (6, 10, True, True, 1.10), (8, 7, False, False, 0.80),
        (10, 12, True, True, 0.95), (11, 13, True, False, 0.75), (13, 12, False, True, 0.85),
        (14, 7, True, False, 0.90), (15, 3, False, True, 0.80),
    ]
    acid_notes = []
    for bar in range(n_bars):
        r = roots[bar % 4] + 12
        for st_r, semi, acc, sld, gt in acid_motif:
            if bar == 19 and st_r >= 12:
                continue
            acid_notes.append((bar * 16 + st_r, r + semi, acc, sld, gt))
    acid_macro = make_macro_curve(total_samples, [
        (0.0, 0.78), (0.30, 1.38), (0.34, 1.48), (0.65, 1.65),
        (0.68, 0.65), (0.82, 1.85), (0.85, 1.95), (1.0, 1.72),
    ])
    acid_mono = ss.synth_tb303_acid(
        acid_notes, step_dur, total_samples,
        cutoff_base=390.0, env_mod=2950.0, res=0.76, decay_s=0.14, drive=2.45,
        waveform="saw", cutoff_macro=acid_macro
    )
    acid_st = ss.fx_chorus(ss.make_stereo(acid_mono, 0.08), mix=0.32, rate_hz=0.72, depth_ms=2.2)
    acid_st = ss.biquad_peaking(acid_st, 1650.0, 2.5, q=1.0)
    route_stem(mix, delay_in, reverb_in, acid_st, target_db=-12.8, sc_env=sc_env, sc_amt=0.58, dly_send=0.46, rev_send=0.22)
    del acid_mono, acid_st, acid_macro

    # 3. Alpha Juno Rave Hoover Stabs (punchy syncopated rave hooks)
    hoover_notes = []
    for bar in range(n_bars):
        if 16 <= bar <= 18:
            continue
        r = roots[bar % 4] + 12
        hoover_notes.append((bar * 16 + 0, r, 0.92, 2.2))
        hoover_notes.append((bar * 16 + 6, r + 3, 0.88, 1.8))
        hoover_notes.append((bar * 16 + 10, r + 7, 0.96, 2.4))
        if bar % 2 == 1:
            hoover_notes.append((bar * 16 + 14, r + 10, 0.86, 1.5))
    hoover_st = ss.synth_hoover_stab(hoover_notes, step_dur, total_samples, cutoff_base=1850.0, pitch_env_semi=7.0, detune_cents=32.0, drive=2.2)
    route_stem(mix, delay_in, reverb_in, hoover_st, target_db=-14.5, sc_env=sc_env, sc_amt=0.68, dly_send=0.32, rev_send=0.34)
    del hoover_st

    # 4. Trance-Gated Hypersaw Rave Pads
    gate_pat = [1.0, 0.0, 0.85, 0.0,  1.0, 0.65, 0.0, 0.90,  1.0, 0.0, 0.85, 0.6,  0.0, 0.95, 0.70, 0.0]
    pad_chords = [(bar * 16, chords[bar % 4], 0.86, 15.6) for bar in range(n_bars)]
    pad_st = ss.synth_gothic_pad(pad_chords, step_dur, total_samples, cutoff_base=2400.0, organ_mix=0.18, detune=20.0, attack=0.05, release=0.22)
    pad_st = ss.fx_trance_gate(pad_st, step_dur, gate_pat, smooth_ms=4.0, depth=0.88)
    route_stem(mix, delay_in, reverb_in, pad_st, target_db=-15.4, sc_env=sc_env, sc_amt=0.72, rev_send=0.44)
    del pad_st

    # 5. High-Octave Assault Acid-Synth Lead Hook (Bars 8-15 & 20-23)
    lead_phrase = [
        (0, 72, 0.98, 2.5), (3, 75, 0.94, 2.0), (6, 79, 1.00, 3.0), (10, 78, 0.92, 2.0), (12, 75, 0.95, 3.0),
        (16, 72, 0.96, 2.5), (19, 75, 0.92, 2.0), (22, 84, 1.00, 3.5), (26, 82, 0.94, 2.0), (29, 79, 0.94, 2.5),
        (32, 80, 0.98, 3.0), (36, 79, 0.94, 2.5), (40, 75, 0.96, 3.5), (44, 72, 0.92, 3.0),
        (48, 74, 0.98, 2.5), (51, 79, 0.96, 2.5), (54, 83, 1.00, 4.0), (59, 79, 0.95, 3.5),
    ]
    lead_notes = [(b * 16 + r, m, v, g) for b in (8, 12, 20) for r, m, v, g in lead_phrase]
    lead_st = ss.synth_supersaw_lead(
        lead_notes, step_dur, total_samples,
        detune=22.0, cutoff=4600.0, env_mod=4200.0, res=0.28,
        attack=0.004, release=0.14, glide_ms=18.0, vibrato_hz=5.8, vibrato_cents=9.0
    )
    lead_st = ss.biquad_peaking(lead_st, 3100.0, 2.6, q=0.9)
    route_stem(mix, delay_in, reverb_in, lead_st, target_db=-12.2, sc_env=sc_env, sc_amt=0.30, dly_send=0.52, rev_send=0.32)
    del lead_st

    dly_wet = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.40, damp=0.34, hp_hz=360.0)
    del delay_in
    mix += ss.apply_sidechain(dly_wet, sc_env, amount=0.52) * 0.42
    del dly_wet

    rev_wet = ss.fx_reverb_stereo(reverb_in, rt60=2.05, damp=0.40, predelay_ms=20.0, hp_hz=300.0)
    del reverb_in
    mix += ss.apply_sidechain(rev_wet, sc_env, amount=0.60) * 0.36
    del rev_wet, sc_env

    mastered = ss.master_seamless_loop(
        mix, loop_samples,
        target_rms_db=-9.7, ceiling_db=-2.2, stereo_width=1.34,
        mono_bass_hz=112.0, bright_db=1.0, mid_carve_db=-2.0, sub_boost_db=0.8, pres_db=2.0
    )
    del mix
    out_path = os.path.join(AUDIO_DIR, "ost_battle_neon_guillotine.ogg")
    ss.save_ogg_vorbis(out_path, mastered, quality=OST_VORBIS_Q)
    ss.analyze_audio(mastered, label="ost_battle_neon_guillotine (Neon Guillotine 146 BPM)")
    del mastered
    gc.collect()
    return out_path


# ==============================================================================
# TRACK 6: "IRON RECKONING" — 152 BPM | B Phrygian / Locrian | 24 Bars (~37.89s)
# Quake 3 Arena (Sonic Mayhem / Frontline Assembly) Industrial Cyber-Metal Techno
# ==============================================================================

def build_ost_iron_reckoning():
    bpm = 152.0
    n_bars = 24
    tail_bars = 2
    step_dur = 60.0 / bpm / 4.0
    loop_samples = int(round(n_bars * 16 * step_dur * SR))
    total_samples = int(round((n_bars + tail_bars) * 16 * step_dur * SR))

    # B Phrygian menacing industrial roots: B1, C2, D2, A1 / F#1
    roots = [35, 36, 35, 33]
    chords = [
        [47, 50, 54, 59],  # Bm
        [48, 52, 55, 60],  # C (Phrygian bII clash!)
        [47, 50, 54, 57],  # Bm7
        [45, 48, 52, 57],  # Am
    ]

    kick = ss.make_kick_hard_techno(root_hz=46.25, punch=1.30, decay_s=0.20, grit=2.55)
    snare = ss.make_snare_industrial(pitch_hz=186.0, decay_s=0.22, crisp=1.25, seed=601)
    ghost = ss.make_break_ghost(pitch_hz=250.0, decay_s=0.068, seed=602)
    chh = ss.make_hat_metallic(open_hat=False, decay_s=0.038, pitch_scale=0.92, seed=603)
    ohh = ss.make_hat_metallic(open_hat=True, decay_s=0.24, pitch_scale=0.95, seed=604)
    anvil = ss.make_anvil_clang(base_hz=494.0, decay_s=0.30, seed=605)
    metal = ss.make_metallic_perc(base_hz=370.0, decay_s=0.15, seed=606)
    crash = ss.make_crash_cymbal(decay_s=1.40, seed=607)
    riser = ss.make_riser_sweep(4 * 4 * step_dur, start_hz=210.0, end_hz=8800.0, seed=608)
    sub_drop = ss.make_sub_drop(120.0, 30.9, 0.78)

    mix = np.zeros((total_samples, 2), dtype=np.float64)
    delay_in = np.zeros((total_samples, 2), dtype=np.float64)
    reverb_in = np.zeros((total_samples, 2), dtype=np.float64)
    kick_bus = np.zeros((total_samples, 2), dtype=np.float64)
    drum_bus = np.zeros((total_samples, 2), dtype=np.float64)
    fx_bus = np.zeros((total_samples, 2), dtype=np.float64)
    kick_indices = []

    for bar in range(n_bars):
        # 0-3 Industrial Stomp Intro, 4-11 Cyber-Metal Riff Assault, 12-15 Gothic Cathedral Break, 16-23 Double-Kick Overdrive
        in_break = (12 <= bar <= 14)
        in_build = (bar == 15)
        double_kick = (bar >= 16)

        if bar in (0, 4, 16):
            place_stereo(fx_bus, crash, int(round(bar * 16 * step_dur * SR)), gain=0.76)
            place_mono(fx_bus, sub_drop, int(round(bar * 16 * step_dur * SR)), gain=0.82)
        if bar == 12:
            place_stereo(fx_bus, riser, int(round(bar * 16 * step_dur * SR)), gain=0.74)

        for s in range(16):
            st = bar * 16 + s
            i0 = int(round(st * step_dur * SR))

            if in_break:
                if s in (0, 6, 10):
                    place_mono(kick_bus, kick, i0, gain=0.88)
                    kick_indices.append(i0)
                if s == 8:
                    place_stereo(drum_bus, anvil, i0, gain=0.78)
                if s % 4 == 2:
                    place_mono(drum_bus, chh, i0, gain=0.40, pan=0.25)
                continue

            if in_build:
                if s % 2 == 0 or s >= 12:
                    g = 0.50 + 0.48 * (s / 15.0)
                    place_mono(drum_bus, snare, i0, gain=g)
                    if s % 4 == 0:
                        place_stereo(drum_bus, anvil, i0, gain=0.65)
                if s % 4 == 0:
                    place_mono(kick_bus, kick, i0, gain=0.92)
                    kick_indices.append(i0)
                continue

            # Driving Industrial Stomp / Syncopated Cyber-Metal Kick
            k_pat = (0, 2, 4, 8, 10, 12, 14) if (double_kick and bar % 2 == 1) else (0, 4, 6, 8, 12, 14)
            if s in k_pat:
                place_mono(kick_bus, kick, i0, gain=1.0 if s % 4 == 0 else 0.78)
                kick_indices.append(i0)

            # Massive Industrial Snare + Forged Anvil Clangs
            if s in (4, 12):
                place_mono(drum_bus, snare, i0, gain=0.98, pan=-0.04)
            if (bar % 2 == 0 and s == 12) or (bar % 2 == 1 and s in (4, 14)):
                place_stereo(drum_bus, anvil, i0, gain=0.68)
            if s in (3, 7, 11, 15):
                place_mono(drum_bus, metal if s in (3, 11) else ghost, i0, gain=0.44, pan=-0.42 if s < 8 else 0.42)
            if s % 4 == 2:
                place_mono(drum_bus, ohh, i0, gain=0.66, pan=0.28)
            elif s % 2 == 0:
                place_mono(drum_bus, chh, i0, gain=0.46, pan=-0.24)

    sc_env = ss.make_sidechain_envelope(kick_indices, total_samples, release_sec=0.11, depth=0.68)

    kick_bus = ss.biquad_peaking(kick_bus, 220.0, -3.5, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 2900.0, 3.0, q=1.0)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-13.8)
    del kick_bus

    drum_bus = parallel_drum_smash(drum_bus, mix=0.40)
    drum_bus = ss.biquad_peaking(drum_bus, 4400.0, 2.2, q=0.9)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-13.0, rev_send=0.18)
    del drum_bus

    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-18.8, rev_send=0.35)
    del fx_bus

    # 1. Growling Industrial Reese Bass (subterranean Quake 3 engine drone)
    reese_notes = []
    for bar in range(n_bars):
        r = roots[bar % 4]
        reese_notes.append((bar * 16 + 0, r, 0.96, 7.5))
        reese_notes.append((bar * 16 + 8, r + (1 if bar % 4 == 0 else 0), 0.92, 5.5))
        reese_notes.append((bar * 16 + 14, r + 3, 0.90, 1.8))
    reese_st = ss.synth_reese_bass(reese_notes, step_dur, total_samples, cutoff_base=740.0, detune_cents=32.0, drive=2.6)
    reese_st = ss.fx_industrial_crush(reese_st, drive=1.75, fold=0.18, mix=0.32)
    route_stem(mix, delay_in, reverb_in, reese_st, target_db=-14.2, sc_env=sc_env, sc_amt=0.78)
    del reese_st

    # 2. Crushed FM Cyber-Metal Power-Chord Riff (Sonic Mayhem style relentless chug!)
    riff_pat = [
        (0, 0, 1.0, 1.7), (2, 0, 0.85, 0.8), (3, 1, 0.95, 1.5), (6, 0, 0.90, 1.6),
        (8, 0, 1.0, 1.7), (10, 3, 0.92, 1.5), (12, 1, 0.96, 1.8), (14, 6, 0.94, 1.6),
    ]
    riff_notes = []
    for bar in range(n_bars):
        if 12 <= bar <= 14:
            continue
        base = roots[bar % 4] + 12
        for st_r, semi, vel, gt in riff_pat:
            riff_notes.append((bar * 16 + st_r, base + semi, vel * (0.86 if bar < 4 else 1.0), gt))
    riff_st = ss.synth_cyber_metal_riff(riff_notes, step_dur, total_samples, cutoff_base=2450.0, drive=5.4, fm_grit=1.45, stereo_width=0.94)
    riff_st = ss.biquad_peaking(riff_st, 2200.0, 2.4, q=0.9)
    route_stem(mix, delay_in, reverb_in, riff_st, target_db=-12.6, sc_env=sc_env, sc_amt=0.48, rev_send=0.22)
    del riff_st

    # 3. Gothic Cathedral Pipe-Organ & String Choir (soars in break & climax)
    choir_chords = [(bar * 16, chords[bar % 4], 0.92 if (12 <= bar <= 15 or bar >= 16) else 0.58, 15.4) for bar in range(n_bars)]
    choir_st = ss.synth_cathedral_choir(choir_chords, step_dur, total_samples, cutoff_base=2100.0, attack=0.10, release=0.28)
    route_stem(mix, delay_in, reverb_in, choir_st, target_db=-14.8, sc_env=sc_env, sc_amt=0.62, rev_send=0.46)
    del choir_st

    # 4. Piercing Cyber-Clav / Gothic FM Arpeggio Counter-Motif
    arp_pat = [0, 7, 12, 13, 12, 7, 10, 7,  0, 7, 15, 13, 12, 10, 7, 3]
    clav_notes = [(bar * 16 + s, roots[bar % 4] + 24 + arp_pat[s], 0.88 if s % 4 == 0 else 0.68, 0.75)
                  for bar in range(4, n_bars) for s in range(16)]
    clav_st = ss.synth_gothic_clav(clav_notes, step_dur, total_samples, bright=1.18, pan_spread=0.68)
    route_stem(mix, delay_in, reverb_in, clav_st, target_db=-15.2, sc_env=sc_env, sc_amt=0.32, dly_send=0.48, rev_send=0.26)
    del clav_st

    # 5. Screaming Industrial Lead Solo (Bars 8-11 & 16-23)
    lead_phrase = [
        (0, 71, 0.98, 3.0), (4, 72, 0.96, 2.5), (7, 74, 1.00, 4.0), (12, 72, 0.94, 3.0),
        (16, 71, 0.98, 2.5), (19, 69, 0.94, 2.5), (22, 66, 0.96, 4.5), (28, 71, 0.92, 3.0),
        (32, 78, 1.00, 3.5), (36, 76, 0.96, 2.5), (39, 74, 0.98, 4.0), (44, 72, 0.94, 3.0),
        (48, 71, 0.98, 3.0), (52, 72, 0.96, 2.5), (56, 77, 1.00, 4.5), (61, 74, 0.94, 2.5),
    ]
    lead_notes = [(b * 16 + r, m, v, g) for b in (8, 16, 20) for r, m, v, g in lead_phrase if (b * 16 + r) < n_bars * 16]
    lead_st = ss.synth_supersaw_lead(
        lead_notes, step_dur, total_samples,
        detune=24.0, cutoff=4400.0, env_mod=4000.0, res=0.32,
        attack=0.004, release=0.14, glide_ms=16.0, vibrato_hz=6.0, vibrato_cents=10.0
    )
    lead_st = ss.fx_industrial_crush(lead_st, drive=1.55, fold=0.14, mix=0.25)
    route_stem(mix, delay_in, reverb_in, lead_st, target_db=-12.4, sc_env=sc_env, sc_amt=0.28, dly_send=0.46, rev_send=0.34)
    del lead_st

    dly_wet = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.38, damp=0.36, hp_hz=380.0)
    del delay_in
    mix += ss.apply_sidechain(dly_wet, sc_env, amount=0.48) * 0.40
    del dly_wet

    rev_wet = ss.fx_reverb_stereo(reverb_in, rt60=2.25, damp=0.42, predelay_ms=22.0, hp_hz=300.0)
    del reverb_in
    mix += ss.apply_sidechain(rev_wet, sc_env, amount=0.56) * 0.36
    del rev_wet, sc_env

    mastered = ss.master_seamless_loop(
        mix, loop_samples,
        target_rms_db=-9.6, ceiling_db=-2.2, stereo_width=1.32,
        mono_bass_hz=115.0, bright_db=2.2, mid_carve_db=-2.0, sub_boost_db=0.9, pres_db=2.2
    )
    del mix
    out_path = os.path.join(AUDIO_DIR, "ost_battle_iron_reckoning.ogg")
    ss.save_ogg_vorbis(out_path, mastered, quality=OST_VORBIS_Q)
    ss.analyze_audio(mastered, label="ost_battle_iron_reckoning (Iron Reckoning 152 BPM)")
    del mastered
    gc.collect()
    return out_path


# ==============================================================================
# TRACK 7: "GLACIAL VELOCITY" — 150 BPM | G# Minor | 24 Bars (~38.40s)
# Tekken 6 "Synthetic Pulse" x Dark Uplifting Psy-Trance x Cytus Electro
# ==============================================================================

def build_ost_glacial_velocity():
    bpm = 150.0
    n_bars = 24
    tail_bars = 2
    step_dur = 60.0 / bpm / 4.0
    loop_samples = int(round(n_bars * 16 * step_dur * SR))
    total_samples = int(round((n_bars + tail_bars) * 16 * step_dur * SR))

    # G#m -> Emaj7 -> C#m7 -> D#7 (lush Japanese arcade dark-trance progression)
    roots = [44, 40, 37, 39]  # G#2, E2, C#2, D#2 (bass plays octave down)
    chords = [
        [56, 59, 63, 68],  # G#m
        [52, 56, 59, 63],  # Emaj7
        [49, 52, 56, 59],  # C#m7
        [51, 55, 58, 63],  # D#7
    ]

    kick = ss.make_kick_psy(root_hz=51.91, decay_s=0.138)
    snare = ss.make_snare_industrial(pitch_hz=222.0, decay_s=0.17, crisp=1.22, seed=701)
    clap = ss.make_clap_909(decay_s=0.19, seed=702)
    chh = ss.make_hat_metallic(open_hat=False, decay_s=0.036, pitch_scale=1.18, seed=703)
    ohh = ss.make_hat_metallic(open_hat=True, decay_s=0.20, pitch_scale=1.12, seed=704)
    zap = ss.make_laser_zap(start_hz=2600.0, end_hz=155.0, decay_s=0.11)
    crash = ss.make_crash_cymbal(decay_s=1.45, seed=705)
    riser = ss.make_riser_sweep(4 * 4 * step_dur, start_hz=320.0, end_hz=11200.0, seed=706)
    sub_drop = ss.make_sub_drop(130.0, 38.9, 0.65)

    mix = np.zeros((total_samples, 2), dtype=np.float64)
    delay_in = np.zeros((total_samples, 2), dtype=np.float64)
    reverb_in = np.zeros((total_samples, 2), dtype=np.float64)
    kick_bus = np.zeros((total_samples, 2), dtype=np.float64)
    drum_bus = np.zeros((total_samples, 2), dtype=np.float64)
    fx_bus = np.zeros((total_samples, 2), dtype=np.float64)
    kick_indices = []

    for bar in range(n_bars):
        # 0-7 Psy-Trance Rolling Hook, 8-15 Anthem Supersaw Drop, 16-19 Crystal Breakdown & Build, 20-23 Euphoric Climax
        in_break = (16 <= bar <= 18)
        in_build = (bar == 19)
        climax = (8 <= bar <= 15) or (bar >= 20)

        if bar in (0, 8, 20):
            place_stereo(fx_bus, crash, int(round(bar * 16 * step_dur * SR)), gain=0.72)
            place_mono(fx_bus, sub_drop, int(round(bar * 16 * step_dur * SR)), gain=0.72)
        if bar == 16:
            place_stereo(fx_bus, riser, int(round(bar * 16 * step_dur * SR)), gain=0.72)

        for s in range(16):
            st = bar * 16 + s
            i0 = int(round(st * step_dur * SR))

            if in_break:
                if s % 4 == 2:
                    place_mono(drum_bus, chh, i0, gain=0.34, pan=0.30 if s < 8 else -0.30)
                continue
            if in_build:
                div = 2 if s < 8 else 1
                if s % div == 0:
                    place_mono(drum_bus, snare, i0, gain=0.40 + 0.55 * (s / 15.0))
                if s % 4 == 0:
                    place_mono(kick_bus, kick, i0, gain=0.88)
                    kick_indices.append(i0)
                continue

            if s % 4 == 0:
                place_mono(kick_bus, kick, i0, gain=1.0)
                kick_indices.append(i0)
            if s in (4, 12):
                place_mono(drum_bus, snare, i0, gain=0.84, pan=-0.04)
                place_stereo(drum_bus, clap, i0, gain=0.78)
            if s % 4 == 2:
                place_mono(drum_bus, ohh, i0, gain=0.68, pan=0.22)
            else:
                # Crisp psy-trance 16th hat groove
                place_mono(drum_bus, chh, i0, gain=0.48 if s % 2 == 1 else 0.30, pan=-0.26 if s % 2 == 0 else 0.26)
            if climax and bar % 2 == 1 and s in (7, 15):
                place_mono(drum_bus, zap, i0, gain=0.48, pan=-0.52 if s == 7 else 0.52)

    sc_env = ss.make_sidechain_envelope(kick_indices, total_samples, release_sec=0.105, depth=0.64)

    kick_bus = ss.biquad_peaking(kick_bus, 260.0, -2.5, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 3600.0, 2.2, q=1.1)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-13.8)
    del kick_bus

    drum_bus = parallel_drum_smash(drum_bus, mix=0.30)
    drum_bus = ss.biquad_highshelf(drum_bus, 7200.0, 2.4, q=0.7)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-13.6, rev_send=0.18)
    del drum_bus

    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-19.2, rev_send=0.38)
    del fx_bus

    # 1. Phase-Locked 16th-Note Rolling Psy-Trance K-B-B-B Bassline!
    psy_notes = []
    for bar in range(n_bars):
        if 16 <= bar <= 18:
            continue
        r = roots[bar % 4] - 12
        for s in range(16):
            if s % 4 == 0:
                continue  # Leave surgical room for the laser psy kick!
            vel = 0.72 if s % 4 == 1 else (0.98 if s % 4 == 2 else 0.86)
            oct_jump = 12 if (s == 15 and bar % 2 == 1) else 0
            psy_notes.append((bar * 16 + s, r + oct_jump, vel, 0.82))
    psy_macro = make_macro_curve(total_samples, [
        (0.0, 0.85), (0.33, 1.32), (0.66, 1.42), (0.83, 1.15), (0.85, 1.50), (1.0, 1.38)
    ])
    psy_st = ss.make_stereo(ss.synth_psy_bass(
        psy_notes, step_dur, total_samples, cutoff_base=195.0, env_mod=2650.0, decay_s=0.040, sub_mix=0.52, res=0.28, drive=1.6, cutoff_macro=psy_macro
    ), 0.0)
    route_stem(mix, delay_in, reverb_in, psy_st, target_db=-13.8)
    del psy_st, psy_macro

    # 2. Shimmering Cytus / Ice-Crystal 16th Arpeggio
    arp_idx = [0, 1, 2, 3, 2, 1, 3, 2,  0, 2, 3, 1, 3, 2, 1, 2]
    arp_notes = [(bar * 16 + s, chords[bar % 4][arp_idx[s]] + (12 if s % 4 == 3 else 0),
                  0.92 if s % 4 == 0 else 0.72, 0.74)
                 for bar in range(n_bars) for s in range(16)]
    arp_macro = make_macro_curve(total_samples, [
        (0.0, 0.72), (0.33, 1.35), (0.66, 1.45), (0.70, 0.90), (0.84, 1.65), (1.0, 1.40)
    ])
    arp_st = ss.synth_arp_pluck(
        arp_notes, step_dur, total_samples, cutoff_base=1150.0, env_mod=5400.0, decay_s=0.105, fm_amt=0.50, pan_swing=0.80, cutoff_macro=arp_macro
    )
    route_stem(mix, delay_in, reverb_in, arp_st, target_db=-14.2, sc_env=sc_env, sc_amt=0.44, dly_send=0.54, rev_send=0.30)
    del arp_st, arp_macro

    # 3. Trance-Gated Glacial Hypersaw Stabs
    gate_pat = [1.0, 0.75, 0.0, 0.95,  0.0, 0.85, 0.70, 0.0,  1.0, 0.0, 0.90, 0.75,  0.0, 1.0, 0.0, 0.80]
    stab_chords = [(bar * 16, chords[bar % 4], 0.86, 16) for bar in range(n_bars)]
    stab_st = synth_gated_stabs(stab_chords, step_dur, total_samples, gate_pat, cutoff_base=2450.0, detune=24.0)
    route_stem(mix, delay_in, reverb_in, stab_st, target_db=-14.8, sc_env=sc_env, sc_amt=0.66, dly_send=0.34, rev_send=0.40)
    del stab_st

    # 4. Crystalline FM Ice-Bell Counter-Hook
    bell_notes = [(bar * 16 + s, chords[bar % 4][i % 4] + 12, 0.78, 3.0)
                  for bar in range(n_bars) for i, s in enumerate((0, 6, 10, 14)) if (bar >= 16 or bar % 2 == 0)]
    bell_st = synth_fm_gothic_bell(bell_notes, step_dur, total_samples, decay_s=0.48, mod_ratio=2.414, mod_index=2.8, pan_spread=0.68)
    route_stem(mix, delay_in, reverb_in, bell_st, target_db=-16.4, dly_send=0.48, rev_send=0.48)
    del bell_st

    # 5. Soaring Tekken 6 "Synthetic Pulse" JP-8000 Supersaw Anthem Lead (Bars 8-15 & 20-23)
    lead_phrase = [
        (0, 75, 0.96, 3.0), (3, 78, 0.94, 2.5), (6, 80, 1.00, 4.0), (11, 78, 0.92, 2.0), (13, 75, 0.94, 2.5),
        (16, 76, 0.98, 3.5), (20, 75, 0.92, 2.5), (23, 71, 0.96, 4.5), (29, 75, 0.92, 2.5),
        (32, 73, 0.96, 3.0), (35, 76, 0.95, 2.5), (38, 80, 1.00, 4.0), (43, 83, 0.98, 4.0),
        (48, 82, 1.00, 3.5), (52, 78, 0.94, 2.5), (56, 79, 0.98, 4.5), (61, 82, 0.96, 2.5),
    ]
    lead_notes = [(b * 16 + r, m, v, g) for b in (8, 12, 20) for r, m, v, g in lead_phrase]
    lead_st = ss.synth_supersaw_lead(
        lead_notes, step_dur, total_samples,
        detune=21.0, cutoff=5100.0, env_mod=4400.0, res=0.25,
        attack=0.004, release=0.16, glide_ms=22.0, vibrato_hz=5.6, vibrato_cents=10.0
    )
    lead_st = ss.biquad_peaking(lead_st, 3200.0, 2.5, q=0.85)
    route_stem(mix, delay_in, reverb_in, lead_st, target_db=-12.0, sc_env=sc_env, sc_amt=0.26, dly_send=0.58, rev_send=0.38)
    del lead_st

    dly_wet = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.44, damp=0.30, hp_hz=360.0)
    del delay_in
    mix += ss.apply_sidechain(dly_wet, sc_env, amount=0.48) * 0.44
    del dly_wet

    rev_wet = ss.fx_reverb_stereo(reverb_in, rt60=2.35, damp=0.34, predelay_ms=22.0, hp_hz=280.0)
    del reverb_in
    mix += ss.apply_sidechain(rev_wet, sc_env, amount=0.56) * 0.38
    del rev_wet, sc_env

    mastered = ss.master_seamless_loop(
        mix, loop_samples,
        target_rms_db=-9.8, ceiling_db=-2.2, stereo_width=1.30,
        mono_bass_hz=110.0, bright_db=0.9, mid_carve_db=-2.3, sub_boost_db=1.0, pres_db=1.7
    )
    del mix
    out_path = os.path.join(AUDIO_DIR, "ost_battle_glacial_velocity.ogg")
    ss.save_ogg_vorbis(out_path, mastered, quality=OST_VORBIS_Q)
    ss.analyze_audio(mastered, label="ost_battle_glacial_velocity (Glacial Velocity 150 BPM)")
    del mastered
    gc.collect()
    return out_path


# ==============================================================================
# TRACK 8: "CRIMSON PROTOCOL" — 160 BPM | F Minor | 24 Bars (~36.00s)
# Frank Klepacki (Red Alert) x Neuro-Breakbeat Hyper-Techno
# ==============================================================================

def build_ost_crimson_protocol():
    bpm = 160.0
    n_bars = 24
    tail_bars = 2
    step_dur = 60.0 / bpm / 4.0
    loop_samples = int(round(n_bars * 16 * step_dur * SR))
    total_samples = int(round((n_bars + tail_bars) * 16 * step_dur * SR))

    # F Minor urgent breakbeat progression: Fm -> Db -> Bbm -> C7b9
    roots = [41, 37, 34, 36]  # F2, Db2, Bb1, C2
    chords = [
        [53, 56, 60, 65],  # Fm
        [49, 53, 56, 60],  # Dbmaj7
        [46, 49, 53, 56],  # Bbm7
        [48, 52, 55, 61],  # C7b9
    ]

    kick = ss.make_kick_909(root_hz=43.65, punch=1.22, decay_s=0.17, drive=1.78)
    snare = ss.make_snare_breakbeat(pitch_hz=236.0, decay_s=0.15, seed=801)
    ghost = ss.make_break_ghost(pitch_hz=285.0, decay_s=0.058, seed=802)
    chh = ss.make_hat_metallic(open_hat=False, decay_s=0.034, pitch_scale=1.14, seed=803)
    ohh = ss.make_hat_metallic(open_hat=True, decay_s=0.18, pitch_scale=1.08, seed=804)
    metal = ss.make_metallic_perc(base_hz=466.0, decay_s=0.14, seed=805)
    crash = ss.make_crash_cymbal(decay_s=1.25, seed=806)
    riser = ss.make_riser_sweep(2 * 4 * step_dur, start_hz=300.0, end_hz=10400.0, seed=807)
    sub_drop = ss.make_sub_drop(122.0, 34.6, 0.68)

    mix = np.zeros((total_samples, 2), dtype=np.float64)
    delay_in = np.zeros((total_samples, 2), dtype=np.float64)
    reverb_in = np.zeros((total_samples, 2), dtype=np.float64)
    kick_bus = np.zeros((total_samples, 2), dtype=np.float64)
    drum_bus = np.zeros((total_samples, 2), dtype=np.float64)
    fx_bus = np.zeros((total_samples, 2), dtype=np.float64)
    kick_indices = []

    for bar in range(n_bars):
        # Genuine chopped syncopated Neuro/Amen breakbeat!
        # 0-3 Filtered Break Intro, 4-11 Full Breakbeat Assault, 12-13 Tension Drop-out, 14-23 Hyper-Climax
        in_cut = (bar in (12, 13))
        hyper = (bar >= 14)

        if bar in (0, 4, 14):
            place_stereo(fx_bus, crash, int(round(bar * 16 * step_dur * SR)), gain=0.72)
            place_mono(fx_bus, sub_drop, int(round(bar * 16 * step_dur * SR)), gain=0.78)
        if bar == 12:
            place_stereo(fx_bus, riser, int(round(bar * 16 * step_dur * SR)), gain=0.76)

        for s in range(16):
            st = bar * 16 + s
            i0 = int(round(st * step_dur * SR))

            if in_cut:
                if bar == 13 and s >= 8:
                    place_mono(drum_bus, snare, i0, gain=0.45 + 0.50 * ((s - 8) / 7.0))
                elif s in (0, 10):
                    place_mono(kick_bus, kick, i0, gain=0.80)
                    kick_indices.append(i0)
                continue

            # Classic Amen / Neurofunk syncopated kick-snare skeleton (0, 10 kicks; 4, 12 snares; 7, 9, 15 ghosts)
            k_steps = (0, 2, 10) if bar % 2 == 0 else (0, 6, 10, 14)
            if s in k_steps:
                place_mono(kick_bus, kick, i0, gain=1.0 if s in (0, 10) else 0.78)
                kick_indices.append(i0)

            s_steps = (4, 12) if (bar % 4 != 3) else (4, 11, 13, 15)
            if s in s_steps:
                place_mono(drum_bus, snare, i0, gain=0.98 if s in (4, 12) else 0.80, pan=-0.05 if s < 8 else 0.05)
            if s in (7, 9, 14, 15) and s not in s_steps:
                place_mono(drum_bus, ghost, i0, gain=0.58 if s in (7, 9) else 0.44, pan=-0.28 if s % 2 == 1 else 0.28)

            # Driving 16th breakbeat hats + metallic accents
            if s in (2, 6, 10, 14):
                place_mono(drum_bus, ohh if (hyper and s in (6, 14)) else chh, i0, gain=0.66, pan=0.22)
            else:
                place_mono(drum_bus, chh, i0, gain=0.46 if s % 2 == 0 else 0.28, pan=-0.24)
            if hyper and bar % 2 == 1 and s in (3, 11):
                place_mono(drum_bus, metal, i0, gain=0.48, pan=0.44 if s == 3 else -0.44)

    sc_env = ss.make_sidechain_envelope(kick_indices, total_samples, release_sec=0.095, depth=0.62)

    kick_bus = ss.biquad_peaking(kick_bus, 240.0, -3.0, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 3200.0, 2.5, q=1.0)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-13.8)
    del kick_bus

    drum_bus = parallel_drum_smash(drum_bus, mix=0.42)
    drum_bus = ss.biquad_highshelf(drum_bus, 6600.0, 2.2, q=0.7)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-12.8, rev_send=0.14)
    del drum_bus

    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-19.0, rev_send=0.32)
    del fx_bus

    # 1. Roaring Neurofunk Reese Bass (modulating stereo filter sweep)
    reese_notes = []
    for bar in range(n_bars):
        if bar == 13:
            continue
        r = roots[bar % 4]
        reese_notes.append((bar * 16 + 0, r, 0.96, 5.5))
        reese_notes.append((bar * 16 + 6, r + 3, 0.90, 3.5))
        reese_notes.append((bar * 16 + 10, r + (7 if bar % 2 == 1 else 0), 0.98, 5.2))
    reese_st = ss.synth_reese_bass(reese_notes, step_dur, total_samples, cutoff_base=820.0, detune_cents=34.0, drive=2.65)
    route_stem(mix, delay_in, reverb_in, reese_st, target_db=-13.8, sc_env=sc_env, sc_amt=0.72)
    del reese_st

    # 2. Frantic Interlocking TB-303 Acid Counter-Bass
    acid_notes = []
    a_pat = [(0, 12, True, False), (2, 15, False, True), (4, 19, True, False),
             (7, 15, False, False), (10, 12, True, True), (12, 17, True, False), (14, 15, False, True)]
    for bar in range(4, n_bars):
        if bar in (12, 13):
            continue
        r = roots[bar % 4]
        for st_r, semi, acc, sld in a_pat:
            acid_notes.append((bar * 16 + st_r, r + semi, acc, sld, 0.82))
    acid_macro = make_macro_curve(total_samples, [(0.0, 0.8), (0.45, 1.45), (0.55, 0.7), (0.62, 1.68), (1.0, 1.85)])
    acid_st = ss.fx_chorus(ss.make_stereo(ss.synth_tb303_acid(
        acid_notes, step_dur, total_samples, cutoff_base=440.0, env_mod=3100.0, res=0.74, decay_s=0.12, drive=2.3, cutoff_macro=acid_macro
    ), -0.22), mix=0.45, rate_hz=0.85, depth_ms=2.8)
    route_stem(mix, delay_in, reverb_in, acid_st, target_db=-13.4, sc_env=sc_env, sc_amt=0.45, dly_send=0.42, rev_send=0.20)
    del acid_st, acid_macro

    # 3. Baroque Harpsichord-Clav Rapid Counterpoint (BlazBlue x Klepacki signature!)
    clav_seq = [0, 3, 7, 12, 15, 12, 7, 3,  0, 3, 7, 10, 12, 10, 7, 5]
    clav_notes = [(bar * 16 + s, roots[bar % 4] + 24 + clav_seq[s], 0.90 if s % 4 == 0 else 0.72, 0.70)
                  for bar in range(n_bars) for s in range(16)]
    clav_st = ss.synth_gothic_clav(clav_notes, step_dur, total_samples, bright=1.22, pan_spread=0.74)
    route_stem(mix, delay_in, reverb_in, clav_st, target_db=-14.6, sc_env=sc_env, sc_amt=0.28, dly_send=0.46, rev_send=0.26)
    del clav_st

    # 4. Aggressive Rave Hoover Brass Stabs
    hoover_notes = []
    for bar in range(n_bars):
        if bar in (12, 13):
            continue
        r = roots[bar % 4] + 12
        hoover_notes.append((bar * 16 + 0, r, 0.94, 2.0))
        hoover_notes.append((bar * 16 + 10, r + 7, 0.96, 2.2))
    hoover_st = ss.synth_hoover_stab(hoover_notes, step_dur, total_samples, cutoff_base=2100.0, pitch_env_semi=5.5, detune_cents=30.0, drive=2.1)
    route_stem(mix, delay_in, reverb_in, hoover_st, target_db=-14.8, sc_env=sc_env, sc_amt=0.58, rev_send=0.34)
    del hoover_st

    # 5. Blistering High-Velocity Lead Melody (Bars 4-11 & 14-23)
    lead_phrase = [
        (0, 77, 0.98, 2.5), (3, 80, 0.95, 2.0), (6, 84, 1.00, 3.5), (10, 82, 0.94, 2.5), (13, 80, 0.95, 2.5),
        (16, 77, 0.96, 2.5), (19, 75, 0.92, 2.5), (22, 73, 0.98, 4.0), (27, 77, 0.94, 3.5),
        (32, 78, 0.98, 3.0), (36, 77, 0.95, 2.5), (39, 73, 0.96, 3.5), (44, 70, 0.92, 3.0),
        (48, 72, 0.98, 3.0), (52, 76, 0.96, 3.0), (56, 79, 1.00, 4.0), (61, 84, 0.98, 2.5),
    ]
    lead_notes = [(b * 16 + r, m, v, g) for b in (4, 8, 14, 18) for r, m, v, g in lead_phrase if (b * 16 + r) < n_bars * 16]
    lead_st = ss.synth_supersaw_lead(
        lead_notes, step_dur, total_samples,
        detune=22.0, cutoff=4800.0, env_mod=4400.0, res=0.28,
        attack=0.003, release=0.13, glide_ms=14.0, vibrato_hz=6.2, vibrato_cents=9.0
    )
    lead_st = ss.biquad_peaking(lead_st, 3100.0, 2.4, q=0.9)
    route_stem(mix, delay_in, reverb_in, lead_st, target_db=-12.2, sc_env=sc_env, sc_amt=0.26, dly_send=0.50, rev_send=0.34)
    del lead_st

    dly_wet = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.40, damp=0.34, hp_hz=380.0)
    del delay_in
    mix += ss.apply_sidechain(dly_wet, sc_env, amount=0.45) * 0.40
    del dly_wet

    rev_wet = ss.fx_reverb_stereo(reverb_in, rt60=1.95, damp=0.42, predelay_ms=18.0, hp_hz=320.0)
    del reverb_in
    mix += ss.apply_sidechain(rev_wet, sc_env, amount=0.52) * 0.34
    del rev_wet, sc_env

    mastered = ss.master_seamless_loop(
        mix, loop_samples,
        target_rms_db=-9.6, ceiling_db=-2.2, stereo_width=1.48,
        mono_bass_hz=112.0, bright_db=1.0, mid_carve_db=-2.1, sub_boost_db=0.9, pres_db=1.9
    )
    del mix
    out_path = os.path.join(AUDIO_DIR, "ost_battle_crimson_protocol.ogg")
    ss.save_ogg_vorbis(out_path, mastered, quality=OST_VORBIS_Q)
    ss.analyze_audio(mastered, label="ost_battle_crimson_protocol (Crimson Protocol 160 BPM)")
    del mastered
    gc.collect()
    return out_path


# ==============================================================================
# TRACK 9: "OBSIDIAN MOTORWAY" — 138 BPM | A Minor | 24 Bars (~41.74s)
# Lazerhawk x Daft Punk x Castlevania Gothic Electro-Darksynth
# ==============================================================================

def build_ost_obsidian_motorway():
    bpm = 138.0
    n_bars = 24
    tail_bars = 2
    step_dur = 60.0 / bpm / 4.0
    loop_samples = int(round(n_bars * 16 * step_dur * SR))
    total_samples = int(round((n_bars + tail_bars) * 16 * step_dur * SR))

    # Am -> Fmaj7 -> Dm9 -> E7b9 (iconic darksynth nocturnal highway & gothic cathedral drama)
    roots = [45, 41, 38, 40]  # A2, F2, D2, E2 (bass octave down)
    chords = [
        [57, 60, 64, 69],  # Am
        [53, 57, 60, 64],  # Fmaj7
        [50, 53, 57, 64],  # Dm9
        [52, 56, 59, 65],  # E7b9
    ]

    kick = ss.make_kick_909(root_hz=48.99, punch=1.12, decay_s=0.22, drive=1.60)
    snare = ss.make_snare_industrial(pitch_hz=196.0, decay_s=0.24, crisp=1.18, seed=901)
    clap = ss.make_clap_909(decay_s=0.23, seed=902)
    chh = ss.make_hat_metallic(open_hat=False, decay_s=0.044, pitch_scale=1.02, seed=903)
    ohh = ss.make_hat_metallic(open_hat=True, decay_s=0.26, pitch_scale=0.98, seed=904)
    ghost = ss.make_break_ghost(pitch_hz=255.0, decay_s=0.070, seed=905)
    crash = ss.make_crash_cymbal(decay_s=1.55, seed=906)
    tom_hi = make_tom_fill(175.0, 84.0, 0.16)
    tom_lo = make_tom_fill(125.0, 54.0, 0.18)
    riser = ss.make_riser_sweep(4 * 4 * step_dur, start_hz=220.0, end_hz=9000.0, seed=907)
    sub_drop = ss.make_sub_drop(115.0, 32.7, 0.80)

    mix = np.zeros((total_samples, 2), dtype=np.float64)
    delay_in = np.zeros((total_samples, 2), dtype=np.float64)
    reverb_in = np.zeros((total_samples, 2), dtype=np.float64)
    kick_bus = np.zeros((total_samples, 2), dtype=np.float64)
    drum_bus = np.zeros((total_samples, 2), dtype=np.float64)
    fx_bus = np.zeros((total_samples, 2), dtype=np.float64)
    kick_indices = []

    for bar in range(n_bars):
        # 0-7 French Electro Motorway Groove, 8-15 Talking Formant & Harpsichord Duel, 16-19 Nocturnal Pad Break, 20-23 Darksynth Anthem Climax
        in_break = (16 <= bar <= 18)
        in_build = (bar == 19)

        if bar in (0, 8, 20):
            place_stereo(fx_bus, crash, int(round(bar * 16 * step_dur * SR)), gain=0.72)
            place_mono(fx_bus, sub_drop, int(round(bar * 16 * step_dur * SR)), gain=0.76)
        if bar == 16:
            place_stereo(fx_bus, riser, int(round(bar * 16 * step_dur * SR)), gain=0.72)

        for s in range(16):
            st = bar * 16 + s
            i0 = int(round(st * step_dur * SR))

            if in_break:
                if s % 4 == 0:
                    place_mono(kick_bus, kick, i0, gain=0.76)
                    kick_indices.append(i0)
                if s % 4 == 2:
                    place_mono(drum_bus, chh, i0, gain=0.38, pan=0.25 if s < 8 else -0.25)
                continue
            if in_build:
                if s % 4 == 0:
                    place_mono(kick_bus, kick, i0, gain=0.92)
                    kick_indices.append(i0)
                if s >= 8:
                    place_mono(drum_bus, tom_hi if s < 12 else tom_lo, i0, gain=0.55 + 0.40 * ((s - 8) / 7.0),
                               pan=-0.50 + 0.14 * (s - 8))
                continue

            if s % 4 == 0:
                place_mono(kick_bus, kick, i0, gain=1.0)
                kick_indices.append(i0)
            if s in (4, 12):
                place_mono(drum_bus, snare, i0, gain=0.92, pan=-0.04)
                place_stereo(drum_bus, clap, i0, gain=0.86)
            if s % 4 == 2:
                place_mono(drum_bus, ohh, i0, gain=0.68, pan=0.24)
            else:
                place_mono(drum_bus, chh, i0, gain=0.46 if s % 2 == 0 else 0.28, pan=-0.22 if s % 2 == 0 else 0.24)
            if s in (7, 15):
                place_mono(drum_bus, ghost, i0, gain=0.38, pan=-0.30)
            if bar in (7, 15, 23) and s in (12, 13, 14, 15):
                place_mono(drum_bus, tom_hi if s < 14 else tom_lo, i0, gain=0.76, pan=-0.38 + 0.25 * (s - 12))

    sc_env = ss.make_sidechain_envelope(kick_indices, total_samples, release_sec=0.145, depth=0.78)

    kick_bus = ss.biquad_peaking(kick_bus, 230.0, -3.0, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 2800.0, 2.5, q=1.0)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-14.0)
    del kick_bus

    drum_bus = parallel_drum_smash(drum_bus, mix=0.32)
    drum_bus = ss.biquad_highshelf(drum_bus, 6200.0, 2.3, q=0.7)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-13.6, rev_send=0.20)
    del drum_bus

    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-19.4, rev_send=0.36)
    del fx_bus

    # 1. Pumping Lazerhawk / Daft Punk Octave Moog Bassline
    b_pat = [0, 0, 12, 0,  0, 12, 0, 7,  0, 0, 12, 0,  10, 12, 7, 3]
    bass_notes = [(bar * 16 + s, (roots[bar % 4] - 12) + b_pat[s],
                   0.58 if s % 4 == 0 else (0.98 if s % 4 == 2 else 0.82), 0.80)
                  for bar in range(n_bars) if not (16 <= bar <= 18) for s in range(16)]
    bass_macro = make_macro_curve(total_samples, [(0.0, 0.85), (0.33, 1.30), (0.66, 1.38), (0.83, 1.0), (0.85, 1.48), (1.0, 1.35)])
    bass_st = ss.make_stereo(ss.synth_rolling_bass(
        bass_notes, step_dur, total_samples, cutoff_base=265.0, env_mod=1620.0, sub_mix=0.46, res=0.30, drive=1.72, cutoff_macro=bass_macro
    ), 0.0)
    bass_st = ss.biquad_peaking(bass_st, 780.0, 2.4, q=0.9)
    route_stem(mix, delay_in, reverb_in, bass_st, target_db=-14.0, sc_env=sc_env, sc_amt=0.84)
    del bass_st, bass_macro

    # 2. Lush Chorus-Soaked Cathedral Organ & Darksynth Pad
    pad_chords = [(bar * 16, chords[bar % 4], 0.88, 15.5) for bar in range(n_bars)]
    pad_st = ss.fx_chorus(ss.synth_cathedral_choir(
        pad_chords, step_dur, total_samples, cutoff_base=2250.0, attack=0.08, release=0.28
    ), mix=0.50, rate_hz=0.48, depth_ms=3.4)
    route_stem(mix, delay_in, reverb_in, pad_st, target_db=-14.8, sc_env=sc_env, sc_amt=0.78, rev_send=0.46)
    del pad_st

    # 3. Castlevania Baroque Harpsichord-Clav 16th Arpeggio
    c_idx = [0, 1, 2, 3, 2, 1, 0, 2,  3, 2, 1, 2, 3, 1, 2, 0]
    clav_notes = [(bar * 16 + s, chords[bar % 4][c_idx[s]] + (12 if s >= 8 else 0),
                   0.88 if s % 4 == 0 else 0.70, 0.72)
                  for bar in range(n_bars) for s in range(16)]
    clav_st = ss.synth_gothic_clav(clav_notes, step_dur, total_samples, bright=1.15, pan_spread=0.72)
    route_stem(mix, delay_in, reverb_in, clav_st, target_db=-14.8, sc_env=sc_env, sc_amt=0.38, dly_send=0.52, rev_send=0.28)
    del clav_st

    # 4. Daft Punk Talking Formant-Filter Electro Riff (Bars 4-15 & 20-23)
    formant_phrase = [
        (0, 69, 0.96, 2.5), (3, 72, 0.94, 2.5), (6, 76, 1.00, 3.5), (10, 74, 0.92, 2.0), (13, 72, 0.94, 2.5),
        (16, 69, 0.96, 3.0), (20, 65, 0.94, 3.0), (24, 67, 0.96, 3.5), (28, 69, 0.94, 3.0),
        (32, 74, 0.98, 3.0), (36, 76, 0.96, 2.5), (39, 77, 1.00, 4.0), (44, 76, 0.94, 3.0),
        (48, 76, 0.98, 3.0), (52, 74, 0.95, 2.5), (55, 71, 0.98, 4.0), (60, 68, 0.96, 3.5),
    ]
    formant_notes = [(b * 16 + r, m, v, g) for b in (4, 8, 12, 20) for r, m, v, g in formant_phrase]
    formant_st = ss.synth_formant_lead(formant_notes, step_dur, total_samples, vowel_seq=(0, 1, 2, 3, 4), drive=2.1, stereo_spread=0.72)
    formant_st = ss.biquad_peaking(formant_st, 2400.0, 2.4, q=0.95)
    route_stem(mix, delay_in, reverb_in, formant_st, target_db=-12.8, sc_env=sc_env, sc_amt=0.34, dly_send=0.54, rev_send=0.32)
    del formant_st

    # 5. Soaring Lazerhawk Hypersaw Counter-Lead Climax (Bars 8-15 & 20-23)
    hero_notes = [(b * 16 + r, m + 12, v * 0.92, g) for b in (8, 20) for r, m, v, g in formant_phrase]
    hero_st = ss.synth_supersaw_lead(
        hero_notes, step_dur, total_samples,
        detune=20.0, cutoff=4700.0, env_mod=3800.0, res=0.22,
        attack=0.006, release=0.18, glide_ms=26.0, vibrato_hz=5.3, vibrato_cents=10.0
    )
    route_stem(mix, delay_in, reverb_in, hero_st, target_db=-13.2, sc_env=sc_env, sc_amt=0.30, dly_send=0.52, rev_send=0.40)
    del hero_st

    dly_wet = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.42, damp=0.32, hp_hz=340.0)
    del delay_in
    mix += ss.apply_sidechain(dly_wet, sc_env, amount=0.52) * 0.44
    del dly_wet

    rev_wet = ss.fx_reverb_stereo(reverb_in, rt60=2.40, damp=0.36, predelay_ms=24.0, hp_hz=260.0)
    del reverb_in
    mix += ss.apply_sidechain(rev_wet, sc_env, amount=0.60) * 0.40
    del rev_wet, sc_env

    mastered = ss.master_seamless_loop(
        mix, loop_samples,
        target_rms_db=-9.9, ceiling_db=-2.2, stereo_width=1.36,
        mono_bass_hz=110.0, bright_db=1.6, mid_carve_db=-2.3, sub_boost_db=0.9, pres_db=2.2
    )
    del mix
    out_path = os.path.join(AUDIO_DIR, "ost_battle_obsidian_motorway.ogg")
    ss.save_ogg_vorbis(out_path, mastered, quality=OST_VORBIS_Q)
    ss.analyze_audio(mastered, label="ost_battle_obsidian_motorway (Obsidian Motorway 138 BPM)")
    del mastered
    gc.collect()
    return out_path




# ==============================================================================
# TRACK 10: "PHANTOM MAELSTROM" — 142 BPM | D# Minor | 24 Bars (~40.56s)
# Prodigy x Frank Klepacki Stormy Big-Beat Breakbeat & Acid-Electro Techno
# ==============================================================================

def build_ost_phantom_maelstrom():
    bpm = 142.0
    n_bars = 24
    tail_bars = 2
    step_dur = 60.0 / bpm / 4.0
    loop_samples = int(round(n_bars * 16 * step_dur * SR))
    total_samples = int(round((n_bars + tail_bars) * 16 * step_dur * SR))

    # D#m -> B -> C# -> A#7 (dramatic tempestuous maritime-gothic minor progression)
    roots = [39, 35, 37, 34]  # D#2, B1, C#2, A#1
    chords = [
        [51, 54, 58, 63],  # D#m
        [47, 51, 54, 59],  # B
        [49, 53, 56, 61],  # C#
        [46, 50, 53, 58],  # A#7
    ]

    kick = ss.make_kick_hard_techno(root_hz=44.0, punch=1.24, decay_s=0.22, grit=2.2)
    snare = ss.make_snare_breakbeat(pitch_hz=212.0, decay_s=0.19, seed=1001)
    clap = ss.make_clap_909(decay_s=0.21, seed=1002)
    ghost = ss.make_break_ghost(pitch_hz=268.0, decay_s=0.064, seed=1003)
    chh = ss.make_hat_metallic(open_hat=False, decay_s=0.042, pitch_scale=0.98, seed=1004)
    ohh = ss.make_hat_metallic(open_hat=True, decay_s=0.25, pitch_scale=0.96, seed=1005)
    anvil = ss.make_anvil_clang(base_hz=415.3, decay_s=0.32, seed=1006)
    crash = ss.make_crash_cymbal(decay_s=1.50, seed=1007)
    tom_hi = make_tom_fill(172.0, 82.0, 0.15)
    tom_lo = make_tom_fill(122.0, 52.0, 0.17)
    riser = ss.make_riser_sweep(4 * 4 * step_dur, start_hz=200.0, end_hz=9200.0, seed=1008)
    sub_drop = ss.make_sub_drop(118.0, 31.1, 0.78)

    mix = np.zeros((total_samples, 2), dtype=np.float64)
    delay_in = np.zeros((total_samples, 2), dtype=np.float64)
    reverb_in = np.zeros((total_samples, 2), dtype=np.float64)
    kick_bus = np.zeros((total_samples, 2), dtype=np.float64)
    drum_bus = np.zeros((total_samples, 2), dtype=np.float64)
    fx_bus = np.zeros((total_samples, 2), dtype=np.float64)
    kick_indices = []

    for bar in range(n_bars):
        # 0-7 Storm Big-Beat Groove, 8-15 Full Hoover/Acid Surge, 16-19 Maelstrom Eye Break, 20-23 Tempest Climax
        in_break = (16 <= bar <= 18)
        in_build = (bar == 19)

        if bar in (0, 8, 20):
            place_stereo(fx_bus, crash, int(round(bar * 16 * step_dur * SR)), gain=0.76)
            place_mono(fx_bus, sub_drop, int(round(bar * 16 * step_dur * SR)), gain=0.82)
        if bar == 16:
            place_stereo(fx_bus, riser, int(round(bar * 16 * step_dur * SR)), gain=0.76)

        for s in range(16):
            st = bar * 16 + s
            i0 = int(round(st * step_dur * SR))

            if in_break:
                if s in (0, 6, 10):
                    place_mono(kick_bus, kick, i0, gain=0.80)
                    kick_indices.append(i0)
                if s == 12:
                    place_stereo(drum_bus, anvil, i0, gain=0.72)
                if s % 4 == 2:
                    place_mono(drum_bus, ohh, i0, gain=0.45, pan=0.28)
                continue
            if in_build:
                if s % 2 == 0 or s >= 12:
                    place_mono(drum_bus, snare, i0, gain=0.42 + 0.54 * (s / 15.0), pan=0.18 * math.sin(s))
                if s % 4 == 0:
                    place_mono(kick_bus, kick, i0, gain=0.92)
                    kick_indices.append(i0)
                continue

            # Swaggering Big-Beat Breakbeat Kick (0, 3, 10, 14)
            k_pat = (0, 3, 8, 10) if bar % 2 == 0 else (0, 3, 10, 14)
            if s in k_pat:
                place_mono(kick_bus, kick, i0, gain=1.0 if s in (0, 10) else 0.80)
                kick_indices.append(i0)

            if s in (4, 12):
                place_mono(drum_bus, snare, i0, gain=0.98, pan=-0.04)
                place_stereo(drum_bus, clap, i0, gain=0.78)
            if s in (7, 9, 15):
                place_mono(drum_bus, ghost, i0, gain=0.56, pan=-0.30 if s != 15 else 0.30)
            if s % 4 == 2:
                place_mono(drum_bus, ohh, i0, gain=0.68, pan=0.25)
            else:
                place_mono(drum_bus, chh, i0, gain=0.48 if s % 2 == 0 else 0.30, pan=-0.24)
            if bar % 2 == 1 and s == 6:
                place_stereo(drum_bus, anvil, i0, gain=0.58)
            if bar in (7, 15, 23) and s in (12, 13, 14, 15):
                place_mono(drum_bus, tom_hi if s < 14 else tom_lo, i0, gain=0.78, pan=-0.4 + 0.25 * (s - 12))

    sc_env = ss.make_sidechain_envelope(kick_indices, total_samples, release_sec=0.135, depth=0.72)

    kick_bus = ss.biquad_peaking(kick_bus, 225.0, -3.2, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 3000.0, 2.8, q=1.0)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-13.8)
    del kick_bus

    drum_bus = parallel_drum_smash(drum_bus, mix=0.40)
    drum_bus = ss.biquad_highshelf(drum_bus, 6600.0, 2.5, q=0.7)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-12.8, rev_send=0.18)
    del drum_bus

    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-18.8, rev_send=0.36)
    del fx_bus

    # 1. Swelling Storm Reese Sub-Bass
    reese_notes = []
    for bar in range(n_bars):
        if 16 <= bar <= 18:
            continue
        r = roots[bar % 4]
        reese_notes.append((bar * 16 + 0, r, 0.96, 6.0))
        reese_notes.append((bar * 16 + 7, r + 3, 0.92, 3.0))
        reese_notes.append((bar * 16 + 10, r + 7, 0.96, 5.2))
    reese_st = ss.synth_reese_bass(reese_notes, step_dur, total_samples, cutoff_base=700.0, detune_cents=32.0, drive=2.5)
    route_stem(mix, delay_in, reverb_in, reese_st, target_db=-14.0, sc_env=sc_env, sc_amt=0.76)
    del reese_st

    # 2. Snarling Prodigy-style Acid 303 + Hoover Interplay
    acid_pat = [(0, 12, True, False), (3, 15, True, True), (6, 19, False, False),
                (8, 18, True, True), (10, 15, False, False), (12, 12, True, True), (14, 10, False, True)]
    acid_notes = [(bar * 16 + s_r, roots[bar % 4] + semi, acc, sld, 0.90)
                  for bar in range(n_bars) if not (16 <= bar <= 18) for s_r, semi, acc, sld in acid_pat]
    acid_macro = make_macro_curve(total_samples, [(0.0, 0.8), (0.33, 1.45), (0.66, 1.65), (0.72, 0.7), (0.85, 1.85), (1.0, 1.7)])
    acid_st = ss.fx_chorus(ss.make_stereo(ss.synth_tb303_acid(
        acid_notes, step_dur, total_samples, cutoff_base=400.0, env_mod=3050.0, res=0.74, decay_s=0.14, drive=2.4, cutoff_macro=acid_macro
    ), 0.16), mix=0.42, rate_hz=0.75, depth_ms=2.6)
    route_stem(mix, delay_in, reverb_in, acid_st, target_db=-13.2, sc_env=sc_env, sc_amt=0.52, dly_send=0.44, rev_send=0.24)
    del acid_st, acid_macro

    # 3. Massive Swelling Rave Hoover Stabs on Storm Syncopation
    hoover_notes = []
    for bar in range(n_bars):
        if 16 <= bar <= 18:
            continue
        r = roots[bar % 4] + 12
        hoover_notes.append((bar * 16 + 0, r, 0.94, 2.5))
        hoover_notes.append((bar * 16 + 3, r + 3, 0.90, 2.0))
        hoover_notes.append((bar * 16 + 10, r + 7, 0.98, 2.8))
    hoover_st = ss.synth_hoover_stab(hoover_notes, step_dur, total_samples, cutoff_base=1950.0, pitch_env_semi=7.5, detune_cents=34.0, drive=2.2)
    route_stem(mix, delay_in, reverb_in, hoover_st, target_db=-14.6, sc_env=sc_env, sc_amt=0.64, rev_send=0.36)
    del hoover_st

    # 4. Nautical Ghost-Ship Cathedral Bell & Formant Counter-Motif
    bell_notes = [(bar * 16 + s, chords[bar % 4][i % 4] + 12, 0.84, 3.5)
                  for bar in range(n_bars) for i, s in enumerate((0, 6, 10, 14))]
    bell_st = synth_fm_gothic_bell(bell_notes, step_dur, total_samples, decay_s=0.56, mod_ratio=2.76, mod_index=3.1, pan_spread=0.72)
    route_stem(mix, delay_in, reverb_in, bell_st, target_db=-15.6, dly_send=0.50, rev_send=0.46)
    del bell_st

    # 5. Tempestuous Dual-Lead (Formant Electro + Screaming Supersaw) Bars 8-15 & 20-23
    lead_phrase = [
        (0, 75, 0.98, 3.0), (3, 78, 0.95, 2.5), (6, 82, 1.00, 3.5), (10, 81, 0.94, 2.5), (13, 78, 0.96, 2.5),
        (16, 75, 0.98, 3.0), (20, 71, 0.94, 3.0), (24, 73, 0.96, 3.5), (28, 75, 0.94, 3.0),
        (32, 77, 0.98, 3.5), (36, 78, 0.96, 2.5), (39, 80, 1.00, 4.0), (44, 78, 0.95, 3.0),
        (48, 74, 0.98, 3.0), (52, 77, 0.96, 3.0), (56, 82, 1.00, 4.5), (61, 80, 0.95, 2.5),
    ]
    lead_notes = [(b * 16 + r, m, v, g) for b in (8, 12, 20) for r, m, v, g in lead_phrase]
    lead_st = ss.synth_supersaw_lead(
        lead_notes, step_dur, total_samples,
        detune=23.0, cutoff=4700.0, env_mod=4200.0, res=0.28,
        attack=0.004, release=0.16, glide_ms=20.0, vibrato_hz=5.7, vibrato_cents=10.0
    )
    route_stem(mix, delay_in, reverb_in, lead_st, target_db=-12.2, sc_env=sc_env, sc_amt=0.28, dly_send=0.54, rev_send=0.38)
    del lead_st

    dly_wet = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.42, damp=0.34, hp_hz=360.0)
    del delay_in
    mix += ss.apply_sidechain(dly_wet, sc_env, amount=0.48) * 0.42
    del dly_wet

    rev_wet = ss.fx_reverb_stereo(reverb_in, rt60=2.30, damp=0.38, predelay_ms=22.0, hp_hz=280.0)
    del reverb_in
    mix += ss.apply_sidechain(rev_wet, sc_env, amount=0.56) * 0.38
    del rev_wet, sc_env

    mastered = ss.master_seamless_loop(
        mix, loop_samples,
        target_rms_db=-9.7, ceiling_db=-2.2, stereo_width=1.34,
        mono_bass_hz=112.0, bright_db=1.3, mid_carve_db=-2.2, sub_boost_db=1.0, pres_db=2.0
    )
    del mix
    out_path = os.path.join(AUDIO_DIR, "ost_battle_phantom_maelstrom.ogg")
    ss.save_ogg_vorbis(out_path, mastered, quality=OST_VORBIS_Q)
    ss.analyze_audio(mastered, label="ost_battle_phantom_maelstrom (Phantom Maelstrom 142 BPM)")
    del mastered
    gc.collect()
    return out_path


# ==============================================================================
# TRACK 11: "ASTRAL HYPERDRIVE" — 154 BPM | E Harmonic Minor | 24 Bars (~37.40s)
# Goa Psy-Trance x Rayark Cytus x Japanese Arcade Cyber-Boss Trance
# ==============================================================================

def build_ost_astral_hyperdrive():
    bpm = 154.0
    n_bars = 24
    tail_bars = 2
    step_dur = 60.0 / bpm / 4.0
    loop_samples = int(round(n_bars * 16 * step_dur * SR))
    total_samples = int(round((n_bars + tail_bars) * 16 * step_dur * SR))

    # Em -> Cmaj7 -> Am7 -> B7b9 (soaring Japanese boss cyber-trance)
    roots = [40, 36, 33, 35]  # E2, C2, A1, B1
    chords = [
        [52, 55, 59, 64],  # Em
        [48, 52, 55, 59],  # Cmaj7
        [45, 48, 52, 55],  # Am7
        [47, 51, 54, 60],  # B7b9
    ]

    kick = ss.make_kick_psy(root_hz=48.99, decay_s=0.132)
    snare = ss.make_snare_industrial(pitch_hz=228.0, decay_s=0.16, crisp=1.24, seed=1101)
    clap = ss.make_clap_909(decay_s=0.18, seed=1102)
    chh = ss.make_hat_metallic(open_hat=False, decay_s=0.034, pitch_scale=1.22, seed=1103)
    ohh = ss.make_hat_metallic(open_hat=True, decay_s=0.19, pitch_scale=1.15, seed=1104)
    zap = ss.make_laser_zap(start_hz=3100.0, end_hz=175.0, decay_s=0.10)
    crash = ss.make_crash_cymbal(decay_s=1.40, seed=1105)
    riser = ss.make_riser_sweep(4 * 4 * step_dur, start_hz=350.0, end_hz=12000.0, seed=1106)
    sub_drop = ss.make_sub_drop(136.0, 36.7, 0.62)

    mix = np.zeros((total_samples, 2), dtype=np.float64)
    delay_in = np.zeros((total_samples, 2), dtype=np.float64)
    reverb_in = np.zeros((total_samples, 2), dtype=np.float64)
    kick_bus = np.zeros((total_samples, 2), dtype=np.float64)
    drum_bus = np.zeros((total_samples, 2), dtype=np.float64)
    fx_bus = np.zeros((total_samples, 2), dtype=np.float64)
    kick_indices = []

    for bar in range(n_bars):
        in_break = (12 <= bar <= 14)
        in_build = (bar == 15)
        hyper = (bar >= 16)

        if bar in (0, 4, 16):
            place_stereo(fx_bus, crash, int(round(bar * 16 * step_dur * SR)), gain=0.72)
            place_mono(fx_bus, sub_drop, int(round(bar * 16 * step_dur * SR)), gain=0.70)
        if bar == 12:
            place_stereo(fx_bus, riser, int(round(bar * 16 * step_dur * SR)), gain=0.74)

        for s in range(16):
            st = bar * 16 + s
            i0 = int(round(st * step_dur * SR))

            if in_break:
                if s % 4 == 2:
                    place_mono(drum_bus, chh, i0, gain=0.35, pan=0.32 if s < 8 else -0.32)
                continue
            if in_build:
                div = 2 if s < 8 else 1
                if s % div == 0:
                    place_mono(drum_bus, snare, i0, gain=0.40 + 0.56 * (s / 15.0))
                if s % 4 == 0:
                    place_mono(kick_bus, kick, i0, gain=0.90)
                    kick_indices.append(i0)
                continue

            if s % 4 == 0:
                place_mono(kick_bus, kick, i0, gain=1.0)
                kick_indices.append(i0)
            if s in (4, 12):
                place_mono(drum_bus, snare, i0, gain=0.86, pan=-0.04)
                place_stereo(drum_bus, clap, i0, gain=0.82)
            if s % 4 == 2:
                place_mono(drum_bus, ohh, i0, gain=0.70, pan=0.24)
            else:
                place_mono(drum_bus, chh, i0, gain=0.50 if s % 2 == 1 else 0.30, pan=-0.28 if s % 2 == 0 else 0.28)
            if (hyper or bar >= 4) and bar % 2 == 0 and s in (6, 14):
                place_mono(drum_bus, zap, i0, gain=0.46, pan=-0.55 if s == 6 else 0.55)

    sc_env = ss.make_sidechain_envelope(kick_indices, total_samples, release_sec=0.098, depth=0.66)

    kick_bus = ss.biquad_peaking(kick_bus, 250.0, -2.6, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 3800.0, 2.4, q=1.0)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-13.8)
    del kick_bus

    drum_bus = parallel_drum_smash(drum_bus, mix=0.32)
    drum_bus = ss.biquad_highshelf(drum_bus, 7400.0, 2.5, q=0.7)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-13.4, rev_send=0.18)
    del drum_bus

    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-19.0, rev_send=0.38)
    del fx_bus

    # 1. Blistering 154 BPM Rolling Goa Psy-Trance Bassline (K-B-B-B octave dance)
    psy_notes = []
    for bar in range(n_bars):
        if 12 <= bar <= 14:
            continue
        r = roots[bar % 4]
        for s in range(16):
            if s % 4 == 0:
                continue
            oct_off = 12 if (s in (7, 15) or (bar >= 16 and s == 11)) else 0
            psy_notes.append((bar * 16 + s, r + oct_off, 0.74 if s % 4 == 1 else 0.96, 0.80))
    psy_st = ss.make_stereo(ss.synth_psy_bass(
        psy_notes, step_dur, total_samples, cutoff_base=210.0, env_mod=2850.0, decay_s=0.036, sub_mix=0.50, res=0.30, drive=1.65
    ), 0.0)
    route_stem(mix, delay_in, reverb_in, psy_st, target_db=-13.8)
    del psy_st

    # 2. Goa Acid Counter-Line (classic harmonic minor phrygian swirls!)
    goa_seq = [(0, 12, True, False), (2, 15, False, True), (3, 19, True, False), (5, 20, False, True),
               (7, 19, True, False), (9, 15, False, False), (11, 14, True, True), (14, 19, True, False)]
    goa_notes = [(bar * 16 + sr_i, roots[bar % 4] + semi, acc, sld, 0.78)
                 for bar in range(n_bars) if not (12 <= bar <= 14) for sr_i, semi, acc, sld in goa_seq]
    goa_macro = make_macro_curve(total_samples, [(0.0, 0.85), (0.48, 1.55), (0.54, 0.75), (0.68, 1.85), (1.0, 1.70)])
    goa_st = ss.fx_chorus(ss.make_stereo(ss.synth_tb303_acid(
        goa_notes, step_dur, total_samples, cutoff_base=480.0, env_mod=3300.0, res=0.76, decay_s=0.11, drive=2.2, cutoff_macro=goa_macro
    ), -0.18), mix=0.44, rate_hz=0.80, depth_ms=2.6)
    route_stem(mix, delay_in, reverb_in, goa_st, target_db=-13.8, sc_env=sc_env, sc_amt=0.45, dly_send=0.52, rev_send=0.28)
    del goa_st, goa_macro

    # 3. Trance-Gated Cathedral Choir & Cosmic Organ Swells
    gate_pat = [1.0, 0.0, 0.90, 0.65,  0.0, 0.95, 0.0, 0.85,  1.0, 0.70, 0.0, 0.90,  0.65, 0.0, 0.95, 0.0]
    choir_chords = [(bar * 16, chords[bar % 4], 0.92 if (12 <= bar <= 15 or bar >= 16) else 0.70, 15.6) for bar in range(n_bars)]
    choir_st = ss.synth_cathedral_choir(choir_chords, step_dur, total_samples, cutoff_base=2350.0, attack=0.06, release=0.24)
    choir_st = ss.fx_trance_gate(choir_st, step_dur, gate_pat, smooth_ms=3.8, depth=0.82)
    route_stem(mix, delay_in, reverb_in, choir_st, target_db=-14.6, sc_env=sc_env, sc_amt=0.68, rev_send=0.46)
    del choir_st

    # 4. Shimmering Cytus Crystal FM Arpeggio
    arp_idx = [0, 2, 1, 3, 2, 3, 1, 2,  0, 3, 2, 1, 3, 2, 3, 1]
    arp_notes = [(bar * 16 + s, chords[bar % 4][arp_idx[s]] + 12, 0.92 if s % 4 == 0 else 0.72, 0.70)
                 for bar in range(n_bars) for s in range(16)]
    arp_st = ss.synth_arp_pluck(
        arp_notes, step_dur, total_samples, cutoff_base=1300.0, env_mod=5600.0, decay_s=0.095, fm_amt=0.55, pan_swing=0.84
    )
    route_stem(mix, delay_in, reverb_in, arp_st, target_db=-14.2, sc_env=sc_env, sc_amt=0.38, dly_send=0.56, rev_send=0.32)
    del arp_st

    # 5. Euphoric Cyber-Boss Supersaw Lead (Bars 4-11 & 16-23)
    lead_phrase = [
        (0, 76, 0.98, 2.5), (3, 79, 0.95, 2.5), (6, 83, 1.00, 4.0), (11, 81, 0.94, 2.0), (13, 79, 0.95, 2.5),
        (16, 76, 0.98, 3.0), (20, 72, 0.94, 2.5), (23, 76, 0.98, 4.0), (28, 79, 0.96, 3.0),
        (32, 81, 1.00, 3.5), (36, 79, 0.95, 2.5), (39, 76, 0.98, 4.0), (44, 72, 0.94, 3.0),
        (48, 75, 0.98, 3.0), (52, 78, 0.96, 3.0), (56, 83, 1.00, 4.5), (61, 88, 0.98, 2.5),
    ]
    lead_notes = [(b * 16 + r, m, v, g) for b in (4, 8, 16, 20) for r, m, v, g in lead_phrase if (b * 16 + r) < n_bars * 16]
    lead_st = ss.synth_supersaw_lead(
        lead_notes, step_dur, total_samples,
        detune=22.0, cutoff=5200.0, env_mod=4500.0, res=0.26,
        attack=0.003, release=0.15, glide_ms=18.0, vibrato_hz=5.9, vibrato_cents=10.0
    )
    lead_st = ss.biquad_peaking(lead_st, 3400.0, 2.6, q=0.85)
    route_stem(mix, delay_in, reverb_in, lead_st, target_db=-11.8, sc_env=sc_env, sc_amt=0.26, dly_send=0.58, rev_send=0.38)
    del lead_st

    dly_wet = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.44, damp=0.30, hp_hz=380.0)
    del delay_in
    mix += ss.apply_sidechain(dly_wet, sc_env, amount=0.48) * 0.44
    del dly_wet

    rev_wet = ss.fx_reverb_stereo(reverb_in, rt60=2.30, damp=0.34, predelay_ms=22.0, hp_hz=280.0)
    del reverb_in
    mix += ss.apply_sidechain(rev_wet, sc_env, amount=0.56) * 0.38
    del rev_wet, sc_env

    mastered = ss.master_seamless_loop(
        mix, loop_samples,
        target_rms_db=-9.7, ceiling_db=-2.2, stereo_width=1.34,
        mono_bass_hz=110.0, bright_db=1.2, mid_carve_db=-2.2, sub_boost_db=0.9, pres_db=1.9
    )
    del mix
    out_path = os.path.join(AUDIO_DIR, "ost_battle_astral_hyperdrive.ogg")
    ss.save_ogg_vorbis(out_path, mastered, quality=OST_VORBIS_Q)
    ss.analyze_audio(mastered, label="ost_battle_astral_hyperdrive (Astral Hyperdrive 154 BPM)")
    del mastered
    gc.collect()
    return out_path


def build_all_extra_ost():
    os.makedirs(AUDIO_DIR, exist_ok=True)
    return [
        build_ost_neon_guillotine(),
        build_ost_iron_reckoning(),
        build_ost_glacial_velocity(),
        build_ost_crimson_protocol(),
        build_ost_obsidian_motorway(),
        build_ost_phantom_maelstrom(),
        build_ost_astral_hyperdrive(),
    ]


if __name__ == "__main__":
    t0 = time.time()
    print("=== Queen's Battleground — AAA OST Expansion Pack (5 New Techno Tracks) ===")
    paths = build_all_extra_ost()
    tot = sum(os.path.getsize(p) for p in paths)
    print(f"\nRendered 5 new OST tracks in {time.time() - t0:.2f}s | Subtotal: {tot / (1024*1024):.2f} MB")
    for p in paths:
        print(f"  - {os.path.basename(p)}: {os.path.getsize(p) / 1024:.1f} KB")
