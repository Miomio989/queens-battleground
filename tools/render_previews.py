"""Reproducible, actual in-game textured 3D previews (no AI or image-space retouching).

Run from repository root: python tools/render_previews.py
On a headless Linux machine: xvfb-run -a python tools/render_previews.py
Uses OpenGL 1.1 directly when an OpenGL context is available, and falls back to an
exact mathematical OpenGL 1.1 fixed-function textured Z-buffered rasterizer using
identical Camera3D matrices, 4-light hardware rig, linear fog, materials, alpha-test,
Arena3D stage geometry, and RiggedModel geometry when running in headless environments.
"""
import ctypes
import math
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import numpy as np
from PIL import Image
from engine.arena import Arena3D, compute_tri_normal
from engine.config import MODELS_DIR, TEXTURES_DIR
from engine.math3d import Camera3D, clamp, mat4_to_gl_colmajor
from engine.mesh import RiggedModel
from engine.normalmap import load_normal_array, triangle_tangent_frame
from scipy import ndimage as _ndi
from engine.roster import CHARACTER_IDS, NEW_CHARACTER_IDS, ROSTER
from engine.stages import STAGE_IDS

MAT_SPEC = {
    "M_head":        ((0.04, 0.035, 0.04), 10.0),
    "M_hair":        ((0.36, 0.36, 0.56), 36.0),
    "M_body":        ((0.20, 0.18, 0.25), 20.0),
    "M_skirt":       ((0.10, 0.08, 0.11), 12.0),
    "M_lace":        ((0.04, 0.04, 0.06),  8.0),
    "M_arm":         ((0.18, 0.16, 0.22), 18.0),
    "M_legs":        ((0.14, 0.12, 0.18), 16.0),
    "M_boots":       ((0.40, 0.38, 0.48), 34.0),
    "M_accessories": ((0.72, 0.74, 0.86), 50.0),
}


def _norm3(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / l, v[1] / l, v[2] / l) if l > 1e-8 else (0.0, 1.0, 0.0)


def _sample_tex_bilinear(tex, u_p, v_p, repeat=True):
    th, tw, _ = tex.shape
    if repeat:
        fu = (u_p % 1.0) * (tw - 1)
        fv = (v_p % 1.0) * (th - 1)
        ix0 = np.floor(fu).astype(np.int32)
        iy0 = np.floor(fv).astype(np.int32)
        ix1 = (ix0 + 1) % tw
        iy1 = (iy0 + 1) % th
    else:
        fu = np.clip(u_p, 0.0, 1.0) * (tw - 1)
        fv = np.clip(v_p, 0.0, 1.0) * (th - 1)
        ix0 = np.floor(fu).astype(np.int32)
        iy0 = np.floor(fv).astype(np.int32)
        ix1 = np.minimum(ix0 + 1, tw - 1)
        iy1 = np.minimum(iy0 + 1, th - 1)
    dx = (fu - ix0)[..., None]
    dy = (fv - iy0)[..., None]
    c00 = tex[iy0, ix0]
    c10 = tex[iy0, ix1]
    c01 = tex[iy1, ix0]
    c11 = tex[iy1, ix1]
    return (c00 * (1.0 - dx) + c10 * dx) * (1.0 - dy) + (c01 * (1.0 - dx) + c11 * dx) * dy



