# The map kit: a layout file in, a level out

```
python kit/make_map.py layouts/village.json --game "<game>" --work <folder without spaces>
```

`--view` opens the result in the game's level viewer, `--install` copies it into the game, `--sector X Y` (with
`--install`) puts a town on the world map at that position, and `--remove` takes the files out again. The game must
not be running.

You need Python 3 with numpy, PowerShell 7 (`pwsh`), Blender (for the light baking; set `BLENDER` if it is not in
Program Files) and your own copy of the game. A small map takes a few minutes; a large town about 14.

Layouts that use town prefabs should be built with `kit/urban_make_map.py` (same options), see
[URBAN.md](URBAN.md). To build many maps at once use `kit/build_all.py`; to rebuild a campaign (maps, quest script,
world map) use `kit/rebuild_all.py` (only its `--dry-run` has been tried).

## The tools

| File | What it does |
|---|---|
| `layouts/*.json` | the maps |
| `kit/build.py`, `kit/geom.py`, `kit/xmesh.py` | turn a layout into the compiler's source files |
| `kit/assets.py` | buildings, walls, rocks, plants, props and large-hall pieces made from code |
| `kit/gamevehicles.py` | the game's own vehicles, read from your copy |
| `kit/terrain.py`, `kit/textures.py` | ground and boundary hills; textures drawn by the kit |
| `kit/walk.py`, `kit/walk_decks.py`, `kit/thin.py` | walking and fast-turn points; decks and stairs; sparse grids |
| `kit/minimap.py` | the in-game map picture, the level seen from above |
| `kit/lightmap.py`, `kit/bake.py` | sun, moon and lamp light ([LIGHTING.md](LIGHTING.md)) |
| `kit/check_map.py` | checks named places without a compile; lists the longest views, for information |
| `kit/cover_check.py` | can a squad get to every enemy from cover to cover, by two ways? Layout keys `place_type`, `bare_limit`, `ways`, `open_shots`, `open_ground` (its head explains them) |
| `kit/preview.py` | a contact sheet of assets (run inside Blender) |
| `kit/meshfile.py` | `--save-mesh` / `--mesh`: edit the geometry as a `.glb` |
| `kit/plan.py`, `kit/plan_draw.py`, `kit/urban_mockup.py` | street-plan mock-ups and their conversion to layouts ([URBAN.md](URBAN.md)) |
| `kit/blank_layout.py` | a town layout stripped of its story, as a battle map |
| `kit/fog.py` | pushes the game's haze back |
| `kit/editor.py` | positions, patrol routes and the random battle list ([EDITOR.md](EDITOR.md)) |
| `kit/quest.py`, `kit/storylib.py`, `kit/safehouse.py` | town script, characters, quests, stories ([PIPELINE.md](PIPELINE.md)) |
| `kit/export.py` | package an installed map for other players ([PIPELINE.md](PIPELINE.md)) |
| `kit/characters.py`, `kit/characters_uniforms.py` | new faces and faction clothes ([CHARACTERS.md](CHARACTERS.md)) |
| `kit/worldmap.py` | a new world map ([WORLDMAP.md](WORLDMAP.md)) |
| `kit/e5port.py`, `kit/e5open.py`, `kit/e5spots.py` | convert a Brigade E5 map (below) |

The kit's own assets are original shapes that name the game's textures. Some assets (the `game_*` pieces,
vehicles and several props) are the game's own models, copied into the built level from your copy.
[STYLE.md](STYLE.md) records what the shipped maps measure like.

## Folders, set once

`python kit/settings.py --game <folder> --work <folder> --questkit <folder> [--e5 <folder>]` writes `mapkit.ini`
in the kit's top folder. Tools take the command-line option first, then `MAPKIT_GAME` / `MAPKIT_WORK` /
`MAPKIT_QUESTKIT` / `MAPKIT_E5`, then that file. `python kit/settings.py` alone shows what is in force.
The work folder's `src`, `out`, `pack`, `media` and `textures` subfolders are deleted on every build.

The kit's textures are installed as packed `.dds` with every smaller size ready made (`kit/texpack.py`), which the game
loads much faster than plain `.tga`. `MAPKIT_PACK_TEXTURES=0` in the environment turns it off.

## The layout file

Coordinates are metres from the middle of the map, x east, z north. `yaw` is in degrees: 0 faces north, 90 east.
Only `name` is required. `layouts/village.json` is a worked example.

