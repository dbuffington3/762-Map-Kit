# Urban pieces and textures

Prefabs and textures for Latin American towns, from tidy to shelled. They are in new files; nothing else in the
kit changed.

| File | What it does |
|---|---|
| `kit/urban_textures.py` | textures drawn by code; registers them with the kit when imported |
| `kit/urban_prefabs.py` | parametric buildings, streets, walls, furniture; registers them in `assets.ASSETS` |
| `kit/urban_build.py` | `build.py` with the above registered: `python kit/urban_build.py <layout.json> <work>` |
| `kit/urban_make_map.py` | `make_map.py` the same way (same options); not yet run |
| `kit/urban_check.py` | walk-grid checks for single prefabs or a whole layout |
| `kit/urban_preview.py` | the preview sheet, rendered headless in Blender |

`kit/build.py` imports the prefabs, so the ordinary `build.py` and `make_map.py` know these names. The `urban_`
wrappers also write any urban texture a layout names in `roads[].surface`, `blend_textures` or `hill_textures`.
`preview.py` and `editor.py` have not been looked at for this.

Layout files name the prefabs like any asset:

```json
{"asset": "shop_house", "at": [-10, 10.5], "yaw": 180, "options": {"sign": "PANADERIA LA CEIBA"}}
```

A prefab's front is +z; `"yaw": 180` turns it to face south. Sizes below are metres. Options left out are picked
from the layout's seed.

## Laying out a town

- Set `"rough": 0` and leave `relief` flat under paved areas. Buildings flatten their own ground; `street`,
  `paving`, walls and `city_block` do not, so `street` and `paving` are for flat ground only. On a slope use
  `roads[].surface` with an `asphalt_*` or `cobbles` texture name (full name, e.g. `ground_mku_cobbles`).
- Urban textures can also be named in `blend_textures`.
- Keep about 1.5 m between a roof stair and the next thing, then run
  `python kit/urban_check.py --layout <layout.json> <scratch>`. It lists walking points nobody can reach and
  wall corners without a turn point. `build.py` itself only reports a building nobody can enter.
- A level holds 65535 walking points and the dense grid is one per square metre: up to about 240 x 240 m
  without `"sparse": true` or `"spacing": 2`.
- Do not put a `street` under another at the same height; lay the crossing with `paving` at `lift` 0.03 and
  `asphalt_zebra` strips at 0.045, as the demo does.

## Buildings

All are enterable except `city_block`. Walls are 3 m a storey; upper storeys are painted walls nobody can enter,
and the game should hide them with the roof. "Exits" is what `urban_check.py` found: the number of outside doors
each of which, alone, lets a fighter into the building.

| Prefab | Options (defaults) | Exits | What it is |
|---|---|---|---|
| `shop_house` | `w=7, d=9, storeys=2, colour, wear, sign, awning, roof='flat'` (`'tile'`), `access=False, side_windows=False` | 2 | shop and store room; `access=True` needs `storeys=1`, `d >= 7`, and 1.35 m free on its right |
| `roof_house` | `w=6, d=8, colour, wear` | 2 | two rooms, outside stair to a flat roof with a parapet |
| `colonial_house` | `w=15, d=14, colour, wear` | 3 | rooms round an open patio, tiled roof; at least 13 x 13 |
| `apartment` | `w=14, d=11, storeys=3, colour, wear` | 3 | four flats off a hallway with an exit at each end, plus the front door |
| `office_block` | `w=16, d=12, storeys=3, colour, wear, sign` | 3 | five rooms off a through hallway |
| `brick_warehouse` | `w=18, d=13, high=5, brick, roof, sign` | 3 | great doors front and back, side door, stacks |
| `church` | `w=10, d=18, high=6, colour, wear, tower=True` | 3 | nave with pews; the tower adds 3.2 m on the right |
| `corner_bar` | `w=8, d=7.5, storeys=2, colour, wear, sign` | 3 | doors to two streets (front and right) and the yard |
| `gas_station` | `w=8, d=5.5, colour, wear, sign` | 2 | shop, then canopy and pumps reaching 11 m in front of it |
| `city_block` | `w=9, d=10, storeys=3, colour, ground='shopfront'` (`'windows'`, `'boarded'`), `upper, roof, signs=1` | none | solid mass to wall in a street; the cheapest way to make a town dense |

`colour`: `white cream ochre terracotta rose blue green yellow grey turquoise`. `wear`: `clean worn wrecked`.
`sign`: one of `urban_textures.SIGNS` (16 invented names). `awning`: `red blue green yellow none`.
`brick`: `red brown sooty`. `roof` (warehouse): `galv rust red green blue`.

## Ruins (open to the sky; not buildings to the game)

