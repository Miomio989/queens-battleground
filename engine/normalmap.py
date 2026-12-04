"""Normal-map support for the fixed-function renderers.

Normal maps live next to their albedo as ``<name>_n.png`` (tangent space, OpenGL convention:
+X right, +Y up the image, +Z out of the surface; RGB = (n * 0.5 + 0.5) * 255).

Two consumers:

* OpenGL 1.1 path (works on 2010-era hardware, no shaders/extensions): ``bake_relief`` folds the
  normal map into the albedo at load time using a fixed tangent-space key light ("baked relief
  lighting").  The runtime cost is zero; the hardware lights then act on a texture that already
  carries mortar grooves, chipped edges, fabric weave and engraved trim.
* Software rasteriser / preview renderer: ``load_normal_array`` + ``world_normals`` give true
  per-pixel normal-mapped lighting using per-triangle tangent frames.
"""
import os

try:
    import numpy as np
except ImportError:  # pragma: no cover - numpy is a hard requirement of the renderers anyway
    np = None

# tangent-space key light for relief baking (from upper-left, mostly facing the viewer)
_KEY = (-0.42, 0.52, 0.74)


def normal_path_for(albedo_path):
    base, _ = os.path.splitext(albedo_path)
    return base + "_n.png"


def load_normal_array(albedo_path):
    """Return float32 HxWx3 tangent-space normals in -1..1 (row 0 = top of the image) or None."""
    p = normal_path_for(albedo_path)
    if np is None or not os.path.isfile(p):
        return None
    from PIL import Image  # build/preview-time only; the in-game path uses bake_relief (pygame only)
    arr = np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) / 127.5 - 1.0
    ln = np.maximum(np.sqrt((arr * arr).sum(-1, keepdims=True)), 1e-6)
    return arr / ln


def relief_factor(n_xyz, strength=1.0, key=_KEY, amb=0.46, dif=0.72):
    """Brightness multiplier (1.0 on flat surface) for tangent-space normals ``n_xyz`` (...,3)."""
    kx, ky, kz = key
    kl = (kx * kx + ky * ky + kz * kz) ** 0.5
    kx, ky, kz = kx / kl, ky / kl, kz / kl
    ndl = n_xyz[..., 0] * kx + n_xyz[..., 1] * ky + n_xyz[..., 2] * kz
    f = (amb + dif * np.clip(ndl, 0.0, 1.0)) / (amb + dif * kz)
    return 1.0 + strength * (f - 1.0)


def bake_relief(surf, albedo_path, strength=1.0):
    """pygame Surface -> new Surface with the normal map baked in as relief lighting.

    Returns ``surf`` unchanged when no normal map exists.  Alpha is preserved.
    """
    import pygame
    p = normal_path_for(albedo_path)
    if np is None or not os.path.isfile(p):
        return surf
    nsurf = pygame.image.load(p)
    if nsurf.get_size() != surf.get_size():
        nsurf = pygame.transform.smoothscale(nsurf, surf.get_size())
    rgb = pygame.surfarray.array3d(surf).astype(np.float32)           # (w, h, 3)
    n = pygame.surfarray.array3d(nsurf).astype(np.float32) / 127.5 - 1.0
    n /= np.maximum(np.sqrt((n * n).sum(-1, keepdims=True)), 1e-6)
    f = relief_factor(n, strength)[..., None]
    out = np.clip(rgb * f, 0, 255).astype(np.uint8)
    res = pygame.Surface(surf.get_size(), pygame.SRCALPHA, 32)
    pygame.surfarray.blit_array(res, out)
    try:
        alpha = pygame.surfarray.array_alpha(surf)
        pygame.surfarray.pixels_alpha(res)[:] = alpha
    except Exception:
        pass
    return res


def triangle_tangent_frame(p0, p1, p2, uv0, uv1, uv2, normal):
    """Per-triangle tangent/bitangent (world space) from UV derivatives, orthogonalised to ``normal``."""
    e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
    du1, dv1 = uv1[0] - uv0[0], uv1[1] - uv0[1]
    du2, dv2 = uv2[0] - uv0[0], uv2[1] - uv0[1]
    det = du1 * dv2 - du2 * dv1
    if abs(det) < 1e-12:
        return None
    r = 1.0 / det
    t = [(e1[i] * dv2 - e2[i] * dv1) * r for i in range(3)]
    # image v grows downward, normal-map +Y points up the image -> bitangent = -dP/dv
    b = [-(e2[i] * du1 - e1[i] * du2) * r for i in range(3)]
    nx, ny, nz = normal
    d = t[0] * nx + t[1] * ny + t[2] * nz
    t = [t[0] - nx * d, t[1] - ny * d, t[2] - nz * d]
    lt = (t[0] ** 2 + t[1] ** 2 + t[2] ** 2) ** 0.5
    if lt < 1e-9:
        return None
    t = [c / lt for c in t]
    # re-derive bitangent so frame is orthonormal, keep sign from UV handedness
    bx = ny * t[2] - nz * t[1]
    by = nz * t[0] - nx * t[2]
    bz = nx * t[1] - ny * t[0]
    sign = 1.0 if (b[0] * bx + b[1] * by + b[2] * bz) >= 0.0 else -1.0
    return tuple(t), (bx * sign, by * sign, bz * sign)
