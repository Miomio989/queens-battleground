**Changelog:**

v0.00.0.3:
- Overhauled character identity, 3D mesh sculpting, and textures: re-imagined the combatant as **Mireille (The Pale Confessor)** with a sculpted anime/Lineage II V-jawline, refined corset hourglass silhouette, eliminated boot/knee clipping, and 9 brand-new hand-painted Lineage II / Castlevania painterly textures (removing the old wireframe-grid textures and cartoonish face) plus a newly painted Japanese console-style HUD portrait with seamless 4-livery grading (`Noir Carmine`, `Alabaster Saint`, `Velvet Mourner`, `Gilded Relic`).
- Redesigned the weapon from scratch as **Carillon**, a zero-Z-fighting sculpted manifold baroque cathedral zweihänder with swept gothic lancet quillons, parrying thorns, hexagonal steel bevels, specular sheen, and a recessed glowing reliquary fuller vein.
- Rebuilt the stage into **Saint Veronika's Belfry**: replaced flat blocks with chamfered octagonal cathedral piers, curved multi-segment pointed gothic arches, illuminated stained-glass lancets with stone mullions, 4 live flickering wrought-iron fire braziers, tumbling crimson rose petals, high-craft 512x512 basalt flagstone & gothic stained-glass textures, and a painterly 1024x512 nocturnal eclipse-moon skybox with camera azimuth parallax.
- Upgraded both OpenGL 1.1 and Pure-PyGame Software renderers: added crisp 3D-projected gothic facial features in Software mode (winged lashes, luminous irises, brows, crimson lips), fixed tapered crescent slash ribbons, and added metallic specular highlights while keeping full 2010 low-end hardware compatibility (~2.2 MB total portable footprint).
- Refined combat animations, sword alignment, and mechanics: fixed unnatural upright sword-through-head hitstun/guard poses with gravity-aware wrist counter-rotation, framed an unobstructed moonlit Title stance, added Soulcalibur's **Circling Reap** sidestep slash (`Side+J`), **Penance Ignited** (+15% Samurai Shodown lethality at 100% Stigmata), **Last Rites** fatal art, **Iron Repel** parry, and smarter sidestep-punishing AI.
- Redesigned the 720p/480p Japanese gothic console HUD with antique-gold filigree framing, mirrored facing portraits, beveled blade health bars, and Stigmata reliquary gauges (strictly keeping `PLAYER VS CPU` and `CPU VS CPU` on the Title Menu), and upgraded the zero-dependency procedural audio with a Castlevania-inspired baroque D-minor harpsichord/pipe-organ battle theme and resonant cathedral bronze bell SFX.

v0.00.0.2:
- Implemented complete playable pre-alpha of Queen's Battleground launched via portable `qb.py` (Python 3.10+ & PyGame only, zero third-party runtime dependencies required).
- Decimated and optimized the rigged character model (`GothicGirl.glb`) into compact 25-bone `.qbm` rigged meshes (LOD0: 3,856 tris for OpenGL hardware mode; LOD1: 1,609 tris for Pure-PyGame software fallback) with 9 painterly textures, HUD portrait, and custom 3D runed gothic greatsword ("Eclipse Cleaver") — total game size ~1.3 MB.
- Built dual-backend 3D rendering engine optimized for 2010-era low-end GPUs (Mobile Intel 4 Series Express Chipset): OpenGL 1.1 fixed-function via `ctypes` (`opengl32.dll`/`libGL`) with strict power-of-two textures + automatic Pure-PyGame 3D cel-shaded software fallback (F3 to switch).
- Added Cathedral of the Blood Moon 3D circular arena with glowing ritual floor, gothic vaulted arches, stained-glass lancets, Blood Moon backdrop, floating embers, and Ring Out drop-off.
- Implemented Soulcalibur / Samurai Shodown / DMC4-inspired 3D combat: 8-Way Run sidestepping, 3-hit light slash chain (`J`), lethal Blood Guillotine vertical cleave (`K`), Demon Lance lunge (`Fwd+K`), Valkyrie Guard Break kick (`L`), Blood Moon Wave & Rising Fang specials (`U`), Guard & Just-Guard Impact Parry (`I`), Sword Clashes, Blood Rage Gauge, Sovereign Eclipse Overdrive (`O`), hitstop, slow-mo K.O., and dynamic 4-bone ponytail physics.
- Built minimal Japanese gothic arcade Title Menu (strictly `PLAYER VS CPU` and `CPU VS CPU`) with live 4-palette mirror-match selector (`Crimson Eclipse`, `Ivory Requiem`, `Amethyst Nocturne`, `Sanguine Gold`), 720p/480p proportional HUD toggle (`F2`), tactical fighting AI, and zero-bloat procedural gothic synth BGM & SFX (`M` to mute).

