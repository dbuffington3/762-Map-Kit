# Agent instructions: new maps for 7.62 Hard Life

You are working on new, enterable maps (the game calls them sectors). The kit in `kit/` takes a layout file and
produces the level, the town's script, characters, quests and enemies. This file holds the rules, the order of
work and the facts about the game that apply to any route. Most mistakes here fail silently or hang the game, so
run the checks.

## 0. Rules

1. **Back up before changing anything** in the game folder or the save folder (section 4). Never overwrite a
   save slot without checking the name is free. Entering a sector autosaves over an existing `Auto` slot.
2. **Never commit game content.** Nothing copied from the game goes into the repo: levels, meshes, textures,
   saves, quest files, decompiled code, crash dumps or logs. `gamemodels.py` output is game content. The
   exceptions are the owner's decisions: `examples/river-village` (the files that add our village), saved
   meshes that carry the game's vehicle models, and small numbers of game files our maps need, since they are
   useless without an owned copy. Never ship the game itself, and nothing converted from Brigade E5.
3. **The repo holds tools and story-free maps.** No story text or names from a private campaign.
4. **Ask the owner before** installing quest changes, deleting anything, committing an example, pushing, or
   launching the game on their machine, if they have not already agreed.
5. **Stop only game processes you started**, by process id.
6. **Do not rely on a result you have not seen.** A build that compiles has not been played: say which parts you
   only checked offline.
7. Loading a save or entering a sector takes about **20 seconds**. Wait that long, look, then wait a little more
   only if needed.

## 1. Start here

| Task | Read |
|---|---|
| Make a map from a description | [docs/AGENT-MAPS.md](docs/AGENT-MAPS.md) |
| Layout keys and how the level is built | [docs/KIT.md](docs/KIT.md) (`layouts/village.json` is the worked example) |
| Town maps from street plans, many maps at once | [docs/AGENT-TOWN.md](docs/AGENT-TOWN.md), [docs/URBAN.md](docs/URBAN.md) |
| Make it look and play well | [docs/AGENT-DESIGN.md](docs/AGENT-DESIGN.md) |
| Town script, characters, quests, battle maps | [docs/PIPELINE.md](docs/PIPELINE.md) |
| People, dialogue, fights | [docs/AGENT-STORY.md](docs/AGENT-STORY.md) |
| Scripted events, timers, New Game, Lua | [docs/AGENT-SCRIPTS.md](docs/AGENT-SCRIPTS.md) |
| What can be done on a loaded map, by script and by Lua | [docs/CAPABILITIES.md](docs/CAPABILITIES.md) |
| Questions modders have asked, and what is still open | [docs/QUESTIONS.md](docs/QUESTIONS.md) |
| Offline checks, testing in the game, packaging | [docs/AGENT-CHECKING.md](docs/AGENT-CHECKING.md) |
| Splitting the work among subagents, tools to install | [docs/AGENT-TEAM.md](docs/AGENT-TEAM.md) |

The usual order, from the repo root:

```powershell
python kit\settings.py --game "<game folder>" --work C:\mapkit-work --questkit <762-Quest-Editor folder>   # once
python kit\make_map.py <layout.json> --install                 # level, light, textures, world-map square
python kit\quest.py <every layout you want installed> --install   # town script, characters, quests, enemies
```

Then start a **new game**. Use `kit\urban_make_map.py` in place of `make_map.py` for layouts that use the urban
prefabs. `make_map.py <layout> --view` opens the level viewer, `--remove` takes the level out again, and
`quest.py <layouts> --remove` takes out the quest script and characters (and with them **all** of questkit's quest
files, your own fixes included).

Keep your own layouts and stories in your own folder; every kit command takes a path.

## 2. What is proven

Seen working in the game:

- The retail game's compiler builds the kit's geometry; the kit's own light maps for day, night and lamps.
- Walking, height changes, ramps, fast turns, enterable buildings and roof hiding.
- The squad arrives at the chosen entry point; leaving by an exit works.
- A town's own script object registered at New Game; a village quest from start to reward; a long scripted story
  with timers, calls, hiring, hostile squads, delayed police and journal.
