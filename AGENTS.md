# Agent instructions: build a new map for 7.62 Hard Life

You are adding a new, enterable map (a "sector") to the game 7.62 Hard Life. This file is the complete
procedure, the file formats, the engine facts it rests on, and every failure met so far. Follow it in order.
Do not skip the checks: most mistakes here fail silently or hang the game.

**Task guides:** [making a map](docs/AGENT-MAPS.md), [design](docs/AGENT-DESIGN.md),
[checking and packaging](docs/AGENT-CHECKING.md), [people, dialogue and quests](docs/AGENT-STORY.md),
[scripted events, New Game and Lua](docs/AGENT-SCRIPTS.md). Keep your own maps and stories in your own folder.

**Start here.** For a new map, use the kit: a layout file in, a level, town, character and quest out.

1. [docs/KIT.md](docs/KIT.md): design the map (`layouts/village.json` is the worked example) and build the level.
2. [docs/PIPELINE.md](docs/PIPELINE.md): the town's script, characters, quests, enemies, battle maps; then a new game.
3. `kit/export.py` (section 12): package the result for other players.

The rest of this file is the engine facts, formats and failures underneath, and the older hand-driven route
built around **Shanty Town** (`mapkit_shanty`). Sections 5 to 8 and 9.1 are that older route.

---

## 0. Rules

1. **Back up before changing anything** in the game folder or the save folder (section 3). Never overwrite a
   save slot without checking the name is free. Entering a sector autosaves over an existing `Auto` slot.
2. **Never commit game content.** Nothing copied from the game goes into the repo: levels, meshes, textures,
   saves, quest files, decompiled code, crash dumps or logs. `gamemodels.py` output is game content. The one
   exception, decided by the owner, is `examples/river-village`: the handful of files that add our village.
   The owner has also allowed saved meshes that carry the game's vehicle models, and small numbers of game
   files our maps need, since they are useless without an owned copy. Never ship the game itself.
3. **Ask the owner before** installing quest changes, deleting anything, or launching the game on their
   machine if they have not already agreed.
4. **Stop only game processes you started**, by process id.
5. **Do not rely on a result you have not seen.** Each step below has a check. Run it.
6. Loading a save or entering a sector takes about **20 seconds**. Wait that long, look, then wait a
   little more only if needed.

For a new map from a layout file (geometry, lighting, walking grid in one command) start with `docs/KIT.md`.

## 1. State of the work

| Capability | State |
|---|---|
| Compile original geometry with the retail game's compiler | Proven |
| Original textures, light maps for day, night and lamps | Proven in game |
| Walking, height changes, ramps | Proven in game |
| Corner and doorway fast turns | Proven in game, shanty town and the kit's buildings |
| Enterable buildings, roof hiding | Proven in game |
| World map square, travel, enter screen with minimap and four entry points | Proven in game |
| Squad loads into the map and can move around it | Proven in game |
| Own town script object, registered at new game (`kit/quest.py`) | Proven in game |
| Character, conversation, quest, journal, enemies, reward | Proven in game, arrival to hand-in |
| Squad arrives at the chosen entry point | Proven in game |
| Leaving through an exit point | Proven in game |
| Six battle maps: compiled, installed, loaded in the level viewer (2026-12-25) | Proven in game |
| An ambush actually picking a kit battle map, and playing on it | Tested in the game (Coffee Terraces, the ravine) |
| Large battle maps played (Depot Nine 400 m, Harbour Seven 300 m, Ravine Road 200 m) | Proven in game |
| Long scripted story from New Game: timers, calls, hiring, hostile squads, delayed police, journal | Proven in game |
| Patrol route walked by spawned bandits (`PatrolPath` + `LocationInSector`) | Proven in game, village, via a test hook |
| Walkers from a new game (`patrols[].walkers`) | **Untested** (the same calls, attached as `LoadMe`) |
| Sector editor: open, move, add route, save, revert | Proven in the browser; one saved route walked in game |
| A save from before extra maps were added still loads and enters the town | Proven in game |
| Loading a save made before the town was installed | **Untested** |
| Loot, loading picture | **Not started** |

Section 11 is the open work.

For the map kit's own routes, read the matching guide in `docs/`: [AGENT-TOWN.md](docs/AGENT-TOWN.md) (town maps,
many at once), [AGENT-TEAM.md](docs/AGENT-TEAM.md) (subagent prompts and tools to install),
[AGENT-CHECKING.md](docs/AGENT-CHECKING.md) (testing in the game).

