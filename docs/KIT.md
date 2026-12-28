# The map kit: a layout file in, a level out

    python kit/make_map.py layouts/village.json --game "<game>" --work <folder without spaces>

Add `--view` to open it in the level viewer, `--install --sector 450 315` to add it to the world map, `--remove`
to take it out again. Needs Python 3, Blender (for the light baking) and your own copy of the game. About two
minutes per build.

| File | What it does |
|---|---|
| `layouts/*.json` | the map: size, hills, roads, buildings, scattered plants and props, lamps, entry points |
| `kit/assets.py` | 61 assets made from code (buildings, walls, rocks, plants, vehicles, props) |
| `kit/terrain.py` | ground, the hills around the map and the forest on them |
| `kit/walk.py` | walking points and fast-turn points at corners |
| `kit/walk_decks.py` | walking points and turn points on catwalks and stairs |
| `kit/thin.py` | `sparse` maps: fewer walking points and longer links |
| `kit/minimap.py` | the in-game map picture, the level seen from above in its textures' colours |
| `kit/textures.py` | textures the kit draws itself (concrete, corrugated sheet) |
| `kit/fog.py` | pushes the game's fog back, for every map; `--remove` undoes it |
| `kit/e5port.py`, `kit/e5open.py`, `kit/e5spots.py` | convert an E5 map, open its solid buildings, place its squads |
| `kit/lightmap.py`, `kit/bake.py` | light-map coordinates, then sun, moon and lamp light ([LIGHTING.md](LIGHTING.md)) |
| `kit/preview.py` | a contact sheet of every asset |
| `kit/build.py`, `kit/geom.py`, `kit/xmesh.py` | turn the layout into the compiler's source files |
| `kit/quest.py` | the town's script, characters, quests and enemies ([PIPELINE.md](PIPELINE.md)) |
| `kit/export.py` | package an installed map for other players ([PIPELINE.md](PIPELINE.md)) |

The assets are original shapes. Their textures are the game's own, referenced by name from the player's copy;
the only files built on the game's own are in the ready-made example,
`examples/river-village`. [STYLE.md](STYLE.md) records what the shipped maps measure like.

## Folders, set once

`python kit/settings.py --game <folder> --work <folder> --questkit <folder> [--e5 <folder>]` writes `mapkit.ini`
in the kit folder.  The tools read the command-line option first, then `MAPKIT_GAME` / `MAPKIT_WORK` /
`MAPKIT_QUESTKIT` / `MAPKIT_E5`, then that file, so the options in the commands below can be left out.

## The game's own vehicles

