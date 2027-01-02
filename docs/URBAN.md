# Urban pieces and textures

Prefabs and textures for Latin American towns, from tidy to shelled.

| File | What it does |
|---|---|
| `kit/urban_textures*.py`, `urban_signs.py`, `urban_graffiti.py` | textures drawn by code |
| `kit/urban_prefabs.py` | parametric buildings, streets, walls, furniture; also loads `urban_fit.py` and every `urban_props*.py` |
| `kit/urban_make_map.py` | `make_map.py` for town layouts (same options) |
| `kit/urban_build.py` | the build stage it uses: `python kit/urban_build.py <layout.json> <work>` |
| `kit/urban_check.py` | walk-grid checks for single prefabs or a whole layout |
| `kit/urban_preview.py` | a preview sheet, rendered headless in Blender |

`kit/build.py` imports the prefabs, so the ordinary tools know these names too. Only `urban_build.py` (and so
`urban_make_map.py` and `build_all.py`) also writes urban textures that a layout names in `roads[].surface`,
`blend_textures` or `hill_textures`.

Layout files name the prefabs like any asset:

```json
{"asset": "shop_house", "at": [-10, 10.5], "yaw": 180, "options": {"sign": "PANADERIA LA ESQUINA"}}
```

A prefab's front is +z; `"yaw": 180` turns it to face south. Sizes below are metres. Options left out are picked
from the layout's seed. Props (square furniture, market, façade dressing, alley dressing, landmarks) are in
[ASSETS-URBAN.md](ASSETS-URBAN.md).

## Laying out a town

- Set `"rough": 0` and keep `relief` flat under paved areas. Buildings flatten their own ground; `street`,
  `paving`, walls and `city_block` do not, so `street` and `paving` are for flat ground only. On a slope use
  `roads[].surface` with an `asphalt_*` or `cobbles` texture, by full name (e.g. `ground_mku_cobbles`).
- Use `"sparse": true`: every opening costs four turn points, and they are most of a town's walking points. The
  65535-point limit and light-map space ([KIT.md](KIT.md)) are what bound a town's size.
- Keep about 1.5 m between a roof stair and the next thing, then run
  `python kit/urban_check.py --layout <layout.json> <scratch>`. It lists walking points nobody can reach.
  `build.py` itself only reports a building nobody can enter.
- Do not put a `street` under another at the same height; lay the crossing with `paving` at `lift` 0.03 and
  `asphalt_zebra` strips at 0.045.

## Buildings

All are enterable except `city_block`. Walls are 3 m a storey; upper storeys are painted walls nobody can enter.
"Ways in" is what `urban_check.py` finds on flat ground: the number of outside doors each of which, alone, lets a
fighter in.

| Prefab | Options (defaults) | Ways in | What it is |
|---|---|---|---|
| `shop_house` | `w=7, d=9, storeys=2, colour, wear, sign, awning, roof='flat'` (`'tile'`), `access=False, side_windows=False` | 2 | shop and store room; `access=True` (one storey only) adds an outside stair to the roof |
| `roof_house` | `w=6, d=8, colour, wear` | 2 | two rooms, outside stair to a flat roof with a parapet |
| `colonial_house` | `w=15, d=14, colour, wear` | 3 | rooms round an open patio, tiled roof |
| `apartment` | `w=14, d=11, storeys=3, colour, wear` | 3 | flats off a hallway |
| `office_block` | `w=16, d=12, storeys=3, colour, wear, sign` | 3 | rooms off a through hallway |
| `brick_warehouse` | `w=18, d=13, high=5, brick, roof, sign` | 3 | great doors front and back, side door, stacks |
| `church` | `w=10, d=18, high=6, colour, wear, tower=True` | 3 | nave with pews, tower at one side |
| `corner_bar` | `w=8, d=7.5, storeys=2, colour, wear, sign` | 3 | doors to two streets and the yard |
| `gas_station` | `w=8, d=5.5, colour='white', wear, sign` | 2 | shop, then canopy and pumps in front of it |
| `city_block` | `w=9, d=10, storeys=3, colour, ground='shopfront'` (`'windows'`, `'boarded'`), `upper, roof='flat', signs=1` | none | a solid mass to wall in a street; the cheapest way to make a town dense |

