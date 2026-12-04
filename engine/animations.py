"""Stylized 3D martial arts animation library for Mireille (Soulcalibur / Samurai Shodown / DMC4 / Bayonetta / DoA)
with smooth pose crossfading, gravity-aware greatsword alignment, and dynamic 4-bone ponytail physics.
"""
import math
from engine.math3d import clamp, lerp, smoothstep

NEUTRAL_ZERO = (0.0, 0.0, 0.0)

# Athletic low-guard greatsword battle stance (Carillon poised diagonally low & out to right flank, face unobstructed!)
BATTLE_IDLE_A = {
    "Hips": (5.0, -28.0, 0.0),
    "Spine": (5.0, 12.0, 0.0),
    "Spine1": (4.0, 12.0, -2.0),
    "Spine2": (3.0, 10.0, 0.0),
    "Neck": (-4.0, -5.0, 0.0),
    "Head": (-6.0, -5.0, 2.0),
    "L_Clavicle": (0.0, -6.0, -4.0),
    "L_UpperArm": (14.0, -42.0, -46.0),
    "L_LowerArm": (0.0, -64.0, 24.0),
    "L_Hand": (0.0, -8.0, 12.0),
    "R_Clavicle": (0.0, 8.0, 6.0),
    "R_UpperArm": (14.0, -10.0, 52.0),
    "R_LowerArm": (0.0, 44.0, -24.0),
    "R_Hand": (20.0, -16.0, -12.0),
    "L_UpperLeg": (-22.0, 14.0, 10.0),
    "L_LowerLeg": (28.0, 0.0, 0.0),
    "L_Foot": (-6.0, 0.0, 0.0),
    "R_UpperLeg": (18.0, -14.0, -12.0),
    "R_LowerLeg": (22.0, 0.0, 0.0),
    "R_Foot": (-14.0, 0.0, 0.0),
}

BATTLE_IDLE_B = {
    "Hips": (7.0, -26.0, 0.0),
    "Spine": (7.0, 11.0, 0.0),
    "Spine1": (6.0, 11.0, -2.0),
    "Spine2": (5.0, 9.0, 0.0),
    "Neck": (-5.0, -5.0, 0.0),
    "Head": (-7.0, -5.0, 3.0),
    "L_Clavicle": (0.0, -6.0, -6.0),
    "L_UpperArm": (16.0, -46.0, -42.0),
    "L_LowerArm": (0.0, -70.0, 28.0),
    "L_Hand": (0.0, -10.0, 14.0),
    "R_Clavicle": (0.0, 8.0, 8.0),
    "R_UpperArm": (16.0, -14.0, 48.0),
    "R_LowerArm": (0.0, 48.0, -26.0),
    "R_Hand": (24.0, -18.0, -14.0),
    "L_UpperLeg": (-26.0, 14.0, 10.0),
    "L_LowerLeg": (34.0, 0.0, 0.0),
    "L_Foot": (-8.0, 0.0, 0.0),
    "R_UpperLeg": (20.0, -14.0, -12.0),
    "R_LowerLeg": (26.0, 0.0, 0.0),
    "R_Foot": (-16.0, 0.0, 0.0),
}

# Aristocratic gothic contrapposto Title Pose (Soulcalibur / Castlevania / DoA elegance; entire Carillon framed cleanly!)
TITLE_POSE_A = {
    "Hips": (2.0, -20.0, 4.0),
    "Spine": (2.0, 8.0, -4.0),
    "Spine1": (2.0, 10.0, -2.0),
    "Spine2": (2.0, 8.0, 0.0),
    "Neck": (-2.0, -4.0, 1.0),
    "Head": (-3.0, -6.0, 4.0),
    "L_Clavicle": (0.0, -4.0, -5.0),
    "L_UpperArm": (6.0, -14.0, -52.0),
    "L_LowerArm": (0.0, -62.0, -24.0),
    "L_Hand": (0.0, 12.0, -18.0),
    "R_Clavicle": (0.0, 6.0, 6.0),
    "R_UpperArm": (8.0, -22.0, 48.0),
    "R_LowerArm": (0.0, 38.0, -18.0),
    "R_Hand": (16.0, -46.0, -16.0),
    "L_UpperLeg": (-12.0, 16.0, 12.0),
    "L_LowerLeg": (14.0, 0.0, 0.0),
    "L_Foot": (-2.0, 0.0, 0.0),
    "R_UpperLeg": (10.0, -14.0, -10.0),
    "R_LowerLeg": (12.0, 0.0, 0.0),
    "R_Foot": (-5.0, 0.0, 0.0),
}

TITLE_POSE_B = {
    "Hips": (3.0, -18.0, 5.0),
    "Spine": (3.0, 7.0, -4.0),
    "Spine1": (3.0, 9.0, -2.0),
    "Spine2": (3.0, 7.0, 0.0),
    "Neck": (-3.0, -4.0, 2.0),
    "Head": (-4.0, -5.0, 5.0),
    "L_Clavicle": (0.0, -4.0, -7.0),
    "L_UpperArm": (8.0, -18.0, -49.0),
    "L_LowerArm": (0.0, -66.0, -22.0),
    "L_Hand": (0.0, 14.0, -16.0),
    "R_Clavicle": (0.0, 6.0, 8.0),
    "R_UpperArm": (10.0, -25.0, 45.0),
    "R_LowerArm": (0.0, 42.0, -20.0),
    "R_Hand": (19.0, -44.0, -18.0),
    "L_UpperLeg": (-14.0, 16.0, 12.0),
    "L_LowerLeg": (18.0, 0.0, 0.0),
    "L_Foot": (-4.0, 0.0, 0.0),
    "R_UpperLeg": (12.0, -14.0, -10.0),
    "R_LowerLeg": (14.0, 0.0, 0.0),
    "R_Foot": (-6.0, 0.0, 0.0),
}