| Prefab | Options | What it is |
|---|---|---|
| `ruined_house` | `w=8, d=9, colour, high=3.4, corner=6` | broken walls, two doorways and a breach, one tall corner, rubble |
| `ruined_block` | `w=12, d=10, colour, storeys=3` | the same with burnt upper faces and hanging floors |
| `ruined_church` | `w=10, d=16, colour` | uneven nave walls, the front still up, a tower stump |
| `rubble_pile` | `radius=1.6, high=1, burnt=False` | a mound; blocks its middle |

For a damaged but roofed building use `wear='wrecked'`.

## Market, walls, stairs

| Prefab | Options | What it is |
|---|---|---|
| `market_stall` | `cloth, wide=2.4` | canvas roof and a knee-high table |
| `market_stalls` | `count=4, rows=2, spacing=3.4, aisle=3` | rows facing each other |
| `street_cart`, `kiosk` | `kiosk: colour, sign` | cart and umbrella; solid booth, full cover |
| `compound_wall` | `length=8, high=2.4, colour, wear, top='glass'` (`'rail'`, `'tile'`, `'none'`) | yard wall |
| `gate` | `width=3.2, open=True, colour, high=2.8` | posts and iron leaves |
| `low_wall` | `length=4, high=1.1, colour` | fire over it |
| `railing` | `length=4, colour` | stops walking, not sight |
| `balcony` | `width=3, height=3` | decoration; put its origin on a wall face |
| `outside_stair` | `rise=3, width=1.2` | flight toward -z and a landing whose deck reaches 0.9 m to -x |
| `gallery` | `length=10, width=1.8, height=3` | walkway on posts with its own stair |

No ladders are used anywhere. To join `outside_stair` to a roof or walkway, set `rise` to its height and overlap
the two walking surfaces.

## Streets and furniture

| Prefab | Options |
|---|---|
| `street` | `length=24, width=7, surface='asphalt_line', walk=2, walk_surface='sidewalk', sides='both'` (`'front'`, `'back'`, `'none'`). Runs along x. The centre line repeats every 4 m across, so keep `width` under 8 with `asphalt_line` |
| `paving` | `w=8, d=8, surface='sidewalk', lift=0.04` |
| `bench`, `planter` | `length` |
| `utility_pole` | `height=8, span=0` (wires run `span` towards +x) |
| `street_lamp` | `height=4.5`; add a `lamps` entry at it for light |
| `billboard` | `sign, width=5, height=3` |
| `bollards` | `count=4, gap=1.5` |
| `water_tank` | `height=2.2` |
| `dumpster` | `colour` (half cover) |
| `barricade` | `length=3.6` (about chest high) |
| `bus_shelter`, `fountain` (`radius`), `monument`, `burnt_car`, `rubbish` | |

## Textures

`urban_textures.T(key)` gives the file name; the preview sheet shows each. The start of a name sets how the game
treats the surface (stone, metal, wood, ground, cloth, from `INI/PHYSMATERIALS`); this has not been tried in the
game. All are 256 x 256 except `signs` (512 x 512).

| Keys | What |
|---|---|
| `plaster_<colour>_<wear>` | 30; one repeat is 3 x 3 m with the floor at the bottom |
| `facade_<style>_<colour>` | 60; one 3 x 3 m bay: `windows balcony office boarded burnt shopfront` |
| `brick_red/brown/pale/sooty`, `block`, `block_painted` | masonry |
| `concrete_plain/stained/panels`, `tile_checker/red/pattern` | concrete, floor tiles |
| `rooftile`, `rooftile_old`, `corrugated_galv/rust/red/green/blue`, `tar` | roofs |
| `asphalt_plain/cracked/line/zebra`, `sidewalk`, `pavers`, `kerb`, `cobbles` | ground |
| `rubble`, `rubble_burnt` | heaps and ruin floors |
| `shutter_green/blue/brown/red`, `roller`, `iron`, `paint_<red yellow blue green white>` | doors and metalwork |
| `wood_bare/dark/green/blue`, `awning_red/blue/green/yellow`, `goods`, `signs` | planks, canvas, stock, lettering |

`signs` is an atlas of 16; `sign_uv(name)` gives a sign's rectangle. `block_painted`, `brick_pale`,
`asphalt_cracked` and some colours are not used by any prefab unless asked for.

## How the pieces work

- **Turn points.** `build.py` finds them from level-1 `solid` meshes. Real walls and cover are that kind; frames,
  rails, stairs, furniture and signs are kind `trim`, drawn and shot-stopping but ignored for turn points.
  Low things meant to have none (benches, pews, stall tables) are under 0.8 m.
- **Rooftops** are walking decks, with the parapet at level 1 so its corners get turn points. The parapet will
  probably stay visible when the roof under it is hidden.
- **Stair feet** are listed in `doors`, which keeps scattered objects off the approach and keeps walking points
  there on `sparse` maps. So `build.py`'s door count includes stairs. The kit's own `stairs` has no such entry;
  on a sparse map check that its flight is still reachable.

