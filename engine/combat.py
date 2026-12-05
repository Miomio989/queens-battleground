"""3D Arcade Fighting Combat Engine for Queen's Battleground.

Combines:
  - Soulcalibur: 8-Way Run 3D sidestepping, circular arena Ring Out, Guard Impact Parry, sweeping arcs
  - Samurai Shodown: High-stakes heavy weapon damage, heavy hitstop, Sword Clashes, Stigmata Gauge
  - DMC4 / Bayonetta / Ninja Gaiden: 3-hit combo cancels, Demon Lance lunge, Rising Launcher, Blood Moon Wave, Sovereign Eclipse Overdrive
"""
import math
import random

from engine.animations import Animator
from engine.character_fx import emit_character_fx
from engine.character_motion import CharacterAnimator
from engine.facial import FacialAnimator
from engine.roster import build_moves, character, fighter_palette
from engine.config import ARENA_NAME, ARENA_RADIUS, FIGHTER_NAME, PALETTES, ROUND_TIME, ROUNDS_TO_WIN
from engine.math3d import angle_diff, clamp, lerp, RAD2DEG


# ==============================================================================
# MOVESET FRAME DATA (at 60 Hz simulation)
# ==============================================================================
# arc_deg: horizontal sweep half-angle (wide ~78° catches sidesteps; narrow ~26° is vertical & sidesteppable!)
MOVES = {
    "light_1": {
        "name": "THORN CUT",
        "startup": 8, "active": 6, "recovery": 14,
        "damage": 75, "chip": 8, "guard_dmg": 14,
        "range": 2.45, "arc_deg": 78.0, "is_vertical": False,
        "hitstop": 4, "hitstun": 18, "blockstun": 11,
        "push": 2.6, "lift": 0.0, "lunge": 2.8,
        "chain_to": "light_2", "guard_break": False, "clashable": False,
        "rage_gain": 9.0, "rage_cost": 0.0,
        "sfx_swing": "slash_light", "sfx_hit": "hit_light",
    },
    "light_2": {
        "name": "IRON REAP",
        "startup": 7, "active": 6, "recovery": 16,
        "damage": 85, "chip": 10, "guard_dmg": 16,
        "range": 2.55, "arc_deg": 84.0, "is_vertical": False,
        "hitstop": 5, "hitstun": 20, "blockstun": 12,
        "push": 3.0, "lift": 0.0, "lunge": 3.2,
        "chain_to": "light_3", "guard_break": False, "clashable": False,
        "rage_gain": 10.0, "rage_cost": 0.0,
        "sfx_swing": "slash_light", "sfx_hit": "hit_light",
    },
    "light_3": {
        "name": "CATHEDRAL WALTZ",
        "startup": 10, "active": 8, "recovery": 22,
        "damage": 125, "chip": 18, "guard_dmg": 26,
        "range": 2.75, "arc_deg": 145.0, "is_vertical": False,
        "hitstop": 8, "hitstun": 28, "blockstun": 15,
        "push": 5.8, "lift": 3.2, "lunge": 4.2,
        "chain_to": None, "guard_break": False, "clashable": True,
        "rage_gain": 14.0, "rage_cost": 0.0,
        "sfx_swing": "slash_heavy", "sfx_hit": "hit_heavy",
    },
    "sidestep_slash": {
        "name": "CIRCLING REAP",
        "startup": 10, "active": 7, "recovery": 17,
        "damage": 118, "chip": 14, "guard_dmg": 22,
        "range": 2.65, "arc_deg": 112.0, "is_vertical": False,
        "hitstop": 7, "hitstun": 26, "blockstun": 13,
        "push": 4.2, "lift": 1.2, "lunge": 4.0,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 13.0, "rage_cost": 0.0,
        "sfx_swing": "slash_heavy", "sfx_hit": "hit_heavy",
    },
    "heavy_cleave": {
        "name": "TOLL OF IRON",
        "startup": 16, "active": 7, "recovery": 24,
        "damage": 215, "chip": 28, "guard_dmg": 42,
        "range": 2.85, "arc_deg": 28.0, "is_vertical": True,
        "hitstop": 11, "hitstun": 32, "blockstun": 18,
        "push": 5.2, "lift": 2.4, "lunge": 3.6,
        "chain_to": None, "guard_break": False, "clashable": True,
        "rage_gain": 16.0, "rage_cost": 0.0,
        "chain_heavy": "heavy_follow",
        "sfx_swing": "slash_heavy", "sfx_hit": "hit_heavy",
    },
    "heavy_thrust": {
        "name": "STIGMATA PIERCE",
        "startup": 13, "active": 7, "recovery": 22,
        "damage": 165, "chip": 22, "guard_dmg": 34,
        "range": 3.25, "arc_deg": 24.0, "is_vertical": True,
        "hitstop": 9, "hitstun": 28, "blockstun": 16,
        "push": 6.4, "lift": 1.6, "lunge": 8.6,
        "chain_to": None, "guard_break": False, "clashable": True,
        "rage_gain": 14.0, "rage_cost": 0.0,
        "chain_heavy": "heavy_follow",
        "sfx_swing": "slash_thrust", "sfx_hit": "hit_heavy",
    },
    "kick_break": {
        "name": "CRESCENT HEEL",
        "startup": 10, "active": 6, "recovery": 16,
        "damage": 90, "chip": 0, "guard_dmg": 100,
        "range": 2.05, "arc_deg": 52.0, "is_vertical": False,
        "hitstop": 6, "hitstun": 24, "blockstun": 22,
        "push": 3.8, "lift": 1.2, "lunge": 3.4,
        "chain_to": None, "guard_break": True, "clashable": False,
        "rage_gain": 12.0, "rage_cost": 0.0,
        "sfx_swing": "slash_light", "sfx_hit": "kick",
    },
    "special_wave": {
        "name": "CHOIR CRESCENT",
        "startup": 14, "active": 6, "recovery": 20,
        "damage": 115, "chip": 18, "guard_dmg": 22,
        "range": 2.25, "arc_deg": 65.0, "is_vertical": False,
        "hitstop": 6, "hitstun": 22, "blockstun": 14,
        "push": 3.5, "lift": 0.0, "lunge": 1.5,
        "chain_to": None, "guard_break": False, "clashable": False,
        "spawns_wave": True,
        "rage_gain": 4.0, "rage_cost": 22.0,
        "sfx_swing": "wave", "sfx_hit": "hit_heavy",
    },
    "special_launcher": {
        "name": "ASCENSION FANG",
        "startup": 11, "active": 7, "recovery": 22,
        "damage": 135, "chip": 16, "guard_dmg": 26,
        "range": 2.45, "arc_deg": 38.0, "is_vertical": True,
        "hitstop": 8, "hitstun": 34, "blockstun": 14,
        "push": 2.6, "lift": 6.4, "lunge": 3.8,
        "chain_to": None, "guard_break": False, "clashable": True,
        "rage_gain": 12.0, "rage_cost": 15.0,
        "sfx_swing": "slash_launcher", "sfx_hit": "hit_heavy",
    },
    "super_rites": {
        "name": "LAST RITES",
        "startup": 14, "active": 24, "recovery": 22,
        "damage": 105, "chip": 22, "guard_dmg": 48,
        "range": 3.35, "arc_deg": 125.0, "is_vertical": False,
        "hitstop": 8, "hitstun": 36, "blockstun": 18,
        "push": 7.2, "lift": 4.2, "lunge": 10.2,
        "multi_hits": (14, 24, 34),
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 0.0, "rage_cost": 100.0,
        "sfx_swing": "super", "sfx_hit": "hit_heavy",
    },
    # ---- v0.00.0.12 expanded toolkit: retreat / low / aerial / counter / rush options ----
    "back_strike": {
        "name": "RETREAT TOLL",
        "startup": 9, "active": 5, "recovery": 17,
        "damage": 70, "chip": 7, "guard_dmg": 14,
        "range": 2.5, "arc_deg": 70.0, "is_vertical": False,
        "hitstop": 4, "hitstun": 20, "blockstun": 11,
        "push": 3.0, "lift": 0.0, "lunge": -2.4,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 8.0, "rage_cost": 0.0,
        "sfx_swing": "slash_light", "sfx_hit": "hit_light",
    },
    "low_sweep": {
        "name": "SEXTON'S SWEEP",
        "startup": 14, "active": 6, "recovery": 24,
        "damage": 100, "chip": 10, "guard_dmg": 20,
        "range": 2.55, "arc_deg": 125.0, "is_vertical": False, "low": True,
        "hitstop": 7, "hitstun": 26, "blockstun": 14,
        "push": 4.2, "lift": 2.2, "lunge": 2.2,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 11.0, "rage_cost": 0.0,
        "sfx_swing": "slash_heavy", "sfx_hit": "hit_heavy",
    },
    "air_slash": {
        "name": "AERIAL TOLL",
        "startup": 7, "active": 8, "recovery": 16,
        "damage": 95, "chip": 10, "guard_dmg": 18,
        "range": 2.4, "arc_deg": 90.0, "is_vertical": False,
        "hitstop": 5, "hitstun": 22, "blockstun": 12,
        "push": 3.6, "lift": 0.0, "lunge": 3.0,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 10.0, "rage_cost": 0.0,
        "sfx_swing": "slash_heavy", "sfx_hit": "hit_slash",
    },
    "guard_counter": {
        "name": "BELL RIPOSTE",
        "startup": 6, "active": 5, "recovery": 20,
        "damage": 95, "chip": 8, "guard_dmg": 40,
        "range": 2.6, "arc_deg": 60.0, "is_vertical": False,
        "hitstop": 7, "hitstun": 24, "blockstun": 15,
        "push": 4.2, "lift": 0.0, "lunge": 4.8,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 6.0, "rage_cost": 8.0,
        "sfx_swing": "slash_light", "sfx_hit": "hit_slash",
    },
    # ---- v0.00.0.12 combat depth: strings, launcher kick, air juggle and EX special ----
    "heavy_follow": {  # K, K : cancels the recovery of either heavy into a second, committal strike
        "name": "TOLLING FOLLOW-UP",
        "startup": 9, "active": 7, "recovery": 24,
        "damage": 120, "chip": 12, "guard_dmg": 26,
        "range": 2.7, "arc_deg": 120.0, "is_vertical": False,
        "hitstop": 8, "hitstun": 28, "blockstun": 15,
        "push": 5.2, "lift": 0.0, "lunge": 3.6,
        "chain_to": None, "guard_break": False, "clashable": True,
        "rage_gain": 12.0, "rage_cost": 0.0,
        "sfx_swing": "slash_heavy", "sfx_hit": "hit_heavy",
    },
    "rising_kick": {  # forward + L : mid-range launcher with a committed acrobatic kick
        "name": "BELFRY HEEL",
        "startup": 13, "active": 5, "recovery": 24,
        "damage": 90, "chip": 9, "guard_dmg": 24,
        "range": 2.2, "arc_deg": 48.0, "is_vertical": True,
        "hitstop": 7, "hitstun": 26, "blockstun": 14,
        "push": 2.4, "lift": 6.2, "lunge": 2.4,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 11.0, "rage_cost": 0.0,
        "sfx_swing": "kick", "sfx_hit": "hit_heavy",
    },
    "juggle_cut": {  # J against a launched opponent : fast two-contact air-combo extender
        "name": "AIR RECITAL",
        "startup": 6, "active": 10, "recovery": 18,
        "damage": 48, "chip": 6, "guard_dmg": 10,
        "range": 3.0, "arc_deg": 150.0, "is_vertical": False, "juggle": True,
        "multi_hits": (6, 12),
        "hitstop": 3, "hitstun": 18, "blockstun": 9,
        "push": 1.4, "lift": 4.6, "lunge": 2.6,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 6.0, "rage_cost": 0.0,
        "sfx_swing": "slash_light", "sfx_hit": "hit_slash",
    },
    "ex_special": {  # guard + U : meter-burning EX version of the signature art (3 contacts)
        "name": "EX STIGMATA BURST",
        "startup": 14, "active": 18, "recovery": 26,
        "damage": 62, "chip": 14, "guard_dmg": 34,
        "range": 3.1, "arc_deg": 170.0, "is_vertical": False,
        "multi_hits": (14, 21, 28),
        "hitstop": 6, "hitstun": 26, "blockstun": 14,
        "push": 3.2, "lift": 0.0, "lunge": 3.4,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 0.0, "rage_cost": 35.0,
        "sfx_swing": "super", "sfx_hit": "hit_heavy",
    },
    "dash_strike": {
        "name": "RUSHING TOLL",
        "startup": 6, "active": 6, "recovery": 18,
        "damage": 88, "chip": 10, "guard_dmg": 22,
        "range": 2.7, "arc_deg": 55.0, "is_vertical": False,
        "hitstop": 5, "hitstun": 22, "blockstun": 12,
        "push": 3.8, "lift": 0.0, "lunge": 6.2,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 9.0, "rage_cost": 0.0,
        "sfx_swing": "slash_light", "sfx_hit": "hit_slash",
    },
    # ---- v0.00.0.14 style arts: two signature moves per fighter (L + back / guard + K) ----
    "style_art": {  # L while holding back : evasive/mobile signature art, re-authored per fighter
        "name": "CAROLING WHIRL",
        "startup": 12, "active": 12, "recovery": 24,
        "damage": 60, "chip": 8, "guard_dmg": 16,
        "range": 2.6, "arc_deg": 200.0, "is_vertical": False,
        "multi_hits": (12, 19),
        "hitstop": 5, "hitstun": 24, "blockstun": 12,
        "push": 3.0, "lift": 0.0, "lunge": 2.4,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 9.0, "rage_cost": 0.0,
        "sfx_swing": "slash_heavy", "sfx_hit": "hit_slash",
    },
    "style_break": {  # guard + K : committal guard-crusher stance break, re-authored per fighter
        "name": "CONFESSOR'S CROSS",
        "startup": 20, "active": 6, "recovery": 28,
        "damage": 140, "chip": 0, "guard_dmg": 90,
        "range": 2.5, "arc_deg": 70.0, "is_vertical": True,
        "hitstop": 9, "hitstun": 30, "blockstun": 24,
        "push": 3.6, "lift": 1.0, "lunge": 3.0,
        "chain_to": None, "guard_break": True, "clashable": False,
        "rage_gain": 12.0, "rage_cost": 0.0,
        "sfx_swing": "slash_heavy", "sfx_hit": "hit_heavy",
    },
    # ---- v0.00.0.17 wake-up punish: L against a knocked-down opponent within reach (ground-only, ground-bounces once per knockdown)
    "down_strike": {
        "name": "NAIL THE KNELL",
        "startup": 15, "active": 5, "recovery": 30,
        "damage": 68, "chip": 0, "guard_dmg": 0,
        "range": 2.35, "arc_deg": 220.0, "is_vertical": True, "ground": True, "bounce": 2.7,
        "hitstop": 8, "hitstun": 20, "blockstun": 0,
        "push": 0.5, "lift": 0.0, "lunge": 1.0,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 7.0, "rage_cost": 0.0,
        "sfx_swing": "slash_heavy", "sfx_hit": "hit_heavy",
    },
    # ---- v0.00.0.18 side-arc kick: K + sideways input.  Evasive orbit kick: a few invulnerable frames while the body
    # slides around the opponent, then a leg-driven strike that hits a wide arc (re-authored per fighter).
    "arc_kick": {
        "name": "ARC STEP KICK",
        "startup": 13, "active": 6, "recovery": 24,
        "damage": 96, "chip": 6, "guard_dmg": 30,
        "range": 2.35, "arc_deg": 150.0, "is_vertical": False, "orbit": 3.0, "evade": 8,
        "hitstop": 7, "hitstun": 26, "blockstun": 15,
        "push": 4.0, "lift": 0.8, "lunge": 1.6,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 11.0, "rage_cost": 0.0,
        "sfx_swing": "slash_heavy", "sfx_hit": "hit_heavy",
    },
    # ---- v0.00.0.19 grapple: Heavy + Kick pressed together.  Unblockable close-range grab that beats a turtling guard;
    # it only connects with a grounded, un-stunned opponent, is slow to recover when it whiffs, and hurls the victim
    # over the thrower's shoulder to land behind her (ring-out danger at the edge), ground-bounce spent.
    "grapple": {
        "name": "IRON EMBRACE",
        "startup": 11, "active": 4, "recovery": 36,
        "damage": 128, "chip": 0, "guard_dmg": 0,
        "range": 1.55, "arc_deg": 105.0, "is_vertical": False, "throw": True, "unblockable": True, "bounce": 3.0,
        "hitstop": 12, "hitstun": 30, "blockstun": 0,
        "push": 3.2, "lift": 0.0, "lunge": 2.0,
        "chain_to": None, "guard_break": False, "clashable": False,
        "rage_gain": 14.0, "rage_cost": 0.0,
        "sfx_swing": "slash_heavy", "sfx_hit": "hit_heavy",
    },
}

