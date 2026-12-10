==========================================================================================
 MSHIFY - first-time user guide
 Game levels, props and characters -> Star Wars Battlefront II (2005) .msh / .odf / .wld
==========================================================================================

WHAT IT IS
----------
MSHIFY reads levels and models from other Star Wars games (and from FBX / glTF / OBJ /
Blender files). A new world conversion can produce:

  msh\     the models (.msh) and their textures (.tga)
  odf\     one prop .odf per model
  world1\  <level>.wld with object placements, plus lighting and sky files when available
  effects\ converted map effects on supported routes

Open the result in WorldEdit or ZeroEditor. Option W adds stock world files such as
terrain, layers and .req files when preparing a world for munging.
Everything runs from one window: double-click MSHIFY.bat.


------------------------------------------------------------------------------------------
1. BEFORE YOU START - what has to be installed
------------------------------------------------------------------------------------------
Required
  * Python 3.8 or newer (python.org). During setup tick "Add python.exe to PATH".
     Some operations install Pillow or NumPy, but not all do. Before a first conversion,
     run python -m pip install Pillow numpy with the Python installation you plan to use.

Only for some options (MSHIFY tells you when one is missing)
  * Blender 4.2 or newer (blender.org)  - .blend files (option 2) and
                                          LEGO Skywalker Saga (option S).
  * The games themselves                - MSHIFY reads YOUR installed copies; no game
                                          files come with it.
  * Frosty tools for Battlefront 2015 / 2017 (option B); see the B entry below.
  * 7-Zip (optional)                    - only if Windows' own tar cannot open a .rar /
                                          .7z JK map (Windows 10/11 tar handles most).

Companion exporters are separate downloads. Options X, U and Y use TFU360 Level Exporter;
S uses LSWTSS Level Exporter and Blender. Keep the exporters beside MSHIFY.bat.

Keep MSHIFY.bat, all the .py files and mshify_editor.html together in the extracted folder.
MSHIFY.ini remembers your last folders - you can delete it to start fresh.


------------------------------------------------------------------------------------------
2. HOW THE WINDOW WORKS
------------------------------------------------------------------------------------------
  * Press the number / letter of what you want on the home screen.
  * At the main folder prompts, press Enter to browse, type L for last used, or paste a path.
    Optional prompts show their own defaults. Only use H where the prompt offers Home;
    at a folder prompt H can be taken literally as a folder name.
  * Options 1-4 show a summary. Other operations may start after the last question.
  * Most operations save a log in the output or world folder. Its name depends on the
    operation, for example TFU_Wii_to_MSH_log.txt or MSHIFY_scale_log.txt.
  * Copy an existing world before merging or editing it. Same-named outputs can be
    overwritten. The optional post-conversion Beautify step processes the output folder
    recursively, without backups; after a merge that can include models you already had.

TIP: Option 1 and the "one world per file" flow offer a new world, a merge into an
     existing world, or a new layer. Choose a new output folder for a first conversion.


------------------------------------------------------------------------------------------
3. THE HOME SCREEN, OPTION BY OPTION
------------------------------------------------------------------------------------------
1  Force Unleashed (Wii) levels
     From the PropData folder (.BPK archives + *_lv3.bni level files). Pick level codes
     from the displayed list (e.g. JT, NS, FE, RH). Asks: merge, collision, LODs,
     shadow volumes, normal maps, keep baked vertex colours, scale (0.01 = the game's own
     size), and the mirror fix (answer Y to correct a mirrored level).

2  Model / level files: FBX, glTF / GLB, OBJ, GTO, .blend
     "One world per file" (a whole level with placements) or "one msh per file" (props).
     Up axis Auto reads it from the file. Textures are searched next to the files; you can
     add another texture folder. .blend files need Blender.

3  Characters / player models (rigged)
     TFU Wii .mdl with a skeleton, FBX or glTF with an armature -> skinned .msh.

4  Beautify .msh files (no Blender needed)
     Materials, normal / spec maps, glass, glow, incandescent parts, collision_ / sv_ / LOD
     copies, for a folder of existing .msh files.

6  Scale a whole world
     Scales models in the world's msh folder and object placements in .wld / .lyr files.
     Terrain, regions, paths, planning and barriers are not scaled. Shows a recommended factor
     when available (see section 4) - press Enter or R to use it, or type your own (1.25 = a quarter
     bigger, 0.8 = smaller). Choose models + placements, models only or placements only.

7  Scale .msh files in a folder (models only, each about its own origin)
     Same recommendation as option 6. Can include sub-folders.

