# The map kit: a layout file in, a level out

    python kit/make_map.py layouts/village.json --game "<game>" --work <folder without spaces>

Add `--view` to open it in the level viewer, `--install --sector 450 315` to add it to the world map, `--remove`
to take it out again. Needs Python 3, Blender (for the light baking) and your own copy of the game. About two
minutes per build.

| File | What it does |
|---|---|
| `layouts/*.json` | the map: size, hills, roads, buildings, scattered plants and props, lamps, entry points |
| `kit/assets.py` | 31 assets made from code (buildings, walls, rocks, plants, vehicles, props) |
| `kit/terrain.py` | ground, the hills around the map and the forest on them |
| `kit/walk.py` | walking points and fast-turn points at corners |
| `kit/lightmap.py`, `kit/bake.py` | light-map coordinates, then sun, moon and lamp light ([LIGHTING.md](LIGHTING.md)) |
| `kit/preview.py` | a contact sheet of every asset |
| `kit/build.py`, `kit/geom.py`, `kit/xmesh.py` | turn the layout into the compiler's source files |
| `kit/quest.py` | the town's script, characters, quests and enemies ([PIPELINE.md](PIPELINE.md)) |
| `kit/export.py` | package an installed map for other players ([PIPELINE.md](PIPELINE.md)) |

The assets are original shapes. Their textures are the game's own, referenced by name from the player's copy;
the only files built on the game's own are in the ready-made example,
`examples/river-village`. [STYLE.md](STYLE.md) records what the shipped maps measure like.

## The game's own vehicles

`ural`, `ural_tent`, `ural_open`, `willys`, `ford`, `uaz`, `btr`, `btr40`, `hilux`, `hummer` and `huey` can be
placed like any asset.  `kit/gamevehicles.py` reads each from `Data\HardLife.zip` when the map is built, so no
model is kept in the kit.  `make_map.py` takes the game folder from `--game`; when running `build.py` by itself
set `MAPKIT_GAME` if the game is not in the default Steam folder.  A built level holds a copy of the model: share
it only with people who own the game.  They are scenery: they cannot be driven, and whether shooting one damages
it has not been tried (it is not the game's destructible object).

`--save-mesh` copies these models into the `.glb` along with everything else, so do not commit or share a saved
mesh of a map that has them. The saved `meshes/mk_ravine.glb` in this repository was made before Ravine Road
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
installed layout, as for any battle map. E5 is looked for in the Steam folder next to the game's; set
`MAPKIT_E5` to its folder if it is elsewhere. The packs are the files in E5's `Media.pack` folder.

What carries over: meshes and their places, textures (those 7.62 does not have are copied into the game's
`Data\Media`), walking points and links, lamps, and building numbers. Battle positions and exits are chosen by
the converter. What does not: door portals, switches, animations, people and quests.

State of the one map converted so far (`A6_SmugOutPost`): it compiles, lights, installs and opens in the level
viewer (`scripts/view_level.ps1`). Known faults and untested points:

- Some large ground triangles show dark stripes. Cause not found: they stay with E5's road overlays removed
  and with sun shadows turned off. A mismatch in light-map coordinates is the unproven suspect.
- Not yet played: walking, cover, fighting, building interiors and the camera are unchecked.
- No other E5 map has been tried.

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

Walking is one layer: a character cannot go both over and under a bridge, so bridges are solid causeways.
Slopes over about 39 degrees cannot be walked.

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
