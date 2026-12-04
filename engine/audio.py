"""Zero-Bloat Procedural Baroque Gothic Synth Soundtrack & Combat SFX (Pure Python + PyGame Mixer).

Inspired by Castlevania: Lament of Innocence / Symphony of the Night & Devil May Cry 3:
  - Harpsichord baroque D-harmonic-minor arpeggios + brooding pipe-organ chords + driving cello bass
  - Deep resonant cathedral bronze bell toll for Round Start, Last Rites, and K.O.
  - Crisp steel-on-steel clash rings, Iron Repel parry chimes, weighty Carillon whooshes & impacts
  - Zero external audio assets needed (saves megabytes while staying 100% portable!)
"""
from array import array
import math
import random
import pygame


class AudioEngine:
    """Synthesizes baroque gothic battle BGM and crisp arcade fighting SFX in memory."""

    SR = 22050

    def __init__(self, muted=False):
        self.muted = muted
        self.ready = False
        self.sounds = {}
        self.bgm_sound = None
        self.bgm_channel = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=self.SR, size=-16, channels=1, buffer=512)
            self.ready = True
            self._build_all_sfx()
            self._build_gothic_bgm()
        except Exception:
            self.ready = False

    def _make_sound(self, samples):
        buf = array("h", (max(-32767, min(32767, int(v * 30000.0))) for v in samples))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _build_all_sfx(self):
        sr = self.SR
        rng = random.Random(42)

        # 1. Light steel blade whoosh
        n = int(sr * 0.14)
        s = []
        lp = 0.0
        for i in range(n):
            t = i / float(n)
            env = math.sin(t * math.pi) ** 1.4
            lp = lp * 0.62 + rng.uniform(-1.0, 1.0) * 0.38
            ring = math.sin(2.0 * math.pi * (860.0 - 420.0 * t) * (i / sr)) * 0.18
            s.append((lp * 0.55 + ring) * env * 0.65)
        self.sounds["slash_light"] = self._make_sound(s)

        # 2. Heavy Zweihander cleave whoosh (deep wind shear + cold steel whistle)
        n = int(sr * 0.25)
        s = []
        lp = 0.0
        for i in range(n):
            t = i / float(n)
            env = (math.sin(t * math.pi) ** 1.2) * (1.0 - 0.22 * t)
            lp = lp * 0.78 + rng.uniform(-1.0, 1.0) * 0.22
            whistle = math.sin(2.0 * math.pi * (520.0 - 300.0 * t) * (i / sr)) * 0.24
            low = math.sin(2.0 * math.pi * (120.0 - 55.0 * t) * (i / sr)) * 0.28
            s.append((lp * 0.62 + whistle + low) * env * 0.80)
        self.sounds["slash_heavy"] = self._make_sound(s)

        # 3. Light hit impact
        n = int(sr * 0.13)
        s = []
        for i in range(n):
            t = i / float(n)
            env = math.exp(-t * 16.0)
            freq = 195.0 - 110.0 * t
            body = math.sin(2.0 * math.pi * freq * (i / sr))
            snap = rng.uniform(-1.0, 1.0) * math.exp(-t * 28.0) * 0.55
            s.append((body * 0.72 + snap) * env * 0.82)
        self.sounds["hit_light"] = self._make_sound(s)

        # 4. Heavy Samurai Shodown fatal slash impact
        n = int(sr * 0.26)
        s = []
        for i in range(n):
            t = i / float(n)
            env = math.exp(-t * 9.0)
            sub = math.sin(2.0 * math.pi * (142.0 - 82.0 * t) * (i / sr))
            slice_ring = math.sin(2.0 * math.pi * 1380.0 * (i / sr)) * math.exp(-t * 22.0) * 0.26
            crunch = rng.uniform(-1.0, 1.0) * math.exp(-t * 18.0) * 0.62
            s.append((sub * 0.76 + crunch + slice_ring) * env * 0.92)
        self.sounds["hit_heavy"] = self._make_sound(s)

        # 5. Crescent Heel guard-break kick thud
        n = int(sr * 0.17)
        s = []
        for i in range(n):
            t = i / float(n)
            env = math.exp(-t * 14.0)
            body = math.sin(2.0 * math.pi * (175.0 - 105.0 * t) * (i / sr))
            cr = rng.uniform(-1.0, 1.0) * math.exp(-t * 25.0) * 0.48
            s.append((body * 0.80 + cr) * env * 0.88)
        self.sounds["kick"] = self._make_sound(s)

        # 6. Guard block metallic clang
        n = int(sr * 0.16)
        s = []
        for i in range(n):
            t = i / float(n)
            env = math.exp(-t * 16.0)
            ti = i / float(sr)
            v = (math.sin(2.0 * math.pi * 660.0 * ti) * 0.50
                 + math.sin(2.0 * math.pi * 1190.0 * ti) * 0.34
                 + math.sin(2.0 * math.pi * 1840.0 * ti) * 0.20)
            s.append(v * env * 0.72)
        self.sounds["guard"] = self._make_sound(s)

        # 7. Iron Repel (Just-Guard Impact Parry) bright cathedral steel resonance!
        n = int(sr * 0.42)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 6.5)
            v = (math.sin(2.0 * math.pi * 880.0 * ti) * 0.36
                 + math.sin(2.0 * math.pi * 1318.5 * ti) * 0.34
                 + math.sin(2.0 * math.pi * 2093.0 * ti) * 0.28
                 + math.sin(2.0 * math.pi * 3136.0 * ti) * 0.16 * math.exp(-t * 12.0))
            s.append(v * env * 0.85)
        self.sounds["parry"] = self._make_sound(s)

        # 8. Steel Clash (Samurai Shodown dual blade collision!)
        n = int(sr * 0.46)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 5.8)
            v = (math.sin(2.0 * math.pi * 740.0 * ti) * 0.34
                 + math.sin(2.0 * math.pi * 1142.0 * ti) * 0.32
                 + math.sin(2.0 * math.pi * 1790.0 * ti) * 0.26
                 + rng.uniform(-1.0, 1.0) * math.exp(-t * 32.0) * 0.45)
            s.append(v * env * 0.90)
        self.sounds["clash"] = self._make_sound(s)

        # 9. Choir Crescent energy wave whoosh
        n = int(sr * 0.32)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.sin(t * math.pi) ** 0.85
            freq = 300.0 + 440.0 * math.sin(t * math.pi)
            v = math.sin(2.0 * math.pi * freq * ti) * 0.48 + math.sin(2.0 * math.pi * freq * 1.5 * ti) * 0.26
            s.append(v * env * 0.72)
        self.sounds["wave"] = self._make_sound(s)

        # 10. Deep Cathedral Bronze Bell Toll (Round Start, Last Rites, K.O.!)
        n = int(sr * 1.15)
        s = []
        # Authentic church-bell inharmonic partial ratios (hum, prime, minor-third tierce, quint, nominal)
        f0 = 146.83  # Low D3 cathedral bell!
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            strike = rng.uniform(-1.0, 1.0) * math.exp(-ti * 65.0) * 0.32
            v = (math.sin(2.0 * math.pi * (f0 * 0.5) * ti) * math.exp(-ti * 1.5) * 0.26
                 + math.sin(2.0 * math.pi * f0 * ti) * math.exp(-ti * 2.2) * 0.40
                 + math.sin(2.0 * math.pi * (f0 * 1.20) * ti) * math.exp(-ti * 2.8) * 0.24
                 + math.sin(2.0 * math.pi * (f0 * 2.00) * ti) * math.exp(-ti * 3.8) * 0.20
                 + math.sin(2.0 * math.pi * (f0 * 3.01) * ti) * math.exp(-ti * 6.5) * 0.10
                 + strike)
            s.append(v * (1.0 - t * 0.25) * 0.88)
        self.sounds["bell"] = self._make_sound(s)

        # 11. Last Rites Super Activation (Cathedral Bell + Dramatic Gothic Chord)
        n = int(sr * 0.72)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 3.0)
            v = (math.sin(2.0 * math.pi * 146.83 * ti) * 0.34
                 + math.sin(2.0 * math.pi * 220.00 * ti) * 0.24
                 + math.sin(2.0 * math.pi * 293.66 * ti) * 0.24
                 + math.sin(2.0 * math.pi * 349.23 * ti) * 0.18
                 + math.sin(2.0 * math.pi * 587.33 * ti) * 0.16 * math.exp(-t * 5.0))
            s.append(v * env * 0.90)
        self.sounds["super"] = self._make_sound(s)

        # 12. K.O. Deep Belfry Impact + Toll
        n = int(sr * 0.65)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 3.8)
            v = (math.sin(2.0 * math.pi * (115.0 - 50.0 * t) * ti) * 0.56
                 + math.sin(2.0 * math.pi * 146.83 * ti) * 0.28
                 + math.sin(2.0 * math.pi * 176.2 * ti) * 0.18
                 + rng.uniform(-1.0, 1.0) * math.exp(-t * 14.0) * 0.42)
            s.append(v * env * 0.94)
        self.sounds["ko"] = self._make_sound(s)

        # 13. Crisp UI navigation tick & confirm chime
        for key, freqs, dur in (
            ("ui_move", (587.33, 880.0), 0.06),
            ("ui_confirm", (440.0, 659.25, 880.0), 0.16),
        ):
            n = int(sr * dur)
            s = []
            for i in range(n):
                t = i / float(n)
                ti = i / float(sr)
                env = math.exp(-t * 14.0)
                v = sum(math.sin(2.0 * math.pi * f * ti) for f in freqs) / len(freqs)
                s.append(v * env * 0.48)
            self.sounds[key] = self._make_sound(s)

    def _build_gothic_bgm(self):
        """Synthesize a seamless 12-second Castlevania / DMC3 baroque D-harmonic-minor harpsichord & pipe-organ loop."""
        sr = self.SR
        step_dur = 0.1875  # 160 BPM sixteenth/eighth baroque pulse!
        # 64 steps = 12.00 seconds seamless loop (Dm -> Bb -> Gm -> A7 baroque progression!)
        # MIDI notes: D4=62, E4=64, F4=65, G4=67, A4=69, Bb4=70, C#5=73, D5=74, E5=76, F5=77
        arp_seq = [
            # Bar 1: D minor
            62, 65, 69, 74,  69, 65, 69, 74,  77, 74, 69, 65,  69, 74, 76, 74,
            # Bar 2: Bb major7 / Gm
            70, 74, 77, 74,  70, 65, 70, 74,  67, 70, 74, 79,  74, 70, 67, 70,
            # Bar 3: G minor -> E dim -> A7
            67, 70, 74, 77,  74, 70, 67, 65,  64, 67, 70, 73,  76, 73, 70, 67,
            # Bar 4: A7 harmonic-minor cascade back to D minor!
            69, 73, 76, 81,  79, 76, 73, 69,  74, 73, 69, 67,  65, 64, 61, 64,
        ]
        # Brooding pipe-organ chord roots (one every 8 steps)
        bass_seq = [38, 38, 46, 43, 43, 40, 45, 45]  # D2, D2, Bb2, G2, G2, E2, A2, A2
        organ_chords = [
            (50, 53, 57), (50, 53, 57), (46, 50, 53), (43, 46, 50),
            (43, 46, 50), (40, 43, 46), (45, 49, 52), (45, 49, 55),
        ]

        def midi_hz(m):
            return 440.0 * (2.0 ** ((m - 69.0) / 12.0))

        total_n = int(sr * len(arp_seq) * step_dur)
        buf = [0.0] * total_n
        step_n = int(sr * step_dur)

        for idx, note in enumerate(arp_seq):
            f_arp = midi_hz(note)
            bar_idx = idx // 8
            f_bass = midi_hz(bass_seq[bar_idx])
            chord = [midi_hz(c) for c in organ_chords[bar_idx]]
            s0 = idx * step_n
            for j in range(step_n):
                pos = s0 + j
                if pos >= total_n:
                    break
                lt = j / float(step_n)
                ti = pos / float(sr)

                # Plucked baroque harpsichord (bright harmonics with crisp decay)
                h_env = math.exp(-lt * 4.8)
                ph = 2.0 * math.pi * f_arp * ti
                harpsi = (math.sin(ph) * 0.55 + math.sin(ph * 2.0) * 0.30 + math.sin(ph * 3.0) * 0.15) * h_env

                # Sustained brooding cathedral pipe-organ pad
                org = sum(math.sin(2.0 * math.pi * cf * ti) + 0.35 * math.sin(4.0 * math.pi * cf * ti) for cf in chord) * 0.10

                # Driving baroque bass pulse on downbeats
                b_env = math.exp(-lt * 2.6) if (idx % 2 == 0) else math.exp(-lt * 4.2) * 0.55
                bass = (math.sin(2.0 * math.pi * f_bass * ti) * 0.72 + math.sin(4.0 * math.pi * f_bass * ti) * 0.28) * b_env

                buf[pos] = (harpsi * 0.22 + org * 0.22 + bass * 0.26) * 0.72

        self.bgm_sound = self._make_sound(buf)

    def start_bgm(self):
        if not self.ready or self.bgm_sound is None:
            return
        if not self.muted:
            self.bgm_channel = self.bgm_sound.play(loops=-1)
            if self.bgm_channel:
                self.bgm_channel.set_volume(0.32)

    def toggle_mute(self):
        self.muted = not self.muted
        if self.ready:
            if self.muted:
                if self.bgm_channel:
                    self.bgm_channel.stop()
                    self.bgm_channel = None
            else:
                self.start_bgm()
        return self.muted

    def play(self, name, volume=0.75):
        if self.muted or not self.ready:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            snd.set_volume(volume)
            snd.play()
