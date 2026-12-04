"""Real-time 3D Anime Facial Animation Controller for Queen's Battleground.

Inspired by Japanese 3D anime character systems (Project Diva F, Phantasy Star Online 2,
Idolmaster Xbox 360, Koikatsu, Persona 3 & 4):
  - 8 smooth 3D facial morph targets (blink, happy_eyes, brow_angry, brow_pain,
    mouth_open, mouth_smile, mouth_smirk, mouth_wince)
  - Natural autonomous organic blinking with asymmetric close/open timing & double-blinks
  - Combat-state expression choreography (fierce battle cries, super-flash glare,
    hitstun wincing, defensive grit, serene KO closure, radiant character-specific victory)
  - Living Title-screen personality showcase (eye contact, gentle blinks, subtle smiles)
  - Real-time 2D eye gaze tracking toward opponent/camera
  - Strictly deterministic & frame-rate independent (zero-dt freeze guaranteed)
"""
import math

MORPH_NAMES = (
    "blink",
    "happy_eyes",
    "brow_angry",
    "brow_pain",
    "mouth_open",
    "mouth_smile",
    "mouth_smirk",
    "mouth_wince",
)

# Per-character anime facial personality profiles & palette cues (used by GL & SW renderers)
CHARACTER_FACIAL_PROFILES = {
    "mireille": {
        "blink_period": 3.7,
        "blink_phase": 0.4,
        "idle_smirk": 0.16,
        "idle_smile": 0.05,
        "idle_brow_angry": 0.14,
        "title_smile": 0.24,
        "title_smirk": 0.28,
        "victory_happy_eyes": 0.35,
        "victory_smile": 0.72,
        "shout_scale": 0.92,
        "eye_iris": (112, 108, 224),
        "eye_iris_hi": (182, 198, 255),
        "eye_brow": (46, 36, 74),
        "lip_color": (218, 126, 134),
        "blush": (246, 174, 178),
    },
    "lisette": {
        "blink_period": 3.0,
        "blink_phase": 1.1,
        "idle_smirk": 0.10,
        "idle_smile": 0.34,
        "idle_brow_angry": 0.04,
        "title_smile": 0.68,
        "title_smirk": 0.12,
        "victory_happy_eyes": 0.88,
        "victory_smile": 0.95,
        "shout_scale": 0.96,
        "eye_iris": (54, 188, 146),
        "eye_iris_hi": (176, 252, 224),
        "eye_brow": (66, 138, 110),
        "lip_color": (236, 142, 148),
        "blush": (252, 176, 182),
    },
    "isolde": {
        "blink_period": 4.5,
        "blink_phase": 2.0,
        "idle_smirk": 0.14,
        "idle_smile": 0.02,
        "idle_brow_angry": 0.20,
        "title_smile": 0.16,
        "title_smirk": 0.30,
        "victory_happy_eyes": 0.22,
        "victory_smile": 0.56,
        "shout_scale": 0.84,
        "eye_iris": (64, 148, 242),
        "eye_iris_hi": (188, 236, 255),
        "eye_brow": (94, 144, 188),
        "lip_color": (224, 136, 148),
        "blush": (245, 182, 192),
    },
    "akane": {
        "blink_period": 3.4,
        "blink_phase": 0.7,
        "idle_smirk": 0.42,
        "idle_smile": 0.12,
        "idle_brow_angry": 0.24,
        "title_smile": 0.25,
        "title_smirk": 0.68,
        "victory_happy_eyes": 0.65,
        "victory_smile": 0.88,
        "shout_scale": 1.00,
        "eye_iris": (224, 72, 46),
        "eye_iris_hi": (255, 198, 92),
        "eye_brow": (162, 140, 128),
        "lip_color": (228, 128, 122),
        "blush": (250, 168, 162),
    },
    "seraphine": {
        "blink_period": 4.1,
        "blink_phase": 1.6,
        "idle_smirk": 0.04,
        "idle_smile": 0.24,
        "idle_brow_angry": 0.05,
        "title_smile": 0.56,
        "title_smirk": 0.08,
        "victory_happy_eyes": 0.74,
        "victory_smile": 0.86,
        "shout_scale": 0.88,
        "eye_iris": (228, 172, 48),
        "eye_iris_hi": (255, 244, 166),
        "eye_brow": (168, 136, 66),
        "lip_color": (236, 146, 142),
        "blush": (252, 184, 178),
    },
    "nyx": {
        "blink_period": 4.8,
        "blink_phase": 2.7,
        "idle_smirk": 0.18,
        "idle_smile": 0.08,
        "idle_brow_angry": 0.06,
        "title_smile": 0.28,
        "title_smirk": 0.24,
        "victory_happy_eyes": 0.42,
        "victory_smile": 0.62,
        "shout_scale": 0.82,
        "eye_iris": (212, 36, 68),
        "eye_iris_hi": (255, 144, 168),
        "eye_brow": (158, 154, 172),
        "lip_color": (218, 118, 134),
        "blush": (244, 174, 186),
    },
    "zaelith": {
        "blink_period": 5.2, "blink_phase": 1.3, "idle_smirk": 0.30, "idle_smile": 0.02, "idle_brow_angry": 0.16,
        "title_smile": 0.10, "title_smirk": 0.66, "victory_happy_eyes": 0.28, "victory_smile": 0.58, "shout_scale": 0.92,
        "eye_iris": (236, 64, 92), "eye_iris_hi": (255, 168, 176), "eye_brow": (214, 216, 232),
        "lip_color": (122, 62, 118), "blush": (150, 110, 170),
    },
    "marazel": {
        "blink_period": 3.9, "blink_phase": 2.2, "idle_smirk": 0.20, "idle_smile": 0.14, "idle_brow_angry": 0.08,
        "title_smile": 0.34, "title_smirk": 0.30, "victory_happy_eyes": 0.58, "victory_smile": 0.80, "shout_scale": 0.96,
        "eye_iris": (236, 176, 44), "eye_iris_hi": (255, 238, 150), "eye_brow": (140, 66, 34),
        "lip_color": (196, 96, 92), "blush": (240, 160, 140),
    },
    "caelithe": {
        "blink_period": 4.6, "blink_phase": 0.4, "idle_smirk": 0.06, "idle_smile": 0.16, "idle_brow_angry": 0.10,
        "title_smile": 0.30, "title_smirk": 0.10, "victory_happy_eyes": 0.40, "victory_smile": 0.70, "shout_scale": 1.0,
        "eye_iris": (40, 190, 150), "eye_iris_hi": (190, 255, 232), "eye_brow": (170, 146, 80),
        "lip_color": (214, 120, 122), "blush": (246, 176, 168),
    },
    "vesper": {
        "blink_period": 4.2,
        "blink_phase": 0.9,
        "idle_smirk": 0.48,
        "idle_smile": 0.08,
        "idle_brow_angry": 0.12,
        "title_smile": 0.18,
        "title_smirk": 0.72,
        "victory_happy_eyes": 0.30,
        "victory_smile": 0.66,
        "shout_scale": 0.90,
        "eye_iris": (208, 34, 78),
        "eye_iris_hi": (255, 138, 168),
        "eye_brow": (42, 30, 54),
        "lip_color": (210, 88, 108),
        "blush": (244, 168, 180),
    },
}


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


