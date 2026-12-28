# Agent instructions: checking, testing and packaging a map

Run the offline checks on every change. In-game testing needs the owner's agreement and a backup.

## Offline checks

Nothing here touches the game folder. `<scratch>` is any throwaway folder.

| Check | Command | Passes when |
|---|---|---|
| Level source builds | `python kit/build.py <layout> <scratch>` | `cannot be entered: none`; every walking point reachable; no turn points "with no way in"; no working door "with no walking link through" |
| Unreachable ground, corners | `python kit/urban_check.py --layout <layout> <scratch>` | `0 walking points cannot be got to`; `0 wall corners in open space without a turn point` |
| Named places, sight lines | `python kit/check_map.py <layout> <scratch>` | `0 bad`; read the longest lines and break the ones inside the play area |
| Prefabs after changing them | `python kit/urban_check.py [name]`, `python kit/urban_check_props.py [name]` | nothing unreached or bare |
| Script compiles | `python kit/quest.py <every layout> --no-fixes` (no `--install`) | `built ...HardLife.gen` |
| Character and inventory files | `quest.character_files(game, layout)` with `layout['_folder']` set | every item and template found |

The last one, from the repo root:

```powershell
python -c "import sys,json,os; sys.path.insert(0,'kit'); import quest; p=r'examples\story-town\ex_town.json'; l=json.load(open(p)); l['_folder']=os.path.abspath(os.path.dirname(p)); print(len(quest.character_files(r'<game>', l)))"
```

A warning printed by `build.py` that a fighter place or patrol node was "moved" means the layout's point was
blocked: look at why.

## Walls and doors: check every built map

The game walks people along the map's walking links.  A wall or a shut door that a link passes through does not
stop them.  After installing a map, run:

```
python kit/check_links.py <map name>
```

- **"through a shut door the link does not list" must be 0.**  The game opens a door only for a link that names it.
  This failed once for every link longer than 24 m: the door search gave up on long links.
- Long links through doorways are removed where short ones still get there (`walk.shorten_at_doors`), as the
  game's own levels step through a door.
- Long links that run through walls or rock faces (`walk.wall_links`) are removed the same way. This shows
  up most on sunken ground such as a ravine floor, where a link 40 m long can cut through a spur of rock.
- "through a wall": read the names.  Loose props and doorframe corners are usually harmless; a house wall is not.
- Passing the check is not proof.  In the game, order a man through each kind of doorway from far off and watch the
  door open.

## Looking at it

| How | Command | Shows |
|---|---|---|
| Plan picture | `<scratch>\src\Minimap.tga` after `build.py` | the level from above in its textures' colours, roofs off |
| Renders | `blender --background --factory-startup --python kit/urban_preview.py -- <game> <out> <layout>` | prefabs, textures and the layout ([URBAN.md](URBAN.md)) |
| One prop, all sides | `blender ... --python kit/urban_preview_props.py -- <game> <out> --only a,b` | holes show as missing faces |
| Level viewer | `python kit/make_map.py <layout> --view` | the real engine, no squad; remove with `--remove` |

Render output decodes the game's textures: keep it out of any repository. A Blender picture is not the game:
lighting, back faces, roof hiding and materials can differ. Show the owner a picture **before** installing.

## In the game

Before: close the game; back up saves and quest files (`python scripts\saves.py backup <game> <folder>`, and copy
`Data\HARDLIFE\Quests`). Entering a sector autosaves over an existing `Auto` slot. Loading takes about 20 seconds.

```powershell
python kit\make_map.py <layout> --install
python kit\quest.py <every layout you want installed> --install     # --fix / --no-fixes, see PIPELINE.md
```

Then start a **new game** (or travel to the town's square). Check in this order and stop at the first failure.

1. The map loads with a squad and interface. No interface means no script object for the sector.
2. Walk the routes: stairs up and down, under decks, through every door, round corners. Is anyone floating,
   sinking or stuck?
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

`<game>\Log\<date>.log`. `E1P Error:` lines are script errors. One `Attribute ... not found COUNT` at load appears
in logs from before the kit, too. Each kit step writes `mapkit : <step name>` **only** when the scripts' debug
mode is on: `<game>\settings.xml`, `debug_mode enabled="1"` (read from the script's option loading; back the file
up and ask the owner first). If the game ends without a message,
`python scripts\crashcatch.py <process id> crash.log` while it runs, then repeat the step.

## Pitfalls

| Pitfall | Rule |
|---|---|
| Game running | Close it before compiling, installing or removing. `make_map.py --remove` does not check. |
| "My change does nothing" | New objects, characters, places of new maps and New Game need a **new game**. |
| Saves | A save made with a map installed refers to it. Keep earlier saves. A save made inside a map can hold the old ground. |
| Map names | No installed map name may contain another (the game matches part of a name). |
| Battle maps | Names in `RandPatterns.ini` upper case; sector file `Random_<name>`. The kit does both. |
| `quest.py` | Rebuilds the whole module: name **every** map each time, or use `--drop` deliberately. |
| Your own quest fixes | Pass them with `--fix`, or they are dropped. `--remove` removes all of them. |
| Other mods | A mod with its own copy of the quest file wins over the installed one. |
| Text | cp1251 only, no double quotes, backslashes or line breaks. |
| Work folder | No spaces in its path. |
| Places | Changed places need `make_map.py --install` again, then `quest.py --install`. |
| `.places` | Ends with `END` and two spaces, or the world map loops forever. A saved `<layout>.places` from the editor overrides the layout's positions: delete it after moving things. |
| Existing files | The installers refuse to overwrite anything they did not put there. Do not force it. |
| Preset inventories | Replacing them changes the start of every new game until removed. |
| Walking points | A level numbers at most 65535: use `"sparse": true` for a town. |

## Testing on the world map and driving the game

- Before a travel test, max the Camouflage skill on the New Game screen and set the world map's travel speed
  slider to about a third or less. Both make ambushes much less likely. Leave them alone to test an ambush.
- World map time starts paused; space runs it. Click a square to travel there.
- Another window can take the focus during a long wait; bring the game forward again before sending keys.
- In the level viewer move the camera with the mouse; the arrow keys did not move it in one of our runs.
- Testing overwrites the auto and quick saves. Copy the Saves folder first and put changed files back.
- A full-screen player sees the map's name from its sector file: rebuild and reinstall after renaming.

## Packaging for other players

The layout (and story file, and `.places` if you edited positions) is the best thing to share: no game files; the
other person builds it.

For a drop-in zip that needs no tools, after both installs:

```powershell
python kit\export.py <layout> --out <folder>
```

It writes the installed files, one zip, and (with a quest editor folder set) the added script lines. Know:

- The quest files are the game's **whole** module: install only what you are shipping first. They replace the
  player's and are not merged with other mods.
- Character and inventory files are built on the game's own. Publishing them is the owner's decision.
- The added-lines text lists insertions only, so the New Game change is not in it.
- It is for towns: the battle map list is not packaged.
- It refuses files that name this computer's user.
- Write the README: back up `Data\HARDLIFE\Quests`, extract, start a new game. Test the zip on a clean copy;
  that has not been done for the kit's example.