v0.00.0.1:
- Initialized pre-alpha architecture and asset pipeline for Queen's Battleground (PyGame 3D arcade fighting game, optimized for low-end 2010-era hardware).

[Important: do NOT change anything below this line in the following document.]

"Queen's Battleground" is a 3D arcade-style fighting game implemented in PyGame (Python 3.10.0), optimized for low-end systems such as mobile intel 4 series express chipset, or Android smartphone (but this specific version shall stay PC-oriented with NO mobile/touch controls). Avoid anything what is incompatible with old (as in year 2010) hardware.

The implementation shall stay minimal, with just two options in main menu: Player vs CPU, and CPU vs CPU. It has just one single character (with color options when it fights against itself), and just one arena - think of it as a demo version or early pre-alpha, or a free distributed version of shareware videogame.
For the characters' model, the primary reference is https://raw.githubusercontent.com/Miomio989/current-project/refs/heads/main/ref.jpg (the polygonal grid can be seen on those references on top of the texture, stick to this type of topology when it comes to the characters' model mesh.)

The constraints: 
- Keep the game being launchable by qb.py (by double click in any Windows 10 where Python is installed), after the repository's zip were downloaded and unpacked into a folder anywhere on the PC. The game is portable, any data can only be stored in its folder's subfolders and nowhere else on the hard drive nor the system.
- The game's graphics are designed speciically to be visible properly even if it's run in 480p resolution, as in PS2-era (though it is currently running in 720p)
- Up to 10 megabytes in maximum size
- Up to 100k lines of code
- You can write in this repository, and can delete obsolete resources if there any
- Keep everything optimized properly, balancing vibrant stylized 3D graphics with good performance on low-end hardware (mobile games approach)

The sources of inspiration (DON'T do plagiarism: this is just the examples):
- Overall approach to the game design: Soulcalibur
- Fighting combat mechanics: Samurai Shodown
- Approach to the design of female characters: Dead or Alive (i.e. fanservice-oriented)
- Combat animations and martial arts styles: Devil May Cry 4, Bayonetta, Ninja Gaiden Sigma
- The stylistical and visual art direction influences for the artstyle: BlazBlue, Death Note (anime show), Castlevania games for PS2
- The lore is inspired by: Devil May Cry 3, Vampire: The Masquerade - Bloodline, Hellgate: London, Demon's Souls by FROM SOFTWARE, Dark Souls
- The approach to the characters' 3D models design (in part of textures, etc) - Lineage II Interlude; the textures also has a bit of World of Warcraft and Diablo III stylization

The project is old-school as in 2000s, and is being developed with consideration of the typical preferences of console and mobile gamers from East Asia region (South Korea, Japan), though the language stays English and only English. Do everything as they do in the Japan-made console games for PS3/PS4/PS Vita, (as the opposite to the westerners' preferences and expectation). All characters are female (think Queen's Blade or Touhou Project, or a typical gacha genre game).

The artistic references (concept art images of the project) of the project are stored in ./concept subfolder. (May also be placed in a zip from that folder)
For the very first version, use the model from char.zip in ./input to implement the available character. Do NOT store any game data in ./input - it just a path for pre-made resources.