## Doors and window glass

Every door opening in an urban building gets a leaf the player can open, and every real window a pane. Written the
way the game's own levels write them:

- A door is an `AnimatedMesh 2` record with two meshes, shut and open (`DOORSHARED`), in the render and the physics
  index. `marks.cp` lists, for each walking link that crosses the shut leaf (within 0.19 m), a blocker: the door's
  number among the AnimatedMesh records in physics order, and frame 2 meaning "open it first". `walk.door_links`.
- A pane is a `WINDOW` record (`Transparent 1 "windows_black.tga"`). From the decompiled game: a bullet breaks it
  and goes on, and walking is not affected. Whether a man sees through an unbroken pane has not been established.
- `"working_doors": [x, z, radius]` in a layout: doors further off stand open and do not work. The most doors seen
  in a shipped level is 91. Whether more is safe is untested; which doorways should have doors: [AGENT-DESIGN.md](AGENT-DESIGN.md#doors).

The format was read from shipped levels and the game's code; no level built this way has been run in the game yet.

## Checked, and not checked

Checked by running the kit's walk grid (`urban_check.py`) on flat ground: every enterable prefab is entered
through each of its outside doors separately, all indoor and roof points are reached, and no wall corner in open
space lacks a turn point. The demo layout builds with dense and sparse grids with nothing unreachable, and its
light map fits.

Not checked: anything in the game or its level compiler. That includes appearance, lettering direction, material
sounds and penetration, roof hiding over upper storeys and parapets, the computer's use of the stairs and
rooftops, fast turns, frame rate and walking on the paving (which lies 2 to 7 cm above the walkers' ground).
Pieces on slopes are also untried.

## Maps from mock-ups

`kit/urban_mockup.py` turns a mock-up (a JSON street plan with building footprints, walls, cover and trees) into a
layout:

    python kit/urban_mockup.py <mockup.json> [<layout.json>] [--name mk_town] [--no-backdrop]

It keeps the street plan and footprints, fits a building to each footprint (`kit/urban_fit.py`), puts doors only
where there is open ground outside, and rings the map with scenery blocks beyond the walking square. The mock-up
format is only documented by the converter's code.

### Relief, water and rails

`kit/urban_terrain.py` turns `elevation`, `water`, `bridges` and `rails` into ground and pieces. A map with relief,
water or bridges gets one height grid, a point every metre, carried in the layout as an entry of `plateaus`
(`{"field": ...}`), and `"sheer": true`. `kit/urban_props_terrain.py` loads the module wherever the urban prefabs
are, which teaches `kit/terrain.py` to read the grid, so `build.py`, `urban_check.py` and `urban_make_map.py` need
nothing special.

| In the mock-up | In the map |
|---|---|
| `retaining` lines (`drop`) | Sheer cliffs faced with masonry. Loose ends up to 24 m apart are one edge (where stairs and roads climb); a loose end within 30 m of the drawing's edge runs on to it |
| `stairs` rectangles (`up`) | A ramp of ground with stone treads and side walls. Which side of a cliff is higher is read from these |
| roads | A 1 in 4 ramp wherever a road crosses a change of level; paving is draped on the ground |
| `contours` with no retaining wall within 10 m | A gentle bank (at most 1 in 5) up to the line's height |
| buildings | The ground is levelled under each and a few metres around it, on its own side of any cliff |
| `water` polygons | Ground 2.2 m down with a water surface over it; nobody can walk in it |
| `bridges`, and roads crossing water without one | Walking decks with parapets, on land at both ends; the floor under a bridge over a gorge stays walkable |
| `rails` | Ballast, sleepers and rails, low enough to step over |

Cover, trees, poles, litter and yard walls are left out where they would stand in water or across a cliff, and the
converter says which cover. It warns about a building across a change of level, a stair that joins nothing, and
ground that no slope, stair or bridge leads to. `urban_check.py --layout` has the last word on reachability.

Nothing here has been seen in the game: the look of the cliffs, treads and water, walking on stairs and bridge decks,
bullets and sight over water, and frame rate are all untried. A grid drawn every metre makes large maps slow to
build.

The fitted pieces (`fit_hall`, `fit_church`, `fit_tower`, `arcade`, `roof_stair`, `roof_link`, `fit_booth` and so
on) are built in map orientation: `w` is east-west, `d` north-south, front is north.

`kit/build.py` imports the urban prefabs itself, so these layouts build with the ordinary `build.py` and
`make_map.py`. A place in `game.places` may have a third number, its height above the ground (a roof).

### What it costs

Keep wall corners down: every opening costs four turn points, and they are most of a town's walking points. A town
needs `"sparse": true`. `"sheer": true` on a flat map changes nothing in the result but makes the ground heights
much quicker to look up, which the thinning does millions of times.