| Key | Meaning (default) |
|---|---|
| `name`, `title`, `description` | file name of the level; shown name and text of the sector |
| `size` | side of the playable square (96) |
| `seed` | random seed for scatter and options left out (1) |
| `place` | `[{asset, at: [x, z], yaw, options}]` |
| `rows` | `[{asset, from, to, step (2), yaw (90), gaps: [[from, to]], options}]`: a line of one asset |
| `scatter` | `[{assets: [...], count, area: [x0, z0, x1, z1], spacing (0.6), turn: "any" or right angles, on_roads, options}]` |
| `lamps` | `[{at, height (2.4), range (8), colour [255, 190, 110], intensity (1.5)}]` |
| `start` | where the offline reachability check starts, and near where it counts places as reachable |
| `entries` | `[[x, z]]` where a squad arrives (default: the middle of each side) |
| `exits` | `[[x, z]]` exit places, when they differ from `entries` |
| `map_places` | `[[x, z, width, depth, "Name"]]`: a named rectangle on the in-map minimap, shown on mouse-over. Untested in game |
| `battle_places` | `{guard, sniper, machinegunner, commander, defend, skirmish, attack: [[x, z]]}` for battle maps |
| `patrols` | `[{name, nodes: [[x, z]], walkers}]`: patrol routes; `walkers` puts bandits on one route |
| `game` | world-map and script data: `id`, `battle`, `world: [x, y]`, `places`, `npcs`, `quests`, `new_game`, `visit`, `visit_foes`, `safehouse`, `safehouse_doors` ([PIPELINE.md](PIPELINE.md)) |
| `working_doors` | `[x, z, radius]`: doors further off stand open and do not work |
| `dirt` | ages signs and graffiti: 0 well kept, 1 worn (default), 2 slum or war |
| `e5`, `open` | convert an E5 map (below) |

A battle place or patrol node that is blocked or unreachable is moved to open ground, and the build says so.
`game.places` are used as written (an optional third number is height above the ground): check them with
`python kit/check_map.py <layout> <scratch>`.

### Ground

| Key | Meaning |
|---|---|
| `hills` | `[[x, z, radius, height]]` inside the square |
| `relief` | `[[width, height]]`: layers of rolling ground |
| `rough` | scales small unevenness (1). Use 0 for paved places: every uneven triangle costs light-map space |
| `peak` | height of the boundary hills (46) |
| `roads[]` | `points`, `width` (3); `flat: true` levels the ground across it; `surface` lays a strip of that texture along it. On a height field, every road 3 m or wider is levelled across by itself; `"level": false` says it is paving, not a street (a square, an apron), and leaves the ground alone |
| `channels[]` | `points`, `width` (6), `bank` (2), `depth` (2.5): a ravine or dry bed |
| `channels[].bridges` | `{from, to, width (10), edge (2)}`: leave the ground whole there (a causeway) |
| `channels[].ramps` | `{points: [rim, ..., floor], width (4)}`: a way down |
| `channels[].fords`, `ford_bank` | `[[x, z, radius]]`: where the banks lengthen to `ford_bank` (9) |
| `plateaus[]` | `{area: [x0, z0, x1, z1], high, edge (2), ramps: [{from, to, width}]}`: a raised (negative: sunk) block with steep sides |
| `sheer` | `true`: no walking points on cliff faces, ground drawn every 1 m |
| `forest` | `true`: tree and leaf cards on the boundary hills (off by default) |
| `deep` | north-south size of a town map less deep than wide (`size`): how far the camera goes |
| `textures` | `flat`, `grass`, `rock` texture names |
| `blend`, `blend_textures` | ground blending on (`true`); its three textures (grass, sandy dirt, brown soil) |
| `hill_textures` | the three of the boundary hills (grass, rock, undergrowth) |

The ground is one height grid: nothing can go both over and under a terrain bridge, so `channels[].bridges` are
solid. Very steep ground cannot be walked. Roads, channels and the rest are shown together in
`layouts/mk_gorge.json` (designed from [plans/ravine_road_v2.png](plans/ravine_road_v2.png)).

### Very large maps and halls

A level can number only 65535 walking points; the build stops above that.

| Key | Meaning |
|---|---|
| `spacing` | 2: one walking point per 2 x 2 m where nothing solid stands, 1 m elsewhere |
| `sparse` | `true`: thin the grid and link any two points with a clear straight walk (up to 45 m, ground within 15 cm of the line) |
| `indoors` | `true`: fighters' starting places may be under a roof |

`sparse` keeps turn points, doorways, a spaced set indoors and beside cover, extra points on slopes and just enough
in the open, much as the game's own levels are laid out. Fighters are still placed by the full grid, and decks keep
their own dense points. Use it for anything large.

A light map has up to 12 pages of 512 x 512, and up to 24 for a map too busy for that. Beyond that the build stops
(`layouts/mk_garages.json` currently does).

## Assets

| Group | Names |
|---|---|
| climbing | `stairs`, `catwalk`, `catwalk_stairs`, `perch` |
| docks | `hall`, `warehouse`, `rack`, `crate_row`, `barrier`, `stack`, `open_box`, `gantry`, `ship`, `forklift` |
| buildings | `shack`, `house`, `block_house`, `longhouse` |
| structures | `stall`, `watchtower`, `well`, `container` |
| walls | `plank_fence`, `tin_fence`, `stone_wall`, `sandbags`, `ruin_wall` |
| ruins | `ruin`, `column`, `logstack`, `stump` |
| rocks | `boulder`, `rock_cluster`, `pebbles` |
| plants | `jungle_tree`, `palm`, `banana`, `bush`, `grass_tuft`, `log` |
| props | `crates`, `stash_crate`, `drums`, `tyres`, `pallets`, `table`, `woodpile`, `washing`, `campfire` |
| vehicles | `pickup`, `truck`, and the game's own below |

