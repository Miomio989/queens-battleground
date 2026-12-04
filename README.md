**Changelog:**

v0.00.0.15 (in progress):
- Work session: finish the three-fighter roster expansion (Zaelith, Marazel, Caelithe) whose engine code landed without any assets, then push quality on characters, motion, visuals and music. Steps are appended below as they land.
- Known state at session start: 9 unit tests failed because models, textures, portraits, SFX, OST tracks and previews of the three new fighters did not exist in the repository.

v0.00.0.14 (in progress):
- Work session: anatomy/character pass, signature combat styles with physically-motivated motion, hypnotic OST remakes. Steps are listed below.
- Models: torso, arms and legs are now Catmull-Rom smoothed (about twice the ring density) instead of faceted; anatomical shaping added - rounded deltoids, biceps/forearm mass, narrow elbow and wrist, quadriceps sweep, defined knee, calf belly and slim ankle, slimmer neck column with trapezius slope, bigger palms with relaxed curled fingers. Each fighter has her own build (tools/anime_sculpt.py ANATOMY: muscular Akane, wiry Nyx, soft petite Lisette, athletic Isolde/Seraphine, long-limbed Vesper). All 7 QBM meshes (LOD0/1) rebuilt with the new tools/rebuild_models.py (geometry only, textures untouched). New dev tool tools/turnaround.py renders front/3-4/side/close-up sheets.
- Combat: every fighter gets two new signature moves (21 moves each): STYLE ART (L while holding back) and STYLE BREAK (guard + K), 14 new moves in total with their own frame data, hit properties (chill, armour, lifesteal, pull/push, guard crush) and AI usage. 11 new IK choreography archetypes (whirl, cross, cartwheel, scissor clamp, passata sotto, leap quake, wing dive, scythe vault, scythe hook, feint-lunge, wrist flourish) authored per fighter.
- Motion physics: contact bracing (torso straightens, pelvis sinks and is pushed back at every contact frame, scaled by per-fighter body mass) and a bounded 240 Hz spring layer (follow-through / overshoot on spine, neck, head, clavicles, arms, hands; frame-rate independent). New dev tool tools/move_sheet.py renders choreography contact sheets with the CPU rasteriser.
- Music: three full-length remakes (tools/build_ost_hypno.py) replace the three 25-second legacy loops: HYPNOTIC DESCENT (156 BPM acid hard techno: 303-style resonant acid voice with accents/slides, 3-against-4 phasing arpeggio, rolling off-beat sub with ghost 16ths), CATHEDRAL OF STATIC (140 BPM industrial trance: gated super-saw, choir breakdown) and CHROME OBLIVION (128 BPM dark synthwave: octave-arp bass, gated snare). Kick-grid side-chain, section dynamics (drops hit harder than intros/breakdowns), risers/impacts, seamless loops, dark master chain. Same F4 jukebox/stage slots as the tracks they replace.
- Housekeeping: character/stage normal maps palettised (about 5 MB saved); tests updated (21 moves, JPEG previews, OST footprint cap) plus new style-art tests; visuals-preview T-poses and stage renders regenerated from the rebuilt assets.
- Known limits: the GPU path could not be exercised in the headless build environment (all checks use the CPU rasteriser and unit tests); tracks were verified with signal analysis (tempo lock, loop seam, spectral balance, section loudness) rather than by ear; facial/hair textures were not repainted this session.

