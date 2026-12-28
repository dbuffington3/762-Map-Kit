# Timeline

Newest first. Dates and commit ids are from the git history; "in the game" means seen running in 7.62 Hard Life.
The current state is in the [README](../README.md).

## 2026-12-28

- **Played in the game:** Ravine Road (redesigned), Depot Nine, Harbour Seven and a 240 m town map with the town
  buildings, props and the game's vehicles.
- A long scripted story played from New Game to its ending: conversations, calls, hiring, fights, timed police.
- **Confirmed in the game:** arrival at the chosen entry point, leaving through an exit, and fast turns on the
  kit's buildings.
- Items marked "not yet played" or "not yet seen" below were written before these runs; the README has the current
  state.

## New on 2026-12-26, after the last commit

- Larger, sloped battle maps. The owner found the first six too small and flat next to the game's own.
  `mk_ravine` was rebuilt at 200 m with a new `relief` layout key. Played: the slopes and walking routes worked, but
  cover was sparse and the ravine posed no tactical problem. The other five are still 96 m.
- **Ravine Road redesigned** from a plan (`docs/plans/ravine_road_v2.png`): the ravine now cuts across the route,
  with a causeway, a ford and a gully, a paved road, houses on both sides, walls and wrecks. New layout keys
  `sheer`, `roads[].flat` and `surface`, `channels[].bridges` and `ramps`, `exits`. Not yet played.
- **Fixed:** the camera would not jump to a character or a noise on any kit map (grid speck beyond the camera
  box, `docs/FORMATS.md`). Confirmed on `mk_ravine`; the other maps were rebuilt with it and have not been tried.
- Boundary hills: the tree and leaf cards are off by default (`forest` brings them back) and the hills are one
  surface blending grass, rock and undergrowth. Not yet seen in the game.
- The game's own vehicles (Ural, Willys, Ford, UAZ, BTR, Hilux, Hummer, Huey) can be placed, and replaced the
  kit's trucks in the layouts. Not yet seen in the game.
- Agent guide with sample prompts (`docs/AGENT-MAPS.md`).
- Editable geometry: `make_map.py --save-mesh` writes `meshes\<name>.glb` and `<name>.mesh.json` for Blender,
  `--mesh` builds from an edited one (`kit/meshfile.py`). Tried through Blender, not yet loaded in the game.

**Converting Brigade E5 maps (experimental)**

- `kit/e5port.py`, `scripts/e5pack.py` and `scripts/lha.py` read a map out of an installed copy of E5. One map
  converted, installed and opened in the level viewer. Striped patches on some ground, and not yet played:
  see "Converting a Brigade E5 map" in `KIT.md`.
- The light bake no longer lets flat ground overlays cast shadows.

**Dead Drop**

- A new original battle map, `layouts/mk_deaddrop.json`: see "Dead Drop" in `KIT.md`. Not yet played.

## 2026-12-26

**Gained**

- **First ambush on a kit map in the game:** an ambush loaded Coffee Terraces.
- Tick boxes in the editor for the kit's own battle maps: unticking one keeps it installed but leaves it out of
  the game's list (`81dd49c`).
- Notes on registering a map from Lua in an existing save: the map can be added and the squad placed, but no
  squad interface appears, so it cannot be played (`81dd49c`).

**Fixed**

- Every ambush loaded "Jungle Road" (`d3603b8`). Two rules of the game: names in `RandPatterns.ini` must be upper
  case, and a battle map's sector file must be called `Random_<name>.ini`. `quest.py` now also installs the
  script first, so a running game is refused before anything else is touched.
  Saves made before this install still show the old behaviour: start a new game.

## 2026-12-25

**Battle maps and editor** (`ebd70d3`)

- Six battle maps: Dry River Crossing, Ravine Road, Ruined Mission, Coffee Terraces, Logging Camp, Old Quarry.
  Compiled, installed and loaded in the game's level viewer.
- Sector editor in the browser: positions, entry points, patrol routes, the battle map list.
- Walking patrols. A route drawn in the editor was walked by two bandits in River Village (started by a
  temporary test hook).
- Several battle maps in one install.

**Sharing** (`919d6b6`, `cb03625`, `2bb0839`, `0e6c0c1`, `a6f61c5`)

- River Village as a ready-made example: one zip that extracts into the game folder.
- `kit/export.py`, which packages an installed map.

**The first town with a quest** (`64b0e06`, `0bf044b`, `94292f3`)

- `kit/quest.py`: a town script object, character, quest and enemies from the layout file.
- Fixed a crash on arriving at night (a moon light map must have no header).
- **River Village played in a new game from arrival to reward.**
- `scripts/crashcatch.py`, to record why the game dies.

**The map kit** (`e2c53fa`)

- One layout file to a lit, walkable level with original assets: sun, moon and lamp light, the surrounding
  hills, ground blending, walking and turn points, world-map sector files.
- Measurements of the shipped maps to match them against.

**The start** (`d7b932c`, `06c0c5e`)

- First commit: an original map compiled with the compiler still inside the game and put on the world map
  (Shanty Town). Walking, buildings and fast turns were confirmed on it in the game.