# Walk / 8-Way Run keyframes
WALK_FWD_1 = {
    "Hips": (10.0, -14.0, 2.0),
    "Spine": (8.0, 8.0, 0.0),
    "Spine1": (6.0, 8.0, 0.0),
    "Spine2": (4.0, 6.0, 0.0),
    "Head": (-10.0, -6.0, 0.0),
    "L_UpperArm": (16.0, -44.0, -46.0),
    "L_LowerArm": (0.0, -56.0, 18.0),
    "R_UpperArm": (18.0, -18.0, 54.0),
    "R_LowerArm": (0.0, 38.0, -18.0),
    "R_Hand": (26.0, -22.0, -10.0),
    "L_UpperLeg": (-38.0, 6.0, 6.0),
    "L_LowerLeg": (28.0, 0.0, 0.0),
    "L_Foot": (8.0, 0.0, 0.0),
    "R_UpperLeg": (32.0, -6.0, -6.0),
    "R_LowerLeg": (38.0, 0.0, 0.0),
    "R_Foot": (-14.0, 0.0, 0.0),
}

WALK_FWD_2 = {
    "Hips": (10.0, 14.0, -2.0),
    "Spine": (8.0, -8.0, 0.0),
    "Spine1": (6.0, -6.0, 0.0),
    "Spine2": (4.0, -4.0, 0.0),
    "Head": (-10.0, 6.0, 0.0),
    "L_UpperArm": (12.0, -18.0, -54.0),
    "L_LowerArm": (0.0, -44.0, 16.0),
    "R_UpperArm": (16.0, -6.0, 52.0),
    "R_LowerArm": (0.0, 46.0, -22.0),
    "R_Hand": (22.0, -18.0, -10.0),
    "L_UpperLeg": (30.0, 6.0, 6.0),
    "L_LowerLeg": (42.0, 0.0, 0.0),
    "L_Foot": (-14.0, 0.0, 0.0),
    "R_UpperLeg": (-36.0, -6.0, -6.0),
    "R_LowerLeg": (26.0, 0.0, 0.0),
    "R_Foot": (8.0, 0.0, 0.0),
}

DASH_POSE = {
    "Hips": (22.0, -18.0, 0.0),
    "Spine": (14.0, 10.0, 0.0),
    "Spine1": (12.0, 10.0, 0.0),
    "Head": (-22.0, -4.0, 0.0),
    "L_UpperArm": (18.0, -56.0, -38.0),
    "L_LowerArm": (0.0, -52.0, 14.0),
    "R_UpperArm": (22.0, -38.0, 52.0),
    "R_LowerArm": (0.0, 28.0, -12.0),
    "R_Hand": (36.0, -28.0, -8.0),
    "L_UpperLeg": (-46.0, 8.0, 8.0),
    "L_LowerLeg": (52.0, 0.0, 0.0),
    "R_UpperLeg": (38.0, -8.0, -8.0),
    "R_LowerLeg": (34.0, 0.0, 0.0),
}

JUMP_POSE = {
    "Hips": (8.0, -18.0, 0.0),
    "Spine": (6.0, 10.0, 0.0),
    "Spine1": (6.0, 10.0, 0.0),
    "Head": (-8.0, -4.0, 0.0),
    "L_UpperArm": (10.0, -34.0, -28.0),
    "L_LowerArm": (0.0, -52.0, 24.0),
    "R_UpperArm": (-12.0, -12.0, 28.0),
    "R_LowerArm": (0.0, 44.0, -26.0),
    "R_Hand": (28.0, -24.0, -10.0),
    "L_UpperLeg": (-58.0, 8.0, 12.0),
    "L_LowerLeg": (84.0, 0.0, 0.0),
    "L_Foot": (22.0, 0.0, 0.0),
    "R_UpperLeg": (-22.0, -8.0, -10.0),
    "R_LowerLeg": (48.0, 0.0, 0.0),
    "R_Foot": (18.0, 0.0, 0.0),
}

# Crisp diagonal Soulcalibur / Samurai Shodown blade Guard (blade angled cleanly across torso, NEVER vertical through face!)
GUARD_POSE = {
    "Hips": (12.0, -24.0, 0.0),
    "Spine": (8.0, 14.0, 0.0),
    "Spine1": (6.0, 12.0, 0.0),
    "Head": (-10.0, -6.0, 0.0),
    "L_UpperArm": (12.0, -56.0, -40.0),
    "L_LowerArm": (0.0, -76.0, 32.0),
    "R_UpperArm": (6.0, 48.0, 36.0),
    "R_LowerArm": (0.0, 62.0, -34.0),
    "R_Hand": (-28.0, 48.0, 42.0),
    "L_UpperLeg": (-32.0, 12.0, 12.0),
    "L_LowerLeg": (42.0, 0.0, 0.0),
    "R_UpperLeg": (24.0, -12.0, -12.0),
    "R_LowerLeg": (34.0, 0.0, 0.0),
}

# Iron Repel (Guard Impact Parry) — crisp outward deflection sweep!
PARRY_FLASH_POSE = {
    "Hips": (6.0, 26.0, 0.0),
    "Spine": (4.0, 16.0, 0.0),
    "Spine1": (2.0, 14.0, 0.0),
    "Head": (-4.0, -26.0, 0.0),
    "L_UpperArm": (8.0, -22.0, -34.0),
    "L_LowerArm": (0.0, -38.0, 16.0),
    "R_UpperArm": (0.0, 18.0, 24.0),
    "R_LowerArm": (0.0, 28.0, -18.0),
    "R_Hand": (12.0, -36.0, 25.0),
    "L_UpperLeg": (-26.0, 12.0, 14.0),
    "L_LowerLeg": (32.0, 0.0, 0.0),
    "R_UpperLeg": (18.0, -12.0, -14.0),
    "R_LowerLeg": (24.0, 0.0, 0.0),
}

# Hitstun / Guard Crush / Launch / Knockdown — counter-rotated R_Hand so Carillon drops naturally by gravity!
HITSTUN_POSE = {
    "Hips": (-14.0, -10.0, -5.0),
    "Spine": (-12.0, -6.0, -3.0),
    "Spine1": (-10.0, -6.0, 0.0),
    "Head": (-18.0, 12.0, -6.0),
    "L_UpperArm": (-6.0, -18.0, -40.0),
    "L_LowerArm": (0.0, -36.0, 20.0),
    "R_UpperArm": (4.0, -24.0, 52.0),
    "R_LowerArm": (0.0, 26.0, -14.0),
    "R_Hand": (54.0, -32.0, -14.0),  # Counter-pitches torso recoil so blade stays low & outward!
    "L_UpperLeg": (-18.0, 10.0, 10.0),
    "L_LowerLeg": (28.0, 0.0, 0.0),
    "R_UpperLeg": (12.0, -10.0, -10.0),
    "R_LowerLeg": (24.0, 0.0, 0.0),
}

