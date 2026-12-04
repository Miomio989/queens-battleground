"""Full-length arranged OST pack (v4): five ~1:40-2:00 songs with real song structure.

Unlike the earlier 16-24 bar loops, every track here is a *composed* arrangement:

  intro -> build -> DROP -> breakdown -> build -> DROP 2 (variation + counter-melody) -> outro (loops to intro)

Composition rules (all deterministic, seeded):
  * harmony      - per-bar chord progressions with nearest-note voice leading (no root-position block chords)
  * melody       - a 2-bar motif is generated from the track's scale, snapped to chord tones on strong beats,
                   then developed (answer phrase, transposed variation, closing phrase) across each section
  * rhythm       - per-style kick/snare/hat grammars, ghost notes, 4-bar / 8-bar drum fills, crash + sub impact
                   on every section change, velocity and micro-timing humanisation
  * mix          - every section is rendered on its own buses (sidechain, ping-pong delay, FDN reverb), the
                   reverb/delay tails overlap into the next section, and the whole song is mastered once with
                   the project's seamless-loop mastering chain so dynamics between break and drop are preserved

Usage:  python tools/build_ost_v4.py [regalia crimson_dynasty midnight_sonata starfall_rush black_cathedral]
Requires numpy, scipy, numba, soundfile (build-time only; never required to play the game).
"""
import gc
import os
import random
import sys
import time

import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from tools import synth_studio as ss  # noqa: E402
from tools.build_ost import (  # noqa: E402
    make_macro_curve, make_tom_fill, parallel_drum_smash, place_mono, place_stereo, route_stem,
    synth_fm_gothic_bell, synth_gated_stabs,
)

SR = ss.SR
AUDIO_DIR = os.path.join(BASE_DIR, "data", "audio")
OST_VORBIS_Q = 0.45  # libsndfile: lower value = higher bitrate (~150 kbps VBR)
TAIL_BARS = 2

SCALES = {
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "harm_minor": (0, 2, 3, 5, 7, 8, 11),
    "phrygian_dom": (0, 1, 4, 5, 7, 8, 10),
    "hirajoshi": (0, 2, 3, 7, 8),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
}
CHORDS = {
    "m": (0, 3, 7), "M": (0, 4, 7), "m7": (0, 3, 7, 10), "M7": (0, 4, 7, 11), "7": (0, 4, 7, 10),
    "sus": (0, 5, 7), "dim": (0, 3, 6), "m9": (0, 3, 7, 10, 2),
}

RHYTHMS = {
    "drive": [0, 3, 6, 10, 12, 16, 19, 22, 26, 28],
    "long": [0, 6, 10, 16, 22, 26],
    "stab": [0, 2, 3, 6, 8, 11, 14, 16, 18, 19, 22, 24, 27, 30],
    "gallop": [0, 2, 4, 8, 10, 12, 16, 18, 20, 24, 26, 28],
    "anthem": [0, 4, 6, 8, 12, 16, 20, 22, 24, 28, 30],
}

SECTIONS = [("intro", 8), ("build", 4), ("drop", 16), ("break", 8), ("build", 4), ("drop2", 16), ("outro", 8)]

# --------------------------------------------------------------------------- track definitions

