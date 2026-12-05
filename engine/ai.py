"""Archetype-Aware Tactical Fighting AI for Queen's Battleground.

Adapts dynamically to each fighter's actual moveset reach, tempo, and archetype:
  - Rushdown (Lisette)    : relentless close-range pressure, rapid 3-hit shear chains, sidestep dives
  - Zoner (Isolde / Nyx)  : controls midrange space with long-reach thrusts/reaps & elemental waves
  - Power (Akane)         : fishes for super-armored heavy war-maul cleaves & seismic launchers
  - Blade dancer (Zaelith): rushdown chains + bleed; Staff mage (Marazel): hex setups; Spear paladin (Caelithe): long pokes + guard pierce
  - Duelist (Vesper)      : crisp sidestepping, counter-hit fleche thrusts, lifesteal blood roses
  - All-rounder (Mireille / Seraphine) : balanced footsies, launchers, parries, and combos
"""
import math
import random

from engine.combat import FighterInput


def combat_witch_ready(me):
    """The engine's per-slot Witch Time lockout is not visible from the AI; a fighter that just dodged carries a banner."""
    return not (me.banner_timer > 0.0 and me.banner_text == "WITCH TIME!")


class FighterAI:
    """Style-adaptive fighting AI capable of both Player vs CPU and thrilling CPU vs CPU bouts."""

    def __init__(self, style="balanced", seed=42):
        self.base_style = style
        self.rng = random.Random(seed)
        self.decision_timer = 0.0
        self.orbit_dir = 1.0
        self.intent = "approach"

    def _effective_style(self, me):
        spec = getattr(me, "spec", None)
        if spec:
            st = spec.get("style", "").lower()
            if st == "rushdown" or st.startswith("blade dancer"):
                return "rushdown"
            if st == "zoner" or st.startswith("spear") or st.startswith("staff"):
                return "zoner"
            if st == "power":
                return "power"
            if st == "duelist":
                return "counter"
        return self.base_style

    def think(self, dt, me, opp, projectiles=()):
        """Primary runtime AI entry point with projectile awareness & archetype tactics."""
        if projectiles:
            for p in projectiles:
                if p.owner_id != me.slot_id:
                    pdist = math.hypot(p.x - me.x, p.z - me.z)
                    if pdist < 3.4:
                        inp = FighterInput()
                        if self.rng.random() < 0.65:
                            inp.side = self.orbit_dir
                            inp.dash = pdist < 2.2
                        else:
                            inp.guard = True
                        return inp
        return self.decide(me, opp, dt)

    def decide(self, me, opp, dt):
        inp = FighterInput()
        # Ukemi: a downed CPU fighter rolls out of the knockdown (skill-dependent chance, side roll away from the opponent's line)
        if me.state == "knockdown" and me.hp > 0 and getattr(me, "tech_cooldown", 0) <= 0 and 7 <= me.state_frames <= 12 \
                and self.rng.random() < 0.30:
            inp.dash = True
            inp.side = self.orbit_dir
            return inp
        if me.is_incapacitated() or opp.hp <= 0:
            return inp

        dx = opp.x - me.x
        dz = opp.z - me.z
        dist = math.hypot(dx, dz)
        my_rad = math.hypot(me.x, me.z)
        style = self._effective_style(me)

        # Read real per-fighter moveset reaches
        moves = getattr(me, "moves", {})
        light_rng = moves.get("light_1", {}).get("range", 2.45)
        heavy_rng = moves.get("heavy_cleave", {}).get("range", 2.85)
        thrust_rng = moves.get("heavy_thrust", {}).get("range", 3.25)
        wave_cost = moves.get("special_wave", {}).get("rage_cost", 22.0)
        launch_cost = moves.get("special_launcher", {}).get("rage_cost", 15.0)
        super_cost = moves.get("super_rites", {}).get("rage_cost", 100.0)

        # 0. Air-combo extension: juggle a launched opponent, string heavies, spend EX meter
        if not me.is_attacking() and me.can_act() and opp.state == "launched" and opp.y > 0.45 and dist < moves.get("juggle_cut", {}).get("range", 3.0) \
                and self.rng.random() < 0.55:
            inp.light = True
            return inp
        if me.is_attacking() and me.state in ("heavy_cleave", "heavy_thrust") and dist < heavy_rng + 0.6 \
                and me.state_frames >= moves[me.state]["startup"] + 1 and self.rng.random() < 0.35:
            inp.heavy = True
            return inp
        ex_cost = moves.get("ex_special", {}).get("rage_cost", 35.0)
        if me.can_act() and me.rage >= ex_cost and me.rage < super_cost and dist < moves.get("ex_special", {}).get("range", 3.0) \
                and opp.state not in ("knockdown", "ko") and self.rng.random() < 0.018:
            inp.guard = True
            inp.special = True
            return inp

        # 1. Stylish combo follow-ups while already mid-swing!
        if me.is_attacking():
            if me.state in ("light_1", "light_2") and dist < light_rng + 0.45:
                chain_prob = 0.90 if style == "rushdown" else 0.78
                if self.rng.random() < chain_prob:
                    inp.light = True
            return inp

        # 1b. Dash cancel into a rushing slash
        if me.state == "dash" and dist < 3.4 and me.state_frames >= 3 and self.rng.random() < 0.30:
            inp.light = True
            return inp

        # 2. Defensive reaction when opponent swings close (Guard / Just-Guard Parry / Sidestep / Akane Armor!)
        if opp.is_attacking() and dist < max(3.3, heavy_rng + 0.45):
            r = self.rng.random()
            if style == "power" and r < 0.28 and dist < heavy_rng:
                # Akane powers right through with Oni Super Armor heavy cleave!
                inp.heavy = True
                return inp
            # Witch Time bait: dash through the swing just before it turns active (perfect dodge)
            omd = opp.moves.get(opp.state)
            if omd and me.can_act() and me.dash_cooldown <= 0 and combat_witch_ready(me) \
                    and omd["startup"] - 4 <= opp.state_frames <= omd["startup"] \
                    and dist < omd["range"] + 0.7 and self.rng.random() < (0.34 if style in ("counter", "rushdown") else 0.20):
                inp.dash = True
                inp.fwd = 0.0
                inp.side = self.orbit_dir
                return inp
            guard_prob = 0.62 if style == "counter" else (0.48 if style == "zoner" else 0.40)
            if r < guard_prob:
                inp.guard = True
                # parry-riposte: hold guard and punish with the character's counter move
                if me.rage >= moves.get("guard_counter", {}).get("rage_cost", 8.0) and self.rng.random() < (0.30 if style == "counter" else 0.14):
                    inp.light = True
                return inp
            elif r < guard_prob + 0.26:
                inp.side = self.orbit_dir
                if dist < light_rng + 0.15 and self.rng.random() < 0.50:
                    inp.light = True
                return inp

        # 3. Periodic tactical rhythm switch
        self.decision_timer -= dt
        if self.decision_timer <= 0.0:
            self.decision_timer = self.rng.uniform(0.18 if style == "rushdown" else 0.24, 0.56)
            if self.rng.random() < 0.48:
                self.orbit_dir = -self.orbit_dir
            roll = self.rng.random()
            if dist > 4.1:
                self.intent = "zone" if (style == "zoner" and roll < 0.65) else ("dash_in" if roll < 0.55 else "approach")
            elif dist > light_rng + 0.2:
                self.intent = "orbit" if roll < 0.40 else ("zone" if (style == "zoner" and roll < 0.72) else "approach")
            else:
                self.intent = "pressure" if roll < 0.75 else "orbit"

        # 4. Ring-Out awareness: pivot inward when near edge!
        if my_rad > 4.95:
            inp.side = self.orbit_dir
            inp.fwd = 0.7

        # 5. Signature Super Art when Stigmata gauge is full!
        if me.rage >= super_cost and dist < max(3.5, heavy_rng + 0.5) and self.rng.random() < 0.085:
            inp.super_art = True
            return inp

        # 5a. Wake-up punish: a fighter lying on the floor within reach eats the ground-bounce strike (L)
        dsm = moves.get("down_strike")
        if dsm and opp.state == "knockdown" and not opp.floor_hit and dist < dsm["range"] - 0.1 and self.rng.random() < 0.55:
            inp.light = True
            return inp

        # 5b. Style arts: guard-crush a turtling opponent, or evade-and-strike with the back+L signature art
        sa, sb = moves.get("style_art"), moves.get("style_break")
        if sa and sb and opp.state not in ("knockdown", "ko"):
            ra = self.rng.random()
            if opp.state == "guard" and dist < sb["range"] and ra < 0.16:
                inp.guard = True
                inp.heavy = True
                return inp
            if dist < sa["range"] + 0.3 and ra < 0.065:
                inp.fwd = -1.0
                inp.kick = True
                return inp

        # 5c. Side-arc kick: evasive orbit kick through a standing, guarding or recovering opponent at mid range
        akm = moves.get("arc_kick")
        if akm and opp.state not in ("knockdown", "ko") and 1.0 < dist < akm["range"] and self.rng.random() < (0.07 if opp.state == "guard" else 0.045):
            inp.side = self.orbit_dir
            inp.kick = True
            return inp

        # 5d. Grapple: close-range unblockable grab, mostly against a turtling guard
        gm = moves.get("grapple")
        if gm and dist < gm["range"] - 0.15 and opp.state in ("guard", "idle") and opp.y < 0.2 \
                and self.rng.random() < (0.16 if opp.state == "guard" else 0.03):
            inp.heavy = True
            inp.kick = True
            return inp

        # 6. Range-appropriate offensive toolkit
        if dist < 1.95:
            if opp.state == "guard" and self.rng.random() < 0.24:
                inp.kick = True
                return inp
            r2 = self.rng.random()
            if 0.09 <= r2 < 0.21:
                inp.fwd = 1.0; inp.kick = True    # rising heel launcher
                return inp
            if r2 < 0.09:
                inp.fwd = -0.7; inp.light = True   # retreat cut keeps spacing
                return inp
            if r2 < 0.15 and opp.y < 0.3:
                inp.fwd = -0.7; inp.heavy = True   # low sweep
                return inp
            r = self.rng.random()
            if style == "rushdown":
                if r < 0.26:
                    inp.light = True
                elif r < 0.34 and me.rage >= launch_cost:
                    inp.fwd = 1.0; inp.special = True
                elif r < 0.42:
                    inp.side = self.orbit_dir; inp.light = True
                else:
                    inp.side = self.orbit_dir * 0.7
            elif style == "power":
                if r < 0.18:
                    inp.heavy = True
                elif r < 0.28:
                    inp.light = True
                elif r < 0.36 and me.rage >= launch_cost:
                    inp.fwd = 1.0; inp.special = True
                else:
                    inp.guard = (r > 0.85)
            else:
                if r < 0.18:
                    inp.light = True
                elif r < 0.26:
                    inp.heavy = True
                elif r < 0.33 and me.rage >= launch_cost:
                    inp.fwd = 1.0; inp.special = True
                elif r < 0.39:
                    inp.kick = True
                else:
                    inp.side = self.orbit_dir * 0.75
            return inp

        if dist < max(3.35, thrust_rng):
            r = self.rng.random()
            if style == "zoner":
                if r < 0.16 and me.rage >= wave_cost and me.wave_cooldown <= 0:
                    inp.special = True
                elif r < 0.30 and dist <= heavy_rng:
                    inp.heavy = True
                elif r < 0.40 and dist <= thrust_rng:
                    inp.fwd = 1.0; inp.heavy = True
                else:
                    inp.fwd = -0.35 if dist < 2.2 else 0.45
                    inp.side = self.orbit_dir * 0.85
            else:
                if r < 0.14:
                    inp.fwd = 1.0; inp.heavy = True
                elif r < 0.22 and dist <= light_rng + 0.15:
                    inp.light = True
                elif r < 0.29 and me.rage >= wave_cost and me.wave_cooldown <= 0:
                    inp.special = True
                elif r < 0.34 and me.dash_cooldown <= 0:
                    inp.fwd = 1.0; inp.dash = True
                else:
                    inp.fwd = 0.82 if self.intent == "approach" else 0.35
                    inp.side = self.orbit_dir * 0.80
            return inp

        # Long range: fire elemental projectile or dash to close distance!
        if self.intent == "zone" and me.rage >= wave_cost and me.wave_cooldown <= 0 and self.rng.random() < 0.14:
            inp.special = True
        elif self.intent == "dash_in" and me.dash_cooldown <= 0 and self.rng.random() < 0.12:
            inp.fwd = 1.0; inp.dash = True
        else:
            inp.fwd = 1.0
            inp.side = self.orbit_dir * 0.40
        return inp