8  Edit an existing world (one MSHIFY made, or any world for TFU Wii)
     Loads things from the game the world came from (detected from <level>_source.json):
       sky + fog, sky dome, lights (.LGT), brighter models, sun flare + wind, destructible
       props, turrets / cannons, ships / walkers (vehicle spawns), elevators, pickups,
       a terrain under the level, music (streams + mission scripts), animated props
       (doors, arms ...). For other games, available edits depend on the source and world;
       examples include terrain, lights, sky dome, music and re-texturing from a folder.
     If the linked game file moved, paste its new path or press Enter to continue without it.

W  World files from a stock world (GEO, TAT, KAM ...)
     Gives a converted level the files a stock world has: terrain textures + a flat terrain
     under the level, sky + dome models, fx, .req, Conquest / CTF layers, a boundary round
     the level, and the .wld header WorldEdit expects. Supply a stock world from the
     BF2 Mod Tools assets\worlds folder or a template world1 folder. Shared textures
     and dome models keep their template names.
     Then option 8 "Terrain under the level" can fit the terrain to the floors.

N  Rename a world  (e.g. 018 -> NAR)
     Updates the world folder, world files, scripts, mission.req and addme references.
     Use three letters or digits. Music and sound banks keep their names.

Levels and characters from other games (some options use external exporters)
X  Force Unleashed - Xbox 360          LevelPacks folder (.lp). Uses the TFU360 Level Exporter.
U  Force Unleashed 2 - Xbox 360        LevelPacks (.lp.wad); the menu also accepts a DLC
                                       folder for TFU360 Level Exporter v0.2 or newer.
P  Force Unleashed - PC                envArt .gto files (or a level exported from Blender).
T  Force Unleashed 2 - Wii             Extracted\world\*_wii.lvl
L  LEGO Star Wars: The Complete Saga   LEVELS folder, .gsc files
C  LEGO Star Wars III: The Clone Wars  LEVELS folder, .gsc files
R  Republic Commando                   GameData\Maps\*.ctm
E  Revenge of the Sith (Xbox)          GameData\pak\res_*.pak (the _segNN files are read too)
B  Battlefront 2015 / II 2017          Import a Frosty export, or use SWBF2Dump from the
                                       SWBF2 Map Importer add-on with a matching Frosty install.
                                       LevelEditorPlugin XML and SWBF2Dump support terrain and
                                       lights; Bulk Level Export omits terrain and needs a
                                       Lights folder for lights. The 2017 dump route can bake
                                       materials if the add-on's shader tools are available.
J  Jedi Outcast / Jedi Academy         A map .pk3 / .zip / .rar / .7z (or a folder of them,
                                       or a .bsp). Shaders, models and effects the map
                                       borrows come from the installed games' base pk3s.
                                       Answer Y to vertex colours (that is the lightmap).
                                       Save as a new world to include converted effects,
                                       sky box dome and lights when present.
Y  Force Unleashed 360 players         Costume packs -> SWBF2 soldier .msh rigged to the
                                       stock skeleton. Check AnimationName in the generated
                                       .odf against the animation bank in your side.
S  LEGO Star Wars: The Skywalker Saga  (NEW) Type part of a level name (tatooine, kachirho,
                                       episode_4 ...), pick level numbers, pick the output.
                                       Three steps per level:
                                         1. the LSWTSS exporter decodes the level from GAME.DAT
                                         2. Blender builds a .blend in <level>_mshify under the
                                            exporter's output folder (default: Documents\LSWTSS Exports)
                                         3. MSHIFY turns the .blend into the SWBF2 world
                                            (colour / normal / glow textures, and the level's
                                            placed lights into the .LGT)
                                       The first run indexes the game under _cache in the
                                       exporter's output folder. Large levels need more time,
                                       disk space and memory than small ones.
                                       Answer N to "make the .blend again" to reuse it.
Q  Quit