- New Game on a kit town; a replacement world map ([docs/WORLDMAP.md](docs/WORLDMAP.md)); an ambush picking a
  kit town map while travelling.
- A save made before extra maps were installed still loads and enters the town.

Not proven: most of the town maps in `layouts/` have never been loaded in the game. Also untested: walkers from a
new game (`patrols[].walkers`), a mesh edited in Blender, loot on maps, loading-screen pictures, faction uniforms.

Known faults:

- The screen can stay in battle mode with no hostile left; a friendly person loaded in mid-fight can come in
  hostile; destroyed objects leave their shadow; the log shows a `_GetSaveData` script error on save (the save
  still loads).
- Some town maps with cliffs or water keep unreachable points or corners without a turn point.
- `mk_garages` does not build: too many surfaces for the 24 light-map pages.

## 3. Requirements

| Item | Detail |
|---|---|
| OS | Windows |
| Game | 7.62 Hard Life. Developed against `HLA.exe` RU_1.11 build 285, 5,572,096 bytes, MD5 `8d93960120dfaf5624779da0141b013f` |
| Python | 3, 64-bit. `kit\characters*.py` also need numpy and Pillow; the urban textures need numpy |
| PowerShell | 7 (`pwsh`); Windows PowerShell 5 is not enough |
| Blender | for the light bake; found under `C:\Program Files\Blender Foundation`, or set `BLENDER` |
| Quest tools | [762-Quest-Editor](https://github.com/dbuffington3/762-Quest-Editor) (questkit) and [Petra's E1PQuestTool](https://m-petra-fn.github.io/Petra-762-Modding-Docs/quest-decompiler/) |
| Research only | Ghidra and a JDK |

Folders are taken from the command line, then the `MAPKIT_GAME`, `MAPKIT_WORK`, `MAPKIT_QUESTKIT` variables, then
`mapkit.ini` (`kit\settings.py` writes it; `mapkit.example.ini` shows it). `kit\build_all.py` and
`kit\rebuild_all.py` need `--game` and `--work` on the command line. **The work folder must not contain spaces**
(the compiler is given paths unquoted), and its `src`, `out` and `pack` subfolders are deleted on every build.

Addresses in appendix B hold for the build above only; check with `Get-FileHash "<game>\HLA.exe" -Algorithm MD5`.
If it differs, the formats and steps should still apply; the addresses do not.

## 4. Back up

```powershell
python scripts\saves.py backup <game> <new backup folder>
Copy-Item "<game>\Data\HARDLIFE\Quests" <backup folder for quests> -Recurse
Copy-Item "<game>\Autoexec", "<game>\Config.e6c" <somewhere safe> -ErrorAction SilentlyContinue
```

After a test, close the game and run `python scripts\saves.py restore <game> <backup folder>`. If the owner has
played since the backup, restoring would overwrite their progress: ask first.

## 5. The five pieces of a map

| # | Piece | Location under `<game>` | Failure if missing |
|---|---|---|---|
| 1 | `<name>.azp`, `<name>_geom.mesh`, `<name>_phys.mesh` | `Data\Media.pack\` (and `Media.pack\` for the viewer) | "Sector package ... not found" |
| 2 | Its own textures (ground blend and the like) | `Data\Media\` | missing surfaces |
| 3 | `<name>.ini` | `Data\WorldINI\Sectors\` | no square on the world map |
| 4 | `<name>.ini.places` | same folder | crash on arrival: "Can't find exit places" |
| 5 | A quest-script object that registers the sector | quest module | map loads with **no squad and no HUD** |

`make_map.py --install` writes 1 to 4 and `quest.py --install` writes 5. All are new loose files apart from the
quest module, which is replaced; no shipped archive is modified. The kit records what it wrote in
`<game>\mapkit_*.json` and refuses to overwrite anything it did not put there.

## 6. The level compiler

The compiler is inside the game: `HLA.exe -levelbuild <src>\ <out>\`. `make_map.py` runs it through
`scripts\compile_level.ps1`, which stops it on a timeout (90 s by default; the kit allows 5400 s), a log over 3 MB
or a crash dump.

- Both paths need the **trailing backslash**; some names are appended with no separator.
- The output folder must exist, or the compiler crashes.
- Errors are reported with file and line in `<game>\Log`; the script moves the log to `compile.log` beside the
  output folder, and a minidump to `crash.dmp`.
- A missing or malformed file can make a parser loop and fill the log.
- The game must be closed. Only one compile or install at a time (`make_map.py` takes a lock).

Source files and grammar: [docs/FORMATS.md](docs/FORMATS.md).

## 7. Packing

`scripts\pack_level.py <out> <name without extension> <a shipped .azp>` (the kit passes `Test_level.azp`):

- borrows `DIM` and `SOUNDMUSIC` from the shipped level (whether they are required is untested);
- adds `PhysicsGeom\index.s3p` (read first by the level loader), `Torch.ini`, `Spots\Spots.dir`, `Minimap.tga`,
  `Minimap.ini` and `*.GROUND` from the source folder, which it expects beside `<out>` as `src`;
- marks see-through textures in `TransparencyInfo`. The compiler never does this for `SELF_ILLUMINATION` meshes,
  so leaves get solid white edges without it;
- compresses **every** entry. The game inflates all entries, so a stored one reads as empty
  ("Error parsing index.s3p: '' found, int expected");
- writes `_geom.mesh` (= `MeshBase.dat`) and `_phys.mesh` (= `PhysicsGeom\MeshBase.dat`).

## 8. The sector files

`<name>.ini` (cp1251, CRLF):

```
Sector
Name "Title"
Pack "<level name>"
Desc "Text shown on the world map."
Pos 429 315
Visible 1
```

`<name>.ini.places`: blocks with `x height z`:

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
- Other types: `DefendPlace`, `GuardPlace`, `SniperPlace`, `CommanderPlace`, `MachinegunnerPlace`,
  `SkirmishPlace`, and `PatrolPath` (see FORMATS.md).
- A positions file saved by the sector editor (`<layout>.places`) replaces the generated one at install. Delete
  it after moving things in the layout.

A **battle map** (used when a patrol catches the squad) has `Pos Random`, `Visible 0`, and two naming rules the
game enforces:

- names in `RandPatterns.ini` must be upper case (the search in the sector's pack path is case-sensitive);
- the sector's settings file name must contain `Random` (`Random_<name>.ini`); the level keeps its own name.

Either mistake gives "Jungle Road" every time, and for the second rule the log says
`Failed to DecideOnRandomSector`. The name is stored in saves, so a rename needs a new game. The kit does both;
details in [PIPELINE.md](docs/PIPELINE.md#maps-that-are-not-on-the-world-map).

No installed map name may contain another: the game matches part of a name.

## 9. A map needs a script object

The engine never places characters itself. Each sector has a script object. `RegisterMe(ini)` creates the sector
in the engine and subscribes to `"Loaded Sector <name>"`; its `LoadMe` then places the squad, guards, civilians
and patrols. A sector with no script object loads empty, without a HUD.

`kit/quest.py` adds the object (and characters, quests and enemies) and registers it in the script's start-up
code, so it needs a **new game**. It rebuilds the whole module: name **every** installed map each time (`--drop`
to leave one out deliberately), and pass your own quest fixes with `--fix` (repeatable) or they are dropped.

Editing a save instead does not work: `scripts\addsector.py` puts a sector on the world map of a copy of a save
and it loads, but nobody is placed in it.

## 10. Testing and driving the game

Follow [AGENT-CHECKING.md](docs/AGENT-CHECKING.md). Facts for an agent at the keyboard:

- Level viewer (`make_map.py <layout> --view`): the real engine, no squad, so walking and turns cannot be tested
  there. Move the camera with the mouse.
- In a game: right mouse drag rotates the camera, WASD moves it, Del and Insert slice the floors of multi-storey
  buildings, Escape opens the menu. A walk order shows a time over the portraits; **Cancel** stops it.
- Clicking through a roof does nothing unless there is a walking path to the spot. That is normal.
- Fast turn: hold left **Alt** and click in a doorway or just round a corner. A red running figure with an arrow
  means a turn is possible; a red no-entry sign means not.
- A synthetic Alt-click is usually too quick to register. `scripts\altclick.py <pid> <x> <y>` holds a real
  scan-code Alt; `scripts\altsweep.py <pid> <out.png> <x0> <y0> <x1> <y1> <columns> <rows>` records the cursor
  over a grid. Both use a 1456x819 coordinate frame and are not fully repeatable. Asking the owner to try a turn
  is often faster.
- Read positions in a running game with `python scripts\whoiswhere.py "<game>\HLA.exe" <pid>` (address, x,
  height, z, active, name), and the world-map sectors with `python scripts\sectors.py <pid> [filter]`.
- To try geometry without a world-map square, add `SectorToLoad <pack name>` to `<game>\Autoexec`, load a save and
  enter any sector. Remove the line afterwards and **do not save** while redirected. Saves keep world positions,
  so the squad may stand far from the new geometry (`scripts\testsave.py` moves it in a copy of a save, using
  shanty test squad names).

## 11. Saves

A save is an `.azp`. `MAIN.SAV` is text. Its `GlobalWorld` block holds `NextSectorID`, `SectorsCount` and one
record per sector. Characters are `GUMID n "model"0 0 x y z ...`: they keep their **world positions**, so pointing
an existing sector at new geometry does not move them.

Every sector needs a state entry `SECTORS\<id>.SAV` (154 bytes when never visited). Without it the loader frees
the sector object while loading. The archive header's data offset (bytes 4 to 8) and entry count (bytes 12 to 16)
must be updated when entries are added; extra entries are ignored.

`QUESTS.E1P` in a save holds variables, objects and scheduled events, **not** script code, so a changed step takes
effect in an existing save the next time it runs. New objects and start-up registrations need a new game.

## 12. Sharing a map

The layout (with its story file and `.places`) is the best thing to share: it holds no game files. For a drop-in
zip, after both installs:

```powershell
python kit\export.py <layout.json> --out <folder>
```

It writes the installed files under `<folder>\game`, one zip of them and, with a questkit folder set, the added
script lines. It refuses files changed since the install, or naming this computer's user. The quest files are the
game's **whole** module: they replace the player's and are not merged with other mods. To share a town that has a
private story, blank it first with `kit\blank_layout.py` ([AGENT-TOWN.md](docs/AGENT-TOWN.md)). See rules 2 to 4
before committing anything.

## 13. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Game hangs loading the world map | `.places` has no `END  ` |
| `make_map.py` fails in the light-map step | one object has more faces than a 512 page holds, or the map has too many surfaces for the pages; use fewer trees, plants or props |
| A script change (walkers, a new map) does nothing in a save | objects and sectors are attached when a new game starts |
| No square on the world map | sector files missing or not registered; with save editing, missing `SECTORS\<id>.SAV` |
| Square appears once, then vanishes | save archive header's entry count not updated |
| Crash on arrival | no `ExitPlace` |
| Map loads, no squad, no HUD | no script object (section 9) |
| Every ambush is "Jungle Road" | battle map naming (section 8) |
| "failed to load minimap" | no `MINIMAP.TGA` in the pack |
| "Sector package ... not found" | level files missing from `Data\Media.pack` |
| Black screen after the first camera move | no `LEVELCAMPHYS` box, or it does not enclose the level |
| Portrait double-click and the "heard a noise" icon do not move the camera | the camera box is the farthest thing from the world's zero; add the grid speck (FORMATS.md) |
| Nobody can walk | `marks.cp` points are not at the ground's height, or not linked |
| Cannot lean at a corner | no turn point, or it has no link ("no way in") |
| Turn starts too far from the door frame | point must be 0.14 off the face, 0.02 short of the edge |
| False turn points along a straight wall | slivers in the ground or wall geometry |
| Parts of buildings invisible from outside | tagged `Building n INNER`, drawn only with the camera or a merc inside |
| White edges on leaves | pack with `pack_level.py` |
| Walking links wrap round, odd paths | more than 65535 walking points; set `"sparse": true` |
| Compiler loops, huge log | missing or malformed source file |
| Compiler crash dump | output folder missing, or wrong link group count in `marks.cp` |
| Crash on arriving at night only | a `moon*.blend` light map with a header; only `sun*.blend` starts `FF 7C FF 7C` ([LIGHTING.md](docs/LIGHTING.md)) |
| Game vanishes with no message, no dump | run `python scripts\crashcatch.py <pid> crash.log`, repeat the step, read the address and stack |
| `-test` exits at once | it is not a test mode for maps; `-editor` is the inventory editor. Use `-levelview` |

## 14. Lua and registering maps on an existing save

What Lua can do on a map that is already loaded is in [docs/CAPABILITIES.md](docs/CAPABILITIES.md). From reading
`HLA.exe` and from runs on a copy of an old save:

- The game runs `HARDLIFE\lua\main.lua`: the one in `Data\HardLife.zip`, or the active mod's copy if it has one.
- The script functions are in the Lua table `UserFuncs`. The plain globals `RegisterSector`, `ForceLoadSector`,
  `CreatePlayerPatrol`, `CreateGlobalMonster` and `LoadGlobalMonster` are a second set (`LuaOnline_*`).
- `RegisterSector` put a map on the world map and it could be entered; it stays in saves made afterwards. The
  global `LoadGlobalMonster` placed nobody.
- `UserFuncs.LoadGlobalMonster("ActorsINI\\player.ini", "exit place")` (folder prefix required; -1 means not
  found) moved squad members in, active, but **no squad interface appears**, so the map cannot be played.
- Not known: what brings up the interface. `SectorData::LoadSector` (retail `0x6a5460`) throws
  `Loaded sector <name>` to the quest script before it picks the selected merc and calls `ChangeHUD(hsMain)`, but
  saving and reloading inside the sector still gave no interface, so timing alone is not shown to be the cause.
  Untried: clicking a merc in the world to select them.

## Appendix A. Formats

[docs/FORMATS.md](docs/FORMATS.md): source files, `index.s3p`, `marks.cp`, the camera box, textures, the minimap,
`.places` and the `.azp` archive.

## Appendix B. Engine facts (build 285 only)

| Address | What |
|---|---|
| `0x00de1668` | pointer to the world object |
| world `+0x91028` / `+0x9102c` / `+0x91030` / `+0x91034` | active sector / sector list head / count / next id |
| `0x6d16b0` | `DoLevelBuild` |
| `0x6f0c10` | change active sector |
| `0x69b8f0` / `0x69bfa0` | load world / register sector |
| `0x69f700` | places file parser |
| `0x69a810` | `DecideOnRandomSector` |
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

## Appendix C. Scripts

`kit\` (each file's docstring gives its usage):

| Script | Purpose |
|---|---|
| `make_map.py`, `urban_make_map.py` | layout to level, lit and packed; install, remove, view |
| `build_all.py`, `rebuild_all.py` | many maps in parallel; maps, script and world map in one round |
| `quest.py`, `storylib.py`, `safehouse.py`, `inventory.py` | town script, characters, quests, stories, battle maps |
| `build.py`, `urban_build.py`, `assets.py`, `urban_*.py`, `geom.py`, `terrain.py`, `walk.py`, `walk_decks.py`, `thin.py`, `textures.py`, `minimap.py`, `xmesh.py`, `lightmap.py`, `bake.py` | parts of the level build |
| `plan.py`, `plan_draw.py`, `urban_mockup.py` | street plan to layout |
| `check_map.py`, `check_links.py`, `urban_check.py`, `urban_check_props.py` | checks |
| `editor.py` | browser editor for positions, patrol routes and the battle map list ([EDITOR.md](docs/EDITOR.md)) |
| `places.py`, `battlelist.py`, `describe.py` | `.ini.places`, `RandPatterns.ini`, world-map descriptions |
| `worldmap*.py` | your own world map ([WORLDMAP.md](docs/WORLDMAP.md)) |
| `characters*.py` | new looks and uniforms ([CHARACTERS.md](docs/CHARACTERS.md)) |
| `blank_layout.py`, `export.py` | share a map |
| `mapview.py`, `preview.py`, `urban_preview*.py`, `urban_compare.py`, `meshfile.py`, `fog.py` | pictures, mesh editing, haze |
| `e5*.py` | convert a Brigade E5 map (experimental, local use only) |

`scripts\`:

| Script | Purpose |
|---|---|
| `compile_level.ps1`, `pack_level.py`, `azp.py`, `view_level.ps1` | used by the kit |
| `saves.py` | protect saves while testing |
| `gamemodels.py` | copy objects and walking points out of a shipped level. **Local use only** |
| `autocorners.py`, `corners.py` | turn points from triangles; check a `marks.cp` |
| `maps.py`, `xmodel.py`, `textdoc.py`, `vfs.py`, `images.py`, `azp_read.py`, `azp_write.py` | readers and writers for game data |
| `shanty.py`, `shanty_v1.py`, `dressing.py`, `holes.py`, `outpost.py`, `make_test_level.py`, `install_map.py`, `addsector.py`, `testsave.py` (and `build.ps1`, `questfix\`) | early experiments. Do not build maps this way, and do not install `questfix\` |

Looking at a running game (read-only; build 285): `whoiswhere.py`, `sectors.py`, `memfind.py <pid> <text>...`,
`peek.py <pid>` and `cam.py <pid>` (visibility grid and camera), `readpos.py <pid> <name>` / `diff`.

**Attach a debugger** (the game pauses at breakpoints): `calltrace.py <pid> <log>`, `sectrace.py <pid> <log>`,
`crashcatch.py <pid> <log> [seconds]`.

Static analysis and crashes:

| Tool | Purpose |
|---|---|
| `rtti.py <exe> <Class>` | vtable addresses |
| `xref.py <exe> "<string>"` | code referencing a string |
| `find_callers.py <exe> 0xADDR` | direct callers of a function |
| `cprules.py`, `cpfile.py`, `dumpidx.py <azp> <ENTRY>` | study levels (`cpfile.py` reads this compiler's `MARKS.CP` layout; shipped links lack the "named" byte) |
| `dumpstack.py`, `stack2.py <dump>` | name a crash. Needs a symbol map at `..\symbols\retail_symbols.json`, not included |
| `ghidra\*.java` | headless scripts: `DecompileAt <outdir> 0xADDR@Label`, `Decompile <outdir> <regexfile>`, `ListFuncs`, `XrefStr <text> <outdir>`, `VTable`, `SymInfo`, `Asm`, `DumpStr` |

Headless Ghidra, on your own imported and analysed project (the output folder must exist):

```powershell
analyzeHeadless.bat <project dir> <project> -process -noanalysis -readOnly -scriptPath <repo>\ghidra -postScript DecompileAt.java <outdir> 0x69f700@Places
```

Addresses in a Ghidra project made from another executable may not match the installed `HLA.exe`: find them in the
running build before reading memory.

`study\measure.py` and `summarise.py` measure the shipped maps ([docs/STYLE.md](docs/STYLE.md)).

## Related

[svenvvv/io_scene_762level](https://github.com/svenvvv/io_scene_762level): a Blender add-on that exports level
sources. Not used or tested here.
