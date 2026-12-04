"""Anatomically & Physically Grounded 3D Martial Arts Animation Library for Mireille (v0.00.0.5)
(Soulcalibur / Samurai Shodown / DMC4 / Bayonetta / Heavy Rain / Uncharted 2 kinematic polish).

Features:
  - Distributed spinal coil & counter-rotation across Hips -> Spine -> Spine1 -> Spine2 -> Neck -> Head
  - Anatomical scapular elevation/protraction on L_Clavicle / R_Clavicle synced with overhead & cross-body arcs
  - Grounded foot/ankle counter-flexion matched to knee bends so chunky-heeled boots plant cleanly on flagstones
  - 4-way directional locomotion (Forward Stalk, Guarded Retreat, Left/Right 8-Way Sidestep) + Air Rise/Fall + Landing Compression
  - C2-continuous quintic kinetic track easing preserving exact authored keyframe endpoints & 360-degree spins
  - Frame-rate-independent 120 Hz ponytail chain + 6-panel thigh-collision skirt, cheek locks & back corset ribbons
"""
import math
from engine.math3d import clamp, lerp
from engine.physics import ClothAndHairSolver

NEUTRAL_ZERO = (0.0, 0.0, 0.0)


def smootherstep(t):
    """C2-continuous quintic Hermite curve (zero jerk at keyframes, organic martial acceleration)."""
    t = clamp(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


# ==============================================================================
# POISED STANCES & LOCOMOTION (ANATOMICALLY GROUNDED WITH CLAVICLE & ANKLE RIGS)
# ==============================================================================

# Athletic low-guard greatsword battle stance (Carillon poised diagonally low & out to right flank, face unobstructed!)
BATTLE_IDLE_A = {
    "Hips": (5.0, -28.0, 2.0),
    "Spine": (4.0, 11.0, -1.5),
    "Spine1": (4.0, 11.0, -1.5),
    "Spine2": (3.0, 9.0, 0.0),
    "Neck": (-4.0, -4.0, 0.5),
    "Head": (-5.0, -5.0, 2.0),
    "L_Clavicle": (2.0, -7.0, -5.0),
    "L_UpperArm": (14.0, -40.0, -45.0),
    "L_LowerArm": (0.0, -64.0, 24.0),
    "L_Hand": (4.0, -8.0, 10.0),
    "R_Clavicle": (2.0, 8.0, 6.0),
    "R_UpperArm": (14.0, -10.0, 50.0),
    "R_LowerArm": (0.0, 44.0, -24.0),
    "R_Hand": (20.0, -16.0, -12.0),
    "L_UpperLeg": (-22.0, 14.0, 10.0),
    "L_LowerLeg": (28.0, 0.0, 0.0),
    "L_Foot": (-6.0, 0.0, -4.0),
    "R_UpperLeg": (18.0, -14.0, -12.0),
    "R_LowerLeg": (22.0, 0.0, 0.0),
    "R_Foot": (-14.0, 0.0, 5.0),
}

BATTLE_IDLE_B = {
    "Hips": (6.5, -26.0, 1.5),
    "Spine": (5.5, 10.0, -1.0),
    "Spine1": (5.0, 10.0, -1.5),
    "Spine2": (4.0, 8.5, 0.0),
    "Neck": (-4.5, -4.0, 0.5),
    "Head": (-6.0, -5.0, 2.8),
    "L_Clavicle": (3.0, -7.0, -6.5),
    "L_UpperArm": (15.5, -43.0, -42.0),
    "L_LowerArm": (0.0, -68.0, 27.0),
    "L_Hand": (5.0, -10.0, 12.0),
    "R_Clavicle": (3.0, 8.5, 7.5),
    "R_UpperArm": (15.5, -13.0, 47.0),
    "R_LowerArm": (0.0, 47.0, -26.0),
    "R_Hand": (23.0, -18.0, -13.5),
    "L_UpperLeg": (-25.0, 14.0, 10.0),
    "L_LowerLeg": (33.0, 0.0, 0.0),
    "L_Foot": (-8.0, 0.0, -4.0),
    "R_UpperLeg": (20.0, -14.0, -12.0),
    "R_LowerLeg": (25.0, 0.0, 0.0),
    "R_Foot": (-15.5, 0.0, 5.0),
}

# Aristocratic gothic contrapposto Title Pose (Soulcalibur / Castlevania / Heavy Rain elegance; full Carillon framed!)
TITLE_POSE_A = {
    "Hips": (2.0, -19.0, 4.5),
    "Spine": (1.5, 7.5, -4.0),
    "Spine1": (2.0, 9.0, -2.5),
    "Spine2": (1.5, 7.5, -0.5),
    "Neck": (-2.0, -3.5, 1.2),
    "Head": (-3.0, -5.5, 3.8),
    "L_Clavicle": (1.0, -4.0, -5.5),
    "L_UpperArm": (6.0, -14.0, -52.0),
    "L_LowerArm": (0.0, -62.0, -24.0),
    "L_Hand": (2.0, 12.0, -16.0),
    "R_Clavicle": (1.5, 6.0, 6.5),
    "R_UpperArm": (8.0, -22.0, 48.0),
    "R_LowerArm": (0.0, 38.0, -18.0),
    "R_Hand": (16.0, -46.0, -16.0),
    "L_UpperLeg": (-11.0, 16.0, 12.0),
    "L_LowerLeg": (14.0, 0.0, 0.0),
    "L_Foot": (-3.0, 0.0, -5.0),
    "R_UpperLeg": (9.0, -14.0, -10.0),
    "R_LowerLeg": (12.0, 0.0, 0.0),
    "R_Foot": (-5.0, 0.0, 4.0),
}

TITLE_POSE_B = {
    "Hips": (3.0, -17.5, 5.2),
    "Spine": (2.5, 6.5, -4.2),
    "Spine1": (2.8, 8.2, -2.5),
    "Spine2": (2.5, 6.8, -0.5),
    "Neck": (-2.8, -3.5, 1.8),
    "Head": (-3.8, -4.8, 4.6),
    "L_Clavicle": (1.8, -4.5, -7.2),
    "L_UpperArm": (7.5, -17.5, -49.5),
    "L_LowerArm": (0.0, -65.0, -22.0),
    "L_Hand": (3.0, 14.0, -15.0),
    "R_Clavicle": (2.0, 6.5, 8.2),
    "R_UpperArm": (9.5, -24.5, 45.5),
    "R_LowerArm": (0.0, 41.5, -19.5),
    "R_Hand": (18.5, -44.0, -17.5),
    "L_UpperLeg": (-13.0, 16.0, 12.0),
    "L_LowerLeg": (17.0, 0.0, 0.0),
    "L_Foot": (-4.0, 0.0, -5.0),
    "R_UpperLeg": (11.0, -14.0, -10.0),
    "R_LowerLeg": (14.0, 0.0, 0.0),
    "R_Foot": (-6.0, 0.0, 4.0),
}

# Forward predatory stalking walk/run stride (counter-rotating pelvis & shoulders, realistic heel-to-toe roll!)
WALK_FWD_1 = {
    "Hips": (10.0, -14.0, 3.0),
    "Spine": (7.0, 8.0, -2.0),
    "Spine1": (5.0, 8.0, -1.5),
    "Spine2": (4.0, 6.0, 0.0),
    "Neck": (-5.0, -3.0, 0.0),
    "Head": (-9.0, -6.0, 1.0),
    "L_Clavicle": (2.0, -10.0, -5.0),
    "L_UpperArm": (16.0, -44.0, -44.0),
    "L_LowerArm": (0.0, -58.0, 18.0),
    "L_Hand": (4.0, -8.0, 10.0),
    "R_Clavicle": (2.0, 10.0, 6.0),
    "R_UpperArm": (18.0, -18.0, 52.0),
    "R_LowerArm": (0.0, 38.0, -18.0),
    "R_Hand": (26.0, -22.0, -10.0),
    "L_UpperLeg": (-36.0, 6.0, 6.0),
    "L_LowerLeg": (24.0, 0.0, 0.0),
    "L_Foot": (10.0, 0.0, -3.0),
    "R_UpperLeg": (30.0, -6.0, -6.0),
    "R_LowerLeg": (40.0, 0.0, 0.0),
    "R_Foot": (-18.0, 0.0, 3.0),
}

WALK_FWD_2 = {
    "Hips": (10.0, 14.0, -3.0),
    "Spine": (7.0, -8.0, 2.0),
    "Spine1": (5.0, -6.0, 1.5),
    "Spine2": (4.0, -5.0, 0.0),
    "Neck": (-5.0, 3.0, 0.0),
    "Head": (-9.0, 6.0, -1.0),
    "L_Clavicle": (2.0, 6.0, -6.0),
    "L_UpperArm": (12.0, -18.0, -52.0),
    "L_LowerArm": (0.0, -46.0, 16.0),
    "L_Hand": (4.0, -6.0, 10.0),
    "R_Clavicle": (2.0, 4.0, 6.0),
    "R_UpperArm": (16.0, -6.0, 50.0),
    "R_LowerArm": (0.0, 46.0, -22.0),
    "R_Hand": (22.0, -18.0, -10.0),
    "L_UpperLeg": (28.0, 6.0, 6.0),
    "L_LowerLeg": (42.0, 0.0, 0.0),
    "L_Foot": (-18.0, 0.0, -3.0),
    "R_UpperLeg": (-34.0, -6.0, -6.0),
    "R_LowerLeg": (24.0, 0.0, 0.0),
    "R_Foot": (10.0, 0.0, 3.0),
}

# Guarded martial backward retreat (keeps blade poised forward while stepping cleanly back!)
WALK_BACK_1 = {
    "Hips": (2.0, -24.0, 2.0),
    "Spine": (3.0, 10.0, -1.0),
    "Spine1": (3.0, 10.0, -1.0),
    "Spine2": (2.0, 8.0, 0.0),
    "Neck": (-3.0, -4.0, 0.0),
    "Head": (-4.0, -4.0, 1.5),
    "L_Clavicle": (2.0, -8.0, -5.0),
    "L_UpperArm": (12.0, -48.0, -42.0),
    "L_LowerArm": (0.0, -70.0, 26.0),
    "R_Clavicle": (2.0, 10.0, 6.0),
    "R_UpperArm": (10.0, 8.0, 46.0),
    "R_LowerArm": (0.0, 52.0, -26.0),
    "R_Hand": (12.0, -12.0, -14.0),
    "L_UpperLeg": (-26.0, 12.0, 10.0),
    "L_LowerLeg": (34.0, 0.0, 0.0),
    "L_Foot": (-8.0, 0.0, -4.0),
    "R_UpperLeg": (26.0, -12.0, -10.0),
    "R_LowerLeg": (20.0, 0.0, 0.0),
    "R_Foot": (-10.0, 0.0, 4.0),
}

WALK_BACK_2 = {
    "Hips": (3.0, -18.0, -2.0),
    "Spine": (3.0, 8.0, 1.0),
    "Spine1": (3.0, 8.0, 1.0),
    "Spine2": (2.0, 6.0, 0.0),
    "Neck": (-3.0, -3.0, 0.0),
    "Head": (-4.0, -3.0, -1.0),
    "L_Clavicle": (2.0, -6.0, -5.0),
    "L_UpperArm": (14.0, -42.0, -44.0),
    "L_LowerArm": (0.0, -64.0, 24.0),
    "R_Clavicle": (2.0, 8.0, 6.0),
    "R_UpperArm": (12.0, 2.0, 48.0),
    "R_LowerArm": (0.0, 48.0, -24.0),
    "R_Hand": (16.0, -14.0, -12.0),
    "L_UpperLeg": (-10.0, 12.0, 10.0),
    "L_LowerLeg": (22.0, 0.0, 0.0),
    "L_Foot": (-10.0, 0.0, -4.0),
    "R_UpperLeg": (-18.0, -12.0, -10.0),
    "R_LowerLeg": (36.0, 0.0, 0.0),
    "R_Foot": (-8.0, 0.0, 4.0),
}

# Soulcalibur 8-Way Run Lateral Sidesteps (banked torso into circular flank!)
SIDESTEP_L_1 = {
    **BATTLE_IDLE_A,
    "Hips": (10.0, -18.0, 10.0),
    "Spine": (6.0, 8.0, -6.0),
    "Spine1": (4.0, 8.0, -4.0),
    "Head": (-8.0, -10.0, -2.0),
    "L_UpperLeg": (-26.0, 16.0, 24.0),
    "L_LowerLeg": (36.0, 0.0, 0.0),
    "L_Foot": (-8.0, 0.0, -12.0),
    "R_UpperLeg": (14.0, -10.0, -4.0),
    "R_LowerLeg": (28.0, 0.0, 0.0),
    "R_Foot": (-12.0, 0.0, 2.0),
}

SIDESTEP_L_2 = {
    **BATTLE_IDLE_A,
    "Hips": (12.0, -24.0, 6.0),
    "Spine": (6.0, 12.0, -4.0),
    "Spine1": (5.0, 10.0, -2.0),
    "Head": (-8.0, -12.0, 0.0),
    "L_UpperLeg": (-16.0, 10.0, 8.0),
    "L_LowerLeg": (24.0, 0.0, 0.0),
    "L_Foot": (-6.0, 0.0, -4.0),
    "R_UpperLeg": (-22.0, -14.0, -18.0),
    "R_LowerLeg": (42.0, 0.0, 0.0),
    "R_Foot": (-10.0, 0.0, 10.0),
}

SIDESTEP_R_1 = {
    **BATTLE_IDLE_A,
    "Hips": (10.0, -34.0, -10.0),
    "Spine": (6.0, 14.0, 6.0),
    "Spine1": (5.0, 12.0, 4.0),
    "Head": (-8.0, -4.0, 3.0),
    "L_UpperLeg": (-18.0, 10.0, 4.0),
    "L_LowerLeg": (30.0, 0.0, 0.0),
    "L_Foot": (-8.0, 0.0, -2.0),
    "R_UpperLeg": (-10.0, -18.0, -26.0),
    "R_LowerLeg": (36.0, 0.0, 0.0),
    "R_Foot": (-12.0, 0.0, 12.0),
}

SIDESTEP_R_2 = {
    **BATTLE_IDLE_A,
    "Hips": (12.0, -26.0, -6.0),
    "Spine": (6.0, 10.0, 4.0),
    "Spine1": (5.0, 10.0, 2.0),
    "Head": (-8.0, -6.0, 2.0),
    "L_UpperLeg": (-28.0, 14.0, 18.0),
    "L_LowerLeg": (42.0, 0.0, 0.0),
    "L_Foot": (-10.0, 0.0, -8.0),
    "R_UpperLeg": (18.0, -12.0, -8.0),
    "R_LowerLeg": (26.0, 0.0, 0.0),
    "R_Foot": (-12.0, 0.0, 4.0),
}

DASH_POSE = {
    "Hips": (22.0, -18.0, 0.0),
    "Spine": (14.0, 10.0, 0.0),
    "Spine1": (12.0, 10.0, 0.0),
    "Spine2": (8.0, 6.0, 0.0),
    "Neck": (-12.0, -4.0, 0.0),
    "Head": (-18.0, -4.0, 0.0),
    "L_Clavicle": (4.0, -14.0, -6.0),
    "L_UpperArm": (18.0, -56.0, -36.0),
    "L_LowerArm": (0.0, -54.0, 16.0),
    "L_Hand": (4.0, -10.0, 10.0),
    "R_Clavicle": (4.0, 14.0, 8.0),
    "R_UpperArm": (22.0, -38.0, 50.0),
    "R_LowerArm": (0.0, 28.0, -12.0),
    "R_Hand": (36.0, -28.0, -8.0),
    "L_UpperLeg": (-46.0, 8.0, 8.0),
    "L_LowerLeg": (52.0, 0.0, 0.0),
    "L_Foot": (6.0, 0.0, -4.0),
    "R_UpperLeg": (38.0, -8.0, -8.0),
    "R_LowerLeg": (34.0, 0.0, 0.0),
    "R_Foot": (-22.0, 0.0, 4.0),
}

# Distinct Jump Rise (athletic launch extension) vs Jump Fall (blade-ready tucked descent)
JUMP_POSE = {
    "Hips": (6.0, -18.0, 0.0),
    "Spine": (5.0, 10.0, 0.0),
    "Spine1": (5.0, 10.0, 0.0),
    "Spine2": (4.0, 6.0, 0.0),
    "Neck": (-4.0, -4.0, 0.0),
    "Head": (-6.0, -4.0, 0.0),
    "L_Clavicle": (-4.0, -6.0, 8.0),
    "L_UpperArm": (10.0, -32.0, -26.0),
    "L_LowerArm": (0.0, -52.0, 24.0),
    "R_Clavicle": (-6.0, 6.0, -10.0),
    "R_UpperArm": (-12.0, -12.0, 28.0),
    "R_LowerArm": (0.0, 44.0, -26.0),
    "R_Hand": (28.0, -24.0, -10.0),
    "L_UpperLeg": (-58.0, 8.0, 12.0),
    "L_LowerLeg": (84.0, 0.0, 0.0),
    "L_Foot": (24.0, 0.0, 0.0),
    "R_UpperLeg": (-18.0, -8.0, -10.0),
    "R_LowerLeg": (42.0, 0.0, 0.0),
    "R_Foot": (22.0, 0.0, 0.0),
}

JUMP_FALL_POSE = {
    "Hips": (12.0, -22.0, 2.0),
    "Spine": (8.0, 12.0, -1.0),
    "Spine1": (6.0, 10.0, -1.0),
    "Spine2": (4.0, 8.0, 0.0),
    "Neck": (-6.0, -4.0, 0.0),
    "Head": (-10.0, -4.0, 2.0),
    "L_Clavicle": (-6.0, -8.0, 12.0),
    "L_UpperArm": (6.0, -26.0, -16.0),
    "L_LowerArm": (0.0, -46.0, 22.0),
    "R_Clavicle": (-4.0, 8.0, -8.0),
    "R_UpperArm": (-4.0, -18.0, 36.0),
    "R_LowerArm": (0.0, 38.0, -22.0),
    "R_Hand": (22.0, -20.0, -12.0),
    "L_UpperLeg": (-42.0, 10.0, 12.0),
    "L_LowerLeg": (58.0, 0.0, 0.0),
    "L_Foot": (12.0, 0.0, -4.0),
    "R_UpperLeg": (8.0, -10.0, -10.0),
    "R_LowerLeg": (34.0, 0.0, 0.0),
    "R_Foot": (10.0, 0.0, 4.0),
}

# Crisp diagonal Soulcalibur / Samurai Shodown blade Guard (blade braced cleanly across torso!)
GUARD_POSE = {
    "Hips": (12.0, -24.0, 0.0),
    "Spine": (8.0, 14.0, 0.0),
    "Spine1": (6.0, 12.0, 0.0),
    "Spine2": (4.0, 8.0, 0.0),
    "Neck": (-6.0, -4.0, 0.0),
    "Head": (-10.0, -6.0, 0.0),
    "L_Clavicle": (4.0, -12.0, -4.0),
    "L_UpperArm": (12.0, -56.0, -38.0),
    "L_LowerArm": (0.0, -76.0, 32.0),
    "L_Hand": (4.0, -10.0, 14.0),
    "R_Clavicle": (4.0, 14.0, 4.0),
    "R_UpperArm": (6.0, 48.0, 34.0),
    "R_LowerArm": (0.0, 62.0, -34.0),
    "R_Hand": (-28.0, 48.0, 42.0),
    "L_UpperLeg": (-32.0, 12.0, 12.0),
    "L_LowerLeg": (42.0, 0.0, 0.0),
    "L_Foot": (-10.0, 0.0, -5.0),
    "R_UpperLeg": (24.0, -12.0, -12.0),
    "R_LowerLeg": (34.0, 0.0, 0.0),
    "R_Foot": (-16.0, 0.0, 5.0),
}

# Iron Repel (Guard Impact Parry) — crisp outward deflection sweep!
PARRY_FLASH_POSE = {
    "Hips": (6.0, 26.0, 0.0),
    "Spine": (4.0, 16.0, 0.0),
    "Spine1": (2.0, 14.0, 0.0),
    "Spine2": (2.0, 10.0, 0.0),
    "Neck": (-2.0, -14.0, 0.0),
    "Head": (-4.0, -24.0, 0.0),
    "L_Clavicle": (0.0, -10.0, -4.0),
    "L_UpperArm": (8.0, -22.0, -34.0),
    "L_LowerArm": (0.0, -38.0, 16.0),
    "R_Clavicle": (-4.0, 10.0, -6.0),
    "R_UpperArm": (0.0, 18.0, 24.0),
    "R_LowerArm": (0.0, 28.0, -18.0),
    "R_Hand": (12.0, -36.0, 25.0),
    "L_UpperLeg": (-26.0, 12.0, 14.0),
    "L_LowerLeg": (32.0, 0.0, 0.0),
    "L_Foot": (-6.0, 0.0, -5.0),
    "R_UpperLeg": (18.0, -12.0, -14.0),
    "R_LowerLeg": (24.0, 0.0, 0.0),
    "R_Foot": (-12.0, 0.0, 5.0),
}

# Hitstun / Guard Crush / Launch / Knockdown — natural anatomical recoil & gravity-dropped greatsword
HITSTUN_POSE = {
    "Hips": (-14.0, -10.0, -5.0),
    "Spine": (-11.0, -6.0, -3.0),
    "Spine1": (-10.0, -6.0, 0.0),
    "Spine2": (-6.0, -4.0, 0.0),
    "Neck": (-8.0, 6.0, -3.0),
    "Head": (-14.0, 10.0, -5.0),
    "L_Clavicle": (-4.0, -8.0, 6.0),
    "L_UpperArm": (-6.0, -18.0, -40.0),
    "L_LowerArm": (0.0, -36.0, 20.0),
    "R_Clavicle": (-4.0, -6.0, -6.0),
    "R_UpperArm": (4.0, -24.0, 52.0),
    "R_LowerArm": (0.0, 26.0, -14.0),
    "R_Hand": (54.0, -32.0, -14.0),
    "L_UpperLeg": (-18.0, 10.0, 10.0),
    "L_LowerLeg": (28.0, 0.0, 0.0),
    "L_Foot": (-8.0, 0.0, -4.0),
    "R_UpperLeg": (12.0, -10.0, -10.0),
    "R_LowerLeg": (24.0, 0.0, 0.0),
    "R_Foot": (-10.0, 0.0, 4.0),
}

GUARD_CRUSH_POSE = {
    "Hips": (-18.0, 24.0, 6.0),
    "Spine": (-14.0, 12.0, 5.0),
    "Spine1": (-12.0, 10.0, 0.0),
    "Spine2": (-8.0, 6.0, 0.0),
    "Neck": (-8.0, -8.0, 4.0),
    "Head": (-16.0, -14.0, 6.0),
    "L_Clavicle": (-4.0, 6.0, 8.0),
    "L_UpperArm": (-8.0, 10.0, -28.0),
    "L_LowerArm": (0.0, -28.0, 16.0),
    "R_Clavicle": (-4.0, -10.0, -8.0),
    "R_UpperArm": (6.0, -38.0, 44.0),
    "R_LowerArm": (0.0, 22.0, -12.0),
    "R_Hand": (62.0, -38.0, -18.0),
    "L_UpperLeg": (-22.0, 14.0, 14.0),
    "L_LowerLeg": (34.0, 0.0, 0.0),
    "L_Foot": (-10.0, 0.0, -5.0),
    "R_UpperLeg": (16.0, -14.0, -14.0),
    "R_LowerLeg": (28.0, 0.0, 0.0),
    "R_Foot": (-12.0, 0.0, 5.0),
}

LAUNCHED_POSE = {
    "Hips": (-34.0, 0.0, 8.0),
    "Spine": (-14.0, 0.0, 0.0),
    "Spine1": (-10.0, 0.0, 0.0),
    "Spine2": (-6.0, 0.0, 0.0),
    "Neck": (-8.0, 0.0, 4.0),
    "Head": (-14.0, 0.0, 8.0),
    "L_Clavicle": (-6.0, -6.0, 10.0),
    "L_UpperArm": (-12.0, -14.0, -22.0),
    "L_LowerArm": (0.0, -34.0, 15.0),
    "R_Clavicle": (-6.0, -6.0, -10.0),
    "R_UpperArm": (8.0, -26.0, 36.0),
    "R_LowerArm": (0.0, 26.0, -14.0),
    "R_Hand": (66.0, -36.0, -12.0),
    "L_UpperLeg": (-38.0, 10.0, 16.0),
    "L_LowerLeg": (62.0, 0.0, 0.0),
    "L_Foot": (22.0, 0.0, 0.0),
    "R_UpperLeg": (12.0, -10.0, -16.0),
    "R_LowerLeg": (42.0, 0.0, 0.0),
    "R_Foot": (18.0, 0.0, 0.0),
}

# Tuck of the tech roll (ukemi): chin in, knees to chest, arms wrapped; the whole body spins around the hips in CharacterAnimator
TECH_ROLL_POSE = {
    "Hips": (0.0, 0.0, 0.0),
    "Spine": (38.0, 0.0, 0.0), "Spine1": (26.0, 0.0, 0.0), "Spine2": (14.0, 0.0, 0.0),
    "Neck": (24.0, 0.0, 0.0), "Head": (20.0, 0.0, 0.0),
    "L_Clavicle": (0.0, 6.0, 10.0), "R_Clavicle": (0.0, -6.0, -10.0),
    "L_UpperArm": (-58.0, 18.0, -22.0), "R_UpperArm": (-58.0, -18.0, 22.0),
    "L_LowerArm": (0.0, 96.0, 0.0), "R_LowerArm": (0.0, -96.0, 0.0),
    "L_UpperLeg": (-112.0, 0.0, 6.0), "R_UpperLeg": (-112.0, 0.0, -6.0),
    "L_LowerLeg": (128.0, 0.0, 0.0), "R_LowerLeg": (128.0, 0.0, 0.0),
    "L_Foot": (24.0, 0.0, 0.0), "R_Foot": (24.0, 0.0, 0.0),
}

KNOCKDOWN_POSE = {
    "Hips": (-84.0, 0.0, 4.0),
    "Spine": (-4.0, 0.0, 0.0),
    "Spine1": (-2.0, 0.0, 0.0),
    "Neck": (6.0, 6.0, 0.0),
    "Head": (12.0, 16.0, 0.0),
    "L_Clavicle": (0.0, -4.0, -4.0),
    "L_UpperArm": (0.0, -12.0, -46.0),
    "L_LowerArm": (0.0, -24.0, 0.0),
    "R_Clavicle": (0.0, 4.0, 4.0),
    "R_UpperArm": (0.0, -18.0, 52.0),
    "R_LowerArm": (0.0, 22.0, 0.0),
    "R_Hand": (78.0, -24.0, 0.0),
    "L_UpperLeg": (-10.0, 10.0, 12.0),
    "L_LowerLeg": (18.0, 0.0, 0.0),
    "L_Foot": (12.0, 0.0, 0.0),
    "R_UpperLeg": (-4.0, -10.0, -10.0),
    "R_LowerLeg": (12.0, 0.0, 0.0),
    "R_Foot": (14.0, 0.0, 0.0),
}

# Victory Pose (Poised gothic swordswoman salute — Carillon angled out & proud, regal posture!)
VICTORY_POSE = {
    "Hips": (-2.0, 18.0, -3.5),
    "Spine": (-2.5, -9.0, 3.0),
    "Spine1": (-2.5, -9.0, 2.0),
    "Spine2": (-1.5, -6.0, 0.5),
    "Neck": (1.0, 4.0, -2.0),
    "Head": (2.0, 8.0, -4.5),
    "L_Clavicle": (1.0, -4.0, -6.0),
    "L_UpperArm": (8.0, -16.0, -56.0),
    "L_LowerArm": (0.0, -66.0, -20.0),
    "L_Hand": (0.0, 8.0, -20.0),
    "R_Clavicle": (-4.0, 6.0, -6.0),
    "R_UpperArm": (-6.0, -18.0, 26.0),
    "R_LowerArm": (0.0, 32.0, -22.0),
    "R_Hand": (-8.0, -44.0, -18.0),
    "L_UpperLeg": (-8.0, 14.0, 12.0),
    "L_LowerLeg": (12.0, 0.0, 0.0),
    "L_Foot": (-4.0, 0.0, -5.0),
    "R_UpperLeg": (10.0, -14.0, -10.0),
    "R_LowerLeg": (10.0, 0.0, 0.0),
    "R_Foot": (-4.0, 0.0, 4.0),
}


# ==============================================================================
# ATTACK KEYFRAME TRACKS: list of (normalized_t in [0..1], pose_dict, root_offset_xyz)
# Anatomically grounded: full clavicle articulation, spinal coil, martial spotting & planted ankles!
# ==============================================================================

ANIM_TRACKS = {
    # J1: THORN CUT — Fast crisp horizontal right-to-left hip-driven slash
    "light_1": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
        (0.24, {
            "Hips": (8.0, -50.0, 2.0),
            "Spine": (7.0, -15.0, -1.0),
            "Spine1": (6.0, -16.0, -1.0),
            "Spine2": (4.0, -12.0, 0.0),
            "Neck": (-3.0, 18.0, 0.0),
            "Head": (-5.0, 42.0, 1.0),
            "L_Clavicle": (2.0, -12.0, -4.0),
            "L_UpperArm": (10.0, -54.0, -42.0),
            "L_LowerArm": (0.0, -52.0, 16.0),
            "L_Hand": (4.0, -10.0, 10.0),
            "R_Clavicle": (-4.0, -14.0, -6.0),
            "R_UpperArm": (6.0, -44.0, 24.0),
            "R_LowerArm": (0.0, 28.0, -10.0),
            "R_Hand": (8.0, -14.0, -64.0),
            "L_UpperLeg": (-28.0, 16.0, 12.0),
            "L_LowerLeg": (34.0, 0.0, 0.0),
            "L_Foot": (-6.0, 0.0, -5.0),
            "R_UpperLeg": (24.0, -16.0, -12.0),
            "R_LowerLeg": (28.0, 0.0, 0.0),
            "R_Foot": (-14.0, 0.0, 5.0),
        }, (0.0, -0.07, 0.0)),
        (0.50, {
            "Hips": (12.0, 46.0, -3.0),
            "Spine": (9.0, 20.0, 2.0),
            "Spine1": (8.0, 22.0, 1.0),
            "Spine2": (5.0, 14.0, 0.0),
            "Neck": (-4.0, -18.0, 0.0),
            "Head": (-8.0, -48.0, -2.0),
            "L_Clavicle": (2.0, 10.0, -6.0),
            "L_UpperArm": (14.0, 14.0, -54.0),
            "L_LowerArm": (0.0, -38.0, 12.0),
            "L_Hand": (2.0, -6.0, 8.0),
            "R_Clavicle": (4.0, 18.0, -4.0),
            "R_UpperArm": (8.0, 84.0, 18.0),
            "R_LowerArm": (0.0, 34.0, -10.0),
            "R_Hand": (6.0, 18.0, -78.0),
            "L_UpperLeg": (-36.0, 12.0, 14.0),
            "L_LowerLeg": (42.0, 0.0, 0.0),
            "L_Foot": (-8.0, 0.0, -6.0),
            "R_UpperLeg": (26.0, -12.0, -12.0),
            "R_LowerLeg": (30.0, 0.0, 0.0),
            "R_Foot": (-16.0, 0.0, 5.0),
        }, (0.0, -0.09, 0.14)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # J2: IRON REAP — Flowing left-to-right reverse backhand cut with full scapular follow-through
    "light_2": [
        (0.00, {
            "Hips": (12.0, 48.0, -2.0),
            "Spine": (9.0, 20.0, 1.0),
            "Spine1": (8.0, 20.0, 1.0),
            "Spine2": (5.0, 14.0, 0.0),
            "Neck": (-4.0, -18.0, 0.0),
            "Head": (-8.0, -44.0, 0.0),
            "L_Clavicle": (2.0, 10.0, -6.0),
            "L_UpperArm": (14.0, 18.0, -50.0),
            "L_LowerArm": (0.0, -42.0, 14.0),
            "R_Clavicle": (4.0, 18.0, -4.0),
            "R_UpperArm": (8.0, 88.0, 18.0),
            "R_LowerArm": (0.0, 42.0, -14.0),
            "R_Hand": (6.0, 18.0, 72.0),
            "L_UpperLeg": (-32.0, 14.0, 12.0),
            "L_LowerLeg": (38.0, 0.0, 0.0),
            "L_Foot": (-8.0, 0.0, -5.0),
            "R_UpperLeg": (24.0, -14.0, -12.0),
            "R_LowerLeg": (26.0, 0.0, 0.0),
            "R_Foot": (-14.0, 0.0, 5.0),
        }, (0.0, -0.08, 0.05)),
        (0.46, {
            "Hips": (10.0, -56.0, 3.0),
            "Spine": (8.0, -22.0, -2.0),
            "Spine1": (8.0, -22.0, -1.0),
            "Spine2": (5.0, -14.0, 0.0),
            "Neck": (-4.0, 20.0, 0.0),
            "Head": (-8.0, 52.0, 2.0),
            "L_Clavicle": (2.0, -14.0, -4.0),
            "L_UpperArm": (10.0, -58.0, -34.0),
            "L_LowerArm": (0.0, -52.0, 16.0),
            "R_Clavicle": (-4.0, -16.0, -8.0),
            "R_UpperArm": (4.0, -36.0, 14.0),
            "R_LowerArm": (0.0, 22.0, -6.0),
            "R_Hand": (4.0, -24.0, 78.0),
            "L_UpperLeg": (-24.0, 14.0, 14.0),
            "L_LowerLeg": (30.0, 0.0, 0.0),
            "L_Foot": (-6.0, 0.0, -5.0),
            "R_UpperLeg": (-34.0, -14.0, -14.0),
            "R_LowerLeg": (38.0, 0.0, 0.0),
            "R_Foot": (-8.0, 0.0, 6.0),
        }, (0.0, -0.09, 0.18)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # J3: CATHEDRAL WALTZ — 360-degree spinning horizontal tempest finisher (DMC4 / Bayonetta!)
    "light_3": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.06, 0.0)),
        (0.20, {
            "Hips": (12.0, -90.0, 3.0),
            "Spine": (9.0, -18.0, -2.0),
            "Spine1": (8.0, -18.0, -1.0),
            "Spine2": (5.0, -12.0, 0.0),
            "Neck": (-3.0, 22.0, 0.0),
            "Head": (-6.0, 54.0, 0.0),
            "L_Clavicle": (2.0, -10.0, -4.0),
            "L_UpperArm": (8.0, -40.0, -28.0),
            "L_LowerArm": (0.0, -46.0, 16.0),
            "R_Clavicle": (-4.0, -12.0, -8.0),
            "R_UpperArm": (6.0, -24.0, 12.0),
            "R_LowerArm": (0.0, 18.0, -6.0),
            "R_Hand": (4.0, -12.0, -82.0),
            "L_UpperLeg": (-32.0, 10.0, 14.0),
            "L_LowerLeg": (38.0, 0.0, 0.0),
            "L_Foot": (-8.0, 0.0, -5.0),
            "R_UpperLeg": (24.0, -10.0, -14.0),
            "R_LowerLeg": (28.0, 0.0, 0.0),
            "R_Foot": (-14.0, 0.0, 5.0),
        }, (0.0, -0.06, 0.08)),
        (0.45, {
            "Hips": (10.0, 175.0, -4.0),
            "Spine": (9.0, 22.0, 2.0),
            "Spine1": (9.0, 22.0, 1.0),
            "Spine2": (6.0, 14.0, 0.0),
            "Neck": (-4.0, -10.0, 0.0),
            "Head": (-8.0, -18.0, 0.0),
            "L_Clavicle": (-4.0, 10.0, 6.0),
            "L_UpperArm": (6.0, 20.0, -22.0),
            "L_LowerArm": (0.0, -34.0, 12.0),
            "R_Clavicle": (-4.0, 14.0, -8.0),
            "R_UpperArm": (6.0, 68.0, 10.0),
            "R_LowerArm": (0.0, 18.0, -4.0),
            "R_Hand": (4.0, 12.0, -86.0),
            "L_UpperLeg": (-34.0, 12.0, 18.0),
            "L_LowerLeg": (42.0, 0.0, 0.0),
            "L_Foot": (16.0, 0.0, 0.0),
            "R_UpperLeg": (-18.0, -12.0, -16.0),
            "R_LowerLeg": (44.0, 0.0, 0.0),
            "R_Foot": (18.0, 0.0, 0.0),
        }, (0.0, 0.14, 0.24)),
        (0.70, {
            "Hips": (12.0, 350.0, -3.0),
            "Spine": (9.0, 22.0, 2.0),
            "Spine1": (9.0, 22.0, 1.0),
            "Spine2": (6.0, 14.0, 0.0),
            "Neck": (-4.0, -18.0, 0.0),
            "Head": (-8.0, -40.0, 0.0),
            "L_Clavicle": (2.0, 8.0, -4.0),
            "L_UpperArm": (10.0, 18.0, -44.0),
            "L_LowerArm": (0.0, -36.0, 12.0),
            "R_Clavicle": (4.0, 16.0, -4.0),
            "R_UpperArm": (8.0, 84.0, 16.0),
            "R_LowerArm": (0.0, 28.0, -8.0),
            "R_Hand": (6.0, 18.0, -78.0),
            "L_UpperLeg": (-36.0, 14.0, 14.0),
            "L_LowerLeg": (44.0, 0.0, 0.0),
            "L_Foot": (-10.0, 0.0, -5.0),
            "R_UpperLeg": (28.0, -14.0, -12.0),
            "R_LowerLeg": (30.0, 0.0, 0.0),
            "R_Foot": (-16.0, 0.0, 5.0),
        }, (0.0, -0.10, 0.28)),
        (1.00, {**BATTLE_IDLE_A, "Hips": (5.0, 332.0, 2.0)}, (0.0, -0.05, 0.0)),
    ],

    # Side + J/K: CIRCLING REAP — Soulcalibur 8-Way Run evasive low-slung flanking horizontal sweep!
    "sidestep_slash": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.08, 0.0)),
        (0.28, {
            "Hips": (18.0, -64.0, -8.0),
            "Spine": (12.0, -20.0, 4.0),
            "Spine1": (10.0, -18.0, 2.0),
            "Spine2": (6.0, -12.0, 0.0),
            "Neck": (-6.0, 20.0, 2.0),
            "Head": (-14.0, 50.0, 4.0),
            "L_Clavicle": (3.0, -12.0, -4.0),
            "L_UpperArm": (12.0, -52.0, -34.0),
            "L_LowerArm": (0.0, -48.0, 14.0),
            "R_Clavicle": (-4.0, -14.0, -6.0),
            "R_UpperArm": (10.0, -48.0, 32.0),
            "R_LowerArm": (0.0, 22.0, -8.0),
            "R_Hand": (12.0, -22.0, -74.0),
            "L_UpperLeg": (-42.0, 18.0, 16.0),
            "L_LowerLeg": (48.0, 0.0, 0.0),
            "L_Foot": (-10.0, 0.0, -6.0),
            "R_UpperLeg": (30.0, -16.0, -16.0),
            "R_LowerLeg": (34.0, 0.0, 0.0),
            "R_Foot": (-16.0, 0.0, 6.0),
        }, (0.0, -0.13, 0.08)),
        (0.55, {
            "Hips": (16.0, 54.0, 6.0),
            "Spine": (12.0, 26.0, -4.0),
            "Spine1": (10.0, 24.0, -2.0),
            "Spine2": (6.0, 14.0, 0.0),
            "Neck": (-6.0, -20.0, -2.0),
            "Head": (-12.0, -48.0, -4.0),
            "L_Clavicle": (2.0, 12.0, -6.0),
            "L_UpperArm": (16.0, 22.0, -48.0),
            "L_LowerArm": (0.0, -34.0, 12.0),
            "R_Clavicle": (4.0, 18.0, -4.0),
            "R_UpperArm": (10.0, 92.0, 22.0),
            "R_LowerArm": (0.0, 24.0, -8.0),
            "R_Hand": (10.0, 24.0, -82.0),
            "L_UpperLeg": (-44.0, 12.0, 16.0),
            "L_LowerLeg": (52.0, 0.0, 0.0),
            "L_Foot": (-10.0, 0.0, -6.0),
            "R_UpperLeg": (32.0, -12.0, -14.0),
            "R_LowerLeg": (34.0, 0.0, 0.0),
            "R_Foot": (-16.0, 0.0, 6.0),
        }, (0.0, -0.14, 0.24)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # K: TOLL OF IRON — Samurai Shodown iconic lethal vertical overhead cleave (full elevated clavicle windup!)
    "heavy_cleave": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
        (0.32, {
            "Hips": (-10.0, -16.0, 0.0),
            "Spine": (-12.0, 8.0, 0.0),
            "Spine1": (-14.0, 8.0, 0.0),
            "Spine2": (-10.0, 6.0, 0.0),
            "Neck": (6.0, -3.0, 0.0),
            "Head": (12.0, -4.0, 0.0),
            "L_Clavicle": (-14.0, -6.0, 22.0),
            "L_UpperArm": (-24.0, -42.0, 48.0),
            "L_LowerArm": (0.0, -42.0, 34.0),
            "R_Clavicle": (-16.0, 6.0, -26.0),
            "R_UpperArm": (-20.0, 14.0, -68.0),
            "R_LowerArm": (0.0, 20.0, -22.0),
            "R_Hand": (-40.0, -14.0, 0.0),
            "L_UpperLeg": (-22.0, 10.0, 12.0),
            "L_LowerLeg": (26.0, 0.0, 0.0),
            "L_Foot": (-6.0, 0.0, -5.0),
            "R_UpperLeg": (26.0, -10.0, -12.0),
            "R_LowerLeg": (24.0, 0.0, 0.0),
            "R_Foot": (-14.0, 0.0, 5.0),
        }, (0.0, 0.03, -0.06)),
        (0.52, {
            "Hips": (24.0, 18.0, -2.0),
            "Spine": (18.0, 8.0, 1.0),
            "Spine1": (16.0, 8.0, 1.0),
            "Spine2": (12.0, 6.0, 0.0),
            "Neck": (-10.0, -8.0, 0.0),
            "Head": (-22.0, -14.0, 0.0),
            "L_Clavicle": (4.0, 8.0, -8.0),
            "L_UpperArm": (14.0, 12.0, -50.0),
            "L_LowerArm": (0.0, -34.0, 12.0),
            "R_Clavicle": (8.0, 14.0, 10.0),
            "R_UpperArm": (26.0, 56.0, 48.0),
            "R_LowerArm": (0.0, 16.0, -4.0),
            "R_Hand": (32.0, 6.0, 0.0),
            "L_UpperLeg": (-46.0, 12.0, 14.0),
            "L_LowerLeg": (54.0, 0.0, 0.0),
            "L_Foot": (-10.0, 0.0, -6.0),
            "R_UpperLeg": (34.0, -12.0, -14.0),
            "R_LowerLeg": (38.0, 0.0, 0.0),
            "R_Foot": (-18.0, 0.0, 6.0),
        }, (0.0, -0.14, 0.24)),
        (0.68, {
            "Hips": (22.0, 16.0, -1.5),
            "Spine": (16.0, 8.0, 1.0),
            "Spine1": (14.0, 8.0, 0.5),
            "Spine2": (10.0, 5.0, 0.0),
            "Neck": (-10.0, -6.0, 0.0),
            "Head": (-20.0, -12.0, 0.0),
            "L_Clavicle": (3.0, 6.0, -8.0),
            "L_UpperArm": (12.0, 10.0, -52.0),
            "L_LowerArm": (0.0, -38.0, 14.0),
            "R_Clavicle": (6.0, 12.0, 10.0),
            "R_UpperArm": (24.0, 52.0, 52.0),
            "R_LowerArm": (0.0, 18.0, -6.0),
            "R_Hand": (28.0, 6.0, 0.0),
            "L_UpperLeg": (-42.0, 12.0, 14.0),
            "L_LowerLeg": (50.0, 0.0, 0.0),
            "L_Foot": (-10.0, 0.0, -6.0),
            "R_UpperLeg": (32.0, -12.0, -14.0),
            "R_LowerLeg": (34.0, 0.0, 0.0),
            "R_Foot": (-16.0, 0.0, 6.0),
        }, (0.0, -0.13, 0.20)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # Forward + K: STIGMATA PIERCE (DMC4 Stinger full-extension linear thrust!)
    "heavy_thrust": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
        (0.26, {
            "Hips": (16.0, -44.0, 2.0),
            "Spine": (12.0, -12.0, -1.0),
            "Spine1": (10.0, -10.0, -1.0),
            "Spine2": (6.0, -8.0, 0.0),
            "Neck": (-6.0, 14.0, 0.0),
            "Head": (-14.0, 34.0, 0.0),
            "L_Clavicle": (3.0, -12.0, -4.0),
            "L_UpperArm": (14.0, -56.0, -38.0),
            "L_LowerArm": (0.0, -56.0, 20.0),
            "R_Clavicle": (2.0, -12.0, 8.0),
            "R_UpperArm": (12.0, -28.0, 48.0),
            "R_LowerArm": (0.0, 66.0, -12.0),
            "R_Hand": (6.0, 10.0, 0.0),
            "L_UpperLeg": (-38.0, 14.0, 10.0),
            "L_LowerLeg": (46.0, 0.0, 0.0),
            "L_Foot": (-10.0, 0.0, -4.0),
            "R_UpperLeg": (30.0, -14.0, -10.0),
            "R_LowerLeg": (34.0, 0.0, 0.0),
            "R_Foot": (-18.0, 0.0, 4.0),
        }, (0.0, -0.11, -0.06)),
        (0.50, {
            "Hips": (26.0, 34.0, -3.0),
            "Spine": (18.0, 18.0, 2.0),
            "Spine1": (14.0, 14.0, 1.0),
            "Spine2": (10.0, 10.0, 0.0),
            "Neck": (-10.0, -16.0, 0.0),
            "Head": (-26.0, -40.0, 0.0),
            "L_Clavicle": (2.0, 12.0, -6.0),
            "L_UpperArm": (12.0, 26.0, -44.0),
            "L_LowerArm": (0.0, -30.0, 12.0),
            "R_Clavicle": (2.0, 22.0, -4.0),
            "R_UpperArm": (2.0, 70.0, 14.0),
            "R_LowerArm": (0.0, 10.0, -4.0),
            "R_Hand": (-2.0, 8.0, 0.0),
            "L_UpperLeg": (-52.0, 10.0, 12.0),
            "L_LowerLeg": (58.0, 0.0, 0.0),
            "L_Foot": (-10.0, 0.0, -5.0),
            "R_UpperLeg": (44.0, -10.0, -12.0),
            "R_LowerLeg": (28.0, 0.0, 0.0),
            "R_Foot": (-24.0, 0.0, 5.0),
        }, (0.0, -0.16, 0.34)),
        (0.68, {
            "Hips": (22.0, 30.0, -2.0),
            "Spine": (14.0, 16.0, 1.5),
            "Spine1": (12.0, 12.0, 1.0),
            "Spine2": (8.0, 8.0, 0.0),
            "Neck": (-10.0, -14.0, 0.0),
            "Head": (-22.0, -34.0, 0.0),
            "L_Clavicle": (2.0, 10.0, -6.0),
            "L_UpperArm": (12.0, 22.0, -46.0),
            "L_LowerArm": (0.0, -34.0, 14.0),
            "R_Clavicle": (2.0, 18.0, -2.0),
            "R_UpperArm": (4.0, 66.0, 18.0),
            "R_LowerArm": (0.0, 16.0, -6.0),
            "R_Hand": (2.0, 6.0, 0.0),
            "L_UpperLeg": (-46.0, 10.0, 12.0),
            "L_LowerLeg": (52.0, 0.0, 0.0),
            "L_Foot": (-8.0, 0.0, -5.0),
            "R_UpperLeg": (38.0, -10.0, -12.0),
            "R_LowerLeg": (26.0, 0.0, 0.0),
            "R_Foot": (-20.0, 0.0, 5.0),
        }, (0.0, -0.14, 0.28)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # L: CRESCENT HEEL — Dead or Alive / Bayonetta acrobatic high guard-break heel kick!
    "kick_break": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
        (0.24, {
            "Hips": (8.0, -42.0, -10.0),
            "Spine": (6.0, 14.0, 8.0),
            "Spine1": (4.0, 10.0, 5.0),
            "Neck": (-3.0, 10.0, -2.0),
            "Head": (-6.0, 20.0, 0.0),
            "L_Clavicle": (2.0, -8.0, -4.0),
            "L_UpperArm": (12.0, -40.0, -38.0),
            "L_LowerArm": (0.0, -56.0, 20.0),
            "R_Clavicle": (2.0, 8.0, 6.0),
            "R_UpperArm": (16.0, -32.0, 52.0),
            "R_LowerArm": (0.0, 36.0, -16.0),
            "R_Hand": (32.0, -28.0, -10.0),
            "L_UpperLeg": (-62.0, 12.0, 14.0),
            "L_LowerLeg": (96.0, 0.0, 0.0),
            "L_Foot": (20.0, 0.0, 0.0),
            "R_UpperLeg": (14.0, -10.0, -8.0),
            "R_LowerLeg": (18.0, 0.0, 0.0),
            "R_Foot": (-6.0, 0.0, 4.0),
        }, (0.0, -0.06, 0.06)),
        (0.50, {
            "Hips": (-16.0, 48.0, -22.0),
            "Spine": (-12.0, -18.0, 14.0),
            "Spine1": (-8.0, -14.0, 8.0),
            "Spine2": (-4.0, -8.0, 4.0),
            "Neck": (6.0, -10.0, 4.0),
            "Head": (12.0, -22.0, 8.0),
            "L_Clavicle": (-4.0, 10.0, 6.0),
            "L_UpperArm": (-10.0, 24.0, -24.0),
            "L_LowerArm": (0.0, -46.0, 16.0),
            "R_Clavicle": (4.0, -8.0, 8.0),
            "R_UpperArm": (18.0, -36.0, 44.0),
            "R_LowerArm": (0.0, 28.0, -12.0),
            "R_Hand": (42.0, -30.0, -10.0),
            "L_UpperLeg": (-108.0, 18.0, 22.0),
            "L_LowerLeg": (8.0, 0.0, 0.0),
            "L_Foot": (26.0, 0.0, 0.0),
            "R_UpperLeg": (12.0, -12.0, -8.0),
            "R_LowerLeg": (14.0, 0.0, 0.0),
            "R_Foot": (-6.0, 0.0, 8.0),
        }, (0.0, 0.04, 0.22)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # U: CHOIR CRESCENT — Wide Castlevania / DMC diagonal energy-wave cleave
    "special_wave": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
        (0.32, {
            "Hips": (10.0, -68.0, 3.0),
            "Spine": (8.0, -20.0, -2.0),
            "Spine1": (6.0, -20.0, -1.0),
            "Spine2": (4.0, -14.0, 0.0),
            "Neck": (-4.0, 22.0, 0.0),
            "Head": (-8.0, 52.0, 0.0),
            "L_Clavicle": (2.0, -12.0, -4.0),
            "L_UpperArm": (8.0, -52.0, -34.0),
            "L_LowerArm": (0.0, -54.0, 18.0),
            "R_Clavicle": (-10.0, -16.0, -16.0),
            "R_UpperArm": (-14.0, -44.0, -12.0),
            "R_LowerArm": (0.0, 24.0, -12.0),
            "R_Hand": (-10.0, -14.0, -52.0),
            "L_UpperLeg": (-34.0, 16.0, 12.0),
            "L_LowerLeg": (42.0, 0.0, 0.0),
            "L_Foot": (-8.0, 0.0, -5.0),
            "R_UpperLeg": (28.0, -16.0, -12.0),
            "R_LowerLeg": (30.0, 0.0, 0.0),
            "R_Foot": (-16.0, 0.0, 5.0),
        }, (0.0, -0.08, -0.04)),
        (0.58, {
            "Hips": (16.0, 58.0, -3.0),
            "Spine": (12.0, 24.0, 2.0),
            "Spine1": (10.0, 22.0, 1.0),
            "Spine2": (6.0, 16.0, 0.0),
            "Neck": (-6.0, -22.0, 0.0),
            "Head": (-12.0, -54.0, 0.0),
            "L_Clavicle": (2.0, 12.0, -6.0),
            "L_UpperArm": (14.0, 20.0, -54.0),
            "L_LowerArm": (0.0, -36.0, 12.0),
            "R_Clavicle": (6.0, 20.0, 4.0),
            "R_UpperArm": (14.0, 90.0, 24.0),
            "R_LowerArm": (0.0, 22.0, -8.0),
            "R_Hand": (16.0, 20.0, -66.0),
            "L_UpperLeg": (-42.0, 14.0, 14.0),
            "L_LowerLeg": (48.0, 0.0, 0.0),
            "L_Foot": (-10.0, 0.0, -6.0),
            "R_UpperLeg": (32.0, -14.0, -12.0),
            "R_LowerLeg": (32.0, 0.0, 0.0),
            "R_Foot": (-18.0, 0.0, 5.0),
        }, (0.0, -0.11, 0.20)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # Fwd + U: ASCENSION FANG — DMC4 High Time rising uppercut launcher!
    "special_launcher": [
        (0.00, BATTLE_IDLE_A, (0.0, -0.06, 0.0)),
        (0.24, {
            "Hips": (26.0, -34.0, 2.0),
            "Spine": (18.0, -12.0, -1.0),
            "Spine1": (14.0, -10.0, -1.0),
            "Spine2": (8.0, -6.0, 0.0),
            "Neck": (-10.0, 12.0, 0.0),
            "Head": (-20.0, 26.0, 0.0),
            "L_Clavicle": (4.0, -10.0, -4.0),
            "L_UpperArm": (14.0, -48.0, -42.0),
            "L_LowerArm": (0.0, -56.0, 18.0),
            "R_Clavicle": (8.0, -8.0, 14.0),
            "R_UpperArm": (28.0, -24.0, 56.0),
            "R_LowerArm": (0.0, 28.0, -10.0),
            "R_Hand": (36.0, -10.0, 0.0),
            "L_UpperLeg": (-52.0, 14.0, 14.0),
            "L_LowerLeg": (66.0, 0.0, 0.0),
            "L_Foot": (-14.0, 0.0, -5.0),
            "R_UpperLeg": (38.0, -14.0, -14.0),
            "R_LowerLeg": (48.0, 0.0, 0.0),
            "R_Foot": (-20.0, 0.0, 5.0),
        }, (0.0, -0.18, 0.04)),
        (0.52, {
            "Hips": (-16.0, 24.0, -3.0),
            "Spine": (-16.0, 14.0, 2.0),
            "Spine1": (-14.0, 12.0, 1.0),
            "Spine2": (-10.0, 8.0, 0.0),
            "Neck": (6.0, -12.0, 0.0),
            "Head": (12.0, -24.0, 0.0),
            "L_Clavicle": (-6.0, 8.0, 8.0),
            "L_UpperArm": (-12.0, 14.0, -34.0),
            "L_LowerArm": (0.0, -38.0, 16.0),
            "R_Clavicle": (-16.0, 14.0, -22.0),
            "R_UpperArm": (-34.0, 52.0, -46.0),
            "R_LowerArm": (0.0, 12.0, -14.0),
            "R_Hand": (-44.0, 8.0, 0.0),
            "L_UpperLeg": (-36.0, 10.0, 14.0),
            "L_LowerLeg": (54.0, 0.0, 0.0),
            "L_Foot": (22.0, 0.0, 0.0),
            "R_UpperLeg": (14.0, -10.0, -10.0),
            "R_LowerLeg": (28.0, 0.0, 0.0),
            "R_Foot": (20.0, 0.0, 0.0),
        }, (0.0, 0.22, 0.22)),
        (1.00, BATTLE_IDLE_A, (0.0, -0.05, 0.0)),
    ],

    # O: LAST RITES — Ultimate Cathedral Multi-Slash Art!
    "super_rites": [
        (0.00, {
            "Hips": (18.0, -42.0, 2.0),
            "Spine": (14.0, -16.0, -1.0),
            "Spine1": (10.0, -12.0, -1.0),
            "Spine2": (6.0, -8.0, 0.0),
            "Neck": (-6.0, 14.0, 0.0),
            "Head": (-12.0, 34.0, 0.0),
            "L_Clavicle": (-4.0, -12.0, 6.0),
            "L_UpperArm": (-8.0, -58.0, -28.0),
            "L_LowerArm": (0.0, -64.0, 28.0),
            "R_Clavicle": (-12.0, -10.0, -16.0),
            "R_UpperArm": (-20.0, -34.0, -18.0),
            "R_LowerArm": (0.0, 36.0, -24.0),
            "R_Hand": (-28.0, 10.0, 0.0),
            "L_UpperLeg": (-42.0, 14.0, 14.0),
            "L_LowerLeg": (52.0, 0.0, 0.0),
            "L_Foot": (-10.0, 0.0, -5.0),
            "R_UpperLeg": (34.0, -14.0, -14.0),
            "R_LowerLeg": (40.0, 0.0, 0.0),
            "R_Foot": (-18.0, 0.0, 5.0),
        }, (0.0, -0.14, 0.0)),
        (0.28, {
            "Hips": (16.0, 62.0, -3.0),
            "Spine": (12.0, 24.0, 2.0),
            "Spine1": (10.0, 22.0, 1.0),
            "Spine2": (6.0, 14.0, 0.0),
            "Neck": (-6.0, -20.0, 0.0),
            "Head": (-12.0, -52.0, 0.0),
            "L_Clavicle": (2.0, 12.0, -6.0),
            "L_UpperArm": (14.0, 24.0, -42.0),
            "L_LowerArm": (0.0, -38.0, 14.0),
            "R_Clavicle": (4.0, 20.0, -4.0),
            "R_UpperArm": (6.0, 90.0, 12.0),
            "R_LowerArm": (0.0, 18.0, -6.0),
            "R_Hand": (4.0, 20.0, -82.0),
            "L_UpperLeg": (-46.0, 14.0, 16.0),
            "L_LowerLeg": (52.0, 0.0, 0.0),
            "L_Foot": (-10.0, 0.0, -6.0),
            "R_UpperLeg": (36.0, -14.0, -14.0),
            "R_LowerLeg": (32.0, 0.0, 0.0),
            "R_Foot": (-18.0, 0.0, 5.0),
        }, (0.0, -0.10, 0.25)),
        (0.52, {
            "Hips": (10.0, 225.0, -4.0),
            "Spine": (10.0, 22.0, 2.0),
            "Spine1": (8.0, 18.0, 1.0),
            "Spine2": (6.0, 12.0, 0.0),
            "Neck": (-4.0, -12.0, 0.0),
            "Head": (-8.0, -26.0, 0.0),
            "L_Clavicle": (-4.0, 10.0, 6.0),
            "L_UpperArm": (6.0, 16.0, -20.0),
            "L_LowerArm": (0.0, -34.0, 12.0),
            "R_Clavicle": (-6.0, 14.0, -8.0),
            "R_UpperArm": (-4.0, 74.0, 4.0),
            "R_LowerArm": (0.0, 16.0, -4.0),
            "R_Hand": (4.0, 14.0, 80.0),
            "L_UpperLeg": (-38.0, 14.0, 18.0),
            "L_LowerLeg": (48.0, 0.0, 0.0),
            "L_Foot": (18.0, 0.0, 0.0),
            "R_UpperLeg": (-16.0, -14.0, -16.0),
            "R_LowerLeg": (42.0, 0.0, 0.0),
            "R_Foot": (18.0, 0.0, 0.0),
        }, (0.0, 0.16, 0.28)),
        (0.76, {
            "Hips": (26.0, 376.0, -2.0),
            "Spine": (20.0, 12.0, 1.5),
            "Spine1": (16.0, 10.0, 1.0),
            "Spine2": (12.0, 8.0, 0.0),
            "Neck": (-10.0, -8.0, 0.0),
            "Head": (-22.0, -16.0, 0.0),
            "L_Clavicle": (4.0, 8.0, -6.0),
            "L_UpperArm": (16.0, 14.0, -52.0),
            "L_LowerArm": (0.0, -34.0, 12.0),
            "R_Clavicle": (8.0, 14.0, 10.0),
            "R_UpperArm": (26.0, 58.0, 48.0),
            "R_LowerArm": (0.0, 16.0, -4.0),
            "R_Hand": (36.0, 8.0, 0.0),
            "L_UpperLeg": (-48.0, 12.0, 14.0),
            "L_LowerLeg": (56.0, 0.0, 0.0),
            "L_Foot": (-10.0, 0.0, -6.0),
            "R_UpperLeg": (36.0, -12.0, -14.0),
            "R_LowerLeg": (38.0, 0.0, 0.0),
            "R_Foot": (-18.0, 0.0, 6.0),
        }, (0.0, -0.15, 0.34)),
        (1.00, {**BATTLE_IDLE_A, "Hips": (5.0, 332.0, 2.0)}, (0.0, -0.05, 0.0)),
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
    """Sample keyframe track at normalized time norm_t in [0, 1] using C2-continuous quintic kinetic easing.
    Exact authored keyframe poses & root offsets are preserved verbatim at every keyframe time t.
    """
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
            u = smootherstep((t - t0) / max(1e-5, t1 - t0))
            pose = blend_poses(p0, p1, u)
            off = (lerp(o0[0], o1[0], u), lerp(o0[1], o1[1], u), lerp(o0[2], o1[2], u))
            return pose, off
    return frames[-1][1], frames[-1][2]


class PonytailDynamics:
    """Deterministic 120 Hz substepped 4-segment high ponytail solver with torso-back clearance & spin whip."""

    def __init__(self):
        self.pitch = [0.0, 0.0, 0.0, 0.0]
        self.yaw = [0.0, 0.0, 0.0, 0.0]
        self.vpitch = [0.0, 0.0, 0.0, 0.0]
        self.vyaw = [0.0, 0.0, 0.0, 0.0]

    def update(self, dt, forward_speed, side_speed, vy, yaw_vel, time_now):
        # Fixed upper bound and <= 1/120s substeps guarantee frame-rate invariance and stall stability.
        # Motion propagates down the 4-bone chain with natural physical phase lag.
        dt = clamp(dt, 0.0, 0.1)
        if dt <= 0.0:
            return
        steps = max(1, int(math.ceil(dt * 120.0)))
        h = dt / steps
        spin_lift = clamp((abs(yaw_vel) / 360.0) * 14.0, 0.0, 16.0)
        for step in range(steps):
            t = time_now - dt + (step + 1) * h
            pitch_target = clamp(-forward_speed * 3.5 - spin_lift + vy * 3.8 + math.sin(t * 1.6) * 2.0, -28.0, 24.0)
            yaw_target = clamp(-side_speed * 3.8 - yaw_vel * 0.18 + math.cos(t * 1.3) * 1.6, -28.0, 28.0)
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
        # Enforce gentle upper-back clearance stop on forward swing (positive pitch) while allowing full backward billow!
        p0 = min(self.pitch[0] * 0.45, 7.5)
        p1 = min(self.pitch[1] * 0.65, 9.5)
        p2 = min(self.pitch[2] * 0.75, 11.5)
        p3 = min(self.pitch[3] * 0.85, 13.0)
        pose["Ponytail_1"] = (p0, self.yaw[0] * 0.45, 0.0)
        pose["Ponytail_2"] = (p1, self.yaw[1] * 0.65, 0.0)
        pose["Ponytail_3"] = (p2, self.yaw[2] * 0.75, 0.0)
        pose["Ponytail_4"] = (p3, self.yaw[3] * 0.85, 0.0)


class Animator:
    """Per-fighter animation evaluator with exponential shortest-path crossfading,
    4-way directional locomotion, landing compression, breathing micro-motion, and multi-chain cloth/hair physics."""

    def __init__(self):
        self.ponytail = PonytailDynamics()
        self.cloth = ClothAndHairSolver()
        self.walk_phase = 0.0
        self.current_pose = dict(BATTLE_IDLE_A)
        self.current_offset = (0.0, -0.05, 0.0)
        self._prev_state = "idle"
        self._prev_vy = 0.0
        self._land_timer = 0.0
        self._land_total = 0.18
        self._land_depth = 0.055
        self.mass = 1.0

    @staticmethod
    def landing_response(impact_speed, mass=1.0):
        """(pelvis dip in metres, total duration in seconds) for a touch-down at impact_speed (m/s).

        The legs stop the body over a stroke d = v^2 / (2a) with a ~ 80 m/s^2 (clamped to a believable range), and a
        heavier body needs a longer stroke to recover, so a hard fall from a launch bends the knees deeper and longer than a
        hop, and a heavy fighter lands slower to rebound than a light one.
        """
        v = max(0.0, impact_speed)
        depth = min(0.105, max(0.025, v * v / 160.0))
        total = 0.12 + 0.95 * depth * (0.65 + 0.35 * mass)
        return depth, total

    _defer_landing = False

    def apply_landing(self, out_pose, out_off, state):
        """Impact-scaled landing compression on a finished pose (also used by subclasses that blend a solved pose over it)."""
        out_pose = dict(out_pose)
        if self._land_timer > 0.0 and state not in ("jump", "launched", "knockdown", "ko"):
            # fast compression (peak at ~31 % of the contact), slower elastic rebound
            ph = 1.0 - self._land_timer / max(1e-3, self._land_total)
            lt = math.sin(math.pi * (max(0.0, min(1.0, ph)) ** 0.6))
            k = self._land_depth / 0.055
            out_off = (out_off[0], out_off[1] - self._land_depth * lt, out_off[2])
            for leg_b, knee_b, foot_b in (("L_UpperLeg", "L_LowerLeg", "L_Foot"), ("R_UpperLeg", "R_LowerLeg", "R_Foot")):
                lu = out_pose.get(leg_b, NEUTRAL_ZERO)
                lk = out_pose.get(knee_b, NEUTRAL_ZERO)
                lf = out_pose.get(foot_b, NEUTRAL_ZERO)
                out_pose[leg_b] = (lu[0] - 10.0 * k * lt, lu[1], lu[2])
                out_pose[knee_b] = (lk[0] + 20.0 * k * lt, lk[1], lk[2])
                out_pose[foot_b] = (lf[0] - 10.0 * k * lt, lf[1], lf[2])
            sp = out_pose.get("Spine", NEUTRAL_ZERO)       # the trunk folds forward over the bent knees to keep the COM over the feet
            out_pose["Spine"] = (sp[0] + 5.0 * k * lt, sp[1], sp[2])
        return out_pose, out_off

    def evaluate(self, dt, time_now, state, state_norm, move_speed, side_speed, vy, yaw_vel, title_mode=False):
        dt_safe = max(0.0, dt)
        # Landing shock absorption impulse when returning from airborne jump/launch to grounded stance!
        if dt_safe > 0.0:
            if (self._prev_state in ("jump", "launched") and state not in ("jump", "launched", "knockdown", "ko")) or (
                self._prev_vy < -3.0 and vy >= -0.2
            ):
                self._land_depth, self._land_total = self.landing_response(max(2.0, abs(self._prev_vy)), self.mass)
                self._land_timer = self._land_total
            self._land_timer = max(0.0, self._land_timer - dt_safe)
            self._prev_state = state
            self._prev_vy = vy

        if title_mode:
            b = 0.5 + 0.5 * math.sin(time_now * 1.75)
            target_pose = blend_poses(TITLE_POSE_A, TITLE_POSE_B, b)
            target_off = (0.0, -0.02 + math.sin(time_now * 1.75) * 0.008, 0.0)
            blend_rate = 9.0
        elif state in ANIM_TRACKS:
            target_pose, target_off = sample_track(state, state_norm)
            blend_rate = 26.0
        elif state == "walk":
            speed_mag = abs(move_speed) * 4.2 + abs(side_speed) * 3.0
            self.walk_phase += dt_safe * clamp(speed_mag, 2.4, 12.5)
            w = 0.5 + 0.5 * math.sin(self.walk_phase)
            # Pick anatomically authentic directional gait cycle (Forward, Retreat, Sidestep L, Sidestep R)!
            if abs(side_speed) > abs(move_speed) * 1.15 and abs(side_speed) > 0.25:
                if side_speed > 0.0:
                    target_pose = blend_poses(SIDESTEP_L_1, SIDESTEP_L_2, w)
                else:
                    target_pose = blend_poses(SIDESTEP_R_1, SIDESTEP_R_2, w)
                target_off = (math.sin(self.walk_phase) * 0.012, -0.075 + (1.0 - math.cos(self.walk_phase * 2.0)) * 0.008, 0.0)
            elif move_speed < -0.25:
                target_pose = blend_poses(WALK_BACK_1, WALK_BACK_2, w)
                target_off = (math.sin(self.walk_phase) * 0.006, -0.065 + (1.0 - math.cos(self.walk_phase * 2.0)) * 0.008, 0.0)
            else:
                target_pose = blend_poses(WALK_FWD_1, WALK_FWD_2, w)
                target_off = (math.sin(self.walk_phase) * 0.008, -0.06 + (1.0 - math.cos(self.walk_phase * 2.0)) * 0.010, 0.0)
            blend_rate = 14.5
        elif state == "dash":
            target_pose = DASH_POSE
            target_off = (0.0, -0.10, 0.0)
            blend_rate = 18.0
        elif state == "jump":
            fall_t = smoothstep_lin = clamp((-vy + 1.5) / 5.0, 0.0, 1.0)
            target_pose = blend_poses(JUMP_POSE, JUMP_FALL_POSE, smootherstep(fall_t))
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
        elif state == "tech_roll":
            target_pose = TECH_ROLL_POSE
            target_off = (0.0, -0.40, 0.0)
            blend_rate = 24.0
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
            b = 0.5 + 0.5 * math.sin(time_now * 2.65)
            target_pose = blend_poses(BATTLE_IDLE_A, BATTLE_IDLE_B, b)
            target_off = (0.0, -0.05 + b * 0.011, 0.0)
            blend_rate = 12.0

        alpha = -math.expm1(-dt_safe * blend_rate)
        # Shortest-path crossfades between states while keeping authored full turns unwrapped inside tracks!
        self.current_pose = blend_poses(self.current_pose, target_pose, alpha, shortest=True)
        self.current_offset = (
            lerp(self.current_offset[0], target_off[0], alpha),
            lerp(self.current_offset[1], target_off[1], alpha),
            lerp(self.current_offset[2], target_off[2], alpha),
        )

        # Advance deterministic 120 Hz ponytail & multi-chain cloth/hair collision solvers!
        self.ponytail.update(dt_safe, move_speed, side_speed, vy, yaw_vel, time_now)
        self.cloth.update(dt_safe, self.current_pose, move_speed, side_speed, vy, yaw_vel, time_now)

        out_pose = dict(self.current_pose)
        out_off = self.current_offset

        if not self._defer_landing:
            out_pose, out_off = self.apply_landing(out_pose, out_off, state)

        self.ponytail.apply(out_pose)
        self.cloth.apply(out_pose)
        return out_pose, out_off