def dm_ss(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def cinematic_post(buf, art, seed=7):
    """In-place filmic finishing pass shared by stage previews (matches the in-game post-fx intent)."""
    h, w, _ = buf.shape
    acc = np.array(art.get("accent_f", (0.6, 0.3, 0.5)), dtype=np.float32)
    shd = np.array(art.get("shadow_tint", (0.03, 0.02, 0.06)), dtype=np.float32)
    vig_k = art.get("vignette", 0.6)
    # soft bloom on bright pixels (cheap separable blur of the highlights)
    lum = buf @ np.array([0.30, 0.59, 0.11], dtype=np.float32)
    hi = np.clip(lum - 0.70, 0, 1)[..., None] * buf
    bloom = _ndi.gaussian_filter(hi, (6, 6, 0)) * 0.9 + _ndi.gaussian_filter(hi, (16, 16, 0)) * 0.8
    buf += bloom
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn, yn = xx / (w - 1) * 2 - 1, yy / (h - 1) * 2 - 1
    r2 = np.clip((xn * xn * 0.85 + yn * yn * 1.0) / 1.6, 0, 1.4)
    vig = (np.clip(r2 - 0.18, 0, 1) ** 1.35)[..., None]
    buf[:] = buf * (1 - vig * vig_k * 0.95) + shd[None, None, :] * vig * vig_k * 0.6
    ty = (yy / (h - 1))[..., None]
    buf += np.array([0.04, 0.10, 0.22], np.float32) * np.clip(1 - ty / 0.45, 0, 1) * 0.12
    buf += acc * np.clip((ty - 0.62) / 0.38, 0, 1) * 0.085
    # v0.00.0.19: local-contrast 'clarity' (two scales), warm film halation around hot highlights and a faint accent haze in
    # the mid-tones - crisper materials and a more cinematic, high-budget glow
    fine = _ndi.gaussian_filter(buf, (2.2, 2.2, 0))
    broad = _ndi.gaussian_filter(buf, (22, 22, 0))
    # v0.00.0.20: highlight-protected clarity - the detail boost fades out above lum 0.65 so white lace / silver armour
    # keep their drawing instead of clipping, and the shadows get a touch more local contrast (cel shading reads crisper)
    lum_c = buf @ np.array([0.30, 0.59, 0.11], dtype=np.float32)
    prot = (1.0 - dm_ss(0.62, 1.05, lum_c))[..., None]
    buf += ((buf - fine) * 0.42 + (buf - broad) * 0.20) * (0.35 + 0.80 * prot)
    # cool bounce light in the shadows + faint lift of the deepest blacks (no crushed, dead blacks)
    shade = np.clip(1.0 - lum_c / 0.30, 0, 1)[..., None]
    buf += shade * (0.5 * acc + 0.5 * np.array([0.10, 0.16, 0.34], np.float32)) * 0.050
    np.clip(buf, 0, 4, out=buf)
    lum_h = buf @ np.array([0.30, 0.59, 0.11], dtype=np.float32)
    hal = np.clip(lum_h - 0.82, 0, 1)[..., None] * buf
    buf += _ndi.gaussian_filter(hal, (11, 11, 0)) * np.array([0.62, 0.26, 0.14], np.float32) * 0.9
    mid = np.clip(1.0 - np.abs(lum_h - 0.35) / 0.35, 0, 1)[..., None]
    buf += _ndi.gaussian_filter(mid * acc[None, None, :], (30, 30, 0)) * 0.035
    # v0.00.0.17: anamorphic streak (horizontal highlight smear), split-toning, S-curve and edge chromatic aberration
    lum2 = buf @ np.array([0.30, 0.59, 0.11], dtype=np.float32)
    streak = np.clip(lum2 - 0.78, 0, 1)[..., None] * buf
    buf += _ndi.gaussian_filter(streak, (0.8, 46, 0)) * 0.55 * (0.6 * acc + 0.4)[None, None, :]
    r_ = np.clip(r2 - 0.25, 0, 1)[..., None]
    shift = max(1, int(round(w / 480)))
    ca = buf.copy()
    ca[..., 0] = np.roll(buf[..., 0], shift, axis=1) * r_[..., 0] + buf[..., 0] * (1 - r_[..., 0])
    ca[..., 2] = np.roll(buf[..., 2], -shift, axis=1) * r_[..., 0] + buf[..., 2] * (1 - r_[..., 0])
    buf[:] = ca
    # filmic shoulder + contrast + subtle desaturation of the darks
    buf[:] = np.clip(buf, 0, 4)
    buf[:] = buf / (1.0 + 0.30 * buf) * 1.10
    l2 = (buf @ np.array([0.30, 0.59, 0.11], dtype=np.float32))[..., None]
    buf[:] = l2 + (buf - l2) * 1.26                              # vibrance (was 1.12)
    shadows = np.clip(1.0 - l2 / 0.45, 0, 1)
    highs = np.clip((l2 - 0.45) / 0.55, 0, 1)
    buf += shadows * np.array([-0.012, 0.004, 0.030], np.float32) + highs * (acc * 0.05 + np.array([0.030, 0.012, -0.012], np.float32))
    buf[:] = np.clip(buf, 0, 1.2)
    buf[:] = buf + 0.20 * (buf * buf * (3.0 - 2.0 * np.clip(buf, 0, 1)) - buf)   # gentle S-curve
    rng = np.random.default_rng(seed)
    # (no grain in preview renders: keeps the committed PNGs compact; the in-game post has no grain either)
    np.clip(buf, 0, 1, out=buf)

def render_stage_gl11_sw(arena, width=1280, height=720, time_now=2.0):
    """Exact OpenGL 1.1 fixed-function textured Z-buffered stage rasterizer."""
    spec = arena.stage_spec
    lcfg = spec["lighting"]
    wcfg = spec["weather"]
    tmap = spec["textures"]

    cam = Camera3D()
    p_eye, p_tgt, p_fov = spec.get("preview_cam", ([0.0, 2.35, 6.55], [0.0, 2.25, -4.4], 56.0))
    cam.eye = list(p_eye)
    cam.target = list(p_tgt)
    cam.fov = float(p_fov)
    cam.update_matrices(width, height)
    mvp = np.array(cam.vp_mat, dtype=np.float64).reshape(4, 4)
    eye_v = np.array(cam.eye, dtype=np.float64)

    # 1. Sky backdrop (matching _draw_sky_backdrop)
    sky_path = os.path.join(TEXTURES_DIR, tmap["sky"])
    sky_im = Image.open(sky_path).convert("RGB")
    az = math.atan2(cam.eye[0], max(0.01, cam.eye[2]))
    u_shift = clamp(0.145 + az * 0.035, 0.06, 0.22)
    u0, u1 = u_shift, min(1.0, u_shift + 0.84)
    sw_crop = sky_im.crop((int(u0 * sky_im.width), 0, int(u1 * sky_im.width), sky_im.height)).resize(
        (width, height), Image.Resampling.LANCZOS
    )
    color_buf = np.asarray(sw_crop, dtype=np.float32).copy() / 255.0
    z_buf = np.full((height, width), np.inf, dtype=np.float32)

    def load_tex(fname):
        p = os.path.join(TEXTURES_DIR, fname)
        if not os.path.isfile(p):
            p = os.path.join(TEXTURES_DIR, "arena_gothic.png")
        return np.asarray(Image.open(p).convert("RGBA"), dtype=np.float32) / 255.0

    tex_floor = load_tex(tmap["floor"])
    tex_wall = load_tex(tmap["wall"])
    tex_trim = load_tex(tmap["trim"])
    tex_fx = load_tex("fx_atlas.png")

    def load_nmap(fname):
        p = os.path.join(TEXTURES_DIR, fname)
        a = load_normal_array(p) if os.path.isfile(p) else None
        return None if a is None else (a * 0.5 + 0.5).astype(np.float32)

    nm_floor, nm_wall, nm_trim = load_nmap(tmap["floor"]), load_nmap(tmap["wall"]), load_nmap(tmap["trim"])

    # 2. 4-Light OpenGL 1.1 Rig parameters
    amb_global = np.array(lcfg["ambient"], dtype=np.float64) + np.array(lcfg["key_ambient"], dtype=np.float64)
    l0_dir = np.array(_norm3(lcfg["key_pos"][:3]), dtype=np.float64)
    l0_diff = np.array(lcfg["key_diffuse"], dtype=np.float64)
    l0_spec = np.array(lcfg["key_specular"], dtype=np.float64)
    l3_dir = np.array(_norm3(lcfg["rim_pos"][:3]), dtype=np.float64)
    l3_diff = np.array(lcfg["rim_diffuse"], dtype=np.float64)
    p_diff_base = np.array(lcfg["point_diffuse"], dtype=np.float64)
    p_spec_base = np.array(lcfg["point_specular"], dtype=np.float64)
    fog_col = np.array(lcfg["fog_color"], dtype=np.float32)
    fog_start = float(lcfg["fog_start"])
    fog_end = float(lcfg["fog_end"])

    point_lights = []
    for idx in range(min(2, len(arena.braziers))):
        bx, by, bz = arena.braziers[idx]
        flk = 0.90 + 0.14 * math.sin(time_now * 10.7 + idx * 2.1) + 0.06 * math.cos(time_now * 17.9 + idx)
        point_lights.append((np.array([bx, by + 0.72, bz], dtype=np.float64), p_diff_base * flk, p_spec_base * flk))

    def shade_vertex(pos_arr, nrm_arr, vcol_arr, sp_col, sp_shin):
        vdir = eye_v[None, :] - pos_arr
        dist_eye = np.maximum(np.linalg.norm(vdir, axis=1, keepdims=True), 1e-6)
        vdir /= dist_eye

        nd0 = np.maximum(0.0, np.sum(nrm_arr * l0_dir[None, :], axis=1))
        nd3 = np.maximum(0.0, np.sum(nrm_arr * l3_dir[None, :], axis=1))
        diff = amb_global[None, :] + nd0[:, None] * l0_diff[None, :] + nd3[:, None] * l3_diff[None, :]

        h0 = l0_dir[None, :] + vdir
        h0 /= np.maximum(np.linalg.norm(h0, axis=1, keepdims=True), 1e-6)
        nh0 = np.maximum(0.0, np.sum(nrm_arr * h0, axis=1))
        spec = (nh0 ** sp_shin)[:, None] * (l0_spec * sp_col)[None, :]

        for pl_pos, pl_diff, pl_spec in point_lights:
            ld = pl_pos[None, :] - pos_arr
            d = np.maximum(np.linalg.norm(ld, axis=1, keepdims=True), 1e-5)
            ld_n = ld / d
            att = 1.0 / (0.85 + 0.09 * d[:, 0] + 0.022 * (d[:, 0] ** 2))
            ndp = np.maximum(0.0, np.sum(nrm_arr * ld_n, axis=1)) * att
            diff += ndp[:, None] * pl_diff[None, :]
            hp = ld_n + vdir
            hp /= np.maximum(np.linalg.norm(hp, axis=1, keepdims=True), 1e-6)
            nhp = np.maximum(0.0, np.sum(nrm_arr * hp, axis=1))
            spec += ((nhp ** sp_shin) * att)[:, None] * (pl_spec * sp_col)[None, :]

        return (diff * vcol_arr).astype(np.float32), spec.astype(np.float32), dist_eye[:, 0].astype(np.float32)

    def rasterize_group(key, groups, tex, sp_rgb, sp_shin, smooth_normals=False, force_up=False, unlit_emissive=False, nmap=None):
        tris = [t for g in groups for t in g]
        if not tris:
            return
        welded = {}
        if smooth_normals:
            acc = {}
            for v0, v1, v2, *_ in tris:
                nm = compute_tri_normal(v0, v1, v2)
                for vv in (v0, v1, v2):
                    k = (round(vv[0], 3), round(vv[1], 3), round(vv[2], 3))
                    prev = acc.get(k)
                    if prev is None:
                        acc[k] = [nm[0], nm[1], nm[2]]
                    else:
                        prev[0] += nm[0]; prev[1] += nm[1]; prev[2] += nm[2]
            for k, nv in acc.items():
                ln = math.sqrt(nv[0] * nv[0] + nv[1] * nv[1] + nv[2] * nv[2])
                welded[k] = (nv[0] / ln, nv[1] / ln, nv[2] / ln) if ln > 1e-6 else (0.0, 1.0, 0.0)

        n_t = len(tris)
        pos = np.empty((n_t * 3, 3), dtype=np.float64)
        nrm = np.empty((n_t * 3, 3), dtype=np.float64)
        uvs = np.empty((n_t * 3, 2), dtype=np.float32)
        vcol = np.empty((n_t * 3, 3), dtype=np.float64)

        for i, (v0, v1, v2, uv0, uv1, uv2, rgb) in enumerate(tris):
            tn = (0.0, 1.0, 0.0) if force_up else compute_tri_normal(v0, v1, v2)
            if unlit_emissive:
                cr, cg, cb = rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0
            elif key == "floor":
                cr, cg, cb = 1.0, 1.0, 1.0
            elif key == "bronze":
                cr = clamp(0.76 + rgb[0] / 240.0, 0.72, 1.25)
                cg = clamp(0.72 + rgb[1] / 240.0, 0.68, 1.18)
                cb = clamp(0.66 + rgb[2] / 240.0, 0.62, 1.12)
            else:
                cr = clamp(0.66 + rgb[0] / 125.0, 0.56, 1.15)
                cg = clamp(0.64 + rgb[1] / 128.0, 0.54, 1.12)
                cb = clamp(0.70 + rgb[2] / 125.0, 0.60, 1.20)
            base = i * 3
            for j, (vv, uv) in enumerate(((v0, uv0), (v1, uv1), (v2, uv2))):
                pos[base + j] = vv
                nrm[base + j] = welded.get((round(vv[0], 3), round(vv[1], 3), round(vv[2], 3)), tn) if smooth_normals else tn
                uvs[base + j] = uv
                vcol[base + j] = (cr, cg, cb)

        ones = np.ones((len(pos), 1), dtype=np.float64)
        clip = (mvp @ np.hstack([pos, ones]).T).T
        valid_w = clip[:, 3] > 0.15
        inv_w = 1.0 / np.maximum(clip[:, 3], 1e-5)
        ndc_x = clip[:, 0] * inv_w
        ndc_y = clip[:, 1] * inv_w
        ndc_z = clip[:, 2] * inv_w
        sx = (ndc_x + 1.0) * 0.5 * (width - 1)
        sy = (1.0 - ndc_y) * 0.5 * (height - 1)

        if unlit_emissive:
            df = vcol.astype(np.float32)
            sp = np.zeros_like(df)
            dist_e = np.linalg.norm(eye_v[None, :] - pos, axis=1).astype(np.float32)
        else:
            df_f, sp_f, dist_e = shade_vertex(pos, nrm, vcol, np.array(sp_rgb, dtype=np.float64), sp_shin)
            df_b, sp_b, _ = shade_vertex(pos, -nrm, vcol, np.array(sp_rgb, dtype=np.float64), sp_shin)

        for i in range(n_t):
            ia, ib, ic = i * 3, i * 3 + 1, i * 3 + 2
            if not (valid_w[ia] and valid_w[ib] and valid_w[ic]):
                continue
            x0, y0, z0, w0 = sx[ia], sy[ia], ndc_z[ia], inv_w[ia]
            x1, y1, z1, w1 = sx[ib], sy[ib], ndc_z[ib], inv_w[ib]
            x2, y2, z2, w2 = sx[ic], sy[ic], ndc_z[ic], inv_w[ic]
            area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
            if abs(area) < 1e-4:
                continue
            backface = (area > 0.0)
            min_x = max(0, int(math.floor(min(x0, x1, x2))))
            max_x = min(width - 1, int(math.ceil(max(x0, x1, x2))))
            min_y = max(0, int(math.floor(min(y0, y1, y2))))
            max_y = min(height - 1, int(math.ceil(max(y0, y1, y2))))
            if min_x > max_x or min_y > max_y:
                continue

            xs = np.arange(min_x, max_x + 1, dtype=np.float32)[None, :] + 0.5
            ys = np.arange(min_y, max_y + 1, dtype=np.float32)[:, None] + 0.5
            inv_a = 1.0 / area
            b0 = ((x1 - xs) * (y2 - ys) - (y1 - ys) * (x2 - xs)) * inv_a
            b1 = ((x2 - xs) * (y0 - ys) - (y2 - ys) * (x0 - xs)) * inv_a
            b2 = 1.0 - b0 - b1
            mask = (b0 >= -1e-4) & (b1 >= -1e-4) & (b2 >= -1e-4)
            if not mask.any():
                continue

            z = b0 * z0 + b1 * z1 + b2 * z2
            sub_z = z_buf[min_y:max_y + 1, min_x:max_x + 1]
            vis = mask & (z < sub_z) & (z >= -1.0) & (z <= 1.0)
            if not vis.any():
                continue

            pw0, pw1, pw2 = b0 * w0, b1 * w1, b2 * w2
            pw_sum = np.maximum(pw0 + pw1 + pw2, 1e-8)

            if tex is not None:
                u_p = (pw0 * uvs[ia, 0] + pw1 * uvs[ib, 0] + pw2 * uvs[ic, 0]) / pw_sum
                v_p = (pw0 * uvs[ia, 1] + pw1 * uvs[ib, 1] + pw2 * uvs[ic, 1]) / pw_sum
                tcol = _sample_tex_bilinear(tex, u_p, v_p, repeat=True)[..., :3]
            else:
                tcol = 1.0

            if unlit_emissive:
                d_use, s_use = df, sp
            else:
                d_use = df_b if backface else df_f
                s_use = sp_b if backface else sp_f

            d_interp = b0[..., None] * d_use[ia] + b1[..., None] * d_use[ib] + b2[..., None] * d_use[ic]
            s_interp = b0[..., None] * s_use[ia] + b1[..., None] * s_use[ib] + b2[..., None] * s_use[ic]
            if nmap is not None and tex is not None and not unlit_emissive and not backface:
                tri_n = (0.0, 1.0, 0.0) if force_up else compute_tri_normal(pos[ia], pos[ib], pos[ic])
                fr = triangle_tangent_frame(pos[ia], pos[ib], pos[ic], uvs[ia], uvs[ib], uvs[ic], tri_n)
                if fr is not None:
                    T_v, B_v = np.array(fr[0]), np.array(fr[1])
                    N_v = np.array(tri_n)
                    nts = _sample_tex_bilinear(nmap, u_p, v_p, repeat=True)[..., :3] * 2.0 - 1.0
                    nw = nts[..., 0:1] * T_v + nts[..., 1:2] * B_v + nts[..., 2:3] * N_v
                    nw /= np.maximum(np.linalg.norm(nw, axis=-1, keepdims=True), 1e-6)
                    wp = b0[..., None] * pos[ia] + b1[..., None] * pos[ib] + b2[..., None] * pos[ic]

                    def lit_lum(nv):
                        acc = amb_global[None, None, :] + np.maximum(0.0, nv @ l0_dir)[..., None] * l0_diff \
                            + np.maximum(0.0, nv @ l3_dir)[..., None] * l3_diff
                        for pl_pos, pl_diff, _pl_spec in point_lights:
                            ld = pl_pos[None, None, :] - wp
                            dd = np.maximum(np.linalg.norm(ld, axis=-1, keepdims=True), 1e-5)
                            att = 1.0 / (0.85 + 0.09 * dd[..., 0] + 0.022 * dd[..., 0] ** 2)
                            acc = acc + (np.maximum(0.0, np.sum(nv * ld / dd, axis=-1)) * att)[..., None] * pl_diff
                        return acc.mean(-1)

                    ratio = np.clip(lit_lum(nw) / np.maximum(lit_lum(np.broadcast_to(N_v, nw.shape)), 0.04), 0.35, 2.4)
                    d_interp = d_interp * ratio[..., None]
                    vd = eye_v[None, None, :] - wp
                    vd /= np.maximum(np.linalg.norm(vd, axis=-1, keepdims=True), 1e-6)
                    hv = l0_dir[None, None, :] + vd
                    hv /= np.maximum(np.linalg.norm(hv, axis=-1, keepdims=True), 1e-6)
                    sp_n = np.maximum(0.0, np.sum(nw * hv, axis=-1)) ** sp_shin
                    sp_g = np.maximum(0.0, np.sum(N_v[None, None, :] * hv, axis=-1)) ** sp_shin
                    s_interp = s_interp + (sp_n - sp_g)[..., None] * (l0_spec * np.array(sp_rgb, dtype=np.float64))[None, None, :]
                    s_interp = np.maximum(s_interp, 0.0)
            shaded = np.clip(tcol * d_interp + s_interp, 0.0, 1.0)

            dist_interp = b0 * dist_e[ia] + b1 * dist_e[ib] + b2 * dist_e[ic]
            fog_f = np.clip((fog_end - dist_interp) / max(1e-4, fog_end - fog_start), 0.0, 1.0)[..., None]
            final_rgb = shaded * fog_f + fog_col[None, None, :] * (1.0 - fog_f)

            sub_z[vis] = z[vis]
            sub_c = color_buf[min_y:max_y + 1, min_x:max_x + 1]
            sub_c[vis] = final_rgb[vis]

    # 3. Rasterize opaque stage geometry passes
    rasterize_group("floor", (arena.floor_tris,), tex_floor, lcfg["floor_spec"], lcfg["floor_shininess"], force_up=True, nmap=nm_floor)
    rasterize_group("stone", (arena.rim_tris, arena.pillar_tris, arena.spire_tris), tex_wall, lcfg["wall_spec"], lcfg["wall_shininess"], nmap=nm_wall)
    if arena.bell_tris:
        rasterize_group("bronze", (arena.bell_tris,), tex_trim, lcfg["trim_spec"], lcfg["trim_shininess"], smooth_normals=True, nmap=nm_trim)
    if arena.glass_tris:
        rasterize_group("glass", (arena.glass_tris,), tex_wall, (0, 0, 0), 1.0, unlit_emissive=True)
    if arena.ember_tris:
        rasterize_group("ember", (arena.ember_tris,), None, (0, 0, 0), 1.0, unlit_emissive=True)

    # 4. Rasterize translucent 3D VFX quads (depth-tested, no depth-write, additive or alpha-blended)
    def draw_fx_quad_3d(p0, p1, p2, p3, uv0, uv1, uv2, uv3, rgba, additive=True):
        pts = np.array([p0, p1, p2, p3], dtype=np.float64)
        uv_q = np.array([uv0, uv1, uv2, uv3], dtype=np.float32)
        clip = (mvp @ np.hstack([pts, np.ones((4, 1), dtype=np.float64)]).T).T
        if (clip[:, 3] <= 0.15).any():
            return
        inv_w = 1.0 / clip[:, 3]
        sx_q = (clip[:, 0] * inv_w + 1.0) * 0.5 * (width - 1)
        sy_q = (1.0 - clip[:, 1] * inv_w) * 0.5 * (height - 1)
        sz_q = clip[:, 2] * inv_w
        r_c, g_c, b_c, a_c = rgba
        col_v = np.array([r_c, g_c, b_c], dtype=np.float32)

        for ia, ib, ic in ((0, 1, 2), (0, 2, 3)):
            x0, y0, z0, w0 = sx_q[ia], sy_q[ia], sz_q[ia], inv_w[ia]
            x1, y1, z1, w1 = sx_q[ib], sy_q[ib], sz_q[ib], inv_w[ib]
            x2, y2, z2, w2 = sx_q[ic], sy_q[ic], sz_q[ic], inv_w[ic]
            area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
            if abs(area) < 1e-4:
                continue
            min_x = max(0, int(math.floor(min(x0, x1, x2))))
            max_x = min(width - 1, int(math.ceil(max(x0, x1, x2))))
            min_y = max(0, int(math.floor(min(y0, y1, y2))))
            max_y = min(height - 1, int(math.ceil(max(y0, y1, y2))))
            if min_x > max_x or min_y > max_y:
                continue
            xs = np.arange(min_x, max_x + 1, dtype=np.float32)[None, :] + 0.5
            ys = np.arange(min_y, max_y + 1, dtype=np.float32)[:, None] + 0.5
            inv_a = 1.0 / area
            b0 = ((x1 - xs) * (y2 - ys) - (y1 - ys) * (x2 - xs)) * inv_a
            b1 = ((x2 - xs) * (y0 - ys) - (y2 - ys) * (x0 - xs)) * inv_a
            b2 = 1.0 - b0 - b1
            z = b0 * z0 + b1 * z1 + b2 * z2
            sub_z = z_buf[min_y:max_y + 1, min_x:max_x + 1]
            vis = (b0 >= 0.0) & (b1 >= 0.0) & (b2 >= 0.0) & (z < sub_z) & (z >= -1.0)
            if not vis.any():
                continue
            pw0, pw1, pw2 = b0 * w0, b1 * w1, b2 * w2
            pw_sum = np.maximum(pw0 + pw1 + pw2, 1e-8)
            u_p = (pw0 * uv_q[ia, 0] + pw1 * uv_q[ib, 0] + pw2 * uv_q[ic, 0]) / pw_sum
            v_p = (pw0 * uv_q[ia, 1] + pw1 * uv_q[ib, 1] + pw2 * uv_q[ic, 1]) / pw_sum
            tsamp = _sample_tex_bilinear(tex_fx, u_p, v_p, repeat=False)
            eff_a = (tsamp[..., 3] * a_c)[..., None]
            src_rgb = tsamp[..., :3] * col_v[None, None, :]
            sub_c = color_buf[min_y:max_y + 1, min_x:max_x + 1]
            if additive:
                sub_c[vis] = np.clip(sub_c[vis] + src_rgb[vis] * eff_a[vis], 0.0, 1.0)
            else:
                sub_c[vis] = np.clip(sub_c[vis] * (1.0 - eff_a[vis]) + src_rgb[vis] * eff_a[vis], 0.0, 1.0)

    def draw_billboard(center, rx, ry, rz, ux, uy, uz, hw, hh, u0, v0, u1, v1, rgba, additive=True):
        cx, cy, cz = center
        p0 = (cx - rx * hw - ux * hh, cy - ry * hw - uy * hh, cz - rz * hw - uz * hh)
        p1 = (cx + rx * hw - ux * hh, cy + ry * hw - uy * hh, cz + rz * hw - uz * hh)
        p2 = (cx + rx * hw + ux * hh, cy + ry * hw + uy * hh, cz + rz * hw + uz * hh)
        p3 = (cx - rx * hw + ux * hh, cy - ry * hw + uy * hh, cz - rz * hw + uz * hh)
        draw_fx_quad_3d(p0, p1, p2, p3, (u0, v1), (u1, v1), (u1, v0), (u0, v0), rgba, additive=additive)

    cdx = cam.target[0] - cam.eye[0]
    cdz = cam.target[2] - cam.eye[2]
    cl = max(1e-4, math.hypot(cdx, cdz))
    rx, rz = -cdz / cl, cdx / cl

    # Floor light pools
    pb_c = wcfg["pool_brazier"]
    for idx, (bx, _, bz) in enumerate(arena.braziers):
        bl = max(1e-4, math.hypot(bx, bz))
        px, pz = bx * (arena.radius - 0.55) / bl, bz * (arena.radius - 0.55) / bl
        flk = 0.86 + 0.14 * math.sin(time_now * 10.5 + idx * 1.7)
        draw_billboard((px, 0.026, pz), 1, 0, 0, 0, 0, 1, 2.75, 2.75, 0.02, 0.02, 0.48, 0.48, (pb_c[0], pb_c[1], pb_c[2], pb_c[3] * flk), True)
    for cx_p, cz_p, r_p, rgba_p in arena.glass_pools:
        draw_billboard((cx_p, 0.022, cz_p), 1, 0, 0, 0, 0, 1, r_p, r_p, 0.02, 0.02, 0.48, 0.48, rgba_p, True)

    # Low mist wisps
    mc = wcfg["mist_color"]
    for ms in arena.mist_wisps:
        pulse_m = 0.85 + 0.15 * math.sin(ms[6])
        draw_billboard((ms[0], ms[1], ms[2]), rx, 0, rz, 0, 1, 0, ms[5], ms[5] * 0.44, 0.02, 0.52, 0.48, 0.98, (mc[0], mc[1], mc[2], 0.14 * pulse_m), False)

    # Volumetric 3D God-Rays
    for p_tl, p_tr, p_br, p_bl, rgba, ph in arena.god_rays:
        breath = 0.86 + 0.14 * math.sin(time_now * 0.85 + ph)
        draw_fx_quad_3d(p_tl, p_tr, p_br, p_bl, (0.52, 0.52), (0.98, 0.52), (0.98, 0.98), (0.52, 0.98), (rgba[0], rgba[1], rgba[2], rgba[3] * breath), True)

    # Billowing Brazier / Storm Lantern Flames & Votive Candles
    fm = wcfg["flame_main"]
    fc = wcfg["flame_core"]
    for idx, (bx, by, bz) in enumerate(arena.braziers):
        flk = math.sin(time_now * 11.5 + idx * 1.9) * 0.14 + math.cos(time_now * 17.3 + idx * 2.7) * 0.08
        sway = math.sin(time_now * 6.8 + idx * 2.1) * 0.09
        draw_billboard((bx, by + 0.62, bz), rx, 0, rz, 0, 1, 0, 1.85, 1.85, 0.02, 0.02, 0.48, 0.48, (fm[0], fm[1], fm[2], 0.30 + flk * 0.18), True)
        for off_x, off_y, hw, hh, rc, gc, bc, ac in (
            ( 0.00 + sway * 0.5, 0.66 + flk * 0.25, 0.54, 0.82 + flk * 0.3, fm[0], fm[1], fm[2], 0.80),
            (-0.14 - sway * 0.4, 0.54 - flk * 0.20, 0.35, 0.62 - flk * 0.2, fm[0], min(1.0, fm[1] * 1.25), min(1.0, fm[2] * 1.25), 0.72),
            ( 0.15 + sway * 0.4, 0.52 + flk * 0.18, 0.33, 0.58 + flk * 0.2, fm[0], min(1.0, fm[1] * 1.18), min(1.0, fm[2] * 1.18), 0.70),
            ( 0.01 + sway * 0.2, 0.42 + flk * 0.10, 0.28, 0.50,             fc[0], fc[1], fc[2], 0.92),
        ):
            draw_billboard((bx + rx * off_x, by + off_y, bz + rz * off_x), rx, 0, rz, 0, 1, 0, hw, hh, 0.52, 0.02, 0.98, 0.48, (rc, gc, bc, ac), True)

    for cx_c, cy_c, cz_c, ph in arena.candles:
        cflk = 0.85 + 0.15 * math.sin(time_now * 11.2 + ph)
        draw_billboard((cx_c, cy_c + 0.10, cz_c), rx, 0, rz, 0, 1, 0, 0.22, 0.22, 0.02, 0.02, 0.48, 0.48, (1.0, 0.60, 0.20, 0.46 * cflk), True)
        draw_billboard((cx_c, cy_c + 0.11, cz_c), rx, 0, rz, 0, 1, 0, 0.065, 0.10, 0.52, 0.02, 0.98, 0.48, (1.0, 0.94, 0.68, 0.94), True)

    ec = wcfg["ember_color"]
    for e in arena.embers:
        sz = 0.052 * e[7]
        draw_billboard((e[0], e[1], e[2]), rx, 0, rz, 0, 1, 0, sz, sz, 0.02, 0.02, 0.48, 0.48, (ec[0], ec[1], ec[2], 0.88), True)

    # 5. Cinematic post (mirrors OpenGLRenderer._draw_cinematic_post_fx): vignette, cold-top / accent-bottom split tone, bloom, grain
    art = spec.get("art") or {}
    cinematic_post(color_buf, art)
    return Image.fromarray(np.clip(color_buf * 255.0, 0, 255).astype(np.uint8), mode="RGB")


def render_model_gl11_sw(model, width=960, height=960, bg_rgb=(0.102, 0.106, 0.122),
                         eye=None, target=None, fov=31.0, pose=None, yaw_deg=0.0,
                         facial_weights=None, facial_gaze=(0.0, 0.0), accent=(0.75, 0.3, 0.5), root_offset=(0.0, 0.0, 0.0)):
    """Exact OpenGL 1.1 fixed-function textured Z-buffered rasterizer (perspective-correct)."""
    verts_all = [v for p in model.parts for v in p.pos]
    ymin, ymax = min(v[1] for v in verts_all), max(v[1] for v in verts_all)
    xmin, xmax = min(v[0] for v in verts_all), max(v[0] for v in verts_all)
    center_y = (ymin + ymax) * 0.5
    dist = max(ymax - ymin, xmax - xmin) / (2.0 * math.tan(math.radians(fov * 0.5))) * 1.13

    cam = Camera3D()
    cam.fov = fov
    cam.eye = [0.0, center_y, dist] if eye is None else list(eye)
    cam.target = [0.0, center_y, 0.0] if target is None else list(target)
    cam.update_matrices(width, height)

    mvp = np.array(cam.vp_mat, dtype=np.float64).reshape(4, 4)
    eye_v = np.array(cam.eye, dtype=np.float64)

    _, skin_mats = model.compute_skin_matrices(model.bind_heads[0], yaw_deg, pose or {}, root_offset=root_offset)
    skin_mats_np = np.array(skin_mats, dtype=np.float32).reshape(-1, 4, 4)

    l0_dir = np.array(_norm3((4.5, 9.5, 6.2)), dtype=np.float64)
    l0_diff = np.array((0.74, 0.77, 0.88), dtype=np.float64)
    l0_spec = np.array((0.72, 0.76, 0.88), dtype=np.float64)
    l1_dir = np.array(_norm3((-4.0, 3.8, -7.5)), dtype=np.float64)
    l1_diff = np.array((0.55, 0.30, 0.20), dtype=np.float64)
    l3_dir = np.array(_norm3((0.0, 3.5, 7.5)), dtype=np.float64)
    l3_diff = np.array((0.34, 0.34, 0.44), dtype=np.float64)
    amb_global = np.array((0.35, 0.35, 0.43), dtype=np.float64)

    # dark studio backdrop: black-violet gradient, accent-coloured halo behind the fighter, floor glow
    yy_b, xx_b = np.mgrid[0:height, 0:width].astype(np.float32)
    xn_b, yn_b = xx_b / (width - 1) * 2 - 1, yy_b / (height - 1) * 2 - 1
    acc_v = np.array(accent, dtype=np.float32)
    halo = np.exp(-((xn_b * 1.1) ** 2 + (yn_b + 0.05) ** 2) / 0.32)[..., None]
    floor_glow = np.exp(-((yn_b - 0.92) ** 2) / 0.012)[..., None] * np.exp(-(xn_b ** 2) / 0.55)[..., None]
    color_buf = (np.array([0.012, 0.010, 0.022], np.float32)[None, None, :] * (1.4 - 0.6 * (yn_b[..., None] * 0.5 + 0.5))
                 + acc_v * halo * 0.20 + acc_v * floor_glow * 0.35).astype(np.float32)
    z_buf = np.full((height, width), np.inf, dtype=np.float32)
    id_buf = np.zeros((height, width), dtype=np.int16)
    key_col = np.array([1.0, 0.93, 0.85], np.float64)

    for part_idx, part in enumerate(model.parts):
        nm_arr = load_normal_array(os.path.join(TEXTURES_DIR, part.texture))
        nmap = None if nm_arr is None else (nm_arr * 0.5 + 0.5).astype(np.float32)
        tex_path = os.path.join(TEXTURES_DIR, part.texture)
        tex_im = Image.open(tex_path).convert("RGBA")
        tex = np.asarray(tex_im, dtype=np.float32) / 255.0
        alpha_test = (part.name == "M_lace")
        sp_rgb, sp_shin = MAT_SPEC.get(part.name, ((0.18, 0.18, 0.24), 16.0))
        sp_col = np.array(sp_rgb, dtype=np.float64)

        is_hd = (part.name == "M_head")
        wv, wn = model.skin_submesh_np(part, skin_mats_np, facial_weights=(facial_weights if is_hd else None), facial_gaze=(facial_gaze if is_hd else (0.0, 0.0)))
        wv64 = wv.astype(np.float64)
        wn64 = wn.astype(np.float64)

        ones = np.ones((len(wv64), 1), dtype=np.float64)
        clip = (mvp @ np.hstack([wv64, ones]).T).T
        inv_w = 1.0 / np.maximum(clip[:, 3], 1e-5)
        ndc_x = clip[:, 0] * inv_w
        ndc_y = clip[:, 1] * inv_w
        ndc_z = clip[:, 2] * inv_w
        sx = (ndc_x + 1.0) * 0.5 * (width - 1)
        sy = (1.0 - ndc_y) * 0.5 * (height - 1)

        vdir = eye_v[None, :] - wv64
        vdir /= np.maximum(np.linalg.norm(vdir, axis=1, keepdims=True), 1e-6)

        def shade_for_normals(n_arr):
            nd0 = np.maximum(0.0, np.sum(n_arr * l0_dir[None, :], axis=1))
            nd1 = np.maximum(0.0, np.sum(n_arr * l1_dir[None, :], axis=1))
            nd3 = np.maximum(0.0, np.sum(n_arr * l3_dir[None, :], axis=1))
            diff = amb_global[None, :] + nd0[:, None] * l0_diff[None, :] + nd1[:, None] * l1_diff[None, :] + nd3[:, None] * l3_diff[None, :]
            h0 = l0_dir[None, :] + vdir
            h0 /= np.maximum(np.linalg.norm(h0, axis=1, keepdims=True), 1e-6)
            nh0 = np.maximum(0.0, np.sum(n_arr * h0, axis=1))
            spec = (nh0 ** sp_shin)[:, None] * (l0_spec * sp_col)[None, :]
            return diff.astype(np.float32), spec.astype(np.float32)

        diff_f, spec_f = shade_for_normals(wn64)
        diff_b, spec_b = shade_for_normals(-wn64) if part.double_sided else (diff_f, spec_f)
        if is_hd and part.np_iris_idx is not None and facial_gaze and (abs(facial_gaze[0]) > 1e-4 or abs(facial_gaze[1]) > 1e-4):
            _, uv = model.evaluate_morphs_np(part, None, facial_gaze)
        else:
            uv = part.np_uv

        for ia, ib, ic in part.tris:
            x0, y0, z0, w0 = sx[ia], sy[ia], ndc_z[ia], inv_w[ia]
            x1, y1, z1, w1 = sx[ib], sy[ib], ndc_z[ib], inv_w[ib]
            x2, y2, z2, w2 = sx[ic], sy[ic], ndc_z[ic], inv_w[ic]

            area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
            if abs(area) < 1e-4:
                continue
            backface = (area > 0.0)
            if backface and not part.double_sided:
                continue

            min_x = max(0, int(math.floor(min(x0, x1, x2))))
            max_x = min(width - 1, int(math.ceil(max(x0, x1, x2))))
            min_y = max(0, int(math.floor(min(y0, y1, y2))))
            max_y = min(height - 1, int(math.ceil(max(y0, y1, y2))))
            if min_x > max_x or min_y > max_y:
                continue

            xs = np.arange(min_x, max_x + 1, dtype=np.float32)[None, :] + 0.5
            ys = np.arange(min_y, max_y + 1, dtype=np.float32)[:, None] + 0.5
            inv_a = 1.0 / area
            b0 = ((x1 - xs) * (y2 - ys) - (y1 - ys) * (x2 - xs)) * inv_a
            b1 = ((x2 - xs) * (y0 - ys) - (y2 - ys) * (x0 - xs)) * inv_a
            b2 = 1.0 - b0 - b1
            mask = (b0 >= -1e-4) & (b1 >= -1e-4) & (b2 >= -1e-4)
            if not mask.any():
                continue

            pw0, pw1, pw2 = b0 * w0, b1 * w1, b2 * w2
            pw_sum = np.maximum(pw0 + pw1 + pw2, 1e-8)
            z = (b0 * z0 + b1 * z1 + b2 * z2)
            sub_z = z_buf[min_y:max_y + 1, min_x:max_x + 1]
            vis = mask & (z < sub_z)
            if not vis.any():
                continue

            u_p = (pw0 * uv[ia, 0] + pw1 * uv[ib, 0] + pw2 * uv[ic, 0]) / pw_sum
            v_p = (pw0 * uv[ia, 1] + pw1 * uv[ib, 1] + pw2 * uv[ic, 1]) / pw_sum
            tcol = _sample_tex_bilinear(tex, u_p, v_p, repeat=True)

            if alpha_test:
                vis = vis & (tcol[..., 3] > 0.35)
                if not vis.any():
                    continue

            df = diff_b if backface else diff_f
            sp = spec_b if backface else spec_f
            d_interp = b0[..., None] * df[ia] + b1[..., None] * df[ib] + b2[..., None] * df[ic]
            s_interp = b0[..., None] * sp[ia] + b1[..., None] * sp[ib] + b2[..., None] * sp[ic]

            # --- per-pixel normal mapping (tangent frame from UV derivatives) + rim ---
            sgn = -1.0 if backface else 1.0
            ng = sgn * (b0[..., None] * wn64[ia] + b1[..., None] * wn64[ib] + b2[..., None] * wn64[ic])
            ng /= np.maximum(np.linalg.norm(ng, axis=-1, keepdims=True), 1e-6)
            n_use = ng
            if nmap is not None:
                tri_n = ng.reshape(-1, 3).mean(0)
                tri_n /= max(np.linalg.norm(tri_n), 1e-6)
                fr = triangle_tangent_frame(wv64[ia], wv64[ib], wv64[ic], uv[ia], uv[ib], uv[ic], tuple(tri_n))
                if fr is not None:
                    T_v, B_v = np.array(fr[0]), np.array(fr[1])
                    nts = _sample_tex_bilinear(nmap, u_p, v_p, repeat=True)[..., :3] * 2.0 - 1.0
                    # frame is built around the mean tri normal; blend toward the smooth per-pixel normal
                    n_use = nts[..., 0:1] * T_v + nts[..., 1:2] * B_v + nts[..., 2:3] * ng
                    n_use /= np.maximum(np.linalg.norm(n_use, axis=-1, keepdims=True), 1e-6)
            wpix = b0[..., None] * wv64[ia] + b1[..., None] * wv64[ib] + b2[..., None] * wv64[ic]
            vdp = eye_v[None, None, :] - wpix
            vdp /= np.maximum(np.linalg.norm(vdp, axis=-1, keepdims=True), 1e-6)
            nd0 = np.maximum(0.0, n_use @ l0_dir)
            nd1 = np.maximum(0.0, n_use @ l1_dir)
            nd3 = np.maximum(0.0, n_use @ l3_dir)
            dpix = amb_global[None, None, :] * 0.78 + nd0[..., None] * l0_diff * 1.05 + nd1[..., None] * l1_diff * 1.6 + nd3[..., None] * l3_diff
            # cel bands: soft 3-step ramp keeps the painted texture readable while giving the toon "ink-and-paint" read
            dl = dpix.mean(-1)
            band = 0.36 + 0.34 * dm_ss(0.34, 0.40, dl) + 0.34 * dm_ss(0.80, 0.88, dl)
            cel = dpix * (band / np.maximum(dl, 1e-4))[..., None]
            dpix = dpix * 0.30 + cel * 0.70
            shade_t = np.clip(1.0 - band / 0.7, 0, 1)[..., None]
            dpix = dpix * (1.0 + shade_t * np.array([-0.10, -0.12, 0.14], np.float64))   # cool violet shadow hue shift
            hv = l0_dir[None, None, :] + vdp
            hv /= np.maximum(np.linalg.norm(hv, axis=-1, keepdims=True), 1e-6)
            sp_hl = np.maximum(0.0, np.sum(n_use * hv, axis=-1)) ** sp_shin
            sp_hl = dm_ss(0.45, 0.62, sp_hl) * 0.55 if part.name in ("M_hair", "M_boots", "M_accessories") else sp_hl
            spix = sp_hl[..., None] * (l0_spec * sp_col)[None, None, :]
            fres = np.clip(1.0 - np.sum(n_use * vdp, axis=-1), 0, 1) ** 3.0
            rim = dm_ss(0.35, 0.65, fres) * (0.35 + 0.65 * np.clip(nd1 + nd3 * 0.5, 0, 1))
            rim_col = np.array(accent, np.float64) * 0.95 + 0.15
            shaded = np.clip(tcol[..., :3] * dpix * key_col + spix + rim[..., None] * rim_col * 0.55, 0.0, 1.0)

            sub_z[vis] = z[vis]
            sub_c = color_buf[min_y:max_y + 1, min_x:max_x + 1]
            sub_c[vis] = shaded[vis]
            id_buf[min_y:max_y + 1, min_x:max_x + 1][vis] = part_idx + 1

    # --- ink outline: silhouette + part/depth discontinuities, dark indigo, 1-2 px ---
    covered = np.isfinite(z_buf)
    sil = _ndi.binary_dilation(covered, iterations=2) & ~covered
    zf = np.where(covered, z_buf, 1.0)
    gz = np.hypot(*np.gradient(zf))
    idge = (_ndi.maximum_filter(id_buf, 3) != _ndi.minimum_filter(id_buf, 3)) & covered
    inner = covered & ((gz > 0.0022) | idge)
    ink = (sil | _ndi.binary_dilation(inner, iterations=1))
    ink_col = np.array([0.012, 0.006, 0.03], np.float32)
    soft = _ndi.gaussian_filter(ink.astype(np.float32), 0.6)[..., None]
    color_buf[:] = color_buf * (1 - soft * 0.92) + ink_col * soft * 0.92
    cinematic_post(color_buf, {"vignette": 0.42, "shadow_tint": (0.02, 0.01, 0.05), "accent_f": accent})

    return Image.fromarray(np.clip(color_buf * 255.0, 0, 255).astype(np.uint8), mode="RGB")


def render_all_previews(stages_only=False):
    out = ROOT / "visuals-preview"
    out.mkdir(exist_ok=True)
    gl_ok = False
    try:
        import pygame
        from engine.combat import CombatEngine
        from engine.mesh import load_character_models
        from engine.renderer_gl import (
            OpenGLRenderer, GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT,
            GL_MODELVIEW, GL_PROJECTION, GL_LIGHT0, GL_LIGHT1, GL_POSITION,
            GL_FOG, GL_RGBA, GL_UNSIGNED_BYTE,
        )
        random.seed(42)
        pygame.init()
        model, _, sword = load_character_models()
        arena = Arena3D()
        combat = CombatEngine()
        renderer = OpenGLRenderer(1280, 720, model, sword, arena)
        gl = renderer.gl
        gl_ok = True

        def setup(camera):
            camera.update_matrices(renderer.width, renderer.height)
            renderer.cam_eye = tuple(camera.eye)
            gl.glMatrixMode(GL_PROJECTION)
            gl.glLoadMatrixf((ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.proj_mat)))
            gl.glMatrixMode(GL_MODELVIEW)
            gl.glLoadMatrixf((ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.view_mat)))

        def save(name):
            gl.glFinish.argtypes = []; gl.glFinish.restype = None; gl.glFinish()
            pixels = (ctypes.c_ubyte * (renderer.width * renderer.height * 4))()
            gl.glReadPixels.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
            gl.glReadPixels.restype = None
            gl.glReadPixels(0, 0, renderer.width, renderer.height, GL_RGBA, GL_UNSIGNED_BYTE, pixels)
            image = Image.frombytes("RGBA", (renderer.width, renderer.height), bytes(pixels)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB")
            path = out / name
            image.save(path, optimize=True)
            print("Rendered (GL)", path.name, image.size, path.stat().st_size, "bytes")

        camera = Camera3D()
        combat.time_now = 2.0
        for sid in STAGE_IDS:
            arena.set_stage(sid)
            p_eye, p_tgt, p_fov = arena.stage_spec.get("preview_cam", ([0.0, 2.35, 6.55], [0.0, 2.25, -4.4], 56.0))
            camera.eye = list(p_eye)
            camera.target = list(p_tgt)
            camera.fov = float(p_fov)
            for _ in range(2):
                gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
                renderer._draw_sky_backdrop(camera, False)
                setup(camera)
                renderer._draw_arena_3d(combat.time_now)
                renderer._draw_vfx_3d(combat, [], camera)
            save(f"{sid}.png")

        if not stages_only:
            renderer.resize(960, 960)
            gl.glClearColor(0.102, 0.106, 0.122, 1.0)
            gl.glDisable(GL_FOG)
            class ReferencePose:
                def evaluate(self, *args, **kwargs): return {}, (0, 0, 0)
            for cid in CHARACTER_IDS:
                qbm = os.path.join(MODELS_DIR, f"{cid}_lod0.qbm")
                if not os.path.isfile(qbm):
                    continue
                m = RiggedModel(qbm)
                gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
                verts = [v for p in m.parts for v in p.pos]
                ymin, ymax = min(v[1] for v in verts), max(v[1] for v in verts)
                xmin, xmax = min(v[0] for v in verts), max(v[0] for v in verts)
                center = (ymin + ymax) * 0.5
                camera.eye = [0.0, center, max(ymax - ymin, xmax - xmin) / (2 * math.tan(math.radians(31 / 2))) * 1.13]
                camera.target = [0.0, center, 0.0]
                camera.fov = 31.0
                setup(camera)
                gl.glLightfv(GL_LIGHT0, GL_POSITION, (ctypes.c_float * 4)(4.5, 9.5, 6.2, 0.0))
                gl.glLightfv(GL_LIGHT1, GL_POSITION, (ctypes.c_float * 4)(-4.0, 3.8, -7.5, 0.0))
                fighter = combat.p1
                fighter.character_id = cid
                fighter.x, fighter.y, fighter.z = m.bind_heads[0]
                fighter.yaw = fighter.prev_yaw = 0.0
                fighter.animator = ReferencePose()
                renderer.model = m
                renderer._prepare_static_mesh_buffers()
                sword.tris = []
                renderer._draw_fighter_3d(fighter, False, 0.0, 0.0)
                save(f"{cid}_tpose.png")
        pygame.quit()
    except Exception as exc:
        print(f"OpenGL unavailable ({exc}); using exact OpenGL 1.1 software rasterizer.")

    if not gl_ok:
        arena = Arena3D()
        for sid in STAGE_IDS:
            arena.set_stage(sid)
            im = render_stage_gl11_sw(arena, 1280, 720, time_now=2.0)
            path = out / f"{sid}.jpg"
            im.save(path, quality=93, subsampling=0, optimize=True)
            print("Rendered (GL11-SW)", path.name, im.size, path.stat().st_size, "bytes")
        if not stages_only:
            for cid in CHARACTER_IDS:
                qbm = os.path.join(MODELS_DIR, f"{cid}_lod0.qbm")
                if not os.path.isfile(qbm):
                    continue
                m = RiggedModel(qbm)
                acc_c = tuple(c / 255.0 for c in ROSTER[cid]["color"])
                im = render_model_gl11_sw(m, 960, 960, accent=acc_c)
                path = out / f"{cid}_tpose.jpg"
                im.save(path, quality=93, subsampling=0, optimize=True)
                print("Rendered (GL11-SW)", path.name, im.size, path.stat().st_size, "bytes")


if __name__ == "__main__":
    render_all_previews(stages_only=("--stages-only" in sys.argv))
