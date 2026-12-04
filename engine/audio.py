"""Studio High-BPM Techno / Techno-Trance / Breakbeat OST & Combat SFX Engine (Pure PyGame Mixer).

Streams two seamless stereo 44.1 kHz OGG Vorbis instrumental tracks from ./data/audio/:
  - ost_title_pulse.ogg    ("Nocturne Circuit" — 134 BPM dark analog techno-trance menu groove)
  - ost_battle_assault.ogg ("Iron Liturgy" — 144 BPM hypnotic industrial techno/trance/breakbeat battle assault)

With crisp 44.1 kHz synthesized arcade fighting SFX (zero external packages beyond PyGame!)
and automatic procedural techno fallback if OGG assets are absent.
"""
from array import array
import math
import os
import random
import pygame

from engine.config import AUDIO_DIR


class AudioEngine:
    """Streams album-mastered techno-trance OGG OST tracks and plays crisp arcade combat SFX."""

    SR = 44100

    TRACK_FILES = {
        "title":  "ost_title_pulse.ogg",
        "battle": "ost_battle_assault.ogg",
    }

    def __init__(self, muted=False):
        self.muted = muted
        self.ready = False
        self.sounds = {}
        self.current_track = None
        self.using_stream = False
        self.fallback_bgm = None
        self.fallback_channel = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=self.SR, size=-16, channels=2, buffer=1024)
            pygame.mixer.set_num_channels(16)
            self.ready = True
            self._build_all_sfx()
        except Exception:
            self.ready = False

    def _make_stereo_sound(self, samples_mono, pan=0.0):
        """Convert mono float list [-1..1] into crisp stereo 16-bit PyGame Sound."""
        pl = math.cos((pan + 1.0) * math.pi * 0.25) * 30000.0
        pr = math.sin((pan + 1.0) * math.pi * 0.25) * 30000.0
        buf = array("h")
        for v in samples_mono:
            lv = int(v * pl)
            rv = int(v * pr)
            buf.append(32767 if lv > 32767 else (-32767 if lv < -32767 else lv))
            buf.append(32767 if rv > 32767 else (-32767 if rv < -32767 else rv))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _build_all_sfx(self):
        sr = self.SR
        rng = random.Random(42)

        # 1. Light steel blade whoosh
        n = int(sr * 0.13)
        s = []
        lp = 0.0
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = (math.sin(t * math.pi) ** 1.35)
            lp = lp * 0.72 + rng.uniform(-1.0, 1.0) * 0.28
            ring = math.sin(2.0 * math.pi * (920.0 - 440.0 * t) * ti) * 0.16
            s.append((lp * 0.58 + ring) * env * 0.68)
        self.sounds["slash_light"] = self._make_stereo_sound(s)

        # 2. Heavy Zweihander cleave whoosh (deep air shear + cold Damascus steel whistle)
        n = int(sr * 0.24)
        s = []
        lp = 0.0
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = (math.sin(t * math.pi) ** 1.15) * (1.0 - 0.18 * t)
            lp = lp * 0.84 + rng.uniform(-1.0, 1.0) * 0.16
            whistle = math.sin(2.0 * math.pi * (560.0 - 320.0 * t) * ti) * 0.22
            low = math.sin(2.0 * math.pi * (128.0 - 62.0 * t) * ti) * 0.30
            s.append((lp * 0.64 + whistle + low) * env * 0.82)
        self.sounds["slash_heavy"] = self._make_stereo_sound(s)

        # 3. Light slash impact (tight punch + crisp steel bite)
        n = int(sr * 0.12)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 15.0)
            body = math.sin(2.0 * math.pi * (210.0 - 125.0 * t) * ti)
            snap = rng.uniform(-1.0, 1.0) * math.exp(-t * 30.0) * 0.58
            s.append(math.tanh((body * 0.76 + snap) * 1.35) * env * 0.84)
        self.sounds["hit_light"] = self._make_stereo_sound(s)

        # 4. Heavy Samurai Shodown fatal slash impact (sub boom + metallic rending edge!)
        n = int(sr * 0.25)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 8.5)
            sub = math.sin(2.0 * math.pi * (152.0 - 94.0 * t) * ti)
            slice_ring = math.sin(2.0 * math.pi * 1440.0 * ti) * math.exp(-t * 22.0) * 0.28
            crunch = rng.uniform(-1.0, 1.0) * math.exp(-t * 17.0) * 0.64
            s.append(math.tanh((sub * 0.82 + crunch + slice_ring) * 1.45) * env * 0.94)
        self.sounds["hit_heavy"] = self._make_stereo_sound(s)

        # 5. Crescent Heel guard-break kick impact
        n = int(sr * 0.16)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 13.5)
            body = math.sin(2.0 * math.pi * (185.0 - 115.0 * t) * ti)
            cr = rng.uniform(-1.0, 1.0) * math.exp(-t * 24.0) * 0.50
            s.append(math.tanh((body * 0.85 + cr) * 1.35) * env * 0.88)
        self.sounds["kick"] = self._make_stereo_sound(s)

        # 6. Guard block steel clang
        n = int(sr * 0.15)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 15.5)
            v = (math.sin(2.0 * math.pi * 680.0 * ti) * 0.48
                 + math.sin(2.0 * math.pi * 1240.0 * ti) * 0.34
                 + math.sin(2.0 * math.pi * 1910.0 * ti) * 0.22)
            s.append(v * env * 0.74)
        self.sounds["guard"] = self._make_stereo_sound(s)

        # 7. Iron Repel (Just-Guard Impact Parry) bright harmonic steel chime!
        n = int(sr * 0.40)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 6.2)
            v = (math.sin(2.0 * math.pi * 880.0 * ti) * 0.35
                 + math.sin(2.0 * math.pi * 1318.5 * ti) * 0.34
                 + math.sin(2.0 * math.pi * 2093.0 * ti) * 0.28
                 + math.sin(2.0 * math.pi * 3136.0 * ti) * 0.18 * math.exp(-t * 12.0))
            s.append(v * env * 0.86)
        self.sounds["parry"] = self._make_stereo_sound(s)

        # 8. Steel Clash (Samurai Shodown dual blade collision!)
        n = int(sr * 0.42)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 5.6)
            v = (math.sin(2.0 * math.pi * 740.0 * ti) * 0.34
                 + math.sin(2.0 * math.pi * 1164.0 * ti) * 0.32
                 + math.sin(2.0 * math.pi * 1820.0 * ti) * 0.28
                 + rng.uniform(-1.0, 1.0) * math.exp(-t * 32.0) * 0.48)
            s.append(math.tanh(v * 1.3) * env * 0.90)
        self.sounds["clash"] = self._make_stereo_sound(s)

        # 9. Choir Crescent energy wave slash
        n = int(sr * 0.28)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.sin(t * math.pi) ** 0.85
            freq = 320.0 + 480.0 * math.sin(t * math.pi)
            v = math.sin(2.0 * math.pi * freq * ti) * 0.48 + math.sin(2.0 * math.pi * freq * 1.5 * ti) * 0.26
            s.append(v * env * 0.72)
        self.sounds["wave"] = self._make_stereo_sound(s)

        # 10. Deep Cathedral Bronze Belfry Bell Toll (Round Start / Last Rites / K.O.)
        n = int(sr * 1.05)
        s = []
        f0 = 146.83  # Low D3 cathedral bronze bell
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
            s.append(v * (1.0 - t * 0.25) * 0.86)
        self.sounds["bell"] = self._make_stereo_sound(s)

        # 11. Last Rites Super Activation (Synth Sub Drop + Resonant Power Chord)
        n = int(sr * 0.65)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 3.2)
            sub = math.sin(2.0 * math.pi * (110.0 - 52.0 * t) * ti) * 0.42
            v = (sub
                 + math.sin(2.0 * math.pi * 185.0 * ti) * 0.26
                 + math.sin(2.0 * math.pi * 277.2 * ti) * 0.24
                 + math.sin(2.0 * math.pi * 370.0 * ti) * 0.20
                 + math.sin(2.0 * math.pi * 554.4 * ti) * 0.14 * math.exp(-t * 5.0))
            s.append(math.tanh(v * 1.25) * env * 0.90)
        self.sounds["super"] = self._make_stereo_sound(s)

        # 12. K.O. Deep Sub-Bass Drop + Belfry Toll
        n = int(sr * 0.62)
        s = []
        for i in range(n):
            t = i / float(n)
            ti = i / float(sr)
            env = math.exp(-t * 3.8)
            v = (math.sin(2.0 * math.pi * (122.0 - 66.0 * t) * ti) * 0.60
                 + math.sin(2.0 * math.pi * 146.83 * ti) * 0.26
                 + math.sin(2.0 * math.pi * 176.2 * ti) * 0.16
                 + rng.uniform(-1.0, 1.0) * math.exp(-t * 14.0) * 0.45)
            s.append(math.tanh(v * 1.35) * env * 0.94)
        self.sounds["ko"] = self._make_stereo_sound(s)

        # 13. Crisp Japanese Arcade Menu Tick & Confirm Synth Chime
        for key, freqs, dur in (
            ("ui_move", (659.25, 987.77), 0.055),
            ("ui_confirm", (554.37, 739.99, 1108.73), 0.16),
        ):
            n = int(sr * dur)
            s = []
            for i in range(n):
                t = i / float(n)
                ti = i / float(sr)
                env = math.exp(-t * 15.0)
                v = sum(math.sin(2.0 * math.pi * f * ti) for f in freqs) / len(freqs)
                s.append(v * env * 0.50)
            self.sounds[key] = self._make_stereo_sound(s)

    def _build_fallback_techno(self):
        """Compact pure-Python 144 BPM hypnotic techno-trance loop if OGG files are missing."""
        sr = self.SR
        step_dur = 60.0 / 144.0 / 4.0
        n_steps = 32
        n_tot = int(sr * step_dur * n_steps)
        out = [0.0] * n_tot
        bass_notes = [42, 42, 54, 42, 42, 45, 42, 43] * 4
        for st in range(n_steps):
            i0 = int(st * step_dur * sr)
            i1 = min(n_tot, int((st + 1) * step_dur * sr))
            f_b = 440.0 * (2.0 ** ((bass_notes[st] - 69.0) / 12.0))
            is_kick = (st % 4 == 0)
            for i in range(i0, i1):
                lt = (i - i0) / float(sr)
                ti = i / float(sr)
                k = math.sin(2.0 * math.pi * (46.0 + 130.0 * math.exp(-lt * 40.0)) * lt) * math.exp(-lt * 12.0) * 0.45 if is_kick else 0.0
                ph = (f_b * ti) % 1.0
                b = (2.0 * ph - 1.0) * math.exp(-lt * 9.0) * 0.25
                out[i] = math.tanh(k + b) * 0.72
        self.fallback_bgm = self._make_stereo_sound(out)

    def set_track(self, track_name="title"):
        """Switch seamlessly between 'title' and 'battle' stereo OGG Vorbis OST tracks."""
        if not self.ready:
            return
        if self.current_track == track_name and self.using_stream:
            if not self.muted and not pygame.mixer.music.get_busy():
                pygame.mixer.music.play(loops=-1)
            return

        self.current_track = track_name
        fname = self.TRACK_FILES.get(track_name, self.TRACK_FILES["battle"])
        path = os.path.join(AUDIO_DIR, fname)

        if os.path.isfile(path):
            try:
                pygame.mixer.music.load(path)
                vol = 0.0 if self.muted else (0.58 if track_name == "title" else 0.64)
                pygame.mixer.music.set_volume(vol)
                pygame.mixer.music.play(loops=-1, fade_ms=260)
                self.using_stream = True
                return
            except Exception:
                self.using_stream = False

        # Fallback pure-Python synth if OGG stream unavailable
        if self.fallback_bgm is None:
            self._build_fallback_techno()
        if self.fallback_bgm and not self.muted:
            self.fallback_bgm.set_volume(0.36)
            if self.fallback_channel is None or not self.fallback_channel.get_busy():
                self.fallback_channel = self.fallback_bgm.play(loops=-1)

    def start_bgm(self):
        self.set_track("title")

    def toggle_mute(self):
        self.muted = not self.muted
        if not self.ready:
            return self.muted
        if self.using_stream:
            if self.muted:
                pygame.mixer.music.set_volume(0.0)
            else:
                vol = 0.58 if self.current_track == "title" else 0.64
                pygame.mixer.music.set_volume(vol)
                if not pygame.mixer.music.get_busy():
                    pygame.mixer.music.play(loops=-1)
        elif self.fallback_bgm:
            if self.muted and self.fallback_channel:
                self.fallback_channel.stop()
            elif not self.muted:
                self.fallback_bgm.set_volume(0.36)
                self.fallback_channel = self.fallback_bgm.play(loops=-1)
        return self.muted

    def play(self, name, volume=0.72):
        if not self.ready or self.muted:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            snd.set_volume(max(0.0, min(1.0, volume)))
            snd.play()