DASH_CANCEL_COST = 22.0      # rage (Stigmata gauge) spent to cancel the recovery of a connected normal into a dash
DASH_CANCEL_NO = ("super_rites", "ex_special", "down_strike", "special_wave", "arc_kick", "grapple")


class ProjectileWave:
    """3D glowing character-specific elemental projectile (crescent, ice lance, cinder, skull wisp, rose, thread)."""

    def __init__(self, owner_id, x, y, z, yaw, color_inner, color_outer, speed=11.8, life=1.05, radius=1.05, style="mireille", move_data=None):
        self.owner_id = owner_id
        self.x = x
        self.y = y
        self.z = z
        self.yaw = yaw
        self.speed = speed
        self.vx = math.sin(yaw) * self.speed
        self.vz = math.cos(yaw) * self.speed
        self.life = life
        self.max_life = life
        self.radius = radius
        self.style = style
        self.move_data = dict(move_data) if move_data is not None else None
        self.color_inner = color_inner
        self.color_outer = color_outer
        self.hit = False


class SparkParticle:
    """3D hit/clash/parry spark streak."""

    def __init__(self, x, y, z, vx, vy, vz, color, life=0.32, size=0.08):
        self.x = x
        self.y = y
        self.z = z
        self.vx = vx
        self.vy = vy
        self.vz = vz
        self.color = color
        self.life = life
        self.max_life = life
        self.size = size


class ShockRing:
    """3D expanding shockwave ring for Guard Impact Parries, Heavy Impacts, and Super Flash."""

    def __init__(self, x, y, z, color, max_rad=2.2, life=0.35, horizontal=True):
        self.x = x
        self.y = y
        self.z = z
        self.color = color
        self.max_rad = max_rad
        self.life = life
        self.max_life = life
        self.horizontal = horizontal


WITCH_FRAMES = 84        # Witch Time: a perfect dodge slows the attacker to WITCH_SLOW of normal speed for this many ticks
WITCH_SLOW = 0.30
WITCH_COOLDOWN = 300     # ticks (after the trigger) before the same fighter can trigger it again
WITCH_DAMAGE = 1.15      # damage multiplier of the dodger's hits while Witch Time lasts
TECH_WINDOW = (6, 22)   # frames of the 32-frame knockdown in which a dash input rolls out of it


class FighterInput:
    """Normalized fighting input snapshot (shared by keyboard player & AI)."""

    __slots__ = ("fwd", "side", "jump", "dash", "guard", "light", "heavy", "kick", "special", "super_art")

    def __init__(self):
        self.fwd = 0.0       # +1 toward opponent, -1 away
        self.side = 0.0      # +1 sidestep right, -1 sidestep left
        self.jump = False
        self.dash = False
        self.guard = False
        self.light = False
        self.heavy = False
        self.kick = False
        self.special = False
        self.super_art = False


