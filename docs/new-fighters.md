# Six new challengers — character expansion

The original concepts are the six numbered images in `concept/new-chars.zip`.
Names and combat identities below are original to this implementation. These are
playable pre-alpha assets, not the higher-detail concept illustrations.

| Reference | Fighter | Weapon | Combat identity |
|---|---|---|---|
| 1.png | Lisette, the Silken Blade | Silver Seam / combat scissors | Five-frame light chain, short reach, five-contact super |
| 2.png | Isolde, the Frost Sovereign | Winter's Edge / longsword | Long pokes; Rime Lance slows movement for 45 frames |
| 3.png | Akane, the Ember Oni | Cinderfall / double-ended hammer | Slow, damaging heavy attacks with timed heavy armor |
| 4.png | Seraphine, the Fallen Dawn | Daybreak / longsword | Nine-frame rising launcher and balanced mobility |
| 5.png | Nyx, the Pale Reaper | Mourning Star / scythe | Wide long-range sweeps; slow, lingering spirit projectile |
| 6.png | Vesper, the Crimson Countess | Rosethorn / rapier | Narrow, fast thrusts; special/super damage restores health |

Mireille and her four original liveries remain available and retain their frame
data. The main menu still has exactly **Player vs CPU** and **CPU vs CPU**.

## Selection and controls

- Title screen **Left / Right** (or A / D): cycle player-one fighter.
- Title screen **Q / E**: independently cycle the CPU / player-two fighter.
- Title screen **C / L / Tab**: cycle liveries. Mirror matches get contrasting effects/HUD.
- **Up / Down**, then **Enter**: select one of the existing two modes.
- Fighter choices are saved only in portable `data/qb_config.json`.
- Combat controls are unchanged: J light chain, K heavy, forward+K thrust,
  L guard break, U projectile, forward+U launcher, I guard/parry,
  O Sovereign Art, Shift dash, Space jump, WASD eight-way movement.
- F2 switches 480p/720p; F3 switches OpenGL/software; M mutes.

## Design and balance

All fighters have 1,000 HP and share the same hurtbox for fair silhouette-independent
collisions. Ten named moves per character retain the established input contract.
Each fighter owns a deep copy of its frame data, so mirror matches cannot mutate
each other. Startup/active/recovery, reach, arcs, speed, meter costs and supers are
separately tuned. The AI reads its opponent's actual data.

- **Isolde:** chill affects ground movement by 35%; it expires in simulation frames
  and resets between rounds. Blocking does not apply chill.
- **Akane:** armor reduces direct damage by 40% and prevents interruption from frame 3
  through the heavy attack's active window. Guard breaks and Sovereign Arts bypass
  it. It cannot prevent KO.
- **Vesper:** Blood Rose restores 20% of clean-hit damage; Danse Macabre restores
  16%. Healing is capped at max HP and never triggers on block/parry.
- Projectiles snapshot the owner's move data, including damage, speed, lifetime
  and collision radius. All remain finite and can be blocked/parried.
- Supers respect their own contact frames and 100-point meter requirement.

## Assets and compatibility

The concurrently contributed sculpted QBM meshes provide genuine LOD0/LOD1
variants, using the established 35-bone rig (37 for Seraphine's animated wings).
Anatomy is adapted from Mireille's established base; reshaped outfits, hair,
crowns, horns, wings, halo and bespoke weapons give each fighter a distinct
silhouette. Full-resolution PBR-baked texture masters remain unchanged in the
source tree. Per-triangle texture color baking supports the software renderer.
Material cache keys are namespaced per character to prevent cross-fighter leaks.

Character models are preloaded; weapon buffers and textures are cached per fighter. Effects use
bounded particles, ribbon trails and rings supported by both existing backends;
no shaders or modern OpenGL features are introduced. Twelve original 44.1 kHz
stereo OGG cues distinguish scissor snips, frost chimes, hammer strikes, radiant
bells, spectral FM and crimson plucks. No new runtime dependency is required.

`dist/queens-battleground-portable.zip` is the ready-to-run compact distribution:
approximately 9.17 MB compressed and 9.72 MB unpacked, below the 10 MB runtime
budget. `tools/package_demo.py` enforces that limit and exports 128px garment
textures, 256px face textures and 128px portraits without modifying full-resolution
source assets. Models, frame data, animations and audio are identical. The source
asset tree is larger (about 15 MB); pre-existing concept archives and visual
previews are also intentionally excluded from the portable distribution.

## Reproduction and verification

```sh
# Build-time tools only; players need Python + pygame.
python -m pip install pygame Pillow numpy soundfile
python tools/build_characters.py
python -m unittest discover -s tests -v
# Requires a display; on headless Linux use Xvfb and Mesa:
xvfb-run -a python tools/check_character_renderers.py
xvfb-run -a python tools/render_new_characters.py
python tools/package_demo.py
```

The contributor's optional `tools/build_char_sfx.py` rebuilds the mastered audio
and additionally requires SciPy and Numba. Existing audio assets are already
included; audio synthesis is never required to play or package the game.

`visuals-preview/` contains exactly one textured production-renderer T-pose capture
per new fighter. HUD portraits are cropped from these captures. The original
Mireille and belfry captures are unchanged because their assets were not modified.
No generated concept illustration is used as an in-game asset or an asset render.

Regression coverage includes roster isolation, resource costs, frame windows,
finite motion, bind-pose skinning, all six CPU matchups, projectile ownership,
slowdown reset/expiry, armor timing, projectile-owned data and capped healing.
