# Agent instructions: checking, testing and packaging a map

Run the offline checks on every change. In-game testing needs the owner's agreement and a backup.

## Offline checks

None of these writes into the game folder (several read your copy of the game). `<scratch>` is any throwaway folder
without spaces. Game, work and quest-tool folders come from `--game`, `--work`, `--questkit` or `mapkit.ini`
(`python kit/settings.py` shows what is in force).

| Check | Command | Passes when |
|---|---|---|
| Level source builds | `python kit/build.py <layout> <scratch>` | `cannot be entered: none`; every walking point reachable; turn points `0 of them with no way in`; working doors `0 of them with no walking link through` |
| Unreachable ground, corners | `python kit/urban_check.py --layout <layout> <scratch>` | `0 walking points cannot be got to`; `0 wall corners in open space without a turn point` |
| One row at the edge, walls apart | `python kit/edge_check.py <layout>` | `0 map(s) fail` ([AGENT-MAPS.md](AGENT-MAPS.md)) |
| Nothing solid in anything solid, runs unbroken | `python kit/solids_check.py <layout>` | `0 map(s) fail` (no house in a house, wall or pier; an aqueduct in one line with every arch the same; no building pushed aside by a road) |
| What it costs to draw | `python kit/weigh.py <layout>` | no single asset out of proportion; compare with the game's own levels, in the script's head |
| No gap at a turn | `python kit/road_joins.py <layout>` | `0 map(s) fail` (every corner of a road or path is filled) |
| One surface on the ground | `python kit/floors.py <layout>` | `0 map(s) fail` (no two layers flickering through each other) |
| Named places | `python kit/check_map.py <layout> <scratch>` | `0 bad`. Its list of long lines is for information: never block a view for its length |
| Cover along the ways | `python kit/cover_check.py <layout> <scratch> --picture <out.png>` | `0 map(s) fail` ([MAP-BUILD-INSTRUCTIONS.md](MAP-BUILD-INSTRUCTIONS.md), section 3) |
| Prefabs after changing them | `python kit/urban_check.py [name]`, `python kit/urban_check_props.py [name]` | nothing unreached or bare |
| Script compiles | `python kit/quest.py <every layout> --no-fixes` (no `--install`) | `built ...HardLife.gen` |
| Character and inventory files | the command below | every template and item found |

From the repo root:

```powershell
python -c "import sys,json,os; sys.path.insert(0,'kit'); import quest; p=r'examples\story-town\ex_town.json'; l=json.load(open(p)); l['_folder']=os.path.abspath(os.path.dirname(p)); print(len(quest.character_files(r'<game>', l)))"
```

**Cut-off walking points.** When the build reports points that cannot be reached, set `MAPKIT_WALK_ONLY` and build
again. It stops after the walking grid, before the slow parts, and writes `lost.json` (the cut-off points and the
buildings that cannot be entered) and `links.json` (cut-off entries and exits, links left through walls or the
ground) into `<scratch>`. The run ending in `walk only: lost.json written` is expected. Clear the variable afterwards,
or every build stops there.

```powershell
$env:MAPKIT_WALK_ONLY = '1'; python kit/build.py <layout> <scratch>; Remove-Item Env:MAPKIT_WALK_ONLY
```

A line from `build.py` saying a fighter place or patrol node was "moved" means the layout's point was blocked: look
at why.

## Walls and doors: check every built map

The game walks people along the map's walking links. A wall or a shut door that a link passes through does not stop
them. After installing a map, run:

```
python kit/check_links.py <map name>
```

- **"through a shut door the link does not list" must be 0.** The game opens a door only for a link that names it.
  The script exits with an error otherwise.
- "through a wall" leaves out links that cross a wall within 12 cm of an edge, and those are real holes. Use
  `python kit/wall_check.py --installed <map name>`: `0 through something`.
- The build takes out every link that runs through a wall, a window or a rock face, and links longer than 8 m through
  a door wherever shorter links still get there.
- Passing the check is not proof. In the game, order a man through each kind of doorway from far off and watch the
  door open.

## Looking at it

| How | Command | Shows |
|---|---|---|
| Plan picture | `<scratch>\src\Minimap.tga` after `build.py` | the level from above in its textures' colours, roofs off |
| Renders | `blender --background --factory-startup --python kit/urban_preview.py -- <game> <out> [<layout>]` | textures, prefabs and the layout ([URBAN.md](URBAN.md)) |
| One prop | `blender --background --factory-startup --python kit/urban_preview_props.py -- <game> <out> --only a,b` | holes show as missing faces |
| Level viewer | `python kit/urban_make_map.py <layout> --view` | the real engine, no squad; remove with `--remove` |

Render output decodes the game's textures: keep it out of any repository. A Blender picture is not the game:
lighting, back faces, roof hiding and materials can differ. Show the owner a picture **before** installing.

## In the game

