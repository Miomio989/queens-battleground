"""v0.00.0.20 character silhouette pass (post-process of the sculpted meshes, tools/build_characters.py):

  * FEET   shoes are longer and a touch wider (toe box x1.16 forward of the ankle, +7 % width, slightly deeper
           heel) - the previous feet read as doll pegs under the long skirts and made the stance look unstable.
  * HAIR   the hanging locks (everything below the skull) get a travelling S-wave across the strand direction and a
           soft outward flare towards the tips, with a per-fighter phase / amplitude (heavy rolling waves for Marazel and
           Zaelith, stiff straight cut for Isolde and Vesper, big springy curls for Lisette).  This breaks the
           ruler-straight card silhouette without touching UVs, weights or the skull cap.
  * ARMS   forearm taper - a slightly fuller forearm flexor and a slimmer wrist for a more natural anime arm line.

Geometry only (tools/rebuild_models.py); textures are untouched.  Idempotent: register() twice does nothing.
Wraps the builder functions of tools.build_characters; skin weights/UVs unchanged.
"""
import math

FOOT_LEN_K = 1.16
FOOT_WIDTH_K = 1.07
HAIR_WAVE = {   # amplitude (m) of the lateral wave at the tips, wave count along the strand, flare (m) at the tips
    "lisette": (0.024, 3.2, 0.022), "mireille": (0.014, 2.4, 0.014), "isolde": (0.006, 1.6, 0.006),
    "akane": (0.012, 2.2, 0.012), "seraphine": (0.016, 2.6, 0.016), "nyx": (0.018, 2.8, 0.016),
    "vesper": (0.007, 1.8, 0.008), "zaelith": (0.020, 2.2, 0.020), "marazel": (0.022, 3.0, 0.022),
    "caelithe": (0.010, 2.0, 0.010),
}
HAIR_PHASE = {cid: 0.9 * i for i, cid in enumerate(HAIR_WAVE)}
SKULL_Y = 1.40      # hair above this height is the cap / bangs and stays put
HEAD_AXIS = (0.0, -0.002)


def _ss(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def _hair_wave(char_id, mb):
    amp, waves, flare = HAIR_WAVE.get(char_id, (0.012, 2.2, 0.012))
    ph = HAIR_PHASE.get(char_id, 0.0)
    out = []
    for (x, y, z) in mb.pos:
        t = _ss(SKULL_Y, 0.55, y)                    # 0 at the skull, 1 at the lowest tips
        if t <= 0.0:
            out.append((x, y, z))
            continue
        rx, rz = x - HEAD_AXIS[0], z - HEAD_AXIS[1]
        rr = math.hypot(rx, rz)
        if rr < 1e-5:
            out.append((x, y, z))
            continue
        nx, nz = rx / rr, rz / rr                    # outward radial direction around the head axis
        tx, tz = -nz, nx                             # tangent
        ang = math.atan2(rx, rz)
        lock = math.sin(ang * 7.0 + ph) * 0.5 + 0.5  # each lock gets its own wave strength (neighbouring locks differ)
        wv = math.sin((SKULL_Y - y) / 0.9 * waves * math.tau + ang * 3.0 + ph)
        lat = amp * t * (0.45 + 0.55 * lock) * wv
        rad = flare * (t ** 1.5) * (0.55 + 0.45 * math.sin((SKULL_Y - y) / 0.9 * waves * math.tau * 0.5 + ph + 1.3))
        out.append((x + tx * lat + nx * rad, y, z + tz * lat + nz * rad))
    mb.pos = out


def _longer_feet(mb):
    """Stretch the toe box forward of the ankle and widen the shoe; smooth falloff up the ankle."""
    out = []
    for (x, y, z) in mb.pos:
        w = _ss(0.115, 0.045, y)
        if w <= 0.0:
            out.append((x, y, z))
            continue
        xc = 0.084 if x >= 0 else -0.084
        z0 = -0.012
        if z > z0:
            z = z0 + (z - z0) * (1.0 + (FOOT_LEN_K - 1.0) * w)
        else:
            z = z0 + (z - z0) * (1.0 + 0.04 * w)          # a little more heel
        x = xc + (x - xc) * (1.0 + (FOOT_WIDTH_K - 1.0) * w)
        out.append((x, y, z))
    mb.pos = out


def _forearm_taper(mb):
    """Fuller flexor mass near the elbow, slimmer wrist (arm tube only: |x| in 0.38-0.60 along the arm axis)."""
    out = []
    for (x, y, z) in mb.pos:
        ax = abs(x)
        if 0.40 <= ax <= 0.60:
            k = 1.0 + 0.035 * math.exp(-0.5 * ((ax - 0.46) / 0.035) ** 2) - 0.07 * _ss(0.52, 0.60, ax)
            yc, zc = 1.329, -0.012
            y = yc + (y - yc) * k
            z = zc + (z - zc) * k
        out.append((x, y, z))
    mb.pos = out


def register(bc):
    if getattr(bc, "_v20_done", False):
        return
    bc._v20_done = True
    orig_hair, orig_legs, orig_arms = bc.build_hair, bc.build_anime_legs_and_boots, bc.build_anime_arms

    def build_hair(char_id, bi, lod):
        mb = orig_hair(char_id, bi, lod)
        _hair_wave(char_id, mb)
        return mb

    def build_legs(char_id, bi, lod=0):
        legs_mb, boots_mb = orig_legs(char_id, bi, lod)
        _longer_feet(boots_mb)
        return legs_mb, boots_mb

    def build_arms(char_id, bi, lod=0):
        mb = orig_arms(char_id, bi, lod)
        # only the sleeve tube is tapered; hand/fingers sit beyond |x| 0.60
        _forearm_taper(mb)
        return mb

    bc.build_hair, bc.build_anime_legs_and_boots, bc.build_anime_arms = build_hair, build_legs, build_arms