------------------------------------------------------------------------------------------
4. SCALE - what size to convert at
------------------------------------------------------------------------------------------
SWBF2 maps are roomier than real life: a soldier is ~1.85 m, but doorways are ~4 m,
railings ~1.1 m, crates ~1.2 m. MSHIFY already turns each game's units into metres; the
usual level scale is an extra factor (1 = normal); option 1 uses an absolute scale
(0.01 = normal). Type R only when offered. On level imports Enter keeps the displayed
default; in options 6 and 7 Enter or R takes a recommendation if one is available.

  Game                                Recommended   Why
  Force Unleashed (Wii)  [option 1]   0.01 (x1)     cm units, 1.8 m Starkiller, 4-6 m doors
  Force Unleashed (Xbox 360)          x1            metres; doors measure ~4.5 m
  Force Unleashed II (360 / Wii)      x1            same engine and units as TFU
  Force Unleashed (PC, .gto)          x1            cm -> m already
  Republic Commando                   x1            ~1.9 m commandos, ~3.8 m doors
  Jedi Outcast / Jedi Academy         x1.25  UP    doors measure ~3.3 m, tight corridors
  Revenge of the Sith                 x1.3   UP    doors ~2.6 m, consoles ~1.8 m
  Battlefront 2015 / 2017             x1.3   UP    real-world sized (2.4-3 m doors)
  LEGO Star Wars TCS / Clone Wars     x1.75  UP    built around ~1 m minifigures (estimate)
  LEGO Skywalker Saga                 x1.6   UP    built around minifigures (estimate)
  FBX / glTF / OBJ / .blend           x1           depends on the file - measure after

Measured recommendation (options 6 and 7)
  For an existing world or msh folder MSHIFY measures models whose names say what they
  are - doors / hatches, railings, consoles / terminals, crates, barrels, tables, chairs -
   and compares them with SWBF2 sizes. With few samples the estimate is pulled towards
   normal size or the game's factor. With no samples, a known world can use its game's
   figure; a loose folder may get no recommendation. Walk the map with a soldier afterwards.
  Scaling twice multiplies. Scale backups go under _mshify_backups beside a recognized
  mod data folder, or under _mshify_scale_backup in the scaled folder otherwise.


------------------------------------------------------------------------------------------
5. A FIRST CONVERSION, STEP BY STEP (example: a Jedi Academy map)
------------------------------------------------------------------------------------------
  1. Double-click MSHIFY.bat. Press J.
  2. Paste the map's .pk3 path, or browse to the folder holding your maps; select the map.
  3. Choose L for "one world per file", then N for a new folder, and pick the output.
  4. Options: collision Y, LODs Y, shadows C, normal maps Y, vertex colours Y.
  5. Choose A for automatic up axis. For scale, type R (recommended 1.25). At the extra
     texture folder prompt, press Enter unless you have another texture folder to add.
  6. Confirm with Y. You can decline the optional Beautify step. In the new world,
     open world1\<map>.wld in WorldEdit.
  7. Optional: option 8 on that world for terrain / lights / sky dome.
  8. Optional: option N to rename the world to a 3-letter name for your mod.


------------------------------------------------------------------------------------------
6. GOOD TO KNOW
------------------------------------------------------------------------------------------
  * For large worlds MSHIFY can blank plain props' names to reduce the named object count.
    Prop merging is a separate command. Preview it first:
    python mshify.py world-merge "path\to\world" --dry-run
  * SWBF objects cannot be scaled in the .wld, so a prop placed with a scale gets its own
    scaled copy of the model (e.g. crate_s150.msh).
  * Shadow volumes (sv_) only work on closed meshes - "closed meshes only" is the safe choice.
  * Imported lights use SRC_* or, for the TFU Wii editing route, TFU_* names in the .LGT.
  * World scaling changes models in the world's msh folder. Options 4 and 7 process the
    folder you choose; do not select stock or shared model folders.
  * mshify_editor.html (open in Edge / Chrome) is a stand-alone .msh viewer / editor.
  * Command line: python mshify.py --help lists the commands
    (e.g. python mshify.py scale-hint --game rots).


------------------------------------------------------------------------------------------
7. WHEN SOMETHING GOES WRONG
------------------------------------------------------------------------------------------
  "Python not found"          install Python 3 and tick "Add to PATH", then reopen.
  "Blender not found"         install Blender 4.2+ or set MSHIFY_BLENDER to blender.exe.
  Textures missing            check the log for that operation. Options 2 and 3 accept an
                              extra texture folder; some non-TFU Wii worlds offer re-texture in 8.
  Level mirrored (TFU Wii)    answer Y to the mirror fix when converting.
  Map too small / too big     option 6 with the recommended factor.
  "Skywalker Saga install     MSHIFY then asks for the folder: pick the game folder (the
   was not found"             one with GAME.DAT and LEVELS - LEVELS itself works too). It is
                              remembered in MSHIFY.ini.
  Skywalker Saga level fails  check the game folder for GAME.DAT and oo2core_8_win64.dll.
                              Try opening the exporter separately to narrow down the problem.
  The window closed           Q exits normally. MSHIFY.bat otherwise uses "cmd /k" so
                              you can read errors. Unhandled Python exceptions are also
                              written to MSHIFY_crash_log.txt; batch errors are not.