Before: close the game; back up saves and quest files (`python scripts\saves.py backup <game> <folder>`, and copy
`Data\HARDLIFE\Quests`). Entering a sector autosaves over an existing `Auto` slot. Loading takes about 20 seconds.

```powershell
python kit\urban_make_map.py <layout> --install
python kit\quest.py <every layout you want installed> --install     # --fix / --no-fixes, see below
```

`urban_make_map.py` takes the same options as `make_map.py`, and also writes the urban road and ground textures a
layout names. Then start a **new game**. Check in this order and stop at the first failure.

1. The map loads with a squad and interface. No interface means no script object for the sector.
2. Walk the routes: stairs up and down, under decks, through every door, round corners. Is anyone floating, sinking
   or stuck?
3. Fast turns: hold left Alt and click in a doorway or just round a corner.
4. Doors open; shot glass breaks; roofs hide when you go in.
5. From a distance and from eye level: blank walls, gaps under roofs, floating objects, repeated shapes.
6. Every character is where expected, with the right look and gear, and talks. Try every reply.
7. Hired characters join, wear their gear and follow.
8. Each scripted event, in order. Each squad hostile, and not shooting each other.
9. The bodies: loot present.
10. Locked exits stay locked; the ending unlocks them.
11. Save and load once before the fight and once during it.

### Reading the log

`<game>\Log\<date>.log`. `E1P Error:` lines are script errors. Each kit step writes `mapkit : <step name>` through
the script's debug logger, which is expected to need debug mode (`<game>\settings.xml`, `debug_mode enabled="1"`;
read from the script, not tried; back the file up and ask the owner first). If the game ends without a message, run
`python scripts\crashcatch.py <process id> crash.log` while it runs, then repeat the step.

## Pitfalls

| Pitfall | Rule |
|---|---|
| Game running | Close it before compiling, installing or removing. `make_map.py --remove` does not check. |
| "My change does nothing" | New objects, characters, places of new maps and New Game need a **new game**. |
| Saves | A save made with a map installed refers to it. Keep earlier saves. |
| Map names | No installed map name may contain another (the game matches part of a name). |
| Battle maps | Names in `RandPatterns.ini` upper case; sector file `Random_<name>`. The kit does both. |
| `quest.py` maps | It rebuilds the whole module: name **every** map each time, or use `--drop` deliberately. |
| `quest.py` fixes | With quest fixes already installed it refuses until you name those to keep (`--fix`) or pass `--no-fixes`. With neither and none installed, it builds in every fix file of the quest tool. `--remove` removes all of them. |
| Other mods | A mod with its own copy of the quest file wins over the installed one. |
| Text | cp1251 only, no double quotes, backslashes or line breaks. |
| Work folder | No spaces in its path. |
| Places | Changed places need the map installed again, then `quest.py --install`. |
| `.places` | Ends with `END` and two spaces, or the world map loads for ever. A `<layout>.places` saved by the editor overrides the layout's positions: delete it after moving things. |
| Existing files | The installers refuse to overwrite anything they did not put there. Do not force it. |
| Preset inventories | Replacing them changes the start of every new game until removed. |
| Walking points | A level numbers at most 65535: use `"sparse": true` for a town. |

## Testing on the world map and driving the game

- Before a travel test, max the Camouflage skill on the New Game screen and set the world map's travel speed
  slider to about a third or less. Both make ambushes less likely. Leave them alone to test an ambush.
- World map time starts paused; space runs it. Click a square to travel there.
- Another window can take the focus during a long wait; bring the game forward again before sending keys.
- In the level viewer the camera moves with the mouse; arrow keys did not move it in one run.
- Testing overwrites the auto and quick saves. Back up the Saves folder first and restore afterwards
  (`python scripts\saves.py restore <game> <folder>`).

## Known faults

Seen in the game; no fix yet. Do not mistake them for faults in your map.

- The screen can stay in battle mode with no hostile left.
- A friendly character loaded in the middle of a fight can arrive hostile.
- Destroyed objects leave their shadow behind.
- The log shows a `_GetSaveData` script error on saving. The save still loads.

Build faults of particular town maps are listed in [AGENT-TOWN.md](AGENT-TOWN.md#known-weak-spots).

## Packaging for other players

The layout (with its story file, and `.places` if you edited positions) is the best thing to share: it holds no
game files, and the other person builds it.

For a drop-in zip that needs no tools, after both installs:

```powershell
python kit\export.py <layout> --out <folder>
```

It writes the installed files, one zip of them, and (with a quest tool folder set) the added script lines. Know:

- The quest files are the game's **whole** module: install only what you are shipping first. They replace the
  player's and are not merged with other mods.
- Character and inventory files are built on the game's own. Publishing them is the owner's decision.
- The added-lines text lists insertions only, so the New Game change is not in it.
- It is for towns: the battle map list is not packaged.
- It refuses files that name this computer's user.
- Write the README: back up `Data\HARDLIFE\Quests`, extract, start a new game. Test the zip on a clean copy of the
  game first (not done for the kit's example).
