"""Kinematic combat choreography: per-fighter fighting styles solved with real skeleton FK + two-bone IK.

Why this exists
---------------
The legacy animator played one shared set of arm-only keyframes for every fighter.  This module
authors each strike as a handful of *intent* keys (blade azimuth/elevation, reach, weight shift,
foot placement) and then solves the full body every frame:

  * Pelvis, torso and shoulders rotate as a kinetic chain - the pelvis leads, the torso follows,
    the hand arrives last (per-channel time lead), so blows are driven by the hips like real
    sword work instead of by the arm alone.
  * Both feet are IK-planted on the floor plane (thigh/shin solved from the actual rig lengths) so
    lunges, retreats, sweeps and kicks keep believable weight transfer and knee direction.
  * The weapon hand is solved so that the blade axis points exactly where the key says, and the
    off-hand either grips the shaft (two-handed weapons) or counter-balances.
  * Easing is asymmetric: slow anticipation, accelerating strike (ease-in), quick decay into the
    follow-through (ease-out), then a damped recovery, synchronised to the real 60 Hz frame data.

Pure Python, no third-party dependency; one solve costs a few hundred flops per fighter.
"""
import math

D2R = math.pi / 180.0
R2D = 180.0 / math.pi

# --------------------------------------------------------------------------- tiny linear algebra


def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def v_len(a):
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def v_norm(a, fallback=(0.0, 0.0, 1.0)):
    n = v_len(a)
    if n < 1e-7:
        return fallback
    return (a[0] / n, a[1] / n, a[2] / n)


def v_lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def m_mul(a, b):
    return tuple(
        a[r * 3] * b[c] + a[r * 3 + 1] * b[3 + c] + a[r * 3 + 2] * b[6 + c]
        for r in range(3) for c in range(3)
    )


def m_vec(m, v):
    return (m[0] * v[0] + m[1] * v[1] + m[2] * v[2],
            m[3] * v[0] + m[4] * v[1] + m[5] * v[2],
            m[6] * v[0] + m[7] * v[1] + m[8] * v[2])


def m_T(m):
    return (m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8])


def rot_x(d):
    c, s = math.cos(d * D2R), math.sin(d * D2R)
    return (1, 0, 0, 0, c, -s, 0, s, c)


def rot_y(d):
    c, s = math.cos(d * D2R), math.sin(d * D2R)
    return (c, 0, s, 0, 1, 0, -s, 0, c)


def rot_z(d):
    c, s = math.cos(d * D2R), math.sin(d * D2R)
    return (c, -s, 0, s, c, 0, 0, 0, 1)


def euler(rx, ry, rz):
    """Engine convention (engine.math3d.mat4_trs): R = Ry * Rx * Rz, degrees."""
    return m_mul(rot_y(ry), m_mul(rot_x(rx), rot_z(rz)))


def decompose(m):
    """Inverse of euler(): returns (rx, ry, rz) degrees."""
    sx = max(-1.0, min(1.0, m[5]))
    rx = -math.asin(sx)
    if abs(math.cos(rx)) > 1e-4:
        ry = math.atan2(m[2], m[8])
        rz = math.atan2(m[3], m[4])
    else:  # gimbal: fold everything into yaw
        ry = math.atan2(-m[6], m[0])
        rz = 0.0
    return (rx * R2D, ry * R2D, rz * R2D)


def basis(bx, by, bz):
    return (bx[0], by[0], bz[0], bx[1], by[1], bz[1], bx[2], by[2], bz[2])


def dir_from_angles(az, el):
    """Unit vector: azimuth (deg, +toward character's left / +X), elevation (deg, +up). Forward = +Z."""
    a, e = az * D2R, el * D2R
    return (math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e))


# --------------------------------------------------------------------------- skeleton

_REST = {
    "Hips": (None, (0.0, 0.915, 0.0)),
    "Spine": ("Hips", (0.0, 1.025, -0.004)),
    "Spine1": ("Spine", (0.0, 1.150, -0.008)),
    "Spine2": ("Spine1", (0.0, 1.285, -0.010)),
    "L_Clavicle": ("Spine2", (0.038, 1.342, -0.006)),
    "L_UpperArm": ("L_Clavicle", (0.142, 1.334, -0.012)),
    "L_LowerArm": ("L_UpperArm", (0.382, 1.330, -0.014)),
    "L_Hand": ("L_LowerArm", (0.600, 1.328, -0.010)),
    "R_Clavicle": ("Spine2", (-0.038, 1.342, -0.006)),
    "R_UpperArm": ("R_Clavicle", (-0.142, 1.334, -0.012)),
    "R_LowerArm": ("R_UpperArm", (-0.382, 1.330, -0.014)),
    "R_Hand": ("R_LowerArm", (-0.600, 1.328, -0.010)),
    "L_UpperLeg": ("Hips", (0.078, 0.880, 0.002)),
    "L_LowerLeg": ("L_UpperLeg", (0.084, 0.480, 0.008)),
    "L_Foot": ("L_LowerLeg", (0.084, 0.108, -0.012)),
    "R_UpperLeg": ("Hips", (-0.078, 0.880, 0.002)),
    "R_LowerLeg": ("R_UpperLeg", (-0.084, 0.480, 0.008)),
    "R_Foot": ("R_LowerLeg", (-0.084, 0.108, -0.012)),
}

# (height scale, width scale) - identical to tools/build_characters.CHAR_PROPORTIONS
PROPORTIONS = {
    "mireille": (0.98, 0.96), "lisette": (0.89, 0.92), "isolde": (1.04, 0.99), "akane": (0.96, 1.01),
    "seraphine": (1.02, 1.00), "nyx": (0.97, 0.91), "vesper": (1.05, 0.98),
    "zaelith": (1.01, 0.93), "marazel": (0.98, 0.95), "caelithe": (1.07, 0.97),
}


# relative body mass (drives contact recoil / bracing)
MASS = {"mireille": 1.0, "lisette": 0.70, "isolde": 1.0, "akane": 1.45, "seraphine": 1.0, "nyx": 0.88, "vesper": 0.75, "zaelith": 0.78, "marazel": 0.92, "caelithe": 1.05}


class Rig:
    """Scaled local offsets + limb lengths for one fighter."""

    def __init__(self, cid):
        h, w = PROPORTIONS.get(cid, (1.0, 1.0))
        self.h, self.w = h, w
        sc = lambda p: (p[0] * w, p[1] * h, p[2] * w)  # noqa: E731
        self.off = {}
        for name, (par, head) in _REST.items():
            if par is None:
                self.off[name] = sc(head)
            else:
                self.off[name] = sc(v_sub(head, _REST[par][1]))
        self.arm1 = v_len(self.off["L_LowerArm"])
        self.arm2 = v_len(self.off["L_Hand"])
        self.leg1 = v_len(self.off["L_LowerLeg"])
        self.leg2 = v_len(self.off["L_Foot"])
        self.ankle_h = 0.108 * h
        self.neck_up = 0.057 * h  # spine2 -> shoulder line


def _two_bone(p0, target, l1, l2, pole):
    """Return (elbow/knee position, clamped end position)."""
    d = v_sub(target, p0)
    dist = v_len(d)
    reach = (l1 + l2) * 0.997
    mind = abs(l1 - l2) + 0.02
    dist_c = max(mind, min(reach, dist))
    dirv = v_norm(d, (0.0, -1.0, 0.0))
    a = (l1 * l1 - l2 * l2 + dist_c * dist_c) / (2.0 * dist_c)
    hh = math.sqrt(max(0.0, l1 * l1 - a * a))
    t = v_sub(pole, v_mul(dirv, v_dot(pole, dirv)))
    t = v_norm(t, (0.0, 0.0, 1.0))
    mid = v_add(p0, v_add(v_mul(dirv, a), v_mul(t, hh)))
    end = v_add(p0, v_mul(dirv, dist_c))
    return mid, end, t


def _solve_arm(rig, side, p_sh, r_par, target, pole):
    """side: +1 left, -1 right. Returns (ua_euler, la_euler, R_la_world, hand_pos)."""
    mid, end, t = _two_bone(p_sh, target, rig.arm1, rig.arm2, pole)
    a_dir = v_norm(v_sub(mid, p_sh), (side, 0.0, 0.0))
    d_dir = v_norm(v_sub(end, mid), a_dir)
    cr = v_cross(a_dir, d_dir)
    if v_len(cr) < 1e-4:
        by = v_mul(v_norm(v_cross(a_dir, t), (0.0, 1.0, 0.0)), side)
    else:
        by = v_mul(v_norm(cr), -side)
    r_ua = basis(v_mul(a_dir, side), by, v_cross(v_mul(a_dir, side), by))
    r_la = basis(v_mul(d_dir, side), by, v_cross(v_mul(d_dir, side), by))
    ua_local = m_mul(m_T(r_par), r_ua)
    la_local = m_mul(m_T(r_ua), r_la)
    return decompose(ua_local), decompose(la_local), r_la, end


def _solve_leg(rig, p_hip, r_par, target, pole):
    mid, end, t = _two_bone(p_hip, target, rig.leg1, rig.leg2, pole)
    a_dir = v_norm(v_sub(mid, p_hip), (0.0, -1.0, 0.0))
    d_dir = v_norm(v_sub(end, mid), a_dir)
    cr = v_cross(a_dir, d_dir)
    if v_len(cr) < 1e-4:
        hx = v_norm(v_cross(t, a_dir), (1.0, 0.0, 0.0))
    else:
        hx = v_norm(cr)
    # make sure the knee flexes backwards only (positive Rx)
    r_ul = basis(hx, v_mul(a_dir, -1.0), v_cross(hx, v_mul(a_dir, -1.0)))
    r_ll = basis(hx, v_mul(d_dir, -1.0), v_cross(hx, v_mul(d_dir, -1.0)))
    ul_local = m_mul(m_T(r_par), r_ul)
    ll_local = m_mul(m_T(r_ul), r_ll)
    return decompose(ul_local), decompose(ll_local), r_ll


# --------------------------------------------------------------------------- channel solving

NEUTRAL = (0.0, 0.0, 0.0)


