# Cinematic visual refinement — 0.00.0.5

This pass is incremental: it keeps the existing Korean/Japanese-inspired gothic art direction and the OpenGL 1.1 / low-end PC baseline. It does not claim to reproduce the asset fidelity of a modern AAA game.

## Rendering

- Static floor, masonry and spire triangles are compiled into two OpenGL 1.1 display lists. Warm local brazier bounce, cool directional moonlight and a restrained height-based ambient term are evaluated once, not in every frame's Python loop.
- The existing hand-painted textures and UVs are preserved. Complete power-of-two mip chains use trilinear minification to reduce high-frequency shimmer at distance. Dynamic HUD textures remain non-mipmapped.
- Skin retains a diffuse response. Hair gets a more focused, restrained highlight, while skirt and lace highlights are reduced to distinguish woven materials from metal.
- Ground-contact discs use a continuous alpha falloff, with depth writes disabled only for the shadow pass. This is a low-cost approximation, not a projected dynamic shadow map.
- Linear fog begins earlier and fades to a cooler tone to improve architectural depth. Gameplay silhouettes remain the priority at 480p.
- No shader, framebuffer extension, external texture asset, or new game runtime dependency is required.

## Motion and skinning

- Ponytail springs run in steps no larger than 1/120 second. Elapsed time is capped at 100 ms to avoid an unbounded catch-up loop after a pause. Joint limits also clear velocity at a constraint, preventing stored-energy explosions.
- Each tail segment follows the preceding segment with a delay instead of receiving the same synchronous forcing.
- This pass preserves the concurrently contributed 35-bone QBM LODs and new texture set without rewriting any geometry, UVs, normals or weights. Secondary motion drives the six existing `Skirt_*` joints, `Hair_L/R` and `Ribbon_L/R`, with small pose-aware front/back hem lift. The optional `Skirt_Flow` output also supports older compatible rigs.
- The cloth spring is deliberately restrained. It is **not** a collision-aware cloth solver, and complex poses may still require manual intersection fixes.
- Pose-state crossfades use exponential decay and shortest angular paths. Authored tracks keep their unwrapped rotations, including intentional full turns. Combat hitboxes, frame data, input handling and timings are unchanged.
- The walk phase responds to movement speed and the vertical root oscillation is reduced. Full foot-plant IK and motion capture are outside this pass.

## Verification

From the repository root:

`python -m unittest discover -s tests -v`

The six tests cover shortest-path transitions, preserved authored turns/keyframe endpoints, bounded springs under extreme inputs and stalls, equivalent spring results at 30/60/120 FPS, zero-delta stability, and valid skinning weights/finite vertices on both LODs.

The pass was also captured using Mesa's compatibility-profile OpenGL renderer in a headless Linux display. Both outputs were checked for OpenGL errors. This is a correctness check, **not** a performance benchmark on the target Intel chipset. Actual hardware profiling remains necessary.

## Rebuilding production previews

Install the game's pygame dependency and Pillow, then run:

`python tools/render_previews.py`

For a headless Linux display:

`xvfb-run -a python tools/render_previews.py`

The deterministic script calls the actual in-game renderer and writes exactly:

- `visuals-preview/mireille_tpose.png`: one front T-pose view, textured and lit with the game materials.
- `visuals-preview/saint_veronikas_belfry.png`: one textured stage view with the in-game sky, masonry, fire effects and lighting.

Existing files at these paths are replaced; obsolete duplicates are not retained in `visuals-preview`. There is no AI imagery or post-render color correction in these production captures. Any separate browser material adaptation or concept-direction artwork is not an in-game render.