TRACKS = {
    "regalia": dict(
        file="ost_title_regalia.ogg", label="Regalia", bpm=132.0, tonic=2, scale="dorian", style="synthwave", seed=11,
        prog_a=[(0, "m7"), (10, "M7"), (8, "M7"), (7, "m7")],
        prog_b=[(5, "M7"), (3, "M7"), (0, "m7"), (7, "7")],
        sections=SECTIONS, rhythm_a="anthem", rhythm_b="long", lead_base=74, bpm_swing=0.10,
        kick="909", sub_boost=-1.4, bass_cut=520.0, lead_detune=16.0, rt60=2.8, vol_lead=-12.6),
    "crimson_dynasty": dict(
        file="ost_battle_crimson_dynasty.ogg", label="Crimson Dynasty", bpm=150.0, tonic=6, scale="hirajoshi", style="taiko", seed=21,
        prog_a=[(0, "m"), (0, "m"), (8, "M"), (7, "m")],
        prog_b=[(3, "M"), (8, "M"), (7, "m"), (0, "m")],
        sections=SECTIONS, rhythm_a="drive", rhythm_b="gallop", lead_base=73, bpm_swing=0.0,
        kick="hard", pres=4.2, bright=3.6, bass_cut=210.0, lead_detune=20.0, rt60=2.2, vol_lead=-12.0),
    "midnight_sonata": dict(
        file="ost_battle_midnight_sonata.ogg", label="Midnight Sonata", bpm=172.0, tonic=9, scale="harm_minor", style="break", seed=31,
        prog_a=[(0, "m"), (8, "M"), (5, "m"), (7, "7")],
        prog_b=[(0, "m"), (3, "M"), (8, "M"), (7, "7")],
        sections=SECTIONS, rhythm_a="stab", rhythm_b="drive", lead_base=76, bpm_swing=0.0,
        kick="psy", bass_cut=520.0, lead_detune=18.0, rt60=1.9, vol_lead=-12.2),
    "starfall_rush": dict(
        file="ost_battle_starfall_rush.ogg", label="Starfall Rush", bpm=160.0, tonic=4, scale="minor", style="trance", seed=41,
        prog_a=[(0, "m"), (8, "M"), (3, "M"), (10, "M")],
        prog_b=[(8, "M"), (10, "M"), (0, "m"), (7, "M")],
        sections=SECTIONS, rhythm_a="anthem", rhythm_b="gallop", lead_base=76, bpm_swing=0.0,
        kick="psy", bass_cut=230.0, lead_detune=24.0, rt60=2.5, vol_lead=-11.4),
    "black_cathedral": dict(
        file="ost_battle_black_cathedral.ogg", label="Black Cathedral", bpm=140.0, tonic=0, scale="phrygian_dom", style="industrial", seed=51,
        prog_a=[(0, "m"), (1, "M"), (0, "m"), (8, "M")],
        prog_b=[(0, "m"), (8, "M"), (7, "dim"), (1, "M")],
        sections=SECTIONS, rhythm_a="gallop", rhythm_b="stab", lead_base=72, bpm_swing=0.0,
        kick="hard", pres=3.4, bright=3.0, bass_cut=300.0, lead_detune=14.0, rt60=2.9, vol_lead=-12.6),
}

# --------------------------------------------------------------------------- harmony / melody helpers


def scale_note(spec, degree):
    sc = SCALES[spec["scale"]]
    base = spec["lead_base"]
    anchor = base - ((base - spec["tonic"]) % 12)
    octv, idx = divmod(int(degree), len(sc))
    return anchor + 12 * octv + sc[idx]


def chord_pcs(spec, chord):
    off, q = chord
    root = (spec["tonic"] + off) % 12
    return root, [(root + i) % 12 for i in CHORDS[q]]


def voice_chord(spec, chord, prev, lo=52, hi=75):
    """Nearest-note voice leading: each chord tone moves to the closest pitch to the previous voicing."""
    root, pcs = chord_pcs(spec, chord)
    center = (sum(prev) / len(prev)) if prev else 63.0
    out = []
    for pc in pcs:
        cands = [n for n in range(lo, hi + 1) if n % 12 == pc]
        out.append(min(cands, key=lambda n: abs(n - center)))
    return sorted(set(out))


def bass_root(spec, chord):
    root, _ = chord_pcs(spec, chord)
    n = 24 + root
    while n < 31:
        n += 12
    return n


def snap_to_chord(note, pcs, max_move=2):
    best, bd = note, 99
    for d in range(-max_move, max_move + 1):
        if (note + d) % 12 in pcs and abs(d) < bd:
            best, bd = note + d, abs(d)
    return best


def make_contour(rng, n, lo=-3, hi=5):
    cur, out = 0, []
    for _ in range(n):
        out.append(cur)
        step = rng.choice((-2, -1, -1, 0, 1, 1, 2))
        pull = -1 if cur > 3 else (1 if cur < -1 else 0)
        cur = max(lo, min(hi, cur + step + (pull if rng.random() < 0.55 else 0)))
    return out


def make_motif(rng, rhythm_name):
    onsets = RHYTHMS[rhythm_name]
    cont = make_contour(rng, len(onsets))
    cont[0] = 0 if rng.random() < 0.7 else 2
    cont[-1] = rng.choice((0, 2, 4))  # land on a stable degree
    notes = []
    for i, st in enumerate(onsets):
        nxt = onsets[i + 1] if i + 1 < len(onsets) else 32
        notes.append((st, cont[i], max(1.0, min(7.0, nxt - st - 0.35))))
    return notes


