"""Automated Audio Mastering, SFX Integrity & AudioEngine Integration Tests.

Run from repository root:
    python -m unittest discover -s tests -v
"""
import math
import os
import unittest

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from engine.audio import AudioEngine, SFX_DIR
from engine.combat import CombatEngine, FighterInput, MOVES
from engine.config import AUDIO_DIR, ROUNDS_TO_WIN
from engine.math3d import Camera3D
from engine.roster import CHARACTER_IDS
from engine.stages import STAGE_IDS

try:
    import numpy as np
    import soundfile as sf
    HAS_DSP_INSPECT = True
except ImportError:
    HAS_DSP_INSPECT = False


class AudioAssetQualityTests(unittest.TestCase):
    """Verify AAA studio mastering standards across all 11 OST tracks and 90 stereo SFX/ambience assets."""

    def test_all_ost_files_present_and_compact(self):
        self.assertGreaterEqual(len(AudioEngine.TRACK_FILES), 20)
        total_bytes = 0
        for key, fname in AudioEngine.TRACK_FILES.items():
            path = os.path.join(AUDIO_DIR, fname)
            self.assertTrue(os.path.isfile(path), f"Missing OST asset for '{key}': {path}")
            sz = os.path.getsize(path)
            self.assertGreater(sz, 100_000, f"OST asset suspiciously small: {fname}")
            total_bytes += sz
        # Footprint cap (v0.00.0.20: 38.5 MB after the NEON GUILLOTINE / SOVEREIGN OVERDRIVE remakes and OBSIDIAN PROTOCOL)
        self.assertLess(total_bytes, 38_500_000, f"OST footprint too large: {total_bytes} bytes")

    def test_all_sfx_and_stage_ambience_files_present(self):
        total_bytes = 0
        seen = set()
        for event_name, fnames in AudioEngine.SFX_MANIFEST.items():
            self.assertGreater(len(fnames), 0, f"Empty manifest for {event_name}")
            for fn in fnames:
                p = os.path.join(SFX_DIR, fn)
                self.assertTrue(os.path.isfile(p), f"Missing SFX asset: {p}")
                sz = os.path.getsize(p)
                self.assertGreater(sz, 1000, f"SFX asset suspiciously small: {fn}")
                if fn not in seen:
                    seen.add(fn)
                    total_bytes += sz
        for amb_key, amb_fn in AudioEngine.AMBIENCE_FILES.items():
            p = os.path.join(SFX_DIR, amb_fn)
            self.assertTrue(os.path.isfile(p), f"Missing stage ambience '{amb_key}': {p}")
            sz = os.path.getsize(p)
            self.assertGreater(sz, 10_000, f"Ambience suspiciously small: {amb_fn}")
            if amb_fn not in seen:
                seen.add(amb_fn)
                total_bytes += sz
        self.assertGreaterEqual(len(seen), 90)
        self.assertLess(total_bytes, 1_300_000, f"SFX bank too large: {total_bytes} bytes")

    def test_all_stages_and_fighters_have_valid_audio_mappings(self):
        for sid in STAGE_IDS:
            trk = AudioEngine.STAGE_TRACKS.get(sid)
            self.assertIn(trk, AudioEngine.TRACK_FILES, f"Stage '{sid}' mapped to unknown OST '{trk}'")
            amb = AudioEngine.STAGE_AMBIENCE.get(sid)
            self.assertIn(amb, AudioEngine.AMBIENCE_FILES, f"Stage '{sid}' mapped to unknown ambience '{amb}'")
        for cid in CHARACTER_IDS:
            self.assertIn(f"{cid}_swing", AudioEngine.SFX_MANIFEST)
            self.assertGreaterEqual(len(AudioEngine.SFX_MANIFEST[f"{cid}_swing"]), 2)
            self.assertIn(f"{cid}_super", AudioEngine.SFX_MANIFEST)
            self.assertIn(f"proj_{cid}", AudioEngine.SFX_MANIFEST)
            self.assertIn(AudioEngine.CHARACTER_TRACKS.get(cid), AudioEngine.TRACK_FILES)

    def test_all_combat_moves_reference_valid_sfx(self):
        valid_keys = set(AudioEngine.SFX_MANIFEST.keys())
        for move_id, md in MOVES.items():
            self.assertIn(md["sfx_swing"], valid_keys, f"Move '{move_id}' unknown sfx_swing")
            self.assertIn(md["sfx_hit"], valid_keys, f"Move '{move_id}' unknown sfx_hit")
        for essential in (
            "round", "guard_crush", "bell", "parry", "clash", "hit_counter",
            "hit_slash", "super_flash", "super_ready", "armor_absorb", "chill_proc",
            "lifesteal", "air_launch", "combo_finish", "proj_impact",
            "dash", "jump", "land", "footstep", "knockdown", "ring_out", "victory",
            "ui_move", "ui_confirm", "ui_cancel", "ui_palette",
            "ui_char_select", "ui_stage", "ui_track",
        ):
            self.assertIn(essential, valid_keys)

    @unittest.skipUnless(HAS_DSP_INSPECT, "soundfile/numpy required for spectral inspection")
    def test_ost_mastering_specs(self):
        for key, fname in AudioEngine.TRACK_FILES.items():
            path = os.path.join(AUDIO_DIR, fname)
            data, sr = sf.read(path)
            self.assertEqual(sr, 44100, f"{fname} must be 44.1 kHz")
            self.assertEqual(data.ndim, 2, f"{fname} must be stereo")
            self.assertEqual(data.shape[1], 2, f"{fname} must have 2 channels")
            self.assertTrue(np.all(np.isfinite(data)), f"{fname} has NaN/Inf")

            L, R = data[:, 0], data[:, 1]
            dc = float(max(abs(np.mean(L)), abs(np.mean(R))))
            self.assertLess(dc, 0.005, f"{fname} DC offset too high: {dc}")

            rms = math.sqrt(float(np.mean(data * data)) + 1e-12)
            rms_db = 20.0 * math.log10(rms)
            self.assertGreaterEqual(rms_db, -14.5, f"{fname} too quiet: {rms_db:.2f} dB")
            self.assertLessEqual(rms_db, -8.0, f"{fname} over-compressed: {rms_db:.2f} dB")

            # Wide stereo image while staying mono-compatible
            corr = float(np.corrcoef(L, R)[0, 1])
            self.assertGreaterEqual(corr, 0.40, f"{fname} phase correlation too low: {corr:.3f}")
            self.assertLessEqual(corr, 0.88, f"{fname} too mono: {corr:.3f}")
            mid = 0.5 * (L + R)
            side = 0.5 * (L - R)
            sm = float(np.sqrt(np.mean(side * side)) / (np.sqrt(np.mean(mid * mid)) + 1e-12))
            self.assertGreaterEqual(sm, 0.28, f"{fname} stereo S/M width too narrow: {sm:.3f}")

            # v0.00.0.13 dark master: sub-heavy hard-techno balance, but mids/presence/air must still be present
            spec = np.abs(np.fft.rfft(mid))
            freqs = np.fft.rfftfreq(len(mid), 1.0 / sr)
            e_tot = float(np.sum(spec * spec)) + 1e-12
            e_mid = float(np.sum(spec[(freqs >= 800) & (freqs < 3000)] ** 2)) / e_tot
            e_pres = float(np.sum(spec[(freqs >= 3000) & (freqs < 8000)] ** 2)) / e_tot
            e_air = float(np.sum(spec[(freqs >= 8000) & (freqs < 20000)] ** 2)) / e_tot
            self.assertGreaterEqual(e_mid, 0.06, f"{fname} midrange energy too hollow: {e_mid:.3f}")
            self.assertGreaterEqual(e_pres, 0.02, f"{fname} presence energy too dull: {e_pres:.3f}")
            self.assertGreaterEqual(e_air, 0.008, f"{fname} high air energy too muffled: {e_air:.3f}")

            # Seamless circular loop boundary
            seam = float(np.max(np.abs(data[0] - data[-1])))
            self.assertLess(seam, 0.08, f"{fname} loop seam jump too large: {seam:.4f}")

    @unittest.skipUnless(HAS_DSP_INSPECT, "soundfile/numpy required for SFX inspection")
    def test_sfx_and_ambience_mastering_specs(self):
        all_files = sorted(set(
            [fn for fnames in AudioEngine.SFX_MANIFEST.values() for fn in fnames]
            + list(AudioEngine.AMBIENCE_FILES.values())
        ))
        for fn in all_files:
            data, sr = sf.read(os.path.join(SFX_DIR, fn))
            self.assertEqual(sr, 44100, f"{fn} must be 44.1 kHz")
            self.assertEqual(data.shape[1], 2, f"{fn} must be stereo")
            self.assertTrue(np.all(np.isfinite(data)), f"{fn} has non-finite values")
            dc = float(np.max(np.abs(np.mean(data, axis=0))))
            self.assertLess(dc, 0.015, f"{fn} DC offset too high: {dc}")
            pk = float(np.max(np.abs(data)))
            self.assertLessEqual(pk, 1.08, f"{fn} clipping peak: {pk}")
            rms = float(np.sqrt(np.mean(data * data)))
            self.assertGreater(rms, 0.008, f"{fn} unexpectedly silent")
            if fn.endswith("_ambience.ogg"):
                seam = float(np.max(np.abs(data[0] - data[-1])))
                self.assertLess(seam, 0.05, f"{fn} ambience loop seam too large: {seam:.4f}")


