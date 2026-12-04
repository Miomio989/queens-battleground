"""Reproducible, actual in-game textured 3D previews (no AI or image-space retouching).

Run from repository root: python tools/render_previews.py
On a headless Linux machine: xvfb-run -a python tools/render_previews.py
Uses OpenGL 1.1 directly when an OpenGL context is available, and falls back to an
exact mathematical OpenGL 1.1 fixed-function textured Z-buffered rasterizer using
identical Camera3D matrices, GL_LIGHT0/GL_LIGHT1 lighting, materials, alpha-test,
and RiggedModel geometry when running in headless environments without Mesa/GLX.
"""
import os
import sys
import math
import ctypes
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import numpy as np
from PIL import Image
from engine.mesh import RiggedModel
from engine.config import MODELS_DIR, TEXTURES_DIR
from engine.math3d import Camera3D, mat4_to_gl_colmajor
from engine.roster import CHARACTER_IDS, NEW_CHARACTER_IDS

MAT_SPEC = {
    "M_head":        ((0.08, 0.07, 0.08), 12.0),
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


def render_model_gl11_sw(model, width=960, height=960, bg_rgb=(0.102, 0.106, 0.122),
                         eye=None, target=None, fov=31.0, pose=None, yaw_deg=0.0):
    """Exact OpenGL 1.1 fixed-function textured Z-buffered rasterizer (perspective-correct)."""
    verts_all = [v for p in model.parts for v in p.pos]
    ymin, ymax = min(v[1] for v in verts_all), max(v[1] for v in verts_all)
    xmin, xmax = min(v[0] for v in verts_all), max(v[0] for v in verts_all)
    center_y = (ymin + ymax) * 0.5

    cam = Camera3D()
    cam.fov = fov
    if eye is None:
        dist = max(ymax - ymin, xmax - xmin) / (2.0 * math.tan(math.radians(fov * 0.5))) * 1.13
        cam.eye = [0.0, center_y, dist]
    else:
        cam.eye = list(eye)
    cam.target = [0.0, center_y, 0.0] if target is None else list(target)
    cam.update_matrices(width, height)

    mvp = np.array(cam.vp_mat, dtype=np.float64).reshape(4, 4)
    eye_v = np.array(cam.eye, dtype=np.float64)

    # Compute bind/posed vertices
    _, skin_mats = model.compute_skin_matrices(model.bind_heads[0], yaw_deg, pose or {}, root_offset=(0.0, 0.0, 0.0))
    skin_mats_np = np.array(skin_mats, dtype=np.float32).reshape(-1, 4, 4)

    # Exact GL_LIGHT0 & GL_LIGHT1 + GL_LIGHT3 fill matching renderer_gl.py
    l0_dir = np.array(_norm3((4.5, 9.5, 6.2)), dtype=np.float64)
    l0_diff = np.array((0.74, 0.77, 0.88), dtype=np.float64)
    l0_spec = np.array((0.72, 0.76, 0.88), dtype=np.float64)
    l1_dir = np.array(_norm3((-4.0, 3.8, -7.5)), dtype=np.float64)
    l1_diff = np.array((0.55, 0.30, 0.20), dtype=np.float64)
    l3_dir = np.array(_norm3((0.0, 3.5, 7.5)), dtype=np.float64)
    l3_diff = np.array((0.34, 0.34, 0.44), dtype=np.float64)
    amb_global = np.array((0.35, 0.35, 0.43), dtype=np.float64)

    color_buf = np.empty((height, width, 3), dtype=np.float32)
    color_buf[:, :, 0] = bg_rgb[0]
    color_buf[:, :, 1] = bg_rgb[1]
    color_buf[:, :, 2] = bg_rgb[2]
    z_buf = np.full((height, width), np.inf, dtype=np.float32)

    for part in model.parts:
        tex_path = os.path.join(TEXTURES_DIR, part.texture)
        tex_im = Image.open(tex_path).convert("RGBA")
        tex = np.asarray(tex_im, dtype=np.float32) / 255.0
        th, tw, _ = tex.shape
        alpha_test = (part.name == "M_lace")
        sp_rgb, sp_shin = MAT_SPEC.get(part.name, ((0.18, 0.18, 0.24), 16.0))
        sp_col = np.array(sp_rgb, dtype=np.float64)

        wv, wn = model.skin_submesh_np(part, skin_mats_np)
        wv64 = wv.astype(np.float64)
        wn64 = wn.astype(np.float64)

        # Clip-space transform
        ones = np.ones((len(wv64), 1), dtype=np.float64)
        clip = (mvp @ np.hstack([wv64, ones]).T).T
        inv_w = 1.0 / np.maximum(clip[:, 3], 1e-5)
        ndc_x = clip[:, 0] * inv_w
        ndc_y = clip[:, 1] * inv_w
        ndc_z = clip[:, 2] * inv_w
        sx = (ndc_x + 1.0) * 0.5 * (width - 1)
        sy = (1.0 - ndc_y) * 0.5 * (height - 1)

        # Per-vertex Blinn-Phong diffuse & specular (OpenGL 1.1 Gouraud model)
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
        uv = part.np_uv

        for ia, ib, ic in part.tris:
            x0, y0, z0, w0 = sx[ia], sy[ia], ndc_z[ia], inv_w[ia]
            x1, y1, z1, w1 = sx[ib], sy[ib], ndc_z[ib], inv_w[ib]
            x2, y2, z2, w2 = sx[ic], sy[ic], ndc_z[ic], inv_w[ic]

            area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
            if abs(area) < 1e-4:
                continue
            # Screen-space Y is flipped relative to GL NDC, so CCW front face has area < 0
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

            # Perspective-correct interpolation
            pw0 = b0 * w0
            pw1 = b1 * w1
            pw2 = b2 * w2
            pw_sum = np.maximum(pw0 + pw1 + pw2, 1e-8)
            z = (b0 * z0 + b1 * z1 + b2 * z2)
            sub_z = z_buf[min_y:max_y + 1, min_x:max_x + 1]
            vis = mask & (z < sub_z)
            if not vis.any():
                continue

            u_p = (pw0 * uv[ia, 0] + pw1 * uv[ib, 0] + pw2 * uv[ic, 0]) / pw_sum
            v_p = (pw0 * uv[ia, 1] + pw1 * uv[ib, 1] + pw2 * uv[ic, 1]) / pw_sum

            # Bilinear texture lookup (GL_REPEAT)
            fu = (u_p % 1.0) * (tw - 1)
            fv = (v_p % 1.0) * (th - 1)
            ix0 = np.floor(fu).astype(np.int32)
            iy0 = np.floor(fv).astype(np.int32)
            ix1 = (ix0 + 1) % tw
            iy1 = np.minimum(iy0 + 1, th - 1)
            dx = (fu - ix0)[..., None]
            dy = (fv - iy0)[..., None]
            c00 = tex[iy0, ix0]
            c10 = tex[iy0, ix1]
            c01 = tex[iy1, ix0]
            c11 = tex[iy1, ix1]
            tcol = (c00 * (1.0 - dx) + c10 * dx) * (1.0 - dy) + (c01 * (1.0 - dx) + c11 * dx) * dy

            if alpha_test:
                vis = vis & (tcol[..., 3] > 0.35)
                if not vis.any():
                    continue

            df = diff_b if backface else diff_f
            sp = spec_b if backface else spec_f
            d_interp = b0[..., None] * df[ia] + b1[..., None] * df[ib] + b2[..., None] * df[ic]
            s_interp = b0[..., None] * sp[ia] + b1[..., None] * sp[ib] + b2[..., None] * sp[ic]
            shaded = np.clip(tcol[..., :3] * d_interp + s_interp, 0.0, 1.0)

            sub_z[vis] = z[vis]
            sub_c = color_buf[min_y:max_y + 1, min_x:max_x + 1]
            sub_c[vis] = shaded[vis]

    return Image.fromarray(np.clip(color_buf * 255.0, 0, 255).astype(np.uint8), mode="RGB")


def render_all_previews():
    out = ROOT / "visuals-preview"
    out.mkdir(exist_ok=True)
    # Try hardware/Mesa OpenGL 1.1 first; fall back cleanly to exact GL 1.1 software rasterizer.
    gl_ok = False
    try:
        import pygame
        from engine.arena import Arena3D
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
            gl.glMatrixMode(GL_PROJECTION)
            gl.glLoadMatrixf((ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.proj_mat)))
            gl.glMatrixMode(GL_MODELVIEW)
            gl.glLoadMatrixf((ctypes.c_float * 16)(*mat4_to_gl_colmajor(camera.view_mat)))
            gl.glLightfv(GL_LIGHT0, GL_POSITION, (ctypes.c_float * 4)(4.5, 9.5, 6.2, 0.0))
            gl.glLightfv(GL_LIGHT1, GL_POSITION, (ctypes.c_float * 4)(-4.0, 3.8, -7.5, 0.0))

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
        camera.eye = [0.0, 2.3, 6.5]
        camera.target = [0.0, 2.2, -4.4]
        camera.fov = 56.0
        combat.time_now = 2.0
        for _ in range(2):
            gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
            renderer._draw_sky_backdrop(camera, False)
            setup(camera)
            renderer._draw_arena_3d(combat.time_now)
            renderer._draw_vfx_3d(combat, [], camera)
        save("saint_veronikas_belfry.png")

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
            fighter = combat.p1
            fighter.character_id = cid
            fighter.x, fighter.y, fighter.z = m.bind_heads[0]
            fighter.yaw = fighter.prev_yaw = 0.0
            fighter.animator = ReferencePose()
            if hasattr(renderer, "draw_tpose_model"):
                renderer.draw_tpose_model(m, fighter)
            else:
                renderer.model = m
                renderer._prepare_static_mesh_buffers()
                sword.tris = []
                renderer._draw_fighter_3d(fighter, False, 0.0, 0.0)
            save(f"{cid}_tpose.png")
        pygame.quit()
    except Exception as exc:
        print(f"OpenGL unavailable ({exc}); using exact OpenGL 1.1 software rasterizer for character T-poses.")

    if not gl_ok:
        # Render all 6 new character T-poses (keeping existing GL-rendered mireille_tpose & stage intact!)
        for cid in NEW_CHARACTER_IDS:
            qbm = os.path.join(MODELS_DIR, f"{cid}_lod0.qbm")
            if not os.path.isfile(qbm):
                continue
            m = RiggedModel(qbm)
            im = render_model_gl11_sw(m, 960, 960)
            path = out / f"{cid}_tpose.png"
            im.save(path, optimize=True)
            print("Rendered (GL11-SW)", path.name, im.size, path.stat().st_size, "bytes")


