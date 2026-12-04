"""Studio High-BPM Techno / Techno-Trance / Breakbeat OST & Layered Stereo Combat SFX Engine.

Streams 4 album-mastered seamless circular-tail stereo 44.1 kHz OGG Vorbis instrumental tracks
from ./data/audio/:
  - ost_title_pulse.ogg       ("Nocturne Circuit"    — 136 BPM dark analog synth-techno)
  - ost_battle_assault.ogg    ("Iron Liturgy"        — 148 BPM industrial techno/trance/breakbeat)
  - ost_battle_climax.ogg     ("Sovereign Overdrive" — 156 BPM Match-Point hyper-assault)
  - ost_victory_afterglow.ogg ("Sanctuary Pulse"     — 132 BPM arcade victory electro-synthwave)

Loads a 39-asset studio-mastered stereo 44.1 kHz OGG SFX bank from ./data/audio/sfx/ with:
  - Anti-repetition round-robin variant playback for slashes, impacts, kicks, and steel guards
  - Equal-power 3D stereo panning for fighter positions
  - Smooth dramatic BGM ducking (Super Flash, K.O. Slow-Mo, Pause)
  - Subtle Saint Veronika's Belfry nocturnal rain & hearth ambience bed
  - 100% zero-dependency pure-Python procedural fallback if any audio asset is missing
"""
from array import array
import math
import os
import random
import time
import pygame

from engine.config import AUDIO_DIR

SFX_DIR = os.path.join(AUDIO_DIR, "sfx")