Town pieces are listed in [URBAN.md](URBAN.md) and [ASSETS-URBAN.md](ASSETS-URBAN.md).

![The kit assets](images/kit-assets.png)

### The game's own vehicles

`ural`, `ural_tent`, `ural_open`, `ural_civ`, `willys`, `ford`, `uaz`, `gaz`, `benz`, `chevi`, `police`, `unimog`,
`btr`, `btr40`, `hilux`, `hummer`, `huey`. Each is read from `Data\HardLife.zip` when the map is built. A built
level holds a copy of the model, so share it only with people who own the game. They are scenery: they cannot be
driven, and whether shooting one damages it is untested. A `.glb` written by `--save-mesh` contains the copies too.

### Catwalks, stairs and halls

- `stairs`, `catwalk`, `catwalk_stairs` and `perch` record their walking surfaces; walking points are laid on them
  at their true height, with the ground underneath still walkable. `catwalk` takes `gap` and `left_gap`, stretches
  of rail left out where another catwalk joins. A flight's foot must be within 0.45 m of the ground.
- The kit uses no ladders.
- `hall` is one enormous roofed room (walls, doors, columns, trusses, strips of skylight). Parts of a building over
  48 m across are cut into 24 m squares. `layouts/mk_depot.json` is built from these pieces; that map has been
  played.
- Untested as separate behaviour: the computer's use of stairs, shooting from and at decks, and whether the guard
  panels (`panel`: steel or wood) stop bullets. The kit writes no lamp light for characters.

## Installing: sectors and scripts

`--install --sector` only adds the world-map square. A sector also needs its town script before the game puts a
squad in it: run `kit/quest.py` with every installed layout ([PIPELINE.md](PIPELINE.md)). A battle map needs
`"game": {"battle": true}`; see [EDITOR.md](EDITOR.md) for the random battle list and for deleting a map.
`"visit": [x, y]` in a battle map's `game` section gives it a second, visible square you can travel to, with
optional `"visit_foes": [{"place": ..., "count": ...}]`. It copies the installed positions, so run `quest.py` again
after rebuilding the map. The square's name is the map's title with " grounds" added: two sectors with one name are
loaded together by the game, and then nobody on the square can turn on the squad. A new game is needed for a changed
name.

## Night, haze and the map picture

- `python kit/fog.py` writes a loose `Data\INI\ENVIRONMENT\SKY.INI` with the haze starting at 180 m instead of
  80 (`--start`, `--end`; `--remove` undoes it). It changes every map in the game.
- Lamps burn at every hour. For a night with lit and dark places use a few pools of lamps, not an even spread.
- The map picture is drawn from the level's triangles; upper floors and roofs of buildings are left off.

## Converting a Brigade E5 map (experimental)

`kit/e5port.py` reads one map out of your own installed copy of Brigade E5 and writes it as level source. Nothing
from E5 is in this repository, and a converted map is for your own game: do not share or commit the built files.

```json
{"name": "e5_smugoutpost", "title": "Smugglers outpost (E5)", "e5": "A6_SmugOutPost",
 "game": {"id": "E5SmugOutpost", "battle": true}}
```

Then `python kit/make_map.py layouts/e5_smugoutpost.json --game <game> --install` and `kit/quest.py` as for any
battle map. E5 is looked for in the Steam folder next to the game's; set `MAPKIT_E5` if it is elsewhere. The map
names are the packs in E5's `Media.pack` folder.

What carries over: meshes and their places, each face's texture (those 7.62 lacks are copied into `Data\Media`),
walking points and links, lamps and building numbers. The converter chooses battle positions and exits. Door
portals, switches, animations, people and quests do not carry over; E5 doors become pictures that characters walk
through.

`"open": true` turns plain box-shaped closed houses into enterable ones: openings where the frames are, inner
walls, floors, stairs, partitions, turn and walking points. A door opens only where E5's walking grid reaches it.
Some corners lack turn points.

Status: converted maps have been played only in part and are of uneven quality. The opened buildings and the
current converter's fixes are untested in game. Dark stripes on some ground triangles are unexplained.

## Dead Drop

`layouts/mk_deaddrop.json` is a 180 m battle map with a full walking grid; `layouts/mk_deadlite.json` is the same
map with `sparse`. A smugglers' yard stands east of a gully with a fallen road bridge, with three ways across.

## Known limits

- A destroyed object leaves its shadow behind.
- Loot placed on maps and loading-screen pictures are untested.
- Geometry edited in Blender (`--mesh`) has not been loaded in the game.
