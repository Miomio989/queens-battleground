"""Weapon-Specific Martial Choreography & Wing Articulation over the 120Hz Cloth/Hair Solver.

Each of the 6 new fighters has distinct stances, anticipation wind-ups, impact follow-throughs,
two-handed pole/maul grips, aristocratic fencing lunges, 360-degree whirling cuts, necromancer
invocations, and dynamic Wing_L / Wing_R flight beats for Seraphine — sampled accurately
against each character's actual 60 Hz frame data.
"""
import math
from engine.animations import Animator, smootherstep
from engine.combat_style import StyleLibrary, MASS

# (hips_yaw, torso_pitch, r_arm_xyz, l_arm_roll, stance_width, r_hand_xyz)
STANCES = {
    "lisette":   (-18.0,  7.5, (14.0, -38.0, 58.0), -50.0,  9.0, (12.0, -10.0, -14.0)),
    "isolde":    (-40.0,  1.0, ( 8.0, -16.0, 48.0), -34.0,  5.0, (18.0, -24.0, -10.0)),
    "akane":     (-14.0, 11.0, (-10.0, 26.0, 62.0), -58.0, 16.0, (24.0,  16.0,  -8.0)),
    "seraphine": (-22.0,  0.5, ( 4.0, -24.0, 50.0), -44.0,  9.0, (14.0, -18.0, -12.0)),
    "nyx":       (-34.0,  6.5, (-14.0, 34.0, 60.0), -66.0,  8.0, (20.0,  22.0, -14.0)),
    "vesper":    (-54.0, -2.5, ( 5.0, -44.0, 38.0), -72.0,  5.5, (14.0, -26.0,  -8.0)),
    "zaelith":   (-30.0,  9.0, (12.0, -52.0, 44.0), -58.0, 11.0, (16.0, -18.0, -10.0)),
    "marazel":   (-26.0,  4.0, (-8.0,  28.0, 56.0), -62.0,  9.0, (20.0,  18.0, -12.0)),
    "caelithe":  (-34.0,  1.5, ( 6.0, -20.0, 50.0), -40.0,  7.0, (18.0, -20.0, -10.0)),
}

# Signature strike arcs: (windup_arm, contact_arm, hips_yaw_wind, hips_yaw_contact)
STRIKES = {
    "lisette":   (( 12.0, -88.0, 24.0), ( 22.0,  64.0, 78.0), -72.0,  78.0),
    "isolde":    ((-22.0, -44.0, 36.0), (  6.0,  12.0, 96.0), -28.0,  26.0),
    "akane":     ((-142.0, 14.0, 18.0), ( 68.0,  10.0, 66.0), -38.0,  46.0),
    "seraphine": (( 68.0, -22.0, 24.0), (-92.0,  34.0, 86.0), -44.0,  62.0),
    "nyx":       ((-28.0,-114.0, 44.0), ( 16.0, 108.0, 78.0),-102.0, 148.0),
    "vesper":    (( 14.0, -68.0, 34.0), (  2.0,  10.0, 95.0), -62.0,  12.0),
    "zaelith":   (( 16.0, -84.0, 30.0), ( 18.0,  58.0, 80.0), -64.0,  62.0),
    "marazel":   ((-96.0,  22.0, 22.0), ( 40.0,  20.0, 70.0), -34.0,  38.0),
    "caelithe":  (( -6.0, -30.0, 40.0), (  4.0,   8.0, 96.0), -40.0,  16.0),
}


LEGACY_MOVES = ("light_1", "light_2", "light_3", "sidestep_slash", "heavy_cleave", "heavy_thrust", "kick_break",
                "special_wave", "special_launcher", "super_rites")


# Underdamped spring (frequency Hz, damping ratio) per bone: gives follow-through, overshoot and settle so strikes
# carry weight instead of snapping between keys.  Distal / light bones are stiff and quick, the head lags the torso.
SECONDARY = {
    "Spine": (13.0, 0.80), "Spine1": (12.0, 0.72), "Spine2": (11.0, 0.66), "Neck": (9.0, 0.60), "Head": (7.5, 0.55),
    "L_Clavicle": (12.0, 0.70), "R_Clavicle": (12.0, 0.70),
    "L_UpperArm": (15.0, 0.68), "R_UpperArm": (15.0, 0.68), "L_LowerArm": (17.0, 0.62), "R_LowerArm": (17.0, 0.62),
    "L_Hand": (19.0, 0.50), "R_Hand": (19.0, 0.50),
}
_SPRING_STEP = 1.0 / 240.0


