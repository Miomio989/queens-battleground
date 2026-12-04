"""Weapon-specific animation layers over the tested locomotion/cloth solver.

Authored stance, anticipation and contact poses are sampled against actual frame
data, not wall-clock time. The light chain mirrors each second stroke; supers
use individual contact pulses. The neutral bind pose remains unmodified.
"""
import math
from engine.animations import Animator, smootherstep

# (hips yaw, torso pitch, sword arm pitch/yaw/roll, offhand roll, stance width)
STANCES = {
    "lisette": (-18, 8, (14, -38, 62), -52, 8),
    "isolde": (-38, 1, (7, -12, 49), -30, 4),
    "akane": (-13, 12, (-12, 24, 65), -60, 16),
    "seraphine": (-22, 0, (3, -24, 50), -42, 9),
    "nyx": (-35, 7, (-16, 35, 64), -68, 7),
    "vesper": (-54, -2, (4, -42, 36), -74, 5),
}
# Anticipation -> contact. Rotations are in the existing rig's local axes.
STRIKES = {
    "lisette": ((10, -85, 20), (20, 60, 78), -68, 74),
    "isolde": ((-25, -40, 38), (8, 8, 95), -24, 20),
    "akane": ((-140, 12, 20), (65, 8, 65), -32, 38),
    "seraphine": ((65, -18, 24), (-95, 30, 85), -42, 60),
    "nyx": ((-30, -110, 45), (15, 105, 78), -100, 145),
    "vesper": ((15, -65, 35), (0, 10, 94), -58, 5),
}


class CharacterAnimator(Animator):
    def __init__(self, identifier, moves):
        super().__init__()
        self.identifier = identifier
        self.moves = moves

    def evaluate(self, dt, time_now, state, state_norm, move_speed, side_speed, vy, yaw_vel, title_mode=False):
        pose, offset = super().evaluate(dt, time_now, state, state_norm, move_speed, side_speed, vy, yaw_vel, title_mode)
        if self.identifier not in STANCES:
            return pose, offset
        pose = dict(pose)
        hips, lean, arm, offhand, width = STANCES[self.identifier]
        idle = state in ("idle", "guard", "victory") or title_mode
        if idle and abs(move_speed) + abs(side_speed) < .3:
            breathe = math.sin(time_now * 2.5) * 1.2
            pose["Hips"] = (lean, hips, 0)
            pose["Spine2"] = (-lean * .45 + breathe, -hips * .25, 0)
            pose["R_UpperArm"] = arm
            pose["L_UpperArm"] = (12, -18, offhand)
            pose["L_UpperLeg"] = (-16, 8, width)
            pose["R_UpperLeg"] = (12, -8, -width)
        if state in self.moves and not title_mode:
            md = self.moves[state]
            frame = state_norm * (md["startup"] + md["active"] + md["recovery"])
            wind, contact, yaw_a, yaw_b = STRIKES[self.identifier]
            # Narrow attacks are true fencing thrusts; wide attacks coil the trunk.
            if state == "heavy_thrust":
                contact = (0, 8, 96)
                yaw_b = 8
            if frame <= md["startup"]:
                t = smootherstep(frame / max(1, md["startup"]))
                stroke = tuple(arm[i] + (wind[i] - arm[i]) * t for i in range(3))
                yaw = hips + (yaw_a - hips) * t
            elif frame <= md["startup"] + md["active"]:
                t = smootherstep((frame - md["startup"]) / max(1, md["active"]))
                stroke = tuple(wind[i] + (contact[i] - wind[i]) * t for i in range(3))
                yaw = yaw_a + (yaw_b - yaw_a) * t
            else:
                t = smootherstep((frame - md["startup"] - md["active"]) / max(1, md["recovery"]))
                stroke = tuple(contact[i] + (arm[i] - contact[i]) * t for i in range(3))
                yaw = yaw_b + (hips - yaw_b) * t
            if state in ("light_2", "sidestep_slash"):
                stroke = (stroke[0], -stroke[1], stroke[2])
                yaw = -yaw
            if state == "super_rites":
                contacts = md.get("multi_hits", (md["startup"],))
                pulse = sum(math.exp(-((frame - f) / 3.0) ** 2) for f in contacts)
                stroke = (stroke[0] - 35 * pulse, stroke[1], stroke[2])
                if self.identifier in ("lisette", "nyx", "vesper"):
                    active_t = max(0, min(1, (frame - md["startup"]) / md["active"]))
                    pose["Root"] = (0, smootherstep(active_t) * 360, 0)
            pose["R_UpperArm"] = stroke
            pose["Hips"] = (lean + (8 if self.identifier == "akane" else 2), yaw * .55, 0)
            pose["Spine2"] = (-lean * .35, yaw * .45, 0)
            if self.identifier in ("akane", "nyx"):
                pose["L_UpperArm"] = (stroke[0] * .55, -30, -52)
                pose["L_LowerArm"] = (0, -82, 8)
        if self.identifier == "seraphine":
            beat = math.sin(time_now * 2.0) * 5 + (22 if state == "special_launcher" else 0)
            pose["Wing_L"] = (4, -beat, 6)
            pose["Wing_R"] = (4, beat, -6)
        return pose, offset
