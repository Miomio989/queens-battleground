"""Tactical Japanese Fighting-Game AI for Player vs CPU and CPU vs CPU spectacle duels."""
import math
import random

from engine.combat import FighterInput, MOVES
from engine.config import ARENA_RADIUS


class FighterAI:
    """Spacing, sidestepping, whiff-punishing, guard-impacting tactical fighter AI."""

    def __init__(self, style="balanced", seed=42):
        self.rng = random.Random(seed)
        self.style = style  # "rushdown", "counter", "balanced"
        self.decision_timer = 0.0
        self.strafe_dir = 1.0
        self.move_fwd = 0.0
        self.guard_hold = 0.0
        self.combo_step = 0

    def think(self, dt, me, opp, projectiles):
        inp = FighterInput()
        if me.is_incapacitated() or me.hp <= 0:
            return inp

        dx = opp.x - me.x
        dz = opp.z - me.z
        dist = math.hypot(dx, dz)

        # Danger awareness: incoming projectile wave!
        for p in projectiles:
            if p.owner_id != me.slot_id:
                pdist = math.hypot(p.x - me.x, p.z - me.z)
                if pdist < 3.4:
                    # Sidestep or guard incoming Choir Crescent!
                    if self.rng.random() < 0.65:
                        inp.side = self.strafe_dir
                        inp.dash = pdist < 2.2
                    else:
                        inp.guard = True
                    return inp

        # Ring edge survival instinct: sidestep/step back toward center if near rim!
        my_r = math.hypot(me.x, me.z)
        if my_r > ARENA_RADIUS * 0.80 and dist > 1.8:
            inp.fwd = 1.0
            inp.side = self.strafe_dir

        # React to opponent's active attack (Sidestep verticals OR Guard / Guard Impact!)
        if opp.is_attacking() and dist < 3.45:
            omd = MOVES[opp.state]
            frames_to_hit = omd["startup"] - opp.state_frames
            if 0 <= frames_to_hit <= 14:
                # Sidestep vertical cleaves like a Soulcalibur pro!
                if omd["is_vertical"] and frames_to_hit >= 5 and self.rng.random() < (0.46 if self.style == "counter" else 0.32):
                    inp.side = self.strafe_dir
                    if frames_to_hit <= 8 and dist < 2.65:
                        inp.light = True  # Circling Reap Soulcalibur sidestep counter!
                    else:
                        inp.dash = True
                    return inp
                # Guard or timed Guard Impact parry!
                if not omd["guard_break"] and self.rng.random() < (0.62 if self.style == "counter" else 0.44):
                    inp.guard = True
                    self.guard_hold = 0.26
                    return inp

        if self.guard_hold > 0.0:
            self.guard_hold -= dt
            inp.guard = True
            return inp

        # Continue stylish 3-hit light combo if currently swinging!
        if me.state in ("light_1", "light_2") and dist < 2.75:
            if self.rng.random() < 0.78:
                inp.light = True
            return inp

        # Periodic tactical decision tick (gives crisp, human-like rhythm!)
        self.decision_timer -= dt
        if self.decision_timer <= 0.0:
            self.decision_timer = self.rng.uniform(0.14, 0.34)
            if self.rng.random() < 0.35:
                self.strafe_dir = -self.strafe_dir

            # 1. Last Rites Super Finisher when Stigmata is full!
            if me.rage >= 100.0 and dist < 3.3 and self.rng.random() < 0.45:
                inp.super_art = True
                return inp

            # 2. Punish guard-crushed or whiffed opponent aggressively!
            opp_vulnerable = (opp.state == "guard_crush") or (
                opp.is_attacking() and opp.state_frames > MOVES[opp.state]["startup"] + MOVES[opp.state]["active"]
            )
            if opp_vulnerable and dist < 3.2:
                if dist > 2.3:
                    inp.fwd = 1.0
                    inp.heavy = True  # Stigmata Pierce whiff punish!
                else:
                    inp.heavy = True  # Toll of Iron punish!
                return inp

            # 3. Break turtling opponent's guard with Crescent Heel!
            if opp.state == "guard" and dist < 2.15 and self.rng.random() < 0.58:
                inp.kick = True
                return inp

            # 4. Close-to-mid combat offense
            aggr = 0.68 if self.style == "rushdown" else (0.48 if self.style == "counter" else 0.58)
            if dist < 2.35:
                roll = self.rng.random()
                if roll < aggr * 0.48:
                    inp.light = True
                elif roll < aggr * 0.72:
                    inp.heavy = True
                elif roll < aggr * 0.88:
                    inp.kick = True
                elif roll < aggr and me.rage >= 20.0:
                    inp.fwd = 1.0
                    inp.special = True  # Ascension Fang launcher!
                else:
                    self.move_fwd = -0.6
                    inp.side = self.strafe_dir
            elif dist < 3.35:
                roll = self.rng.random()
                if roll < aggr * 0.42:
                    inp.fwd = 1.0
                    inp.heavy = True  # Stigmata Pierce gap closer!
                elif roll < aggr * 0.65 and me.rage >= 25.0 and me.wave_cooldown <= 0:
                    inp.special = True  # Blood Moon Crescent Wave!
                elif roll < 0.85:
                    self.move_fwd = 1.0
                    inp.side = self.strafe_dir * 0.6
                else:
                    inp.fwd = 1.0
                    inp.dash = True
            else:
                # Far range: fire Choir Crescent or dash in!
                if me.rage >= 25.0 and me.wave_cooldown <= 0 and self.rng.random() < 0.36:
                    inp.special = True
                    return inp
                self.move_fwd = 1.0
                if self.rng.random() < 0.38:
                    inp.fwd = 1.0
                    inp.dash = True

        # Maintain smooth footsies weaving between decision ticks
        inp.fwd = self.move_fwd if dist > 1.85 else (-0.4 if dist < 1.25 else 0.0)
        inp.side = self.strafe_dir * (0.75 if dist < 3.4 else 0.35)
        return inp