class AudioEngineRuntimeTests(unittest.TestCase):
    """Verify AudioEngine runtime playback, 11-track switching, stage ambience, ducking & combat triggers."""

    @classmethod
    def setUpClass(cls):
        pygame.init()

    def test_engine_loads_all_banks_and_switches_all_tracks_and_stages(self):
        eng = AudioEngine(muted=False)
        self.assertTrue(eng.ready, "AudioEngine failed to initialize under dummy SDL driver")
        for event_name, files in AudioEngine.SFX_MANIFEST.items():
            self.assertIn(event_name, eng.sound_banks)
            self.assertEqual(len(eng.sound_banks[event_name]), len(files))
        for amb_key in AudioEngine.AMBIENCE_FILES:
            self.assertIn(amb_key, eng.ambience_banks)

        # Switch across all 11 distinctive OST tracks
        for trk in AudioEngine.TRACK_FILES:
            eng.set_track(trk, fade_ms=0)
            self.assertEqual(eng.current_track, trk)
            self.assertTrue(len(eng.get_track_title()) > 4)

        # Stage soundtrack & ambience routing across all 10 arenas
        seen_tracks = set()
        seen_ambs = set()
        for sid in STAGE_IDS:
            trk = eng.select_battle_track(sid)
            seen_tracks.add(trk)
            eng.set_stage_ambience(sid)
            seen_ambs.add(eng.current_ambience)
        self.assertGreaterEqual(len(seen_tracks), 8)
        self.assertEqual(len(seen_ambs), 4)

        # Live F4 battle track jukebox cycling visits every battle track
        eng.set_track("battle", fade_ms=0)
        cycled = {eng.current_track}
        for _ in range(len(AudioEngine.BATTLE_TRACKS)):
            eng.cycle_battle_track(1, fade_ms=0)
            cycled.add(eng.current_track)
        self.assertEqual(cycled, set(AudioEngine.BATTLE_TRACKS))

        # Anti-repetition variant selection across multi-take bank
        eng.COOLDOWNS = {}
        seen = set()
        prev_idx = -1
        for _ in range(12):
            eng.play("hit_heavy", volume=0.8, pan=0.45)
            idx = eng._last_variant["hit_heavy"]
            self.assertNotEqual(idx, prev_idx, "Round-robin repeated identical variant consecutively")
            prev_idx = idx
            seen.add(idx)
        self.assertGreaterEqual(len(seen), 2)

        # Smooth BGM ducking interpolation & pause attenuation
        eng.set_bgm_duck(0.35)
        for _ in range(40):
            eng.update(1.0 / 60.0)
        self.assertLess(eng._duck_cur, 0.50)
        eng.set_paused(True)
        self.assertLess(eng._effective_bgm_volume(), 0.25)
        eng.set_paused(False)
        eng.set_bgm_duck(1.0)
        for _ in range(90):
            eng.update(1.0 / 60.0)
        self.assertGreater(eng._duck_cur, 0.90)

        # Mute toggle
        self.assertTrue(eng.toggle_mute())
        self.assertEqual(eng._effective_bgm_volume(), 0.0)
        self.assertFalse(eng.toggle_mute())
        self.assertGreater(eng._effective_bgm_volume(), 0.2)

    def test_combat_dynamic_climax_victory_and_aaa_mechanic_sfx_hooks(self):
        played = []
        eng = AudioEngine(muted=True)
        orig_play = eng.play

        def spy_play(name, volume=0.72, pan=0.0):
            played.append(name)
            return orig_play(name, volume, pan)

        eng.play = spy_play
        combat = CombatEngine(audio=eng)
        cam = Camera3D()

        combat.start_match(cpu_vs_cpu=True, p1_char="vesper", p2_char="akane")
        eng.set_track(eng.select_battle_track("ossuary_catacombs"), fade_ms=0)
        self.assertEqual(eng.current_track, "battle_requiem")

        # Test Sovereign Gauge Ready + Vampiric Lifesteal + Oni Armor Absorb hooks
        combat.p1.rage = 95.0
        combat.p2.state = "heavy_cleave"
        combat.p2.move_id = "heavy_cleave"
        combat.p2.state_frames = 5  # Inside Akane's Oni Armor active window
        md_vamp = dict(combat.p1.moves["heavy_cleave"])
        md_vamp["lifesteal"] = 0.25
        md_vamp["chill"] = 90
        combat._deliver_hit(combat.p1, combat.p2, md_vamp, (0.0, 1.0, 0.0), 0.0, cam)
        self.assertIn("super_ready", played)
        self.assertIn("lifesteal", played)
        self.assertIn("chill_proc", played)
        self.assertIn("armor_absorb", played)

        # Winning Round 1 -> Round 2 is Match Point -> automatically engages "climax" track!
        combat.winner_slot = 0
        combat._finalize_round()
        self.assertEqual(combat.p1.rounds_won, 1)
        combat.round_num += 1
        combat.start_round()
        self.assertEqual(eng.current_track, "climax")

        # Winning Match -> automatically switches to "victory" track!
        combat.winner_slot = 0
        combat._finalize_round()
        self.assertEqual(combat.p1.rounds_won, ROUNDS_TO_WIN)
        self.assertEqual(combat.phase, "MATCH_END")
        self.assertEqual(eng.current_track, "victory")

        # Ensure step runs cleanly with audio ducking active
        combat.phase = "KO_SLOWMO"
        combat.phase_timer = 0.5
        combat.step(1.0 / 60.0, FighterInput(), FighterInput(), cam)
        self.assertLess(eng._duck_target, 0.5)


if __name__ == "__main__":
    unittest.main()