BALANCE_GAIN = (0.55, 0.45)      # (lateral, fore-aft) fraction of the centre-of-mass error removed
BALANCE_LIMIT = (0.070, 0.050)   # metres; keeps authored travel/lunge distances readable


def support_centre(rig, k):
    """Centre of the support polygon on the floor plane (root frame): feet that are lifted carry little weight."""
    fl, fr = k["fl"], k["fr"]
    wl = max(0.06, 1.0 - min(1.0, max(0.0, fl[2]) / 0.10))
    wr = max(0.06, 1.0 - min(1.0, max(0.0, fr[2]) / 0.10))
    return ((wl * fl[0] + wr * fr[0]) * rig.w / (wl + wr), (wl * fl[1] + wr * fr[1]) / (wl + wr))


def com_projection(rig, k):
    """Floor projection of the body's centre of mass: pelvis offset plus the forward shift of the leaned torso."""
    O = k["O"]
    return (O[0], O[2] + 0.30 * rig.h * math.sin(0.55 * k["lean"] * D2R))


def balance_shift(rig, k):
    """Pelvis correction (dx, dz) that moves the COM projection toward the support centre.

    Weight sits over the planted foot while the other leg kicks or steps, and travels with the lead foot on a lunge.
    The feet are IK-planted in world space, so shifting the root changes only how the body is carried over them.
    """
    sx, sz = support_centre(rig, k)
    cx, cz = com_projection(rig, k)
    dx = max(-BALANCE_LIMIT[0], min(BALANCE_LIMIT[0], (sx - cx) * BALANCE_GAIN[0]))
    dz = max(-BALANCE_LIMIT[1], min(BALANCE_LIMIT[1], (sz - cz) * BALANCE_GAIN[1]))
    return dx, dz


def solve_pose(rig, k):
    """Solve a full-body pose from one fully-specified channel dict. Returns (pose, root_offset)."""
    O = k["O"]
    yaw, tw, lean, roll = k["yaw"], k["tw"], k["lean"], k["roll"]
    if not k.get("nobalance"):
        bdx, bdz = balance_shift(rig, k)
        O = (O[0] + bdx, O[1], O[2] + bdz)
    hp = k.get("hp", lean * 0.45)
    pose = {}
    r_h = euler(hp, yaw, k.get("hroll", 0.0))
    p_h = rig.off["Hips"]
    pose["Hips"] = (hp, yaw, k.get("hroll", 0.0))
    # spine distribution (lean forward / twist / side-bend)
    shares = (("Spine", 0.30), ("Spine1", 0.35), ("Spine2", 0.35))
    r_cur, p_cur = r_h, p_h
    for name, sh in shares:
        ang = (lean * (1.0 - 0.45) * sh * 1.0 + 0.0, tw * sh, roll * sh)
        pose[name] = ang
        p_cur = v_add(p_cur, m_vec(r_cur, rig.off[name]))
        r_cur = m_mul(r_cur, euler(*ang))
    r_s2, p_s2 = r_cur, p_cur
    yaw_tot = yaw + tw
    pose["Neck"] = (-lean * 0.20, -yaw_tot * 0.34 + k.get("look", 0.0) * 0.4, -roll * 0.25)
    pose["Head"] = (-lean * 0.32 + 2.0, -yaw_tot * 0.40 + k.get("look", 0.0) * 0.6, -roll * 0.30)
    aim = rot_y(yaw_tot)
    m_pt = v_add(p_s2, m_vec(r_s2, (0.0, rig.neck_up, 0.0)))

    # ---- right (weapon) arm
    blade = v_norm(m_vec(aim, k["blade"]))
    hand_t = v_add(m_pt, m_vec(aim, v_mul(k["hand"], rig.h)))
    sh_r = v_add(p_s2, m_vec(r_s2, v_add(rig.off["R_Clavicle"], rig.off["R_UpperArm"])))
    ua, la, r_la, hand_pos = _solve_arm(rig, -1, sh_r, r_s2, hand_t, (-0.55, -1.0, -0.25))
    pose["R_Clavicle"] = NEUTRAL
    pose["R_UpperArm"], pose["R_LowerArm"] = ua, la
    roll_up = k.get("wrist", 0.0)
    up_hint = m_vec(m_mul(rot_z(0.0), basis((1, 0, 0), (0, 1, 0), (0, 0, 1))), (0.0, 1.0, 0.0))
    # roll the edge-up hint around the blade axis
    c, s = math.cos(roll_up * D2R), math.sin(roll_up * D2R)
    side_v = v_cross(up_hint, blade)
    up_r = v_add(v_mul(up_hint, c), v_mul(side_v, s))
    by = v_norm(v_sub(up_r, v_mul(blade, v_dot(up_r, blade))), (0.0, 1.0, 0.0))
    bx = v_cross(by, blade)
    r_hand_w = basis(bx, by, blade)
    pose["R_Hand"] = decompose(m_mul(m_T(r_la), r_hand_w))

    # ---- left (off) arm
    two = k.get("two", 0.0)
    grip_pos = v_add(hand_pos, v_add(v_mul(blade, -k.get("gap", 0.28)), (0.0, -0.02, 0.0)))
    free_t = v_add(m_pt, m_vec(aim, v_mul(k["off"], rig.h)))
    off_t = v_lerp(free_t, grip_pos, two)
    dual = k.get("dual", 0.0) > 0.5
    if dual:
        off_t = v_add(m_pt, m_vec(aim, v_mul(k["hand_l"], rig.h)))
    sh_l = v_add(p_s2, m_vec(r_s2, v_add(rig.off["L_Clavicle"], rig.off["L_UpperArm"])))
    ua, la, r_lla, _ = _solve_arm(rig, 1, sh_l, r_s2, off_t, (0.55, -1.0, -0.25))
    pose["L_Clavicle"] = NEUTRAL
    pose["L_UpperArm"], pose["L_LowerArm"] = ua, la
    if dual:
        bl = v_norm(m_vec(aim, k["blade_l"]))
        cw, sw_ = math.cos(-roll_up * D2R), math.sin(-roll_up * D2R)
        side_l = v_cross(up_hint, bl)
        up_l = v_add(v_mul(up_hint, cw), v_mul(side_l, sw_))
        by_l = v_norm(v_sub(up_l, v_mul(bl, v_dot(up_l, bl))), (0.0, 1.0, 0.0))
        bx_l = v_cross(by_l, bl)
        pose["L_Hand"] = decompose(m_mul(m_T(r_lla), basis(bx_l, by_l, bl)))
    elif two > 0.5:
        # hand wraps the shaft: rotate palm toward the blade axis
        pose["L_Hand"] = decompose(m_mul(m_T(r_lla), basis(v_cross((0.0, 1.0, 0.0), blade) if abs(blade[1]) < 0.95 else (1.0, 0.0, 0.0),
                                                           (0.0, 1.0, 0.0) if abs(blade[1]) < 0.95 else (0.0, 0.0, 1.0), blade)))
        lx, ly, lz = pose["L_Hand"]
        pose["L_Hand"] = (max(-70.0, min(70.0, lx)), max(-70.0, min(70.0, ly)), max(-70.0, min(70.0, lz)))
    else:
        pose["L_Hand"] = (8.0, -6.0, 6.0)

    # ---- legs (IK-planted on the floor plane)
    ground_y = -O[1]
    for side, pre, key_f, key_y in ((1, "L", "fl", "fyl"), (-1, "R", "fr", "fyr")):
        fx, fz, lift = k[key_f]
        fyaw = k[key_y]
        p_hip = v_add(p_h, m_vec(r_h, rig.off[pre + "_UpperLeg"]))
        tgt = (fx * rig.w - O[0], ground_y + rig.ankle_h + lift, fz - O[2])
        pole = m_vec(rot_y(fyaw), (side * 0.22, 0.0, 1.0))
        ul, ll, r_ll = _solve_leg(rig, p_hip, r_h, tgt, pole)
        pose[pre + "_UpperLeg"], pose[pre + "_LowerLeg"] = ul, ll
        toe = max(-12.0, min(60.0, lift * 95.0)) + k.get("toe_" + pre.lower(), 0.0)
        r_ft = m_mul(rot_y(fyaw), rot_x(toe))
        pose[pre + "_Foot"] = decompose(m_mul(m_T(r_ll), r_ft))
    if k.get("spin", 0.0):
        pose["Root"] = (0.0, k["spin"], 0.0)
    return pose, (O[0], O[1], O[2])


# --------------------------------------------------------------------------- fighting styles