class SecondaryDynamics:
    """Per-bone angular spring integrated at a fixed 240 Hz sub-step (frame-rate independent, bounded)."""

    def __init__(self, mass=1.0):
        self.x = {}
        self.v = {}
        # Body-mass tuning: heavier fighters have a lower natural frequency (they lag and carry momentum through
        # a strike) and more damping; light fighters respond faster with a little more overshoot.  Bounded so
        # that every fighter stays inside the stable, readable range tested in tests/test_motion_physics.py.
        self.hz_scale = max(0.80, min(1.14, 1.0 + 0.45 * (1.0 - mass)))
        self.zeta_add = max(-0.04, min(0.06, 0.10 * (mass - 1.0)))

    def step(self, dt, pose):
        dt = max(0.0, min(0.1, dt))
        out = dict(pose)
        for bone, (hz0, zeta0) in SECONDARY.items():
            hz, zeta = hz0 * self.hz_scale, zeta0 + self.zeta_add
            tgt = pose.get(bone)
            if tgt is None:
                continue
            x = self.x.get(bone)
            if x is None:
                self.x[bone] = list(tgt)
                self.v[bone] = [0.0, 0.0, 0.0]
                continue
            v = self.v[bone]
            w = 2.0 * math.pi * hz
            n = max(1, int(math.ceil(dt / _SPRING_STEP)))
            h = dt / n if dt > 0 else 0.0
            for i in range(3):
                d0 = (tgt[i] - x[i] + 180.0) % 360.0 - 180.0
                if abs(d0) > 100.0:  # teleport (state change / spin wrap): snap instead of whipping
                    x[i], v[i] = tgt[i], 0.0
                    continue
                xi, vi = x[i], v[i]
                for _ in range(n):
                    d = (tgt[i] - xi + 180.0) % 360.0 - 180.0
                    vi += (w * w * d - 2.0 * zeta * w * vi) * h
                    xi += vi * h
                x[i], v[i] = xi, vi
            out[bone] = (x[0], x[1], x[2])
        return out