`colour`: `white cream ochre terracotta rose blue green yellow grey turquoise`. `wear`: `clean worn wrecked`.
`sign`: one of `urban_textures.SIGNS` (16 names; see [ART-DIRECTION.md](ART-DIRECTION.md) for your own).
`awning`: `red blue green yellow none`. `brick`: `red brown sooty`. `roof` (warehouse): `galv rust red green blue`.
Two buildings of a map do not get the same shop sign (the fuel company's excepted).

## Ruins (open to the sky; not buildings to the game)

| Prefab | Options | What it is |
|---|---|---|
| `ruined_house` | `w=8, d=9, colour, high=3.4, corner=6` | broken walls, doorways and a breach, one tall corner, rubble |
| `ruined_block` | `w=12, d=10, colour, storeys=3` | the same with burnt upper faces and hanging floors |
| `ruined_church` | `w=10, d=16, colour='cream'` | uneven nave walls, the front still up, a tower stump |
| `rubble_pile` | `radius=1.6, high=1, burnt=False` | a mound; blocks its middle |

For a damaged but roofed building use `wear='wrecked'`.

## Market, walls, stairs

| Prefab | Options | What it is |
|---|---|---|
| `market_stall` | `cloth, wide=2.4` | canvas roof over a low table |
| `market_stalls` | `count=4, rows=2, spacing=3.4, aisle=3` | rows facing each other |
| `street_cart`, `kiosk` | kiosk: `colour, sign` | the game's handcart with an umbrella; a solid booth |
| `compound_wall` | `length=8, high=2.4, colour, wear, top='glass'` (`'rail'`, `'tile'`, `'none'`) | yard wall |
| `gate` | `width=3.2, open=True, colour, high=2.8` | posts and iron leaves |
| `low_wall` | `length=4, high=1.1, colour` | fire over it |
| `railing` | `length=4, colour` | stops walking, not sight |
| `balcony` | `width=3, height=3` | decoration; put its origin on a wall face |
| `outside_stair` | `rise=3, width=1.2` | a flight climbing towards -z and a landing whose deck reaches 0.9 m to -x |
| `gallery` | `length=10, width=1.8, height=3` | walkway on posts with its own stair |

No ladders are used. To join `outside_stair` to a roof or walkway, set `rise` to its height and overlap the two
walking surfaces.

## Streets and furniture

| Prefab | Options (defaults) |
|---|---|
| `street` | `length=24, width=7, surface='asphalt_line', walk=2, walk_surface='sidewalk', sides='both'` (`'front'`, `'back'`, `'none'`). Runs along x. The centre line repeats every 4 m across, so keep `width` under 8 with `asphalt_line` |
| `paving` | `w=8, d=8, surface='sidewalk', lift=0.04` |
| `bench` | `length=1.8` (the game's bench) |
| `planter` | `length=2` |
| `utility_pole` | `height=8, span=0` (wires run `span` towards +x) |
| `street_lamp` | `height=4.5` (the game's lamp); add a `lamps` entry at it for light |
| `billboard` | `sign, width=5, height=3` |
| `bollards` | `count=4, gap=1.5` |
| `water_tank` | `height=2.2` |
| `dumpster` | `open` (the game's bin; `colour` is ignored) |
| `barricade` | `length=3.6` |
| `fountain` | `radius=1.8` |
| `bus_shelter`, `monument`, `burnt_car`, `rubbish` | none |

## The edge of a town map

A town map that just stops shows a black void as soon as the camera is raised.  Rows of dummy houses outside the
walking square hide it badly and cost polygons.  Instead:

    python kit/walled_edge.py layouts/<map>.json

It removes the `city_block` pieces outside the square and puts in their place a 5 m `compound_wall` with a few shop
boards, a flat cut-out picture of the city every 45 m (`city_backdrop`) and painted rooftops on the ground out to
600 m (`city_ground`).  `"backdrop": true` in the layout then cuts the ground beyond the edge to a few metres.

**One row.**  No side may have more than one row of scenery buildings, and no wall or fence may cross another.
`python kit/edge_check.py <layout>` checks it and `--fix` puts it right; the build warns.

**Coasts.**  Where water runs along 40 m or more of an edge there is no wall and no picture: flat water
(`city_sea`) goes on to the horizon.  Two things go wrong without care, both handled by the script: the outermost
row of the height field is often still land and stands in the water as a thin ridge, and the water pieces do not
reach round the corners, which leaves small holes.  Rivers and canals that only cross the edge are walled.

Look at a map from above before building it (`kit/tier_preview.py`), and after building read the log: every
building enterable and nearly all walking points reachable.

**Ground textures of your own** (a `MAKERS` entry in `kit/textures.py`, such as `ground_mk_lawn`) can be named in
`textures`, `blend_textures` and `hill_textures`; the build copies them into the game.  The game's own mown grass,
`ground_grass_j13`, is very bright.

**Other layout tools** for the edges and walls. Each rewrites the layout, so keep a copy.

| Command | Does |
|---|---|
| `python kit/one_ring.py <layout>` | takes out the thin row lining the inside of the walking square and widens the square to the scenery fronts; run once |
| `python kit/urban_border.py <layout> north,south` | replaces the scenery beyond those sides with one solid row of cheap blocks; not for a side that ends in water |
| `python kit/urban_tags.py <layout> [--spots 24] [--seed 11]` | scatters graffiti over blank walls, replacing what was there |

At build time `kit/tiers.py` also sets wall paint, wall tops and clutter by how well off a map is; a layout names its
own with `"tier": "affluent"`, `"ordinary"`, `"poor"`, `"derelict"` or `"industrial"`, or `"none"` to be left as
written.

## Fitted pieces

`kit/urban_fit.py` pieces are built in map orientation (`w` east-west, `d` north-south, front north) for any
footprint: `fit_hall`, `fit_church`, `fit_tower`, `arcade`, `roof_stair`, `roof_link`, `roof_perch` (with `"perches"`: a place to stand someone on a roof), `cafe_table`, `fit_booth`,
with `fit_bus` and `fit_crate`. Their options are in [ASSETS-URBAN.md](ASSETS-URBAN.md).

## Textures

`urban_textures.T(key)` gives the file name. The start of a name (stone, metal, wood, ground, cloth) is meant to
set how the game treats the surface; this is untested.

| Keys | What |
|---|---|
| `plaster_<colour>_<wear>`, also with `_b` and `_upper` | one repeat is 3 x 3 m with the floor at the bottom |
| `facade_<style>_<colour>`, `facade_wide_<style>_<colour>` | styles `windows balcony office boarded burnt shopfront`; a 3 m bay, or four bays (6 x 6 m) |
| `brick_red/brown/pale/sooty`, `block`, `block_painted`, `old_stone` | masonry |
| `stone_light/dark/rose/white`, `bronze` | monuments |
| `concrete_plain/stained/panels`, `tile_checker/red/pattern` | concrete, floor tiles |
| `rooftile`, `rooftile_old`, `corrugated_galv/rust/red/green/blue`, `tar` | roofs |
| `asphalt_plain/cracked/line/zebra`, `sidewalk`, `pavers`, `kerb`, `cobbles`, `paving_light/terra/grey/dark/diamond/fan`, `soil`, `water` | ground |
| `rubble`, `rubble_burnt` | heaps and ruin floors |
| `shutter_green/blue/brown/red`, `roller`, `iron`, `rust`, `alum`, `grille`, `glass`, `paint_<red yellow blue green white>` | doors and metalwork |
| `wood_bare/dark/green/blue`, `awning_red/blue/green/yellow`, `canvas_cream/red/green/blue/yellow`, `goods` | planks, canvas, stock |
| `worn_<white red green blue yellow orange olive brown black>` | weathered paint |
| `produce_orange/green/red/yellow/brown`, `flowers_red/pink/yellow/white/purple/flame`, `hedge` | stalls and planting |
| `signs`, `posters`, `graffiti`, `wall_ads`, `bills`, `patches`, `grime`, `ground_stains` | atlases ([ART-DIRECTION.md](ART-DIRECTION.md)) |
| `crate`, `crate_stencil`, `crate_lid`, `dumpster_green/blue/rust` | one picture per face |
| `mural_coast`, `mural_people`, `clock`, `rose`, `niches`, `chimney` | single pictures |

`sign_uv(name)` gives a sign's rectangle in `signs`.

## How the pieces work

- **Turn points.** `build.py` finds them from level-1 `solid` meshes: real walls and cover. Frames, rails, stairs
  and signs are kind `trim`, drawn and shot-stopping but ignored for turn points.
- **Rooftops** are walking decks, with the parapet at level 1 so its corners get turn points.
- **Stair feet** are listed with the doors, which keeps scattered objects off the approach and keeps walking
  points there on `sparse` maps. So `build.py`'s door count includes stairs. The kit's own `stairs` has no such
  entry; on a sparse map check that its flight is reachable.

## Doors and window glass

Every door opening in an urban building gets a leaf the player can open, and every real window a pane, written the
way the game's own levels write them:

- A door is an `AnimatedMesh 2` record with two meshes, shut and open (`DOORSHARED`), in the render and the
  physics index. `marks.cp` lists, for each walking link that crosses the shut leaf, a blocker that means "open it
  first" (`walk.door_links`).
- A pane is a `WINDOW` record (`Transparent 1 "windows_black.tga"`). From the decompiled game, a bullet breaks it
  and goes on, and walking is not affected. Whether a man sees through an unbroken pane is unknown.
- **Nothing level under a window.** For a short move (under 20 m) the game does not use the walk links: it drops
  rays along the straight line and takes any face flatter than 45 degrees as floor, so a flat waist-high sill is a
  step up and through the window (seen in play with sills of 0.9 and 1.0 m; chest-high ones held). `_wall` therefore
  caps a sill with a ridge, and the ledge below slopes. Check with `python kit/window_check.py <layout.json>`; boxes
  that open are checked with `python kit/stash_check.py <layout.json>`.
- **A short move can also slip through a plain wall.** When the height underfoot changes by more than about 1.75 cm from
  one half-metre sample to the next, the game skips the wall that lies next to that change. A target within half a metre
  behind a wall, on a floor 4 cm above the ground outside, is such a case. `kit/wall_check.py` counts these as `moves`.
- `"working_doors": [x, z, radius]` in a layout leaves doors further off standing open. The most doors seen in a
  shipped level is 91; whether more is safe is untested. Which doorways should have doors:
  [AGENT-DESIGN.md](AGENT-DESIGN.md#doors).

Opening kit doors and breaking kit panes in the game are untested.

## Checked, and not checked

In the game: buildings are entered and their roofs hide; fast turns work at corners and doorways; town buildings,
streets, props and vehicles have been walked and fought over on a 240 m map.

On flat ground with the kit's walk grid (`urban_check.py`), the nine enterable prefabs are entered through each
outside door, all indoor and roof points are reached and no open wall corner lacks a turn point.

Untested: most prefabs and town layouts one by one, material sounds and penetration, the computer's use of stairs
and rooftops, pieces on slopes.

## Maps from mock-ups

A mock-up is a JSON street plan: building footprints, roads, walls, cover, trees, relief. Write one in Python with
`kit/plan.py` (`kit/plan_example.py` is a small one) and `python kit/plan_draw.py <plan.py> --out <folder>` draws
it and writes the JSON. Then

    python kit/urban_mockup.py <mockup.json> [<layout.json>] [--name mk_town] [--no-backdrop]

keeps the street plan and footprints, fits a building to each footprint, puts doors only where there is open
ground outside, and closes the edge with the flat picture of the city (`walled_edge.py`), with at most one row of
buildings along any side (`edge_check.py`). A script of your own can add
pieces through `convert`'s `overrides`, `keepouts` and `extra`.

### Relief, water and rails

`kit/urban_terrain.py` turns `elevation`, `water`, `bridges` and `rails` into ground and pieces. A map with relief,
water or bridges gets one height grid, a point every metre, carried in the layout as an entry of `plateaus`
(`{"field": ...}`), and `"sheer": true`. The ordinary build tools read it.

| In the mock-up | In the map |
|---|---|
| `retaining` lines (`drop`) | Sheer cliffs faced with masonry. A gap of up to 24 m between loose ends counts as the same edge (where stairs and roads climb); a loose end within 30 m of the drawing's edge runs on to it |
| `stairs` rectangles (`up`) | A ramp of ground with stone treads and side walls |
| roads | A ramp where a road crosses a change of level; paving is draped on the ground |
| `contours` with no retaining wall within 10 m | A gentle bank up to the line's height |
| buildings | The ground is levelled under each, on its own side of any cliff |
| `water` polygons | Ground 2.2 m down with a water surface; nobody can walk in it |
| `bridges`, and roads crossing water without one | Walking decks with parapets |
| `rails` | Ballast, sleepers and rails, low enough to step over |

Cover that would stand in water or across a cliff is left out, and the converter says which. It warns about a
building across a change of level, a stair that joins nothing and ground nothing leads to.
`urban_check.py --layout` has the last word on reachability; several town maps with cliffs or water still have
unreachable points or corners without a turn point. A grid drawn every metre makes large maps slow to build.
The look of cliffs, treads and water, and bullets and sight over water, are untested.

## Roads stay clear

`kit/road_rules.py` runs on every build: a parked car goes to the kerb and lines up with the road, anything else
solid moves off the road or is left out, and wall pieces reaching into it are left out (the wall round the map stays).
Barricades, sandbags and the like stay, as does any item with `"roadblock": true`; a layout with
`"road_rules": false` is left alone.  `python kit/road_check.py layouts/<map>.json --all` lists what is still in a
road (`--raw` for the layout as written).

## Vehicles by place and owner

`kit/vehicles.py` runs at every build. Outside army places (map types `outpost` and `official`) military lorries become
`box_truck` delivery lorries and jeeps become civilian cars, one jeep being left for the town's guard. The military
vehicles that remain are repainted in the owner's colour: the game's own texture, recoloured at build time, one copy per
owner present on that map. Owners and colours come from `urban/world/population.json` (`factions.<key>.colour`,
`maps.<name>.faction`); a layout can override with `"owner"` and `"military"`. Colour follows the owner at build time, not
a change of control during a game.