# kind_map overrides which choreography archetype a move uses for a fighter.
STYLES = {
    "mireille": dict(hold="two", gap=0.30, py0=-26.0, tw0=12.0, lead="L", stride=0.26, width=0.17, stepk=0.7, crouch=-0.045, yawk=0.95, reach=0.40,
                     spin="turn", off=(0.26, -0.08, 0.18), lunge=1.0, rdy_az=-8.0, rdy_el=24.0, kind_map={}),
    "lisette": dict(hold="one", gap=0.0, py0=-20.0, tw0=8.0, lead="L", stride=0.30, width=0.20, crouch=-0.115, yawk=1.05, reach=0.36,
                    spin="spin", off=(0.34, -0.14, 0.10), lunge=1.15, rdy_az=-6.0, rdy_el=22.0,
                    kind_map={"grapple": "cord_whip", "arc_kick": "cartwheel", "down_strike": "stomp", "back_strike": "retreat_cut", "air_slash": "air_spin", "style_art": "cartwheel", "style_break": "clamp"}),
    "isolde": dict(hold="one", gap=0.0, py0=36.0, tw0=-26.0, lead="R", stride=0.34, width=0.15, stepk=0.8, crouch=-0.035, yawk=0.70, reach=0.43,
                   spin="turn", off=(0.38, 0.14, -0.20), lunge=1.1, rdy_az=2.0, rdy_el=18.0,
                   kind_map={"down_strike": "plunge", "light_1": "jab", "light_2": "jab", "heavy_cleave": "overhead", "heavy_follow": "thrust", "style_art": "passata", "style_break": "overhead"}),
    "akane": dict(hold="two", gap=0.30, py0=-18.0, tw0=8.0, lead="L", stride=0.20, width=0.21, stepk=0.55, crouch=-0.135, yawk=1.30, reach=0.40,
                  spin="turn", off=(0.26, -0.10, 0.14), lunge=0.85, rdy_az=-12.0, rdy_el=38.0,
                  kind_map={"grapple": "bear_slam", "arc_kick": "axe_kick", "down_strike": "quake", "light_1": "slash_a", "light_3": "overhead", "back_strike": "shoulder_bash", "air_slash": "air_smash", "heavy_follow": "overhead", "style_art": "quake", "style_break": "shoulder_bash"}),
    "seraphine": dict(hold="two", gap=0.26, py0=-22.0, tw0=10.0, lead="L", stride=0.26, width=0.17, stepk=0.7, crouch=-0.06, yawk=1.00, reach=0.40,
                      spin="turn", off=(0.28, -0.06, 0.16), lunge=1.0, rdy_az=-6.0, rdy_el=30.0,
                      kind_map={"down_strike": "plunge", "back_strike": "retreat_cut", "air_slash": "air_dive", "heavy_follow": "rising", "style_art": "dive", "style_break": "overhead"}),
    "nyx": dict(hold="two", gap=0.34, py0=-30.0, tw0=14.0, lead="L", stride=0.30, width=0.20, stepk=0.85, crouch=-0.07, yawk=1.20, reach=0.42,
                spin="spin", off=(0.28, -0.04, 0.12), lunge=0.9, rdy_az=-16.0, rdy_el=34.0,
                kind_map={"grapple": "cord_whip", "arc_kick": "vault", "down_strike": "stomp", "light_1": "slash_a", "heavy_cleave": "harvest", "light_3": "orbit", "heavy_follow": "harvest", "style_art": "vault", "style_break": "hook"}),
    "vesper": dict(hold="one", gap=0.0, py0=52.0, tw0=-34.0, lead="R", stride=0.52, width=0.12, crouch=-0.07, yawk=0.55, reach=0.45,
                   spin="turn", off=(0.42, 0.20, -0.30), lunge=1.25, rdy_az=4.0, rdy_el=10.0,
                   kind_map={"arc_kick": "circle", "down_strike": "plunge", "light_1": "jab", "light_2": "jab", "light_3": "fleche", "sidestep_slash": "circle", "heavy_cleave": "overhead", "heavy_follow": "fleche", "style_art": "feint", "style_break": "flourish"}),
    # --- v0.00.0.15 fighters
    # Zaelith: Dark-elven blade dancer. Twin recurved sabres, low crouching sway stance, off-hand blade mirrors the main
    # blade ~3 frames late (left hand follows right: scissor / cascade cuts), pirouettes carry her through the strikes.
    "zaelith": dict(hold="dual", gap=0.0, py0=-32.0, tw0=12.0, lead="L", stride=0.36, width=0.18, stepk=0.95, crouch=-0.10, yawk=1.10, reach=0.38,
                    spin="spin", off=(0.30, -0.10, 0.12), lunge=1.10, rdy_az=-22.0, rdy_el=-10.0, dual_lag=3.0, dual_drop=0.20,
                    kind_map={"grapple": "cord_whip", "arc_kick": "pirouette", "down_strike": "plunge", "light_3": "pirouette", "heavy_cleave": "x_cut", "back_strike": "retreat_cut", "air_slash": "air_spin",
                              "style_art": "pirouette", "style_break": "x_cut", "heavy_follow": "x_cut"}),
    # Marazel: staff mage-brawler. Long two-hand quarterstaff grip (wide hand gap), upright guard, windmill twirls.
    "marazel": dict(hold="two", gap=0.58, py0=-24.0, tw0=10.0, lead="L", stride=0.28, width=0.19, stepk=0.8, crouch=-0.075, yawk=1.10, reach=0.40,
                    spin="turn", off=(0.26, -0.06, 0.16), lunge=0.95, rdy_az=-10.0, rdy_el=52.0,
                    kind_map={"grapple": "cord_whip", "arc_kick": "windmill", "down_strike": "plunge", "light_3": "windmill", "heavy_follow": "windmill", "style_art": "windmill", "style_break": "shoulder_bash",
                              "air_slash": "air_dive", "back_strike": "retreat_cut"}),
    # Caelithe: elven spear paladin. Long reach, narrow lunging line, planted rear leg, vaulting perch strike.
    "caelithe": dict(hold="two", gap=0.52, py0=-30.0, tw0=14.0, lead="L", stride=0.38, width=0.16, stepk=0.95, crouch=-0.075, yawk=0.85, reach=0.43,
                     spin="turn", off=(0.28, -0.06, 0.16), lunge=1.20, rdy_az=-4.0, rdy_el=10.0,
                     kind_map={"arc_kick": "pole_vault", "down_strike": "plunge", "light_1": "jab", "light_2": "jab", "light_3": "thrust", "heavy_thrust": "fleche", "heavy_cleave": "overhead",
                               "special_wave": "javelin", "dash_strike": "fleche", "heavy_follow": "thrust", "air_slash": "air_dive",
                               "style_art": "pole_vault", "style_break": "overhead"}),
}

DEFAULT_KIND = {
    "light_1": "slash_a", "light_2": "slash_b", "light_3": "finisher", "sidestep_slash": "circle",
    "heavy_cleave": "overhead", "heavy_thrust": "thrust", "kick_break": "kick", "special_wave": "cast",
    "special_launcher": "rising", "super_rites": "super", "back_strike": "retreat_cut", "low_sweep": "sweep",
    "air_slash": "air", "guard_counter": "riposte", "dash_strike": "dash_cut",
    "heavy_follow": "follow_spin", "rising_kick": "kick_rise", "juggle_cut": "juggle", "ex_special": "ex_burst",
    "style_art": "whirl", "style_break": "cross", "down_strike": "plunge", "arc_kick": "roundhouse", "grapple": "hip_throw",
}

EASE = {
    "lin": lambda u: u,
    "io": lambda u: u * u * u * (u * (u * 6.0 - 15.0) + 10.0),
    "in": lambda u: u ** 2.3,
    "out": lambda u: 1.0 - (1.0 - u) ** 2.3,
    "snap": lambda u: u ** 3.4,
}


def _dual_channels(blade, hand, drop):
    """Off-hand twin blade = main blade mirrored across the sagittal plane (and held a touch lower)."""
    return {"dual": 1.0, "blade_l": v_norm((-blade[0], blade[1] - drop, blade[2])), "hand_l": (-hand[0], hand[1], hand[2])}


class Ctx:
    """Resolved per-fighter context used to author keys."""

    def __init__(self, cid):
        st = STYLES.get(cid, STYLES["mireille"])
        self.cid = cid
        self.st = st
        self.rig = Rig(cid)
        self.lead = st["lead"]
        self.sgn = 1.0 if self.lead == "L" else -1.0  # side of the lead foot
        self.py0, self.tw0 = st["py0"], st["tw0"]
        self.tot0 = self.py0 + self.tw0
        self.az0 = st["rdy_az"]
        self.two = 1.0 if st["hold"] == "two" else 0.0

    def key(self, az=None, el=None, reach=None, yawk=None, lean=4.0, dy=None, ox=0.0, oz=0.0, step=0.0, rear=0.0,
            lift_l=0.0, lift_r=0.0, lat=0.0, roll=0.0, wrist=0.0, off=None, two=None, spin=0.0, hand_dz=0.0,
            hand_dy=0.0, hand_dx=0.0, look=0.0, hroll=0.0, wide=1.0, twist_bias=0.0, **extra):
        st = self.st
        az = self.az0 if az is None else az
        el = st["rdy_el"] if el is None else el
        reach = st["reach"] if reach is None else reach
        yawk = st["yawk"] if yawk is None else yawk
        dy = st["crouch"] if dy is None else dy
        # kinetic chain: total torso yaw follows blade azimuth, split pelvis 62% / torso 38%
        tot = self.tot0 + (az - self.az0) * yawk
        pel = self.py0 + (tot - self.tot0) * 0.62
        tw = self.tw0 + (tot - self.tot0) * 0.38 + twist_bias
        az_rel = az - (pel + tw)
        blade = dir_from_angles(az_rel, el)
        hd = dir_from_angles(az_rel * 0.55 - 7.0, el * 0.5 - 8.0)
        hand = (hd[0] * reach - 0.09 + hand_dx, hd[1] * reach + hand_dy, max(0.06, hd[2] * reach + hand_dz))
        w = st["width"] * wide
        sgn = self.sgn
        stride = st["stride"]
        lead_z = stride * 0.5 + step * st.get("stepk", 1.0)
        rear_z = -stride * 0.5 + rear
        if self.lead == "L":
            fl = (w * 0.5 + lat, lead_z, lift_l)
            fr = (-w * 0.55 + lat, rear_z, lift_r)
        else:
            fr = (-w * 0.5 + lat, lead_z, lift_r)
            fl = (w * 0.55 + lat, rear_z, lift_l)
        fyl = pel * 0.35 + 14.0
        fyr = pel * 0.35 - 14.0
        k = dict(yaw=pel, tw=tw, lean=lean, roll=roll, O=(ox, dy, oz), blade=blade, hand=hand, wrist=wrist,
                 off=off if off is not None else st["off"], two=self.two if two is None else two, gap=st["gap"] or 0.28,
                 fl=fl, fr=fr, fyl=fyl, fyr=fyr, spin=spin, look=look, hroll=hroll)
        k.update(extra)
        if st.get("hold") == "dual":
            k.update(_dual_channels(blade, hand, st.get("dual_drop", 0.0)))
        return k


def ready(ctx, breathe=0.0):
    return ctx.key(lean=3.5 + breathe, dy=ctx.st["crouch"] - breathe * 0.004)


def _times(md, total):
    S, A = md["startup"], md["active"]
    return {
        "r": 0.0, "a": S * 0.42, "w": max(S * 0.42 + 0.5, S - 1.4), "h": S + A * 0.30, "f": S + A + 1.5,
        "e": float(total),
        "m": S + A * 0.65,
    }