def render_motif(spec, motif, chords_by_bar, bar_offset, shift=0, octave=0, tail_shift=0, vel=1.0):
    """Instantiate a 2-bar motif starting at local bar `bar_offset`; returns (step, midi, vel, gate)."""
    out = []
    for st, deg, gate in motif:
        bar = bar_offset + st // 16
        _, pcs = chord_pcs(spec, chords_by_bar[bar % len(chords_by_bar)])
        d = deg + shift + (tail_shift if st >= 16 else 0)
        midi = scale_note(spec, d) + 12 * octave
        if st % 8 == 0 or gate >= 4.0:
            midi = snap_to_chord(midi, pcs)
        v = (0.98 if st % 8 == 0 else 0.86 if st % 4 == 0 else 0.76) * vel
        out.append((bar_offset * 16 + st, midi, v, gate))
    return out


# --------------------------------------------------------------------------- drum kit


def make_kit(spec):
    k = {}
    root_hz = float(ss.midi_to_hz(36 + spec["tonic"]))
    if spec["kick"] == "hard":
        k["kick"] = ss.make_kick_hard_techno(root_hz=min(54.0, root_hz), punch=1.2, decay_s=0.23, grit=2.0)
    elif spec["kick"] == "psy":
        k["kick"] = ss.make_kick_psy(root_hz=min(56.0, max(44.0, root_hz)), decay_s=0.14)
    else:
        k["kick"] = ss.make_kick_909(root_hz=48.0, punch=1.05, decay_s=0.27, drive=1.4)
    sd = spec["seed"] * 10
    k["snare"] = (ss.make_snare_breakbeat(pitch_hz=232.0, decay_s=0.16, seed=sd + 1) if spec["style"] in ("break", "taiko")
                  else ss.make_snare_industrial(pitch_hz=205.0, decay_s=0.2, crisp=1.15, seed=sd + 1))
    k["ghost"] = ss.make_break_ghost(pitch_hz=270.0, decay_s=0.07, seed=sd + 2)
    k["clap"] = ss.make_clap_909(decay_s=0.2, seed=sd + 3)
    k["chh"] = ss.make_hat_metallic(open_hat=False, decay_s=0.032, pitch_scale=1.15, seed=sd + 4)
    k["ohh"] = ss.make_hat_metallic(open_hat=True, decay_s=0.2, pitch_scale=1.08, seed=sd + 5)
    k["perc"] = ss.make_metallic_perc(base_hz=640.0, decay_s=0.12, seed=sd + 6)
    k["crash"] = ss.make_crash_cymbal(decay_s=1.7, seed=sd + 7)
    k["zap"] = ss.make_laser_zap(start_hz=2600.0, end_hz=140.0, decay_s=0.12)
    k["sub"] = ss.make_sub_drop(128.0, 34.0, 0.9)
    k["tom_hi"] = make_tom_fill(start_hz=210.0, end_hz=96.0, decay_s=0.18)
    k["tom_lo"] = make_tom_fill(start_hz=118.0, end_hz=52.0, decay_s=0.3)
    k["taiko"] = make_tom_fill(start_hz=96.0, end_hz=44.0, decay_s=0.46)
    k["anvil"] = ss.make_anvil_clang(base_hz=470.0, decay_s=0.3, seed=sd + 8)
    return k


# --------------------------------------------------------------------------- section renderer

SECTION_TRIM_DB = {"intro": -4.0, "build": -1.8, "drop": 0.0, "break": -6.5, "drop2": 1.0, "outro": -4.0}
BREAK_KICKS = ([0, 6, 10], [0, 3, 10], [0, 6, 10, 14], [0, 5, 10, 13])


def _stereo(x):
    return ss.make_stereo(x, 0.0) if x.ndim == 1 else x