GUARD_CRUSH_POSE = {
    "Hips": (-18.0, 24.0, 6.0),
    "Spine": (-14.0, 12.0, 5.0),
    "Spine1": (-12.0, 10.0, 0.0),
    "Head": (-20.0, -16.0, 8.0),
    "L_UpperArm": (-8.0, 10.0, -28.0),
    "L_LowerArm": (0.0, -28.0, 16.0),
    "R_UpperArm": (6.0, -38.0, 44.0),
    "R_LowerArm": (0.0, 22.0, -12.0),
    "R_Hand": (62.0, -38.0, -18.0),
    "L_UpperLeg": (-22.0, 14.0, 14.0),
    "L_LowerLeg": (34.0, 0.0, 0.0),
    "R_UpperLeg": (16.0, -14.0, -14.0),
    "R_LowerLeg": (28.0, 0.0, 0.0),
}

LAUNCHED_POSE = {
    "Hips": (-34.0, 0.0, 8.0),
    "Spine": (-14.0, 0.0, 0.0),
    "Spine1": (-10.0, 0.0, 0.0),
    "Head": (-18.0, 0.0, 10.0),
    "L_UpperArm": (-12.0, -14.0, -22.0),
    "L_LowerArm": (0.0, -34.0, 15.0),
    "R_UpperArm": (8.0, -26.0, 36.0),
    "R_LowerArm": (0.0, 26.0, -14.0),
    "R_Hand": (66.0, -36.0, -12.0),
    "L_UpperLeg": (-38.0, 10.0, 16.0),
    "L_LowerLeg": (62.0, 0.0, 0.0),
    "R_UpperLeg": (12.0, -10.0, -16.0),
    "R_LowerLeg": (42.0, 0.0, 0.0),
}

KNOCKDOWN_POSE = {
    "Hips": (-84.0, 0.0, 4.0),
    "Spine": (-4.0, 0.0, 0.0),
    "Head": (12.0, 16.0, 0.0),
    "L_UpperArm": (0.0, -12.0, -46.0),
    "L_LowerArm": (0.0, -24.0, 0.0),
    "R_UpperArm": (0.0, -18.0, 52.0),
    "R_LowerArm": (0.0, 22.0, 0.0),
    "R_Hand": (78.0, -24.0, 0.0),
    "L_UpperLeg": (-10.0, 10.0, 12.0),
    "L_LowerLeg": (18.0, 0.0, 0.0),
    "R_UpperLeg": (-4.0, -10.0, -10.0),
    "R_LowerLeg": (12.0, 0.0, 0.0),
}

# Victory Pose (Poised gothic swordswoman salute — Carillon angled out & proud, never piercing head!)
VICTORY_POSE = {
    "Hips": (-2.0, 18.0, -3.0),
    "Spine": (-3.0, -10.0, 3.0),
    "Spine1": (-3.0, -10.0, 2.0),
    "Head": (2.0, 8.0, -5.0),
    "L_UpperArm": (8.0, -16.0, -56.0),
    "L_LowerArm": (0.0, -66.0, -20.0),
    "L_Hand": (0.0, 8.0, -20.0),
    "R_UpperArm": (-6.0, -18.0, 26.0),
    "R_LowerArm": (0.0, 32.0, -22.0),
    "R_Hand": (-8.0, -44.0, -18.0),
    "L_UpperLeg": (-8.0, 14.0, 12.0),
    "L_LowerLeg": (12.0, 0.0, 0.0),
    "R_UpperLeg": (10.0, -14.0, -10.0),
    "R_LowerLeg": (10.0, 0.0, 0.0),
}


# ==============================================================================
# ATTACK KEYFRAME TRACKS: list of (normalized_t in [0..1], pose_dict, root_offset_xyz)
# ==============================================================================

