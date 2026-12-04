"""Procedural dark-cinematic material library (build-time only: numpy + scipy + Pillow).

Every material produces an (albedo, height) pair.  Height is converted into a tangent-space
normal map (OpenGL convention: +X right, +Y up the image, +Z out of the surface) so that the
runtime can do real normal-mapped lighting in the CPU rasterisers and baked relief lighting
on the OpenGL 1.1 path (see engine/normalmap.py).

All noise is generated in the Fourier domain and is therefore perfectly tileable.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi
from scipy.spatial import cKDTree


# ----------------------------------------------------------------------------- noise
def pnoise(h, w, beta=1.6, seed=0, aniso=(1.0, 1.0)):
    """Periodic 1/f^beta noise normalised to 0..1.  aniso scales (y, x) frequency."""
    rng = np.random.default_rng(seed)
    white = rng.standard_normal((h, w))
    fy = np.fft.fftfreq(h)[:, None] * aniso[0]
    fx = np.fft.fftfreq(w)[None, :] * aniso[1]
    f = np.sqrt(fx * fx + fy * fy)
    amp = 1.0 / np.power(f * max(h, w) + 1.0, beta)
    amp[0, 0] = 0.0
    img = np.real(np.fft.ifft2(np.fft.fft2(white) * amp))
    lo, hi = np.percentile(img, (1.0, 99.0))
    return np.clip((img - lo) / max(hi - lo, 1e-9), 0.0, 1.0).astype(np.float32)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def blur(a, s):
    return ndi.gaussian_filter(a, s, mode="wrap")


def voronoi(h, w, n, seed):
    """Periodic Voronoi: returns (F1, F2, cell_id) with distances in tile-unit (0..1) space."""
    rng = np.random.default_rng(seed)
    pts = rng.random((n, 2))
    tiled = np.concatenate([pts + np.array([dx, dy]) for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    ids = np.tile(np.arange(n), 9)
    tree = cKDTree(tiled)
    yy, xx = np.mgrid[0:h, 0:w]
    q = np.stack([(xx + 0.5) / w, (yy + 0.5) / h], -1).reshape(-1, 2)
    d, i = tree.query(q, k=2)
    return (d[:, 0].reshape(h, w).astype(np.float32), d[:, 1].reshape(h, w).astype(np.float32),
            ids[i[:, 0]].reshape(h, w))


def hexcol(c):
    return np.array(c, dtype=np.float32) / 255.0


def ramp(t, cols):
    """Colour ramp over t in 0..1 through list of RGB (0..255) stops."""
    cols = [hexcol(c) for c in cols]
    n = len(cols) - 1
    x = np.clip(t, 0, 1) * n
    i = np.minimum(x.astype(np.int32), n - 1)
    f = (x - i)[..., None]
    arr = np.stack(cols)
    return arr[i] * (1 - f) + arr[i + 1] * f


# ----------------------------------------------------------------------------- normal maps
def height_to_normal(height, strength=3.0, wrap=True):
    """Tangent-space normal map (uint8 RGB) from a height field in 0..1."""
    if wrap:
        gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5
        gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5
    else:
        gy, gx = np.gradient(height)
    s = strength * height.shape[1] / 64.0
    nx, ny, nz = -gx * s, gy * s, np.ones_like(height)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    n = np.stack([nx / ln, ny / ln, nz / ln], -1)
    return np.clip((n * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8)


def luminance_height(rgb_u8, blur_px=0.8, wrap=True):
    """Derive a plausible height field from a painted texture (cloth weave, brick, relief)."""
    a = rgb_u8.astype(np.float32) / 255.0
    lum = a[..., 0] * 0.30 + a[..., 1] * 0.59 + a[..., 2] * 0.11
    mode = "wrap" if wrap else "nearest"
    hf = lum - ndi.gaussian_filter(lum, 6.0, mode=mode)
    return np.clip(0.5 + ndi.gaussian_filter(hf, blur_px, mode=mode) * 1.6, 0, 1)


# ----------------------------------------------------------------------------- surfaces
def _ao(h, radius=4.0, k=1.1):
    return np.clip(1.0 + (h - blur(h, radius)) * k, 0.45, 1.25)


def grime(h, w, seed, streak=2.5):
    """Vertical dripping soot/water-stain mask (0..1)."""
    a = pnoise(h, w, 1.8, seed, aniso=(1.0 / streak, 1.0 * streak))
    b = pnoise(h, w, 1.2, seed + 9)
    return np.clip(a * 0.7 + b * 0.5 - 0.15, 0, 1)


def _moss(alb, m, pal, tex):
    return alb * (1 - m[..., None] * 0.85) + hexcol(pal["moss"]) * m[..., None] * (0.5 + 0.5 * tex[..., None])


def brick(S, pal, seed, cols=4, rows=8, mortar=0.09, chip=1.0):
    h = w = S
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    warp_x = (pnoise(h, w, 2.2, seed + 1) - 0.5) * S * 0.018
    warp_y = (pnoise(h, w, 2.2, seed + 2) - 0.5) * S * 0.014
    X = (xx + warp_x) / S
    Y = (yy + warp_y) / S
    row = np.floor(Y * rows).astype(np.int32)
    off = (row % 2) * 0.5
    bx = X * cols - off
    col = np.floor(bx).astype(np.int32)
    fx = bx - col
    fy = Y * rows - row
    bw, bh = S / cols, S / rows
    edge = np.minimum(np.minimum(fx, 1 - fx) * bw, np.minimum(fy, 1 - fy) * bh)
    mpx = mortar * S / rows
    face = smoothstep(mpx, mpx + S * 0.020 * chip, edge)
    rng = np.random.default_rng(seed)
    tint = rng.random(rows * cols * 2)
    bid = (row % rows) * cols + (col % cols)
    var = tint[bid]
    tex = pnoise(h, w, 1.1, seed + 3)
    fine = pnoise(h, w, 0.5, seed + 4)
    hh = face * (0.62 + 0.2 * tex + 0.08 * fine + 0.1 * (var - 0.5)) + (1 - face) * 0.05
    cr_f1, cr_f2, _ = voronoi(h, w, 9, seed + 5)
    crack = smoothstep(0.012, 0.0, cr_f2 - cr_f1) * (pnoise(h, w, 1.5, seed + 6) > 0.5)
    hh = np.clip(hh - crack * 0.35, 0, 1)
    t = np.clip(0.25 + 0.55 * tex + 0.35 * (var - 0.5) + 0.25 * face, 0, 1)
    alb = ramp(t, pal["stone"]) * (_ao(hh, 5.0, 1.4))[..., None]
    alb = alb * (1.0 - 0.55 * grime(h, w, seed + 7)[..., None] * (0.5 + 0.5 * face[..., None]))
    alb = np.where((face < 0.5)[..., None], alb * 0.45 + hexcol(pal["mortar"]) * 0.35, alb)
    alb = alb * (1 - 0.65 * crack[..., None])
    if "moss" in pal:
        m = smoothstep(0.58, 0.8, pnoise(h, w, 1.4, seed + 8)) * (1.0 - face * 0.35)
        alb = _moss(alb, m, pal, tex)
        hh = hh + m * 0.06
    return alb, np.clip(hh, 0, 1)


def flagstone(S, pal, seed, cells=26):
    h = w = S
    f1, f2, cid = voronoi(h, w, cells, seed)
    d = (f2 - f1) * S / 7.0
    face = smoothstep(0.9, 3.6, d)
    rng = np.random.default_rng(seed + 3)
    var = rng.random(cells)[cid]
    tex = pnoise(h, w, 1.1, seed + 4)
    fine = pnoise(h, w, 0.5, seed + 5)
    hh = face * (0.6 + 0.22 * tex + 0.1 * fine + 0.1 * (var - 0.5)) + (1 - face) * 0.04
    crack = smoothstep(0.014, 0.0, np.abs(pnoise(h, w, 1.8, seed + 6) - 0.5)) * 0.9
    hh = np.clip(hh - crack * 0.3, 0, 1)
    t = np.clip(0.2 + 0.55 * tex + 0.3 * (var - 0.5) + 0.2 * face, 0, 1)
    alb = ramp(t, pal["stone"]) * _ao(hh, 5.0, 1.3)[..., None]
    alb = alb * (1 - 0.5 * grime(h, w, seed + 7, 1.2)[..., None])
    alb = alb * (1 - 0.6 * crack[..., None])
    alb = np.where((face < 0.45)[..., None], alb * 0.4 + hexcol(pal["mortar"]) * 0.3, alb)
    if "moss" in pal:
        m = smoothstep(0.56, 0.78, pnoise(h, w, 1.4, seed + 8)) * (0.6 + 0.4 * (1 - face))
        alb = _moss(alb, m, pal, tex)
    return alb, hh


def planks(S, pal, seed, n=8, horizontal=False, nails=True):
    h = w = S
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = (yy if horizontal else xx)
    v = (xx if horizontal else yy)
    pw = S / n
    idx = np.floor(u / pw).astype(np.int32)
    fu = (u / pw) - idx
    rng = np.random.default_rng(seed)
    var = rng.random(n)[idx % n]
    shift = rng.random(n) * S
    sh = shift[idx % n]
    seg = 2
    vv = (v + sh) % S
    fv = (vv / (S / seg)) % 1.0
    gap = np.minimum(np.minimum(fu, 1 - fu) * pw, np.minimum(fv, 1 - fv) * (S / seg) * 0.25 + 3.0)
    face = smoothstep(0.8, 3.2, gap)
    asp = (1.0 / 14.0, 1.0) if not horizontal else (1.0, 1.0 / 14.0)
    grain = pnoise(h, w, 1.5, seed + 1, aniso=asp)
    ring = 0.5 + 0.5 * np.sin((u / pw + grain * 3.0 + var * 9.0) * 11.0)
    hh = face * (0.55 + 0.25 * grain + 0.1 * ring) + (1 - face) * 0.03
    t = np.clip(0.22 + 0.5 * grain + 0.18 * ring + 0.25 * (var - 0.5) + 0.12 * face, 0, 1)
    alb = ramp(t, pal["stone"]) * _ao(hh, 3.0, 1.2)[..., None]
    alb = alb * (1 - 0.55 * grime(h, w, seed + 7, 1.5)[..., None])
    alb = np.where((face < 0.4)[..., None], alb * 0.35, alb)
    if nails:
        nm = np.zeros((h, w), np.float32)
        for i in range(n):
            for sgn in (0, 1):
                a0 = (i + 0.5) * pw
                b0 = (sgn * S / seg + 14 - shift[i]) % S
                for off in (-pw * 0.28, pw * 0.28):
                    X, Y = (b0, a0 + off) if horizontal else (a0 + off, b0)
                    dxw = np.abs(xx - X); dxw = np.minimum(dxw, S - dxw)
                    dyw = np.abs(yy - Y); dyw = np.minimum(dyw, S - dyw)
                    nm = np.maximum(nm, smoothstep(2.6, 1.0, np.hypot(dxw, dyw)))
        hh = np.clip(hh + nm * 0.2, 0, 1)
        alb = alb * (1 - nm[..., None] * 0.2) + nm[..., None] * hexcol(pal.get("metal", (90, 90, 96))) * 0.5
    return alb, hh


def marble(S, pal, seed, slabs=3):
    h = w = S
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = pnoise(h, w, 1.6, seed)
    vein = np.abs(np.sin((xx * 1.0 + yy * 0.0) / S * math.pi * 6 + (yy / S) * math.pi * 4 + n1 * 9.0))
    vein = smoothstep(0.0, 0.18, vein)
    fu = (xx / S * slabs) % 1.0
    fv = (yy / S * slabs) % 1.0
    edge = np.minimum(np.minimum(fu, 1 - fu), np.minimum(fv, 1 - fv)) * S / slabs
    face = smoothstep(0.8, 2.6, edge)
    hh = 0.55 * face + 0.1 * n1 - (1 - vein) * 0.05 + 0.02
    t = np.clip(0.18 + 0.55 * n1 + 0.25 * vein, 0, 1)
    alb = ramp(t, pal["stone"]) * _ao(hh, 4.0, 0.9)[..., None]
    alb = alb * (1 - (1 - vein[..., None]) * 0.35)
    alb = np.where((face < 0.5)[..., None], alb * 0.4, alb)
    return alb, np.clip(hh, 0, 1)


def bark(S, pal, seed):
    h = w = S
    n1 = pnoise(h, w, 1.5, seed, aniso=(1 / 10.0, 1.0))
    n2 = pnoise(h, w, 1.0, seed + 1, aniso=(1 / 4.0, 1.0))
    ridges = 0.5 + 0.5 * np.sin(np.linspace(0, 1, w, endpoint=False)[None, :] * math.pi * 2 * 14 + n1 * 7.0)
    hh = np.clip(0.25 + 0.55 * ridges * (0.6 + 0.4 * n2) + 0.12 * n1, 0, 1)
    t = np.clip(0.15 + 0.7 * hh, 0, 1)
    alb = ramp(t, pal["stone"]) * _ao(hh, 3.0, 1.4)[..., None]
    if "moss" in pal:
        m = smoothstep(0.6, 0.82, pnoise(h, w, 1.3, seed + 4))
        alb = alb * (1 - m[..., None] * 0.8) + hexcol(pal["moss"]) * m[..., None] * 0.7
    return alb, hh


def metal(S, pal, seed, panels=2):
    """Riveted, engraved, tarnished trim plates."""
    h = w = S
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = pnoise(h, w, 1.2, seed)
    n2 = pnoise(h, w, 0.4, seed + 1)
    fu = (xx / S * panels) % 1.0
    fv = (yy / S) % 1.0
    edge = np.minimum(np.minimum(fu, 1 - fu) * S / panels, np.minimum(fv, 1 - fv) * S)
    face = smoothstep(1.0, 5.0, edge)
    bevel = smoothstep(5.0, 12.0, edge)
    band = 0.5 + 0.5 * np.sin(fu * math.pi * 2 * 6) * np.sin(fv * math.pi * 2 * 3)
    engr = smoothstep(0.55, 0.62, band) * bevel
    rivets = np.zeros((h, w), np.float32)
    for px in (0.12, 0.88):
        for pu in range(panels):
            for py in (0.2, 0.8):
                d = np.hypot(xx - ((pu + px) / panels) * S, yy - py * S)
                rivets = np.maximum(rivets, smoothstep(5.0, 2.0, d))
    hh = np.clip(0.35 + 0.35 * face + 0.12 * bevel - 0.1 * engr + 0.2 * rivets + 0.05 * n2, 0, 1)
    t = np.clip(0.3 + 0.35 * n1 + 0.25 * face + 0.25 * rivets - 0.1 * engr, 0, 1)
    alb = ramp(t, pal["stone"]) * _ao(hh, 4.0, 1.0)[..., None]
    if "moss" in pal:
        patina = smoothstep(0.55, 0.8, pnoise(h, w, 1.5, seed + 3)) * (1 - bevel * 0.5)
        alb = alb * (1 - patina[..., None] * 0.55) + hexcol(pal["moss"]) * patina[..., None] * 0.55
    alb = np.where((face < 0.4)[..., None], alb * 0.4, alb)
    return alb, hh


MATERIALS = {"brick": brick, "flag": flagstone, "planks": planks, "marble": marble, "bark": bark, "metal": metal}


# ----------------------------------------------------------------------------- sigil floors
def disc_floor(S, pal, seed, kind, glow, sigil="star8", carpet=None):
    """Circular arena floor (one-shot UV disc): radial paving + glowing inlaid sigil."""
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    u = (xx + 0.5) / S - 0.5
    v = (yy + 0.5) / S - 0.5
    r = np.hypot(u, v) * 2.0
    ang = np.arctan2(v, u)
    n1 = pnoise(S, S, 1.2, seed)
    n2 = pnoise(S, S, 0.5, seed + 1)
    if kind == "planks":
        alb, hh = planks(S, pal, seed, n=12, horizontal=False)
    elif kind == "marble":
        alb, hh = marble(S, pal, seed, slabs=4)
    else:
        ring_n = 9
        ri = np.floor(r * ring_n)
        sectors = (12 + (ri * 4)).astype(np.float32)
        a = (ang / (2 * math.pi) + 0.5)
        sec_f = (a * sectors + (ri % 2) * 0.5) % 1.0
        ring_f = (r * ring_n) % 1.0
        e_ring = np.minimum(ring_f, 1 - ring_f) * S / (2 * ring_n)
        e_sec = np.minimum(sec_f, 1 - sec_f) * (2 * math.pi * np.maximum(r, 0.05) * S / 2) / np.maximum(sectors, 1)
        edge = np.minimum(e_ring, e_sec)
        face = smoothstep(0.7, 3.4, edge)
        rng = np.random.default_rng(seed + 11)
        var = rng.random(4096)[((ri * 131 + np.floor(a * sectors)) % 4096).astype(np.int32)]
        hh = face * (0.6 + 0.2 * n1 + 0.1 * n2 + 0.1 * (var - 0.5)) + (1 - face) * 0.04
        crack = smoothstep(0.012, 0.0, np.abs(pnoise(S, S, 1.8, seed + 6) - 0.5))
        hh = np.clip(hh - crack * 0.3, 0, 1)
        t = np.clip(0.2 + 0.55 * n1 + 0.3 * (var - 0.5) + 0.2 * face, 0, 1)
        alb = ramp(t, pal["stone"]) * _ao(hh, 5.0, 1.3)[..., None]
        alb = alb * (1 - 0.55 * crack[..., None])
        alb = np.where((face < 0.45)[..., None], alb * 0.4 + hexcol(pal["mortar"]) * 0.3, alb)
        if "moss" in pal:
            m = smoothstep(0.56, 0.78, pnoise(S, S, 1.4, seed + 8)) * (0.6 + 0.4 * (1 - face))
            alb = _moss(alb, m, pal, n2)

    # ---------------- sigil mask (supersampled) ----------------
    big = S * 2
    im = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(im)
    c = big / 2.0
    R = c * 0.96

    def ring(rad, wd):
        d.ellipse([c - R * rad, c - R * rad, c + R * rad, c + R * rad], outline=255, width=max(1, int(wd)))

    ring(0.97, 5); ring(0.90, 2); ring(0.62, 3); ring(0.34, 4)
    n_pts = {"star8": 8, "hex": 6}.get(sigil, 5)
    skip = n_pts // 2 if n_pts % 2 == 0 else 2
    for k in range(n_pts):
        a0 = 2 * math.pi * k / n_pts - math.pi / 2
        a1 = 2 * math.pi * ((k + skip) % n_pts) / n_pts - math.pi / 2
        d.line([c + R * 0.62 * math.cos(a0), c + R * 0.62 * math.sin(a0),
                c + R * 0.62 * math.cos(a1), c + R * 0.62 * math.sin(a1)], fill=255, width=3)
        for rr in (0.62, 0.90):
            ax, ay = c + R * rr * math.cos(a0), c + R * rr * math.sin(a0)
            d.ellipse([ax - 7, ay - 7, ax + 7, ay + 7], outline=255, width=2)
        for j in range(5):
            aa = a0 + (j + 0.5) * (2 * math.pi / n_pts) / 5
            r0, r1 = R * (0.915 + 0.015 * (j % 2)), R * 0.955
            d.line([c + r0 * math.cos(aa), c + r0 * math.sin(aa), c + r1 * math.cos(aa), c + r1 * math.sin(aa)], fill=255, width=2)
    pts = []
    for k in range(n_pts * 2):
        aa = 2 * math.pi * k / (n_pts * 2) - math.pi / 2
        rr = R * 0.34 * (1.0 if k % 2 == 0 else 0.5)
        pts.append((c + rr * math.cos(aa), c + rr * math.sin(aa)))
    d.polygon(pts, outline=255)
    sig = np.asarray(im.resize((S, S), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    sig_core = np.clip(sig * 1.4, 0, 1)
    halo = blur(sig, S * 0.012) * 1.8 + blur(sig, S * 0.04) * 1.2
    gc = hexcol(glow)
    hh = np.clip(hh - sig_core * 0.22, 0, 1)
    alb = alb * (1 - sig_core[..., None] * 0.7)
    alb = alb + gc * (sig_core[..., None] * (0.85 + 0.25 * n2[..., None]) + halo[..., None] * 0.20)
    if carpet is not None:
        hw = carpet.get("half", 0.165)
        strip = smoothstep(hw, hw - 0.012, np.abs(u))
        brocade = 0.65 + 0.35 * np.sin(yy * 0.38) * np.cos(xx * 0.38)
        alb = alb * (1 - strip[..., None]) + hexcol(carpet["color"]) * (brocade * (0.8 + 0.4 * n2))[..., None] * strip[..., None]
        trim = smoothstep(hw + 0.02, hw + 0.008, np.abs(u)) - smoothstep(hw - 0.004, hw - 0.016, np.abs(u))
        alb = alb + hexcol(carpet["trim"])[None, None, :] * np.clip(trim, 0, 1)[..., None] * 0.7
        hh = np.clip(hh + strip * 0.05 * brocade, 0, 1)
    vig = np.clip(1.06 - 0.62 * np.power(np.clip(r, 0, 1.2), 2.2), 0.18, 1.08)
    return alb * vig[..., None], hh


# ----------------------------------------------------------------------------- skies
def sky(W, H, spec, seed):
    """Layered cinematic sky: gradient, lit clouds, stars, moon/eclipse, atmospheric silhouettes."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = yy / (H - 1)
    top, mid, hor = hexcol(spec["top"]), hexcol(spec["mid"]), hexcol(spec["horizon"])
    hy = spec.get("horizon_y", 0.72)
    t = np.clip(v / hy, 0, 1)[..., None]
    lo = top + (mid - top) * (t / 0.55)
    hi = mid + (hor - mid) * np.power(np.clip((t - 0.55) / 0.45, 0, 1), 1.4)
    base = np.where(t < 0.55, lo, hi).astype(np.float32)

    cl = pnoise(H, W, 1.55, seed + 1, aniso=(1.0, 0.55))
    cl2 = pnoise(H, W, 1.0, seed + 2, aniso=(1.0, 0.7))
    cmask = smoothstep(spec.get("cloud_lo", 0.42), spec.get("cloud_hi", 0.78), cl * 0.75 + cl2 * 0.35)
    cmask = cmask * (1.0 - 0.6 * smoothstep(0.55, 0.9, v))
    mx, my = spec["moon"][0] * W, spec["moon"][1] * H
    mr = spec["moon"][2] * W
    dm = np.hypot(xx - mx, yy - my)
    lit = np.exp(-np.square(dm / (W * spec.get("moon_scatter", 0.22))))
    ccol = hexcol(spec["cloud"])
    cloud_rgb = ccol[None, None, :] * (0.25 + 1.3 * lit[..., None]) * (0.55 + 0.6 * cl2[..., None])
    base = base * (1 - cmask[..., None] * 0.72) + cloud_rgb * cmask[..., None] * 0.72

    if spec.get("stars", 0.0) > 0:
        st = np.zeros((H, W), np.float32)
        n = int(W * H * spec["stars"] * 0.0012)
        sx = rng.integers(0, W, n); sy = rng.integers(0, int(H * 0.7), n)
        st[sy, sx] = rng.random(n) ** 3 * 1.4
        st = ndi.gaussian_filter(st, 0.7) * 4.0
        base = base + st[..., None] * (1 - cmask[..., None]) * np.array([0.9, 0.95, 1.0], np.float32)

    mc = hexcol(spec["moon_color"])
    gcol = hexcol(spec.get("glow_color", spec["moon_color"]))
    glow = np.exp(-np.square(dm / (mr * 3.4))) * spec.get("moon_glow", 0.55)
    glow2 = np.exp(-np.square(dm / (mr * 9.0))) * 0.20
    base = base + (glow[..., None] + glow2[..., None]) * gcol
    disk = smoothstep(mr, mr * 0.965, dm)
    crater = pnoise(H, W, 1.3, seed + 3)
    surf = mc[None, None, :] * (0.62 + 0.38 * crater[..., None])
    if spec.get("eclipse"):
        ex, ey = mx + mr * 0.32, my - mr * 0.05
        occl = smoothstep(mr * 0.95, mr * 0.9, np.hypot(xx - ex, yy - ey))
        surf = surf * (1 - occl[..., None]) + hexcol(spec.get("eclipse_color", (6, 4, 10))) * occl[..., None]
        corona = np.exp(-np.square((dm - mr) / (mr * 0.20))) * (dm > mr * 0.9)
        base = base + corona[..., None] * gcol * 1.2
    base = base * (1 - disk[..., None] * 0.97) + surf * disk[..., None] * 0.97
    veil = smoothstep(0.55, 0.9, cl * 0.8 + cl2 * 0.4) * 0.35
    base = base * (1 - veil[..., None] * disk[..., None])

    hz = int(H * hy)
    for li, lay in enumerate(spec.get("layers", [])):
        im = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(im)
        wim = Image.new("L", (W, H), 0)
        wd = ImageDraw.Draw(wim)
        by = hz + int(H * lay.get("drop", 0.0))
        kind = lay["kind"]
        sc = lay.get("scale", 1.0)
        lr = np.random.default_rng(seed + 50 + li)
        x = -20
        while x < W + 20 and kind not in ("mountains", "sea"):
            if kind in ("spires", "gothic"):
                bw = int(lr.integers(12, 34) * sc)
                bh = int(lr.integers(18, 105) * sc)
                d.rectangle([x, by - bh, x + bw, H], fill=255)
                for _ in range(int(lr.integers(0, 4))):
                    wx, wy = x + int(lr.integers(3, max(4, bw - 3))), by - int(lr.integers(8, max(9, bh)))
                    wd.rectangle([wx, wy, wx + 2, wy + 4], fill=int(lr.integers(120, 255)))
                if lr.random() < 0.8:
                    d.polygon([(x - 3, by - bh), (x + bw + 3, by - bh), (x + bw // 2, by - bh - int(bw * lr.uniform(1.4, 3.8)))], fill=255)
                if kind == "gothic" and lr.random() < 0.5:
                    d.pieslice([x - 4, by - bh - bw // 2, x + bw + 4, by - bh + bw // 2], 180, 360, fill=255)
                x += bw + int(lr.integers(-6, 30))
            elif kind == "ruins":
                bw = int(lr.integers(18, 56) * sc)
                bh = int(lr.integers(16, 78) * sc)
                d.rectangle([x, by - bh, x + bw, H], fill=255)
                for _ in range(int(lr.integers(1, 4))):
                    cx = x + int(lr.integers(0, bw))
                    d.polygon([(cx, by - bh), (cx + int(lr.integers(4, 12)), by - bh - int(lr.integers(6, 30))), (cx + int(lr.integers(12, 24)), by - bh)], fill=255)
                x += bw + int(lr.integers(-10, 24))
            elif kind == "masts":
                if lr.random() < 0.22:
                    mh = int(lr.integers(80, 230) * sc)
                    d.rectangle([x, by - mh, x + 3, H], fill=255)
                    for yv in range(by - mh + 10, by - 20, int(lr.integers(34, 60))):
                        sw = int(lr.integers(30, 80))
                        d.polygon([(x - sw // 2, yv), (x + sw // 2, yv), (x + sw // 2 - 6, yv + 36), (x - sw // 2 + 6, yv + 30)], fill=255)
                x += int(lr.integers(14, 60))
            elif kind == "trees":
                th = int(lr.integers(60, 220) * sc)
                tw = int(lr.integers(5, 14))
                d.rectangle([x, by - th, x + tw, H], fill=255)
                for _ in range(int(lr.integers(3, 8))):
                    yb = by - int(lr.uniform(0.25, 0.95) * th)
                    dx = int(lr.integers(25, 90)) * (1 if lr.random() < 0.5 else -1)
                    d.line([x + tw // 2, yb, x + dx, yb - int(lr.integers(20, 60))], fill=255, width=int(lr.integers(2, 5)))
                x += int(lr.integers(24, 70))
            else:
                x += 40
        if kind == "mountains":
            prof = by - (pnoise(1, W, 1.8, seed + 70 + li)[0] * sc * H * 0.22 + 10)
            for xi in range(W):
                d.line([xi, int(prof[xi]), xi, H], fill=255)
        if kind == "sea":
            d.rectangle([0, by, W, H], fill=255)
        m = np.asarray(im.filter(ImageFilter.GaussianBlur(lay.get("soft", 0.8))), dtype=np.float32) / 255.0
        rim = np.clip(m - ndi.shift(m, (6, 0), order=1, mode="nearest"), 0, 1)
        col = hexcol(lay["color"])[None, None, :] * np.ones((H, W, 1), np.float32)
        col = col + rim[..., None] * hexcol(lay.get("rim", lay["color"])) * lay.get("rim_k", 0.0)
        haze = smoothstep(by - H * 0.25, by + H * 0.10, yy)[..., None] * lay.get("haze", 0.0)
        col = col * (1 - haze) + hor[None, None, :] * 0.7 * haze
        base = base * (1 - m[..., None]) + col * m[..., None]
        if lay.get("windows") is not None:
            wmask = np.asarray(wim.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) / 255.0
            base = base + wmask[..., None] * hexcol(lay["windows"]) * 0.9

    band = np.exp(-np.square((yy - hz) / (H * 0.13)))[..., None]
    base = base + band * hor[None, None, :] * spec.get("fog_band", 0.35)
    xn = (xx / W - 0.5) * 2.0
    vig = np.clip(1.0 - 0.42 * (xn ** 2) - 0.30 * ((v - 0.45) * 2.0) ** 2, 0.25, 1.0)[..., None]
    base = base * vig * spec.get("exposure", 1.0)
    base = base / (1.0 + base * 0.55) * 1.55
    lum = (base[..., 0] * 0.3 + base[..., 1] * 0.59 + base[..., 2] * 0.11)[..., None]
    base = lum + (base - lum) * spec.get("sat", 1.25)
    grain = rng.standard_normal((H, W, 1)).astype(np.float32) * 0.012
    return np.clip(base + grain, 0, 1)