class AudioEngine:
    """Streams album-mastered techno-trance OGG OST tracks and plays layered stereo combat SFX."""

    SR = 44100

    TRACK_FILES = {
        "title":   "ost_title_pulse.ogg",
        "battle":  "ost_battle_assault.ogg",
        "climax":  "ost_battle_climax.ogg",
        "victory": "ost_victory_afterglow.ogg",
    }

    TRACK_VOLUMES = {
        "title":   0.60,
        "battle":  0.66,
        "climax":  0.68,
        "victory": 0.60,
    }

    TRACK_TITLES = {
        "title":   "NOCTURNE CIRCUIT (136 BPM)",
        "battle":  "IRON LITURGY (148 BPM)",
        "climax":  "SOVEREIGN OVERDRIVE (156 BPM)",
        "victory": "SANCTUARY PULSE (132 BPM)",
    }

    # Mapping from logical event name -> list of studio stereo OGG filenames in ./data/audio/sfx/
    SFX_MANIFEST = {
        "slash_light":    ("slash_light_0.ogg", "slash_light_1.ogg", "slash_light_2.ogg"),
        "slash_heavy":    ("slash_heavy_0.ogg", "slash_heavy_1.ogg", "slash_heavy_2.ogg"),
        "slash_thrust":   ("slash_thrust.ogg",),
        "slash_launcher": ("slash_launcher.ogg",),
        "hit_light":      ("hit_light_0.ogg", "hit_light_1.ogg", "hit_light_2.ogg"),
        "hit_heavy":      ("hit_heavy_0.ogg", "hit_heavy_1.ogg", "hit_heavy_2.ogg"),
        "hit_counter":    ("hit_counter.ogg",),
        "kick":           ("kick_0.ogg", "kick_1.ogg"),
        "guard":          ("guard_0.ogg", "guard_1.ogg", "guard_2.ogg"),
        "parry":          ("parry.ogg",),
        "guard_crush":    ("guard_crush.ogg",),
        "clash":          ("clash.ogg",),
        "wave":           ("wave.ogg",),
        "super":          ("super.ogg",),
        "ko":             ("ko.ogg",),
        "ring_out":       ("ring_out.ogg",),
        "dash":           ("dash.ogg",),
        "jump":           ("jump.ogg",),
        "land":           ("land.ogg",),
        "knockdown":      ("knockdown.ogg",),
        "round":          ("round.ogg",),
        "bell":           ("bell.ogg",),
        "victory":        ("victory.ogg",),
        "ui_move":        ("ui_move.ogg",),
        "ui_confirm":     ("ui_confirm.ogg",),
        "ui_cancel":      ("ui_cancel.ogg",),
        "ui_palette":     ("ui_palette.ogg",),
        # Bespoke character weapon & elemental art cues (Lisette, Isolde, Akane, Seraphine, Nyx, Vesper)
        "lisette_swing":   ("lisette_swing.ogg",),
        "lisette_super":   ("lisette_super.ogg",),
        "isolde_swing":    ("isolde_swing.ogg",),
        "isolde_super":    ("isolde_super.ogg",),
        "akane_swing":     ("akane_swing.ogg",),
        "akane_super":     ("akane_super.ogg",),
        "seraphine_swing": ("seraphine_swing.ogg",),
        "seraphine_super": ("seraphine_super.ogg",),
        "nyx_swing":       ("nyx_swing.ogg",),
        "nyx_super":       ("nyx_super.ogg",),
        "vesper_swing":    ("vesper_swing.ogg",),
        "vesper_super":    ("vesper_super.ogg",),
    }

    # Short anti-spam cooldowns (seconds) so simultaneous hitboxes never distort
    COOLDOWNS = {
        "slash_light": 0.032,
        "slash_heavy": 0.040,
        "hit_light":   0.028,
        "hit_heavy":   0.032,
        "guard":       0.030,
        "land":        0.060,
        "dash":        0.060,
        "ui_move":     0.025,
        "lisette_swing":   0.032,
        "isolde_swing":    0.036,
        "akane_swing":     0.042,
        "seraphine_swing": 0.036,
        "nyx_swing":       0.038,
        "vesper_swing":    0.032,
    }

    def __init__(self, muted=False):
        self.muted = muted
        self.ready = False
        self.sounds = {}          # Legacy compatibility dict (first variant per key)
        self.sound_banks = {}     # event_name -> list[pygame.mixer.Sound]
        self._last_variant = {}   # event_name -> last played index (anti-repetition)
        self._last_play_t = {}    # event_name -> monotonic timestamp
        self._rng = random.Random(2026)

        self.current_track = None
        self.using_stream = False
        self.fallback_bgm = None
        self.fallback_channel = None

        # Subtle nocturnal belfry rain/brazier ambience channel (reserved channel 0)
        self.ambience_snd = None
        self.ambience_channel = None
        self._ambience_vol_base = 0.14

        # Smooth BGM ducking state (Super Flash, K.O. Slow-Mo, Pause)
        self._duck_cur = 1.0
        self._duck_target = 1.0
        self._paused = False

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=self.SR, size=-16, channels=2, buffer=1024)
            pygame.mixer.set_num_channels(24)
            pygame.mixer.set_reserved(1)  # Channel 0 reserved for nocturnal belfry ambience
            self.ambience_channel = pygame.mixer.Channel(0)
            self.ready = True
            self._load_or_build_sfx()
            self._load_ambience()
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

    def _load_ambience(self):
        """Load seamless stereo nocturnal Saint Veronika's Belfry ambience bed."""
        amb_path = os.path.join(SFX_DIR, "belfry_ambience.ogg")
        if os.path.isfile(amb_path):
            try:
                self.ambience_snd = pygame.mixer.Sound(amb_path)
            except Exception:
                self.ambience_snd = None

    def _load_or_build_sfx(self):
        """Load studio-mastered stereo OGG SFX bank, falling back cleanly per missing cue."""
        missing = []
        for event_name, files in self.SFX_MANIFEST.items():
            bank = []
            for fn in files:
                p = os.path.join(SFX_DIR, fn)
                if os.path.isfile(p):
                    try:
                        bank.append(pygame.mixer.Sound(p))
                    except Exception:
                        pass
            if bank:
                self.sound_banks[event_name] = bank
                self.sounds[event_name] = bank[0]
            else:
                missing.append(event_name)

        if missing:
            self._build_fallback_sfx(set(missing))

    def _build_fallback_sfx(self, needed_keys):
        """Compact pure-Python procedural SFX fallback if any OGG asset is absent."""
        sr = self.SR
        rng = random.Random(42)

        def register(key, samples):
            if key in needed_keys:
                snd = self._make_stereo_sound(samples)
                self.sound_banks[key] = [snd]
                self.sounds[key] = snd

        if needed_keys & {"slash_light", "slash_thrust", "dash", "jump"}:
            n = int(sr * 0.14)
            s, lp = [], 0.0
            for i in range(n):
                t, ti = i / float(n), i / float(sr)
                env = (math.sin(t * math.pi) ** 1.3)
                lp = lp * 0.72 + rng.uniform(-1.0, 1.0) * 0.28
                ring = math.sin(2.0 * math.pi * (940.0 - 440.0 * t) * ti) * 0.16
                s.append((lp * 0.58 + ring) * env * 0.68)
            for k in ("slash_light", "slash_thrust", "dash", "jump"):
                register(k, s)

        if needed_keys & {"slash_heavy", "slash_launcher"}:
            n = int(sr * 0.24)
            s, lp = [], 0.0
            for i in range(n):
                t, ti = i / float(n), i / float(sr)
                env = (math.sin(t * math.pi) ** 1.15) * (1.0 - 0.18 * t)
                lp = lp * 0.84 + rng.uniform(-1.0, 1.0) * 0.16
                wh = math.sin(2.0 * math.pi * (560.0 - 320.0 * t) * ti) * 0.22
                lo = math.sin(2.0 * math.pi * (128.0 - 62.0 * t) * ti) * 0.30
                s.append((lp * 0.64 + wh + lo) * env * 0.82)
            for k in ("slash_heavy", "slash_launcher"):
                register(k, s)

        if needed_keys & {"hit_light", "land"}:
            n = int(sr * 0.12)
            s = [
                math.tanh((math.sin(2.0 * math.pi * (210.0 - 125.0 * (i / float(n))) * (i / float(sr))) * 0.76
                           + rng.uniform(-1.0, 1.0) * math.exp(-(i / float(n)) * 30.0) * 0.58) * 1.35)
                * math.exp(-(i / float(n)) * 15.0) * 0.84
                for i in range(n)
            ]
            for k in ("hit_light", "land"):
                register(k, s)

        if needed_keys & {"hit_heavy", "hit_counter", "knockdown"}:
            n = int(sr * 0.25)
            s = []
            for i in range(n):
                t, ti = i / float(n), i / float(sr)
                sub = math.sin(2.0 * math.pi * (152.0 - 94.0 * t) * ti)
                ring = math.sin(2.0 * math.pi * 1440.0 * ti) * math.exp(-t * 22.0) * 0.28
                cr = rng.uniform(-1.0, 1.0) * math.exp(-t * 17.0) * 0.64
                s.append(math.tanh((sub * 0.82 + cr + ring) * 1.45) * math.exp(-t * 8.5) * 0.92)
            for k in ("hit_heavy", "hit_counter", "knockdown"):
                register(k, s)

        if "kick" in needed_keys:
            n = int(sr * 0.16)
            s = [
                math.tanh((math.sin(2.0 * math.pi * (185.0 - 115.0 * (i / float(n))) * (i / float(sr))) * 0.85
                           + rng.uniform(-1.0, 1.0) * math.exp(-(i / float(n)) * 24.0) * 0.50) * 1.35)
                * math.exp(-(i / float(n)) * 13.5) * 0.88
                for i in range(n)
            ]
            register("kick", s)

        if "guard" in needed_keys:
            n = int(sr * 0.15)
            s = [
                (math.sin(2.0 * math.pi * 680.0 * (i / float(sr))) * 0.48
                 + math.sin(2.0 * math.pi * 1240.0 * (i / float(sr))) * 0.34
                 + math.sin(2.0 * math.pi * 1910.0 * (i / float(sr))) * 0.22)
                * math.exp(-(i / float(n)) * 15.5) * 0.74
                for i in range(n)
            ]
            register("guard", s)

        if needed_keys & {"parry", "clash", "guard_crush"}:
            n = int(sr * 0.40)
            s = [
                math.tanh((math.sin(2.0 * math.pi * 880.0 * (i / float(sr))) * 0.35
                           + math.sin(2.0 * math.pi * 1318.5 * (i / float(sr))) * 0.34
                           + math.sin(2.0 * math.pi * 2093.0 * (i / float(sr))) * 0.28
                           + rng.uniform(-1.0, 1.0) * math.exp(-(i / float(n)) * 28.0) * 0.42) * 1.25)
                * math.exp(-(i / float(n)) * 6.0) * 0.86
                for i in range(n)
            ]
            for k in ("parry", "clash", "guard_crush"):
                register(k, s)

        if "wave" in needed_keys:
            n = int(sr * 0.28)
            s = []
            for i in range(n):
                t, ti = i / float(n), i / float(sr)
                freq = 320.0 + 480.0 * math.sin(t * math.pi)
                v = math.sin(2.0 * math.pi * freq * ti) * 0.48 + math.sin(2.0 * math.pi * freq * 1.5 * ti) * 0.26
                s.append(v * (math.sin(t * math.pi) ** 0.85) * 0.72)
            register("wave", s)

        if needed_keys & {"bell", "round", "victory"}:
            n = int(sr * 0.95)
            f0 = 146.83
            s = []
            for i in range(n):
                t, ti = i / float(n), i / float(sr)
                v = (math.sin(2.0 * math.pi * (f0 * 0.5) * ti) * math.exp(-ti * 1.5) * 0.26
                     + math.sin(2.0 * math.pi * f0 * ti) * math.exp(-ti * 2.2) * 0.40
                     + math.sin(2.0 * math.pi * (f0 * 1.189) * ti) * math.exp(-ti * 2.8) * 0.24
                     + math.sin(2.0 * math.pi * (f0 * 2.00) * ti) * math.exp(-ti * 3.8) * 0.20)
                s.append(v * (1.0 - t * 0.25) * 0.86)
            for k in ("bell", "round", "victory"):
                register(k, s)

        if needed_keys & {"super", "ko", "ring_out"}:
            n = int(sr * 0.62)
            s = []
            for i in range(n):
                t, ti = i / float(n), i / float(sr)
                v = (math.sin(2.0 * math.pi * (122.0 - 66.0 * t) * ti) * 0.60
                     + math.sin(2.0 * math.pi * 146.83 * ti) * 0.26
                     + rng.uniform(-1.0, 1.0) * math.exp(-t * 14.0) * 0.45)
                s.append(math.tanh(v * 1.35) * math.exp(-t * 3.8) * 0.92)
            for k in ("super", "ko", "ring_out"):
                register(k, s)

        for key, freqs, dur in (
            ("ui_move", (659.25, 987.77), 0.055),
            ("ui_confirm", (554.37, 739.99, 1108.73), 0.16),
            ("ui_cancel", (493.88, 369.99), 0.11),
            ("ui_palette", (880.0, 1318.51), 0.14),
        ):
            if key in needed_keys:
                n = int(sr * dur)
                s = [
                    (sum(math.sin(2.0 * math.pi * f * (i / float(sr))) for f in freqs) / len(freqs))
                    * math.exp(-(i / float(n)) * 15.0) * 0.50
                    for i in range(n)
                ]
                register(key, s)

    def _build_fallback_techno(self):
        """Compact pure-Python 148 BPM hypnotic techno-trance loop if OGG files are missing."""
        sr = self.SR
        step_dur = 60.0 / 148.0 / 4.0
        n_steps = 32
        n_tot = int(sr * step_dur * n_steps)
        out = [0.0] * n_tot
        bass_notes = [38, 38, 50, 38, 38, 41, 38, 39] * 4
        for st in range(n_steps):
            i0 = int(st * step_dur * sr)
            i1 = min(n_tot, int((st + 1) * step_dur * sr))
            f_b = 440.0 * (2.0 ** ((bass_notes[st] - 69.0) / 12.0))
            is_kick = (st % 4 == 0)
            for i in range(i0, i1):
                lt = (i - i0) / float(sr)
                ti = i / float(sr)
                k = math.sin(2.0 * math.pi * (48.0 + 130.0 * math.exp(-lt * 40.0)) * lt) * math.exp(-lt * 12.0) * 0.45 if is_kick else 0.0
                ph = (f_b * ti) % 1.0
                b = (2.0 * ph - 1.0) * math.exp(-lt * 9.0) * 0.25
                out[i] = math.tanh(k + b) * 0.72
        self.fallback_bgm = self._make_stereo_sound(out)

    def _effective_bgm_volume(self):
        if self.muted:
            return 0.0
        base = self.TRACK_VOLUMES.get(self.current_track, 0.64)
        pause_mul = 0.38 if self._paused else 1.0
        return max(0.0, min(1.0, base * self._duck_cur * pause_mul))

    def _effective_ambience_volume(self):
        if self.muted:
            return 0.0
        base = 0.15 if self.current_track in ("title", "victory") else 0.10
        pause_mul = 0.45 if self._paused else 1.0
        return max(0.0, min(1.0, base * pause_mul))

    def _apply_mix_volumes(self):
        if not self.ready:
            return
        if self.using_stream:
            try:
                pygame.mixer.music.set_volume(self._effective_bgm_volume())
            except Exception:
                pass
        elif self.fallback_bgm is not None:
            self.fallback_bgm.set_volume(self._effective_bgm_volume() * 0.58)
        if self.ambience_channel is not None and self.ambience_snd is not None:
            self.ambience_channel.set_volume(self._effective_ambience_volume())

    def set_bgm_duck(self, factor=1.0):
        """Set target BGM ducking multiplier (e.g. 0.36 during Super Flash / K.O. Slow-Mo)."""
        self._duck_target = max(0.15, min(1.0, float(factor)))

    def set_paused(self, paused):
        """Attenuate music & ambience gracefully when pause menu is open."""
        self._paused = bool(paused)
        self._apply_mix_volumes()

    def update(self, dt):
        """Smoothly interpolate dramatic BGM ducking envelopes every visual frame."""
        if not self.ready:
            return
        if abs(self._duck_cur - self._duck_target) > 0.002:
            rate = 14.0 if self._duck_target < self._duck_cur else 4.2
            step = 1.0 - math.exp(-max(0.0, dt) * rate)
            self._duck_cur += (self._duck_target - self._duck_cur) * step
            self._apply_mix_volumes()

    def _ensure_ambience_playing(self):
        if not self.ready or self.ambience_snd is None or self.ambience_channel is None:
            return
        if not self.ambience_channel.get_busy():
            self.ambience_channel.play(self.ambience_snd, loops=-1, fade_ms=400)
        self.ambience_channel.set_volume(self._effective_ambience_volume())

    def set_track(self, track_name="title", fade_ms=260):
        """Switch seamlessly between 'title', 'battle', 'climax', and 'victory' OST tracks."""
        if not self.ready:
            return
        if track_name not in self.TRACK_FILES:
            track_name = "battle"
        self._ensure_ambience_playing()

        if self.current_track == track_name and self.using_stream:
            if not self.muted and not pygame.mixer.music.get_busy():
                pygame.mixer.music.play(loops=-1)
            self._apply_mix_volumes()
            return

        self.current_track = track_name
        fname = self.TRACK_FILES[track_name]
        path = os.path.join(AUDIO_DIR, fname)

        if os.path.isfile(path):
            try:
                pygame.mixer.music.load(path)
                pygame.mixer.music.set_volume(self._effective_bgm_volume())
                pygame.mixer.music.play(loops=-1, fade_ms=max(0, int(fade_ms)))
                self.using_stream = True
                return
            except Exception:
                self.using_stream = False

        # Fallback pure-Python synth if OGG stream unavailable
        if self.fallback_bgm is None:
            self._build_fallback_techno()
        if self.fallback_bgm and not self.muted:
            self.fallback_bgm.set_volume(self._effective_bgm_volume() * 0.58)
            if self.fallback_channel is None or not self.fallback_channel.get_busy():
                self.fallback_channel = self.fallback_bgm.play(loops=-1)

    def start_bgm(self):
        self.set_track("title", fade_ms=320)

    def toggle_mute(self):
        self.muted = not self.muted
        if not self.ready:
            return self.muted
        if self.using_stream:
            self._apply_mix_volumes()
            if not self.muted and not pygame.mixer.music.get_busy():
                pygame.mixer.music.play(loops=-1)
        elif self.fallback_bgm:
            if self.muted and self.fallback_channel:
                self.fallback_channel.stop()
            elif not self.muted:
                self.fallback_bgm.set_volume(self._effective_bgm_volume() * 0.58)
                self.fallback_channel = self.fallback_bgm.play(loops=-1)
        if self.ambience_channel is not None:
            self.ambience_channel.set_volume(self._effective_ambience_volume())
        return self.muted

    def play(self, name, volume=0.72, pan=0.0):
        """Play a layered stereo SFX with anti-repetition round-robin and 3D equal-power panning."""
        if not self.ready or self.muted:
            return
        bank = self.sound_banks.get(name)
        if not bank:
            return

        # Micro-cooldown prevents duplicate-frame clipping distortion
        cd = self.COOLDOWNS.get(name, 0.0)
        now = time.monotonic()
        if cd > 0.0 and (now - self._last_play_t.get(name, 0.0)) < cd:
            return
        self._last_play_t[name] = now

        # Anti-repetition variant selection
        n = len(bank)
        if n == 1:
            idx = 0
        else:
            prev = self._last_variant.get(name, -1)
            idx = self._rng.randrange(n)
            if idx == prev:
                idx = (idx + 1 + self._rng.randrange(n - 1)) % n
            self._last_variant[name] = idx
        snd = bank[idx]

        vol = max(0.0, min(1.0, float(volume)))
        p = max(-0.85, min(0.85, float(pan)))
        if abs(p) < 0.02:
            snd.set_volume(vol)
            snd.play()
        else:
            ch = pygame.mixer.find_channel(True)
            if ch is not None:
                ang = (p + 1.0) * (math.pi * 0.25)
                # Normalized equal-power stereo panning
                vl = min(1.0, vol * math.cos(ang) * 1.4142)
                vr = min(1.0, vol * math.sin(ang) * 1.4142)
                snd.set_volume(1.0)
                ch.play(snd)
                ch.set_volume(vl, vr)
            else:
                snd.set_volume(vol)
                snd.play()