v0.00.0.13 (in progress):
- Work session: "Dark Cinematic" remaster. Goal: a darker, more oppressive and cinematic atmosphere in the spirit of Demon's Souls / Dark Souls / Legacy of Kain / Heretic, while keeping the vibrant anime stylisation. Steps are appended below as they land.
- Visual step 1 (stages): all 10 stages re-textured with procedural, tileable dark-gothic materials (512px sigil floors, 256px walls/trim: brick, flagstone, planks, marble, bark, riveted metal) plus normal maps; 1024x512 layered skies with lit-window skylines; low-key lighting grade with one saturated accent colour per stage (coloured rim light, accent-tinted vignette/bloom haze). New: engine/cinematic.py, engine/normalmap.py, tools/dark_materials.py, tools/build_dark_stage_textures.py.
- Visual step 2 (characters): dark-vibrant grade of all character textures, per-part normal maps (cloth, pleats, lace, hair strands, engraved metal), OpenGL 1.1-safe relief baking at load (no shaders/extensions needed), cel-banded preview shading with accent rim light and ink outline. visuals-preview renders (7 T-poses, 10 stages) regenerated from the new assets; obsolete renders removed.
- Audio step: four new full-length dark tracks (Abyssal Pulse 150 BPM hard techno, Iron Requiem 138 BPM industrial, Black Sun Trance 142 BPM trance, Dusk Circuit 122 BPM synthwave) with distorted pitched kicks, convolved rumble bass, sidechain, metal FM clangs, gothic choir pads, riser/impact transitions, seamless loops (tools/build_ost_dark.py); all 16 existing OST tracks remastered with a dark master chain (circular-padded EQ, saturation, glue + parallel compression, M/S widening, look-ahead limiter at -1 dBFS, -10.8 dB RMS). New tracks are mapped to stages/fighters and the F4 jukebox.
- Combat step: Souls-style criticals - BACKSTAB (x1.35 when striking an opponent who faces away) and RIPOSTE (x1.6 punish on a fighter staggered by an Iron Repel parry), with banners, hit-stop and camera punch (tests/test_souls_rules.py).
- Housekeeping: previews are now high-quality JPEG; stale dist/ zip removed; stage albedo palettised to keep the repo under the 60 MB cap; test thresholds updated for the dark master and new asset sizes.
- Known limits of this session: character meshes/skeleton and the full moveset animation sets were not rebuilt (this session focused on materials, lighting, normal maps, audio and combat rules); the OpenGL 1.1 path uses baked relief lighting rather than per-pixel normal mapping, and could not be exercised on a real GPU in the headless build environment.

v0.00.0.12 (in progress):
- Work session: studio-grade OST pass, anime character remodel pass, diversified movesets with physically-driven choreography, cinematic render pass. Details are appended below as each step lands.

v0.00.0.11:
- The very basic implementation. It doesn't follow the quality standards of the project yet, so the improvements are required to raise the project to the professional game development standards, as per the design direction and the constraints.

[Important: do NOT change anything below this line in the following document.]

"Queen's Battleground" is a 3D arcade-style fighting game implemented in PyGame (Python 3.10.0), optimized for low-end systems such as mobile intel 4 series express chipset, or Android smartphone (but this specific version shall stay PC-oriented with NO mobile/touch controls). Avoid anything what is incompatible with old (as in year 2010) hardware.

The implementation shall stay minimal, with just two options in main menu: Player vs CPU, and CPU vs CPU. Think of it as a demo version or early pre-alpha, or a free distributed version of shareware videogame.

OST: very rhythmical, hypnotic techno beats: high-BPM techno/techno-trance/breakbeat tracks, without any vocal, which are perfectly-synthsized on a professional composer level with use of highest quality synthesizing tools available, so it's album quality (production-ready quality). Examples of music style and genre direction: Frank Klepacki's videogame OSTs, PayDay 2 Beta OST (assault tracks specifically), Quake 3 (Sonic Mayhem, Frontline Assembly), Tekken 6 OSTs (Synthetic Pulse), Daft Punk, Lazerhawk, etc.

The constraints: 
- Keep the game being launchable by qb.py (by double click in any Windows 10 where Python is installed), after the repository's zip were downloaded and unpacked into a folder anywhere on the PC. The game is portable, any data can only be stored in its folder's subfolders and nowhere else on the hard drive nor the system.
- The game's graphics are designed speciically to be visible properly even if it's run in 480p resolution, as in PS2-era (though it is currently running in 720p)
- Up to 60 megabytes in maximum size
- Up to 900k lines of code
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
