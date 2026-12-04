"""Fast 3D vector, matrix, and camera math (zero third-party dependencies)."""
import math

DEG2RAD = math.pi / 180.0
RAD2DEG = 180.0 / math.pi


def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def angle_diff(a, b):
    """Shortest signed angle from a to b in [-pi, pi]."""
    d = (b - a + math.pi) % (2.0 * math.pi) - math.pi
    return d


def v3_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v3_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v3_scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def v3_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v3_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def v3_len(a):
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def v3_norm(a):
    l = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if l < 1e-8:
        return (0.0, 1.0, 0.0)
    inv = 1.0 / l
    return (a[0] * inv, a[1] * inv, a[2] * inv)


def mat4_identity():
    return [
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]


def mat4_mul(a, b):
    """Multiply two row-major 4x4 matrices stored as 16-float lists."""
    a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13, a14, a15 = a
    b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, b11, b12, b13, b14, b15 = b
    return [
        a0*b0 + a1*b4 + a2*b8  + a3*b12,
        a0*b1 + a1*b5 + a2*b9  + a3*b13,
        a0*b2 + a1*b6 + a2*b10 + a3*b14,
        a0*b3 + a1*b7 + a2*b11 + a3*b15,

        a4*b0 + a5*b4 + a6*b8  + a7*b12,
        a4*b1 + a5*b5 + a6*b9  + a7*b13,
        a4*b2 + a5*b6 + a6*b10 + a7*b14,
        a4*b3 + a5*b7 + a6*b11 + a7*b15,

        a8*b0 + a9*b4 + a10*b8  + a11*b12,
        a8*b1 + a9*b5 + a10*b9  + a11*b13,
        a8*b2 + a9*b6 + a10*b10 + a11*b14,
        a8*b3 + a9*b7 + a10*b11 + a11*b15,

        a12*b0 + a13*b4 + a14*b8  + a15*b12,
        a12*b1 + a13*b5 + a14*b9  + a15*b13,
        a12*b2 + a13*b6 + a14*b10 + a15*b14,
        a12*b3 + a13*b7 + a14*b11 + a15*b15,
    ]


def mat4_trs(tx, ty, tz, rx_deg=0.0, ry_deg=0.0, rz_deg=0.0):
    """Row-major 4x4 TRS matrix with Euler order Ry * Rx * Rz (intuitive for limbs & spine)."""
    rx = rx_deg * DEG2RAD
    ry = ry_deg * DEG2RAD
    rz = rz_deg * DEG2RAD
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    # R = Ry @ Rx @ Rz
    r00 = cy * cz + sy * sx * sz
    r01 = -cy * sz + sy * sx * cz
    r02 = sy * cx

    r10 = cx * sz
    r11 = cx * cz
    r12 = -sx

    r20 = -sy * cz + cy * sx * sz
    r21 = sy * sz + cy * sx * cz
    r22 = cy * cx

    return [
        r00, r01, r02, tx,
        r10, r11, r12, ty,
        r20, r21, r22, tz,
        0.0, 0.0, 0.0, 1.0,
    ]


def mat4_transform_point(m, p):
    x, y, z = p
    return (
        m[0]*x + m[1]*y + m[2]*z + m[3],
        m[4]*x + m[5]*y + m[6]*z + m[7],
        m[8]*x + m[9]*y + m[10]*z + m[11],
    )


def mat4_transform_dir(m, v):
    x, y, z = v
    return (
        m[0]*x + m[1]*y + m[2]*z,
        m[4]*x + m[5]*y + m[6]*z,
        m[8]*x + m[9]*y + m[10]*z,
    )


def mat4_to_gl_colmajor(m):
    """Transpose row-major 4x4 matrix into OpenGL column-major 16-float list."""
    return [
        m[0], m[4], m[8],  m[12],
        m[1], m[5], m[9],  m[13],
        m[2], m[6], m[10], m[14],
        m[3], m[7], m[11], m[15],
    ]


def mat4_look_at(eye, target, up=(0.0, 1.0, 0.0)):
    """Right-handed OpenGL LookAt view matrix (row-major)."""
    fx, fy, fz = v3_norm(v3_sub(target, eye))
    rx, ry, rz = v3_norm(v3_cross((fx, fy, fz), up))
    ux, uy, uz = v3_cross((rx, ry, rz), (fx, fy, fz))
    ex, ey, ez = eye
    return [
        rx,  ry,  rz,  -(rx*ex + ry*ey + rz*ez),
        ux,  uy,  uz,  -(ux*ex + uy*ey + uz*ez),
        -fx, -fy, -fz,  (fx*ex + fy*ey + fz*ez),
        0.0, 0.0, 0.0,  1.0,
    ]


def mat4_perspective(fov_deg, aspect, znear, zfar):
    """Right-handed perspective projection matrix (row-major)."""
    f = 1.0 / math.tan(fov_deg * 0.5 * DEG2RAD)
    nf = 1.0 / (znear - zfar)
    return [
        f / aspect, 0.0, 0.0, 0.0,
        0.0, f, 0.0, 0.0,
        0.0, 0.0, (zfar + znear) * nf, (2.0 * zfar * znear) * nf,
        0.0, 0.0, -1.0, 0.0,
    ]


