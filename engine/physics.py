"""Deterministic 120 Hz Multi-Chain Cloth & Hair Physics Solver for Mireille's 35-Bone Rig.

Zero third-party dependencies, unconditionally stable under frame stalls (dt clamped <= 0.1s),
and strictly frame-rate independent across 30/60/120 FPS:
  - 6-Zone Pleated Gothic Skirt + Cathedral Lace Hem (Skirt_F, Skirt_FL, Skirt_FR, Skirt_B, Skirt_BL, Skirt_BR):
      * Real anatomical thigh-cone collision push-out from L_UpperLeg / R_UpperLeg pitch, roll, and knee flexion
        (prevents leg-through-skirt clipping even during 110-degree high crescent heel kicks & deep lunges!)
      * Centrifugal radial flare during 360-degree spins (Cathedral Waltz & Last Rites)
      * Vertical inertial billow on jumps/falls/landings & sequential nocturnal belfry breeze ripples
  - Face-Framing Cheek Locks (Hair_L, Hair_R):
      * Independent responsive spring-damper pendulums with jaw/clavicle stop constraints
  - Trailing Back-Corset Crimson Ribbons (Ribbon_L, Ribbon_R):
      * Lightweight out-of-phase wind & dash flutter with torso back-clearance stop
"""
import math
from engine.math3d import clamp

NEUTRAL_ZERO = (0.0, 0.0, 0.0)


