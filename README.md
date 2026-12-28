# 762 Map Kit: new maps for 7.62 Hard Life

Scripts that turn a short layout file into an original map, compile it with the level compiler still inside the
game, and add it to the game: as a town on the world map with its own character and quest, or as a battle map
that an ambush can pick.

**[Timeline: what has been gained and changed, by date](docs/TIMELINE.md)**

![River Village at night](docs/images/village-night.jpg)

- [Where it stands](#where-it-stands-2026-12-28)
- [What could be done next](#what-could-be-done-next)
- [What you need](#what-you-need)
- [Safety](#safety-read-before-installing-anything)
- [Build and install maps](#build-and-install-maps)
- [Test a battle map quickly](#test-a-battle-map-quickly)
- [Edit positions: the sector editor](#edit-positions-the-sector-editor)
- [Edit the geometry in Blender](#edit-the-geometry-in-blender-new-not-yet-tested)
- [Remove maps](#remove-maps)
- [Share maps](#share-maps)
- [All documents](#all-documents)

## Where it stands (2026-12-28)

The maps in [`layouts/`](layouts/):

| Layout | Map | Kind | Size | Played |
|---|---|---|---|---|
| `village.json` | River Village | town with a character and a quest | 96 m | yes, arrival to reward |
| `mk_gorge.json` | Ravine Road | battle map | 200 m | yes |
| `mk_depot.json` | Depot Nine | battle map | 400 m | yes |
| `mk_harbor.json` | Harbour Seven | battle map | 300 m | yes |
| `mk_deaddrop.json`, `mk_deadlite.json` | Dead Drop, full and light | battle map | 180 m | visited |
| `mk_terraces.json` | Coffee Terraces | battle map | 96 m | loaded by an ambush |
| `mk_ford.json`, `mk_mission.json`, `mk_sawmill.json`, `mk_quarry.json` | four more | battle map | 96 m | level viewer only |

**Town maps** (`mk_<name>.json`, about 50 more layouts): blank battle maps of city districts and places, with no
characters or quests, built with the route in [docs/AGENT-TOWN.md](docs/AGENT-TOWN.md). Boulevard has been looked
at in the level viewer and Market has been loaded by an ambush; the rest have not been seen in the game. The
offline check still finds unreachable points or corners without a turn point on several of the maps with cliffs or
water: The Steps, Sugar Mill, The Mines, Broken Bridge, Antenna Hill, University, Fish Docks, Building Site,
Ravine, Dam, Mangroves and Lighthouse.

The four 96 m maps are too small and flat next to the game's own (see [docs/STYLE.md](docs/STYLE.md)).

### Proven in the game

- Original geometry compiled by the retail game's own compiler; own light maps for day, night and lamps.
- Walking, height changes, ramps, slopes, enterable buildings with roof hiding, camera jumps.
- Corner and doorway fast turns, on the kit's buildings too.
- The squad arrives at the entry point you chose, and leaving through an exit point works.
- Town buildings, streets, props and the game's own vehicles, on a 240 m town map walked and fought over.
- A new town on the world map, and a new campaign start: New Game puts the squad at a chosen place with its own
  money, gear and journal entry.
- A long scripted story played from start to end: timed events, conversations with several speakers, calls from
  people who are not on the map, hiring mercenaries with their own inventories, squads that turn hostile and fight,
  police who arrive after a delay, journal entries and objectives.
- River Village in a new game, from arrival to reward.
- A save made before extra maps were added still loads and enters the town.
- An ambush picking a kit battle map.
- Removing installed maps again, checked file by file (not by playing).

### Known faults

- The screen can stay in battle mode with no hostile left to find. Looting through the inventory still works.
  The game ends a battle only when no character on the map is hostile, wounded and hidden ones included.
- A friendly person put on the map in the middle of a fight can come in hostile.
- A destroyed object leaves its shadow behind.
- The log shows a script error while saving (`_GetSaveData`, a temporary file cannot be made); the save still loads.
- Some town maps with cliffs or water keep a few spots that cannot be walked to, or corners without a fast turn.

### Not tested yet

- A level built from a Blender-edited mesh.
- Walkers attached from a new game (`patrols[].walkers`).
- Extracting the River Village zip into another copy of the game.
- The [story-town example](examples/story-town/README.md), though its techniques are the ones proven above.
- Adding a map to an existing save from Lua gets the squad there but no squad interface, so it cannot be played
  ([AGENTS.md](AGENTS.md), "Lua and registering maps").

## What could be done next

1. Hills, water and rail lines in the town map converter, then more town maps.
2. Bring the four 96 m battle maps up to size.
3. Load a level built from a Blender-edited mesh.
4. Sharing for battle maps: `export.py` does not yet package the battle map list.
5. Loot and loading-screen pictures.

## What you need

- Windows, and your own copy of 7.62 Hard Life. Developed against version RU_1.11, build 285.
- Python 3 (64-bit) with numpy and Pillow: `python -m pip install numpy pillow`
- **PowerShell 7** (`pwsh`). The Windows PowerShell 5 that comes with Windows is not enough:
  `winget install Microsoft.PowerShell`, then open a new terminal and run the commands there
- Blender, for the light baking. It is looked for under `C:\Program Files\Blender Foundation`; otherwise set
  `$env:BLENDER` to `blender.exe`.
- For towns, characters, quests and battle maps:
  [762-Quest-Editor](https://github.com/dbuffington3/762-Quest-Editor), set up as its README says (it needs
  Petra's [E1PQuestTool](https://m-petra-fn.github.io/Petra-762-Modding-Docs/quest-decompiler/)).

```powershell
git clone https://github.com/dbuffington3/762-Map-Kit
git clone https://github.com/dbuffington3/762-Quest-Editor
```

In the `762-Quest-Editor` folder, once (and again after changing mods):

```powershell
python qk.py setup
python qk.py build
```

Then tell the kit where things are, **once**. Run this from the `762-Map-Kit` folder, with your own paths.
The work folder is a scratch folder, **without spaces** in its path; its `src`, `out`, `pack` and `media`
subfolders are deleted on every build.

```powershell
python kit\settings.py --game "C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life" --work C:\mapkit-work --questkit ..\762-Quest-Editor
```

That writes `mapkit.ini` (yours, ignored by git), and every command in the kit reads it from then on. You can
also copy `mapkit.example.ini` to `mapkit.ini` and edit it. `python kit\settings.py` on its own shows what is
in force.

If you prefer environment variables, the names are `MAPKIT_GAME`, `MAPKIT_WORK`, `MAPKIT_QUESTKIT` and
`MAPKIT_E5`. This sets one for good (open a new terminal afterwards):

```powershell
[Environment]::SetEnvironmentVariable('MAPKIT_GAME', 'C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life', 'User')
```

A command-line option (`--game`, `--work`, `--questkit`) beats the variable, and the variable beats `mapkit.ini`.

The backup commands below are plain PowerShell and use `$game`; set it in the session where you run them:

```powershell
$game = 'C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life'
```

## Safety (read before installing anything)

- **Close the game** before building, installing or removing. The build refuses while it runs, but
  `make_map.py --remove` does not check.
- **Back up first.** Each backup folder must not exist yet.

```powershell
python scripts\saves.py backup $game ..\backup-saves
Copy-Item "$game\Data\HARDLIFE\Quests" ..\backup-quests -Recurse -ErrorAction SilentlyContinue
```

- To put changed saves back (this overwrites progress made since the backup):

```powershell
python scripts\saves.py restore $game ..\backup-saves
```

- Entering a sector autosaves over an existing `Auto` slot.
- `quest.py` rebuilds the whole HardLife quest module. Other quest mods are not merged.
- A save made with a kit map installed refers to it. Keep your earlier saves.

**What needs a new game:** a new town, its character and quest; adding or renaming a battle map; adding or
changing walkers. Positions saved in the sector editor do not: the game reads them the next time that sector is
loaded fresh.

## Build and install maps

To try one level without touching the world map (opens the game's level viewer; no squad in it):

```powershell
python kit\make_map.py layouts\village.json --view
```

Take the viewer copies out again with `--remove` (see [Remove maps](#remove-maps)).

### River Village (town, character, quest)

```powershell
python kit\make_map.py layouts\village.json --install
python kit\quest.py layouts\village.json --no-fixes --install
```

Then **start a new game**.

### The village and six battle maps

`quest.py` rebuilds the script whole, so it must be given **every** map that should be in the game, in one call.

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

Then **start a new game**. Add `mk_depot.json`, `mk_harbor.json`, `mk_deaddrop.json` and `mk_deadlite.json` to
`$maps` for the four newer maps; the large ones take longer to build.

A build took about two minutes for a 96 m map.

About the flags of `quest.py`:

| Flag | Meaning |
|---|---|
| `--install` | without it the script is only built, and nothing in the game changes |
| `--no-fixes` | build without quest fixes of your own |
| `--fix <file>` | keep a fix of your own; repeat for each. Use instead of `--no-fixes` |
| `--drop` | allow leaving out a map that was installed before |

With neither `--fix` nor `--no-fixes`, every file in the quest editor's `fixes` folder is built in, and the
install is refused if quest files are already installed there (including by an earlier run of this kit).

For your own map, copy a layout, change its `name` (no map name may contain another) and see
[docs/KIT.md](docs/KIT.md) and [docs/PIPELINE.md](docs/PIPELINE.md). `make_map.py` also takes
`--sector X Y` to place a town's world-map square.

## Test a battle map quickly

An ambush picks one of the ticked maps at random, so tick only the one you want.

1. **Install the maps** (see [Build and install maps](#build-and-install-maps)), with the game closed.  A kit battle
   map is only in the list after `quest.py --install` has been run with it.
2. **Leave one map ticked.**  Run the editor, and under **Random battle maps** untick everything except your map,
   the kit's others and the game's own alike:

   ```powershell
   python kit\editor.py
   ```

3. **Start a new game** and finish the first fight.
4. **Save on the world map** in a slot of its own.
5. **Travel around the world map** until a patrol catches you.  The ambush loads your map.

To try the next change, rebuild with the game closed, load the save from step 4 and travel again.  Do not reuse a
save made inside the map: it can hold the old ground.  Start over with a new game after adding or renaming a battle
map.  Whether an existing save picks up a change of ticks has not been tried.

If the ambush loads "Jungle Road", the game did not find your map by name: see [docs/EDITOR.md](docs/EDITOR.md),
"Random battle maps".

When you are done, tick the other maps again.

## Edit positions: the sector editor

Move where fighters stand, where an ambushed squad starts, entry and exit points and patrol routes, and switch
random battle maps on or off. Works on the game's sectors too.

```powershell
python kit\editor.py
```

It serves `http://127.0.0.1:8765/` to your computer only and opens it. Stop it with Ctrl+C. Options:
`--port <number>`, `--no-browser`. Guide: [docs/EDITOR.md](docs/EDITOR.md).

For a kit map, Save also writes `layouts\<name>.places`, which later builds use in place of the layout's
positions; delete it after changing a map's ground. After changing walkers, run `quest.py` again and start a new game.

## Edit the geometry in Blender (new)

**Tested outside the game only:** an unedited village mesh was imported into Blender, exported again and built
from; the walking grid came out within 1% of the original. No level built from a mesh has been loaded. Save a map's geometry as `meshes\<name>.glb` with `meshes\<name>.mesh.json`
beside it (the whole level is built, but nothing is installed):

```powershell
python kit\make_map.py layouts\mk_terraces.json --save-mesh
```

In Blender: *File > Import > glTF 2.0*, edit, then *File > Export > glTF 2.0* with format **glTF Binary**, no
compression, over the same file. Then build and install from it:

```powershell
python kit\make_map.py layouts\mk_terraces.json --mesh meshes\mk_terraces.glb --install
```

What the code expects:

- Keep the `.mesh.json` beside the `.glb`, with the same base name.
- Keep the names of the ground objects (they start `EO4999`); walking heights come from them.
- A material's name is the game texture it draws with. Rename it to another game texture to retexture.
- New objects are allowed. A material that is not opaque makes one behave as foliage.
- Door positions come from the `.mesh.json`, so moving a building does not move its doors' walking points.
- Entry points, fighter positions and patrols still come from the layout (or its `.places` file).
- The minimap and the painted roads still follow the layout, not your edit.

## Convert a Brigade E5 map (experimental)

If you own Brigade E5, the kit can read one of its maps into 7.62 for your own use. Early work, with known
faults: see "Converting a Brigade E5 map" in [docs/KIT.md](docs/KIT.md).

## Remove maps

With the game closed. This deletes the level and sector files the kit installed for each map; files changed
since are left and listed.

```powershell
foreach ($m in $maps) { python kit\make_map.py $m --remove }
```

Then remove the quest script, the characters and the battle-map entries:

```powershell
python kit\quest.py @maps --remove
```

**The second command removes all of the quest editor's quest files, your own fixes included**; install those
again afterwards, and compare with your backup of `Data\HARDLIFE\Quests`. For a single map, set
`$maps = 'layouts\village.json'` for the first command.

To drop one map and keep the others: run the `quest.py ... --install --drop` command with only the maps you keep,
then `make_map.py ... --remove` for the dropped one. Start a new game.

## Share maps

**The layout file is the easiest thing to share.** Send `layouts\<name>.json` (and `<name>.places` if you edited
positions); the other person builds it with the commands above. It contains no game files.

To package a town so that others need no tools, after both installs:

```powershell
python kit\export.py layouts\village.json --out examples\river-village
```

It writes `game\` (files laid out from the game's folder), one zip of it and `quest-additions.e1p.txt`. Write the
folder's README by hand. Before publishing:

- The quest files are the game's **whole** quest module with everything installed in it. Install only the town
  you are exporting (plus fixes you mean to ship), or the package will register maps it does not contain.
- They, and the character file, are built on the game's own files, and they replace the player's quest files.
- `export.py` is for towns. It does not package the battle map list, so a battle map shared this way would not
  be picked.

The ready-made example: [River Village](examples/river-village/README.md), one zip to extract into the game.

![World map](docs/images/village-world-map.jpg)

## All documents

| Document | Contents |
|---|---|
| [docs/TIMELINE.md](docs/TIMELINE.md) | what changed, by date |
| [docs/KIT.md](docs/KIT.md) | the layout file and the build tools |
| [docs/PIPELINE.md](docs/PIPELINE.md) | towns, characters, quests, battle maps, sharing |
| [docs/EDITOR.md](docs/EDITOR.md) | the sector editor |
| [docs/AGENT-MAPS.md](docs/AGENT-MAPS.md) | getting an agent to build a map: the steps in order, sample prompts |
| [docs/AGENT-DESIGN.md](docs/AGENT-DESIGN.md) | making a map look and play right |
| [docs/AGENT-CHECKING.md](docs/AGENT-CHECKING.md) | offline checks, in-game test order, pitfalls, packaging |
| [docs/AGENT-TOWN.md](docs/AGENT-TOWN.md) | town maps from street plans, building many at once, sharing a town without its story |
| [docs/AGENT-TEAM.md](docs/AGENT-TEAM.md) | splitting the work among subagents: prompts, ownership rules, tools to install |
| [docs/ART-DIRECTION.md](docs/ART-DIRECTION.md) | signs, graffiti, dirt and how to judge textures |
| [docs/WORLDMAP.md](docs/WORLDMAP.md) | your own world map |
| [docs/CHARACTERS.md](docs/CHARACTERS.md) | clothing, faces and faction uniforms |
| [docs/AGENT-STORY.md](docs/AGENT-STORY.md) | characters, dialogue, quests, squads, hiring, inventories |
| [docs/AGENT-SCRIPTS.md](docs/AGENT-SCRIPTS.md) | timed events, scripted deaths, popups, exits, New Game, Lua |
| [examples/story-town](examples/story-town/README.md) | a small scripted story to copy (the example itself has not been played) |
| [docs/URBAN.md](docs/URBAN.md), [docs/ASSETS-URBAN.md](docs/ASSETS-URBAN.md) | town buildings with doors and windows; props |
| [docs/AI.md](docs/AI.md) | what the enemy AI does |
| [AGENTS.md](AGENTS.md) | the full procedure, engine facts and every failure met (written for an AI agent, readable by anyone) |
| [docs/FORMATS.md](docs/FORMATS.md) | research notes on the file formats |
| [docs/LIGHTING.md](docs/LIGHTING.md) | how a level is lit |
| [docs/STYLE.md](docs/STYLE.md) | measurements of the shipped maps |
| [docs/OVERVIEW.md](docs/OVERVIEW.md) | the first, hand-driven method (out of date, kept as a record) |
Related: [762-Quest-Editor](https://github.com/dbuffington3/762-Quest-Editor),
[762-Item-Editor](https://github.com/dbuffington3/762-Item-Editor).

## Game files and licence

You need your own copy of the game; nothing here runs without it. The one exception to "no game files" is the
ready-made village in `examples/river-village/game`, which includes the quest module and a character file built
on the game's own. The pictures in `docs/images` and `docs/plans` show game artwork, which belongs to its owners.
Licence: GPL v3 (see [LICENSE](LICENSE) and [NOTICES.md](NOTICES.md)).