`ural`, `ural_tent`, `ural_open`, `willys`, `ford`, `uaz`, `btr`, `btr40`, `hilux`, `hummer` and `huey` can be
placed like any asset.  `kit/gamevehicles.py` reads each from `Data\HardLife.zip` when the map is built, so no
model is kept in the kit.  `make_map.py` takes the game folder from `--game`; when running `build.py` by itself
set `MAPKIT_GAME` if the game is not in the default Steam folder.  A built level holds a copy of the model: share
it only with people who own the game.  They are scenery: they cannot be driven, and whether shooting one damages
it has not been tried (it is not the game's destructible object).

`--save-mesh` copies these models into the `.glb` along with everything else, which is fine to commit or share:
it is only usable by people who already own the game. The saved `meshes/mk_ravine.glb` in this repository was made before Ravine Road
got its vehicles and new ground, so building from it gives the older map.

## Converting a Brigade E5 map (experimental)

`kit/e5port.py` reads one map out of your own installed copy of Brigade E5 and writes it as level source for
the kit, so it compiles and installs like any other map. Nothing from E5 is in this repository, and a converted
map is for your own game: do not share the built files or commit them.

A layout names the E5 pack:

```json
{"name": "e5_smugoutpost", "title": "Smugglers outpost (E5)", "e5": "A6_SmugOutPost",
 "game": {"id": "E5SmugOutpost", "battle": true}}
```

Then `python kit/make_map.py layouts/e5_smugoutpost.json --game <game> --install`, and `kit/quest.py` with every
installed layout, as for any battle map. To also walk into a battle map, add `"visit": [x, y]` to its `game`
section: `quest.py` then puts a second, visible square there over the same level (world map 0 to 500, y down;
River Village is at 450 315). It copies the map's installed positions, so run it again after rebuilding the map.
`"visit_foes": [{"place": "<patrol route or place name>", "count": 9}]` puts hostile squads on that square.
E5 is looked for in the Steam folder next to the game's; set
`MAPKIT_E5` to its folder if it is elsewhere. The packs are the files in E5's `Media.pack` folder.

What carries over: meshes and their places, each face's own texture, textures (those 7.62 does not have are copied
into the game's `Data\Media`), walking points and links, lamps, and building numbers.  Battle positions and exits
are chosen by the converter.  What does not: door portals, switches, animations, people and quests.

- **Rooms you can see into.**  Parts E5 tags `INNER` are drawn only with the camera or a merc inside.  All but the
  smallest part of each building are untagged, so windows and rooms show from outside.
- **Lamps** are warmed.  E5's wide, dim, tinted outdoor lamps (its own moonlight) are left out.
- **Spawn places** need open sky and room around them, and are set just above the ground (`e5spots.py`).
- **Doors** are pictures, not working doors: characters walk through them.

### Making solid buildings enterable (`"open": true`)

Many E5 houses are closed boxes with door and window frames laid on.  `"open": true` in the layout cuts real
openings where the frames are, adds an inner wall, floors, stairs, some partitions, fast-turn points and walking
points.  A door opens only where E5's walking grid can be reached from it.  Only plain boxes are recognised.
Enemy placement is not changed.  On Horta it opens four buildings and adds under 1% to the triangles.  Known
gaps there: one building has one floor, one has one door, one has no windows, and some corners have no turn point.

State: 42 maps converted.  Played in part: the urban ones are usable but plain, the others poor.  Faults seen in the
game and since changed in the converter (rebuild a map to get them): wrong textures, interiors invisible from
outside, odd night lamps, squads set down inside geometry or under the map.  None of those changes, nor the opened
buildings, has been checked in the game yet.  Dark stripes on some ground triangles are still unexplained.

## Dead Drop (`layouts/mk_deaddrop.json`)

An original 180 m battle map: a smugglers' yard on raised ground, east of a gully where the road bridge has
fallen. The squad starts in the west. Three ways over: under the broken span (short, overlooked), a goat path to
the north (narrow) and a ford to the south (wide, the long way). The plan check found each one crosses on its own
and that shutting all three cuts the far side off; all 5 buildings can be entered. It loads in the level viewer.
It has not been played, 15 of its 803 turn points have no way in, and the compound has only been partly looked
over in the game.

## Ground colours

The open ground is sandy dirt and olive jungle grass, about half each, in soft patches, with bare earth on
roads and around buildings. `blend_textures` in a layout changes the three textures (grass, sandy dirt, brown
soil) and `hill_textures` those of the hills around the map. A map built before this change keeps the old
bright green until it is rebuilt.

## Terrain keys for tactical maps

`rough` (default 1) scales the small unevenness of open ground.  Set 0 for paved places: every uneven triangle is a
surface of its own in the light map, and a large map can hold only so many before the build stops.

`layouts/mk_ravine.json` uses all of these; [plans/ravine_road_v2.png](plans/ravine_road_v2.png) is its design.

| Key | Meaning |
|---|---|
| `relief` | `[[width, height], ...]`: layers of rolling ground |
| `sheer` | `true`: no walking points on cliff faces, and the ground is drawn every 1 m so walkers stand on it |
| `roads[].flat` | level the ground across the road |
| `roads[].surface` | texture name: lay a paved strip along the road (the game's `ground_asphalt_06`) |
| `channels[]` | `points`, `width`, `bank`, `depth`: a ravine; a `bank` of about 2.4 m for 6 m depth cannot be climbed |
| `channels[].bridges` | `{from, to, width, edge}`: leave the ground whole there (a causeway) |
| `channels[].ramps` | `{points: [rim, ..., floor], width}`: a way down |
| `plateaus[]` | `{area, high, edge, ramps}`: a raised block with sides too steep to climb |
| `forest` | `true`: stand tree and leaf cards on the boundary hills (off by default: they look rough from above) |
| `hill_textures` | three texture names for the boundary hills: grass, rock, undergrowth |
| `exits` | `[[x, z]]`: exit places of a world-map or battle sector, when they differ from `entries` |

The ground grid is one layer: a character cannot go both over and under a terrain bridge, so bridges are solid
causeways.  Slopes over about 39 degrees cannot be walked.

## Very large maps and halls

A level can number only 65535 walking points, and the build stops above that.

| Key | Meaning |
|---|---|
| `spacing` | 2: one walking point per 2 x 2 m wherever nothing solid stands in the square, 1 m elsewhere |
| `indoors` | `true`: fighters' starting places may be under a roof |
| `sparse` | `true`: thin the walking points and link any two with a clear straight walk (see below) |

### Sparse walking points

The kit's grid has a point every metre, linked to its neighbours.  The shipped levels are laid out differently:
Sagrada has 2,660 points, each linked to about 33 others, typically 22 m away and up to 219 m.  `sparse` follows
them: it keeps turn points, doorways, a spaced set indoors and beside cover, and just enough in the open, then
links points that have a clear straight walk between them (up to 45 m), with the ground never more than 15 cm
from the line.  Slopes get extra points, and short walks that became long ways round are put back.  Fighters are still placed by the
full grid.  `layouts/mk_deadlite.json` is Dead Drop built this way: 3,163 points instead of 30,518.  Tried in the
game: orders work and mouse hitching is gone or much reduced.  Catwalks and stairs keep their own dense points.

## Night, fog and the map picture

- `python kit/fog.py` writes a loose `Data\INI\ENVIRONMENT\SKY.INI` that starts the fog at 180 m instead of 80 m.
  It changes every map in the game.
- Lamps burn at every hour.  For a night with lit and dark places, use a few pools of lamps and one over each door,
  as `layouts/mk_depot.json` does, rather than an even spread.
- The map picture is drawn from the level's own triangles; upper floors and roofs of kit buildings are left off.

`hall` (in `docks`) is one enormous roofed room: walls, doors, columns, trusses and a roof with strips of skylight.
Things are scattered inside it.  Big buildings are cut into 24 m squares, and the camera box rises above the
highest roof.  A map too large for 12 light-map pages gets up to 24.  `layouts/mk_depot.json` is such a map.
Not yet tried in the game: the roof hiding, the camera under a 23 m roof, and how characters look indoors (lamp
light on characters, `LMPInfo`, is not written by the kit).

## Catwalks and stairs

`stairs`, `catwalk` and `catwalk_stairs` record their walking surface, and the build lays walking points on it at its
true height, with the ground underneath still walkable.  `perch` is containers with a flight up and a screen along
one side of the top.  A catwalk takes `gap` and `left_gap`, stretches
of rail left out where another catwalk joins.  Shipped levels need nothing more: no building number, level
group or `StairEdges` entry (those are for ladders, which the computer's fighters use badly; use stairs).

- A flight's foot must be within 0.45 m of the ground, so give it level ground.
- The guard panels are half cover.  Steel stops bullets (two faces), a single wooden panel does not; read from the
  program, not yet tried in the game.
- Not yet tried in the game: walking up and along, walking underneath, the computer's use of the stairs, shooting
  from and at a deck.

## Tested with the demo map (`layouts/village.json`, 2026-12-25)

- Level viewer: ground blending, buildings, plants, hills, sun shadows.
- Game: loads with a squad, night lamps show, a mercenary walks where ordered.
- Build check: every walking point reachable, every turn point has a way in.
- New game: the village entered from the world map at night, the character met, the quest taken and its bandits
  spawned and the reward paid ([PIPELINE.md](PIPELINE.md)). An earlier crash on arriving at night was a wrongly written moon light map.

## The battle maps

`layouts/mk_riverbed, mk_ravine, mk_mission, mk_terraces, mk_logging, mk_quarry.json`: see
[PIPELINE.md](PIPELINE.md#several-battle-maps).

## Not tested or not done

- Fast turns have not been tried in the game on the new buildings.
- A sector needs a quest-script object before the game places a squad in it (AGENTS.md section 9). `--sector`
  only adds the world-map square; without the script the map loads with no squad and no interface.
- The test run used the `SectorToLoad` redirect with a squad moved in by `scripts/testsave.py`.
- Destroying an object leaves its shadow behind.

## The assets

![The kit assets](images/kit-assets.png)

## Named places on the minimap

`"map_places": [[x, z, width, depth, "Name"]]` in a layout (metres) names a rectangle of the in-map minimap: the name
shows when the mouse is over it.  `make_map.py --install` writes it into the sector's `.ini`.  Read in the engine's
code and shipped sector files; not yet checked in game.  No call that draws a visible pin there has been found.