def render_section(spec, kit, motifs, kind, nb, sec_idx, rng, state):
    bpm = spec["bpm"]
    step_dur = 60.0 / bpm / 4.0
    n_bars = nb
    total_bars = nb + TAIL_BARS
    total = int(round(total_bars * 16 * step_dur * SR))
    style = spec["style"]
    drop = kind in ("drop", "drop2")
    prog = spec["prog_b"] if kind in ("drop2", "break") else spec["prog_a"]
    chords_by_bar = [prog[b % len(prog)] for b in range(n_bars)]
    sw = spec.get("bpm_swing", 0.0)

    def T(step):
        return int(round(step * step_dur * SR))

    def jit(amount=0.03):
        return rng.uniform(-amount, amount)

    mix = np.zeros((total, 2))
    delay_in = np.zeros((total, 2))
    reverb_in = np.zeros((total, 2))
    kick_bus = np.zeros((total, 2))
    drum_bus = np.zeros((total, 2))
    fx_bus = np.zeros((total, 2))
    kick_idx = []

    def kick_at(step, g=1.0):
        i = T(step)
        place_mono(kick_bus, kit["kick"], i, gain=g)
        kick_idx.append(i)

    # ------------------------------------------------ drums
    if drop:
        place_stereo(fx_bus, kit["crash"], 0, gain=0.8)
        place_mono(fx_bus, kit["sub"], 0, gain=0.8)
    elif kind in ("outro", "intro", "break"):
        place_stereo(fx_bus, kit["crash"], 0, gain=0.45)

    for bar in range(n_bars):
        last4 = (bar % 4 == 3)
        last8 = (bar % 8 == 7)
        bar_st = bar * 16
        for s in range(16):
            st = bar_st + s
            swing = sw if s % 2 == 1 else 0.0
            if kind == "break":
                if s % 4 == 2:
                    place_mono(drum_bus, kit["chh"], T(st + swing), gain=0.28 * rng.uniform(.85, 1.0), pan=0.3 if (s // 4) % 2 else -0.3)
                if s == 0 and bar % 2 == 0:
                    place_mono(drum_bus, kit["perc"], T(st), gain=0.34)
                if last4 and s >= 12:
                    place_mono(drum_bus, kit["tom_hi"] if s % 2 == 0 else kit["tom_lo"], T(st), gain=0.3 + 0.05 * (s - 12), pan=-0.3 + 0.2 * (s - 12))
                continue
            if kind == "build":
                prog_ = bar / max(1, n_bars - 1)
                if bar == n_bars - 1:
                    # snare roll accelerates 8ths -> 16ths -> 32nds, with a one-beat dropout before the drop
                    if s < 12:
                        div = 4 if s < 4 else (2 if s < 8 else 1)
                        if s % div == 0:
                            place_mono(drum_bus, kit["snare"], T(st), gain=0.35 + 0.6 * s / 12.0)
                        if s >= 8:
                            place_mono(drum_bus, kit["snare"], T(st + 0.5), gain=0.45 + 0.4 * s / 12.0)
                    continue
                if s % 4 == 0:
                    kick_at(st, 0.9)
                if s % 2 == 0:
                    place_mono(drum_bus, kit["chh"], T(st), gain=0.3 + 0.25 * prog_)
                if bar >= n_bars - 2 and s % 2 == 1:
                    place_mono(drum_bus, kit["snare"], T(st), gain=0.2 + 0.3 * prog_)
                continue
            if kind in ("intro", "outro"):
                if s % 4 == 0:
                    kick_at(st, 0.95)
                if s % 4 == 2:
                    place_mono(drum_bus, kit["chh"], T(st + swing), gain=0.4, pan=0.25)
                elif s % 2 == 1 and bar % 2 == 1:
                    place_mono(drum_bus, kit["chh"], T(st + swing), gain=0.2, pan=-0.25)
                if bar % 4 == 3 and s == 12:
                    place_mono(drum_bus, kit["snare"], T(st), gain=0.5)
                if bar == n_bars - 1 and s >= 12:
                    place_mono(drum_bus, kit["tom_hi"] if s % 2 == 0 else kit["tom_lo"], T(st), gain=0.32 + 0.05 * (s - 12))
                continue

            # ---- drop / drop2
            if style == "break":
                pat = BREAK_KICKS[bar % 4] if not (last8 and s >= 12) else BREAK_KICKS[0]
                if s in pat:
                    kick_at(st)
                if s in (4, 12):
                    place_mono(drum_bus, kit["snare"], T(st), gain=0.92)
                    place_stereo(drum_bus, kit["clap"], T(st), gain=0.45)
                if s in (7, 9, 15) and rng.random() < 0.75:
                    place_mono(drum_bus, kit["ghost"], T(st + jit()), gain=0.34 * rng.uniform(.7, 1.1), pan=rng.uniform(-.3, .3))
                place_mono(drum_bus, kit["chh"], T(st + jit()), gain=(0.46 if s % 2 else 0.26) * rng.uniform(.85, 1.05), pan=-0.3 if s % 2 else 0.3)
                if s in (2, 10):
                    place_mono(drum_bus, kit["ohh"], T(st), gain=0.45, pan=0.28)
            else:
                if s % 4 == 0:
                    kick_at(st, 1.0)
                if style == "industrial" and s == 14 and bar % 2 == 1:
                    kick_at(st, 0.8)
                if s in (4, 12):
                    place_mono(drum_bus, kit["snare"], T(st), gain=0.88, pan=-0.04)
                    place_stereo(drum_bus, kit["clap"], T(st), gain=0.78)
                if s % 4 == 2:
                    place_mono(drum_bus, kit["ohh"], T(st + swing), gain=0.62, pan=0.24)
                else:
                    place_mono(drum_bus, kit["chh"], T(st + swing + jit()), gain=(0.5 if s % 2 else 0.32) * rng.uniform(.85, 1.05), pan=-0.28 if s % 2 == 0 else 0.28)
                if kind == "drop2" and s in (3, 11) and bar % 2 == 0:
                    place_mono(drum_bus, kit["perc"], T(st), gain=0.36, pan=-0.4 if s == 3 else 0.4)
                if style == "taiko":
                    if s in (6, 10, 14) and bar % 2 == 0:
                        place_mono(drum_bus, kit["taiko"], T(st), gain=0.58, pan=-0.15)
                    if s == 0 and bar % 4 == 0:
                        place_stereo(drum_bus, kit["anvil"], T(st), gain=0.42)
                if kind == "drop2" and bar % 4 == 1 and s in (6, 14):
                    place_mono(drum_bus, kit["zap"], T(st), gain=0.4, pan=-0.5 if s == 6 else 0.5)
                if last4 and s >= 12:  # fills
                    if last8:
                        place_mono(drum_bus, kit["snare"], T(st), gain=0.5 + 0.12 * (s - 12))
                        place_mono(drum_bus, kit["snare"], T(st + 0.5), gain=0.35 + 0.12 * (s - 12))
                    else:
                        place_mono(drum_bus, kit["tom_hi"] if s % 2 == 0 else kit["tom_lo"], T(st), gain=0.46, pan=-0.4 + 0.27 * (s - 12))
        if drop and bar % 4 == 0 and bar > 0:
            place_stereo(fx_bus, kit["crash"], T(bar_st), gain=0.45)

    if kind == "build":
        riser = ss.make_riser_sweep(n_bars * 16 * step_dur, start_hz=260.0, end_hz=11500.0, seed=spec["seed"] + sec_idx)
        place_stereo(fx_bus, riser, 0, gain=0.62)

    sc_env = ss.make_sidechain_envelope(kick_idx, total, release_sec=0.11, depth=0.66) if kick_idx else np.ones(total)

    kick_bus = ss.biquad_peaking(kick_bus, 250.0, -2.6, q=1.2)
    kick_bus = ss.biquad_peaking(kick_bus, 3800.0, 2.2, q=1.0)
    route_stem(mix, delay_in, reverb_in, kick_bus, target_db=-12.0)
    del kick_bus
    drum_bus = parallel_drum_smash(drum_bus, mix=0.30)
    drum_bus = ss.biquad_highshelf(drum_bus, 7400.0, 2.2, q=0.7)
    route_stem(mix, delay_in, reverb_in, drum_bus, target_db=-13.6, rev_send=0.16)
    del drum_bus
    route_stem(mix, delay_in, reverb_in, fx_bus, target_db=-19.5, rev_send=0.4)
    del fx_bus

    # ------------------------------------------------ harmony: pad / choir (voice-led)
    vchords, prev = [], state.get("prev")
    for ch in chords_by_bar:
        v = voice_chord(spec, ch, prev)
        vchords.append(v)
        prev = v
    state["prev"] = prev
    pad_events = [(b * 16, vchords[b], 0.8 if kind != "build" else 0.6 + 0.3 * b / max(1, n_bars), 16.0) for b in range(n_bars)]
    cut_curve = make_macro_curve(total, [(0.0, 0.55 if kind in ("intro", "build") else 1.0),
                                         (n_bars / total_bars, 1.35 if kind == "intro" else 1.0), (1.0, 1.0)])
    pad = ss.synth_gothic_pad(pad_events, step_dur, total, cutoff_base=1250.0, organ_mix=0.3, detune=15.0,
                              attack=0.22, release=0.5, cutoff_macro=cut_curve)
    route_stem(mix, delay_in, reverb_in, pad, target_db=-18.0 if drop else -15.6, sc_env=sc_env, sc_amt=0.7, rev_send=0.4)
    del pad
    if kind in ("break", "drop2", "outro", "build") or style in ("trance", "industrial"):
        gate = [1.0, 0.0, 0.9, 0.0, 0.7, 0.0, 0.95, 0.5, 1.0, 0.0, 0.85, 0.0, 0.7, 0.9, 0.0, 0.95]
        choir = ss.synth_cathedral_choir([(b * 16, vchords[b], 0.85, 15.6) for b in range(n_bars)], step_dur, total,
                                         cutoff_base=2000.0, attack=0.10, release=0.3)
        if drop and style in ("trance", "synthwave", "break"):
            choir = ss.fx_trance_gate(choir, step_dur, gate, smooth_ms=4.0, depth=0.8)
        route_stem(mix, delay_in, reverb_in, choir, target_db=-18.0, sc_env=sc_env, sc_amt=0.6, rev_send=0.45)
        del choir

    # ------------------------------------------------ bass
    bnotes = []
    for bar in range(n_bars):
        r = bass_root(spec, chords_by_bar[bar])
        if kind == "break":
            if bar % 2 == 0:
                bnotes.append((bar * 16, r, 0.9, 30.0))
            continue
        if kind == "build" and bar == n_bars - 1:
            continue
        if kind in ("intro", "outro") and bar < n_bars // 2:
            continue
        for s in range(16):
            if style == "synthwave":
                if s % 2 == 0:
                    bnotes.append((bar * 16 + s, r + (12 if s in (6, 14) else 0), 0.95 if s % 4 == 0 else 0.74, 1.8))
            elif style == "break":
                if s in (0, 3, 6, 7, 10, 14):
                    bnotes.append((bar * 16 + s, r + (12 if s in (7, 14) else 0), 0.95, 3.0 if s in (0, 10) else 1.6))
            else:  # trance / taiko / industrial: rolling off-beat 16ths against the four-on-floor
                if s % 4 == 0:
                    continue
                oct_off = 12 if s in (7, 15) or (kind == "drop2" and s == 11) else 0
                bnotes.append((bar * 16 + s, r + oct_off, 0.95 if s % 4 == 2 else 0.74, 0.8))
    if bnotes:
        if style == "break":
            bs = ss.synth_reese_bass(bnotes, step_dur, total, cutoff_base=spec["bass_cut"], detune_cents=26.0, drive=2.2)
        elif style == "synthwave":
            bs = ss.synth_rolling_bass(bnotes, step_dur, total, cutoff_base=spec["bass_cut"], env_mod=900.0, sub_mix=0.32, res=0.2, drive=1.4)
        else:
            bs = ss.synth_psy_bass(bnotes, step_dur, total, cutoff_base=spec["bass_cut"], env_mod=2700.0, decay_s=0.038,
                                   sub_mix=0.5, res=0.3, drive=1.6)
        route_stem(mix, delay_in, reverb_in, _stereo(bs), target_db=-12.4)
        del bs

    # ------------------------------------------------ arp (chord-tone patterns that change every 4 bars)
    if kind != "break" or style == "synthwave":
        pats = [[0, 2, 1, 3, 2, 3, 1, 2, 0, 3, 2, 1, 3, 2, 3, 1], [0, 1, 2, 3, 4, 3, 2, 1, 0, 1, 2, 3, 4, 3, 2, 1],
                [0, 4, 2, 5, 1, 4, 3, 5, 0, 4, 2, 5, 1, 4, 3, 5]]
        arp_notes = []
        for bar in range(n_bars):
            tones = vchords[bar]
            ext = tones + [t + 12 for t in tones] + [tones[0] + 24]
            pat = pats[(bar // 4 + sec_idx) % len(pats)]
            for s in range(16):
                if kind in ("intro", "outro") and bar % 2 == 0 and s % 2 == 1:
                    continue
                oct_up = 12 if (kind == "drop2" and bar % 8 >= 4) else 0
                arp_notes.append((bar * 16 + s + (sw if s % 2 else 0.0), ext[pat[s] % len(ext)] + oct_up,
                                  0.92 if s % 4 == 0 else 0.7, 0.7))
        arp_cut = make_macro_curve(total, [(0.0, 0.7 if kind in ("intro", "build") else 1.0),
                                           (n_bars / total_bars, 1.5 if kind in ("intro", "build") else 1.0), (1.0, 1.0)])
        arp = ss.synth_arp_pluck(arp_notes, step_dur, total, cutoff_base=1150.0, env_mod=5200.0, decay_s=0.09, fm_amt=0.5,
                                 pan_swing=0.8, cutoff_macro=arp_cut)
        route_stem(mix, delay_in, reverb_in, arp, target_db=-16.4 if drop else -15.4, sc_env=sc_env, sc_amt=0.4, dly_send=0.5, rev_send=0.3)
        del arp

    # ------------------------------------------------ melody
    lead_notes, bell_notes = [], []
    if drop:
        ma, mb = motifs["A"], motifs["B"]
        for pair in range(n_bars // 2):
            ph = pair % 4
            off = pair * 2
            if kind == "drop":
                if ph == 0:
                    lead_notes += render_motif(spec, ma, chords_by_bar, off)
                elif ph == 1:
                    lead_notes += render_motif(spec, ma, chords_by_bar, off, tail_shift=2)
                elif ph == 2:
                    lead_notes += render_motif(spec, ma, chords_by_bar, off, shift=1)
                else:
                    lead_notes += render_motif(spec, mb, chords_by_bar, off)
            else:  # drop2: raised, answered phrases and a bigger closing phrase with a bell octave echo
                if ph in (0, 2):
                    lead_notes += render_motif(spec, mb, chords_by_bar, off, shift=2)
                elif ph == 1:
                    lead_notes += render_motif(spec, ma, chords_by_bar, off, shift=2, tail_shift=2)
                else:
                    lead_notes += render_motif(spec, ma, chords_by_bar, off, shift=4)
                    bell_notes += render_motif(spec, ma, chords_by_bar, off, octave=1, vel=0.7)
    elif kind == "break":
        for pair in range(n_bars // 2):
            bell_notes += render_motif(spec, motifs["C"], chords_by_bar, pair * 2, shift=(pair % 2) * 2, vel=0.95)
            if pair == n_bars // 2 - 1:  # foreshadow the main motif softly at the end of the breakdown
                lead_notes += render_motif(spec, motifs["A"], chords_by_bar, pair * 2, shift=-2, vel=0.6)
    elif kind == "outro":
        bell_notes += render_motif(spec, motifs["C"], chords_by_bar, 0, vel=0.8)

    if lead_notes:
        if style == "industrial" and drop:
            ld = ss.synth_hoover_stab([(a, b, c, min(d, 2.0)) for a, b, c, d in lead_notes], step_dur, total, cutoff_base=1900.0,
                                      pitch_env_semi=5.0, detune_cents=30.0, res=0.3, drive=1.9)
        else:
            ld = ss.synth_supersaw_lead(lead_notes, step_dur, total, detune=spec["lead_detune"], cutoff=5000.0, env_mod=4200.0, res=0.28,
                                        attack=0.004, release=0.15, glide_ms=18.0, vibrato_hz=5.7, vibrato_cents=9.0)
        ld = ss.biquad_peaking(ld, 3300.0, 2.4, q=0.85)
        route_stem(mix, delay_in, reverb_in, ld, target_db=spec["vol_lead"], sc_env=sc_env, sc_amt=0.24, dly_send=0.56, rev_send=0.36)
        del ld
    if bell_notes:
        bl = synth_fm_gothic_bell(bell_notes, step_dur, total, decay_s=0.7 if kind == "break" else 0.5,
                                  mod_ratio=3.01 if style == "taiko" else 2.76, mod_index=3.0, pan_spread=0.6)
        route_stem(mix, delay_in, reverb_in, bl, target_db=-14.0, sc_env=sc_env if drop else None, sc_amt=0.2, dly_send=0.5, rev_send=0.5)
        del bl

    # counter-melody / texture layers
    if kind == "drop2" or (kind == "drop" and style in ("break", "industrial")):
        cl = []
        for bar in range(n_bars):
            tones = vchords[bar]
            if style == "break":  # baroque harpsichord arpeggios (Castlevania-style counterpoint)
                for s in range(16):
                    if s % 2 == 0 or bar % 4 == 3:
                        cl.append((bar * 16 + s, tones[(s // 2) % len(tones)] + 24 - (12 if s % 8 >= 4 else 0), 0.66, 0.9))
            elif style == "industrial":
                for s in (0, 3, 6, 10, 12):
                    cl.append((bar * 16 + s, bass_root(spec, chords_by_bar[bar]) + 24, 0.7, 0.6))
            else:
                for s in (2, 6, 10, 14):
                    cl.append((bar * 16 + s, tones[(s // 4) % len(tones)] + 24, 0.62, 1.4))
        cs = ss.synth_gothic_clav(cl, step_dur, total, bright=1.0 if style == "break" else 0.85, pan_spread=0.7)
        route_stem(mix, delay_in, reverb_in, cs, target_db=-17.0, sc_env=sc_env, sc_amt=0.3, dly_send=0.42, rev_send=0.3)
        del cs
    if style == "industrial" and drop:
        rn = []
        for bar in range(n_bars):
            r = bass_root(spec, chords_by_bar[bar]) + 12
            for s in (0, 1, 3, 4, 6, 8, 9, 11, 12, 14):
                rn.append((bar * 16 + s, r + (0 if s < 8 else 1), 0.9 if s % 4 == 0 else 0.74, 0.7))
        rf = ss.synth_industrial_riff(rn, step_dur, total, cutoff_base=1700.0, drive=4.0, stereo_width=0.85)
        route_stem(mix, delay_in, reverb_in, rf, target_db=-15.5, sc_env=sc_env, sc_amt=0.3, rev_send=0.14)
        del rf
    if style == "trance" and kind == "drop2":
        gate = [1.0, 0.0, 0.9, 0.65, 0.0, 0.95, 0.0, 0.85, 1.0, 0.7, 0.0, 0.9, 0.65, 0.0, 0.95, 0.0]
        stabs = synth_gated_stabs([(b * 16, vchords[b], 0.8, 16) for b in range(n_bars)], step_dur, total, gate,
                                  cutoff_base=2200.0, detune=22.0)
        route_stem(mix, delay_in, reverb_in, stabs, target_db=-17.0, sc_env=sc_env, sc_amt=0.5, rev_send=0.25)
        del stabs

    # ------------------------------------------------ sends
    dly = ss.fx_pingpong_delay(delay_in, bpm=bpm, div_beats=0.75, feedback=0.42, damp=0.3, hp_hz=380.0)
    del delay_in
    mix += ss.apply_sidechain(dly, sc_env, amount=0.5) * 0.42
    del dly
    rev = ss.fx_reverb_stereo(reverb_in, rt60=spec["rt60"], damp=0.35, predelay_ms=22.0, hp_hz=280.0)
    del reverb_in
    mix += ss.apply_sidechain(rev, sc_env, amount=0.5) * 0.36
    del rev, sc_env
    mix *= 10.0 ** (SECTION_TRIM_DB[kind] / 20.0)  # arrangement dynamics: breakdowns breathe, drops hit
    return mix


# --------------------------------------------------------------------------- track assembly


def build_track(key):
    spec = TRACKS[key]
    t0 = time.time()
    rng = random.Random(spec["seed"])
    step_dur = 60.0 / spec["bpm"] / 4.0
    total_bars = sum(b for _, b in spec["sections"])
    loop_samples = int(round(total_bars * 16 * step_dur * SR))
    timeline = np.zeros((loop_samples + int(round(TAIL_BARS * 16 * step_dur * SR)) + 8, 2))
    kit = make_kit(spec)
    motifs = {
        "A": make_motif(random.Random(spec["seed"] + 1), spec["rhythm_a"]),
        "B": make_motif(random.Random(spec["seed"] + 2), spec["rhythm_b"]),
        "C": make_motif(random.Random(spec["seed"] + 3), "long"),
    }
    state = {}
    bar0 = 0
    for si, (kind, nb) in enumerate(spec["sections"]):
        sec = render_section(spec, kit, motifs, kind, nb, si, rng, state)
        off = int(round(bar0 * 16 * step_dur * SR))
        n = min(len(sec), len(timeline) - off)
        timeline[off:off + n] += sec[:n]
        del sec
        gc.collect()
        bar0 += nb
        print("  [%s] %-6s %2d bars done (%.0fs)" % (key, kind, nb, time.time() - t0), flush=True)
    mastered = ss.master_seamless_loop(
        timeline, loop_samples, target_rms_db=-9.9, ceiling_db=-3.2, stereo_width=1.30,
        mono_bass_hz=110.0, bright_db=spec.get("bright", 2.0), mid_carve_db=-2.4, sub_boost_db=spec.get("sub_boost", 1.8), pres_db=spec.get("pres", 1.7))
    del timeline
    os.makedirs(AUDIO_DIR, exist_ok=True)
    out = os.path.join(AUDIO_DIR, spec["file"])
    ss.save_ogg_vorbis(out, mastered, quality=OST_VORBIS_Q)
    ss.analyze_audio(mastered, label="%s (%s %.0f BPM, %d bars)" % (spec["file"], spec["label"], spec["bpm"], total_bars))
    del mastered
    gc.collect()
    return out


def main(argv):
    for k in (argv or list(TRACKS)):
        print("Building", k, flush=True)
        build_track(k)


if __name__ == "__main__":
    main(sys.argv[1:])