class Fighter:
    """Complete 3D fighting character instance (Mireille with selectable gothic livery)."""

    MAX_HP = 1000.0
    MAX_GUARD = 100.0
    MAX_RAGE = 100.0

    def __init__(self, slot_id, palette_idx=0, is_cpu=False, character_id="mireille"):
        self.slot_id = slot_id  # 0 = P1, 1 = P2
        self.palette_idx = palette_idx % len(PALETTES)
        self.is_cpu = is_cpu
        self.rounds_won = 0
        self.set_character(character_id)
        self.reset_for_round(slot_id)

    def set_character(self, character_id):
        spec = character(character_id)
        self.character_id = character_id if character_id in ("mireille", "lisette", "isolde", "akane", "seraphine", "nyx", "vesper", "zaelith", "marazel", "caelithe") else "mireille"
        self.spec = spec
        self.name = spec["name"]
        self.title = spec["title"]
        self.weapon_name = spec["weapon"]
        self.moves = build_moves(MOVES, self.character_id)
        for move_id, data in self.moves.items():
            data["move_id"] = move_id
        self.animator = CharacterAnimator(self.character_id, self.moves)
        self.facial = FacialAnimator(self.character_id)

    @property
    def palette(self):
        return fighter_palette(self.character_id, self.palette_idx, PALETTES)

    def reset_for_round(self, slot_id=None):
        if slot_id is not None:
            self.slot_id = slot_id
        self.x = -2.2 if self.slot_id == 0 else 2.2
        self.y = 0.0
        self.z = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.vz = 0.0
        self.yaw = math.pi * 0.5 if self.slot_id == 0 else -math.pi * 0.5
        self.prev_yaw = self.yaw

        self.hp = self.MAX_HP
        self.hp_trail = self.MAX_HP
        self.guard_gauge = self.MAX_GUARD
        self.rage = 25.0  # Start with partial Stigmata for immediate tactical Choir Crescent access!

        self.state = "idle"
        self.state_frames = 0
        self.state_total = 1
        self.move_id = None
        self.move_hit_done = False
        self.move_hit_stage = 0
        self.move_wave_spawned = False
        self.move_fx_emitted = False
        self.chill_frames = 0
        self.bleed_frames = 0   # Zaelith: Hemorrhage damage-over-time (never lethal)
        self.hex_frames = 0     # Marazel: Hex - target takes +12% damage
        self.armor_flash = 0.0
        self.queued_chain = None
        self.guard_press_frames = 0
        self.riposte_open = False
        self.invuln_frames = 0
        self.dash_cooldown = 0
        self.move_side = 1.0          # +1 / -1: which way an orbiting move (arc_kick) slides around the opponent
        self.floor_hit = False        # already ground-bounced during this knockdown (one wake-up punish per knockdown)
        self.dash_cancels = 0         # dash cancels performed this round (stat / tests)
        self.wave_cooldown = 0
        self.tech_cooldown = 0
        self.ring_out = False

        self.combo_hits = 0
        self.combo_damage = 0
        self.combo_timer = 0.0
        self.banner_text = ""
        self.banner_timer = 0.0

        # Active 3D greatsword ribbon trail: list of [base_xyz, tip_xyz, life, max_life]
        self.sword_trail = []
        self.last_sword_base = (self.x, 1.0, self.z)
        self.last_sword_tip = (self.x, 1.6, self.z)
        self.last_world_mats = None
        self.last_skin_mats = None
        self.flash_white = 0.0

        self.move_speed_local = 0.0
        self.side_speed_local = 0.0
        if hasattr(self, 'facial'):
            self.facial.reset()

    def is_attacking(self):
        return self.state in self.moves

    def is_incapacitated(self):
        return self.state in ("hitstun", "guard_crush", "launched", "knockdown", "ko")

    def can_act(self):
        return self.state in ("idle", "guard", "jump")

    def add_rage(self, amount):
        self.rage = clamp(self.rage + amount, 0.0, self.MAX_RAGE)

    def start_move(self, move_id, audio=None):
        md = self.moves[move_id]
        if self.rage < md["rage_cost"]:
            return False
        if move_id == "special_wave" and self.wave_cooldown > 0:
            return False
        self.rage = max(0.0, self.rage - md["rage_cost"])
        self.state = move_id
        self.move_id = move_id
        self.state_frames = 0
        self.state_total = md["startup"] + md["active"] + md["recovery"]
        self.move_hit_done = False
        self.move_hit_stage = 0
        self.move_wave_spawned = False
        self.move_fx_emitted = False
        self.queued_chain = None
        if move_id == "special_wave":
            self.wave_cooldown = 36
        if move_id == "super_rites":
            self.invuln_frames = 22
        if md.get("evade"):
            self.invuln_frames = max(self.invuln_frames, int(md["evade"]))
        if audio:
            pan = clamp(self.x / 5.0, -0.62, 0.62)
            sfx_key = "mireille_super" if (move_id == "super_rites" and self.character_id == "mireille") else md["sfx_swing"]
            audio.play(sfx_key, 0.82 if move_id == "super_rites" else 0.78, pan=pan)
            if self.character_id == "mireille" and move_id in ('light_3', 'sidestep_slash', 'heavy_cleave'):
                audio.play("mireille_swing", 0.56, pan=pan)
        return True

    def record_sword_trail(self, base_pt, tip_pt):
        self.last_sword_base = base_pt
        self.last_sword_tip = tip_pt
        if self.is_attacking():
            md = self.moves[self.state]
            if self.state_frames >= max(2, md["startup"] - 3) and self.state_frames <= md["startup"] + md["active"] + 5:
                max_life = 0.24 if self.state == "super_rites" else 0.16
                self.sword_trail.append([base_pt, tip_pt, max_life, max_life])
                if len(self.sword_trail) > 12:
                    self.sword_trail.pop(0)

    def record_offhand_trail(self, base_pt, tip_pt):
        """Dual-wield twin blade: contributes a ribbon segment without touching last_sword_* hit anchors."""
        if self.is_attacking():
            md = self.moves[self.state]
            if self.state_frames >= max(2, md["startup"] - 3) and self.state_frames <= md["startup"] + md["active"] + 5:
                max_life = 0.24 if self.state == "super_rites" else 0.16
                self.sword_trail.append([base_pt, tip_pt, max_life, max_life])
                if len(self.sword_trail) > 24:
                    self.sword_trail.pop(0)

    def decay_trails(self, dt):
        kept = []
        for seg in self.sword_trail:
            seg[2] -= dt
            if seg[2] > 0.0:
                kept.append(seg)
        self.sword_trail = kept