class FacialAnimator:
    """Smooth real-time anime facial expression & eye-gaze state machine."""

    def __init__(self, character_id="mireille"):
        self.character_id = character_id if character_id in CHARACTER_FACIAL_PROFILES else "mireille"
        self.profile = CHARACTER_FACIAL_PROFILES[self.character_id]
        self.reset()

    def reset(self):
        self.weights = {k: 0.0 for k in MORPH_NAMES}
        self.gaze_x = 0.0
        self.gaze_y = 0.0
        self._blink_clock = self.profile["blink_phase"]
        self._blink_dur = 0.185
        self._blink_interval = self.profile["blink_period"]
        self._blink_cycle_idx = 0
        self._last_time = 0.0

    def _compute_blink(self, dt, allow_blink):
        """Natural organic eyelid blink with snappy close, gentle open & periodic double-blink."""
        if not allow_blink:
            return 0.0
        self._blink_clock += dt
        if self._blink_clock >= self._blink_interval:
            self._blink_clock -= self._blink_interval
            self._blink_cycle_idx += 1
            # Every 4th blink produces a quick natural anime double-blink!
            if self._blink_cycle_idx % 4 == 0:
                self._blink_interval = 0.34
            else:
                # Deterministic gentle variation around character's natural blink cadence
                jitter = 0.55 * math.sin(self._blink_cycle_idx * 1.91 + self.profile["blink_phase"])
                self._blink_interval = max(2.2, self.profile["blink_period"] + jitter)

        t = self._blink_clock
        dur = self._blink_dur
        if 0.0 <= t < dur:
            # 38% snappy close, 16% brief hold, 46% smooth open
            u = t / dur
            if u < 0.38:
                s = u / 0.38
                return s * s * (3.0 - 2.0 * s)
            if u < 0.54:
                return 1.0
            s = (1.0 - u) / 0.46
            return s * s * (3.0 - 2.0 * s)
        return 0.0

    def _target_for_state(self, state, state_norm, time_now, title_mode):
        p = self.profile
        tgt = {k: 0.0 for k in MORPH_NAMES}
        allow_blink = True

        if title_mode:
            # Living anime showcase: gentle breathing charm, warm eye contact, subtle smile pulse
            pulse = 0.5 + 0.5 * math.sin(time_now * 1.15 + p["blink_phase"])
            tgt["mouth_smile"] = p["title_smile"] * (0.75 + 0.25 * pulse)
            tgt["mouth_smirk"] = p["title_smirk"] * (0.70 + 0.30 * (1.0 - pulse))
            tgt["happy_eyes"] = 0.14 * pulse if p["title_smile"] > 0.45 else 0.04 * pulse
            tgt["brow_angry"] = p["idle_brow_angry"] * 0.45
            return tgt, True

        if state in ("idle", "walk", "dash", "jump"):
            tgt["mouth_smirk"] = p["idle_smirk"]
            tgt["mouth_smile"] = p["idle_smile"]
            tgt["brow_angry"] = p["idle_brow_angry"] + (0.20 if state in ("dash", "jump") else 0.0)
            if state == "jump":
                tgt["mouth_open"] = 0.18
            return tgt, True

        if state in ("light_1", "light_2", "light_3", "sidestep_slash", "back_strike", "dash_strike", "guard_counter"):
            peak = math.sin(_clamp(state_norm, 0.0, 1.0) * math.pi)
            tgt["brow_angry"] = 0.55 + 0.30 * peak
            tgt["mouth_open"] = (0.38 if state == "light_3" else 0.22) * peak * p["shout_scale"]
            tgt["mouth_smirk"] = p["idle_smirk"] * 0.8 * (1.0 - peak)
            return tgt, False

        if state in ("heavy_cleave", "heavy_thrust", "kick_break", "special_wave", "special_launcher", "low_sweep", "air_slash"):
            peak = math.sin(_clamp(state_norm, 0.0, 1.0) * math.pi)
            tgt["brow_angry"] = 0.80 + 0.20 * peak
            tgt["mouth_open"] = (0.55 + 0.40 * peak) * p["shout_scale"]
            return tgt, False

        if state == "super_rites":
            # Dramatic anime Sovereign Art battle cry & intense focused gaze!
            peak = math.sin(_clamp(state_norm, 0.0, 1.0) * math.pi)
            tgt["brow_angry"] = 1.0
            tgt["mouth_open"] = (0.68 + 0.32 * peak) * p["shout_scale"]
            return tgt, False

        if state in ("guard", "parry"):
            tgt["brow_angry"] = 0.82
            tgt["blink"] = 0.18  # focused slight narrow
            tgt["mouth_wince"] = 0.32
            return tgt, False

        if state in ("hitstun", "guard_crush", "launched", "knockdown"):
            tgt["brow_pain"] = 0.95
            tgt["blink"] = 0.88
            tgt["mouth_wince"] = 0.78
            tgt["mouth_open"] = 0.30
            return tgt, False

        if state == "ko":
            tgt["blink"] = 1.0
            tgt["brow_pain"] = 0.48
            tgt["mouth_wince"] = 0.24
            tgt["mouth_open"] = 0.12
            return tgt, False

        if state == "victory":
            tgt["happy_eyes"] = p["victory_happy_eyes"]
            tgt["mouth_smile"] = p["victory_smile"]
            tgt["mouth_smirk"] = p["title_smirk"] * 0.35
            return tgt, True

        # Fallback: calm neutral battle stance
        tgt["mouth_smirk"] = p["idle_smirk"]
        return tgt, allow_blink

    def evaluate(self, dt, time_now, state, state_norm=0.0, title_mode=False,
                 target_gaze=(0.0, 0.0)):
        """Advance facial animation by dt and return (weights_dict, (gaze_x, gaze_y)).

        Zero dt returns the current pose untouched (guarantees pause/freeze invariants).
        """
        dt = max(0.0, min(float(dt), 0.1))
        if dt <= 0.0:
            return dict(self.weights), (self.gaze_x, self.gaze_y)

        self._last_time = time_now
        tgt, allow_blink = self._target_for_state(state, state_norm, time_now, title_mode)
        auto_blink = self._compute_blink(dt, allow_blink)
        if allow_blink:
            # Suppress blink overlap when eyes are happily closed in smile arc
            eff_blink = auto_blink * max(0.0, 1.0 - tgt["happy_eyes"] * 0.85)
            tgt["blink"] = max(tgt["blink"], eff_blink)

        # Fast crisp eyelid/brow response, smooth organic mouth transitions
        alpha_fast = 1.0 - math.exp(-dt * 24.0)
        alpha_med = 1.0 - math.exp(-dt * 14.0)
        for k in MORPH_NAMES:
            if k == "blink" and allow_blink and auto_blink > 0.02:
                # Preserve snappy blink curve directly
                self.weights[k] = _clamp(tgt[k], 0.0, 1.0)
            else:
                a = alpha_fast if k in ("blink", "brow_angry", "brow_pain") else alpha_med
                self.weights[k] = _clamp(self.weights[k] + (tgt[k] - self.weights[k]) * a, 0.0, 1.0)

        # Smooth 2D eye gaze tracking (+ gentle living glances in Title mode)
        gx, gy = float(target_gaze[0]), float(target_gaze[1])
        if title_mode:
            gx += 0.24 * math.sin(time_now * 0.62 + self.profile["blink_phase"])
            gy += 0.12 * math.sin(time_now * 0.43 + 1.1)
        gx = _clamp(gx, -1.0, 1.0)
        gy = _clamp(gy, -1.0, 1.0)
        g_alpha = 1.0 - math.exp(-dt * 10.0)
        self.gaze_x = _clamp(self.gaze_x + (gx - self.gaze_x) * g_alpha, -1.0, 1.0)
        self.gaze_y = _clamp(self.gaze_y + (gy - self.gaze_y) * g_alpha, -1.0, 1.0)

        return dict(self.weights), (self.gaze_x, self.gaze_y)

    @staticmethod
    def neutral_weights():
        return {k: 0.0 for k in MORPH_NAMES}