## 2. Requirements

| Item | Detail |
|---|---|
| OS | Windows |
| Game | 7.62 Hard Life. Developed against `HLA.exe` RU_1.11 build 285, 5,572,096 bytes, MD5 `8d93960120dfaf5624779da0141b013f` |
| Python | 3, 64-bit, standard library only |
| PowerShell | 7 (`pwsh`) |
| Quest tools (step 9 only) | [questkit](https://github.com/dbuffington3/762-Quest-Editor) and [Petra's E1PQuestTool](https://m-petra-fn.github.io/Petra-762-Modding-Docs/quest-decompiler/) |
| Research only | Ghidra and a JDK |

Set these once per PowerShell session; every command below uses them. Run commands from the repo root.

```powershell
$game = 'C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life'
```

**The repo path must not contain spaces** (the compiler is given paths unquoted).

Check the game build before using any memory address from appendix B:

```powershell
Get-FileHash "$game\HLA.exe" -Algorithm MD5
```

If it differs, the file formats and steps still apply; the addresses do not.

## 3. Back up

```powershell
python scripts\saves.py backup $game ..\backup-saves
```

```powershell
Copy-Item "$game\Autoexec", "$game\Config.e6c" ..\ -ErrorAction SilentlyContinue
```

```powershell
Copy-Item "$game\Data\HARDLIFE\Quests" ..\backup-quests -Recurse -ErrorAction SilentlyContinue
```

After **every** in-game test, close the game and restore:

```powershell
python scripts\saves.py restore $game ..\backup-saves
```

If the owner has played since the backup, restoring would overwrite their progress. Ask first.

## 4. The five pieces of a map

| # | Piece | Location under `<game>` | Failure if missing |
|---|---|---|---|
| 1 | `<Name>.azp`, `<Name>_geom.mesh`, `<Name>_phys.mesh` | `Data\Media.pack\` (and `Media.pack\` for the viewer) | "Sector package ... not found" |
| 2 | Textures `.dds` | `Data\Media\` | missing surfaces |
| 3 | `<Name>.ini` | `Data\WorldINI\Sectors\` | no square on the world map |
| 4 | `<Name>.ini.places` | same folder | crash on arrival: "Can't find exit places" |
| 5 | A quest-script object that registers the sector | quest module | map loads with **no squad and no HUD** |

Pieces 1 to 4 are new loose files. No shipped archive is modified.

## 5. Generate, compile and pack

One command does steps 5 to 7:

```powershell
pwsh -File build.ps1 -Game $game
```

It deletes `build\`, generates the source, compiles it (the game runs for about 20 s with no window you need
to touch) and packs it. **The game must be closed.**

Expected output, for the unchanged Shanty Town (the generator is deterministic, `SEED = 7`):

```
turn points: 6606, 38 of them with no way in
buildings: 100, doors: 260, cannot be entered: none
textures: 37, meshes: 2112, triangles: 150146
exited after 20s, exit=0
packed 17 files: COLLIDETRI, ... VERTEXPOOL
built: ...\build\pack
```

Checks: `cannot be entered: none`; the compiler line says `exited` with `exit=0`; nearly every walking
point of each level is "reachable from the plaza"; 17 files packed. Open `build\plan.png` and look at the layout.

### 5.1 The generator

```powershell
python scripts\shanty.py build\src build\textures build\plan.png
```

Always start from an empty source folder: leftover files once hid that the generator had stopped writing
`marks.cp`.

To make a different map, copy `shanty.py` and change:

| What | Where |
|---|---|
| World position of the centre and ground height | `CX, CZ, GROUND = -82, -98, -8.2` |
| Half size of the built area / of the ground | `HALF = 56`, `EDGE = 64` |
| Terraces, ditch, bridges | `T1, T2, DITCH`, `FLATS`, `BRIDGES` |
| Ramps and their construction | `RAMPS`, `STYLES` |
| Walking height at any point | `height(x, z)`; geometry, walking grid and places all read it |
| Buildings and clear areas | `layout`, `building`, `DISTRICTS`, `PLAZA`, `keep_clear` |
| Clutter, vehicles, stalls, fences | `dressing.py` |
| Textures | `textures()` (painted in code) |

`shanty_v1.py` is the first, sparser version, kept for comparison.

After changing ground code, look for see-through holes (expected: 0):

```powershell
python scripts\holes.py
```

After changing buildings, check the corner points:

```powershell
python scripts\corners.py build\src\marks.cp
```

(`corners.py` is written for the two-room outpost in `outpost.py`; for other layouts use the generator's
"turn points ... with no way in" line.)

### 5.2 Design rules learned in game

- Keep lines of sight short if the point is close-quarters fighting. The generator prints median and 90th
  percentile sight lengths.
- Every corner of more than about **80 degrees** must have a turn point. Doorways need two.
- Interiors must be drawn when seen from outside.
- Every wall connects to something; every object lines up with a wall or an axis.
- The ground under the town should be only slightly larger than the town.
- Vary ramps (steps, rough earth, mixed); not every level is reachable from everywhere.

## 6. Compile

```powershell
pwsh -File scripts\compile_level.ps1 -Game $game -Source build\src -Out build\out
```

It runs `HLA.exe -levelbuild <src>\ <out>\`.

- Both paths need the **trailing backslash**; some names are appended with no separator.
- The output folder must exist, or the compiler crashes.
- Errors are reported with file and line in `<game>\Log`; the script moves the log to `build\compile.log`.
- A missing or malformed file can make a parser loop and fill the log. The script stops at 3 MB or 90 s.
- A crash writes a minidump, moved to `build\crash.dmp`. See appendix D.

Output: `MeshBase.dat`, `PhysicsGeom\MeshBase.dat`, `Index.s3p`, `CollideTri`, `MARKS.CP`, `VertexPool`,
`VertexLight`, `TransparencyInfo`, `PhysMaterialsIDs`, `grass`, `LMPInfo`, `CompressLog`.

## 7. Pack

```powershell
python -I scripts\pack_level.py build\out build\pack\mapkit_shanty "$game\Data\Media.pack\Test_level.azp"
```

Arguments: compiler output folder, pack name without extension, a shipped level to borrow `DIM` and
`SOUNDMUSIC` from. Whether those two are required is untested.

The packer also:
- copies `PhysicsGeom\index.s3p` (read first by the level loader), `Torch.ini`, `Spots\Spots.dir`,
  `Minimap.tga` and `Minimap.ini`;
- marks see-through textures in `TransparencyInfo`. The compiler never does this for `SELF_ILLUMINATION`
  meshes, so leaves get solid white edges without it;
- compresses **every** entry. The game inflates all entries, so a stored one reads as empty
  ("Error parsing index.s3p: '' found, int expected");
- writes `_geom.mesh` (= `MeshBase.dat`) and `_phys.mesh` (= `PhysicsGeom\MeshBase.dat`).

## 8. Install the level and sector files

Close the game, then:

```powershell
python scripts\install_map.py install $game build --pos 429 315
```

`--pos` is the square's position on the world map. Choose free ground near where the test save's squad is.
The script writes pieces 1 to 4, records them in `<game>\mapkit_installed.json`, and refuses to overwrite
anything it did not install. Remove them with:

```powershell
python scripts\install_map.py uninstall $game
```

If files from an earlier manual install are present, the script lists them and stops. Ask the owner before
removing them.

### 8.1 Check the level alone (no save needed)

```powershell
pwsh -File scripts\view_level.ps1 -Game $game -Level mapkit_shanty -Keep
```

Runs `HLA.exe -levelview`. The map should render within seconds and the camera should move (right mouse
button held plus mouse, WASD). No squad appears in the viewer, so walking and fast turns cannot be tested
there. Close it when done.

### 8.2 The sector files

`Shanty.ini` (cp1251, CRLF):

```
Sector
Name "Shanty Town"
Pack "mapkit_shanty"
Desc "A crowded shanty town on three levels. Close quarters."
Pos 429 315
Visible 1
```

`Shanty.ini.places`: one `Place`, `ExitPlace` and `CarPlace` per side (values: `x height z`):

```
Place  "entry"-82 -8.2 -158
Radius  2
LookAt  -82 -8.2 -98
ExitPlace  -82 -8.2 -158
Radius  3
CarPlace  -74 -8.2 -158
Radius  3
LookAt  -66 -8.2 -158
END
```

- **The file must end with `END` and two spaces.** Without it the game loops forever loading the world map.
- At least one `ExitPlace` is required.
- Other types the parser reads: `DefendPlace`, `GuardPlace`, `SniperPlace`, `CommanderPlace`,
  `MachinegunnerPlace`, `SkirmishPlace`.
- Shipped exit places sit 0.15 to 0.5 above the ground; ours are at ground height. Raising them is an
  untried idea for the arrival problem.

## 9. Register the sector in the quest script

**Why:** the engine never places characters itself. Each sector has a script object. `RegisterMe(ini)`
creates the sector in the engine and subscribes to `"Loaded Sector <name>"`; its `LoadMe` then places the
squad, guards, civilians and patrols. A sector with no script object loads empty, without a HUD.

### 9.1 Test method (works on an existing save; borrows the Secret Sector)

**Ask the owner first.** It modifies quest files, breaks the Secret Sector quest, and persists in any save
made afterwards.

`questfix\mapkit-shanty.e1plus` appends to HardLife phrase 4156 (`StdSector::LoadMe`):

```
phrase_append 4156 {
    if (Object[596:SecretSector].Registered == 0) {
        Object[596:SecretSector].RegisterMe("Shanty.ini");
        Object[596:SecretSector].Show();
    };
}
```

1. Set up questkit (`python qk.py setup`, then `python qk.py build`).
2. Read `<game>\Data\HARDLIFE\Quests\questkit_installed.json`. If it exists, fixes are already installed:
   find out which, and include them in the build list so they are not lost.
3. While still in this repo's root, record where the fix is, then go to the questkit folder:

```powershell
$env:MAPKIT_FIX = (Resolve-Path questfix\mapkit-shanty.e1plus).Path
```

4. From the questkit folder (drop the blast fix if not installed):

```powershell
python -c "import qkfix,qkinstall; r=qkfix.build_fixes(files=['fixes/blasts-only-at-base.e1plus', __import__('os').environ['MAPKIT_FIX']]); print(r); assert r['built']; qkinstall.install('HardLife', r['output'])"
```

Expected: `changed_phrases` contains 4156, `warnings` is empty, `built` is true.

Do **not** use `python qk.py install` without checking `fixes\`: it builds every file there.

To undo: rebuild and install with only the owner's own fixes, or `python qk.py uninstall` to remove all of
questkit's quest files. Confirm by comparing with `..\backup-quests`.

### 9.2 Releasable method

`kit/quest.py` adds the town's own script object (and characters, quests and enemies) and registers it
in the script's start-up code, so it needs a **new game** and borrows nothing. Follow
[docs/PIPELINE.md](docs/PIPELINE.md). Prefer it to 9.1.

### 9.3 What does not work: editing a save

`scripts\addsector.py` writes a sector into a copy of a save. The town appears on the world map and loads,
but **nobody is placed in it**. It is kept because it documents the save format (appendix C).

## 10. Test in game

Use an existing save on the world map, copied under a new, free name.

1. Start the game, load the save. The world map must appear (a hang means a bad `.places` file).
2. With the test method: click **Enter Sector** where the squad is, then **Enter**. Wait about 20 s. Leave
   the sector. This runs `LoadMe` and registers the town.
3. Check registration (needs the game's process id):

```powershell
python scripts\sectors.py (Get-Process HLA).Id shanty
```

4. A new square appears at your `--pos`. Click it, unpause, wait for the squad to arrive.
5. The enter screen shows the minimap and four entry squares. Drag the squad to one. Note which. Click **Enter**.
6. Check: portraits, inventory and minimap are visible; the squad is at the chosen entry.
7. Pause at once, then read positions:

```powershell
python scripts\whoiswhere.py "$game\HLA.exe" (Get-Process HLA).Id | Select-String 'Ivanov|Hawk|Earp'
```

Columns are address, x, height, z, active, name. Use the squad members' names in your save.

8. Walk up each ramp. Go through doors. Fast turn: hold left **Alt** and click in a doorway or just round a
   corner. With Alt held, a red running figure with an arrow means a turn is possible; a red no-entry sign
   means not.
9. Press **Leave Sector**.
10. Close the game and restore saves (section 3).

### 10.1 Driving the game from an agent

- Controls: right mouse drag rotates the camera, WASD moves it, Del and Insert slice the floors of
  multi-storey buildings, Escape opens the menu. A walk order shows a time over the portraits; the **Cancel**
  button stops it.
- Clicking through a roof does nothing unless there is a walking path to the spot. That is normal.
- A synthetic Alt-click is usually too quick to register. `scripts\altclick.py <pid> <x> <y>` holds a real
  scan-code Alt; `scripts\altsweep.py <pid> <out.png> <x0> <y0> <x1> <y1> <columns> <rows>` records the cursor
  over a grid. Both use a 1456x819 coordinate frame and are not fully repeatable. Asking the owner to try a
  turn is often faster.

## 11. Open work, in order

1. **A battle map in a fight**: new game with the maps installed, finish the first battle, travel until a
   patrol catches the squad. To force a kit map, untick every map of the game's in the editor. Check where the
   squad and enemies appear, and that walkers walk.
2. **Old saves**: load one made before the install and see what breaks.
3. **Arrival point.** Pause immediately on entry and read positions. Compare with the chosen `ExitPlace`.
   Leads: exit places at exact ground height (try +0.3); how the entry screen records members on exit places
   (`0x5203e0`); how `"exit place"` is resolved (`0x69fdd0`).
4. **Leaving** through an exit point.
5. Fast turns on the kit's buildings; loot; loading-screen pictures.

## 12. Sharing a map

After the two installs, from the repo root:

    python kit/export.py layouts/<map>.json --game "<game>" --out examples/<map> --questkit <762-Quest-Editor folder>

It writes `game/` (files laid out from the game's root), one zip of the same, and the added script lines. It
refuses files changed since the install, or naming this computer's user. Write `examples/<map>/README.md` by
hand (copy River Village's): back up `Data\HARDLIFE\Quests`, extract the zip, start a new game. The quest
files **replace** the folder's: they are the game's module plus this map, not merged with other mods.
Ask the owner before committing an example (rule 2) and again before pushing.

## 13. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Game hangs loading the world map | `.places` has no `END  ` |
| `make_map.py` sits in the light map step for many minutes | one object has more faces than a 512 page holds; `build.py` now cuts merged objects at 6000 and `lightmap.py` raises |
| A script change (walkers, a new map) does nothing in a save | methods and sectors are attached when a new game starts |
| No square on the world map | sector files missing or not registered; with save editing, missing `SECTORS\<id>.SAV` |
| Square appears once, then vanishes | save archive header's entry count not updated |
| Crash on arrival | no `ExitPlace` |
| Map loads, no squad, no HUD | no script object (section 9) |
| "failed to load minimap" | no `MINIMAP.TGA` in the pack |
| "Sector package ... not found" | level files missing from `Data\Media.pack` |
| Black after the first camera move | no `LEVELCAMPHYS` box, or it does not enclose the level |
| Portrait double-click and the "heard a noise" icon do not move the camera | the camera box is the farthest thing from the world's zero, so the game's rays stop short of its wall; add the grid speck (below) |
| Nobody can walk | no `marks.cp` points at the ground's height (keep ground near -8.2) |
| Squad far off the new geometry after redirecting a sector | saves keep world positions; see `testsave.py` |
| Cannot lean at a corner | no turn point, or it has no link ("no way in") |
| Turn starts too far from the door frame | point must be 0.14 off the face, 0.02 short of the edge |
| False turn points along a straight wall | slivers in the ground or wall geometry |
| Parts of buildings invisible from outside | tagged `Building n INNER` |
| White edges on leaves | pack with `pack_level.py` |
| Compiler loops, huge log | missing or malformed source file |
| Compiler crash dump | output folder missing, or wrong link group count in `marks.cp` |
| Crash on arriving at night only | a `moon*.blend` light map with a header; only `sun*.blend` starts `FF 7C FF 7C` (docs/LIGHTING.md) |
| Game vanishes with no message, no dump | run `python scripts\crashcatch.py <pid> crash.log`, repeat the step, read the address and stack |
| `-test` exits at once | it is not a test mode for maps; `-editor` is the inventory editor. Use `-levelview` |

---

## Appendix A. Source formats

Full notes with how each was established: `docs\FORMATS.md`.

Text: whitespace separates tokens, `//` and `/* */` are comments, `=` counts as whitespace in `index.s3p`,
strings are double-quoted, encoding cp1251, CRLF. The world is left-handed, **Y up**.

| File | Needed | Content |
|---|---|---|
| `index.s3p` | yes | `Version 3`, record count, records |
| `<name>.mesh` | yes | text DirectX `.x`, one top-level `Mesh`, **no `Frame`** |
| `PhysicsGeom\index.s3p` + meshes | yes | collision geometry, same grammar |
| `LevelBuild.cfg` | yes | `ProcessSamples` and 16 flags |
| `Torch.ini` | yes | `ALIF 2`, `Count n`, lights |
| `grass` | yes | `Grass` ... `EndGrass` |
| `Spots\Spots.dir` | yes | ground decals, ends `END` |
| `VirtualTris` | yes | ends `END` |
| `StairEdges` | optional | ends `END` |
| `LMInfo` | yes, may be blank | light-map remap |
| `LMPInfo` | yes, may be empty | binary light-map data |
| `marks.cp` | yes | walking and cover points |

A record:

```
[comp <building> level <floor>] [Building <id> [INNER] [PORTAL]]
[SHARED] [DOOR] [WINDOW] [SELF_ILLUMINATION] [SWITCH x y z]...
[GROUND] [CAMPHYS] [LEVELCAMPHYS] [PASSABLE] [NOPHYS] [VIRTUAL] [NOCP] [ALWAYS_VISIBLE]
[TREE|GRASS] [ONEBIT] [VBACK] [FAR_VBACK] [LOD <distance>] [THROW "name"]
[DO <action> ...] [DESTRUCTIBLE <name> Transforms <n> <n 4x4 matrices>]
[HasAnimation | AnimatedMesh <n>]
<mesh file> [<mesh file> ...]
[Transparent <n> { "texture" GRADIENT | OP <x> | "texture" "opacity" }]
[ForceTransparent] [AlwaysLast] [Ladder | Stair | VerticalStair]
"EO<number><name>" coord=<x> <y> <z>
[ZBias <n>]
```

`GroupStart` / `GroupEnd` nest buildings and their floors. Shipped levels keep their compiled `index.s3p`
in nearly this grammar, so any `Data\Media.pack\*.azp` is a source of real examples.

The camera box, in `PhysicsGeom\index.s3p` only: `CAMPHYS LEVELCAMPHYS NOCP m<n>.mesh "EO<n>CamBox" coord=0.0 0.0 0.0`,
a closed box with inward faces. The engine casts six rays and needs each to hit it.

**The grid speck (required with the box).** The game sizes its collision grid from the farthest vertex from the
world's zero (x or z) and cuts every ray off at 99% of that. If the box wall is that farthest vertex, no ray can
reach it, the game decides every camera spot is outside the level, and jumping to a character or a noise does
nothing. Add one tiny `NOCP` triangle in `PhysicsGeom` about 4% beyond the box's farthest wall
(`grid_marker` in `kit/build.py`). Confirmed in the game on 2026-12-26.

Light: `Omni <x> <y> <z>  Range 14.0  Color 65021 65535 29812  Intensity 1.5`. `Spot`, `Direct`, `Torch`
also exist (untested).

**Textures:** uncompressed 32-bit DDS with mipmaps. A mesh names `<name>.tga`; the compiled level stores
`MEDIA\<NAME>.DDS`. The part before `@` selects the physical material.

**Minimap:** 512x512, uncompressed 24-bit TGA, BGR, bottom row first, north up, x to the right.
`Minimap.ini`: `Move <centre x> <centre z>` then `Size <width> <depth>`. Without it the game assumes
300x300 at the origin.

### marks.cp (source, little-endian)

```
float -1.0
int   pointCount
per point:
  float pos[3], normalA[3], normalB[3]
  int   building            0 outdoors, else the Building number
  int   name                -1 = none; otherwise a length followed by that many bytes
  byte  flags[4]
int   groupCount            a wrong value crashes the compiler
per group:
  int point, int neighbourCount
  per neighbour: int point, byte named, int blockers (pairs of ints), int visibilityRecords (3 floats each), byte flag
```

Flags: `01 00 01 00` plain walking point in the open; `01 01 01 01` cover / turn point against a wall.
For a turn point, `normalA` points away from the wall and `normalB` along the wall towards the edge one
leans out from. Characters walk only along links; long moves use this graph.

The compiled `MARKS.CP` differs: per point `pos, n1, n2, bool safe, bool physSafe, short building`, a list
ending `EndCPList`, and a parent. Shipped links have no "named" byte; output from this compiler does.
Read one with `python scripts\cpfile.py <level.azp>`.

### The .azp archive

`'AZP' u8 version(1) | u32 data_start | u32 6 | u32 count | encrypted directory | data`.
Entry: `u32 name_len | name | u32 offset | u32 stored | u32 size`. See `scripts\azp.py`.

## Appendix B. Engine facts (build 285 only)

| Address | What |
|---|---|
| `0x00de1668` | pointer to the world object |
| world `+0x91028` / `+0x9102c` / `+0x91030` / `+0x91034` | active sector / sector list head / count / next id |
| `0x6d16b0` | `DoLevelBuild` |
| `0x6f0c10` | change active sector |
| `0x69b8f0` / `0x69bfa0` | load world / register sector |
| `0x69f700` | places file parser |
| `0x6a3b60` | sector activation |
| `0x6a4fe0` | sector data load from a save |
| `0x6a2830` | player squad enters sector (stores position and id only) |
| `0x51d2b0` / `0x5203e0` | enter screen set-up / its Enter button |
| `0x6bee40` | quest script "load character" command dispatcher |
| `0x69ec30`, `0x69ec60` | place a character in a sector for the script |
| `0x69f5e0` / `0x69fdd0` | enter the sector / put at the named place type |
| `0x56f4c0` / `0x570970` | character enters sector / activates |

Sector object (0x14c bytes): id `+0`, x `+8`, y `+0xc`, radius `+0x10`, ini path `+0x14`, name `+0x64`,
pack path `+0xcc`, hidden `+0xc0`, visited `+0xc1`, visible `+0x108`, places list `+0x138` (place type at
`+0x10`, 1 = exit). Character: position `+0x48`, name pointer `+0x410`.

Entering Forest Camp placed 36 characters through `0x69f5e0`; entering the script-less town placed none.
That is the evidence for section 9.

## Appendix C. Saves

A save is an `.azp`. `MAIN.SAV` is text. Its `GlobalWorld` block holds `NextSectorID`, `SectorsCount` and one
record per sector. Characters are `GUMID n "model"0 0 x y z ...`: they keep their **world positions**, so
pointing an existing sector at new geometry does not move them.

Every sector needs a state entry `SECTORS\<id>.SAV` (154 bytes when never visited). Without it the loader
frees the sector object while loading. The archive header's data offset (bytes 4 to 8) and entry count
(bytes 12 to 16) must be updated when entries are added; extra entries are ignored.

`QUESTS.E1P` in a save holds variables, objects and scheduled events, **not** script code, so script changes
reach existing saves the next time that step runs.

## Appendix D. Scripts

Kit (current):

| Script | Purpose |
|---|---|
| `kit\make_map.py` | layout file to level, lit and packed; install, remove, view |
| `kit\quest.py` | town script, characters, quests, enemies, battle maps; install, remove |
| `kit\editor.py`, `editor.html` | browser editor for positions, patrol routes and the battle map list ([docs/EDITOR.md](docs/EDITOR.md)) |
| `kit\places.py` | read and rewrite `.ini.places`, leaving untouched blocks byte for byte |
| `kit\battlelist.py` | the loose `RandPatterns.ini`: kit maps added, game maps switched off |
| `kit\mapview.py` | top-down picture, walking points and surface heights of a compiled level |
| `kit\export.py` | package an installed map for other players (section 12) |
| `kit\build.py`, `assets.py`, `geom.py`, `terrain.py`, `walk.py`, `xmesh.py` | parts of `make_map.py` |
| `kit\lightmap.py`, `bake.py` | light-map layout and baking |
| `kit\preview.py` | contact sheet of the assets |
| `study\measure.py`, `summarise.py` | measure shipped maps (docs/STYLE.md) |

Older pipeline:

| Script | Purpose |
|---|---|
| `build.ps1` | generate, compile, pack |
| `scripts\shanty.py`, `dressing.py`, `outpost.py` | the generators (all original content) |
| `scripts\autocorners.py` | turn points from triangles |
| `scripts\compile_level.ps1` | run the game's compiler safely |
| `scripts\pack_level.py`, `azp.py` | pack a level |
| `scripts\install_map.py`, `saves.py` | install and undo; protect saves |
| `scripts\view_level.ps1` | level viewer |

Other experiments:

| Script | Purpose |
|---|---|
| `make_test_level.py` | flat test floor, optional buildings. `<src> [texture] [size] [height] [cx cz] [shipped level] [building level]` |
| `gamemodels.py` | copy objects and walking points out of a shipped level. **Local use only** |
| `maps.py`, `xmodel.py`, `textdoc.py`, `vfs.py`, `images.py` | readers for game data used by the above |
| `addsector.py`, `testsave.py`, `azp_read.py`, `azp_write.py` | edit copies of saves |

To try geometry without a world map square, add `SectorToLoad <pack name>` to `<game>\Autoexec`, load a
save and enter any sector. Remove the line afterwards and **do not save** while redirected.

Inspecting a running game (read-only unless noted; build 285):

| Script | Purpose |
|---|---|
| `whoiswhere.py <exe> <pid>` | every character and position (uses `rtti.py`) |
| `sectors.py <pid> [filter]` | world map sector list |
| `memfind.py <pid> <text>...` | find text in memory |
| `peek.py <pid>`, `cam.py <pid>` | visibility grid and camera |
| `readpos.py <pid> <name>` / `diff` | find a position by comparing two readings |
| `calltrace.py`, `sectrace.py` | **attach a debugger** and log calls. The game pauses at breakpoints; let them finish |
| `crashcatch.py <pid> <log> [seconds]` | **attach a debugger** and record why the game dies |

Static analysis and crashes:

| Tool | Purpose |
|---|---|
| `rtti.py <exe> <Class>` | vtable addresses |
| `xref.py <exe> "<string>"` | code referencing a string |
| `find_callers.py <exe> 0xADDR` | direct callers of a function |
| `cprules.py`, `cpfile.py`, `dumpidx.py <azp> <ENTRY>` | study shipped levels |
| `dumpstack.py`, `stack2.py <dump>` | name a crash. Needs a symbol map at `..\symbols\retail_symbols.json`, built from a developer executable and its PDB; not included |
| `ghidra\*.java` | headless scripts: `DecompileAt <outdir> 0xADDR@Label`, `Decompile <outdir> <regexfile>`, `ListFuncs`, `XrefStr <text> <outdir>`, `VTable`, `SymInfo`, `Asm`, `DumpStr` |

Headless Ghidra, on your own imported and analysed project (the output folder must exist):

```powershell
analyzeHeadless.bat <project dir> <project> -process -noanalysis -readOnly -scriptPath <repo>\ghidra -postScript DecompileAt.java <outdir> 0x69f700@Places
```

## Related

[svenvvv/io_scene_762level](https://github.com/svenvvv/io_scene_762level): a Blender add-on that exports level
sources. Read for reference only; not used or tested here.

## Lua and registering maps on an existing save (2026-12-26)

Static reading of `HLA.exe` (Ghidra) plus four runs on a copy of an old save:

- The game runs the Lua of the active mod's `HARDLIFE\lua\main.lua` (on the test machine, a mod's, not `Data\`).
- The script functions are in the Lua table `UserFuncs` (`UserFuncs.LoadGlobalMonster(ini, place)`).
- The plain globals `RegisterSector`, `ForceLoadSector`, `CreatePlayerPatrol`, `CreateGlobalMonster` and
  `LoadGlobalMonster` are a second set (`LuaOnline_*`). `RegisterSector` worked: the map appeared on the world map
  and could be entered. The global `LoadGlobalMonster` returned nothing and placed nobody.
- `UserFuncs.LoadGlobalMonster("ActorsINI\\player.ini", "exit place")` (the folder prefix is required; -1 means not
  found) moved all three squad members into the village, active. **No squad interface appeared**, so the map could
  not be played.
- A map registered this way stays in a save made afterwards. **Not known:** what brings up the interface.
- Why (static reading, inferred): `SectorData::LoadSector` (retail 0x6a5460) throws the immediate event
  `Loaded sector <name>` early, where the quest script places the squad, and only afterwards picks the selected
  merc, calls `ChangeHUD(hsMain)`, aims the camera and queues `Sector loaded`. Immediate events go only to the
  quest script, so Lua places the squad after that setup. Tried 2026-12-26: save and reload inside
  the sector keeps the map and the squad (active), but still no interface; HUD state 2, no merc selected.
  So timing alone is not shown to be the cause. Untried: clicking a merc in the world to select them.

## Battle maps: two naming rules the game enforces (found 2026-12-26)

- `RandPatterns.ini` names must be upper case: the search in the sector's pack path is case-sensitive.
- The sector's settings file name must contain `Random` (`DecideOnRandomSector`, 0x69a810), so a battle map is
  `Random_<name>.ini` / `.ini.places`.  The level itself keeps its own name.
- Either mistake gives `Random_01` ("Jungle Road") every time.  The game's log then says
  `Failed to DecideOnRandomSector` (second rule).  The name is stored in the save, so a rename needs a new game.
- **Tested 2026-12-26:** with both rules met, an ambush loaded Coffee Terraces (`mk_terraces`).
