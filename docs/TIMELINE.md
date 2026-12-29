# Timeline

Newest first. Dates and commit ids are from the git history; "in the game" means seen running in 7.62 Hard Life.
The current state is in the [README](../README.md).

## 2026-12-28

- **Script and Lua capabilities** tried on a sandbox map and written up in
  [CAPABILITIES.md](CAPABILITIES.md): walking people, companions leaving and rejoining the squad, explosions,
  placing and destroying objects, and sound. Two kinds of Lua call crashed the game on the way (an encrypted object
  file, and `Play3dSound` with four arguments).
- **Played in the game:** Gorge Road (redesigned), Depot, Harbor and a 240 m town map with the town buildings, props
  and the game's vehicles. A long scripted story from New Game to its ending: conversations, calls, hiring, fights,
  timed police.
- **Confirmed in the game:** arrival at the chosen entry point (the earlier scattering is fixed), leaving through an
  exit, roof hiding and fast turns on the kit's buildings.
- **Own world map** seen in the game: picture, squares, hidden originals parked at sea, the army checkpoint removed,
  and an ambush on a town map. A 2048 picture wraps at 3840x2160; 4096 fixed it.
- Blank town maps under short names, street-plan tools, parallel builds, new signs and graffiti, a uniforms tool,
  guides for splitting the work among subagents.
- Long walking links through doors, walls and rock faces are removed; before this people walked through shut doors.
- Spawned squads are made to fight with `BecomeEnemy` and the active list; `BecomeHostile` had left them neutral.
- The dirt level and per-map shop names had never reached a built map (set after the textures were painted). Fixed.
- All documents rewritten to the current state; `docs/OVERVIEW.md` (the record of the first hand-made map) removed.

## 2026-12-26, later

- Larger, sloped battle maps: the first six were too small and flat. `mk_gorge` rebuilt at 200 m with `relief`, then
  redesigned from a plan (`docs/plans/ravine_road_v2.png`): ravine across the route, causeway, ford and gully.
- Fixed: the camera would not jump to a character or noise (grid speck beyond the camera box).
- Boundary hills drawn as one blended surface; tree cards off by default. The game's own vehicles can be placed.
- Editable geometry through Blender (`--save-mesh`, `--mesh`); not loaded in the game.
- Ground colours changed to sandy dirt and olive grass. Sparse walking grid first tried on Dead Drop (3,163 points
  against 30,518).
- AI behaviour studied by static reading of the program and data (`docs/AI.md`).

**Converting Brigade E5 maps (experimental)**

- `kit/e5port.py`, `scripts/e5pack.py` and `scripts/lha.py` read a map out of an installed copy of E5. One map
  converted, installed and opened in the level viewer. Striped patches on some ground, and not yet played:
  see "Converting a Brigade E5 map" in `KIT.md`.
- The light bake no longer lets flat ground overlays cast shadows.

**Dead Drop**

- A new original battle map, `layouts/mk_deaddrop.json`: see "Dead Drop" in `KIT.md`.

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
- The hand-made route that preceded the kit: the retail compiler's first test floor (2026-12-24); walking needed our
  own linked grid at y = -8.2 and a LEVELCAMPHYS box; the first town registration borrowed the Secret Sector's script
  object, replaced by each town's own (`kit/quest.py`).