def build_clip(cid, move_id, md):
    """Return sorted list of (frame, ease, key) for a move."""
    ctx = Ctx(cid)
    st = ctx.st
    kind = st["kind_map"].get(move_id, DEFAULT_KIND.get(move_id, "slash_a"))
    total = md["startup"] + md["active"] + md["recovery"]
    T = _times(md, total)
    lg = st["lunge"]
    R0 = ready(ctx)
    k = ctx.key
    ks = []  # (symbol|frame, ease, key)

    def add(t, ease, key):
        ks.append((T[t] if isinstance(t, str) else float(t), ease, key))

    add("r", "io", R0)
    big = st["yawk"] >= 1.2

    if kind == "slash_a":  # right-to-left horizontal / diagonal cut, hip driven
        add("a", "io", k(az=-10, el=ctx.st["rdy_el"] + 12, lean=2.0, oz=-0.03, rear=-0.02, reach=0.34))
        add("w", "io", k(az=-78, el=16, lean=2.5, oz=-0.07, reach=0.40, step=-0.03, hand_dy=0.03, wrist=0))
        add("h", "in", k(az=8, el=-4, lean=9.0, oz=0.14 * lg, step=0.20 * lg, reach=0.46, dy=st["crouch"] - 0.03))
        add("f", "out", k(az=62, el=-14, lean=7.0, oz=0.18 * lg, step=0.22 * lg, reach=0.42, lift_r=0.03))
    elif kind == "slash_b":  # backhand return cut, left-to-right
        add("a", "io", k(az=40, el=14, lean=3.0, oz=-0.02, reach=0.30))
        add("w", "io", k(az=70, el=22, lean=3.5, oz=-0.05, reach=0.34, wrist=15))
        add("h", "in", k(az=-12, el=-2, lean=8.0, oz=0.15 * lg, step=0.22 * lg, reach=0.47, lift_r=0.04))
        add("f", "out", k(az=-66, el=10, lean=6.0, oz=0.20 * lg, step=0.25 * lg, reach=0.40, lift_r=0.06))
    elif kind == "jab":  # quick extended thrust / flick (fencers)
        add("a", "io", k(az=-6, el=14, reach=0.20, lean=1.5, oz=-0.04, rear=-0.03))
        add("w", "io", k(az=-4, el=10, reach=0.15, lean=1.0, oz=-0.07, step=-0.04))
        add("h", "snap", k(az=2, el=2, reach=0.50, lean=9.0, oz=0.20 * lg, step=0.26 * lg, dy=st["crouch"] - 0.05, yawk=0.4))
        add("f", "out", k(az=6, el=0, reach=0.46, lean=8.0, oz=0.24 * lg, step=0.28 * lg, dy=st["crouch"] - 0.05, yawk=0.4))
    elif kind == "fleche":  # flying fencing attack: big committed lunge with rear leg trailing
        add("a", "io", k(az=0, el=16, reach=0.22, lean=1.0, oz=-0.06, dy=st["crouch"] - 0.06))
        add("w", "io", k(az=-3, el=12, reach=0.16, lean=0.5, oz=-0.10, dy=st["crouch"] - 0.10, step=-0.05))
        add("h", "snap", k(az=4, el=-2, reach=0.52, lean=16.0, oz=0.46 * lg, step=0.62 * lg, rear=0.30, lift_l=0.10, dy=st["crouch"] - 0.12, yawk=0.4))
        add("f", "out", k(az=10, el=-6, reach=0.48, lean=14.0, oz=0.54 * lg, step=0.64 * lg, rear=0.42, lift_l=0.20, dy=st["crouch"] - 0.12, yawk=0.4))
    elif kind == "finisher":  # pivoting heavy sweep with full-body turn
        add("a", "io", k(az=-20, el=24, lean=2, oz=-0.04, reach=0.34))
        add("w", "io", k(az=-118, el=30, lean=3, oz=-0.08, reach=0.40, step=-0.04, yawk=1.0))
        add("h", "in", k(az=24, el=-8, lean=10, oz=0.17 * lg, step=0.22 * lg, reach=0.47, spin=0.0))
        add("f", "out", k(az=118, el=-12, lean=8, oz=0.24 * lg, step=0.26 * lg, reach=0.43, lift_r=0.08, spin=0.0))
    elif kind == "circle":  # sidestep-driven rising diagonal cut
        add("a", "io", k(az=-30, el=-26, lean=7, oz=-0.02, dy=st["crouch"] - 0.07, reach=0.33, lat=0.05))
        add("w", "io", k(az=-72, el=-40, lean=8, oz=-0.04, dy=st["crouch"] - 0.10, reach=0.38, lat=0.10, wide=1.2))
        add("h", "in", k(az=6, el=18, lean=5, oz=0.12 * lg, step=0.16 * lg, reach=0.47, lat=0.04))
        add("f", "out", k(az=58, el=52, lean=0, oz=0.15 * lg, step=0.18 * lg, reach=0.42, dy=st["crouch"] + 0.02, lift_r=0.06))
    elif kind in ("overhead", "air_smash"):  # two-hand/one-hand chopping overhead
        wr = 90.0
        add("a", "io", k(az=-6, el=48, lean=-2, oz=-0.04, reach=0.36, wrist=wr * 0.4, dy=st["crouch"] + 0.02))
        add("w", "io", k(az=-4, el=96 if big else 82, lean=-6, oz=-0.08, reach=0.40, hand_dy=0.14, wrist=wr, dy=st["crouch"] + 0.05, step=-0.04))
        add("h", "in", k(az=2, el=-30, lean=15, oz=0.13 * lg, step=0.22 * lg, reach=0.46, wrist=wr, dy=st["crouch"] - 0.07))
        add("f", "out", k(az=4, el=-52, lean=19, oz=0.15 * lg, step=0.24 * lg, reach=0.43, wrist=wr, dy=st["crouch"] - 0.09))
    elif kind == "harvest":  # wide low horizontal scythe harvest
        add("a", "io", k(az=-20, el=10, lean=4, oz=-0.03, reach=0.36))
        add("w", "io", k(az=-96, el=2, lean=6, oz=-0.08, reach=0.40, yawk=1.3, dy=st["crouch"] - 0.04))
        add("h", "in", k(az=10, el=-12, lean=10, oz=0.14 * lg, step=0.20 * lg, reach=0.46, dy=st["crouch"] - 0.07))
        add("f", "out", k(az=100, el=-8, lean=8, oz=0.20 * lg, step=0.24 * lg, reach=0.42, lift_r=0.06))
    elif kind == "orbit":  # scythe orbit around the body, 360 degree sweep
        add("a", "io", k(az=-30, el=18, lean=3, reach=0.36, oz=-0.03))
        add("w", "io", k(az=-110, el=10, lean=5, reach=0.40, oz=-0.07, dy=st["crouch"] - 0.04))
        add("h", "in", k(az=20, el=-4, lean=9, reach=0.46, oz=0.14 * lg, step=0.18 * lg, spin=180))
        add("f", "out", k(az=140, el=0, lean=6, reach=0.42, oz=0.2 * lg, step=0.2 * lg, lift_r=0.05, spin=330))
    elif kind == "thrust":  # full lunge, point-forward
        add("a", "io", k(az=-6, el=20, reach=0.22, lean=1, oz=-0.05, dy=st["crouch"] - 0.04))
        add("w", "io", k(az=-8, el=16, reach=0.14, lean=0, oz=-0.09, dy=st["crouch"] - 0.07, step=-0.05, wide=1.1))
        add("h", "snap", k(az=2, el=3, reach=0.52, lean=14, oz=0.34 * lg, step=0.52 * lg, rear=0.04, dy=st["crouch"] - 0.11, yawk=0.4))
        add("f", "out", k(az=4, el=0, reach=0.50, lean=13, oz=0.38 * lg, step=0.54 * lg, rear=0.08, dy=st["crouch"] - 0.12, yawk=0.4))
    elif kind == "kick":  # guard-break: weapon tucked, rear/lead leg snap kick
        kick_l = ctx.lead == "R"  # kick with the rear leg
        lk = "lift_l" if kick_l else "lift_r"
        add("a", "io", k(az=-4, el=30, lean=-3, reach=0.26, oz=-0.05))
        w_ = k(az=-4, el=30, lean=-4, reach=0.26, oz=-0.08, hroll=0)
        w_["fl" if kick_l else "fr"] = (0.30 if kick_l else -0.30, 0.10, 0.32)
        add("w", "io", w_)
        h_ = k(az=-2, el=24, lean=-10, reach=0.30, oz=0.04 * lg, dy=st["crouch"] + 0.03)
        h_["fl" if kick_l else "fr"] = (0.16 if kick_l else -0.16, 0.92, 0.82)
        add("h", "snap", h_)
        f_ = k(az=0, el=24, lean=-12, reach=0.30, oz=0.08 * lg, dy=st["crouch"] + 0.03)
        f_["fl" if kick_l else "fr"] = (0.16 if kick_l else -0.16, 1.00, 0.80)
        add("f", "out", f_)
        add(T["f"] + (T["e"] - T["f"]) * 0.35, "io", k(az=-4, el=26, lean=0, reach=0.28, step=0.1))
    elif kind == "cast":  # projectile release: draw back, then drive the blade through
        add("a", "io", k(az=-28, el=10, lean=1, reach=0.34, oz=-0.03))
        add("w", "io", k(az=-92, el=8, lean=2, reach=0.40, oz=-0.07, dy=st["crouch"] - 0.04))
        add("h", "in", k(az=4, el=12, lean=9, reach=0.50, oz=0.12 * lg, step=0.18 * lg, dy=st["crouch"] - 0.05))
        add("f", "out", k(az=36, el=16, lean=8, reach=0.46, oz=0.16 * lg, step=0.2 * lg, two=0.0))
    elif kind == "rising":  # explosive low-to-high launcher
        add("a", "io", k(az=-18, el=-24, lean=9, reach=0.34, dy=st["crouch"] - 0.09, oz=-0.03))
        add("w", "io", k(az=-44, el=-52, lean=13, reach=0.40, dy=st["crouch"] - 0.15, oz=-0.06, wide=1.15))
        add("h", "in", k(az=8, el=32, lean=-2, reach=0.48, dy=st["crouch"] + 0.06, oz=0.13 * lg, step=0.2 * lg, lift_r=0.08))
        add("f", "out", k(az=14, el=78, lean=-10, reach=0.44, dy=st["crouch"] + 0.15, oz=0.14 * lg, step=0.18 * lg, lift_l=0.16, lift_r=0.18, wrist=40))
    elif kind == "retreat_cut":  # skip backwards while flicking a counter cut
        add("a", "io", k(az=-6, el=24, lean=-1, reach=0.32, oz=-0.02))
        add("w", "io", k(az=-60, el=34, lean=-3, reach=0.38, oz=-0.12, step=-0.14, rear=-0.12, dy=st["crouch"] + 0.02))
        add("h", "in", k(az=6, el=0, lean=2, reach=0.46, oz=-0.20, step=-0.10, rear=-0.30, lift_r=0.04))
        add("f", "out", k(az=50, el=-8, lean=3, reach=0.42, oz=-0.26, step=-0.06, rear=-0.34))
    elif kind == "shoulder_bash":  # Akane: haft check + shoulder charge backwards-driven recoil
        add("a", "io", k(az=-20, el=40, lean=6, reach=0.30, oz=-0.03))
        add("w", "io", k(az=-54, el=24, lean=10, reach=0.34, oz=-0.08, dy=st["crouch"] - 0.04, step=-0.06))
        add("h", "in", k(az=18, el=14, lean=12, reach=0.40, oz=0.06, step=0.16))
        add("f", "out", k(az=36, el=12, lean=10, reach=0.38, oz=0.10, step=0.16))
    elif kind == "sweep":  # low spinning leg-cutter / ground sweep
        add("a", "io", k(az=-30, el=-10, lean=10, reach=0.34, dy=st["crouch"] - 0.12, oz=-0.02))
        add("w", "io", k(az=-95, el=-26, lean=18, reach=0.40, dy=st["crouch"] - 0.24, oz=-0.05, wide=1.5, step=-0.02))
        add("h", "in", k(az=10, el=-34, lean=22, reach=0.48, dy=st["crouch"] - 0.30, oz=0.12 * lg, wide=1.6, step=0.18 * lg, lift_r=0.0))
        add("f", "out", k(az=100, el=-28, lean=20, reach=0.44, dy=st["crouch"] - 0.28, oz=0.16 * lg, wide=1.7, step=0.10, lift_r=0.04))
    elif kind in ("air", "air_spin", "air_dive"):
        tuck = 0.26
        add("a", "io", k(az=-20, el=34, lean=6, reach=0.34, lift_l=tuck, lift_r=tuck * 0.8, dy=st["crouch"] + 0.10))
        add("w", "io", k(az=-74, el=44, lean=8, reach=0.38, lift_l=tuck, lift_r=tuck * 1.2, dy=st["crouch"] + 0.10))
        add("h", "in", k(az=6, el=-18 if kind != "air_dive" else -52, lean=14, reach=0.47, lift_l=0.20, lift_r=0.28, dy=st["crouch"] + 0.06,
                         spin=0.0 if kind != "air_spin" else 120))
        add("f", "out", k(az=48, el=-26 if kind != "air_dive" else -66, lean=16, reach=0.43, lift_l=0.16, lift_r=0.26, dy=st["crouch"] + 0.06,
                          spin=0.0 if kind != "air_spin" else 280))
    elif kind == "riposte":  # parry-deflect then punish
        add("a", "io", k(az=-24, el=40, lean=-2, reach=0.30, oz=-0.04, dy=st["crouch"] - 0.02))
        add("w", "io", k(az=24, el=52, lean=-3, reach=0.30, oz=-0.07, dy=st["crouch"] - 0.04, step=-0.04, wrist=30))
        add("h", "in", k(az=-6, el=4, lean=10, reach=0.48, oz=0.17 * lg, step=0.30 * lg, dy=st["crouch"] - 0.06, yawk=0.6))
        add("f", "out", k(az=-18, el=0, lean=10, reach=0.44, oz=0.20 * lg, step=0.32 * lg, dy=st["crouch"] - 0.06, yawk=0.6))
    elif kind == "dash_cut":  # long low rushing slash
        add("a", "io", k(az=-30, el=10, lean=14, reach=0.34, oz=0.02, dy=st["crouch"] - 0.06))
        add("w", "io", k(az=-82, el=6, lean=18, reach=0.38, oz=0.04, step=0.10, rear=-0.12, dy=st["crouch"] - 0.12))
        add("h", "in", k(az=8, el=-2, lean=24, reach=0.48, oz=0.24 * lg, step=0.46 * lg, rear=-0.22, dy=st["crouch"] - 0.14, lift_l=0.0))
        add("f", "out", k(az=60, el=-8, lean=20, reach=0.43, oz=0.30 * lg, step=0.50 * lg, rear=-0.12, dy=st["crouch"] - 0.12))
    elif kind == "follow_spin":  # K,K follow-up: full-body pivot, weapon travels low-right -> high-left, back leg drives
        add("a", "io", k(az=-30, el=-8, lean=6, reach=0.34, oz=-0.02, dy=st["crouch"] - 0.03))
        add("w", "io", k(az=-124, el=-16, lean=10, reach=0.40, oz=-0.05, yawk=1.4, dy=st["crouch"] - 0.07, step=-0.04, wide=1.15))
        add("h", "in", k(az=22, el=6, lean=12, reach=0.47, oz=0.16 * lg, step=0.22 * lg, spin=210.0, dy=st["crouch"] - 0.05))
        add("f", "out", k(az=112, el=14, lean=9, reach=0.43, oz=0.20 * lg, step=0.24 * lg, spin=360.0, lift_r=0.06))
    elif kind == "kick_rise":  # forward+L: chamber the knee, hop and whip the heel up through the opponent's chin
        kick_l = ctx.lead == "R"
        pre, post = ("fl", "fr") if kick_l else ("fr", "fl")
        sx = 1.0 if kick_l else -1.0
        add("a", "io", k(az=-30, el=36, lean=2, reach=0.28, oz=-0.04, dy=st["crouch"] - 0.04))
        w_ = k(az=-48, el=44, lean=-6, reach=0.26, oz=-0.06, dy=st["crouch"] - 0.02)
        w_[pre] = (0.12 * sx, 0.28, 0.30)
        add("w", "io", w_)
        h_ = k(az=-40, el=40, lean=-18, reach=0.28, oz=0.06 * lg, dy=st["crouch"] + 0.07, roll=-4.0 * sx)
        h_[pre] = (0.07 * sx, 0.62, 0.96)
        add("h", "snap", h_)
        f_ = k(az=-30, el=36, lean=-24, reach=0.28, oz=0.10 * lg, dy=st["crouch"] + 0.13, roll=-6.0 * sx)
        f_[pre] = (0.02 * sx, 0.40, 1.12)
        add("f", "out", f_)
        add(T["f"] + (T["e"] - T["f"]) * 0.5, "io", k(az=-10, el=28, lean=2, reach=0.30, dy=st["crouch"] + 0.02))
    elif kind == "juggle":  # air-combo flurry: body floats up, knees tuck, alternating fast cuts on every contact frame
        hits_j = list(md.get("multi_hits", (md["startup"],)))
        add("a", "io", k(az=-40, el=34, lean=4, reach=0.34, dy=st["crouch"] + 0.08, lift_l=0.16, lift_r=0.20))
        add("w", "io", k(az=-64, el=40, lean=5, reach=0.38, dy=st["crouch"] + 0.14, lift_l=0.22, lift_r=0.28, step=-0.02))
        for i, hf in enumerate(hits_j):
            sg = 1 if i % 2 == 0 else -1
            add(hf, "in", k(az=52 * sg, el=14 + 12 * (i % 2), lean=7, reach=0.46, oz=0.10 * lg, step=0.14 * lg,
                            dy=st["crouch"] + 0.16, lift_l=0.20 + 0.04 * i, lift_r=0.28, wrist=20 * sg, spin=60.0 * (i + 1) if st["spin"] == "spin" else 0.0))
        add(hits_j[-1] + 4.0, "out", k(az=30, el=30, lean=3, reach=0.42, dy=st["crouch"] + 0.12, lift_l=0.18, lift_r=0.22))
    elif kind == "ex_burst":  # EX art: coil low, explode upward into a multi-contact whirl, land in a flourish
        hits_e = list(md.get("multi_hits", (md["startup"],)))
        spin_tot = {"lisette": 720.0, "zaelith": 720.0, "marazel": 360.0, "nyx": 360.0, "vesper": 360.0, "mireille": 360.0}.get(ctx.cid, 0.0)
        rise_e = {"seraphine": 0.26, "nyx": 0.12, "isolde": 0.06, "marazel": 0.14, "zaelith": 0.08}.get(ctx.cid, 0.0)
        add("a", "io", k(az=-50, el=-10, lean=14, reach=0.32, dy=st["crouch"] - 0.16, wide=1.3, oz=-0.04))
        add("w", "io", k(az=-96, el=24, lean=-4, reach=0.40, dy=st["crouch"] + 0.04, wide=1.2, oz=-0.06, hand_dy=0.08))
        for i, hf in enumerate(hits_e):
            sg = 1 if i % 2 == 0 else -1
            fr_ = (i + 1) / float(len(hits_e))
            add(hf, "in", k(az=84 * sg, el=(8 if i % 2 == 0 else 26), lean=8, reach=0.47, oz=0.12 * lg, step=0.16 * lg,
                            dy=st["crouch"] + rise_e * (0.5 + 0.5 * math.sin(fr_ * math.pi)), spin=spin_tot * fr_ * 0.9,
                            lift_l=rise_e, lift_r=rise_e, wide=1.15))
        add(hits_e[-1] + 6.0, "out", k(az=30, el=40, lean=0, reach=0.44, dy=st["crouch"] + 0.02, spin=spin_tot, wrist=40))
    elif kind == "whirl":  # 360-degree two-contact whirl: pivot on the lead foot, blade trails the body
        hits_w = list(md.get("multi_hits", (md["startup"],)))
        add("a", "io", k(az=-30, el=24, lean=3, reach=0.34, oz=-0.03, dy=st["crouch"] - 0.04, wide=1.15))
        add("w", "io", k(az=-112, el=14, lean=5, reach=0.40, oz=-0.06, dy=st["crouch"] - 0.07, wide=1.25, yawk=1.3, roll=-4))
        for i, hf in enumerate(hits_w):
            fr_ = (i + 1) / float(len(hits_w))
            add(hf, "in", k(az=(66 if i % 2 == 0 else -58), el=6 + 6 * i, lean=8, reach=0.47, oz=0.10 * lg, step=0.14 * lg,
                            dy=st["crouch"] - 0.03, spin=360.0 * fr_ * 0.88, roll=5, wide=1.15))
        add(hits_w[-1] + 5.0, "out", k(az=30, el=30, lean=2, reach=0.42, spin=360.0, dy=st["crouch"] + 0.01))
    elif kind == "cross":  # two-hand X-cut: raised guard, cross-body diagonal chop, rebound into the return diagonal
        add("a", "io", k(az=-30, el=60, lean=0, reach=0.36, oz=-0.04, wrist=60))
        add("w", "io", k(az=-52, el=98, lean=-7, reach=0.40, hand_dy=0.12, wrist=72, dy=st["crouch"] + 0.04, step=-0.04))
        add("h", "in", k(az=22, el=-40, lean=15, reach=0.46, oz=0.12 * lg, step=0.2 * lg, dy=st["crouch"] - 0.08, wrist=72))
        add(T["f"] + 3.0, "out", k(az=-26, el=34, lean=8, reach=0.44, oz=0.15 * lg, step=0.2 * lg, dy=st["crouch"] - 0.04, wrist=20))
    elif kind == "cartwheel":  # lateral cartwheel cuts: the whole body rolls over the blade, legs trailing
        hits_c = list(md.get("multi_hits", (md["startup"],)))
        add("a", "io", k(az=-20, el=20, lean=8, reach=0.34, dy=st["crouch"] - 0.08, lat=0.06))
        add("w", "io", k(az=-52, el=10, lean=18, roll=-14, dy=st["crouch"] - 0.10, lat=0.12, wide=1.4, reach=0.38))
        for i, hf in enumerate(hits_c):
            sg = 1 if i % 2 == 0 else -1
            fr_ = (i + 1) / float(len(hits_c))
            add(hf, "in", k(az=60 * sg, el=-8 + 18 * (i % 2), lean=22, roll=-20 * sg, reach=0.44, dy=st["crouch"] + 0.12 * (1 if i % 2 else 0.4),
                            lift_l=0.28, lift_r=0.22, lat=0.12 + 0.05 * i, spin=360.0 * fr_ * 0.85, oz=0.06 * lg, wide=1.4))
        add(hits_c[-1] + 5.0, "out", k(az=20, el=30, lean=3, reach=0.40, spin=360.0, dy=st["crouch"]))
    elif kind == "clamp":  # scissors clamp: blades opened wide, then both hands snap shut through the guard
        add("a", "io", k(az=-8, el=14, reach=0.24, lean=4, oz=-0.04, off=(0.20, 0.05, 0.12)))
        add("w", "io", k(az=-40, el=22, reach=0.30, lean=6, oz=-0.07, step=-0.04, off=(0.44, 0.14, 0.06), dy=st["crouch"] - 0.05))
        add("h", "snap", k(az=6, el=0, reach=0.46, lean=10, oz=0.16 * lg, step=0.24 * lg, off=(0.06, -0.06, 0.40), dy=st["crouch"] - 0.07))
        add("f", "out", k(az=10, el=-4, reach=0.44, lean=9, oz=0.20 * lg, step=0.26 * lg, off=(0.04, -0.06, 0.38), dy=st["crouch"] - 0.07))
    elif kind == "passata":  # fencer's passata-sotto: sink onto the front knee, rear arm counterweight, low point
        add("a", "io", k(az=-6, el=18, reach=0.24, lean=2, oz=-0.04, dy=st["crouch"] - 0.06))
        add("w", "io", k(az=-4, el=10, reach=0.16, lean=4, oz=-0.10, dy=st["crouch"] - 0.14, step=-0.05, rear=-0.04))
        add("h", "snap", k(az=2, el=-6, reach=0.52, lean=24, oz=0.40 * lg, step=0.60 * lg, rear=0.10, dy=st["crouch"] - 0.26, yawk=0.4, off=(0.46, -0.10, -0.34)))
        add("f", "out", k(az=3, el=-8, reach=0.50, lean=26, oz=0.42 * lg, step=0.62 * lg, rear=0.12, dy=st["crouch"] - 0.28, yawk=0.4, off=(0.46, -0.10, -0.34)))
    elif kind == "quake":  # leap, hang at the apex, drive the hammer down: mass arrives with the landing
        add("a", "io", k(az=-6, el=60, lean=-4, reach=0.36, dy=st["crouch"] - 0.10, wrist=60))
        add("w", "io", k(az=-4, el=104, lean=-12, reach=0.42, hand_dy=0.16, wrist=90, dy=st["crouch"] + 0.34, lift_l=0.38, lift_r=0.38, step=-0.04))
        add("h", "snap", k(az=2, el=-50, lean=24, reach=0.46, wrist=90, dy=st["crouch"] - 0.20, oz=0.18, step=0.24))
        add("f", "out", k(az=4, el=-58, lean=26, reach=0.44, wrist=90, dy=st["crouch"] - 0.22, oz=0.20, step=0.25))
    elif kind == "dive":  # hop, tuck, then a flying dive-lunge with the trailing leg extended
        add("a", "io", k(az=-8, el=30, lean=3, reach=0.34, dy=st["crouch"] - 0.08))
        add("w", "io", k(az=-10, el=60, lean=-8, reach=0.40, dy=st["crouch"] + 0.30, lift_l=0.30, lift_r=0.34, oz=-0.10, hand_dy=0.10))
        add("h", "snap", k(az=4, el=-30, lean=18, reach=0.50, dy=st["crouch"] + 0.12, lift_l=0.20, lift_r=0.26, oz=0.40 * lg, step=0.20, rear=0.30, yawk=0.5))
        add("f", "out", k(az=6, el=-20, lean=14, reach=0.46, dy=st["crouch"] - 0.05, oz=0.50 * lg, step=0.38 * lg, rear=0.10))
    elif kind == "vault":  # plant the haft low, vault the body around it with a sweeping double kick-cut
        hits_v = list(md.get("multi_hits", (md["startup"],)))
        add("a", "io", k(az=-20, el=-20, lean=10, reach=0.34, dy=st["crouch"] - 0.08))
        add("w", "io", k(az=-30, el=-50, lean=16, reach=0.40, hand_dy=-0.10, dy=st["crouch"] - 0.14, wide=1.3))
        for i, hf in enumerate(hits_v):
            sg = 1 if i % 2 == 0 else -1
            fr_ = (i + 1) / float(len(hits_v))
            add(hf, "in", k(az=80 * sg, el=0, lean=-4, reach=0.47, dy=st["crouch"] + 0.14, lift_l=0.24, lift_r=0.30,
                            spin=360.0 * fr_ * 0.9, roll=10 * sg, oz=0.10 * lg))
        add(hits_v[-1] + 5.0, "out", k(az=30, el=30, spin=360.0, dy=st["crouch"] + 0.04))
    elif kind == "hook":  # scythe hook: reach high, bite the blade in, then drag it back (pulls the target)
        add("a", "io", k(az=-30, el=60, lean=-2, reach=0.34))
        add("w", "io", k(az=-50, el=100, lean=-8, reach=0.42, hand_dy=0.14, dy=st["crouch"] + 0.04, step=-0.05, yawk=1.3))
        add("h", "snap", k(az=30, el=-34, lean=14, reach=0.50, oz=0.10 * lg, step=0.20 * lg))
        add("f", "out", k(az=-10, el=-12, lean=10, reach=0.36, oz=-0.08, step=0.0, rear=-0.12))
    elif kind == "feint":  # feint-lunge, recover the point, then the real fleche on the opponent's reaction
        add(max(1.0, md["startup"] * 0.20), "io", k(az=-6, el=14, reach=0.24, oz=-0.04))
        add(md["startup"] * 0.42, "io", k(az=2, el=6, reach=0.50, lean=6, oz=0.14 * lg, step=0.20 * lg, dy=st["crouch"] - 0.04, yawk=0.4))
        add("w", "io", k(az=-4, el=18, reach=0.20, lean=0, oz=-0.08, step=-0.06, dy=st["crouch"] - 0.02))
        add("h", "snap", k(az=4, el=-4, reach=0.52, lean=16, oz=0.44 * lg, step=0.62 * lg, rear=0.30, lift_l=0.08, dy=st["crouch"] - 0.12, yawk=0.4))
        add("f", "out", k(az=8, el=-6, reach=0.48, lean=14, oz=0.50 * lg, step=0.64 * lg, rear=0.38, lift_l=0.14, dy=st["crouch"] - 0.12, yawk=0.4))
    elif kind == "flourish":  # wrist-driven circular flourish: blade orbits the hand, cuts on the way around
        add("a", "io", k(az=-40, el=30, reach=0.30, wrist=30))
        add("w", "io", k(az=-95, el=44, reach=0.34, wrist=60, lean=2, step=-0.03))
        add("h", "in", k(az=60, el=10, reach=0.46, lean=8, oz=0.12 * lg, step=0.16 * lg, wrist=-30))
        add("m", "io", k(az=138, el=20, reach=0.44, lean=6, oz=0.14 * lg, step=0.18 * lg, wrist=-60))
        add("f", "out", k(az=-24, el=-10, reach=0.42, lean=6, oz=0.16 * lg, step=0.18 * lg, wrist=0, lift_r=0.04))
    elif kind == "x_cut":  # dual blades flare open like wings, then both shear across the target in a scissor X
        add("a", "io", k(az=-40, el=18, lean=2, reach=0.34, oz=-0.04, wide=1.2, dy=st["crouch"] - 0.03))
        add("w", "io", k(az=-118, el=34, lean=-2, reach=0.38, oz=-0.08, step=-0.05, dy=st["crouch"] - 0.06, yawk=1.2, hand_dx=-0.06))
        add("h", "snap", k(az=26, el=-6, lean=14, reach=0.48, oz=0.16 * lg, step=0.24 * lg, dy=st["crouch"] - 0.09, hand_dx=0.04))
        add("f", "out", k(az=60, el=-14, lean=10, reach=0.44, oz=0.20 * lg, step=0.26 * lg, dy=st["crouch"] - 0.07))
    elif kind == "pirouette":  # dancer's whirl: low flared blades, a contact per half-turn, full pivot on the ball of the lead foot
        hits_p = list(md.get("multi_hits") or (md["startup"] + md["active"] // 2,))
        add("a", "io", k(az=-30, el=10, lean=6, reach=0.34, dy=st["crouch"] - 0.08, wide=1.2))
        add("w", "io", k(az=-120, el=0, lean=8, reach=0.40, dy=st["crouch"] - 0.12, wide=1.3, yawk=1.4, oz=-0.05))
        for i, hf in enumerate(hits_p):
            fr_ = (i + 1) / float(len(hits_p))
            add(hf, "in", k(az=(80 if i % 2 == 0 else -70), el=2 + 8 * (i % 2), lean=10, reach=0.46, oz=0.06 * lg, step=0.10 * lg,
                            dy=st["crouch"] - 0.05, spin=540.0 * fr_ * 0.9, wide=1.25, roll=-4))
        add(hits_p[-1] + 5.0, "out", k(az=30, el=24, lean=2, reach=0.42, spin=540.0, dy=st["crouch"]))
    elif kind == "windmill":  # quarterstaff twirl: shaft rotates through both hands, a contact on each half-rotation
        hits_m = list(md.get("multi_hits") or (md["startup"] + md["active"] // 2,))
        add("a", "io", k(az=-24, el=70, lean=-2, reach=0.36, oz=-0.03))
        add("w", "io", k(az=-96, el=96, lean=-6, reach=0.42, hand_dy=0.14, dy=st["crouch"] + 0.03, step=-0.04, yawk=1.3))
        for i, hf in enumerate(hits_m):
            add(hf, "in", k(az=(40 if i % 2 == 0 else -50), el=(-30 if i % 2 == 0 else 30), lean=10, reach=0.48, oz=0.12 * lg, step=0.16 * lg,
                            spin=180.0 * (i + 1) * 0.9, dy=st["crouch"] - 0.04))
        add(hits_m[-1] + 5.0, "out", k(az=70, el=-10, lean=8, reach=0.44, oz=0.16 * lg, step=0.2 * lg, spin=180.0 * len(hits_m)))
    elif kind == "pole_vault":  # spear planted ahead: the body rises over the haft, legs scissor through, then a plunging landing
        add("a", "io", k(az=-6, el=-30, lean=10, reach=0.34, dy=st["crouch"] - 0.08))
        add("w", "io", k(az=-4, el=-62, lean=16, reach=0.40, dy=st["crouch"] + 0.30, lift_l=0.34, lift_r=0.40, oz=0.06, step=0.10, hand_dy=-0.06))
        add("h", "snap", k(az=4, el=-48, lean=-14, reach=0.44, dy=st["crouch"] + 0.38, lift_l=0.46, lift_r=0.30, oz=0.30 * lg, step=0.30))
        add("f", "out", k(az=6, el=-18, lean=6, reach=0.46, dy=st["crouch"] - 0.02, oz=0.34 * lg, step=0.34, lift_l=0.06))
    elif kind == "javelin":  # draw the spear back along the flank, step through and release the lumen point
        add("a", "io", k(az=-18, el=14, lean=2, reach=0.30, oz=-0.04))
        add("w", "io", k(az=-36, el=22, lean=-4, reach=0.14, oz=-0.10, dy=st["crouch"] - 0.05, step=-0.08, hand_dx=-0.04))
        add("h", "snap", k(az=2, el=6, lean=12, reach=0.52, oz=0.24 * lg, step=0.36 * lg, dy=st["crouch"] - 0.10, yawk=0.6))
        add("f", "out", k(az=4, el=4, lean=10, reach=0.50, oz=0.28 * lg, step=0.38 * lg, dy=st["crouch"] - 0.10))
    elif kind == "plunge":  # wake-up punish: raise the point overhead, then drop the whole body into a deep lunge driving it into the floor
        add("a", "io", k(az=-4, el=70, lean=-2, reach=0.34, dy=st["crouch"] + 0.02, wrist=60))
        add("w", "io", k(az=-2, el=100, lean=-8, reach=0.40, hand_dy=0.16, wrist=90, dy=st["crouch"] + 0.08, step=-0.04, rear=-0.02))
        add("h", "snap", k(az=2, el=-84, lean=26, reach=0.38, wrist=90, dy=st["crouch"] - 0.24, oz=0.14 * lg, step=0.22 * lg, rear=0.10, hand_dy=-0.10))
        add("f", "out", k(az=3, el=-88, lean=28, reach=0.36, wrist=90, dy=st["crouch"] - 0.27, oz=0.16 * lg, step=0.24 * lg, rear=0.12, hand_dy=-0.12))
    elif kind == "stomp":  # wake-up punish: knee chambered high, then the whole leg drives the heel down onto the fallen target
        kick_l = ctx.lead == "L"
        fk, sx = ("fl", 1.0) if kick_l else ("fr", -1.0)
        add("a", "io", k(az=-8, el=28, lean=0, reach=0.28, oz=-0.04))
        w_ = k(az=-10, el=34, lean=-8, reach=0.28, oz=-0.06, dy=st["crouch"] + 0.04)
        w_[fk] = (0.12 * sx, 0.30, 0.62)
        add("w", "io", w_)
        h_ = k(az=-2, el=20, lean=14, reach=0.30, oz=0.10 * lg, dy=st["crouch"] - 0.16)
        h_[fk] = (0.14 * sx, 0.74, 0.02)
        add("h", "snap", h_)
        f_ = k(az=0, el=18, lean=16, reach=0.30, oz=0.12 * lg, dy=st["crouch"] - 0.18)
        f_[fk] = (0.14 * sx, 0.80, 0.0)
        add("f", "out", f_)
    elif kind == "roundhouse":  # K + side: pivot on the planted foot, hip opens, the leg whips across the body in an arc (hit leg crosses the centre line)
        kick_l = ctx.lead == "R"
        fk, sx = ("fl", 1.0) if kick_l else ("fr", -1.0)
        add("a", "io", k(az=-24, el=34, lean=-2, reach=0.26, oz=-0.04, dy=st["crouch"] - 0.03, lat=0.04 * sx))
        w_ = k(az=-60, el=44, lean=-4, reach=0.24, oz=-0.06, dy=st["crouch"] - 0.01, spin=-26.0, roll=5.0 * sx)
        w_[fk] = (0.24 * sx, 0.30, 0.66)           # knee chambered out to the side
        add("w", "io", w_)
        h_ = k(az=-96, el=30, lean=-17, reach=0.26, oz=0.05 * lg, dy=st["crouch"] + 0.05, spin=58.0, roll=-7.0 * sx)
        h_[fk] = (-0.10 * sx, 0.90, 0.98)          # shin snaps through at hip/chest height across the centre line
        add("h", "snap", h_)
        f_ = k(az=-110, el=26, lean=-20, reach=0.26, oz=0.09 * lg, dy=st["crouch"] + 0.06, spin=96.0, roll=-8.0 * sx)
        f_[fk] = (-0.18 * sx, 0.84, 0.90)
        add("f", "out", f_)
        add(T["f"] + (T["e"] - T["f"]) * 0.5, "io", k(az=-20, el=30, lean=2, reach=0.28, spin=28.0, step=0.06))
    elif kind == "axe_kick":  # K + side (heavy fighters): straight leg lifted past the head, then dropped like a hammer, whole body sinks into the heel
        kick_l = ctx.lead == "R"
        fk, sx = ("fl", 1.0) if kick_l else ("fr", -1.0)
        add("a", "io", k(az=-20, el=40, lean=-4, reach=0.28, oz=-0.03, dy=st["crouch"] - 0.02))
        w_ = k(az=-30, el=50, lean=-16, reach=0.26, oz=-0.05, dy=st["crouch"] + 0.04, roll=-4.0 * sx)
        w_[fk] = (0.10 * sx, 0.34, 1.12)           # leg raised high on a straight line
        add("w", "io", w_)
        h_ = k(az=-10, el=36, lean=18, reach=0.30, oz=0.10 * lg, dy=st["crouch"] - 0.14, roll=3.0 * sx)
        h_[fk] = (0.10 * sx, 0.78, 0.20)           # heel drops onto the target
        add("h", "snap", h_)
        f_ = k(az=-6, el=30, lean=20, reach=0.30, oz=0.12 * lg, dy=st["crouch"] - 0.17)
        f_[fk] = (0.10 * sx, 0.82, 0.04)
        add("f", "out", f_)
    elif kind == "hip_throw":  # H + K: reach in and clamp the collar, drop the hips under the target, turn the back and heave over the hip
        add("a", "io", k(az=0, el=10, reach=0.48, lean=4.0, oz=0.04 * lg, dy=st["crouch"] - 0.04, step=0.08 * lg))
        add("w", "io", k(az=-50, el=24, reach=0.30, lean=-4.0, oz=0.08 * lg, dy=st["crouch"] - 0.15, yawk=1.5, spin=-40.0, wide=1.25, roll=3.0))
        add("h", "snap", k(az=70, el=-16, reach=0.42, lean=20.0, oz=0.05 * lg, dy=st["crouch"] - 0.05, spin=70.0, roll=-6.0))
        add("f", "out", k(az=100, el=-50, reach=0.38, lean=26.0, oz=0.04 * lg, dy=st["crouch"] - 0.17, spin=130.0, roll=-4.0))
    elif kind == "bear_slam":  # Akane: two-hand bear hug, the target is hoisted overhead and driven into the floor
        add("a", "io", k(az=0, el=24, reach=0.40, lean=2.0, oz=0.07 * lg, dy=st["crouch"] - 0.02))
        add("w", "io", k(az=-4, el=100, reach=0.34, lean=-14.0, oz=0.05 * lg, dy=st["crouch"] + 0.06, hand_dy=0.16, wrist=80.0))
        add("h", "snap", k(az=2, el=-40, reach=0.46, lean=24.0, oz=0.10 * lg, dy=st["crouch"] - 0.16, wrist=80.0))
        add("f", "out", k(az=4, el=-62, reach=0.42, lean=28.0, oz=0.12 * lg, dy=st["crouch"] - 0.20, wrist=80.0))
    elif kind == "cord_whip":  # light fighters: snag the target on a line / root / thread and whip them round the body in a spin
        add("a", "io", k(az=-20, el=14, reach=0.44, lean=3.0, oz=0.05 * lg))
        add("w", "io", k(az=-120, el=18, reach=0.38, lean=6.0, oz=0.02, dy=st["crouch"] - 0.08, spin=-70.0, wide=1.3, yawk=1.4))
        add("h", "snap", k(az=40, el=6, reach=0.50, lean=8.0, oz=0.10 * lg, spin=140.0, dy=st["crouch"] - 0.06))
        add("f", "out", k(az=140, el=-6, reach=0.46, lean=6.0, oz=0.14 * lg, spin=290.0, dy=st["crouch"] - 0.04, lift_r=0.06))
    elif kind == "super":
        _super_keys(ctx, md, T, add, k, st, lg)
    else:
        add("w", "io", k(az=-60, el=20))
        add("h", "in", k(az=20, el=0))
        add("f", "out", k(az=60, el=-10))

    add("e", "io", R0)
    ks.sort(key=lambda x: x[0])
    # de-duplicate equal times (keep the last)
    out = []
    for t, e, key in ks:
        if out and abs(out[-1][0] - t) < 1e-3:
            out[-1] = (t, e, key)
        else:
            out.append((t, e, key))
    return out


def _super_keys(ctx, md, T, add, k, st, lg):
    """Signature supers: charge, a character-specific multi-hit body of work, and a heroic finishing pose."""
    cid = ctx.cid
    hits = list(md.get("multi_hits", (md["startup"],)))
    S = md["startup"]
    add("a", "io", k(az=-20, el=50, lean=-4, reach=0.34, dy=st["crouch"] - 0.03))
    if cid == "akane":
        add("w", "io", k(az=-4, el=104, lean=-10, reach=0.42, hand_dy=0.16, wrist=90, dy=st["crouch"] + 0.30, lift_l=0.35, lift_r=0.35))
        add("h", "snap", k(az=2, el=-48, lean=22, reach=0.46, wrist=90, dy=st["crouch"] - 0.16, oz=0.2, step=0.26, lift_l=0.0, lift_r=0.0))
        add("f", "out", k(az=4, el=-60, lean=24, reach=0.44, wrist=90, dy=st["crouch"] - 0.18, oz=0.22, step=0.26))
        return
    if cid == "isolde":
        add("w", "io", k(az=0, el=100, lean=-10, reach=0.44, hand_dy=0.18, dy=st["crouch"] + 0.08, off=(0.4, 0.4, 0.0)))
        add("h", "snap", k(az=0, el=-18, lean=8, reach=0.52, step=0.5, oz=0.3, dy=st["crouch"] - 0.1, yawk=0.4))
        add("f", "out", k(az=2, el=-4, lean=6, reach=0.5, step=0.52, oz=0.32, dy=st["crouch"] - 0.1, yawk=0.4))
        return
    if cid == "caelithe":  # a barrage of retract-and-drive spear thrusts, each a little higher / lower than the last
        add("w", "io", k(az=-12, el=14, lean=0, reach=0.16, oz=-0.10, dy=st["crouch"] - 0.06, step=-0.05))
        for i, hf in enumerate(hits):
            if i > 0:
                add(hf - 3.4, "io", k(az=0, el=10, lean=6, reach=0.26, oz=0.05 * lg, step=0.10 * lg, dy=st["crouch"] - 0.04))
            add(hf, "snap", k(az=(7 if i % 2 == 0 else -7), el=(4 + 7 * (i % 3)), lean=12, reach=0.52, oz=(0.20 + 0.025 * i) * lg, step=(0.28 + 0.03 * i) * lg,
                              dy=st["crouch"] - 0.10, yawk=0.4))
        add(hits[-1] + 6.0, "out", k(az=20, el=40, lean=-2, reach=0.40, oz=0.20 * lg, step=0.3 * lg, dy=st["crouch"] + 0.02))
        return
    # multi-hit whirlwind / rite family: alternate sweeps on every contact frame
    spin_total = {"lisette": 720.0, "zaelith": 720.0, "marazel": 360.0, "nyx": 360.0, "vesper": 360.0, "seraphine": 0.0, "caelithe": 0.0, "mireille": 360.0}.get(cid, 0.0)
    rise = {"seraphine": 0.30, "nyx": 0.10, "marazel": 0.16, "zaelith": 0.06}.get(cid, 0.0)
    az_seq = (70, -80, 90, -100, 110)
    add("w", "io", k(az=-70, el=24, lean=3, reach=0.38, dy=st["crouch"] - 0.05))
    for i, hf in enumerate(hits):
        sgn = 1 if i % 2 == 0 else -1
        frac = (i + 1) / float(len(hits))
        add(hf, "in", k(az=az_seq[i % 5] * sgn * 0.7, el=(6 if i % 2 == 0 else 18), lean=8, reach=0.46, oz=0.14 * lg, step=0.2 * lg,
                        dy=st["crouch"] + rise * (0.6 + 0.4 * math.sin(frac * math.pi)), spin=spin_total * frac * 0.9,
                        lift_l=rise * 0.9, lift_r=rise * 0.9, lat=0.0))
    last = hits[-1]
    add(last + 5.0, "out", k(az=40, el=34, lean=2, reach=0.44, dy=st["crouch"] + rise * 0.3, spin=spin_total, lift_l=rise * 0.3, lift_r=rise * 0.3))


# --------------------------------------------------------------------------- clip sampling

CHANNELS_SCALAR = ("yaw", "tw", "lean", "roll", "wrist", "two", "spin", "look", "hroll", "gap", "fyl", "fyr")
CHANNELS_VEC = ("O", "blade", "hand", "off", "fl", "fr")
# kinetic-chain lead (frames): the pelvis/legs commit first, torso next, hands last
LEAD = {"legs": 2.6, "torso": 1.3, "arm": 0.0}


def _eval_channel(clip, frame, name, vec):
    if frame <= clip[0][0]:
        return clip[0][2][name]
    for i in range(len(clip) - 1):
        t0, _, k0 = clip[i]
        t1, ease, k1 = clip[i + 1]
        if frame <= t1:
            u = (frame - t0) / max(1e-4, t1 - t0)
            u = EASE[ease](max(0.0, min(1.0, u)))
            if vec:
                return v_lerp(k0[name], k1[name], u)
            return k0[name] + (k1[name] - k0[name]) * u
    return clip[-1][2][name]


def sample_key(clip, frame, dual_lag=0.0, dual_drop=0.0):
    """Sample all channels with per-group time lead (kinetic chain). Dual wielders get a lagged mirrored twin blade."""
    out = {}
    group = {"O": "legs", "fl": "legs", "fr": "legs", "fyl": "legs", "fyr": "legs", "yaw": "legs",
             "tw": "torso", "lean": "torso", "roll": "torso", "hroll": "torso", "look": "torso", "spin": "torso"}
    for name in CHANNELS_SCALAR:
        out[name] = _eval_channel(clip, frame + LEAD[group.get(name, "arm")], name, False)
    for name in CHANNELS_VEC:
        out[name] = _eval_channel(clip, frame + LEAD[group.get(name, "arm")], name, True)
    out["blade"] = v_norm(out["blade"])
    if dual_lag:
        fr = frame - dual_lag
        bl = _eval_channel(clip, fr, "blade", True)
        hl = _eval_channel(clip, fr, "hand", True)
        out.update(_dual_channels(v_norm(bl), hl, dual_drop))
    return out


class StyleLibrary:
    """Lazily builds and caches this fighter's clips and rig."""

    def __init__(self, cid):
        self.cid = cid
        self.ctx = Ctx(cid)
        self.rig = self.ctx.rig
        self._clips = {}
        self._ready = ready(self.ctx)

    def clip(self, move_id, md):
        key = (move_id, md["startup"], md["active"], md["recovery"], tuple(md.get("multi_hits", ())))
        c = self._clips.get(key)
        if c is None:
            c = build_clip(self.cid, move_id, md)
            self._clips[key] = c
        return c

    def move_pose(self, move_id, md, frame):
        st = self.ctx.st
        k = sample_key(self.clip(move_id, md), frame, st.get("dual_lag", 0.0) if st.get("hold") == "dual" else 0.0, st.get("dual_drop", 0.0))
        # Newton's third law at contact: when the blade decelerates against a target the body braces - the torso
        # straightens, the pelvis sinks and is pushed back; heavier fighters brace harder and longer.
        mass = MASS.get(self.cid, 1.0)
        pulse = 0.0
        for hf in md.get("multi_hits", (md["startup"],)):
            d = (frame - hf - 0.9) / (2.4 + 0.8 * mass)
            pulse = max(pulse, math.exp(-d * d) * (1.0 if frame >= hf - 1.5 else 0.0))
        if pulse > 1e-3 and move_id not in ("super_rites",):
            ox, oy, oz = k["O"]
            k = dict(k)
            k["lean"] = k["lean"] - 3.4 * mass * pulse
            k["O"] = (ox, oy - 0.011 * mass * pulse, oz - 0.016 * mass * pulse)
        return solve_pose(self.rig, k)

    def idle_pose(self, t):
        b = math.sin(t * 2.6)
        k = ready(self.ctx, breathe=b * 0.9)
        k["blade"] = v_norm(k["blade"])
        pose, off = solve_pose(self.rig, k)
        return pose, off
