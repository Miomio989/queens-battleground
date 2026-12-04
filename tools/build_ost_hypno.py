"""Hypnotic dark OST remakes (v0.00.0.14): three full-length arrangements that replace the 25-second legacy loops.

  python tools/build_ost_hypno.py [hypnotic_descent cathedral_static chrome_oblivion] [--quick]

Re-uses the studio of tools/build_ost_dark.py and adds:
  * 303-style acid voice: resonant RBJ low-pass, per-step accent and portamento slides, section-driven filter opening
  * hypnotic 3-against-4 arpeggio (period-3 pitch cycle over a 16-step grid -> phasing every three bars)
  * rolling off-beat sub bass with ghost 16ths, side-chained to the actual kick grid
  * gated trance super-saw chords (trance gate), choir breakdowns, dark-wave octave-arp bass, gated reverb snare
  * riser / reverse-impact transitions, accelerating snare rolls, tom fills; seamless loop (tail folded onto head)
All randomness is seeded: output is deterministic.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ost_dark as bd  # noqa: E402
from build_ost_dark import SR, Bus, filt, midi, soft, noise, normalize  # noqa: E402

AUDIO = bd.AUDIO
MINOR = (0, 2, 3, 5, 7, 8, 10)
SECTIONS = ("intro", "build", "drop", "break", "build2", "drop2", "outro")
BARS = (4, 4, 12, 4, 4, 12, 4)

TRACKS = {
    "hypnotic_descent": dict(file="ost_battle_hypnotic_descent.ogg", title="HYPNOTIC DESCENT (156 BPM)", bpm=156, root=30, prog=[0, 0, -2, -4, 0, 0, 3, -2],
                             style="acid", seed=611, replaces="ost_battle_crimson_protocol.ogg"),
    "cathedral_static": dict(file="ost_battle_cathedral_static.ogg", title="CATHEDRAL OF STATIC (140 BPM)", bpm=140, root=33, prog=[0, 0, -4, -4, -2, -2, -5, -7],
                             style="trance", seed=612, replaces="ost_battle_astral_hyperdrive.ogg"),
    "chrome_oblivion": dict(file="ost_battle_chrome_oblivion.ogg", title="CHROME OBLIVION (128 BPM)", bpm=128, root=38, prog=[0, -4, 3, -2, 0, -4, -2, -2],
                            style="wave", seed=613, replaces="ost_battle_obsidian_motorway.ogg"),
}


def rbj_lp(x, fc, q):
    fc = float(np.clip(fc, 60.0, SR * 0.45))
    w0 = 2 * math.pi * fc / SR
    al = math.sin(w0) / (2 * q)
    c = math.cos(w0)
    b = [(1 - c) / 2, 1 - c, (1 - c) / 2]
    a = [1 + al, -2 * c, 1 - al]
    return signal.lfilter([v / a[0] for v in b], [1.0, a[1] / a[0], a[2] / a[0]], x).astype(np.float32)


def acid(note, dur, fc_hi, fc_lo, q=9.0, accent=False, prev_note=None, amp=1.0, square=False):
    f = float(midi(note))
    n = int((dur + 0.07) * SR)
    t = np.arange(n) / SR
    fa = np.full(n, f)
    if prev_note is not None:
        fp = float(midi(prev_note))
        fa = f * (fp / f) ** np.exp(-t / 0.042)
    ph = (np.cumsum(fa) / SR) % 1.0
    s = (np.where(ph < 0.5, 1.0, -1.0) if square else (2 * ph - 1)).astype(np.float32)
    e = np.exp(-t / (0.20 if accent else 0.11)).astype(np.float32)
    hi = rbj_lp(s, fc_hi * (1.6 if accent else 1.0), q)
    lo = rbj_lp(s, fc_lo, q * 0.8)
    y = soft((hi * e + lo * (1 - e)) * (1.7 if accent else 1.0), 2.6)
    env = np.minimum(1.0, t / 0.002) * np.where(t < dur, 1.0, np.exp(-(t - dur) / 0.02))
    return (y * env * amp * (1.25 if accent else 1.0)).astype(np.float32)


def gated_supersaw(notes, dur, gate, bright=5200.0, amp=1.0, seed=0):
    n = int((dur + 0.2) * SR)
    s = np.zeros(n, np.float32)
    for k, nt in enumerate(notes):
        s += bd.osc_saw(float(midi(nt)), n, (-22.0, -14.0, -6.0, 0.0, 6.0, 14.0, 22.0), seed + k * 3)
    s = filt(s / len(notes), "lp", bright, 2)
    return (s * gate[:n] * amp).astype(np.float32) if len(gate) >= n else (s[:len(gate)] * gate * amp).astype(np.float32)


def build(key, quick=False):
    cfg = TRACKS[key]
    bpm, style = cfg["bpm"], cfg["style"]
    spb = 60.0 / bpm
    step = spb / 4.0
    bar_s = spb * 4
    bars = BARS if not quick else (1, 1, 2, 1, 1, 2, 1)
    total = sum(bars)
    N = int(total * bar_s * SR)
    NT = N + int(2 * bar_s * SR)
    rng = np.random.default_rng(cfg["seed"])
    root, prog = cfg["root"], cfg["prog"]
    drums, bass, music, padb, fxb, perc, lead_b = (Bus(NT) for _ in range(7))
    kick_hits = []

    K = bd.kick(**dict(acid=dict(drive=4.6, tau=0.23, f1=44.0), trance=dict(drive=3.0, tau=0.18, f1=48.0),
                       wave=dict(drive=2.2, tau=0.20, f1=52.0, f0=175.0))[style])
    CL, SN = bd.clap(), bd.snare(tone=175)
    HC, HO = bd.hat(False, 8200.0), bd.hat(True, 7000.0)
    CLG = [bd.clang(360 + 70 * i, 0.45 + 0.1 * i, 4.5 + i, 70 + i) for i in range(4)]
    TOMS = [bd.tom(f) for f in (210, 160, 118, 86)]
    IMP = bd.impact()

    # acid phrase generator (16 steps): (semitone offset, rest, accent, slide)
    def acid_phrase(prev=None):
        if prev is not None:
            ph = [list(p) for p in prev]
            for _ in range(3):
                i = int(rng.integers(0, 16))
                ph[i] = [int(rng.choice([0, 0, 3, 7, 10, 12, 5, 15])), bool(rng.random() < 0.2), bool(rng.random() < 0.3), bool(rng.random() < 0.2)]
            return ph
        return [[int(rng.choice([0, 0, 0, 3, 7, 10, 12, 5])), bool(rng.random() < 0.22), bool(rng.random() < 0.25), bool(rng.random() < 0.18)] for _ in range(16)]

    phrase = acid_phrase()
    bar_list = []
    for si, b in enumerate(bars):
        bar_list += [(SECTIONS[si], i, b) for i in range(b)]
    pad_prev = None
    for bi, (sec, bsub, blen) in enumerate(bar_list):
        t0 = bi * bar_s
        off = prog[bi % len(prog)]
        drop = sec in ("drop", "drop2")
        build_ = sec in ("build", "build2")
        last = bsub == blen - 1
        rootn = root + off
        base = root + 24 + off
        pool = [base, base + 3, base + 7, base + 12, base + 15, base + 19, base + 24]

        def at(stp, extra=0.0):
            return int((t0 + stp * step + extra + float(rng.normal(0, 0.0005))) * SR)

        vel = lambda: float(rng.uniform(0.88, 1.0))  # noqa: E731
        kick_on = (sec in ("build", "drop", "build2", "drop2")) or (sec == "intro" and bsub >= 1) or (sec == "outro" and bsub < blen - 1)
        if kick_on:
            for st in (0, 4, 8, 12):
                if build_ and bsub < 2 and st not in (0, 8):
                    continue
                p = at(st)
                drums.put(K, p, 0.95 * vel())
                kick_hits.append(p)
        if sec == "break" and last:
            p = at(0)
            drums.put(K, p, 0.9)
            kick_hits.append(p)
        # snare/clap, hats, metal
        if drop or (sec == "build2" and bsub >= 2):
            for st in (4, 12):
                drums.put(CL, at(st), 0.72 * vel())
                if style == "wave":
                    drums.put(SN, at(st), 0.85 * vel(), pan=0.0)
        if build_ and last:
            for i, stp in enumerate((0, 2, 4, 6, 8, 10, 11, 12, 13, 14, 15)):
                drums.put(CL, at(stp), (0.35 + 0.05 * i) * vel(), pan=(-1) ** i * 0.25)
        if sec in ("intro", "build", "drop", "build2", "drop2", "outro") and sec != "break":
            dense = 16 if (drop or build_) else 8
            for st in range(0, 16, 16 // dense):
                v = (0.55, 0.30, 0.62, 0.34)[st % 4] if drop else 0.35
                drums.put(HC, at(st), v * vel(), pan=0.3 if st % 8 < 4 else -0.3)
        if drop or (sec == "intro" and bsub >= 2):
            for st in (2, 6, 10, 14):
                drums.put(HO, at(st), 0.5 * vel())
        if drop and style != "wave":
            for j, st in enumerate((3, 11) if bsub % 2 == 0 else (3, 7, 11)):
                perc.put(CLG[(bi + j) % 4], at(st), 0.20, pan=0.5 * (-1) ** (bi + j))
        if drop and last:
            for j, st in enumerate((12, 13, 14, 15)):
                drums.put(TOMS[j], at(st), 0.72 * vel(), pan=0.45 - 0.3 * j)
        if sec == "drop" and bsub == 0 or sec == "drop2" and bsub == 0:
            fxb.put(IMP, at(0), 0.85)
        if build_ and last:
            rl = riser(bar_s * 2 if bsub >= 1 else bar_s)
            fxb.put(rl, at(0) - int((bar_s if bsub >= 1 else 0) * SR), 0.5)

        # ---------- bass: rolling off-beat sub with ghost 16ths
        if kick_on and (drop or build_ or sec in ("intro", "outro")):
            bn = rootn
            for st in (2, 6, 10, 14):
                bass.put(bd.bass_note(bn + (12 if (style == "acid" and st == 14 and bsub % 2) else 0), step * 1.7, cutoff=380, res_env=1500 if drop else 700,
                                      amp=0.85, dirty=2.2 if style == "acid" else 1.6), at(st), vel())
            if style == "acid" and drop:
                for st in (3, 7, 11, 15):
                    bass.put(bd.bass_note(bn, step * 0.55, cutoff=300, res_env=500, amp=0.5, dirty=2.0), at(st), 0.55)
        if style == "wave" and (drop or build_):
            seq = (0, 12, 7, 12, 0, 12, 10, 12, 0, 12, 7, 12, 5, 12, 3, 12)
            for st in range(16):
                bass.put(bd.bass_note(rootn + seq[st], step * 0.9, cutoff=520, res_env=1100, amp=0.62, dirty=1.6, kind="sq"), at(st), 0.75 + 0.2 * (st % 4 == 0))

        # ---------- melodic layer
        open_ = {"intro": 0.15, "build": 0.35 + 0.1 * bsub, "drop": 0.62 + 0.28 * math.sin(bi * 0.7) ** 2, "break": 0.2,
                 "build2": 0.45 + 0.1 * bsub, "drop2": 0.78 + 0.2 * math.sin(bi * 0.55) ** 2, "outro": 0.3}[sec]
        if style == "acid" and (drop or (build_ and bsub >= 2) or (sec == "intro" and bsub >= 2)):
            if bsub % 4 == 0 and bi > 0:
                phrase = acid_phrase(phrase)
            prev = None
            for st in range(16):
                o, rest, acc, sl = phrase[st]
                if rest and not acc:
                    prev = None
                    continue
                nt = rootn + 24 + o
                lead_b.put(acid(nt, step * (1.5 if sl else 0.85), 800 + 3800 * open_, 240 + 300 * open_, q=9.5, accent=acc,
                                prev_note=(prev if sl else None), amp=0.62, square=(bi % 8 >= 4)), at(st), vel() * 0.95)
                prev = nt
        if style == "acid" and (drop or build_) and not (sec == "build" and bsub < 2):
            gst0 = bi * 16
            for st in range(16):
                g = gst0 + st
                idx = (0, 4, 2)[g % 3] + (2 if (g // 3) % 4 == 3 else 0)
                music.put(bd.pluck(pool[min(idx, 6)] + 12, step * 0.8, bright=5200, dark=900, tau=0.055, amp=0.5, seed=g),
                          at(st), 0.55 + 0.25 * ((g % 3) == 0), pan=0.55 * (-1) ** g)
        if style == "trance":
            if drop or build_ or sec == "intro" and bsub >= 2:
                gate = np.ones(int((bar_s + 0.3) * SR), np.float32)
                pat = "x.xx.xx.x.xx.xx." if drop else "x...x...x.x.x..."
                for st, chx in enumerate(pat):
                    a = int(st * step * SR)
                    b = int((st + 1) * step * SR)
                    gate[a:b] = (0.0 if chx == "." else 1.0)
                    if chx != ".":
                        gate[a:a + int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
                gate[int(16 * step * SR):] = 0.0
                if drop or sec == "build2":
                    padb.put(gated_supersaw((base, base + 3, base + 7, base + 12), bar_s, gate, 3400 + 5200 * open_, 1.0, seed=bi), at(0), 1.0)
            if drop:
                arp_idx = (0, 2, 1, 3, 2, 4, 3, 5)
                for st in range(0, 16, 2):
                    lead_b.put(bd.pluck(pool[arp_idx[(st // 2 + bsub) % 8]] + 12, step * 1.6, bright=7800, dark=1800, tau=0.1, amp=0.9, seed=bi * 20 + st),
                               at(st + (1 if st % 4 == 2 else 0)), 0.9, pan=0.4 * (-1) ** (st // 2))
        if style == "wave" and (drop or build_ or sec == "intro" and bsub >= 2):
            for st in (0, 3, 6, 8, 11, 14):
                lead_b.put(bd.lead(pool[(st // 3 + bi) % 6] + 12, step * 1.8, bright=3400 + 3200 * open_, vib=1.0, amp=0.5, seed=bi * 9 + st), at(st), 0.62,
                           pan=0.3 * (-1) ** st)
            if drop:
                for st in range(0, 16, 2):
                    music.put(bd.bell(pool[(st // 2) % 5] + 24, 1.0, 0.4), at(st), 0.35, pan=-0.4 * (-1) ** st)
        # pads / choir
        if sec == "break" or (sec in ("intro", "outro") and bsub % 2 == 0) or (style == "wave" and drop and bsub % 4 == 0):
            ch = [base - 12, base - 12 + 3, base - 12 + 7, base]
            if bsub % 2 == 0 or sec != "break":
                padb.put(bd.pad(ch, bar_s * (2 if sec == "break" else 1.0), bright=1800 + 2200 * open_, amp=0.5, seed=bi), at(0), 0.7)
            if sec == "break":
                padb.put(bd.choir([base, base + 7, base + 12], bar_s * 2, "oo" if bsub < 2 else "ah", 0.5, seed=bi), at(0), 0.6)
        if sec == "break" and bsub == 0:
            padb.put(bd.bell(base + 12, 3.0, 0.8), at(0), 0.5)
        if sec == "break" and last:
            fxb.put(riser(bar_s, 400, 11000, seed=bi), at(0), 0.55)

    # ---------- mix
    sc_bass = bd.sidechain_curve(NT, kick_hits, 0.93, 0.115)
    sc_mus = bd.sidechain_curve(NT, kick_hits, 0.58, 0.14)
    sc_pad = bd.sidechain_curve(NT, kick_hits, 0.80, 0.18)
    bass.apply_gain_curve(sc_bass)
    music.apply_gain_curve(sc_mus)
    lead_b.apply_gain_curve(sc_mus)
    padb.apply_gain_curve(sc_pad)
    drums_st = drums.stereo()
    kt = np.zeros(NT, np.float32)
    for h in kick_hits:
        e = min(NT, h + len(K))
        kt[h:e] += K[:e - h]
    rum = bd.rumble_from(kt, 1.0 if style != "wave" else 0.35, 125.0) * sc_bass * (0.0 if style == "wave" else 1.0)
    rum_st = np.stack([rum, rum], 1) * (0.26 if style == "acid" else 0.20)
    ir = bd.reverb_ir(2.4 if style != "wave" else 3.0)
    send = (music.stereo() * 0.45 + lead_b.stereo() * 0.35 + padb.stereo() * 0.55 + fxb.stereo() * 0.4 + perc.stereo() * 0.5
            + drums_st * (0.16 if style != "wave" else 0.38))
    wet = bd.reverb(send, ir, 0.8)
    dl = bd.pingpong(lead_b.stereo() * 0.5 + music.stereo() * 0.4, step * 3, 0.45)
    mix = (drums_st * 0.95 + bass.stereo() * 0.66 + rum_st + music.stereo() * 1.1 + lead_b.stereo() * 1.15 + padb.stereo() * 1.0
           + perc.stereo() + fxb.stereo() * 0.8 + wet * 0.85 + dl * 0.55)
    # section dynamics: the drops must hit; intro/build/break sit lower so the energy curve is audible
    SEC_GAIN = {"intro": 0.66, "build": 0.82, "drop": 1.0, "break": 0.58, "build2": 0.88, "drop2": 1.06, "outro": 0.70}
    gcurve = np.empty(NT, np.float32)
    for bi, (sec, bsub, blen) in enumerate(bar_list):
        a, b = int(bi * bar_s * SR), int((bi + 1) * bar_s * SR)
        gcurve[a:b] = SEC_GAIN[sec] * (1.0 + (0.06 * bsub / max(1, blen - 1) if sec in ("build", "build2", "drop", "drop2") else 0.0))
    gcurve[int(total * bar_s * SR):] = gcurve[int(total * bar_s * SR) - 1]
    r = max(8, int(0.02 * SR))
    gcurve = np.convolve(np.pad(gcurve, (r, r), mode="edge"), np.ones(2 * r + 1, np.float32) / (2 * r + 1), mode="valid").astype(np.float32)
    mix = mix * gcurve[:, None]
    tl = NT - N
    mix[:tl] += mix[N:N + tl]
    mix = mix[:N]
    out = bd.master(mix, -10.2 if style != "wave" else -11.0, dark=True, sat=0.24)
    f = int(0.004 * SR)
    ramp = np.linspace(0, 1, f, dtype=np.float32)[:, None]
    out[:f] *= ramp
    out[-f:] *= ramp[::-1]
    return out, cfg


riser = bd.riser

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    quick = "--quick" in sys.argv
    keys = [a for a in args if a in TRACKS] or list(TRACKS)
    man_p = AUDIO / ".remaster.json"
    man = json.loads(man_p.read_text()) if man_p.exists() else {}
    for k in keys:
        y, cfg = build(k, quick)
        path = AUDIO / (("_quick_" + cfg["file"]) if quick else cfg["file"])
        bd.write_ogg(path, y, 0.62)
        if not quick:
            man[cfg["file"]] = hashlib.sha1(path.read_bytes()).hexdigest()
            man_p.write_text(json.dumps(man, indent=1, sort_keys=True))
        print("built", path.name, f"{len(y) / SR:.1f}s", f"rms {bd.rms_db(y):.1f} dB", f"peak {20 * math.log10(float(np.abs(y).max())):.2f} dB",
              f"{path.stat().st_size / 1e6:.2f} MB")
