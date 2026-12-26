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
