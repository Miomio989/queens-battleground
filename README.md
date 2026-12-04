**Changelog:**

v0.00.0.4:
- Rebuilt Mireille 3D character meshes (LOD0 7,792 tris / LOD1 3,068 tris, 25-bone rig) from scratch with clean anatomical quad-loop topology faithfully matching ref.jpg: sculpted anime/semi-real face (jawline, V-chin, brow, nose, lips, ears), layered sweeping bangs & knee-length curved high ponytail, hourglass sweetheart corset with non-clipping V-basque peplum, compact ribbed puffed shoulders, sculpted 5-finger hands, 16-pleat 3D accordion mini-skirt with alpha-cutout Chantilly lace, plum thigh-high stockings, proud 3D faceted gunmetal gothic knee-guards, and contoured tall heeled boots with chunky plum block heels.
- Hand-painted all 9 supersampled Lineage II / WoW / Diablo III style character textures with baked ambient occlusion, expressive sapphire-amethyst anime eyes, crimson gothic chest/back stigma, back corset lacing, 3D shaded silver clasps/rivets, and calibrated OpenGL 1.1 per-material moonlight/brazier lighting (zero blown-out highlights).
- Overhauled Saint Veronika's Belfry arena architecture: wide grand rear cathedral sanctuary arch framing the scarred blood moon with zero pier occlusion, suspended weathered bronze belfry bell & iron chains, integrated ashlar stone stained-glass lancet wall bays, continuous carved Gothic stone balustrade, and ornate fire braziers with glowing molten ember beds, multi-tongue flames, and warm floor firelight pools.
- Composed and studio-mastered two seamless stereo 44.1 kHz OGG Vorbis high-BPM instrumental techno / techno-trance / breakbeat OST tracks (144 BPM battle assault & 134 BPM title pulse) with dynamic Title/Battle switching and upgraded 44.1 kHz stereo combat SFX.
- Upgraded Software Renderer fallback (leaded stained-glass tracery, glowing brazier embers, aligned LOD1 face features) and added textured in-game T-pose character & stage renders in ./visuals-preview/.

v0.00.0.3:
- The very basic implementation. It doesn't follow the quality standards of the project yet, so the improvements are required to raise the project to the professional game development standards, as per the design direction and the constraints.

[Important: do NOT change anything below this line in the following document.]

"Queen's Battleground" is a 3D arcade-style fighting game implemented in PyGame (Python 3.10.0), optimized for low-end systems such as mobile intel 4 series express chipset, or Android smartphone (but this specific version shall stay PC-oriented with NO mobile/touch controls). Avoid anything what is incompatible with old (as in year 2010) hardware.

The implementation shall stay minimal, with just two options in main menu: Player vs CPU, and CPU vs CPU. It has just one single character (with color options when it fights against itself), and just one arena - think of it as a demo version or early pre-alpha, or a free distributed version of shareware videogame.
For the characters' model, the primary reference is https://raw.githubusercontent.com/Miomio989/current-project/refs/heads/main/ref.jpg (the polygonal grid can be seen on those references on top of the texture, stick to this type of topology when it comes to the characters' model mesh.)
OST: very rhythmical, hypnotic techno beats: high-BPM techno/techno-trance/breakbeat tracks, without any vocal, which are perfectly-synthsized on a professional composer level with use of highest quality synthesizing tools available, so it's album quality (production-ready quality). Examples of music style and genre direction: Frank Klepacki's videogame OSTs, PayDay 2 Beta OST (assault tracks specifically), Quake 3 (Sonic Mayhem, Frontline Assembly), Tekken 6 OSTs (Synthetic Pulse), Daft Punk, Lazerhawk, etc.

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