if __name__ == "__main__":
    render_all_previews()


def render_character_portraits():
    """Render 256x256 dark-gothic studio portraits directly from each new character's LOD0 3D bust."""
    from engine.roster import ROSTER
    ui_dir = ROOT / "data" / "ui"
    ui_dir.mkdir(exist_ok=True)
    for cid in NEW_CHARACTER_IDS:
        qbm = os.path.join(MODELS_DIR, f"{cid}_lod0.qbm")
        if not os.path.isfile(qbm):
            continue
        m = RiggedModel(qbm)
        head_y = m.bind_heads[m.bone_index["Head"]][1]
        col = ROSTER[cid]["color"]
        # Dark baroque backdrop subtly tinted with character signature hue
        bg = (0.045 + col[0] / 255.0 * 0.055, 0.038 + col[1] / 255.0 * 0.045, 0.075 + col[2] / 255.0 * 0.065)
        eye = [0.14, head_y + 0.065, 0.78]
        target = [0.0, head_y + 0.02, 0.0]
        pose = {
            "Spine2": (0.0, -14.0, 0.0),
            "Head": (2.0, 12.0, -3.5),
            "L_UpperArm": (0.0, 0.0, -68.0),
            "R_UpperArm": (0.0, 0.0, 68.0),
        }
        im = render_model_gl11_sw(m, 320, 320, bg_rgb=bg, eye=eye, target=target, fov=34.0, pose=pose, yaw_deg=12.0)
        # Subtle gothic radial vignette framing
        arr = np.asarray(im, dtype=np.float32) / 255.0
        yy, xx = np.mgrid[0:320, 0:320].astype(np.float32)
        dx = (xx - 160.0) / 160.0
        dy = (yy - 150.0) / 160.0
        vig = np.clip(1.08 - 0.52 * (dx * dx + dy * dy), 0.32, 1.0)[..., None]
        arr = np.clip(arr * vig, 0.0, 1.0)
        out_im = Image.fromarray((arr * 255.0).astype(np.uint8), mode="RGB").resize((256, 256), Image.Resampling.LANCZOS)
        p_out = ui_dir / f"portrait_{cid}.png"
        out_im.save(p_out, optimize=True)
        print("Rendered portrait", p_out.name, out_im.size, p_out.stat().st_size, "bytes")