class ClothAndHairSolver:
    """Multi-chain secondary motion & thigh-skirt collision solver running at <= 1/120s substeps."""

    SKIRT_BONES = ("Skirt_F", "Skirt_FL", "Skirt_FR", "Skirt_B", "Skirt_BL", "Skirt_BR")
    # Outward radial direction (sin_phi, cos_phi) for each skirt panel in Hips local space (+Z front, +X left)
    SKIRT_DIRS = {
        "Skirt_F":  ( 0.000,  1.000),
        "Skirt_FL": ( 0.866,  0.500),
        "Skirt_FR": (-0.866,  0.500),
        "Skirt_B":  ( 0.000, -1.000),
        "Skirt_BL": ( 0.866, -0.500),
        "Skirt_BR": (-0.866, -0.500),
    }

    def __init__(self):
        # Skirt 6-panel spring states: pitch (rx) and roll (rz) + velocities
        self.skirt_rx = {k: 0.0 for k in self.SKIRT_BONES}
        self.skirt_rz = {k: 0.0 for k in self.SKIRT_BONES}
        self.skirt_vrx = {k: 0.0 for k in self.SKIRT_BONES}
        self.skirt_vrz = {k: 0.0 for k in self.SKIRT_BONES}

        # Compatibility summary flow values (for Skirt_Flow fallback rigs)
        self.flow_pitch = 0.0
        self.flow_roll = 0.0

        # Face-framing cheek hair locks (Hair_L, Hair_R): [pitch, roll] & velocities
        self.hair_l = [0.0, 0.0]
        self.hair_r = [0.0, 0.0]
        self.vhair_l = [0.0, 0.0]
        self.vhair_r = [0.0, 0.0]

        # Back-corset trailing crimson ribbons (Ribbon_L, Ribbon_R): [pitch, yaw] & velocities
        self.rib_l = [0.0, 0.0]
        self.rib_r = [0.0, 0.0]
        self.vrib_l = [0.0, 0.0]
        self.vrib_r = [0.0, 0.0]

        # Track previous vertical velocity to inject physical landing flutter impulse
        self._prev_vy = 0.0
        self._land_pulse = 0.0

    def _compute_skirt_targets(self, pose, move_speed, side_speed, vy, yaw_vel, t):
        """Compute anatomically collision-free target (rx, rz) angles for all 6 pleated skirt zones."""
        l_leg = pose.get("L_UpperLeg", NEUTRAL_ZERO)
        r_leg = pose.get("R_UpperLeg", NEUTRAL_ZERO)
        l_knee = pose.get("L_LowerLeg", NEUTRAL_ZERO)[0]
        r_knee = pose.get("R_LowerLeg", NEUTRAL_ZERO)[0]
        hips_rx = pose.get("Hips", NEUTRAL_ZERO)[0]

        # Negative UpperLeg rx raises the thigh FORWARD (+Z); positive rx extends thigh BACKWARD (-Z)
        # Positive L_UpperLeg rz / negative R_UpperLeg rz abducts leg laterally outward!
        l_fwd = max(0.0, -l_leg[0]) + max(0.0, l_knee - 55.0) * 0.08
        r_fwd = max(0.0, -r_leg[0]) + max(0.0, r_knee - 55.0) * 0.08
        l_bwd = max(0.0, l_leg[0])
        r_bwd = max(0.0, r_leg[0])
        l_out = max(0.0, l_leg[2])
        r_out = max(0.0, -r_leg[2])

        # Centrifugal radial flare during rapid spinning strikes (Cathedral Waltz / Last Rites!)
        spin_flare = clamp((abs(yaw_vel) / 340.0) * 24.0, 0.0, 26.0)
        # Vertical billow when falling or landing shock bounces the hem
        fall_flare = clamp(-vy * 1.85, 0.0, 14.0) + self._land_pulse * 10.0
        rise_tuck = clamp(vy * 0.95, 0.0, 6.0)
        radial_base = spin_flare + fall_flare - rise_tuck

        # Global inertial drag from fighter translation
        drag_z = clamp(-move_speed * 2.2, -14.0, 14.0)
        drag_x = clamp(-side_speed * 2.1, -12.0, 12.0)
        spin_lag = clamp(-yaw_vel * 0.045, -14.0, 14.0)

        targets = {}
        for idx, name in enumerate(self.SKIRT_BONES):
            dx, dz = self.SKIRT_DIRS[name]
            # Subtle sequential nocturnal cathedral breeze ripple around the 6 pleats
            breeze = math.sin(t * 2.6 - idx * 1.05) * 2.4 + math.cos(t * 1.7 + idx * 0.8) * 1.2
            outward = radial_base + breeze

            # Base pitch (rx) & roll (rz) from outward flare + directional wind drag
            # Note: around +X axis, NEGATIVE rx lifts +Z (front) UP/OUT; POSITIVE rx lifts -Z (back) UP/OUT!
            # Around +Z axis, POSITIVE rz lifts +X (left) UP/OUT; NEGATIVE rz lifts -X (right) UP/OUT!
            t_rx = -dz * outward + drag_z * 0.55 - hips_rx * 0.14
            t_rz = dx * outward + drag_x * 0.55 + dz * spin_lag

            # Real anatomical thigh-cone collision push-out!
            # Clear thighs with smooth margin so knees/thighs NEVER pierce the front or side pleats.
            if name == "Skirt_F":
                need = max(l_fwd, r_fwd) * 0.64
                if -t_rx < need:
                    t_rx = -need
            elif name == "Skirt_FL":
                need_f = l_fwd * 0.68
                need_s = l_out * 0.52 + l_fwd * 0.18
                if -t_rx < need_f:
                    t_rx = -need_f
                if t_rz < need_s:
                    t_rz = need_s
            elif name == "Skirt_FR":
                need_f = r_fwd * 0.68
                need_s = r_out * 0.52 + r_fwd * 0.18
                if -t_rx < need_f:
                    t_rx = -need_f
                if -t_rz < need_s:
                    t_rz = -need_s
            elif name == "Skirt_B":
                need_b = max(l_bwd, r_bwd) * 0.58
                if t_rx < need_b:
                    t_rx = need_b
            elif name == "Skirt_BL":
                need_b = l_bwd * 0.56
                need_s = l_out * 0.45
                if t_rx < need_b:
                    t_rx = need_b
                if t_rz < need_s:
                    t_rz = need_s
            elif name == "Skirt_BR":
                need_b = r_bwd * 0.56
                need_s = r_out * 0.45
                if t_rx < need_b:
                    t_rx = need_b
                if -t_rz < need_s:
                    t_rz = -need_s

            targets[name] = (clamp(t_rx, -64.0, 48.0), clamp(t_rz, -46.0, 46.0))
        return targets

    def update(self, dt, pose, move_speed, side_speed, vy, yaw_vel, time_now):
        """Advance all secondary cloth, hair-lock, and ribbon springs with bounded 120 Hz substeps."""
        dt = clamp(dt, 0.0, 0.1)
        if dt <= 0.0:
            return

        # Detect landing shock (sudden stop of downward velocity) for organic cloth settle bounce
        if self._prev_vy < -2.4 and vy >= -0.25:
            self._land_pulse = min(1.0, self._land_pulse + clamp(-self._prev_vy * 0.14, 0.25, 0.95))
        self._prev_vy = vy

        steps = max(1, int(math.ceil(dt * 120.0)))
        h = dt / steps

        head_rx, head_ry, head_rz = pose.get("Head", NEUTRAL_ZERO)
        spine_rx = pose.get("Spine", NEUTRAL_ZERO)[0]

        for step in range(steps):
            t = time_now - dt + (step + 1) * h
            self._land_pulse = max(0.0, self._land_pulse - h * 4.5)

            # 1. Six pleated skirt panels with real thigh-clearance collision & inertial follow-through
            s_targets = self._compute_skirt_targets(pose, move_speed, side_speed, vy, yaw_vel, t)
            k_sk = 96.0
            d_sk = 15.2
            for name in self.SKIRT_BONES:
                tr_x, tr_z = s_targets[name]
                # Asymmetric stiffness: rapid outward push when thigh presses against cloth, softer gravity return!
                cur_x = self.skirt_rx[name]
                cur_z = self.skirt_rz[name]
                pushing = (abs(tr_x) > abs(cur_x) + 4.0) or (abs(tr_z) > abs(cur_z) + 4.0)
                k_eff = 185.0 if pushing else k_sk
                d_eff = 21.5 if pushing else d_sk

                self.skirt_vrx[name] += ((tr_x - cur_x) * k_eff - self.skirt_vrx[name] * d_eff) * h
                self.skirt_vrz[name] += ((tr_z - cur_z) * k_eff - self.skirt_vrz[name] * d_eff) * h
                nx = cur_x + self.skirt_vrx[name] * h
                nz = cur_z + self.skirt_vrz[name] * h
                cx = clamp(nx, -66.0, 50.0)
                cz = clamp(nz, -48.0, 48.0)
                if cx != nx:
                    self.skirt_vrx[name] = 0.0
                if cz != nz:
                    self.skirt_vrz[name] = 0.0
                self.skirt_rx[name] = cx
                self.skirt_rz[name] = cz

            # 2. Face-framing cheek locks (Hair_L, Hair_R) — gravity-hanging & aerodynamic sway
            # Counter-compensate gentle head pitch so locks drape naturally down by gravity!
            breeze_hl = math.sin(t * 2.4 + 0.6) * 2.8
            breeze_hr = math.sin(t * 2.5 + 1.9) * 2.8
            hl_tx = clamp(-move_speed * 2.4 + vy * 1.4 - head_rx * 0.42 + breeze_hl, -18.0, 26.0)
            hr_tx = clamp(-move_speed * 2.4 + vy * 1.4 - head_rx * 0.42 + breeze_hr, -18.0, 26.0)
            hl_tz = clamp(-side_speed * 2.6 - yaw_vel * 0.06 - head_rz * 0.45 + 1.5, -14.0, 22.0)
            hr_tz = clamp(-side_speed * 2.6 - yaw_vel * 0.06 - head_rz * 0.45 - 1.5, -22.0, 14.0)

            for pos_arr, vel_arr, tx, tz, z_lo, z_hi in (
                (self.hair_l, self.vhair_l, hl_tx, hl_tz, -10.0, 24.0),
                (self.hair_r, self.vhair_r, hr_tx, hr_tz, -24.0, 10.0),
            ):
                vel_arr[0] += ((tx - pos_arr[0]) * 68.0 - vel_arr[0] * 11.8) * h
                vel_arr[1] += ((tz - pos_arr[1]) * 64.0 - vel_arr[1] * 11.4) * h
                nx = pos_arr[0] + vel_arr[0] * h
                nz = pos_arr[1] + vel_arr[1] * h
                cx = clamp(nx, -20.0, 28.0)
                cz = clamp(nz, z_lo, z_hi)
                if cx != nx:
                    vel_arr[0] = 0.0
                if cz != nz:
                    vel_arr[1] = 0.0
                pos_arr[0], pos_arr[1] = cx, cz

            # 3. Trailing back-corset crimson ribbons (Ribbon_L, Ribbon_R) — crisp flutter behind waist!
            spin_rib = clamp((abs(yaw_vel) / 280.0) * 26.0, 0.0, 28.0)
            rl_tx = clamp(abs(move_speed) * 4.5 + spin_rib - vy * 2.0 - spine_rx * 0.35 + math.sin(t * 4.4) * 5.2, -4.0, 44.0)
            rr_tx = clamp(abs(move_speed) * 4.2 + spin_rib - vy * 2.0 - spine_rx * 0.35 + math.sin(t * 4.7 + 1.4) * 5.2, -4.0, 44.0)
            rl_ty = clamp(-side_speed * 3.8 - yaw_vel * 0.14 + math.cos(t * 3.5) * 4.8 + 4.0, -34.0, 38.0)
            rr_ty = clamp(-side_speed * 3.8 - yaw_vel * 0.14 + math.cos(t * 3.8 + 1.1) * 4.8 - 4.0, -38.0, 34.0)

            for pos_arr, vel_arr, tx, ty in (
                (self.rib_l, self.vrib_l, rl_tx, rl_ty),
                (self.rib_r, self.vrib_r, rr_tx, rr_ty),
            ):
                vel_arr[0] += ((tx - pos_arr[0]) * 54.0 - vel_arr[0] * 9.2) * h
                vel_arr[1] += ((ty - pos_arr[1]) * 48.0 - vel_arr[1] * 8.6) * h
                nx = pos_arr[0] + vel_arr[0] * h
                ny = pos_arr[1] + vel_arr[1] * h
                cx = clamp(nx, -6.0, 48.0)  # Never clip forward through back corset!
                cy = clamp(ny, -40.0, 40.0)
                if cx != nx:
                    vel_arr[0] = 0.0
                if cy != ny:
                    vel_arr[1] = 0.0
                pos_arr[0], pos_arr[1] = cx, cy

        self.flow_pitch = clamp((self.skirt_rx["Skirt_B"] - self.skirt_rx["Skirt_F"]) * 0.18, -10.0, 10.0)
        self.flow_roll = clamp((self.skirt_rz["Skirt_FL"] + self.skirt_rz["Skirt_FR"]) * 0.25, -10.0, 10.0)

    def apply(self, pose):
        """Write computed cloth, hair-lock, and ribbon rotations into the evaluated bone pose dict."""
        pose["Skirt_Flow"] = (self.flow_pitch, 0.0, self.flow_roll)
        for name in self.SKIRT_BONES:
            pose[name] = (self.skirt_rx[name], 0.0, self.skirt_rz[name])
        pose["Hair_L"] = (self.hair_l[0], 0.0, self.hair_l[1])
        pose["Hair_R"] = (self.hair_r[0], 0.0, self.hair_r[1])
        pose["Ribbon_L"] = (self.rib_l[0], self.rib_l[1], 0.0)
        pose["Ribbon_R"] = (self.rib_r[0], self.rib_r[1], 0.0)