class CharacterAnimator(Animator):
    """Per-character weapon choreography layered cleanly over the 120Hz ClothAndHairSolver."""

    def __init__(self, identifier, moves):
        super().__init__()
        self.identifier = identifier
        self.moves = moves
        self.styles = StyleLibrary(identifier)
        self._mix = 0.0
        self._style_dt_scale = 1.0
        self._secondary = SecondaryDynamics(MASS.get(identifier, 1.0))
        self.mass = MASS.get(identifier, 1.0)
        self._roll_axis = None
        self._dash_dir = None
        self._tumble = 0.0            # v0.00.0.19: smoothed airborne pitch of a launched / thrown body (degrees)

    def tumble_target(self, vy):
        """Ballistic body pitch for a launched fighter: she leaves the floor in the upright launch pose, is laid out flat
        by the apex and comes down back-first into the knockdown (which is a pose on the back).  Degrees added to the Hips."""
        return max(-38.0, min(22.0, vy * 4.5))

    def _apply_tumble(self, dt, state, vy, pose):
        if state == "launched":
            target = self.tumble_target(vy)
            rate = 9.0 / max(0.7, self.mass) ** 0.5            # heavier bodies rotate more sluggishly
        else:
            target, rate = 0.0, 14.0
        self._tumble += (target - self._tumble) * (-math.expm1(-max(0.0, dt) * rate))
        if abs(self._tumble) > 0.05 and "Hips" in pose:
            hx, hy, hz = pose["Hips"]
            pose["Hips"] = (hx + self._tumble, hy, hz)
        return pose

    def evaluate(self, dt, time_now, state, state_norm, move_speed, side_speed, vy, yaw_vel, title_mode=False):
        pose, offset = self._evaluate_core(dt, time_now, state, state_norm, move_speed, side_speed, vy, yaw_vel, title_mode)
        if title_mode:
            return pose, offset
        if state == "tech_roll":
            pose = self.tech_roll_pose(pose, state_norm, move_speed, side_speed)
        else:
            self._roll_axis = None
        if state == "dash":
            pose, offset = self.dash_pose(pose, offset, state_norm, move_speed, side_speed)
        else:
            self._dash_dir = None
        pose = self._apply_tumble(dt, state, vy, pose)
        return self._secondary.step(dt, pose), offset

    def dash_pose(self, pose, offset, state_norm, move_speed, side_speed):
        """Directional dash (v0.00.0.20): the static dash pose gets the kinematics of a real burst step.

        The dash direction is latched on the first frames (floor friction bleeds the velocity off later).  With a bell-shaped
        speed profile v(n) = sin(pi n) the acceleration is a(n) = cos(pi n): the body leans INTO the direction of travel while it
        accelerates (centre of mass ahead of the feet, lean ~ a/g) and leans back while it brakes.  The head counter-rotates to
        keep the eyes on the opponent, the centre of mass dips on the push-off, legs scissor in counter-phase with the arms.
        Conventions as in tech_roll_pose: +x pitch = head forward, +z roll = head to the fighter's right (side_speed > 0).
        Heavier fighters lean and dip less (mass-aware).
        """
        n = max(0.0, min(1.0, state_norm))
        if getattr(self, "_dash_dir", None) is None or n < 0.12 and abs(move_speed) + abs(side_speed) > 0.8:
            mag = math.hypot(move_speed, side_speed)
            self._dash_dir = (move_speed / mag, side_speed / mag) if mag > 0.8 else (1.0, 0.0)
        df, ds = self._dash_dir
        m_k = 1.0 / math.sqrt(max(0.6, getattr(self, "mass", 1.0)))
        env = math.sin(math.pi * n) ** 0.6
        acc = math.cos(math.pi * n)
        lean = 26.0 * acc * env * m_k
        pitch, roll = lean * df, lean * ds * 0.8
        out = dict(pose)

        def add(bone, dx=0.0, dy=0.0, dz=0.0):
            b = out.get(bone, (0.0, 0.0, 0.0))
            out[bone] = (b[0] + dx, b[1] + dy, b[2] + dz)

        add("Hips", pitch, 0.0, roll)
        add("Spine", -0.30 * pitch, 0.0, -0.30 * roll)
        add("Spine1", -0.20 * pitch, 0.0, -0.20 * roll)
        add("Neck", -0.25 * pitch, 0.0, -0.25 * roll)
        add("Head", -0.25 * pitch, 0.0, -0.25 * roll)
        # stride scissor: the legs swap lead once around the middle of the dash; side dashes cross-step (abduct / adduct)
        scissor = math.sin(2.0 * math.pi * n) * env
        sw = 30.0 * scissor * df
        add("L_UpperLeg", sw, 0.0, -14.0 * scissor * ds)
        add("R_UpperLeg", -sw, 0.0, -14.0 * scissor * ds)
        add("L_LowerLeg", 34.0 * max(0.0, -scissor) * abs(df) + 14.0 * env * abs(ds))
        add("R_LowerLeg", 34.0 * max(0.0, scissor) * abs(df) + 14.0 * env * abs(ds))
        add("L_Foot", -0.35 * sw)
        add("R_Foot", 0.35 * sw)
        # counter-swinging arms + shoulder girdle
        add("L_UpperArm", -0.55 * sw, 0.0, 0.0)
        add("R_UpperArm", 0.55 * sw, 0.0, 0.0)
        # centre of mass: load (dip) on the push-off, lower glide, rises on the brake
        dip = (0.040 * math.sin(math.pi * min(1.0, n * 2.4)) + 0.020 * env) * m_k
        ox, oy, oz = offset
        return out, (ox, oy - dip, oz + 0.020 * df * acc * env)

    def tech_roll_pose(self, pose, state_norm, move_speed, side_speed):
        """Ukemi tumble: the tucked body rotates one full turn around the hips, head leading in the direction of travel.

        Forward / back rolls pitch the hips (+x = head forward), side rolls bank them (+z = head to the fighter's right); the
        axis is latched on the first frame because floor friction bleeds the velocity off during the roll.  A neutral
        tech is an in-place kip-up with no tumble.
        """
        if self._roll_axis is None:
            if abs(side_speed) > max(0.6, abs(move_speed)):
                self._roll_axis = ("z", 1.0 if side_speed > 0 else -1.0)
            elif abs(move_speed) > 0.6:
                self._roll_axis = ("x", 1.0 if move_speed > 0 else -1.0)
            else:
                self._roll_axis = ("n", 0.0)
        axis, sgn = self._roll_axis
        out = dict(pose)
        if axis == "n":
            k = math.sin(math.pi * max(0.0, min(1.0, state_norm)))     # crouch and rise
            out["Spine"] = (out.get("Spine", (0, 0, 0))[0] * k, 0.0, 0.0)
            return out
        ang = 360.0 * smootherstep(max(0.0, min(1.0, state_norm))) * sgn
        out["Hips"] = (ang, 0.0, 0.0) if axis == "x" else (0.0, 0.0, ang)
        return out

    def _evaluate_core(self, dt, time_now, state, state_norm, move_speed, side_speed, vy, yaw_vel, title_mode=False):
        """Legacy layered pose, then the IK-solved combat-style pose blended over it."""
        pose, offset = self._legacy_evaluate(dt, time_now, state, state_norm, move_speed, side_speed, vy, yaw_vel, title_mode)
        solved = None
        rate_in, rate_out = 11.0, 13.0
        if not title_mode:
            if state in self.moves and state != "super_rites_legacy":
                md = self.moves[state]
                total = max(1, md["startup"] + md["active"] + md["recovery"])
                solved = self.styles.move_pose(state, md, state_norm * total)
                rate_in = 42.0
            elif state == "idle" and abs(move_speed) + abs(side_speed) < 0.35:
                solved = self.styles.idle_pose(time_now)
        target = 1.0 if solved is not None else 0.0
        rate = rate_in if target > self._mix else rate_out
        self._mix += (target - self._mix) * (-math.expm1(-max(0.0, dt) * rate))
        if solved is None or self._mix < 1e-3:
            return self.apply_landing(pose, offset, state)
        s_pose, s_off = solved
        m = self._mix
        out = dict(pose)
        for bone, ang in s_pose.items():
            if bone == "Root":
                out["Root"] = (0.0, ang[1] * m, 0.0)
                continue
            base = pose.get(bone, (0.0, 0.0, 0.0))
            out[bone] = tuple(base[i] + ((ang[i] - base[i] + 180.0) % 360.0 - 180.0) * m for i in range(3))
        if "Root" not in s_pose and "Root" in out and m > 0.5:
            out["Root"] = (0.0, 0.0, 0.0)
        off = tuple(offset[i] + (s_off[i] - offset[i]) * m for i in range(3))
        return self.apply_landing(out, off, state)

    def _legacy_evaluate(self, dt, time_now, state, state_norm, move_speed, side_speed, vy, yaw_vel, title_mode=False):
        self._defer_landing = True       # landing compression is applied once, on the final blended pose
        pose, offset = super().evaluate(dt, time_now, state, state_norm, move_speed, side_speed, vy, yaw_vel, title_mode)
        if self.identifier not in STANCES:
            return pose, offset

        pose = dict(pose)
        ox, oy, oz = offset
        hips, lean, arm, offhand, width, hand_r = STANCES[self.identifier]
        idle = state in ("idle", "guard", "victory") or title_mode

        # 1. Bespoke Idle / Title / Victory Stances matching concept/new-chars.zip!
        if idle and abs(move_speed) + abs(side_speed) < 0.35:
            breathe = math.sin(time_now * 2.6) * 1.4
            pose["Hips"] = (lean, hips, 2.0 if title_mode else 0.0)
            pose["Spine"] = (lean * 0.2, -hips * 0.18, 0.0)
            pose["Spine2"] = (-lean * 0.42 + breathe, -hips * 0.25, 0.0)
            pose["Head"] = (-lean * 0.35, -hips * 0.22, 3.0 if title_mode else 0.0)
            pose["R_UpperArm"] = (arm[0] + breathe * 0.5, arm[1], arm[2])
            pose["R_Hand"] = hand_r
            pose["L_UpperArm"] = (12.0 + breathe * 0.4, -22.0, offhand)
            pose["L_UpperLeg"] = (-16.0, 10.0, width)
            pose["L_LowerLeg"] = (22.0, 0.0, 0.0)
            pose["R_UpperLeg"] = (12.0, -10.0, -width)
            pose["R_LowerLeg"] = (18.0, 0.0, 0.0)

            if self.identifier == "akane":
                # Imperious oni stance: wide planted stance, left hand raised in playful chalice salute on Title/Victory!
                pose["L_UpperArm"] = (-18.0, -28.0, -42.0) if (title_mode or state == "victory") else (14.0, -34.0, -54.0)
                pose["L_LowerArm"] = (0.0, -92.0, 18.0)
            elif self.identifier == "seraphine":
                # Graceful subtle angelic levitation hover on Title & Victory!
                if title_mode or state == "victory":
                    oy += 0.11 + math.sin(time_now * 2.2) * 0.035
                    pose["L_UpperLeg"] = (-10.0, 6.0, 4.0)
                    pose["R_UpperLeg"] = (8.0, -6.0, -4.0)
                    pose["L_Foot"] = (16.0, 0.0, 0.0)
                    pose["R_Foot"] = (16.0, 0.0, 0.0)
            elif self.identifier == "vesper":
                # Aristocratic sideways fencer profile with sweeping cape-collar poise
                pose["L_UpperArm"] = (8.0, 22.0, -62.0)
                pose["L_LowerArm"] = (0.0, -35.0, -18.0)
            elif self.identifier == "nyx":
                # Languid gothic reaper holding tall skull scythe poised at flank
                pose["R_LowerArm"] = (0.0, 56.0, -18.0)
                pose["L_UpperArm"] = (16.0, -46.0, -44.0)
                pose["L_LowerArm"] = (0.0, -76.0, 14.0)
            elif self.identifier == "zaelith":
                # Twin sabres lowered and flared: dancer's resting sway, weight on the back leg, hips cocked
                pose["L_UpperArm"] = (10.0, 30.0, -46.0)
                pose["L_LowerArm"] = (0.0, -64.0, 10.0)
                pose["Hips"] = (lean, hips, 4.0 + (math.sin(time_now * 1.3) * 2.0 if (title_mode or state == "victory") else 0.0))
            elif self.identifier in ("marazel", "caelithe"):
                # Two-hand ready grip on a tall shaft planted at the flank
                pose["R_LowerArm"] = (0.0, 52.0, -16.0)
                pose["L_UpperArm"] = (16.0, -46.0, -44.0)
                pose["L_LowerArm"] = (0.0, -76.0, 14.0)

        # 2. Bespoke Combat Move Choreography synced to exact 60Hz frame data
        if state in self.moves and not title_mode and state in LEGACY_MOVES:
            md = self.moves[state]
            total = max(1, md["startup"] + md["active"] + md["recovery"])
            frame = state_norm * total
            wind, contact, yaw_a, yaw_b = STRIKES[self.identifier]

            # Special per-move kinematic shaping
            if state == "heavy_thrust":
                # True needle-point fencing / shearing / spear lunge!
                wind = (-10.0, -52.0, 32.0)
                contact = (2.0, 10.0, 96.0)
                yaw_a, yaw_b = -54.0, 14.0
            elif state == "special_launcher":
                # Explosive upward rising cut / angelic ascension!
                wind = (55.0, -28.0, 26.0)
                contact = (-118.0, 24.0, 76.0)
                yaw_a, yaw_b = -38.0, 44.0
            elif state == "heavy_cleave" and self.identifier == "akane":
                # Monumental overhead two-handed iron war-maul slam!
                wind = (-158.0, 10.0, 16.0)
                contact = (84.0, 8.0, 62.0)
                yaw_a, yaw_b = -22.0, 26.0

            if frame <= md["startup"]:
                t = smootherstep(frame / max(1, md["startup"]))
                stroke = tuple(arm[i] + (wind[i] - arm[i]) * t for i in range(3))
                yaw = hips + (yaw_a - hips) * t
                lunge_dip = -0.04 * t
            elif frame <= md["startup"] + md["active"]:
                t = smootherstep((frame - md["startup"]) / max(1, md["active"]))
                stroke = tuple(wind[i] + (contact[i] - wind[i]) * t for i in range(3))
                yaw = yaw_a + (yaw_b - yaw_a) * t
                lunge_dip = -0.07 * math.sin(t * math.pi)
            else:
                t = smootherstep((frame - md["startup"] - md["active"]) / max(1, md["recovery"]))
                stroke = tuple(contact[i] + (arm[i] - contact[i]) * t for i in range(3))
                yaw = yaw_b + (hips - yaw_b) * t
                lunge_dip = -0.03 * (1.0 - t)

            # Mirror horizontal strokes on second combo hit & sidestep counter!
            if state in ("light_2", "sidestep_slash"):
                stroke = (stroke[0], -stroke[1], stroke[2])
                yaw = -yaw

            oy += lunge_dip

            # Dramatic signature SUPER ART choreography (matched directly to panel 4 of 1.png .. 6.png!)
            if state == "super_rites":
                contacts = md.get("multi_hits", (md["startup"],))
                pulse = sum(math.exp(-((frame - f) / 3.0) ** 2) for f in contacts)
                active_t = max(0.0, min(1.0, (frame - md["startup"]) / max(1, md["active"])))
                stroke = (stroke[0] - 32.0 * pulse, stroke[1], stroke[2])

                if self.identifier == "lisette":
                    # Ref 1.png: Whirling 720-degree gilded tailoring shear tornado!
                    pose["Root"] = (0.0, smootherstep(active_t) * 720.0, 0.0)
                    pose["L_UpperArm"] = (10.0, -18.0, -78.0)
                elif self.identifier == "isolde":
                    # Ref 2.png: Regal sovereign coronation pose summoning towering crystal ice spires!
                    oy += 0.08 * math.sin(active_t * math.pi)
                    pose["R_UpperArm"] = (-120.0 + 45.0 * active_t, -12.0, 42.0)
                    pose["L_UpperArm"] = (-24.0, -18.0, -56.0)
                elif self.identifier == "akane":
                    # Ref 3.png: Monumental volcanic cataclysm jump-and-slam!
                    oy += 0.34 * math.sin(min(1.0, frame / max(1, md["startup"])) * math.pi)
                    pose["L_UpperArm"] = (stroke[0] * 0.72, -26.0, -50.0)
                elif self.identifier == "seraphine":
                    # Ref 4.png: Ascending celestial levitation judgment!
                    oy += 0.36 * math.sin(active_t * math.pi)
                    pose["L_UpperArm"] = (-45.0, -24.0, -68.0)
                elif self.identifier == "nyx":
                    # Ref 5.png: Dramatic arms-thrown-wide necromancer ritual summoning pentagram & twin skulls!
                    pose["Root"] = (0.0, smootherstep(active_t) * 360.0, 0.0)
                    inv = math.sin(active_t * math.pi)
                    pose["L_UpperArm"] = (-95.0 * inv + 12.0 * (1.0 - inv), -20.0, -72.0)
                    pose["R_UpperArm"] = (-95.0 * inv + stroke[0] * (1.0 - inv), 20.0, 72.0)
                elif self.identifier == "vesper":
                    # Ref 6.png: Whirling scarlet rose tornado dance!
                    pose["Root"] = (0.0, smootherstep(active_t) * 360.0, 0.0)
                    pose["L_UpperArm"] = (0.0, 18.0, -74.0)

            if not (state == "super_rites" and self.identifier in ("isolde", "nyx")):
                pose["R_UpperArm"] = stroke

            pose["Hips"] = (lean + (9.0 if self.identifier == "akane" else 2.5), yaw * 0.55, 0.0)
            pose["Spine2"] = (-lean * 0.35, yaw * 0.45, 0.0)
            if self.identifier in ("akane", "nyx") and state != "super_rites":
                pose["L_UpperArm"] = (stroke[0] * 0.55, -30.0, -52.0)
                pose["L_LowerArm"] = (0.0, -82.0, 8.0)

            # Seraphine ascending wing-thrust on special_launcher!
            if self.identifier == "seraphine" and state == "special_launcher":
                oy += 0.28 * math.sin(min(1.0, state_norm * 1.4) * math.pi)

        # 3. Dynamic Articulated 3D Wing Beats for Seraphine's 37-bone rig (Wing_L / Wing_R)!
        if self.identifier == "seraphine":
            if state == "super_rites":
                beat = 28.0 * math.sin(state_norm * math.pi * 2.5) + 16.0
                lift = 14.0
            elif state == "special_launcher":
                beat = 34.0 * math.sin(state_norm * math.pi) + 12.0
                lift = 16.0
            elif state in self.moves:
                beat = 18.0 * math.sin(state_norm * math.pi)
                lift = 8.0
            elif state == "dash":
                beat = -24.0
                lift = -4.0
            else:
                beat = math.sin(time_now * 2.1) * 6.5
                lift = 4.0 + math.cos(time_now * 2.1) * 2.5
            pose["Wing_L"] = (lift, -beat, 6.0)
            pose["Wing_R"] = (lift,  beat, -6.0)

        return pose, (ox, oy, oz)