ANIM_TRACKS = {
    # J1: THORN CUT — Fast crisp horizontal right-to-left slash
    "light_1": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
        (0.24, {
            "Hips": (8.0, -50.0, 0.0),
            "Spine": (8.0, -16.0, 0.0),
            "Spine1": (6.0, -18.0, 0.0),
            "Head": (-6.0, 44.0, 0.0),
            "L_UpperArm": (10.0, -54.0, -42.0),
            "L_LowerArm": (0.0, -52.0, 16.0),
            "R_UpperArm": (6.0, -44.0, 24.0),
            "R_LowerArm": (0.0, 28.0, -10.0),
            "R_Hand": (8.0, -14.0, -64.0),
            "L_UpperLeg": (-28.0, 16.0, 12.0),
            "L_LowerLeg": (34.0, 0.0, 0.0),
            "R_UpperLeg": (24.0, -16.0, -12.0),
            "R_LowerLeg": (28.0, 0.0, 0.0),
        }, (0.0, -0.07, 0.0)),
        (0.50, {
            "Hips": (12.0, 46.0, 0.0),
            "Spine": (10.0, 22.0, 0.0),
            "Spine1": (8.0, 24.0, 0.0),
            "Head": (-8.0, -52.0, 0.0),
            "L_UpperArm": (14.0, 14.0, -54.0),
            "L_LowerArm": (0.0, -38.0, 12.0),
            "R_UpperArm": (8.0, 88.0, 18.0),
            "R_LowerArm": (0.0, 34.0, -10.0),
            "R_Hand": (6.0, 18.0, -78.0),
            "L_UpperLeg": (-36.0, 12.0, 14.0),
            "L_LowerLeg": (42.0, 0.0, 0.0),
            "R_UpperLeg": (26.0, -12.0, -12.0),
            "R_LowerLeg": (30.0, 0.0, 0.0),
        }, (0.0, -0.09, 0.14)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # J2: IRON REAP — Flowing left-to-right reverse backhand cut
    "light_2": [
        (0.00, {
            "Hips": (12.0, 48.0, 0.0),
            "Spine": (10.0, 22.0, 0.0),
            "Spine1": (8.0, 22.0, 0.0),
            "Head": (-8.0, -48.0, 0.0),
            "L_UpperArm": (14.0, 18.0, -50.0),
            "L_LowerArm": (0.0, -42.0, 14.0),
            "R_UpperArm": (8.0, 92.0, 18.0),
            "R_LowerArm": (0.0, 42.0, -14.0),
            "R_Hand": (6.0, 18.0, 72.0),
            "L_UpperLeg": (-32.0, 14.0, 12.0),
            "L_LowerLeg": (38.0, 0.0, 0.0),
            "R_UpperLeg": (24.0, -14.0, -12.0),
            "R_LowerLeg": (26.0, 0.0, 0.0),
        }, (0.0, -0.08, 0.05)),
        (0.46, {
            "Hips": (10.0, -56.0, 0.0),
            "Spine": (8.0, -24.0, 0.0),
            "Spine1": (8.0, -24.0, 0.0),
            "Head": (-8.0, 56.0, 0.0),
            "L_UpperArm": (10.0, -58.0, -34.0),
            "L_LowerArm": (0.0, -52.0, 16.0),
            "R_UpperArm": (4.0, -36.0, 14.0),
            "R_LowerArm": (0.0, 22.0, -6.0),
            "R_Hand": (4.0, -24.0, 78.0),
            "L_UpperLeg": (-24.0, 14.0, 14.0),
            "L_LowerLeg": (30.0, 0.0, 0.0),
            "R_UpperLeg": (-34.0, -14.0, -14.0),
            "R_LowerLeg": (38.0, 0.0, 0.0),
        }, (0.0, -0.09, 0.18)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # J3: CATHEDRAL WALTZ — 360-degree spinning horizontal tempest finisher (DMC4 / Bayonetta!)
    "light_3": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.06, 0.0)),
        (0.20, {
            "Hips": (12.0, -90.0, 0.0),
            "Spine": (10.0, -18.0, 0.0),
            "Spine1": (8.0, -18.0, 0.0),
            "Head": (-6.0, 60.0, 0.0),
            "L_UpperArm": (8.0, -40.0, -28.0),
            "R_UpperArm": (6.0, -24.0, 12.0),
            "R_LowerArm": (0.0, 18.0, -6.0),
            "R_Hand": (4.0, -12.0, -82.0),
            "L_UpperLeg": (-32.0, 10.0, 14.0),
            "L_LowerLeg": (38.0, 0.0, 0.0),
            "R_UpperLeg": (24.0, -10.0, -14.0),
            "R_LowerLeg": (28.0, 0.0, 0.0),
        }, (0.0, -0.06, 0.08)),
        (0.45, {
            "Hips": (10.0, 175.0, 0.0),
            "Spine": (10.0, 22.0, 0.0),
            "Spine1": (10.0, 22.0, 0.0),
            "Head": (-8.0, -20.0, 0.0),
            "L_UpperArm": (6.0, 20.0, -22.0),
            "R_UpperArm": (6.0, 68.0, 10.0),
            "R_LowerArm": (0.0, 18.0, -4.0),
            "R_Hand": (4.0, 12.0, -86.0),
            "L_UpperLeg": (-34.0, 12.0, 18.0),
            "L_LowerLeg": (42.0, 0.0, 0.0),
            "R_UpperLeg": (-18.0, -12.0, -16.0),
            "R_LowerLeg": (44.0, 0.0, 0.0),
        }, (0.0, 0.14, 0.24)),
        (0.70, {
            "Hips": (12.0, 350.0, 0.0),
            "Spine": (10.0, 24.0, 0.0),
            "Spine1": (10.0, 24.0, 0.0),
            "Head": (-8.0, -44.0, 0.0),
            "L_UpperArm": (10.0, 18.0, -44.0),
            "R_UpperArm": (8.0, 88.0, 16.0),
            "R_LowerArm": (0.0, 28.0, -8.0),
            "R_Hand": (6.0, 18.0, -78.0),
            "L_UpperLeg": (-36.0, 14.0, 14.0),
            "L_LowerLeg": (44.0, 0.0, 0.0),
            "R_UpperLeg": (28.0, -14.0, -12.0),
            "R_LowerLeg": (30.0, 0.0, 0.0),
        }, (0.0, -0.10, 0.28)),
        (1.00, {**BATTLE_IDLE_A, "Hips": (5.0, 332.0, 0.0)}, (0.0, -0.05, 0.0)),
    ],

    # Side + J/K: CIRCLING REAP — Soulcalibur 8-Way Run evasive low-slung flanking horizontal sweep!
    "sidestep_slash": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.08, 0.0)),
        (0.28, {
            "Hips": (18.0, -64.0, -8.0),
            "Spine": (12.0, -22.0, 4.0),
            "Spine1": (10.0, -18.0, 0.0),
            "Head": (-14.0, 56.0, 4.0),
            "L_UpperArm": (12.0, -52.0, -34.0),
            "L_LowerArm": (0.0, -48.0, 14.0),
            "R_UpperArm": (10.0, -48.0, 32.0),
            "R_LowerArm": (0.0, 22.0, -8.0),
            "R_Hand": (12.0, -22.0, -74.0),
            "L_UpperLeg": (-42.0, 18.0, 16.0),
            "L_LowerLeg": (48.0, 0.0, 0.0),
            "R_UpperLeg": (30.0, -16.0, -16.0),
            "R_LowerLeg": (34.0, 0.0, 0.0),
        }, (0.0, -0.13, 0.08)),
        (0.55, {
            "Hips": (16.0, 54.0, 6.0),
            "Spine": (12.0, 28.0, -4.0),
            "Spine1": (10.0, 26.0, 0.0),
            "Head": (-12.0, -54.0, -4.0),
            "L_UpperArm": (16.0, 22.0, -48.0),
            "L_LowerArm": (0.0, -34.0, 12.0),
            "R_UpperArm": (10.0, 96.0, 22.0),
            "R_LowerArm": (0.0, 24.0, -8.0),
            "R_Hand": (10.0, 24.0, -82.0),
            "L_UpperLeg": (-44.0, 12.0, 16.0),
            "L_LowerLeg": (52.0, 0.0, 0.0),
            "R_UpperLeg": (32.0, -12.0, -14.0),
            "R_LowerLeg": (34.0, 0.0, 0.0),
        }, (0.0, -0.14, 0.24)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # K: TOLL OF IRON — Samurai Shodown iconic lethal vertical overhead cleave!
    "heavy_cleave": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
        (0.32, {
            "Hips": (-10.0, -16.0, 0.0),
            "Spine": (-12.0, 8.0, 0.0),
            "Spine1": (-14.0, 8.0, 0.0),
            "Spine2": (-10.0, 6.0, 0.0),
            "Head": (12.0, -4.0, 0.0),
            "L_UpperArm": (-24.0, -42.0, 58.0),
            "L_LowerArm": (0.0, -42.0, 34.0),
            "R_UpperArm": (-30.0, 28.0, -64.0),
            "R_LowerArm": (0.0, 26.0, -24.0),
            "R_Hand": (-48.0, 8.0, 0.0),
            "L_UpperLeg": (-22.0, 10.0, 12.0),
            "L_LowerLeg": (26.0, 0.0, 0.0),
            "R_UpperLeg": (26.0, -10.0, -12.0),
            "R_LowerLeg": (24.0, 0.0, 0.0),
        }, (0.0, 0.03, -0.06)),
        (0.52, {
            "Hips": (24.0, 18.0, 0.0),
            "Spine": (18.0, 8.0, 0.0),
            "Spine1": (16.0, 8.0, 0.0),
            "Spine2": (12.0, 6.0, 0.0),
            "Head": (-24.0, -16.0, 0.0),
            "L_UpperArm": (14.0, 12.0, -50.0),
            "L_LowerArm": (0.0, -34.0, 12.0),
            "R_UpperArm": (28.0, 58.0, 50.0),
            "R_LowerArm": (0.0, 16.0, -4.0),
            "R_Hand": (32.0, 6.0, 0.0),
            "L_UpperLeg": (-46.0, 12.0, 14.0),
            "L_LowerLeg": (54.0, 0.0, 0.0),
            "R_UpperLeg": (34.0, -12.0, -14.0),
            "R_LowerLeg": (38.0, 0.0, 0.0),
        }, (0.0, -0.14, 0.24)),
        (0.68, {
            "Hips": (22.0, 16.0, 0.0),
            "Spine": (16.0, 8.0, 0.0),
            "Spine1": (14.0, 8.0, 0.0),
            "Head": (-22.0, -14.0, 0.0),
            "L_UpperArm": (12.0, 10.0, -52.0),
            "R_UpperArm": (26.0, 54.0, 54.0),
            "R_LowerArm": (0.0, 18.0, -6.0),
            "R_Hand": (28.0, 6.0, 0.0),
            "L_UpperLeg": (-42.0, 12.0, 14.0),
            "L_LowerLeg": (50.0, 0.0, 0.0),
            "R_UpperLeg": (32.0, -12.0, -14.0),
            "R_LowerLeg": (34.0, 0.0, 0.0),
        }, (0.0, -0.13, 0.20)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # Forward + K: STIGMATA PIERCE (DMC4 Stinger piercing forward thrust!)
    "heavy_thrust": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
        (0.26, {
            "Hips": (16.0, -44.0, 0.0),
            "Spine": (12.0, -12.0, 0.0),
            "Spine1": (10.0, -10.0, 0.0),
            "Head": (-14.0, 38.0, 0.0),
            "L_UpperArm": (14.0, -56.0, -38.0),
            "R_UpperArm": (12.0, -28.0, 48.0),
            "R_LowerArm": (0.0, 66.0, -12.0),
            "R_Hand": (6.0, 10.0, 0.0),
            "L_UpperLeg": (-38.0, 14.0, 10.0),
            "L_LowerLeg": (46.0, 0.0, 0.0),
            "R_UpperLeg": (30.0, -14.0, -10.0),
            "R_LowerLeg": (34.0, 0.0, 0.0),
        }, (0.0, -0.11, -0.06)),
        (0.50, {
            "Hips": (26.0, 34.0, 0.0),
            "Spine": (18.0, 18.0, 0.0),
            "Spine1": (14.0, 14.0, 0.0),
            "Head": (-28.0, -44.0, 0.0),
            "L_UpperArm": (12.0, 26.0, -44.0),
            "L_LowerArm": (0.0, -30.0, 12.0),
            "R_UpperArm": (2.0, 74.0, 14.0),
            "R_LowerArm": (0.0, 10.0, -4.0),
            "R_Hand": (-2.0, 8.0, 0.0),
            "L_UpperLeg": (-52.0, 10.0, 12.0),
            "L_LowerLeg": (58.0, 0.0, 0.0),
            "R_UpperLeg": (44.0, -10.0, -12.0),
            "R_LowerLeg": (28.0, 0.0, 0.0),
        }, (0.0, -0.16, 0.34)),
        (0.68, {
            "Hips": (22.0, 30.0, 0.0),
            "Spine": (14.0, 16.0, 0.0),
            "Head": (-24.0, -38.0, 0.0),
            "L_UpperArm": (12.0, 22.0, -46.0),
            "R_UpperArm": (4.0, 70.0, 18.0),
            "R_LowerArm": (0.0, 16.0, -6.0),
            "R_Hand": (2.0, 6.0, 0.0),
            "L_UpperLeg": (-46.0, 10.0, 12.0),
            "L_LowerLeg": (52.0, 0.0, 0.0),
            "R_UpperLeg": (38.0, -10.0, -12.0),
            "R_LowerLeg": (26.0, 0.0, 0.0),
        }, (0.0, -0.14, 0.28)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # L: CRESCENT HEEL — Dead or Alive / Bayonetta acrobatic high guard-break heel kick!
    "kick_break": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
        (0.24, {
            "Hips": (8.0, -42.0, -10.0),
            "Spine": (6.0, 14.0, 8.0),
            "Head": (-6.0, 22.0, 0.0),
            "L_UpperArm": (12.0, -40.0, -38.0),
            "R_UpperArm": (16.0, -32.0, 52.0),
            "R_LowerArm": (0.0, 36.0, -16.0),
            "R_Hand": (32.0, -28.0, -10.0),
            "L_UpperLeg": (-62.0, 12.0, 14.0),
            "L_LowerLeg": (96.0, 0.0, 0.0),
            "R_UpperLeg": (14.0, -10.0, -8.0),
            "R_LowerLeg": (18.0, 0.0, 0.0),
        }, (0.0, -0.06, 0.06)),
        (0.50, {
            "Hips": (-16.0, 48.0, -22.0),
            "Spine": (-12.0, -18.0, 14.0),
            "Spine1": (-8.0, -14.0, 8.0),
            "Head": (12.0, -24.0, 8.0),
            "L_UpperArm": (-10.0, 24.0, -24.0),
            "L_LowerArm": (0.0, -46.0, 16.0),
            "R_UpperArm": (18.0, -36.0, 44.0),
            "R_LowerArm": (0.0, 28.0, -12.0),
            "R_Hand": (42.0, -30.0, -10.0),
            "L_UpperLeg": (-108.0, 18.0, 22.0),
            "L_LowerLeg": (8.0, 0.0, 0.0),
            "L_Foot": (26.0, 0.0, 0.0),
            "R_UpperLeg": (12.0, -12.0, -8.0),
            "R_LowerLeg": (14.0, 0.0, 0.0),
        }, (0.0, 0.04, 0.22)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # U: CHOIR CRESCENT — Wide Castlevania / DMC diagonal energy-wave cleave
    "special_wave": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
        (0.32, {
            "Hips": (10.0, -68.0, 0.0),
            "Spine": (8.0, -20.0, 0.0),
            "Spine1": (6.0, -22.0, 0.0),
            "Head": (-8.0, 56.0, 0.0),
            "L_UpperArm": (8.0, -52.0, -34.0),
            "R_UpperArm": (-14.0, -46.0, -16.0),
            "R_LowerArm": (0.0, 24.0, -12.0),
            "R_Hand": (-10.0, -14.0, -52.0),
            "L_UpperLeg": (-34.0, 16.0, 12.0),
            "L_LowerLeg": (42.0, 0.0, 0.0),
            "R_UpperLeg": (28.0, -16.0, -12.0),
            "R_LowerLeg": (30.0, 0.0, 0.0),
        }, (0.0, -0.08, -0.04)),
        (0.58, {
            "Hips": (16.0, 58.0, 0.0),
            "Spine": (12.0, 26.0, 0.0),
            "Spine1": (10.0, 24.0, 0.0),
            "Head": (-12.0, -60.0, 0.0),
            "L_UpperArm": (14.0, 20.0, -54.0),
            "R_UpperArm": (14.0, 96.0, 26.0),
            "R_LowerArm": (0.0, 22.0, -8.0),
            "R_Hand": (16.0, 20.0, -66.0),
            "L_UpperLeg": (-42.0, 14.0, 14.0),
            "L_LowerLeg": (48.0, 0.0, 0.0),
            "R_UpperLeg": (32.0, -14.0, -12.0),
            "R_LowerLeg": (32.0, 0.0, 0.0),
        }, (0.0, -0.11, 0.20)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # Fwd + U: ASCENSION FANG — DMC4 High Time rising uppercut launcher!
    "special_launcher": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.06, 0.0)),
        (0.24, {
            "Hips": (26.0, -34.0, 0.0),
            "Spine": (20.0, -12.0, 0.0),
            "Head": (-22.0, 28.0, 0.0),
            "L_UpperArm": (14.0, -48.0, -42.0),
            "R_UpperArm": (28.0, -24.0, 62.0),
            "R_LowerArm": (0.0, 28.0, -10.0),
            "R_Hand": (36.0, -10.0, 0.0),
            "L_UpperLeg": (-52.0, 14.0, 14.0),
            "L_LowerLeg": (66.0, 0.0, 0.0),
            "R_UpperLeg": (38.0, -14.0, -14.0),
            "R_LowerLeg": (48.0, 0.0, 0.0),
        }, (0.0, -0.18, 0.04)),
        (0.52, {
            "Hips": (-16.0, 24.0, 0.0),
            "Spine": (-16.0, 14.0, 0.0),
            "Spine1": (-14.0, 12.0, 0.0),
            "Head": (12.0, -26.0, 0.0),
            "L_UpperArm": (-12.0, 14.0, -34.0),
            "R_UpperArm": (-36.0, 56.0, -58.0),
            "R_LowerArm": (0.0, 12.0, -14.0),
            "R_Hand": (-44.0, 8.0, 0.0),
            "L_UpperLeg": (-36.0, 10.0, 14.0),
            "L_LowerLeg": (54.0, 0.0, 0.0),
            "R_UpperLeg": (14.0, -10.0, -10.0),
            "R_LowerLeg": (28.0, 0.0, 0.0),
        }, (0.0, 0.22, 0.22)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # O: LAST RITES — Ultimate Cathedral Multi-Slash Art!
    "super_rites": [
        (0.00, {
            "Hips": (18.0, -42.0, 0.0),
            "Spine": (14.0, -16.0, 0.0),
            "Head": (-12.0, 36.0, 0.0),
            "L_UpperArm": (-8.0, -58.0, -28.0),
            "L_LowerArm": (0.0, -64.0, 28.0),
            "R_UpperArm": (-20.0, -34.0, -22.0),
            "R_LowerArm": (0.0, 36.0, -24.0),
            "R_Hand": (-28.0, 10.0, 0.0),
            "L_UpperLeg": (-42.0, 14.0, 14.0),
            "L_LowerLeg": (52.0, 0.0, 0.0),
            "R_UpperLeg": (34.0, -14.0, -14.0),
            "R_LowerLeg": (40.0, 0.0, 0.0),
        }, (0.0, -0.14, 0.0)),
        (0.28, {
            "Hips": (16.0, 62.0, 0.0),
            "Spine": (12.0, 26.0, 0.0),
            "Head": (-12.0, -58.0, 0.0),
            "L_UpperArm": (14.0, 24.0, -42.0),
            "R_UpperArm": (6.0, 96.0, 12.0),
            "R_LowerArm": (0.0, 18.0, -6.0),
            "R_Hand": (4.0, 20.0, -82.0),
            "L_UpperLeg": (-46.0, 14.0, 16.0),
            "L_LowerLeg": (52.0, 0.0, 0.0),
            "R_UpperLeg": (36.0, -14.0, -14.0),
            "R_LowerLeg": (32.0, 0.0, 0.0),
        }, (0.0, -0.10, 0.25)),
        (0.52, {
            "Hips": (10.0, 225.0, 0.0),
            "Spine": (10.0, 22.0, 0.0),
            "Head": (-8.0, -28.0, 0.0),
            "L_UpperArm": (6.0, 16.0, -20.0),
            "R_UpperArm": (-4.0, 74.0, 4.0),
            "R_LowerArm": (0.0, 16.0, -4.0),
            "R_Hand": (4.0, 14.0, 80.0),
            "L_UpperLeg": (-38.0, 14.0, 18.0),
            "L_LowerLeg": (48.0, 0.0, 0.0),
            "R_UpperLeg": (-16.0, -14.0, -16.0),
            "R_LowerLeg": (42.0, 0.0, 0.0),
        }, (0.0, 0.16, 0.28)),
        (0.76, {
            "Hips": (26.0, 376.0, 0.0),
            "Spine": (20.0, 12.0, 0.0),
            "Spine1": (16.0, 10.0, 0.0),
            "Head": (-24.0, -18.0, 0.0),
            "L_UpperArm": (16.0, 14.0, -52.0),
            "R_UpperArm": (28.0, 62.0, 50.0),
            "R_LowerArm": (0.0, 16.0, -4.0),
            "R_Hand": (36.0, 8.0, 0.0),
            "L_UpperLeg": (-48.0, 12.0, 14.0),
            "L_LowerLeg": (56.0, 0.0, 0.0),
            "R_UpperLeg": (36.0, -12.0, -14.0),
            "R_LowerLeg": (38.0, 0.0, 0.0),
        }, (0.0, -0.15, 0.34)),
        (1.00, {**BATTLE_IDLE_A, "Hips": (5.0, 332.0, 0.0)}, (0.0, -0.05, 0.0)),
    ],
}


def blend_poses(pose_a, pose_b, t, shortest=False):
    """Smoothly interpolate two bone rotation dictionaries."""
    t = clamp(t, 0.0, 1.0)
    keys = set(pose_a.keys()) | set(pose_b.keys())
    out = {}
    for k in keys:
        a = pose_a.get(k, NEUTRAL_ZERO)
        b = pose_b.get(k, NEUTRAL_ZERO)
        if shortest:
            b = tuple(a[j] + (b[j] - a[j] + 180.0) % 360.0 - 180.0 for j in range(3))
        out[k] = tuple(lerp(a[j], b[j], t) for j in range(3))
    return out


def sample_track(track_name, norm_t):
    """Sample keyframe track at normalized time norm_t in [0, 1]. Returns (pose_dict, offset_xyz)."""
    frames = ANIM_TRACKS.get(track_name)
    if not frames:
        return BATTLE_IDLE_A, (0.0, -0.05, 0.0)
    t = clamp(norm_t, 0.0, 1.0)
    if t <= frames[0][0]:
        return frames[0][1], frames[0][2]
    for i in range(len(frames) - 1):
        t0, p0, o0 = frames[i]
        t1, p1, o1 = frames[i + 1]
        if t <= t1:
            u = smoothstep((t - t0) / max(1e-5, t1 - t0))
            pose = blend_poses(p0, p1, u)
            off = (lerp(o0[0], o1[0], u), lerp(o0[1], o1[1], u), lerp(o0[2], o1[2], u))
            return pose, off
    return frames[-1][1], frames[-1][2]


class PonytailDynamics:
    """Spring-damper secondary motion for Mireille's 4-segment high ponytail."""

    def __init__(self):
        self.pitch = [0.0, 0.0, 0.0, 0.0]
        self.yaw = [0.0, 0.0, 0.0, 0.0]
        self.vpitch = [0.0, 0.0, 0.0, 0.0]
        self.vyaw = [0.0, 0.0, 0.0, 0.0]

    def update(self, dt, forward_speed, side_speed, vy, yaw_vel, time_now):
        # Fixed upper bound and <= 1/120s substeps prevent explosions on stalls.
        # Propagate motion down the chain instead of driving every joint in phase.
        dt = clamp(dt, 0.0, 0.1)
        if dt <= 0.0:
            return
        steps = max(1, int(math.ceil(dt * 120.0)))
        h = dt / steps
        for step in range(steps):
            t = time_now - dt + (step + 1) * h
            pitch_target = clamp(-forward_speed * 3.5 + vy * 3.8 + math.sin(t * 1.6) * 2.0, -24.0, 30.0)
            yaw_target = clamp(-side_speed * 3.8 - yaw_vel * 0.18 + math.cos(t * 1.3) * 1.6, -26.0, 26.0)
            prev_pitch, prev_yaw = self.pitch[:], self.yaw[:]
            for i in range(4):
                stiffness = 48.0 - i * 6.0
                damping = 2.0 * math.sqrt(stiffness) * 0.78
                tp = pitch_target * 0.62 if i == 0 else prev_pitch[i - 1] * 0.82 + pitch_target * 0.22
                ty = yaw_target * 0.62 if i == 0 else prev_yaw[i - 1] * 0.82 + yaw_target * 0.22
                for positions, velocities, target in ((self.pitch, self.vpitch, tp), (self.yaw, self.vyaw, ty)):
                    velocities[i] += ((target - positions[i]) * stiffness - velocities[i] * damping) * h
                    candidate = positions[i] + velocities[i] * h
                    positions[i] = clamp(candidate, -32.0, 32.0)
                    if candidate != positions[i]:
                        velocities[i] = 0.0

    def apply(self, pose):
        pose["Ponytail_1"] = (self.pitch[0] * 0.45, self.yaw[0] * 0.45, 0.0)
        pose["Ponytail_2"] = (self.pitch[1] * 0.65, self.yaw[1] * 0.65, 0.0)
        pose["Ponytail_3"] = (self.pitch[2] * 0.75, self.yaw[2] * 0.75, 0.0)
        pose["Ponytail_4"] = (self.pitch[3] * 0.85, self.yaw[3] * 0.85, 0.0)


class Animator:
    """Per-fighter animation state evaluator with smooth pose crossfading and dynamic ponytail."""

    def __init__(self):
        self.ponytail = PonytailDynamics()
        self.cloth_pitch = self.cloth_roll = 0.0
        self.cloth_vpitch = self.cloth_vroll = 0.0
        self.walk_phase = 0.0
        self.current_pose = dict(BATTLE_IDLE_A)
        self.current_offset = (0.0, -0.05, 0.0)

    def evaluate(self, dt, time_now, state, state_norm, move_speed, side_speed, vy, yaw_vel, title_mode=False):
        if title_mode:
            b = 0.5 + 0.5 * math.sin(time_now * 1.75)
            target_pose = blend_poses(TITLE_POSE_A, TITLE_POSE_B, b)
            target_off = (0.0, -0.02 + math.sin(time_now * 1.75) * 0.008, 0.0)
            blend_rate = 9.0
        elif state in ANIM_TRACKS:
            target_pose, target_off = sample_track(state, state_norm)
            blend_rate = 24.0
        elif state == "walk":
            self.walk_phase += max(0.0, dt) * clamp(abs(move_speed) * 4.2 + abs(side_speed) * 2.2, 2.0, 12.0)
            w = 0.5 + 0.5 * math.sin(self.walk_phase)
            target_pose = blend_poses(WALK_FWD_1, WALK_FWD_2, w)
            target_off = (math.sin(self.walk_phase) * 0.008, -0.06 + (1.0 - math.cos(self.walk_phase * 2.0)) * 0.010, 0.0)
            blend_rate = 14.0
        elif state == "dash":
            target_pose = DASH_POSE
            target_off = (0.0, -0.10, 0.0)
            blend_rate = 18.0
        elif state == "jump":
            target_pose = JUMP_POSE
            target_off = (0.0, 0.0, 0.0)
            blend_rate = 14.0
        elif state == "guard":
            target_pose = GUARD_POSE
            target_off = (0.0, -0.09, 0.0)
            blend_rate = 20.0
        elif state == "parry":
            target_pose = PARRY_FLASH_POSE
            target_off = (0.0, -0.06, 0.0)
            blend_rate = 28.0
        elif state == "hitstun":
            target_pose = HITSTUN_POSE
            target_off = (0.0, -0.06, -0.05)
            blend_rate = 22.0
        elif state == "guard_crush":
            target_pose = GUARD_CRUSH_POSE
            target_off = (0.0, -0.08, -0.06)
            blend_rate = 18.0
        elif state == "launched":
            target_pose = LAUNCHED_POSE
            target_off = (0.0, 0.0, 0.0)
            blend_rate = 16.0
        elif state in ("knockdown", "ko"):
            target_pose = KNOCKDOWN_POSE
            target_off = (0.0, -0.78, 0.0)
            blend_rate = 10.0
        elif state == "victory":
            b = 0.5 + 0.5 * math.sin(time_now * 2.1)
            target_pose = blend_poses(VICTORY_POSE, TITLE_POSE_A, b * 0.20)
            target_off = (0.0, -0.02, 0.0)
            blend_rate = 8.0
        else:
            b = 0.5 + 0.5 * math.sin(time_now * 2.8)
            target_pose = blend_poses(BATTLE_IDLE_A, BATTLE_IDLE_B, b)
            target_off = (0.0, -0.05 + b * 0.012, 0.0)
            blend_rate = 12.0

        alpha = -math.expm1(-max(0.0, dt) * blend_rate)
        # Track interpolation stays unwrapped, preserving intentional full turns.
        # Only state crossfades choose the nearest equivalent joint angle.
        self.current_pose = blend_poses(self.current_pose, target_pose, alpha, shortest=True)
        self.current_offset = (
            lerp(self.current_offset[0], target_off[0], alpha),
            lerp(self.current_offset[1], target_off[1], alpha),
            lerp(self.current_offset[2], target_off[2], alpha),
        )

        self.ponytail.update(dt, move_speed, side_speed, vy, yaw_vel, time_now)
        out_pose = dict(self.current_pose)
        self.ponytail.apply(out_pose)
        # Soft waist-anchored secondary motion shared by both LODs/renderers.
        cloth_dt = clamp(dt, 0.0, 0.1)
        steps = max(1, int(math.ceil(cloth_dt * 120.0)))
        h = cloth_dt / steps
        target_pitch = clamp(-move_speed * 1.5 + vy * 0.6, -7.0, 7.0)
        target_roll = clamp(side_speed * 1.4 + yaw_vel * 0.06, -6.0, 6.0)
        for _ in range(steps):
            self.cloth_vpitch += ((target_pitch - self.cloth_pitch) * 64.0 - self.cloth_vpitch * 13.0) * h
            self.cloth_vroll += ((target_roll - self.cloth_roll) * 64.0 - self.cloth_vroll * 13.0) * h
            self.cloth_pitch = clamp(self.cloth_pitch + self.cloth_vpitch * h, -8.0, 8.0)
            self.cloth_roll = clamp(self.cloth_roll + self.cloth_vroll * h, -7.0, 7.0)
        out_pose["Skirt_Flow"] = (self.cloth_pitch, 0.0, self.cloth_roll)
        # Respect the contributor-authored 35-bone rig and its original weights.
        # Small pose-aware lift provides clearance; this is not cloth collision.
        left_leg = out_pose.get("L_UpperLeg", NEUTRAL_ZERO)[0]
        right_leg = out_pose.get("R_UpperLeg", NEUTRAL_ZERO)[0]
        front_l = clamp(-left_leg * 0.24, 0.0, 14.0)
        front_r = clamp(-right_leg * 0.24, 0.0, 14.0)
        back_l = clamp(left_leg * 0.20, 0.0, 10.0)
        back_r = clamp(right_leg * 0.20, 0.0, 10.0)
        for name, lift in (("Skirt_F", -max(front_l, front_r)), ("Skirt_FL", -front_l),
                           ("Skirt_FR", -front_r), ("Skirt_B", max(back_l, back_r)),
                           ("Skirt_BL", back_l), ("Skirt_BR", back_r)):
            out_pose[name] = (self.cloth_pitch + lift, 0.0, self.cloth_roll * 0.75)
        for name in ("Hair_L", "Hair_R"):
            out_pose[name] = (self.ponytail.pitch[0] * 0.12, self.ponytail.yaw[0] * 0.12, 0.0)
        out_pose["Ribbon_L"] = (self.cloth_pitch * 0.8, self.cloth_roll * 0.6, 0.0)
        out_pose["Ribbon_R"] = (self.cloth_pitch * 0.7, self.cloth_roll * 0.5, 0.0)
        return out_pose, self.current_offset