class CombatEngine:
    """Orchestrates 3D fighting rules, collisions, hitstop, rounds, VFX, and Soulcalibur camera."""

    def __init__(self, audio=None):
        self.audio = audio
        self.rng = random.Random(2026)
        self.p1 = Fighter(0, palette_idx=0, is_cpu=False)
        self.p2 = Fighter(1, palette_idx=1, is_cpu=True)
        self.fighters = (self.p1, self.p2)

        self.phase = "TITLE"  # TITLE, INTRO, FIGHT, KO_SLOWMO, ROUND_END, MATCH_END
        self.phase_timer = 0.0
        self.round_num = 1
        self.round_timer = ROUND_TIME
        self.winner_slot = -1
        self.win_reason = ""
        self.announcer_text = ""
        self.announcer_sub = ""
        self.announcer_timer = 0.0

        self.hitstop_frames = 0
        self.super_flash_timer = 0.0
        self.super_actor_slot = -1
        self.time_scale = 1.0
        self.time_now = 0.0
        self.witch_frames = 0            # remaining Witch Time ticks (perfect-dodge slow-motion for the opponent)
        self.witch_owner = -1            # slot of the fighter who dodged (runs at full speed)
        self.witch_cd = [0, 0]           # per-slot lockout
        self.witch_acc = [0.0, 0.0]      # per-slot fractional tick accumulator (slowed fighter steps only when >= 1)

        self.projectiles = []
        self.sparks = []
        self.rings = []
        self.elemental_props = []
        self.cpu_vs_cpu = False

    def start_match(self, cpu_vs_cpu=False, p1_palette=0, p2_palette=1, p1_char=None, p2_char=None):
        self.cpu_vs_cpu = cpu_vs_cpu
        if p1_char is not None:
            self.p1.set_character(p1_char)
        if p2_char is not None:
            self.p2.set_character(p2_char)
        if self.p1.character_id == self.p2.character_id and p1_palette == p2_palette:
            p2_palette = (p1_palette + 1) % len(PALETTES)
        self.p1.palette_idx = p1_palette % len(PALETTES)
        self.p2.palette_idx = p2_palette % len(PALETTES)
        self.p1.is_cpu = cpu_vs_cpu
        self.p2.is_cpu = True
        self.p1.rounds_won = 0
        self.p2.rounds_won = 0
        self.round_num = 1
        self.winner_slot = -1
        self.start_round()

    def start_round(self):
        self.p1.reset_for_round(0)
        self.p2.reset_for_round(1)
        self.projectiles.clear()
        self.sparks.clear()
        self.rings.clear()
        self.elemental_props.clear()
        self.round_timer = ROUND_TIME
        self.hitstop_frames = 0
        self.super_flash_timer = 0.0
        self.super_actor_slot = -1
        self.time_scale = 1.0
        self.witch_frames, self.witch_owner = 0, -1
        self.witch_cd = [0, 0]
        self.witch_acc = [0.0, 0.0]
        self.phase = "INTRO"
        self.phase_timer = 1.55
        self.announcer_text = f"ROUND {self.round_num}"
        self.announcer_sub = ARENA_NAME
        self.announcer_timer = 1.45
        if self.audio:
            self.audio.set_bgm_duck(1.0)
            # Engage 156 BPM Sovereign Overdrive automatically on Match Point / Final Round!
            if self.p1.rounds_won >= ROUNDS_TO_WIN - 1 or self.p2.rounds_won >= ROUNDS_TO_WIN - 1:
                self.audio.set_track("climax", fade_ms=320)
            self.audio.play("round", 0.78)

    def spawn_sparks(self, pos, color, count=14, speed=6.5, size=0.07):
        x, y, z = pos
        for _ in range(count):
            ang = self.rng.uniform(0.0, math.pi * 2.0)
            elev = self.rng.uniform(-0.35, 0.95)
            spd = self.rng.uniform(speed * 0.45, speed * 1.15)
            vx = math.cos(ang) * math.cos(elev) * spd
            vy = math.sin(elev) * spd + 1.2
            vz = math.sin(ang) * math.cos(elev) * spd
            self.sparks.append(SparkParticle(x, y, z, vx, vy, vz, color, life=self.rng.uniform(0.18, 0.36), size=size))

    def spawn_ring(self, pos, color, max_rad=2.2, life=0.35, horizontal=True):
        self.rings.append(ShockRing(pos[0], pos[1], pos[2], color, max_rad=max_rad, life=life, horizontal=horizontal))

    def step(self, dt_fixed, inp1, inp2, camera):
        """Advance fighting simulation by one fixed step (1/60s)."""
        self.time_now += dt_fixed

        # Dramatic BGM ducking during Super Flash & K.O. Slow-Mo
        if self.audio:
            if self.super_flash_timer > 0.0:
                self.audio.set_bgm_duck(0.38)
            elif self.phase == "KO_SLOWMO":
                self.audio.set_bgm_duck(0.34)
            else:
                self.audio.set_bgm_duck(1.0)

        # Handle dramatic Super Flash cinematic pause
        if self.super_flash_timer > 0.0:
            self.super_flash_timer = max(0.0, self.super_flash_timer - dt_fixed)
            self._update_vfx(dt_fixed * 0.35)
            self._update_camera(dt_fixed, camera)
            return

        # Handle Samurai Shodown crunchy hitstop freeze frames!
        if self.hitstop_frames > 0:
            self.hitstop_frames -= 1
            self._update_vfx(dt_fixed * 0.25)
            self._update_camera(dt_fixed, camera)
            return

        dt = dt_fixed * self.time_scale
        if self.announcer_timer > 0.0:
            self.announcer_timer = max(0.0, self.announcer_timer - dt_fixed)

        if self.phase == "TITLE":
            # Showcase Mireille poised heroically on the belfry seal
            self.p1.x, self.p1.y, self.p1.z = 0.0, 0.0, 0.0
            self.p1.yaw = -0.18
            self._update_camera(dt_fixed, camera)
            return

        if self.phase == "INTRO":
            self.phase_timer -= dt_fixed
            if self.phase_timer <= 0.45 and self.announcer_text != "ENGAGE!":
                self.announcer_text = "ENGAGE!"
                self.announcer_sub = "BELL OF JUDGEMENT"
                self.announcer_timer = 0.85
                if self.audio:
                    self.audio.play("bell", 0.72)
            if self.phase_timer <= 0.0:
                self.phase = "FIGHT"
            self._update_vfx(dt)
            self._update_camera(dt_fixed, camera)
            return

        if self.phase == "KO_SLOWMO":
            self.phase_timer -= dt_fixed
            self.time_scale = 0.24
            self._step_fighter_physics(self.p1, self.p2, FighterInput(), dt)
            self._step_fighter_physics(self.p2, self.p1, FighterInput(), dt)
            self._update_vfx(dt)
            if self.phase_timer <= 0.0:
                self.time_scale = 1.0
                self._finalize_round()
            self._update_camera(dt_fixed, camera)
            return

        if self.phase == "ROUND_END":
            self.phase_timer -= dt_fixed
            self._step_fighter_physics(self.p1, self.p2, FighterInput(), dt_fixed)
            self._step_fighter_physics(self.p2, self.p1, FighterInput(), dt_fixed)
            self._update_vfx(dt_fixed)
            if self.phase_timer <= 0.0:
                self.round_num += 1
                self.start_round()
            self._update_camera(dt_fixed, camera)
            return

        if self.phase == "MATCH_END":
            self.phase_timer += dt_fixed
            self._step_fighter_physics(self.p1, self.p2, FighterInput(), dt_fixed)
            self._step_fighter_physics(self.p2, self.p1, FighterInput(), dt_fixed)
            self._update_vfx(dt_fixed)
            self._update_camera(dt_fixed, camera)
            return

        # ===== ACTIVE FIGHT PHASE =====
        self.round_timer = max(0.0, self.round_timer - dt)
        if self.round_timer <= 0.0:
            self._trigger_timeout()
            return

        # WITCH TIME bookkeeping: the dodger keeps full speed, the dodged fighter crawls at WITCH_SLOW
        for i in range(2):
            if self.witch_cd[i] > 0:
                self.witch_cd[i] -= 1
        if self.witch_frames > 0:
            self.witch_frames -= 1
            owner = self.fighters[self.witch_owner]
            if owner.state in ("hitstun", "guard_crush", "knockdown", "ko") or owner.hp <= 0.0:
                self.witch_frames = 0                  # the dodger got caught: the spell breaks
            if self.witch_frames <= 0:
                self.witch_owner = -1
        if self.audio:
            self.audio.set_bgm_duck(0.62 if self.witch_frames > 0 else 1.0)

        # Step both fighters
        for f, opp, inp in ((self.p1, self.p2, inp1), (self.p2, self.p1, inp2)):
            if self.witch_frames > 0 and f.slot_id != self.witch_owner:
                self.witch_acc[f.slot_id] += WITCH_SLOW
                if self.witch_acc[f.slot_id] < 1.0:
                    continue
                self.witch_acc[f.slot_id] -= 1.0
            self._step_fighter_logic(f, opp, inp, dt, camera)

        # Resolve blade clash / weapon attacks / projectiles
        self._resolve_combat_interactions(camera)
        self._step_projectiles(dt, camera)
        self._resolve_body_pushbox()
        self._check_ring_out_and_ko(camera)
        self._update_vfx(dt)
        self._update_camera(dt_fixed, camera)

    def _begin_dash(self, f, inp, dir_x, dir_z, right_x, right_z):
        f.state = "dash"
        f.move_id = None
        f.state_frames = 0
        f.state_total = 13
        f.dash_cooldown = 24
        f.invuln_frames = 6
        # Dash in input direction (or forward toward opponent)
        df = inp.fwd if (abs(inp.fwd) > 0.1 or abs(inp.side) > 0.1) else 1.0
        ds = inp.side
        dl = max(1e-4, math.hypot(df, ds))
        df, ds = df / dl, ds / dl
        spd_m = f.spec["speed"] * (0.68 if f.chill_frames > 0 else 1.0)
        f.vx = (dir_x * df + right_x * ds) * (10.6 * spd_m)
        f.vz = (dir_z * df + right_z * ds) * (10.6 * spd_m)
        self.spawn_sparks((f.x, 0.7, f.z), f.palette["aura"], count=8, speed=3.5, size=0.05)
        if self.audio:
            self.audio.play("dash", 0.56, pan=clamp(f.x / 5.0, -0.62, 0.62))

    def _can_dash_cancel(self, f):
        """A connected normal can be cancelled out of its recovery for DASH_CANCEL_COST rage (not supers, EX, waves, wake-up strikes)."""
        if not f.is_attacking() or f.state in DASH_CANCEL_NO or f.y > 0.05:
            return False
        md = f.moves[f.state]
        connected = f.move_hit_done or f.move_hit_stage > 0
        return connected and f.state_frames >= md["startup"] + md["active"] and f.rage >= DASH_CANCEL_COST

    def _step_fighter_logic(self, f, opp, inp, dt, camera):
        if f.invuln_frames > 0:
            f.invuln_frames -= 1
        if f.dash_cooldown > 0:
            f.dash_cooldown -= 1
        if f.tech_cooldown > 0:
            f.tech_cooldown -= 1
        if f.wave_cooldown > 0:
            f.wave_cooldown -= 1
        if f.chill_frames > 0:
            f.chill_frames -= 1
        if f.hex_frames > 0:
            f.hex_frames -= 1
        if f.bleed_frames > 0:
            f.bleed_frames -= 1
            if f.hp > 1.0 and not getattr(self, "round_over", False):
                f.hp = max(1.0, f.hp - 0.30)
        if f.armor_flash > 0.0:
            f.armor_flash = max(0.0, f.armor_flash - dt * 4.5)
        if f.flash_white > 0.0:
            f.flash_white = max(0.0, f.flash_white - dt * 5.0)
        if f.banner_timer > 0.0:
            f.banner_timer = max(0.0, f.banner_timer - dt)
        if f.combo_timer > 0.0:
            f.combo_timer = max(0.0, f.combo_timer - dt)
            if f.combo_timer <= 0.0:
                f.combo_hits = 0
                f.combo_damage = 0

        # Smooth red damage trail catch-up
        if f.hp_trail > f.hp:
            f.hp_trail = max(f.hp, f.hp_trail - dt * 210.0)
        else:
            f.hp_trail = f.hp

        # Regenerate guard gauge when not blocking
        if f.state != "guard" and f.state != "guard_crush":
            f.guard_gauge = min(f.MAX_GUARD, f.guard_gauge + dt * 11.0)

        # Compute unit axis toward opponent in XZ plane
        dx = opp.x - f.x
        dz = opp.z - f.z
        dist = math.hypot(dx, dz)
        if dist > 1e-4:
            dir_x, dir_z = dx / dist, dz / dist
        else:
            dir_x, dir_z = math.sin(f.yaw), math.cos(f.yaw)
        # Right sidestep tangent perpendicular to opponent line
        right_x, right_z = -dir_z, dir_x
        target_yaw = math.atan2(dir_x, dir_z)

        # Track guard press frames for Just-Guard / Guard Impact Parry (6-frame window!)
        if inp.guard and f.can_act():
            f.guard_press_frames += 1
        else:
            f.guard_press_frames = 0

        if f.can_act():
            f.floor_hit = False
        # DASH CANCEL: dash during the recovery of a move that connected (costs rage, 6 invulnerable frames like a normal dash)
        if inp.dash and f.dash_cooldown <= 0 and self._can_dash_cancel(f):
            f.rage = max(0.0, f.rage - DASH_CANCEL_COST)
            f.dash_cancels += 1
            f.queued_chain = None
            self._begin_dash(f, inp, dir_x, dir_z, right_x, right_z)
            f.banner_text = "DASH CANCEL"
            f.banner_timer = 0.55
            self.spawn_ring((f.x, 0.9, f.z), f.palette["aura"], max_rad=1.7, life=0.22)

        # Handle attack chain buffering (J -> J -> J stylish combo!)
        if f.is_attacking():
            md = f.moves[f.state]
            if inp.light and md.get("chain_to") and f.state_frames >= md["startup"] + 2:
                f.queued_chain = md["chain_to"]
            elif inp.heavy and md.get("chain_heavy") and f.state_frames >= md["startup"] + 1:
                f.queued_chain = md["chain_heavy"]

        # Action initiation from neutral/guard/jump
        if f.can_act() and f.y <= 0.05:
            if inp.super_art and f.rage >= f.moves["super_rites"]["rage_cost"]:
                f.yaw = target_yaw
                if f.start_move("super_rites", self.audio):
                    self.super_flash_timer = 0.45
                    if self.audio:
                        self.audio.play("super_flash", 0.88, pan=clamp(f.x / 5.0, -0.45, 0.45))
                    self.super_actor_slot = f.slot_id
                    self.announcer_text = f.moves["super_rites"]["name"]
                    self.announcer_sub = f"{f.name}  —  {f.title}"
                    self.announcer_timer = 1.15
                    self.spawn_ring((f.x, 1.0, f.z), f.palette["aura"], max_rad=3.8, life=0.45)
                    emit_character_fx(self, f, f.moves["super_rites"])
                    f.move_fx_emitted = True
                    camera.trigger_shake(0.28, 0.35)
            elif (inp.light and opp.state == "knockdown" and not opp.floor_hit and not inp.guard and "down_strike" in f.moves
                  and dist <= f.moves["down_strike"]["range"] - 0.1 and opp.hp > 0):
                f.yaw = target_yaw
                if not f.start_move("down_strike", self.audio):
                    f.start_move("light_1", self.audio)
            elif inp.light and opp.state in ("launched", "hitstun") and opp.y > 0.45 and dist <= f.moves["juggle_cut"]["range"] and not inp.guard:
                f.yaw = target_yaw
                if not f.start_move("juggle_cut", self.audio):
                    f.start_move("light_1", self.audio)
            elif inp.heavy and inp.kick and not inp.guard and "grapple" in f.moves:
                f.yaw = target_yaw
                if not f.start_move("grapple", self.audio):
                    f.start_move("kick_break", self.audio)
            elif inp.special:
                f.yaw = target_yaw
                mv = "special_launcher" if inp.fwd > 0.35 else "special_wave"
                if inp.guard and f.rage >= f.moves["ex_special"]["rage_cost"]:
                    mv = "ex_special"
                if not f.start_move(mv, self.audio):
                    f.start_move("light_1", self.audio)
            elif inp.heavy and inp.guard and "style_break" in f.moves:
                f.yaw = target_yaw
                f.start_move("style_break", self.audio)
            elif inp.heavy:
                f.yaw = target_yaw
                mv = "heavy_thrust" if inp.fwd > 0.35 else ("low_sweep" if inp.fwd < -0.35 else "heavy_cleave")
                f.start_move(mv, self.audio)
            elif inp.kick:
                f.yaw = target_yaw
                if inp.fwd < -0.35 and "style_art" in f.moves:
                    f.start_move("style_art", self.audio)
                elif abs(inp.side) > 0.55 and abs(inp.fwd) < 0.35 and "arc_kick" in f.moves:
                    f.move_side = 1.0 if inp.side > 0 else -1.0
                    f.start_move("arc_kick", self.audio)
                else:
                    f.start_move("rising_kick" if inp.fwd > 0.35 else "kick_break", self.audio)
            elif inp.light:
                f.yaw = target_yaw
                if inp.guard and not f.start_move("guard_counter", self.audio):
                    f.start_move("light_1", self.audio)
                elif inp.guard:
                    pass
                elif abs(inp.side) > 0.55 and abs(inp.fwd) < 0.35:
                    f.start_move("sidestep_slash", self.audio)
                elif inp.fwd < -0.35:
                    f.start_move("back_strike", self.audio)
                else:
                    f.start_move("light_1", self.audio)
            elif inp.dash and f.dash_cooldown <= 0:
                f.yaw = target_yaw
                self._begin_dash(f, inp, dir_x, dir_z, right_x, right_z)
            elif inp.jump:
                f.state = "jump"
                f.vy = 6.9
                f.vx = (dir_x * inp.fwd + right_x * inp.side) * 3.6
                f.vz = (dir_z * inp.fwd + right_z * inp.side) * 3.6
                if self.audio:
                    self.audio.play("jump", 0.44, pan=clamp(f.x / 5.0, -0.62, 0.62))
            elif inp.guard:
                f.state = "guard"
                f.vx *= 0.65
                f.vz *= 0.65
                f.yaw += angle_diff(f.yaw, target_yaw) * min(1.0, dt * 14.0)
            else:
                f.state = "idle"
                # Soulcalibur 8-Way Run free 3D movement!
                spd_m = f.spec["speed"] * (0.65 if f.chill_frames > 0 else 1.0)
                spd_f = (4.2 if inp.fwd >= 0 else 3.3) * spd_m
                spd_s = 4.1 * spd_m
                tx = dir_x * (inp.fwd * spd_f) + right_x * (inp.side * spd_s)
                tz = dir_z * (inp.fwd * spd_f) + right_z * (inp.side * spd_s)
                f.vx = lerp(f.vx, tx, clamp(dt * 16.0, 0.0, 1.0))
                f.vz = lerp(f.vz, tz, clamp(dt * 16.0, 0.0, 1.0))
                f.yaw += angle_diff(f.yaw, target_yaw) * min(1.0, dt * 11.0)
        elif f.state == "dash" and inp.light and f.state_frames >= 3:
            # Dash cancel: rushing slash that carries the dash momentum
            f.yaw = target_yaw
            f.start_move("dash_strike", self.audio)
        elif f.state == "jump":
            # Aerial slash: brief hover into a diving cut
            if inp.heavy or inp.light:
                f.yaw = target_yaw
                f.start_move("air_slash", self.audio)
                f.vy = f.vy * 0.35 - 0.8

        # Advance active state frame counters
        self._step_fighter_physics(f, opp, inp, dt)

        # Compute local speeds for animator & ponytail physics
        fx, fz = math.sin(f.yaw), math.cos(f.yaw)
        rx, rz = -fz, fx
        f.move_speed_local = f.vx * fx + f.vz * fz
        f.side_speed_local = f.vx * rx + f.vz * rz

    def _start_tech_roll(self, f, opp, inp):
        """Ukemi (Soulcalibur / Tekken style): dash during the knockdown window to roll out of it.

        Side / back / forward input picks the roll direction; neutral is a quick in-place kip-up.  The roll grants 13 frames of
        invulnerability, costs guard gauge and has a cooldown so it cannot be spammed into a wake-up loop.
        """
        dx, dz = opp.x - f.x, opp.z - f.z
        dist = math.hypot(dx, dz)
        dir_x, dir_z = (dx / dist, dz / dist) if dist > 1e-4 else (math.sin(f.yaw), math.cos(f.yaw))
        right_x, right_z = -dir_z, dir_x
        side, fwd = inp.side, inp.fwd
        if abs(side) > 0.3:
            vx, vz = right_x * (1.0 if side > 0 else -1.0), right_z * (1.0 if side > 0 else -1.0)
        elif fwd < -0.3:
            vx, vz = -dir_x, -dir_z
        elif fwd > 0.3:
            vx, vz = dir_x, dir_z
        else:
            vx = vz = 0.0
        speed = 8.4 if (vx or vz) else 0.0
        f.vx, f.vz = vx * speed, vz * speed
        f.state = "tech_roll"
        f.state_frames = 0
        f.state_total = 18 if speed else 13
        f.invuln_frames = max(f.invuln_frames, 13)
        f.tech_cooldown = 150
        f.guard_gauge = max(0.0, f.guard_gauge - 16.0)
        self.spawn_ring((f.x, 0.05, f.z), (200, 190, 230), max_rad=1.2, life=0.22)
        if self.audio:
            self.audio.play("dash", 0.5, pan=clamp(f.x / 5.0, -0.62, 0.62))

    def _step_fighter_physics(self, f, opp, inp, dt):
        f.prev_yaw = f.yaw
        if f.is_attacking():
            md = f.moves[f.state]
            f.state_frames += 1
            # Forward momentum burst during attack startup -> active
            if f.state_frames == max(2, md["startup"] - 2):
                lunge = md["lunge"] * (0.72 if f.chill_frames > 0 else 1.0)
                f.vx = math.sin(f.yaw) * lunge
                f.vz = math.cos(f.yaw) * lunge
            else:
                f.vx *= 0.84
                f.vz *= 0.84
            if md.get("orbit") and f.state_frames == 2:
                # slide around the opponent on the circle tangent (same tangent as a side dash)
                f.vx += -math.cos(f.yaw) * md["orbit"] * f.move_side
                f.vz += math.sin(f.yaw) * md["orbit"] * f.move_side

            # Trigger signature elemental VFX at the active strike peak!
            if not f.move_fx_emitted and f.state_frames >= md["startup"]:
                f.move_fx_emitted = True
                emit_character_fx(self, f, md)

            # Spawn Character Elemental Projectile at active frame!
            if md.get("spawns_wave") and not f.move_wave_spawned and f.state_frames >= md["startup"]:
                f.move_wave_spawned = True
                sx = f.x + math.sin(f.yaw) * 1.15
                sz = f.z + math.cos(f.yaw) * 1.15
                self.projectiles.append(
                    ProjectileWave(
                        f.slot_id, sx, 1.05, sz, f.yaw,
                        f.palette["trail_inner"], f.palette["trail_outer"],
                        speed=md.get("wave_speed", 11.8),
                        life=md.get("wave_life", 1.05),
                        radius=md.get("wave_radius", 1.05),
                        style=f.character_id,
                        move_data=md,
                    )
                )
                self.spawn_sparks((sx, 1.05, sz), f.palette["aura"], count=10, speed=4.8)
                if self.audio:
                    self.audio.play(f"proj_{f.character_id}", 0.76, pan=clamp(sx / 5.0, -0.62, 0.62))

            # Execute queued combo chain cleanly once active window ends
            if f.queued_chain and f.state_frames >= md["startup"] + md["active"] + 2:
                nxt = f.queued_chain
                # Re-align slightly toward opponent on combo follow-up
                f.yaw = math.atan2(opp.x - f.x, opp.z - f.z)
                f.start_move(nxt, self.audio)
            elif f.state_frames >= f.state_total:
                f.state = "jump" if f.y > 0.06 else "idle"
                f.move_id = None
        elif f.state in ("dash", "parry", "hitstun", "guard_crush", "knockdown", "tech_roll"):
            f.state_frames += 1
            if (f.state == "knockdown" and inp.dash and f.hp > 0 and not f.ring_out and f.tech_cooldown <= 0
                    and TECH_WINDOW[0] <= f.state_frames <= TECH_WINDOW[1]):
                self._start_tech_roll(f, opp, inp)
            fric = 0.88 if f.state == "dash" else (0.90 if f.state == "tech_roll" else 0.84)
            f.vx *= fric
            f.vz *= fric
            if f.state_frames >= f.state_total and f.hp > 0:
                f.state = "idle"
        elif f.state == "launched":
            f.vx *= 0.96
            f.vz *= 0.96
        elif f.state in ("ko", "victory"):
            f.vx *= 0.88
            f.vz *= 0.88

        # Integrate 3D position + gravity
        f.x += f.vx * dt
        f.z += f.vz * dt
        if f.y > 0.0 or f.vy != 0.0 or f.ring_out:
            f.vy -= 18.5 * dt
            f.y += f.vy * dt
            if not f.ring_out and f.y <= 0.0:
                f.y = 0.0
                if f.state == "launched":
                    f.vy = 0.0
                    f.state = "knockdown" if f.hp > 0 else "ko"
                    f.state_frames = 0
                    f.state_total = 32
                    self.spawn_ring((f.x, 0.05, f.z), (195, 185, 220), max_rad=1.5, life=0.25)
                    if self.audio:
                        self.audio.play("knockdown", 0.72, pan=clamp(f.x / 5.0, -0.62, 0.62))
                else:
                    f.vy = 0.0
                    if f.state == "jump":
                        f.state = "idle"
                        if self.audio:
                            self.audio.play("land", 0.46, pan=clamp(f.x / 5.0, -0.62, 0.62))
        f.decay_trails(dt)

    def _is_move_active_now(self, f):
        if not f.is_attacking():
            return False
        md = f.moves[f.state]
        multi = md.get("multi_hits")
        if multi:
            if f.move_hit_stage < len(multi) and f.state_frames >= multi[f.move_hit_stage]:
                return True
            return False
        return (not f.move_hit_done) and (md["startup"] <= f.state_frames <= md["startup"] + md["active"])

    def _in_weapon_arc(self, att, dfn, md):
        dx = dfn.x - att.x
        dz = dfn.z - att.z
        dist = math.hypot(dx, dz)
        if dist > md["range"]:
            return False
        if abs(dfn.y - att.y) > 1.85:
            return False
        if md.get("ground") and (dfn.state != "knockdown" or dfn.floor_hit):
            return False  # wake-up strikes only connect with a fighter lying on the floor
        if md.get("throw") and (dfn.y > 0.2 or dfn.state in ("launched", "knockdown", "hitstun", "guard_crush", "tech_roll", "ko")):
            return False  # a grapple needs a grounded, un-stunned target (it whiffs against airborne / downed fighters)
        if md.get("low") and dfn.y - att.y > 0.55:
            return False  # sweeps whiff against airborne targets
        to_dfn = math.atan2(dx, dz)
        ang = abs(angle_diff(att.yaw, to_dfn)) * RAD2DEG
        return ang <= md["arc_deg"]

    def _resolve_combat_interactions(self, camera):
        a1 = self._is_move_active_now(self.p1)
        a2 = self._is_move_active_now(self.p2)

        # Samurai Shodown SWORD CLASH when two clashable heavy blades collide simultaneously!
        if a1 and a2:
            m1, m2 = self.p1.moves[self.p1.state], self.p2.moves[self.p2.state]
            if m1["clashable"] and m2["clashable"]:
                dist = math.hypot(self.p2.x - self.p1.x, self.p2.z - self.p1.z)
                if dist <= max(m1["range"], m2["range"]):
                    self.p1.move_hit_done = True
                    self.p2.move_hit_done = True
                    mid = ((self.p1.x + self.p2.x) * 0.5, 1.15, (self.p1.z + self.p2.z) * 0.5)
                    self.hitstop_frames = 12
                    camera.trigger_shake(0.32, 0.30)
                    self.spawn_sparks(mid, (255, 225, 120), count=26, speed=8.8, size=0.09)
                    self.spawn_ring(mid, (255, 210, 95), max_rad=2.8, life=0.38, horizontal=False)
                    self.announcer_text = "BLADE CLASH!"
                    self.announcer_sub = "STEEL COLLISION"
                    self.announcer_timer = 0.75
                    for f, other in ((self.p1, self.p2), (self.p2, self.p1)):
                        ang = math.atan2(f.x - other.x, f.z - other.z)
                        f.vx = math.sin(ang) * 5.8
                        f.vz = math.cos(ang) * 5.8
                        f.add_rage(18.0)
                    if self.audio:
                        self.audio.play("clash", 0.92)
                    return

        if a1:
            self._apply_melee_check(self.p1, self.p2, camera)
        if a2:
            self._apply_melee_check(self.p2, self.p1, camera)

    def _perfect_dodge(self, att, dfn, md, camera):
        """A dash's invulnerable frames swallow an attack that would have connected -> WITCH TIME (Bayonetta-style)."""
        if dfn.state != "dash" or dfn.invuln_frames <= 0 or self.witch_cd[dfn.slot_id] > 0 or self.witch_frames > 0:
            return False
        if md.get("unblockable") or md.get("move_id") == "grapple":
            return False                                  # throws are dodged by timing alone, no reward
        if md.get("multi_hits"):
            att.move_hit_stage += 1
        else:
            att.move_hit_done = True
        self.witch_frames = WITCH_FRAMES
        self.witch_owner = dfn.slot_id
        self.witch_cd[dfn.slot_id] = WITCH_FRAMES + WITCH_COOLDOWN
        self.witch_acc[att.slot_id] = 0.0
        dfn.add_rage(20.0)
        dfn.dodges = getattr(dfn, "dodges", 0) + 1
        dfn.banner_text = "WITCH TIME!"
        dfn.banner_timer = 1.0
        pos = (dfn.x, 1.0, dfn.z)
        self.spawn_sparks(pos, (190, 120, 255), count=26, speed=5.2, size=0.07)
        self.spawn_ring(pos, (170, 110, 255), max_rad=2.6, life=0.42, horizontal=True)
        self.spawn_ring(pos, (255, 150, 235), max_rad=1.8, life=0.30, horizontal=False)
        camera.trigger_cinematic_punch(fov_delta=-3.0, roll_deg=1.8 if dfn.slot_id == 0 else -1.8, duration=0.42)
        if self.audio:
            self.audio.play("parry", 0.55, pan=clamp(dfn.x / 5.0, -0.58, 0.58))
        return True

    def _apply_melee_check(self, att, dfn, camera):
        if (not att.is_attacking()) or dfn.hp <= 0:
            return
        md = att.moves[att.state]
        if dfn.invuln_frames > 0:
            if dfn.state == "dash" and self._in_weapon_arc(att, dfn, md):
                self._perfect_dodge(att, dfn, md, camera)
            return
        if not self._in_weapon_arc(att, dfn, md):
            return

        # Mark hit consumed
        if md.get("multi_hits"):
            att.move_hit_stage += 1
        else:
            att.move_hit_done = True

        hit_pt = (
            lerp(att.x, dfn.x, 0.65),
            dfn.y + 1.12,
            lerp(att.z, dfn.z, 0.65),
        )
        push_ang = math.atan2(dfn.x - att.x, dfn.z - att.z)
        self._deliver_hit(att, dfn, md, hit_pt, push_ang, camera)

    def _deliver_hit(self, att, dfn, md, hit_pt, push_ang, camera):
        # Check Guard / Guard Impact Parry!
        if dfn.state == "guard" and not md.get("unblockable"):
            # Soulcalibur GUARD IMPACT PARRY (pressed Guard within 7 frames of strike!)
            if dfn.guard_press_frames <= 7 and not md["guard_break"]:
                dfn.state = "parry"
                dfn.state_frames = 0
                dfn.state_total = 12
                dfn.invuln_frames = 14
                dfn.add_rage(26.0)
                dfn.banner_text = "IRON REPEL!"
                dfn.banner_timer = 0.85
                att.state = "guard_crush"
                att.state_frames = 0
                att.state_total = 28
                att.riposte_open = True      # Souls-style: the repelled attacker is open to a critical riposte
                att.vx = -math.sin(push_ang) * 4.2
                att.vz = -math.cos(push_ang) * 4.2
                self.hitstop_frames = 10
                camera.trigger_shake(0.22, 0.22)
                camera.trigger_cinematic_punch(fov_delta=-4.2, roll_deg=-2.8 if dfn.slot_id == 0 else 2.8, duration=0.34)
                self.spawn_sparks(hit_pt, (90, 255, 195), count=22, speed=7.5, size=0.08)
                self.spawn_ring(hit_pt, (85, 255, 185), max_rad=2.5, life=0.35, horizontal=False)
                if self.audio:
                    self.audio.play("parry", 0.90, pan=clamp(hit_pt[0] / 5.0, -0.58, 0.58))
                return

            # Valkyrie Kick / Guard Break SHATTERS standing guard!
            if md["guard_break"] or dfn.guard_gauge <= md["guard_dmg"]:
                dfn.guard_gauge = 0.0
                dfn.riposte_open = False
                dfn.state = "guard_crush"
                dfn.state_frames = 0
                dfn.state_total = 32
                dfn.vx = math.sin(push_ang) * (md["push"] * 1.15)
                dfn.vz = math.cos(push_ang) * (md["push"] * 1.15)
                dfn.banner_text = "GUARD SHATTER!"
                dfn.banner_timer = 0.95
                dfn.hp = max(1.0, dfn.hp - md["damage"] * 0.45)
                att.add_rage(15.0)
                self.hitstop_frames = 10
                camera.trigger_shake(0.26, 0.25)
                camera.trigger_cinematic_punch(fov_delta=-4.8, roll_deg=3.4 if att.slot_id == 0 else -3.4, duration=0.38)
                self.spawn_sparks(hit_pt, (255, 110, 45), count=24, speed=7.8, size=0.085)
                self.spawn_ring(hit_pt, (255, 85, 40), max_rad=2.4, life=0.32, horizontal=False)
                if self.audio:
                    self.audio.play("guard_crush", 0.90, pan=clamp(hit_pt[0] / 5.0, -0.58, 0.58))
                return

            # Standard Solid Block (chip damage + metallic guard sparks!)
            dfn.guard_gauge = max(0.0, dfn.guard_gauge - md["guard_dmg"])
            dfn.hp = max(1.0, dfn.hp - md["chip"] - md["damage"] * md.get("pierce", 0.0))   # Caelithe's spear pierces guard
            dfn.vx = math.sin(push_ang) * (md["push"] * 0.55)
            dfn.vz = math.cos(push_ang) * (md["push"] * 0.55)
            dfn.add_rage(5.0)
            att.add_rage(md["rage_gain"] * 0.4)
            self.hitstop_frames = max(3, md["hitstop"] // 2)
            camera.trigger_shake(0.08, 0.12)
            self.spawn_sparks(hit_pt, (165, 220, 255), count=12, speed=5.8, size=0.06)
            if self.audio:
                self.audio.play("guard", 0.78, pan=clamp(hit_pt[0] / 5.0, -0.58, 0.58))
            return

        # Check Akane's Oni Super Armor (absorbs non-super / non-guard-break hits mid-heavy swing!)
        dfn_armored = False
        if dfn.is_attacking() and not md.get("guard_break") and md.get("move_id") != "super_rites":
            dmd = dfn.moves[dfn.state]
            if dmd.get("armor") and 3 <= dfn.state_frames < dmd["startup"] + dmd["active"]:
                dfn_armored = True

        # CLEAN DIRECT HIT!!
        # Samurai Shodown Counter-Hit bonus (+20% damage if catching opponent mid-swing!)
        counter = dfn.is_attacking() and not dfn_armored
        rage_bonus = 1.12 if att.rage >= 99.0 else 1.0
        combo_scale = max(0.60, 1.0 - att.combo_hits * 0.10)
        dmg = md["damage"] * (1.20 if counter else 1.0) * rage_bonus * combo_scale
        if dfn_armored:
            dmg *= 0.60
        if dfn.hex_frames > 0:
            dmg *= 1.12
        if self.witch_frames > 0 and att.slot_id == self.witch_owner:
            dmg *= WITCH_DAMAGE                      # Witch Time reward

        # --- Souls-style criticals -------------------------------------------------------------
        crit_tag = None
        if getattr(dfn, "riposte_open", False) and dfn.state == "guard_crush" and dfn.state_frames <= 24:
            dmg *= 1.60                      # RIPOSTE: punishing a fighter staggered by an Iron Repel parry
            dfn.riposte_open = False
            crit_tag = "RIPOSTE!"
        elif not dfn_armored and dfn.state in ("idle", "jump", "guard_crush", "hitstun") or (dfn.is_attacking() and not dfn_armored):
            to_att = math.atan2(att.x - dfn.x, att.z - dfn.z)
            diff = abs((dfn.yaw - to_att + math.pi) % (2.0 * math.pi) - math.pi)
            if diff > 2.2 and not md.get("multi_hits"):   # attacker is behind the defender (> ~126 deg off facing)
                dmg *= 1.35
                crit_tag = "BACKSTAB!"
        if crit_tag:
            att.banner_text = crit_tag
            att.banner_timer = 0.85
            self.hitstop_frames = max(getattr(self, "hitstop_frames", 0), 9)
            camera.trigger_shake(0.20, 0.20)
            camera.trigger_cinematic_punch(fov_delta=-3.6, roll_deg=2.4 if att.slot_id == 0 else -2.4, duration=0.30)
            self.spawn_ring(hit_pt, (255, 70, 90), max_rad=2.3, life=0.32, horizontal=False)

        dfn.hp = max(0.0, dfn.hp - dmg)
        dfn.flash_white = 1.0
        prev_att_rage = att.rage
        prev_dfn_rage = dfn.rage
        att.add_rage(md["rage_gain"])
        # Samurai Shodown Rage: taking heavy slashes fuels the defender's Stigmata gauge!
        dfn.add_rage(dmg * 0.13)
        if self.audio:
            if prev_att_rage < Fighter.MAX_RAGE <= att.rage:
                self.audio.play("super_ready", 0.78, pan=clamp(att.x / 5.0, -0.50, 0.50))
            elif prev_dfn_rage < Fighter.MAX_RAGE <= dfn.rage:
                self.audio.play("super_ready", 0.78, pan=clamp(dfn.x / 5.0, -0.50, 0.50))

        # Vesper's Vampiric Lifesteal (Blood Rose / Danse Macabre heals attacker!)
        ls = md.get("lifesteal", 0.0)
        if ls > 0.0 and att.hp > 0.0 and dmg > 0.0:
            att.hp = min(Fighter.MAX_HP, att.hp + dmg * ls)
            att.banner_text = "BLOOD DRAIN!"
            att.banner_timer = 0.72
            self.spawn_sparks((att.x, att.y + 1.15, att.z), (242, 42, 86), count=10, speed=3.2, size=0.07)
            if self.audio:
                self.audio.play("lifesteal", 0.76, pan=clamp(att.x / 5.0, -0.55, 0.55))

        # Isolde's Glacial Chill debuff (slows victim movement & dashes!)
        chill_f = md.get("chill", 0)
        if chill_f > 0 and dfn.hp > 0.0:
            dfn.chill_frames = max(dfn.chill_frames, int(chill_f))
            dfn.banner_text = "FROSTBITTEN!"
            dfn.banner_timer = 0.78
            self.spawn_sparks((dfn.x, dfn.y + 1.05, dfn.z), (146, 226, 255), count=12, speed=3.6, size=0.065)
            if self.audio:
                self.audio.play("chill_proc", 0.76, pan=clamp(dfn.x / 5.0, -0.55, 0.55))

        bleed_f = md.get("bleed", 0)
        if bleed_f > 0 and dfn.hp > 0.0:
            dfn.bleed_frames = max(dfn.bleed_frames, int(bleed_f))
            dfn.banner_text = "HEMORRHAGE!"
            dfn.banner_timer = 0.70
            self.spawn_sparks((dfn.x, dfn.y + 1.0, dfn.z), (120, 130, 255), count=9, speed=3.0, size=0.06)
        hex_f = md.get("hex", 0)
        if hex_f > 0 and dfn.hp > 0.0:
            dfn.hex_frames = max(dfn.hex_frames, int(hex_f))
            dfn.banner_text = "HEXED!"
            dfn.banner_timer = 0.70
            self.spawn_sparks((dfn.x, dfn.y + 1.4, dfn.z), (170, 240, 80), count=10, speed=2.8, size=0.07)
        att.combo_hits += 1
        att.combo_damage += int(dmg)
        att.combo_timer = 1.65

        if dfn_armored and dfn.hp > 0.0:
            dfn.armor_flash = 1.0
            dfn.banner_text = "ONI ARMOR!"
            dfn.banner_timer = 0.72
            self.spawn_sparks(hit_pt, (255, 168, 52), count=16, speed=6.4, size=0.085)
            if self.audio:
                self.audio.play("armor_absorb", 0.88, pan=clamp(hit_pt[0] / 5.0, -0.55, 0.55))
        else:
            if counter:
                att.banner_text = "FATAL COUNTER!"
                att.banner_timer = 0.80

            # Knockback / Launch physics
            dfn.vx = math.sin(push_ang) * md["push"]
            dfn.vz = math.cos(push_ang) * md["push"]
            if md.get("throw") and dfn.hp > 0.0:
                # THROW: the victim is hauled over the thrower's shoulder, lands behind her and bounces once
                bx, bz = math.sin(push_ang), math.cos(push_ang)
                dfn.x = att.x - bx * 0.85
                dfn.z = att.z - bz * 0.85
                dfn.vx = -bx * md["push"]
                dfn.vz = -bz * md["push"]
                dfn.floor_hit = True
                dfn.vy = md.get("bounce", 3.0)
                dfn.state = "launched"
                att.banner_text = "THROWN!"
                att.banner_timer = 0.85
                camera.trigger_cinematic_punch(fov_delta=-3.6, roll_deg=3.0 if att.slot_id == 0 else -3.0, duration=0.40)
                self.spawn_ring((dfn.x, 0.05, dfn.z), att.palette["aura"], max_rad=2.2, life=0.30)
            elif md.get("ground") and dfn.hp > 0.0:
                # GROUND BOUNCE: the body is driven into the floor and rebounds low, then lands into a fresh knockdown
                dfn.floor_hit = True
                dfn.vy = md.get("bounce", 2.7)
                dfn.state = "launched"
                att.banner_text = "GROUND BOUNCE"
                att.banner_timer = 0.75
                self.spawn_ring((dfn.x, 0.05, dfn.z), att.palette["aura"], max_rad=2.0, life=0.28)
            elif md["lift"] > 0.1 or dfn.y > 0.1:
                dfn.vy = max(md["lift"], 4.2)
                dfn.state = "launched"
            else:
                dfn.state = "hitstun"
                dfn.state_frames = 0
                dfn.state_total = md["hitstun"]

        self.hitstop_frames = md["hitstop"] + (3 if counter else 0)
        shake = 0.28 if dmg >= 150 else 0.14
        camera.trigger_shake(shake, 0.22 if dmg >= 150 else 0.14)
        if dmg >= 135 or counter:
            camera.trigger_cinematic_punch(
                fov_delta=-4.5 if dmg >= 150 else -2.8,
                roll_deg=(2.6 if att.slot_id == 0 else -2.6) * (1.25 if counter else 0.85),
                duration=0.32 if dmg >= 150 else 0.22,
            )

        # BlazBlue / Samurai Shodown dramatic crimson spark fountain + ring
        spark_col = (255, 45, 72) if dmg >= 130 else att.palette["trail_inner"]
        self.spawn_sparks(hit_pt, spark_col, count=22 if dmg >= 130 else 14, speed=7.5, size=0.08)
        if dmg >= 130:
            self.spawn_ring(hit_pt, att.palette["aura"], max_rad=2.2, life=0.30, horizontal=False)
        if self.audio:
            hpan = clamp(hit_pt[0] / 5.0, -0.58, 0.58)
            self.audio.play(md["sfx_hit"], 0.90 if dmg >= 130 else 0.75, pan=hpan)
            if not dfn_armored and md["sfx_hit"] in ("hit_light", "hit_heavy") and att.character_id != "akane":
                self.audio.play("hit_slash", 0.52 if dmg >= 120 else 0.38, pan=hpan)
            if not dfn_armored and md["lift"] > 0.1:
                self.audio.play("air_launch", 0.68, pan=hpan)
            if att.combo_hits >= 3 and (dmg >= 115 or md["lift"] > 0.1):
                self.audio.play("combo_finish", 0.66, pan=hpan)
            if counter:
                self.audio.play("hit_counter", 0.84, pan=hpan)

    def _step_projectiles(self, dt, camera):
        alive = []
        for p in self.projectiles:
            p.x += p.vx * dt
            p.z += p.vz * dt
            p.life -= dt
            if p.life <= 0.0 or p.hit:
                continue
            target = self.p2 if p.owner_id == 0 else self.p1
            owner = self.p1 if p.owner_id == 0 else self.p2
            dist = math.hypot(target.x - p.x, target.z - p.z)
            if dist < p.radius and target.y < 1.65 and target.invuln_frames <= 0:
                p.hit = True
                if self.audio:
                    self.audio.play("proj_impact", 0.74, pan=clamp(p.x / 5.0, -0.58, 0.58))
                md = p.move_data if p.move_data is not None else owner.moves["special_wave"]
                self._deliver_hit(owner, target, md, (p.x, p.y, p.z), p.yaw, camera)
                continue
            alive.append(p)
        self.projectiles = alive

    def _resolve_body_pushbox(self):
        dx = self.p2.x - self.p1.x
        dz = self.p2.z - self.p1.z
        dist = math.hypot(dx, dz)
        min_d = 0.92
        if dist < min_d:
            if dist < 1e-4:
                dx, dz, dist = 1.0, 0.0, 1.0
            nx, nz = dx / dist, dz / dist
            overlap = (min_d - dist) * 0.5
            self.p1.x -= nx * overlap
            self.p1.z -= nz * overlap
            self.p2.x += nx * overlap
            self.p2.z += nz * overlap

    def _check_ring_out_and_ko(self, camera):
        # Check Ring Out (Soulcalibur circular edge!)
        for f, other in ((self.p1, self.p2), (self.p2, self.p1)):
            rad = math.hypot(f.x, f.z)
            if rad > ARENA_RADIUS + 0.15 and not f.ring_out:
                if f.is_incapacitated() or f.state == "dash":
                    f.ring_out = True
                    f.hp = 0.0
                    f.vy = max(f.vy, 2.5)
                    f.state = "launched"
                    self._trigger_ko(other.slot_id, "RING OUT!", camera)
                    return
                else:
                    # Clamp walking safely at glowing rim unless knocked over!
                    scale = (ARENA_RADIUS - 0.05) / rad
                    f.x *= scale
                    f.z *= scale

        # Check HP K.O.
        if self.p1.hp <= 0.0 or self.p2.hp <= 0.0:
            if self.p1.hp <= 0.0 and self.p2.hp <= 0.0:
                self._trigger_ko(-1, "DOUBLE K.O.!", camera)
            elif self.p2.hp <= 0.0:
                perf = "PERFECT!" if self.p1.hp >= Fighter.MAX_HP else "K.O.!"
                self._trigger_ko(0, perf, camera)
            else:
                perf = "PERFECT!" if self.p2.hp >= Fighter.MAX_HP else "K.O.!"
                self._trigger_ko(1, perf, camera)

    def _trigger_ko(self, winner_slot, label, camera):
        self.phase = "KO_SLOWMO"
        self.phase_timer = 1.35
        self.winner_slot = winner_slot
        self.win_reason = label
        self.announcer_text = label
        self.announcer_sub = "FATAL FINISH" if label != "RING OUT!" else "OUT OF THE SEAL"
        self.announcer_timer = 1.6
        camera.trigger_shake(0.38, 0.42)
        camera.trigger_cinematic_punch(fov_delta=-6.5, roll_deg=-4.2 if winner_slot == 0 else 4.2, duration=0.85)
        if self.audio:
            if label == "RING OUT!":
                self.audio.play("ring_out", 0.92)
            else:
                self.audio.play("ko", 0.95)

    def _trigger_timeout(self):
        if self.p1.hp > self.p2.hp:
            self.winner_slot = 0
        elif self.p2.hp > self.p1.hp:
            self.winner_slot = 1
        else:
            self.winner_slot = -1
        self.win_reason = "TIME OVER"
        self.announcer_text = "TIME OVER"
        self.announcer_sub = "DECISION"
        self.announcer_timer = 1.6
        self._finalize_round()

    def _finalize_round(self):
        if self.winner_slot == 0:
            self.p1.rounds_won += 1
            self.p1.state = "victory"
            if self.p2.hp <= 0:
                self.p2.state = "ko"
        elif self.winner_slot == 1:
            self.p2.rounds_won += 1
            self.p2.state = "victory"
            if self.p1.hp <= 0:
                self.p1.state = "ko"

        if self.p1.rounds_won >= ROUNDS_TO_WIN or self.p2.rounds_won >= ROUNDS_TO_WIN:
            self.phase = "MATCH_END"
            self.phase_timer = 0.0
            win_tag = "PLAYER 1" if self.winner_slot == 0 else "PLAYER 2"
            wf = self.fighters[self.winner_slot] if self.winner_slot >= 0 else self.p1
            self.announcer_text = f"{win_tag} WINS!"
            self.announcer_sub = f"{wf.name}  —  {wf.title}"
            self.announcer_timer = 99.0
            if self.audio:
                self.audio.play("victory", 0.82)
                self.audio.set_track("victory", fade_ms=420)
        else:
            self.phase = "ROUND_END"
            self.phase_timer = 2.0
            win_tag = "DRAW" if self.winner_slot < 0 else (f"P{self.winner_slot + 1} TAKES THE ROUND")
            self.announcer_text = self.win_reason or "ROUND CLEAR"
            self.announcer_sub = win_tag
            self.announcer_timer = 1.9

    def _update_vfx(self, dt):
        kept_s = []
        for s in self.sparks:
            s.x += s.vx * dt
            s.y += s.vy * dt
            s.z += s.vz * dt
            s.vy -= 12.0 * dt
            s.life -= dt
            if s.life > 0.0:
                kept_s.append(s)
        self.sparks = kept_s

        kept_r = []
        for r in self.rings:
            r.life -= dt
            if r.life > 0.0:
                kept_r.append(r)
        self.rings = kept_r

        kept_p = []
        for ep in self.elemental_props:
            ep.life -= dt
            ep.phase += dt * 4.2
            if ep.life > 0.0:
                kept_p.append(ep)
        self.elemental_props = kept_p

    def _update_camera(self, dt, camera):
        if self.phase == "TITLE":
            # Poised Heavy Rain / Uncharted 2 gothic framing: Mireille on right half, full Carillon visible, scarred moon behind!
            sway = math.sin(self.time_now * 0.30) * 0.10
            tx, ty, tz = -0.62, 0.94, 0.0
            ex = -0.62 + math.sin(sway) * 3.92
            ey = 1.22 + math.sin(self.time_now * 0.52) * 0.045
            ez = math.cos(sway) * 3.92
            camera.fov = 38.0
            camera.letterbox_target = 0.0
        elif self.super_flash_timer > 0.0 and self.super_actor_slot >= 0:
            actor = self.fighters[self.super_actor_slot]
            ang = actor.yaw + 0.92 + math.sin(self.time_now * 3.2) * 0.12
            tx, ty, tz = actor.x, actor.y + 1.06, actor.z
            ex = actor.x + math.sin(ang) * 3.45
            ey = actor.y + 1.38
            ez = actor.z + math.cos(ang) * 3.45
            camera.fov = 37.0
            camera.letterbox_target = 0.092
        elif self.phase in ("MATCH_END", "ROUND_END") and self.winner_slot >= 0:
            w = self.fighters[self.winner_slot]
            ang = w.yaw + math.sin(self.time_now * 0.62) * 0.52
            tx, ty, tz = w.x, w.y + 1.08, w.z
            ex = w.x + math.sin(ang) * 2.75
            ey = w.y + 1.32
            ez = w.z + math.cos(ang) * 2.75
            camera.fov = 38.0
            camera.letterbox_target = 0.068
        else:
            # Classic Soulcalibur perpendicular dynamic duel framing with Uncharted 2 dramatic KO close-in!
            mx = (self.p1.x + self.p2.x) * 0.5
            my = max(0.95, (self.p1.y + self.p2.y) * 0.5 + 0.98)
            mz = (self.p1.z + self.p2.z) * 0.5
            dx = self.p2.x - self.p1.x
            dz = self.p2.z - self.p1.z
            dist = math.hypot(dx, dz)
            if dist < 0.05:
                dx, dz, dist = 1.0, 0.0, 1.0
            nx, nz = -dz / dist, dx / dist
            if nz < -0.45:
                nx, nz = -nx, -nz
            cam_dist = clamp(3.55 + dist * 0.72, 3.8, 7.6)
            if self.phase == "KO_SLOWMO":
                cam_dist *= 0.72
                ey = my + 0.52 + (dist * 0.04)  # Dramatic heroic low-angle KO sweep!
                camera.fov = 40.0
                camera.letterbox_target = 0.088
            elif self.phase == "ROUND_INTRO":
                ey = my + 0.72 + (dist * 0.06)
                camera.fov = 42.0
                camera.letterbox_target = 0.058
            else:
                ey = my + 0.76 + (dist * 0.06)
                camera.fov = 44.0
                camera.letterbox_target = 0.0
            ex = mx + nx * cam_dist
            ez = mz + nz * cam_dist
            tx, ty, tz = mx, my, mz

        k_spd = 13.0 if self.super_flash_timer > 0.0 else 7.2
        rate = -math.expm1(-max(0.0, dt) * k_spd)
        camera.eye[0] = lerp(camera.eye[0], ex, rate)
        camera.eye[1] = lerp(camera.eye[1], ey, rate)
        camera.eye[2] = lerp(camera.eye[2], ez, rate)
        camera.target[0] = lerp(camera.target[0], tx, rate)
        camera.target[1] = lerp(camera.target[1], ty, rate)
        camera.target[2] = lerp(camera.target[2], tz, rate)
