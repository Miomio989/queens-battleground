"""Zero-bloat procedural gothic synth SFX & dark cathedral BGM engine (Pure Python + pygame.mixer)."""
import array
import math
import random
import pygame


class AudioEngine:
    """Synthesizes crisp fighting SFX and a dark gothic Castlevania/BlazBlue BGM loop in memory."""

    SAMPLE_RATE = 22050

    def __init__(self, muted=False):
        self.enabled = False
        self.muted = muted
        self.sfx = {}
        self.bgm_sound = None
        self.bgm_channel = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=self.SAMPLE_RATE, size=-16, channels=1, buffer=512)
            self.enabled = True
            self._build_all_sfx()
            self._build_bgm()
        except Exception:
            self.enabled = False

    def _make_sound(self, samples):
        buf = array.array("h", [max(-32767, min(32767, int(s * 32767.0))) for s in samples])
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _gen_whoosh(self, dur, f_start, f_end, gain=0.45):
        n = int(self.SAMPLE_RATE * dur)
        rng = random.Random(101)
        out = [0.0] * n
        phase = 0.0
        lp = 0.0
        for i in range(n):
            t = i / n
            env = math.sin(t * math.pi) ** 1.3
            freq = f_start + (f_end - f_start) * t
            phase += 2.0 * math.pi * freq / self.SAMPLE_RATE
            noise = rng.uniform(-1.0, 1.0)
            lp = lp * 0.72 + noise * 0.28
            out[i] = (lp * 0.65 + math.sin(phase) * 0.35) * env * gain
        return self._make_sound(out)

    def _gen_hit(self, dur, base_freq, punch=1.0, metallic=0.35):
        n = int(self.SAMPLE_RATE * dur)
        rng = random.Random(202)
        out = [0.0] * n
        phase1 = phase2 = 0.0
        for i in range(n):
            t = i / n
            env = math.exp(-t * 9.5)
            f1 = base_freq * math.exp(-t * 4.5) + 42.0
            phase1 += 2.0 * math.pi * f1 / self.SAMPLE_RATE
            phase2 += 2.0 * math.pi * (base_freq * 3.7) / self.SAMPLE_RATE
            crackle = rng.uniform(-1.0, 1.0) * math.exp(-t * 18.0)
            sig = math.sin(phase1) * 0.65 + math.sin(phase2) * metallic * math.exp(-t * 7.0) + crackle * 0.55
            out[i] = max(-1.0, min(1.0, sig * env * punch)) * 0.72
        return self._make_sound(out)

    def _gen_clash(self, dur=0.42, bell=False):
        n = int(self.SAMPLE_RATE * dur)
        out = [0.0] * n
        freqs = (880.0, 1318.5, 1975.5, 2793.0) if bell else (620.0, 1140.0, 1890.0, 2640.0)
        rng = random.Random(303)
        for i in range(n):
            t = i / n
            env = math.exp(-t * (4.2 if bell else 6.8))
            sig = 0.0
            for k, f in enumerate(freqs):
                sig += math.sin(2.0 * math.pi * f * (i / self.SAMPLE_RATE)) * (0.45 / (k + 1))
            spark = rng.uniform(-1.0, 1.0) * math.exp(-t * 24.0) * 0.45
            out[i] = max(-1.0, min(1.0, (sig + spark) * env * 0.85))
        return self._make_sound(out)

    def _gen_super_boom(self):
        dur = 0.68
        n = int(self.SAMPLE_RATE * dur)
        out = [0.0] * n
        p1 = p2 = 0.0
        for i in range(n):
            t = i / n
            env = (1.0 - t) ** 1.4
            f_sub = 135.0 * math.exp(-t * 3.2) + 36.0
            p1 += 2.0 * math.pi * f_sub / self.SAMPLE_RATE
            p2 += 2.0 * math.pi * (440.0 + 320.0 * math.sin(t * 9.0)) / self.SAMPLE_RATE
            out[i] = (math.sin(p1) * 0.72 + math.sin(p2) * 0.28 * math.exp(-t * 2.5)) * env * 0.85
        return self._make_sound(out)

    def _gen_ui_tone(self, freq, dur=0.09, harmonic=1.5):
        n = int(self.SAMPLE_RATE * dur)
        out = [0.0] * n
        for i in range(n):
            t = i / n
            env = math.exp(-t * 8.0) * min(1.0, t * 25.0)
            s = math.sin(2.0 * math.pi * freq * i / self.SAMPLE_RATE) * 0.65
            s += math.sin(2.0 * math.pi * freq * harmonic * i / self.SAMPLE_RATE) * 0.35
            out[i] = s * env * 0.48
        return self._make_sound(out)

    def _build_all_sfx(self):
        self.sfx["slash_light"] = self._gen_whoosh(0.16, 780.0, 210.0, 0.46)
        self.sfx["slash_heavy"] = self._gen_whoosh(0.26, 460.0, 95.0, 0.68)
        self.sfx["hit_light"] = self._gen_hit(0.16, 240.0, 0.95, 0.35)
        self.sfx["hit_heavy"] = self._gen_hit(0.28, 155.0, 1.35, 0.55)
        self.sfx["kick"] = self._gen_hit(0.18, 185.0, 1.1, 0.12)
        self.sfx["guard"] = self._gen_clash(0.24, bell=False)
        self.sfx["clash"] = self._gen_clash(0.45, bell=False)
        self.sfx["parry"] = self._gen_clash(0.50, bell=True)
        self.sfx["guard_crush"] = self._gen_hit(0.36, 110.0, 1.4, 0.75)
        self.sfx["wave"] = self._gen_whoosh(0.32, 320.0, 980.0, 0.56)
        self.sfx["super"] = self._gen_super_boom()
        self.sfx["ko"] = self._gen_hit(0.55, 92.0, 1.45, 0.65)
        self.sfx["round"] = self._gen_clash(0.55, bell=True)
        self.sfx["ui_move"] = self._gen_ui_tone(520.0, 0.06, 1.5)
        self.sfx["ui_confirm"] = self._gen_ui_tone(660.0, 0.16, 2.0)

    def _build_bgm(self):
        """Compact 8-bar D-minor gothic harpsichord + cathedral organ + bass loop (~9.6s)."""
        bpm = 132.0
        step_sec = 60.0 / bpm / 2.0  # 8th notes
        # Classic Castlevania / BlazBlue gothic arpeggio progression: Dm - Bb - Gm - A7
        bass_midi = [
            38, 38, 38, 38, 38, 38, 45, 41,
            34, 34, 34, 34, 34, 34, 41, 38,
            31, 31, 31, 31, 31, 31, 38, 34,
            33, 33, 33, 33, 37, 37, 40, 45,
        ]
        lead_midi = [
            62, 65, 69, 74, 72, 69, 65, 69,
            70, 65, 62, 65, 70, 74, 72, 70,
            67, 70, 74, 79, 77, 74, 70, 67,
            69, 64, 61, 64, 69, 73, 76, 73,
        ]
        n_steps = len(bass_midi)
        step_samples = int(self.SAMPLE_RATE * step_sec)
        total = n_steps * step_samples
        out = [0.0] * total

        def m2f(m):
            return 440.0 * (2.0 ** ((m - 69) / 12.0))

        for s in range(n_steps):
            fb = m2f(bass_midi[s])
            fl = m2f(lead_midi[s])
            base_i = s * step_samples
            for k in range(step_samples):
                t = k / step_samples
                sec = (base_i + k) / self.SAMPLE_RATE
                # Punchy gothic bass pulse
                b_env = math.exp(-t * 3.8)
                bass = (math.sin(2.0 * math.pi * fb * sec) + 0.45 * math.sin(4.0 * math.pi * fb * sec)) * b_env * 0.24
                # Plucky harpsichord / baroque synth lead
                l_env = math.exp(-t * 5.2) * min(1.0, t * 40.0)
                lead = (
                    math.sin(2.0 * math.pi * fl * sec) * 0.55
                    + math.sin(4.0 * math.pi * fl * sec) * 0.30
                    + math.sin(6.0 * math.pi * fl * sec) * 0.15
                ) * l_env * 0.22
                # Dark cathedral pipe-organ pad (sustained fifth)
                organ = (
                    math.sin(2.0 * math.pi * fb * 2.0 * sec) * 0.10
                    + math.sin(2.0 * math.pi * fb * 3.0 * sec) * 0.06
                )
                # Subtle gothic percussive pulse on beats
                kick = 0.0
                if s % 4 == 0 and t < 0.35:
                    kick = math.sin(2.0 * math.pi * (95.0 * math.exp(-t * 14.0)) * (t * step_sec)) * math.exp(-t * 11.0) * 0.20
                out[base_i + k] = max(-0.9, min(0.9, bass + lead + organ + kick))
        self.bgm_sound = self._make_sound(out)
        self.bgm_sound.set_volume(0.32)

    def start_bgm(self):
        if not self.enabled or self.muted or not self.bgm_sound:
            return
        try:
            if self.bgm_channel is None or not self.bgm_channel.get_busy():
                self.bgm_channel = self.bgm_sound.play(loops=-1)
        except Exception:
            pass

    def toggle_mute(self):
        self.muted = not self.muted
        if not self.enabled:
            return self.muted
        try:
            if self.muted:
                if self.bgm_channel:
                    self.bgm_channel.stop()
            else:
                self.start_bgm()
        except Exception:
            pass
        return self.muted

    def play(self, name, volume=0.75):
        if not self.enabled or self.muted:
            return
        snd = self.sfx.get(name)
        if snd is not None:
            try:
                snd.set_volume(volume)
                snd.play()
            except Exception:
                pass
