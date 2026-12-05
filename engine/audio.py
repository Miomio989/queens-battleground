"""Studio High-BPM Techno / Techno-Trance / Breakbeat / Industrial OST & Layered Stereo Combat SFX Engine.

Streams 11 album-mastered seamless circular-tail stereo 44.1 kHz OGG Vorbis instrumental tracks
from ./data/audio/:
  - ost_title_pulse.ogg              ("Nocturne Circuit"    — 136 BPM dark analog synth-techno)
  - ost_battle_assault.ogg           ("Iron Liturgy"        — 148 BPM industrial techno/trance/breakbeat)
  - ost_battle_neon_guillotine.ogg   ("Neon Guillotine"     — 146 BPM acid rave / PayDay assault techno)
  - ost_battle_iron_reckoning.ogg    ("Iron Reckoning"      — 152 BPM Quake 3 industrial cyber-metal techno)
  - ost_battle_glacial_velocity.ogg  ("Glacial Velocity"    — 150 BPM Tekken/Cytus rolling psy-trance)
  - ost_battle_hypnotic_descent.ogg ("Hypnotic Descent"    — 156 BPM hypnotic acid hard-techno, 3-against-4 arp, rolling sub)
  - ost_battle_chrome_oblivion.ogg  ("Chrome Oblivion"     — 128 BPM dark synthwave, octave-arp bass, gated snare)
  - ost_battle_phantom_maelstrom.ogg ("Phantom Maelstrom"   — 142 BPM stormy big-beat breakbeat/acid)
  - ost_battle_cathedral_static.ogg ("Cathedral of Static" — 140 BPM industrial trance, gated super-saw, choir breakdown)
  - ost_battle_climax.ogg            ("Sovereign Overdrive" — 156 BPM Match-Point hyper-assault)
  - ost_victory_afterglow.ogg        ("Sanctuary Pulse"     — 132 BPM arcade victory electro-synthwave)

Loads a 90-asset studio-mastered stereo 44.1 kHz OGG SFX & 4-stage ambience bank from ./data/audio/sfx/:
  - Anti-repetition round-robin multi-take playback across slashes, blade-cuts, impacts, kicks, guards,
    footsteps, dashes, landings, and all 7 fighters' bespoke weapon swings
  - Dedicated AAA cues for Super Flash time-stop, Sovereign Gauge Ready, Oni Super Armor absorb,
    Glacial Chill proc, Vampiric Blood Drain, 7 elemental projectiles & arcane impact, aerial launches & combos
  - Stage-reactive seamless stereo ambience beds covering all 10 fighting arenas
  - Equal-power 3D stereo panning, smooth BGM ducking, and 100% zero-dependency pure-Python fallbacks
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
    """Streams album-mastered techno/trance/breakbeat OGG OST tracks and plays layered stereo combat SFX."""

    SR = 44100

    TRACK_FILES = {
        "title":             "ost_title_regalia.ogg",
        "title_legacy":      "ost_title_pulse.ogg",
        "battle_dynasty":    "ost_battle_crimson_dynasty.ogg",
        "battle_sonata":     "ost_battle_midnight_sonata.ogg",
        "battle_starfall":   "ost_battle_starfall_rush.ogg",
        "battle_cathedral":  "ost_battle_black_cathedral.ogg",
        "battle":            "ost_battle_assault.ogg",
        "battle_acid":       "ost_battle_neon_guillotine.ogg",
        "battle_industrial": "ost_battle_iron_reckoning.ogg",
        "battle_psy":        "ost_battle_glacial_velocity.ogg",
        "battle_breakbeat":  "ost_battle_hypnotic_descent.ogg",
        "battle_darksynth":  "ost_battle_chrome_oblivion.ogg",
        "battle_maelstrom":  "ost_battle_phantom_maelstrom.ogg",
        "battle_astral":     "ost_battle_cathedral_static.ogg",
        "climax":            "ost_battle_climax.ogg",
        "victory":           "ost_victory_afterglow.ogg",
        "battle_abyssal":    "ost_battle_abyssal_pulse.ogg",
        "battle_requiem":    "ost_battle_iron_requiem.ogg",
        "battle_blacksun":   "ost_battle_black_sun_trance.ogg",
        "battle_dusk":       "ost_battle_dusk_circuit.ogg",
        "battle_umbral":     "ost_battle_umbral_dance.ogg",
        "battle_willow":     "ost_battle_willow_hex.ogg",
        "battle_vigil":      "ost_battle_vigil_of_embers.ogg",
        "battle_nullsignal": "ost_battle_null_signal.ogg",
        "battle_voidbreaker": "ost_battle_voidbreaker.ogg",
        "battle_neonrequiem": "ost_battle_neon_requiem.ogg",
        "battle_obsidian": "ost_battle_obsidian_protocol.ogg",
    }

    TRACK_VOLUMES = {
        "title":             0.62,
        "title_legacy":      0.60,
        "battle_dynasty":    0.68,
        "battle_sonata":     0.68,
        "battle_starfall":   0.68,
        "battle_cathedral":  0.68,
        "battle":            0.66,
        "battle_acid":       0.66,
        "battle_industrial": 0.66,
        "battle_psy":        0.66,
        "battle_breakbeat":  0.66,
        "battle_darksynth":  0.65,
        "battle_maelstrom":  0.66,
        "battle_astral":     0.66,
        "climax":            0.68,
        "victory":           0.60,
        "battle_abyssal":    0.66,
        "battle_requiem":    0.66,
        "battle_blacksun":   0.66,
        "battle_dusk":       0.66,
        "battle_umbral":     0.66,
        "battle_willow":     0.66,
        "battle_vigil":      0.66,
        "battle_nullsignal": 0.66,
        "battle_voidbreaker": 0.66,
        "battle_neonrequiem": 0.66,
        "battle_obsidian": 0.66,
    }

    TRACK_TITLES = {
        "title":             "REGALIA (132 BPM)",
        "title_legacy":      "NOCTURNE CIRCUIT (136 BPM)",
        "battle_dynasty":    "CRIMSON DYNASTY (150 BPM)",
        "battle_sonata":     "MIDNIGHT SONATA (172 BPM)",
        "battle_starfall":   "STARFALL RUSH (160 BPM)",
        "battle_cathedral":  "BLACK CATHEDRAL (140 BPM)",
        "battle":            "IRON LITURGY (148 BPM)",
        "battle_acid":       "NEON GUILLOTINE (146 BPM)",
        "battle_industrial": "IRON RECKONING (152 BPM)",
        "battle_psy":        "GLACIAL VELOCITY (150 BPM)",
        "battle_breakbeat":  "HYPNOTIC DESCENT (156 BPM)",
        "battle_darksynth":  "CHROME OBLIVION (128 BPM)",
        "battle_maelstrom":  "PHANTOM MAELSTROM (142 BPM)",
        "battle_astral":     "CATHEDRAL OF STATIC (140 BPM)",
        "climax":            "SOVEREIGN OVERDRIVE (156 BPM)",
        "victory":           "SANCTUARY PULSE (132 BPM)",
        "battle_abyssal":    "ABYSSAL PULSE (150 BPM)",
        "battle_requiem":    "IRON REQUIEM (138 BPM)",
        "battle_blacksun":   "BLACK SUN TRANCE (142 BPM)",
        "battle_dusk":       "DUSK CIRCUIT (122 BPM)",
        "battle_umbral":     "UMBRAL DANCE (150 BPM)",
        "battle_willow":     "WILLOW HEX (134 BPM)",
        "battle_vigil":      "VIGIL OF EMBERS (140 BPM)",
        "battle_nullsignal": "NULL SIGNAL (148 BPM)",
        "battle_voidbreaker": "VOIDBREAKER (152 BPM)",
        "battle_neonrequiem": "NEON REQUIEM (118 BPM)",
        "battle_obsidian": "OBSIDIAN PROTOCOL (162 BPM)",
    }

    BATTLE_TRACKS = (
        "battle_cathedral",
        "battle_sonata",
        "battle_starfall",
        "battle_dynasty",
        "battle",
        "battle_acid",
        "battle_industrial",
        "battle_psy",
        "battle_breakbeat",
        "battle_darksynth",
        "battle_maelstrom",
        "battle_astral",
        "battle_abyssal",
        "battle_requiem",
        "battle_blacksun",
        "battle_dusk",
        "battle_umbral",
        "battle_willow",
        "battle_vigil",
        "battle_nullsignal",
        "battle_voidbreaker",
        "battle_neonrequiem",
        "battle_obsidian",
        "climax",
    )

    # Signature distinctive techno soundtrack per arena (all 10 stages in engine/stages.py)
    STAGE_TRACKS = {
        "saint_veronikas_belfry": "battle_cathedral",
        "obsidian_orangerie":     "battle_sonata",
        "ossuary_catacombs":      "battle_requiem",
        "boreal_abbey":           "battle_psy",
        "celestial_throne":       "battle_starfall",
        "weeping_necropolis":     "battle_abyssal",
        "maelstrom_brigantine":   "battle_maelstrom",
        "tidewater_pier":         "battle_dynasty",
        "astral_bastion":         "battle_blacksun",
        "sylvan_nave":            "battle_dusk",
    }

    # Fighter signature theme mapping (used as fallback or character-themed battle selection)
    CHARACTER_TRACKS = {
        "mireille":  "battle_cathedral",
        "lisette":   "battle_acid",
        "isolde":    "battle_psy",
        "akane":     "battle_abyssal",
        "seraphine": "battle_blacksun",
        "nyx":       "battle_requiem",
        "vesper":    "battle_dusk",
        "zaelith":   "battle_umbral",
        "marazel":   "battle_willow",
        "caelithe":  "battle_vigil",
    }

    # 4 seamless circular-looping environmental ambience beds covering all 10 arenas
    AMBIENCE_FILES = {
        "belfry":         "belfry_ambience.ogg",
        "storm_sea":      "storm_sea_ambience.ogg",
        "crypt_wind":     "crypt_wind_ambience.ogg",
        "astral_sanctum": "astral_sanctum_ambience.ogg",
    }

    STAGE_AMBIENCE = {
        "saint_veronikas_belfry": "belfry",
        "weeping_necropolis":     "belfry",
        "obsidian_orangerie":     "belfry",
        "maelstrom_brigantine":   "storm_sea",
        "tidewater_pier":         "storm_sea",
        "ossuary_catacombs":      "crypt_wind",
        "boreal_abbey":           "crypt_wind",
        "astral_bastion":         "astral_sanctum",
        "celestial_throne":       "astral_sanctum",
        "sylvan_nave":            "astral_sanctum",
    }

    # Mapping from logical event name -> tuple of studio stereo OGG filenames in ./data/audio/sfx/
    SFX_MANIFEST = {
        "slash_light":    ("slash_light_0.ogg", "slash_light_1.ogg", "slash_light_2.ogg"),
        "slash_heavy":    ("slash_heavy_0.ogg", "slash_heavy_1.ogg", "slash_heavy_2.ogg"),
        "slash_thrust":   ("slash_thrust.ogg",),
        "slash_launcher": ("slash_launcher.ogg",),
        "hit_light":      ("hit_light_0.ogg", "hit_light_1.ogg", "hit_light_2.ogg"),
        "hit_heavy":      ("hit_heavy_0.ogg", "hit_heavy_1.ogg", "hit_heavy_2.ogg"),
        "hit_slash":      ("hit_slash_0.ogg", "hit_slash_1.ogg", "hit_slash_2.ogg"),
        "hit_counter":    ("hit_counter.ogg",),
        "kick":           ("kick_0.ogg", "kick_1.ogg", "kick_2.ogg"),
        "guard":          ("guard_0.ogg", "guard_1.ogg", "guard_2.ogg"),
        "parry":          ("parry.ogg",),
        "guard_crush":    ("guard_crush.ogg",),
        "clash":          ("clash.ogg",),
        "wave":           ("wave.ogg",),
        "super":          ("super.ogg",),
        "super_flash":    ("super_flash.ogg",),
        "super_ready":    ("super_ready.ogg",),
        "armor_absorb":   ("armor_absorb.ogg",),
        "chill_proc":     ("chill_proc.ogg",),
        "lifesteal":      ("lifesteal.ogg",),
        "air_launch":     ("air_launch.ogg",),
        "combo_finish":   ("combo_finish.ogg",),
        "ko":             ("ko.ogg",),
        "ring_out":       ("ring_out.ogg",),
        "dash":           ("dash.ogg", "dash_1.ogg"),
        "jump":           ("jump.ogg",),
        "land":           ("land.ogg", "land_1.ogg"),
        "footstep":       ("footstep_0.ogg", "footstep_1.ogg", "footstep_2.ogg"),
        "knockdown":      ("knockdown.ogg",),
        "round":          ("round.ogg",),
        "bell":           ("bell.ogg",),
        "victory":        ("victory.ogg",),
        "ui_move":        ("ui_move.ogg",),
        "ui_confirm":     ("ui_confirm.ogg",),
        "ui_cancel":      ("ui_cancel.ogg",),
        "ui_palette":     ("ui_palette.ogg",),
        "ui_char_select": ("ui_char_select.ogg",),
        "ui_stage":       ("ui_stage.ogg",),
        "ui_track":       ("ui_track.ogg",),
        # All 7 fighters' bespoke multi-take weapon swings & Sovereign Art unleashes
        "mireille_swing":  ("mireille_swing_0.ogg", "mireille_swing_1.ogg"),
        "mireille_super":  ("mireille_super.ogg",),
        "lisette_swing":   ("lisette_swing.ogg", "lisette_swing_1.ogg"),
        "lisette_super":   ("lisette_super.ogg",),
        "isolde_swing":    ("isolde_swing.ogg", "isolde_swing_1.ogg"),
        "isolde_super":    ("isolde_super.ogg",),
        "akane_swing":     ("akane_swing.ogg", "akane_swing_1.ogg"),
        "akane_super":     ("akane_super.ogg",),
        "seraphine_swing": ("seraphine_swing.ogg", "seraphine_swing_1.ogg"),
        "seraphine_super": ("seraphine_super.ogg",),
        "nyx_swing":       ("nyx_swing.ogg", "nyx_swing_1.ogg"),
        "nyx_super":       ("nyx_super.ogg",),
        "vesper_swing":    ("vesper_swing.ogg", "vesper_swing_1.ogg"),
        "vesper_super":    ("vesper_super.ogg",),
        "zaelith_swing":   ("zaelith_swing.ogg", "zaelith_swing_1.ogg"),
        "zaelith_super":   ("zaelith_super.ogg",),
        "marazel_swing":   ("marazel_swing.ogg", "marazel_swing_1.ogg"),
        "marazel_super":   ("marazel_super.ogg",),
        "caelithe_swing":  ("caelithe_swing.ogg", "caelithe_swing_1.ogg"),
        "caelithe_super":  ("caelithe_super.ogg",),
        "proj_zaelith":    ("proj_zaelith.ogg",),
        "proj_marazel":    ("proj_marazel.ogg",),
        "proj_caelithe":   ("proj_caelithe.ogg",),
        # Bespoke elemental projectile launch cues & shared arcane detonation
        "proj_mireille":   ("proj_mireille.ogg",),
        "proj_lisette":    ("proj_lisette.ogg",),
        "proj_isolde":     ("proj_isolde.ogg",),
        "proj_akane":      ("proj_akane.ogg",),
        "proj_seraphine":  ("proj_seraphine.ogg",),
        "proj_nyx":        ("proj_nyx.ogg",),
        "proj_vesper":     ("proj_vesper.ogg",),
        "proj_impact":     ("proj_impact.ogg",),
    }

    # Short anti-spam cooldowns (seconds) so simultaneous hitboxes never clip or distort
    COOLDOWNS = {
        "slash_light":     0.032,
        "slash_heavy":     0.040,
        "hit_light":       0.028,
        "hit_heavy":       0.032,
        "hit_slash":       0.035,
        "guard":           0.030,
        "armor_absorb":    0.055,
        "chill_proc":      0.080,
        "lifesteal":       0.080,
        "super_ready":     0.500,
        "combo_finish":    0.160,
        "air_launch":      0.100,
        "land":            0.060,
        "dash":            0.060,
        "footstep":        0.140,
        "ui_move":         0.025,
        "mireille_swing":  0.034,
        "lisette_swing":   0.032,
        "isolde_swing":    0.036,
        "akane_swing":     0.042,
        "seraphine_swing": 0.036,
        "nyx_swing":       0.038,
        "vesper_swing":    0.032,
        "zaelith_swing":   0.028,
        "marazel_swing":   0.040,
        "caelithe_swing":  0.036,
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

        # Multi-stage seamless ambience beds (reserved channel 0)
        self.ambience_banks = {}
        self.current_ambience = "belfry"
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
            pygame.mixer.set_num_channels(32)
            pygame.mixer.set_reserved(1)  # Channel 0 reserved for stage ambience
            self.ambience_channel = pygame.mixer.Channel(0)
            self.ready = True
            self._load_or_build_sfx()
            self._load_ambiences()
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

    def _load_ambiences(self):
        """Load all 4 seamless stereo environmental stage ambience beds."""
        for key, fn in self.AMBIENCE_FILES.items():
            amb_path = os.path.join(SFX_DIR, fn)
            if os.path.isfile(amb_path):
                try:
                    self.ambience_banks[key] = pygame.mixer.Sound(amb_path)
                except Exception:
                    pass
        self.ambience_snd = self.ambience_banks.get("belfry")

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

        light_swings = {
            "slash_light", "slash_thrust", "dash", "jump",
            "mireille_swing", "lisette_swing", "isolde_swing",
            "seraphine_swing", "vesper_swing", "zaelith_swing", "caelithe_swing",
        }
        if needed_keys & light_swings:
            n = int(sr * 0.14)
            s, lp = [], 0.0
            for i in range(n):
                t, ti = i / float(n), i / float(sr)
                env = (math.sin(t * math.pi) ** 1.3)
                lp = lp * 0.72 + rng.uniform(-1.0, 1.0) * 0.28
                ring = math.sin(2.0 * math.pi * (940.0 - 440.0 * t) * ti) * 0.16
                s.append((lp * 0.58 + ring) * env * 0.68)
            for k in light_swings:
                register(k, s)

        heavy_swings = {"slash_heavy", "slash_launcher", "air_launch", "akane_swing", "nyx_swing", "marazel_swing"}
        if needed_keys & heavy_swings:
            n = int(sr * 0.24)
            s, lp = [], 0.0
            for i in range(n):
                t, ti = i / float(n), i / float(sr)
                env = (math.sin(t * math.pi) ** 1.15) * (1.0 - 0.18 * t)
                lp = lp * 0.84 + rng.uniform(-1.0, 1.0) * 0.16
                wh = math.sin(2.0 * math.pi * (560.0 - 320.0 * t) * ti) * 0.22
                lo = math.sin(2.0 * math.pi * (128.0 - 62.0 * t) * ti) * 0.30
                s.append((lp * 0.64 + wh + lo) * env * 0.82)
            for k in heavy_swings:
                register(k, s)

        light_hits = {"hit_light", "hit_slash", "land", "footstep"}
        if needed_keys & light_hits:
            n = int(sr * 0.12)
            s = [
                math.tanh((math.sin(2.0 * math.pi * (210.0 - 125.0 * (i / float(n))) * (i / float(sr))) * 0.76
                           + rng.uniform(-1.0, 1.0) * math.exp(-(i / float(n)) * 30.0) * 0.58) * 1.35)
                * math.exp(-(i / float(n)) * 15.0) * 0.84
                for i in range(n)
            ]
            for k in light_hits:
                register(k, s)

        heavy_hits = {"hit_heavy", "hit_counter", "knockdown", "proj_impact", "armor_absorb"}
        if needed_keys & heavy_hits:
            n = int(sr * 0.25)
            s = []
            for i in range(n):
                t, ti = i / float(n), i / float(sr)
                sub = math.sin(2.0 * math.pi * (152.0 - 94.0 * t) * ti)
                ring = math.sin(2.0 * math.pi * 1440.0 * ti) * math.exp(-t * 22.0) * 0.28
                cr = rng.uniform(-1.0, 1.0) * math.exp(-t * 17.0) * 0.64
                s.append(math.tanh((sub * 0.82 + cr + ring) * 1.45) * math.exp(-t * 8.5) * 0.92)
            for k in heavy_hits:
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

        metal_chimes = {"parry", "clash", "guard_crush", "chill_proc", "combo_finish", "super_ready"}
        if needed_keys & metal_chimes:
            n = int(sr * 0.40)
            s = [
                math.tanh((math.sin(2.0 * math.pi * 880.0 * (i / float(sr))) * 0.35
                           + math.sin(2.0 * math.pi * 1318.5 * (i / float(sr))) * 0.34
                           + math.sin(2.0 * math.pi * 2093.0 * (i / float(sr))) * 0.28
                           + rng.uniform(-1.0, 1.0) * math.exp(-(i / float(n)) * 28.0) * 0.42) * 1.25)
                * math.exp(-(i / float(n)) * 6.0) * 0.86
                for i in range(n)
            ]
            for k in metal_chimes:
                register(k, s)

        projs = {
            "wave", "lifesteal",
            "proj_mireille", "proj_lisette", "proj_isolde", "proj_akane",
            "proj_seraphine", "proj_nyx", "proj_vesper", "proj_zaelith", "proj_marazel", "proj_caelithe",
        }
        if needed_keys & projs:
            n = int(sr * 0.28)
            s = []
            for i in range(n):
                t, ti = i / float(n), i / float(sr)
                freq = 320.0 + 480.0 * math.sin(t * math.pi)
                v = math.sin(2.0 * math.pi * freq * ti) * 0.48 + math.sin(2.0 * math.pi * freq * 1.5 * ti) * 0.26
                s.append(v * (math.sin(t * math.pi) ** 0.85) * 0.72)
            for k in projs:
                register(k, s)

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

        supers = {
            "super", "super_flash", "ko", "ring_out",
            "mireille_super", "lisette_super", "isolde_super", "akane_super",
            "seraphine_super", "nyx_super", "vesper_super", "zaelith_super", "marazel_super", "caelithe_super",
        }
        if needed_keys & supers:
            n = int(sr * 0.62)
            s = []
            for i in range(n):
                t, ti = i / float(n), i / float(sr)
                v = (math.sin(2.0 * math.pi * (122.0 - 66.0 * t) * ti) * 0.60
                     + math.sin(2.0 * math.pi * 146.83 * ti) * 0.26
                     + rng.uniform(-1.0, 1.0) * math.exp(-t * 14.0) * 0.45)
                s.append(math.tanh(v * 1.35) * math.exp(-t * 3.8) * 0.92)
            for k in supers:
                register(k, s)

        for key, freqs, dur in (
            ("ui_move", (659.25, 987.77), 0.055),
            ("ui_confirm", (554.37, 739.99, 1108.73), 0.16),
            ("ui_cancel", (493.88, 369.99), 0.11),
            ("ui_palette", (880.0, 1318.51), 0.14),
            ("ui_char_select", (739.99, 1108.73, 1479.98), 0.16),
            ("ui_stage", (440.0, 659.25, 987.77), 0.20),
            ("ui_track", (523.25, 783.99), 0.12),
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
        base = self.TRACK_VOLUMES.get(self.current_track, 0.65)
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

    def set_stage_ambience(self, stage_id):
        """Switch seamlessly to the matching environmental ambience bed for the active arena."""
        amb_key = self.STAGE_AMBIENCE.get(stage_id, "belfry")
        if amb_key == self.current_ambience and self.ambience_snd is not None:
            self._ensure_ambience_playing()
            return
        self.current_ambience = amb_key
        snd = self.ambience_banks.get(amb_key) or self.ambience_banks.get("belfry")
        self.ambience_snd = snd
        if self.ready and self.ambience_channel is not None and snd is not None:
            try:
                self.ambience_channel.fadeout(240)
                self.ambience_channel.play(snd, loops=-1, fade_ms=360)
                self.ambience_channel.set_volume(self._effective_ambience_volume())
            except Exception:
                pass

    def select_battle_track(self, stage_id=None, p1_char=None, p2_char=None):
        """Return the signature distinctive techno battle track key for the active stage/matchup."""
        if stage_id and stage_id in self.STAGE_TRACKS:
            return self.STAGE_TRACKS[stage_id]
        if p2_char and p2_char in self.CHARACTER_TRACKS:
            return self.CHARACTER_TRACKS[p2_char]
        if p1_char and p1_char in self.CHARACTER_TRACKS:
            return self.CHARACTER_TRACKS[p1_char]
        return "battle"

    def cycle_battle_track(self, delta=1, fade_ms=220):
        """Live jukebox track switcher across all distinctive techno battle soundtracks."""
        tracks = self.BATTLE_TRACKS
        if self.current_track in tracks:
            idx = (tracks.index(self.current_track) + int(delta)) % len(tracks)
        else:
            idx = 0
        nxt = tracks[idx]
        self.set_track(nxt, fade_ms=fade_ms)
        return self.get_track_title(nxt)

    def get_track_title(self, track_name=None):
        key = track_name or self.current_track or "title"
        return self.TRACK_TITLES.get(key, key.upper())

    def set_track(self, track_name="title", fade_ms=260):
        """Switch seamlessly between all 11 distinctive studio techno OST tracks."""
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
