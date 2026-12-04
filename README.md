**Changelog:**

v0.00.0.8:
- Added 6 new playable fighters derived from concept/new-chars.zip alongside Mireille (7-character roster): Lisette ("The Silken Blade", Rushdown — Silver Seam giant tailoring shears), Isolde ("The Frost Sovereign", Zoner — Winter's Edge glacial estoc), Akane ("The Ember Oni", Power — Cinderfall heavy twin-headed iron war-maul), Seraphine ("The Fallen Dawn", All-rounder — Daybreak winged holy greatsword), Nyx ("The Pale Reaper", Zoner — Mourning Star amethyst skull scythe), and Vesper ("The Crimson Countess", Duelist — Rosethorn aristocratic dueling rapier).
- Built sculpted LOD0 & LOD1 rigged .qbm character models (including Seraphine's 37-bone Wing_L/Wing_R articulated angel wings & floating halo, Lisette's twin spiral drill-ponytails & Victorian double-frill maid apron, Isolde's gothic silver crown & segmented steel tassets, Akane's curved crimson oni horns & gold-flame robe, Nyx's gothic beret & black-and-white striped stockings, and Vesper's flared high standing vampire collar & open-front bustle gown), 54 supersampled PBR-baked textures, 6 sculpted 3D bespoke weapon meshes (engine/weapons.py), 6 dark-gothic 3D studio portraits (data/ui/), and 6 textured in-game T-pose renders in visuals-preview/.
- Synthesized and studio-mastered 12 stereo 44.1 kHz OGG Vorbis character weapon & super SFX assets (tools/build_char_sfx.py -> data/audio/sfx/{char}_swing.ogg & {char}_super.ogg) wired into AudioEngine with pure-Python fallbacks.
- Integrated per-character isolated movesets, choreographed motion sets with dynamic wing articulation (engine/character_motion.py), unique combat mechanics (Isolde's Glacial Chill slow, Akane's Oni Super Armor, Vesper's Vampiric Lifesteal, custom elemental projectiles), 3D elemental VFX props (jagged ice spires, rotating arcane pentagrams & floating skulls, golden sanctum pillars, volcanic flame bursts, crimson blood-rose & golden ribbon vortices) across both OpenGL 1.1 and Software renderers, archetype-aware FighterAI, Japanese gothic 7-character Roster Select HUD with live 3D Title showcase switching, and automated roster verification tests (tests/test_roster.py).

- Fixed the missing OpenGL line-strip constant used by the new elemental ribbon effect; added a GL-constant audit regression. Added projectile-owned immutable frame-data snapshots (including attack identity for armor interaction), supplementary combat/asset regression coverage, repeatable dual-backend and pygame-only portable validation, and tools/render_new_characters.py for reproducible production-renderer captures.
- Added tools/package_demo.py and dist/queens-battleground-portable.zip: a compact playable export under 10 MB unpacked, preserving full-resolution contributor artwork in the source tree. Packaging excludes concepts, caches and personal settings; docs/new-fighters.md documents reference mapping, controls and reproducible validation.

v0.00.0.7:
- Built a deterministic 64-bit Numba/SciPy studio synthesizer, drum machine, spatial FX rack, and mastering pipeline (tools/synth_studio.py, tools/build_ost.py, tools/build_sfx.py) featuring PolyBLEP anti-aliased oscillators, 7-voice stereo unison hypersaws, through-zero FM synthesis, 2x-oversampled Zero-Delay Feedback (ZDF) 4-pole ladder/TB-303 and 2-pole SVF filters, 6-oscillator metallic TR-909/808 & breakbeat drum synthesis, 8-line Hadamard FDN stereo cathedral reverb, tempo-synced BBD ping-pong delay, Juno-style chorus, kick-keyed sidechain ducking, SSL-style glue bus compression, circular-warmup mastering, and lookahead true-peak limiting.
- Completely remade and album-mastered both existing OST tracks and added two new seamless circular-tail stereo 44.1 kHz OGG Vorbis instrumental techno/techno-trance/breakbeat tracks: ost_title_pulse.ogg ("Nocturne Circuit", 136 BPM), ost_battle_assault.ogg ("Iron Liturgy", 148 BPM), ost_battle_climax.ogg ("Sovereign Overdrive", 156 BPM Final Round / Match Point hyper-assault), and ost_victory_afterglow.ogg ("Sanctuary Pulse", 132 BPM arcade results groove).
- Synthesized and mastered a 39-asset stereo 44.1 kHz OGG combat, metallurgy, foley, Japanese arcade UI, and nocturnal Saint Veronika's Belfry ambience SFX bank (data/audio/sfx/), including multi-take variants for slashes, impacts, kicks, and steel guards, physically-modeled Euler-Bernoulli steel clashes/parries, cast-bronze cathedral bell partials, and newly restored round-start and guard-shatter cues.
- Upgraded engine/audio.py with 4-track dynamic OST switching (automatic Match Point climax escalation and Match End victory groove), round-robin anti-repetition SFX playback, 3D equal-power stereo panning, smooth BGM ducking during Super Flash / K.O. slow-mo / pause, subtle belfry rain ambience bed, and full zero-dependency pure-Python fallbacks; added surgical audio triggers in combat.py & game.py and automated audio mastering/runtime verification in tests/test_audio.py.

v0.00.0.6:
- Rebuilt Mireille's 35-bone LOD0/LOD1 sculpted quad-loop character meshes matching ref.jpg (sculpted anime-realistic face & ears, layered sweeping bangs, dynamic cheek locks, voluminous multi-lock high ponytail, sweetheart bustier with 3D shoulder straps, melon-ribbed puff sleeves, articulated 5-finger hands, 16-pleat 3D box-pleated skirt & cathedral lace hem, chunky purple block-heel combat boots, beveled diamond Gothic steel knee-guards, and trailing back-corset ribbons).
- Hand-painted all 9 supersampled PBR-baked character textures (removing the legacy wireframe-grid texture artifact) plus new patinated verdigris-bronze (arena_bronze.png) and volumetric FX atlas (fx_atlas.png) textures.
- Overhauled Saint Veronika's Belfry & OpenGL 1.1 / Software rendering pipelines with Heavy Rain / Uncharted 2 cinematic atmosphere: 4-light hardware rig with flickering positional brazier point lights, smoothed patinated bronze cathedral bell display list, volumetric billowing flames, sanctuary votive candles, 3D moonlight & stained-glass god-rays, slanted nocturnal rain streaks, wet flagstone splash ripples, low mist, atmospheric vignette, and animated widescreen letterbox & Dutch-angle camera punches.
- Added 120 Hz frame-rate-independent multi-chain ClothAndHairSolver (6-panel skirt thigh-cone collision clearance, centrifugal spin flare, face-framing cheek locks, and back corset ribbons) alongside anatomically grounded martial animations (clavicle/ankle mechanics, 4-way directional locomotion, landing knee compression, and C2-continuous quintic kinetic track easing).
- Vectorized OpenGL mirror-livery texture remapping with NumPy, added area-averaged LOD1 triangle color baking, updated visuals-preview renders, and expanded automated motion/cloth regression tests.

v0.00.0.5:
- Refined cool moonlight / warm fire-bounce stage shading, fog depth, soft contact shadows, and cloth/hair material separation while retaining OpenGL 1.1 compatibility.
- Added cached static stage display lists and complete power-of-two trilinear mip chains to reduce Python draw overhead and texture shimmer.
- Stabilized ponytail springs with bounded 120 Hz substeps; added waist-anchored skirt, face-framing hair and ribbon follow-through using the concurrently contributed 35-bone LOD rigs without overwriting their meshes or textures.
- Added exponential, shortest-path state crossfades and speed-responsive gait timing without changing combat frame data or authored full turns.
- Replaced both visuals-preview images with fresh textured in-game OpenGL captures (one T-pose view and one stage view).

v0.00.0.4:
- Rebuilt Mireille 3D character meshes.
- Hand-painted all 9 supersampled Lineage II / WoW / Diablo III style character textures with baked ambient occlusion.
- Overhauled Saint Veronika's Belfry arena architecture.
- Composed and studio-mastered two seamless stereo 44.1 kHz OGG Vorbis high-BPM instrumental OST tracks.
- Upgraded Software Renderer fallback.

v0.00.0.3:
- The very basic implementation. It doesn't follow the quality standards of the project yet, so the improvements are required to raise the project to the professional game development standards, as per the design direction and the constraints.

[Important: do NOT change anything below this line in the following document.]

"Queen's Battleground" is a 3D arcade-style fighting game implemented in PyGame (Python 3.10.0), optimized for low-end systems such as mobile intel 4 series express chipset, or Android smartphone (but this specific version shall stay PC-oriented with NO mobile/touch controls). Avoid anything what is incompatible with old (as in year 2010) hardware.

The implementation shall stay minimal, with just two options in main menu: Player vs CPU, and CPU vs CPU. Think of it as a demo version or early pre-alpha, or a free distributed version of shareware videogame.

OST: very rhythmical, hypnotic techno beats: high-BPM techno/techno-trance/breakbeat tracks, without any vocal, which are perfectly-synthsized on a professional composer level with use of highest quality synthesizing tools available, so it's album quality (production-ready quality). Examples of music style and genre direction: Frank Klepacki's videogame OSTs, PayDay 2 Beta OST (assault tracks specifically), Quake 3 (Sonic Mayhem, Frontline Assembly), Tekken 6 OSTs (Synthetic Pulse), Daft Punk, Lazerhawk, etc.

The constraints: 
- Keep the game being launchable by qb.py (by double click in any Windows 10 where Python is installed), after the repository's zip were downloaded and unpacked into a folder anywhere on the PC. The game is portable, any data can only be stored in its folder's subfolders and nowhere else on the hard drive nor the system.
- The game's graphics are designed speciically to be visible properly even if it's run in 480p resolution, as in PS2-era (though it is currently running in 720p)
- Up to 10 megabytes in maximum size
- Up to 100k lines of code
- You can write in this repository, and can delete obsolete resources if there any
- Keep everything optimized properly, balancing vibrant stylized 3D graphics with good performance on low-end hardware (mobile games approach)

The sources of inspiration (DON'T do plagiarism: this is just the examples):
- Overall approach to the game design: Soulcalibur, Tekken 6 (but in this game, it is swordfighting, not unarmed combat), KoF (wih weapons, not unarmed), Mortal Kombat games series (3D MKs especially)
- Fighting combat mechanics: Samurai Shodown, Soulcalibur, some influences from Demon's Souls and Dark Souls by FROM SOFTWARE
- Approach to the design of female characters: Dead or Alive (i.e. fanservice-oriented), Azur Lane (similar approach but keep overall SFW), Tera Online (similar approach but keep overall SFW).
- Combat animations and martial arts styles: Devil May Cry 4, Bayonetta, Ninja Gaiden Sigma (for the motion part, combat moves and VFX)
- The stylistical and visual art direction influences for the artstyle: BlazBlue (for eyecatchiog combat visuals), Death Note (anime show, for its approach to the character design - think Misa-Misa), Castlevania games for PS2 (the 3D ones), Diablo II and Diablo III (mildly influencing, while adapted to anime-ish designs), Harry Potter: The Chamber of Secrets (the old game, for its vibrant and visually appealing 3D geometry)
- The lore is inspired by: Devil May Cry 3, Bayonetta, Vampire: The Masquerade - Bloodline, Hellgate: London, Demon's Souls by FROM SOFTWARE, Dark Souls (the setting appears to be modern-day but with a lot of mystical and dark element, think Demon's Souls lore set in contemporary world)
- The approach to the characters' 3D models design (in part of textures, etc) - Lineage II Interlude; the textures also has a bit of World of Warcraft and Diablo III stylization
- The approach to the level design (scenery geometry): "Quake 3 Arena", 2000s "Unreal Tournament" games, "Harry Potter: The Chamber of Secrets", "Heretic" and "Hexen" by Raven Software (but adapted to the more high level of details in this project)

The project is old-school as in 2000s, and is being developed with consideration of the typical preferences of console and mobile gamers from East Asia region (South Korea, Japan), though the language stays English and only English. Do everything as they do in the Japan-made console games for PS3/PS4/PS Vita/Nintendo 3DS/Wii U (as the opposite to the westerners' preferences and expectation, the game is designed for East Asia market solely). All characters are female (think Queen's Blade or Touhou Project, or a typical gacha genre game). For the visual designs (models, textures, VFX, overall views etc), prefer the typical approach by the game developers from South Korea (NCSoft, Nexon etc), or the approach applied by Rayark (developers of Cytus) for its highly-creative and inspiration aesthetics.

The artistic references (concept art images of the project) of the project are stored in ./concept subfolder. (May also be placed in a zip from that folder)
For the very first version, use the model from char.zip in ./input to implement the available character. Do NOT store any game data in ./input - it just a path for pre-made resources.
