# 762 Map Kit: new maps for 7.62 Hard Life

Scripts that turn a short layout file into an original map, compile it with the level compiler still inside the
game, and add it to the game: as a town on the world map with its own characters and quests, or as a battle map
that an ambush can pick. The kit also has a sector editor, story tools and a replacement world map.

What changed and when is in [docs/TIMELINE.md](docs/TIMELINE.md).

![River Village at night](docs/images/village-night.jpg)

- [What is in it](#what-is-in-it)
- [What works](#what-works)
- [What you need](#what-you-need)
- [Safety](#safety-read-before-installing-anything)
- [Build and install](#build-and-install)
- [Test a battle map](#test-a-battle-map)
- [Edit positions](#edit-positions-the-sector-editor)
- [Edit the geometry in Blender](#edit-the-geometry-in-blender-not-tried-in-the-game)
- [Remove maps](#remove-maps)
- [Share maps](#share-maps)
- [All documents](#all-documents)

## What is in it

The layouts in [`layouts/`](layouts/):

| Layout | Map | Kind | Size | Seen in the game |
|---|---|---|---|---|
| `village.json` | River Village | town with a character and a quest | 96 m | played from arrival to reward |
| `mk_gorge.json` | Gorge Road | battle map | 200 m | played |
| `mk_depot.json` | Depot | battle map | 400 m | played |
| `mk_harbor.json` | Harbor | battle map | 300 m | played |
| `mk_deaddrop.json`, `mk_deadlite.json` | Dead Drop, full and light | battle map | 180 m | visited |
| `mk_terraces.json` | Terraces | battle map | 96 m | loaded by an ambush |
| `mk_ford.json`, `mk_mission.json`, `mk_sawmill.json`, `mk_quarry.json` | Ford, Mission, Sawmill, Quarry | battle map | 96 m | level viewer only |

**Town maps:** another 49 `mk_*.json` layouts are blank battle maps of city districts and places, with no
characters or quests, built as described in [docs/AGENT-TOWN.md](docs/AGENT-TOWN.md). Market has been loaded by an
ambush and Boulevard seen in the level viewer; most of the rest have never been loaded.

`e5_smugoutpost.json` is an example for converting a Brigade E5 map from your own copy
([docs/KIT.md](docs/KIT.md), "Converting a Brigade E5 map"; experimental).

The four small 96 m maps are flat and small next to the game's own (see [docs/STYLE.md](docs/STYLE.md)).

## What works

Seen in the game:

- The retail game's compiler builds the kit's geometry, with the kit's own light maps for day, night and lamps.
- Walking, height changes, ramps, fast turns, enterable buildings and roof hiding.
- The squad arrives at the entry point you chose, and leaving by an exit works.
- A town with its own script object, registered at New Game; New Game starting on a kit town.
- A long scripted story: timed events, calls, hiring, hostile squads, delayed police, journal entries.
- A replacement world map ([docs/WORLDMAP.md](docs/WORLDMAP.md)), and an ambush picking a kit map while travelling.
- A save made before extra maps were installed still loads.

Known faults:

- The screen can stay in battle mode with no hostile left to find.
- A friendly person loaded in the middle of a fight can come in hostile.
- A destroyed object leaves its shadow behind.
- The log shows a `_GetSaveData` script error on saving; the save still loads.
- Some town maps with cliffs or water keep places that cannot be walked to, or corners without a fast turn: The
  Steps, Sugar Mill, The Mines, Broken Bridge, Antenna Hill, University, Fish Docks, Building Site, Ravine, Dam,
  Mangroves and Lighthouse.
- `mk_garages` does not build: too many surfaces for the light-map pages.

Not tried:

- A level built from a Blender-edited mesh.
- Walkers added by a new game (`patrols[].walkers`).
- Loot on maps and loading-screen pictures.
- Faction uniforms ([docs/CHARACTERS.md](docs/CHARACTERS.md)).
- The [sandbox](examples/sandbox/README.md) and [story-town](examples/story-town/README.md) examples.

A map added to an existing save from Lua gets the squad there with no squad interface, so it cannot be played
([AGENTS.md](AGENTS.md), "Lua and registering maps").

## What you need

- Windows, and your own copy of 7.62 Hard Life. Developed against version RU_1.11, build 285.
- Python 3 (64-bit) with numpy and Pillow: `python -m pip install numpy pillow`
- **PowerShell 7** (`pwsh`). The Windows PowerShell 5 that comes with Windows is not enough:
  `winget install Microsoft.PowerShell`, then open a new terminal.
- Blender, for the light baking. It is looked for under `C:\Program Files\Blender Foundation`; otherwise set
  `$env:BLENDER` to `blender.exe`.
- For installing towns and battle maps: [762-Quest-Editor](https://github.com/dbuffington3/762-Quest-Editor), set
  up as its README says (it needs Petra's
  [E1PQuestTool](https://m-petra-fn.github.io/Petra-762-Modding-Docs/quest-decompiler/)).

```powershell
git clone https://github.com/dbuffington3/762-Map-Kit
git clone https://github.com/dbuffington3/762-Quest-Editor
```

In the `762-Quest-Editor` folder, once (and again after changing mods):

```powershell
python qk.py setup
python qk.py build
```

Then tell the kit where things are, once. Run this in the `762-Map-Kit` folder with your own paths. The work folder
is a scratch folder **without spaces** in its path; its `src`, `out`, `pack`, `media` and `textures` subfolders are
deleted on every build.

```powershell
python kit\settings.py --game "C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life" --work C:\mapkit-work --questkit ..\762-Quest-Editor
```

This writes `mapkit.ini` (ignored by git); you can also copy `mapkit.example.ini` to that name and edit it.
`python kit\settings.py` alone shows what is in force. A command-line option (`--game`, `--work`, `--questkit`)
beats the environment variable (`MAPKIT_GAME`, `MAPKIT_WORK`, `MAPKIT_QUESTKIT`, `MAPKIT_E5`), which beats
`mapkit.ini`. `kit\build_all.py` and `kit\rebuild_all.py` want `--game` and `--work` on the command line.

## Safety (read before installing anything)

- **Close the game** before building, installing or removing. The build and `quest.py --install` refuse while it
  runs; `make_map.py --remove` does not check.
- **Back up first.** Neither backup folder may exist yet.

```powershell
$game = 'C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life'
python scripts\saves.py backup $game ..\backup-saves
Copy-Item "$game\Data\HARDLIFE\Quests" ..\backup-quests -Recurse -ErrorAction SilentlyContinue
```

- To put changed saves back (this overwrites progress made since the backup):
  `python scripts\saves.py restore $game ..\backup-saves`
- Entering a sector autosaves over an existing `Auto` slot.
- `quest.py` rebuilds the whole HardLife quest module. Other quest mods are not merged.
- A save made with a kit map installed refers to it. Keep your earlier saves.

**A new game is needed** for a new town, its characters and quests, for adding or renaming a battle map and for
changing walkers. Positions saved in the sector editor are read the next time that sector is loaded fresh.

## Build and install

To look at one level without touching the world map (the game's level viewer, no squad; the mouse moves the
camera):

```powershell
python kit\make_map.py layouts\village.json --view
```

Take the viewer copies out again with `--remove` (see [Remove maps](#remove-maps)). For a town-map layout use
`kit\urban_make_map.py`, which takes the same options.

### River Village (town, character, quest)

```powershell
python kit\make_map.py layouts\village.json --install
python kit\quest.py layouts\village.json --no-fixes --install
```

Then **start a new game**.

### Several maps

`quest.py` rebuilds the script whole, so give it **every** map that should be in the game, in one call:

```powershell
$maps = 'layouts\village.json', 'layouts\mk_ford.json', 'layouts\mk_gorge.json',
        'layouts\mk_mission.json', 'layouts\mk_terraces.json', 'layouts\mk_sawmill.json',
        'layouts\mk_quarry.json'
foreach ($m in $maps) {
    python kit\make_map.py $m --install
    if ($LASTEXITCODE) { break }
}
if (-not $LASTEXITCODE) {
    python kit\quest.py @maps --no-fixes --install
}
```

Then **start a new game**. Add other layouts to `$maps` as you like; large maps take longer to build. A layout with
`"visit"` in its `game` section also gets a square on the world map that you can walk into. To build many maps in
parallel, see [docs/AGENT-TOWN.md](docs/AGENT-TOWN.md). The level compiler takes one map at a time in the game folder;
[docs/COMPILER-COPY.md](docs/COMPILER-COPY.md) shows how to stand up spare compilers and run several at once.

| `quest.py` flag | Meaning |
|---|---|
| `--install` | without it the script is only built, and nothing in the game changes |
| `--no-fixes` | build without quest fixes of your own |
| `--fix <file>` | keep a fix of your own; repeat for each. Use instead of `--no-fixes` |
| `--drop` | allow leaving out a map that was installed before |

With neither `--fix` nor `--no-fixes`, every file in the quest editor's `fixes` folder is built in, and the install
is refused if quest files are already installed there (including by an earlier run of this kit).

For your own map, copy a layout and change its `name` (no map name may contain another); see
[docs/KIT.md](docs/KIT.md) and [docs/PIPELINE.md](docs/PIPELINE.md).

## Test a battle map

An ambush picks one of the ticked maps, so tick only the one you want.

1. Install the maps as above. A kit battle map is in the game's list only after `quest.py --install`.
2. Run `python kit\editor.py` and, under **Random battle maps**, untick everything except your map.
3. Start a new game and finish the first fight.
4. Save on the world map in a slot of its own.
5. Travel until a patrol catches you. The ambush loads your map.

To try a change, rebuild with the game closed, load that save and travel again. Do not reuse a save made inside
the map: it can hold the old ground. If the ambush loads "Jungle Road", the game did not find your map by name (see
[docs/EDITOR.md](docs/EDITOR.md), "Random battle maps"). Tick the other maps again when done.

## Edit positions: the sector editor

Move where fighters stand, where an ambushed squad starts, entry and exit points and patrol routes, and switch
random battle maps on or off. Works on the game's own sectors too.

```powershell
python kit\editor.py
```

It serves `http://127.0.0.1:8765/` to your computer only and opens it. Stop it with Ctrl+C. Options:
`--port <number>`, `--no-browser`. Guide: [docs/EDITOR.md](docs/EDITOR.md).

For a kit map, Save also writes `layouts\<name>.places`, which later builds use in place of the layout's positions;
delete it after changing a map's ground.

## Edit the geometry in Blender (not tried in the game)

A mesh can be exported, edited and built from. **No level built from a mesh has been loaded in the game.**

```powershell
python kit\make_map.py layouts\mk_terraces.json --save-mesh
```

This writes `meshes\<name>.glb` and `meshes\<name>.mesh.json` (nothing is installed). In Blender import the glTF,
edit, and export as **glTF Binary** without compression over the same file. Then:

```powershell
python kit\make_map.py layouts\mk_terraces.json --mesh meshes\mk_terraces.glb --install
```

- Keep the `.mesh.json` beside the `.glb`, with the same base name.
- Keep the names of the ground objects (they start `EO4999`); walking heights come from them.
- A material's name is the game texture it draws with. A material that is not opaque behaves as foliage.
- Door positions come from the `.mesh.json`, so moving a building does not move its doors' walking points.
- Entry points, fighter positions and patrols still come from the layout (or its `.places` file). The minimap and
  painted roads follow the layout, not your edit.

## Remove maps

With the game closed. The first command deletes the level and sector files the kit installed for each map (files
changed since are left and listed); the second removes the quest script, characters and battle-map entries.

```powershell
foreach ($m in $maps) { python kit\make_map.py $m --remove }
python kit\quest.py @maps --remove
```

**The second command removes all of the quest editor's quest files, your own fixes included.** Install those again
afterwards and compare with your backup of `Data\HARDLIFE\Quests`.

To drop one map and keep the others, run `quest.py ... --install --drop` with only the maps you keep, then
`make_map.py ... --remove` for the dropped one, and start a new game.

## Share maps

**The layout file is the easiest thing to share.** Send `layouts\<name>.json` (and `<name>.places` if you edited
positions); it contains no game files. `kit\blank_layout.py` turns a town with a story into a battle map without it.

To package a town so that others need no tools, after both installs:

```powershell
python kit\export.py layouts\village.json --out examples\river-village
```

It writes `game\` (files laid out from the game's folder), one zip of it and, when the quest editor folder is set,
`quest-additions.e1p.txt`. Write the folder's README by hand. Before publishing:

- The quest files are the game's **whole** quest module with everything installed in it. Install only the town you
  are exporting (plus fixes you mean to ship).
- They and the character files are built on the game's own files, and they replace the player's quest files.
- `export.py` does not package the battle map list, so a battle map shared this way would not be picked.

A ready-made package: [River Village](examples/river-village/README.md).

![World map](docs/images/village-world-map.jpg)

## All documents

| Document | Contents |
|---|---|
| [docs/KIT.md](docs/KIT.md) | the layout file and the build tools |
| [docs/PIPELINE.md](docs/PIPELINE.md) | towns, characters, quests, battle maps, sharing |
| [docs/EDITOR.md](docs/EDITOR.md) | the sector editor |
| [docs/WORLDMAP.md](docs/WORLDMAP.md) | your own world map |
| [docs/CHARACTERS.md](docs/CHARACTERS.md) | clothing, faces and faction uniforms |
| [docs/URBAN.md](docs/URBAN.md), [docs/ASSETS-URBAN.md](docs/ASSETS-URBAN.md) | town buildings with doors and windows; props |
| [docs/AGENT-MAPS.md](docs/AGENT-MAPS.md) | getting an agent to build a map: steps and sample prompts |
| [docs/AGENT-TOWN.md](docs/AGENT-TOWN.md) | town maps from street plans, building many at once |
| [docs/AGENT-DESIGN.md](docs/AGENT-DESIGN.md) | making a map look and play right |
| [docs/AGENT-CHECKING.md](docs/AGENT-CHECKING.md) | offline checks, in-game test order, pitfalls, packaging |
| [docs/AGENT-STORY.md](docs/AGENT-STORY.md) | characters, dialogue, quests, squads, hiring, inventories |
| [docs/AGENT-SCRIPTS.md](docs/AGENT-SCRIPTS.md) | timed events, scripted deaths, popups, exits, New Game, Lua |
| [docs/CAPABILITIES.md](docs/CAPABILITIES.md) | what scripts and Lua can do during play, tested and not |
| [docs/reference/](docs/reference/) | every Lua function and quest-script built-in, generated by `kit/reference.py` |
| [docs/QUESTIONS.md](docs/QUESTIONS.md) | questions modders have asked, answered or marked open |
| [docs/AGENT-TEAM.md](docs/AGENT-TEAM.md) | splitting the work among subagents |
| [docs/ART-DIRECTION.md](docs/ART-DIRECTION.md) | signs, graffiti, dirt and how to judge textures |
| [docs/AI.md](docs/AI.md) | what the enemy AI does |
| [docs/LIGHTING.md](docs/LIGHTING.md) | how a level is lit |
| [docs/STYLE.md](docs/STYLE.md) | measurements of the shipped maps |
| [docs/FORMATS.md](docs/FORMATS.md) | the file formats |
| [AGENTS.md](AGENTS.md) | instructions and engine facts for an AI agent |
| [docs/TIMELINE.md](docs/TIMELINE.md) | what changed, by date |

Related: [762-Quest-Editor](https://github.com/dbuffington3/762-Quest-Editor),
[762-Item-Editor](https://github.com/dbuffington3/762-Item-Editor).

## Game files and licence

You need your own copy of the game; nothing here runs without it. The one exception to "no game files" is the
ready-made village in `examples/river-village`, which includes the quest module and a character file built on the
game's own. The pictures in `docs/images` and `docs/plans` show game artwork, which belongs to its owners.
Licence: GPL v3 (see [LICENSE](LICENSE) and [NOTICES.md](NOTICES.md)).