class Camera3D:
    """Cinematic Soulcalibur / Heavy Rain / Uncharted 2 camera with smooth framing, handheld micro-drift,
    Dutch-angle impact roll, dynamic FOV zoom punches, and animated widescreen letterbox."""

    def __init__(self):
        self.eye = [0.0, 2.0, 6.2]
        self.target = [0.0, 1.0, 0.0]
        self.fov = 44.0
        self.shake_mag = 0.0
        self.shake_time = 0.0
        self.shake_phase = 0.0
        # Cinematic Heavy Rain / Uncharted 2 lens dynamics
        self.roll_deg = 0.0
        self.roll_target = 0.0
        self.fov_punch = 0.0
        self.punch_timer = 0.0
        self.punch_duration = 0.25
        self.letterbox = 0.0
        self.letterbox_target = 0.0
        self.handheld_phase = 0.0
        self.view_mat = mat4_identity()
        self.proj_mat = mat4_identity()
        self.vp_mat = mat4_identity()

    def trigger_shake(self, magnitude, duration=0.18):
        if magnitude >= self.shake_mag or self.shake_time <= 0.0:
            self.shake_mag = magnitude
            self.shake_time = duration

    def trigger_cinematic_punch(self, fov_delta=-3.5, roll_deg=0.0, duration=0.28):
        """Inject a brief Uncharted 2-style dynamic FOV punch and subtle Dutch-angle camera roll."""
        if abs(fov_delta) >= abs(self.fov_punch) or self.punch_timer <= 0.0:
            self.fov_punch = clamp(fov_delta, -9.0, 6.0)
            self.roll_target = clamp(roll_deg, -6.5, 6.5)
            self.punch_duration = max(0.08, duration)
            self.punch_timer = self.punch_duration

    def update_matrices(self, width, height, dt=0.0):
        ox = oy = 0.0
        dt_c = max(0.0, dt)
        if self.shake_time > 0.0 and dt_c > 0.0:
            self.shake_time = max(0.0, self.shake_time - dt_c)
            self.shake_phase += dt_c * 58.0
            decay = self.shake_time * 5.0
            amp = self.shake_mag * min(1.0, decay)
            ox = math.sin(self.shake_phase * 1.7) * amp
            oy = math.cos(self.shake_phase * 2.3) * amp * 0.7

        # Subtle Heavy Rain handheld micro-breathing drift (strictly zero when dt == 0 for deterministic captures!)
        drift_x = drift_y = drift_roll = 0.0
        if dt_c > 0.0:
            self.handheld_phase += dt_c
            p = self.handheld_phase
            drift_x = math.sin(p * 0.73) * 0.014 + math.cos(p * 1.31) * 0.006
            drift_y = math.sin(p * 1.07) * 0.011 + math.cos(p * 0.53) * 0.005
            drift_roll = math.sin(p * 0.61) * 0.28

            # Exponentially decay punch FOV & Dutch-angle roll smoothly back to neutral
            if self.punch_timer > 0.0:
                self.punch_timer = max(0.0, self.punch_timer - dt_c)
            else:
                self.roll_target = 0.0
                self.fov_punch = lerp(self.fov_punch, 0.0, -math.expm1(-dt_c * 8.5))
            roll_rate = -math.expm1(-dt_c * 9.5)
            self.roll_deg = lerp(self.roll_deg, self.roll_target, roll_rate)
            lb_rate = -math.expm1(-dt_c * 7.5)
            self.letterbox = lerp(self.letterbox, self.letterbox_target, lb_rate)

        eye = (self.eye[0] + ox + drift_x, self.eye[1] + oy + drift_y, self.eye[2])
        tgt = (self.target[0] + ox * 0.35, self.target[1] + oy * 0.35, self.target[2])

        # Compute tilted up-vector for smooth Dutch-angle cinema roll
        total_roll = (self.roll_deg + drift_roll) * DEG2RAD
        if abs(total_roll) > 1e-4:
            fx, fy, fz = v3_norm(v3_sub(tgt, eye))
            rx, ry, rz = v3_norm(v3_cross((fx, fy, fz), (0.0, 1.0, 0.0)))
            ux, uy, uz = v3_cross((rx, ry, rz), (fx, fy, fz))
            cr, sr = math.cos(total_roll), math.sin(total_roll)
            up_vec = (ux * cr + rx * sr, uy * cr + ry * sr, uz * cr + rz * sr)
        else:
            up_vec = (0.0, 1.0, 0.0)

        self.view_mat = mat4_look_at(eye, tgt, up=up_vec)
        aspect = max(0.5, width / float(max(1, height)))
        punch_scale = (self.punch_timer / self.punch_duration) if self.punch_timer > 0.0 else 0.0
        eff_fov = clamp(self.fov + self.fov_punch * punch_scale, 24.0, 66.0)
        self.proj_mat = mat4_perspective(eff_fov, aspect, 0.15, 110.0)
        self.vp_mat = mat4_mul(self.proj_mat, self.view_mat)

    def project(self, p, width, height):
        """Project world point p -> (sx, sy, depth_z) or None if behind near plane."""
        m = self.vp_mat
        x, y, z = p
        cx = m[0]*x + m[1]*y + m[2]*z + m[3]
        cy = m[4]*x + m[5]*y + m[6]*z + m[7]
        cz = m[8]*x + m[9]*y + m[10]*z + m[11]
        cw = m[12]*x + m[13]*y + m[14]*z + m[15]
        if cw <= 0.15:
            return None
        inv_w = 1.0 / cw
        sx = (cx * inv_w * 0.5 + 0.5) * width
        sy = (0.5 - cy * inv_w * 0.5) * height
        return (sx, sy, cw)
