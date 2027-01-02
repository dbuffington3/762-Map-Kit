# Urban props catalogue

Assets from `kit/urban_props*.py` and `kit/urban_fit.py`. `kit/urban_prefabs.py` loads them by itself, so a layout
names them like any other piece: `{"asset": "planter_large", "at": [x, z], "yaw": 0, "options": {}}`. Buildings,
streets, walls and textures are in [URBAN.md](URBAN.md).

Sizes are width x height x depth in metres for one sample (seed 3); options left out are chosen at random from the
layout seed. For cover: a standing fighter is about 1.8 (measured from the body mesh: 1.58 without the head), a
crouching one about 1.2 (estimate). Half cover is 1.05, full 2.1. Benches, chairs, lamps and the like that stop
walking are too thin to count on as cover. Cover notes come from the models and the offline walk grid; how each
piece plays has not been tested in the game one by one.

`kit/urban_preview_props.py` renders pictures of them. `kit/urban_check_props.py` checks them on flat ground.
(`kit/urban_catalogue_props.py` overwrites this file with only part of what is listed here.)

## Plaza

### `plaza_floor`
96.0 x 0.3 x 96.0 m, 2100 triangles. Options: `size`, `walk`, `lawns`, `medallion`, `lift`.
The whole square's paving: a dark border, two broad crossing walks edged in setts, four lawns with kerbs (walkable), a rosette in the middle. Flat ground only; lay it over any plain paving.
Cover: Walked over.

### `rosette`
23.9 x 0.0 x 23.9 m, 416 triangles. Options: `radius`, `lift`.
A round paving medallion with an eight-point star, for the middle of a square or under a monument.
Cover: Walked over.

### `walkway`
16.0 x 0.0 x 4.8 m, 12 triangles. Options: `length`, `width`, `surface`, `edge`.
A paved walk along x with an edging, to lead across a lawn or an open square.
Cover: Walked over.

### `plaza_monument`
7.1 x 9.3 x 7.1 m, 1844 triangles. Options: `figure`, `chain`.
The square's centrepiece. figure: 'statue' (the game's own bronze on its pedestal, 10 m), 'obelisk' (9 m), 'column' (a victory column, 8 m), 'bust' (a founder's bust, 3 m). Half cover round the plinth, full cover behind the shaft.
Cover: Plinth 1.05 (half) with 8 turn points; shaft, column or statue blocks to 5-6 (full).

### `stele`
3.7 x 3.1 x 1.1 m, 90 triangles. Options: `width`.
A memorial wall with a bronze plaque and a moulded top: full cover in the open.
Cover: Full (2.3), turn points at both ends.

### `fountain_grand`
9.7 x 4.7 x 9.7 m, 2026 triangles. Options: `radius`, `style`.
A large fountain, about 10 m across: a stepped basin with 1.0 m walls (half cover all round) and a high centre. style: 'tiered' (two bowls, 4.6 m), 'figure' (a bronze on a rock of pedestals), 'column'.
Cover: Basin wall 1.0 (half) all round; centre full. Octagon, so no turn points.

### `fountain_small`
3.5 x 2.2 x 3.5 m, 424 triangles. Options: `radius`.
A small fountain for a patio or a street corner: an eight-sided basin and one bowl.
Cover: 0.8 (low).

### `bandstand`
7.5 x 6.4 x 7.5 m, 3026 triangles. Options: `radius`, `colour`.
An eight-sided bandstand at ground level: a tiled floor, a 1.05 m balustrade (half cover) with four ways in, turned columns and a tin dome, 6 m.
Cover: Balustrade 1.05 on four sides (half), four ways in; columns.

## Planting

### `planter_large`
9.2 x 6.5 x 6.1 m, 2441 triangles. Options: `trees`, `tree`, `stone`, `finial`.
A big grove_planter (three to five trees), what a layout gets when it asks for 'a large planter'.
Cover: Walls 1.05 (half), corner piers 2.1 (full), turn points at the corners.

### `grove_planter`
9.2 x 6.5 x 6.1 m, 2441 triangles. Options: `trees`, `tree`, `w`, `d`, `stone`, `finial`.
A long raised bed holding two to five trees: walls 1.05 high (half cover along every side) between corner piers 2.1 high (full standing cover), turn points at the corners. finial: ball, urn, lamp.
Cover: Walls 1.05 (half), corner piers 2.1 (full), turn points at the corners.

### `planter_small`
5.4 x 5.6 x 5.8 m, 385 triangles. Options: `shape`, `tree`, `stone`, `size`.
One tree in a raised planter, 1.05 high: half cover all round. shape: square (turn points at its four corners), octagon, round. tree: ceiba, laurel, almond, flame, palm.
Cover: 1.05 (half). Square: turn points at its corners; octagon and round: none.

### `palm_planter`
4.4 x 5.9 x 4.5 m, 471 triangles. Options: `stone`.
A palm in a turned stone pot. Stops walking; the pot is half cover.
Cover: 1.05 pot (half, small).

### `urn_planter`
1.2 x 1.7 x 1.2 m, 276 triangles. Options: `bloom`, `tall`.
A stone urn of flowers on a plinth: marks a path's end. Stops walking, not cover.
Cover: Stops walking; not meant as cover.

### `flowerbed`
5.2 x 0.6 x 2.6 m, 170 triangles. Options: `shape`, `w`, `d`, `bloom`.
A low bed with a stone kerb, 0.3 high: colour and pattern, walked over. shape: rect, round, diamond.
Cover: Walked over.

### `hedge`
4.0 x 1.1 x 1.1 m, 100 triangles. Options: `length`, `high`, `flowers`.
A clipped garden border along x, 1.05 high: hides a crouching fighter; bullets go through leaves and the stone footing.
Cover: Hides to 1.05; turn points at the ends.

### `garden_border`
10.4 x 6.6 x 8.4 m, 1255 triangles. Options: `w`, `d`, `gap`, `flowers`.
A parterre: hedges round a rectangle with a way in on each side, a tree planter in the middle.
Cover: Hedges 0.95 (half) and a small planter.

### `shade_tree`
5.5 x 6.6 x 5.3 m, 393 triangles. Options: `kind`, `size`.
A broadleaf tree standing on its own. kind: ceiba, laurel, almond, flame.
Cover: Stops walking; not meant as cover.

### `palm_tree`
5.8 x 6.6 x 5.8 m, 283 triangles. Options: `high`.
A tall palm standing on its own.
Cover: Stops walking; not meant as cover.

## Seating and cafe

### `park_bench`
2.6 x 0.9 x 0.7 m, 314 triangles. Options: `style`, `length`, `colour`.
A bench, front +z. style: 'iron' (cast ends, slats), 'stone', 'wood', 'double' (back to back).
Cover: Stops walking (0.8); thin.

### `curved_bench`
6.6 x 0.9 x 1.4 m, 360 triangles. Options: `radius`, `degrees`, `colour`.
A bench bent round part of a circle, facing its centre: set four round a fountain. Origin at the centre of the circle; the seat is at z = -radius.
Cover: Stops walking (0.7).

### `cafe_set`
1.5 x 1.0 x 1.8 m, 638 triangles. Options: `seats`, `chair`, `table`, `umbrella`, `colour`.
A cafe table with two to four chairs, with or without an umbrella. chair: bentwood, iron, slat; table: round, square; umbrella: True or False; colour: cream red green blue yellow.
Cover: Stops walking; not meant as cover.

### `cafe_umbrella_table`
2.5 x 2.8 x 2.5 m, 766 triangles. Options: `cloth`, `chair`.
A cafe table with chairs and an umbrella of the given colour.
Cover: Stops walking; not meant as cover.

### `cafe_terrace`
9.2 x 2.8 x 5.1 m, 2510 triangles. Options: `w`, `d`, `colour`, `planters`.
A cafe's pavement terrace to lay in front of a shop front (the front of the house at -z): tables in a row under matching umbrellas, a tiled floor, flower boxes at the outer edge with a way through, a menu board.
Cover: Stops walking; not meant as cover.

### `menu_board`
0.7 x 1.0 x 0.5 m, 48 triangles. Options: none.
A chalkboard on an A frame.
Cover: Walked over.

### `flower_box`
2.2 x 1.0 x 0.7 m, 60 triangles. Options: `length`.
A long wooden trough of flowers on feet: the edge of a terrace.
Cover: Stops walking; not meant as cover.

## Market

### `news_kiosk`
2.6 x 2.9 x 2.1 m, 274 triangles. Options: `colour`, `sign`.
A newsstand booth, 2.2 x 1.6: one box, front wall 2.75, back 2.25 (full cover), one sloped tin roof, a selling window with a shutter frame, counter, jars, name board and posters.
Cover: Full (2.25), turn points.

### `stall_slope`
2.7 x 2.9 x 2.2 m, 868 triangles. Options: `cloth`, `wide`, `goods`.
A market stall: canvas roof sloping from 2.75 at the front to 2.2 at the back, canvas back and side walls up to it, a counter of goods. goods: fruit, vegetables, cloth, pottery, fish, hats.
Cover: Counter 0.85; back canvas stops walking.

### `market_row`
11.8 x 2.9 x 2.5 m, 4170 triangles. Options: `count`, `spacing`, `goods`.
A row of stalls side by side, no two selling the same thing next to each other.
Cover: Stops walking; not meant as cover.

### `umbrella_stall`
2.8 x 2.6 x 2.9 m, 679 triangles. Options: `colour`, `goods`.
A trader's low table under a big umbrella.
Cover: Stops walking; not meant as cover.

### `produce_cart`
1.5 x 1.1 x 2.2 m, 710 triangles. Options: `goods`.
A two-wheeled barrow heaped with fruit, shafts resting on a leg.
Cover: 1.0 (half).

### `ice_cream_cart`
1.7 x 2.4 x 1.7 m, 596 triangles. Options: `colour`.
A pushcart freezer under a small umbrella.
Cover: 1.05 (half).

### `shoeshine`
1.2 x 2.2 x 1.1 m, 200 triangles. Options: none.
A shoe shiner's high chair and box.
Cover: Stops walking; not meant as cover.

## Street

### `street_clock`
1.1 x 5.0 x 0.6 m, 584 triangles. Options: `colour`.
A four-metre iron clock post with two faces.
Cover: Stops walking; not meant as cover.

### `ornate_lamp`
0.6 x 4.3 x 0.6 m, 288 triangles. Options: `arms`, `colour`.
A cast-iron plaza lamp, one lantern on top or three.
Cover: Stops walking; not meant as cover.

### `flagpole`
2.3 x 7.2 x 1.2 m, 108 triangles. Options: `flag`.
A flag on a stepped base.
Cover: Stops walking; not meant as cover.

### `litter_bin`
0.6 x 1.1 x 0.6 m, 333 triangles. Options: `style`.
A bin: 'iron' (slatted on a post), 'barrel' (a painted drum), 'game' (the game's own can).
Cover: Stops walking; not meant as cover.

### `bollard_chain`
6.2 x 0.9 x 0.2 m, 648 triangles. Options: `length`, `style`, `chain`.
Turned bollards along x with chains slung between. style: 'iron', 'stone'. Walked between.
Cover: Stops walking; not meant as cover.

### `poster_column`
1.4 x 3.4 x 1.4 m, 300 triangles. Options: none.
A round advertising column with a domed cap: full cover, small.
Cover: Full (2.6), narrow.

### Street barricades (`urban_props_barricade.py`)

Each lies along x. Give every piece of a barricade `"roadblock": true`.

| Asset | Options | What |
|---|---|---|
| `bus_tipped` | `length` 10.3, `width` 2.7 | the game's bus on its side, underside to +z; full cover |
| `paving_wall` | `length` 3.0 | torn-up paving stones stacked waist high |
| `wire_coil` | `long` 2.6 | barbed wire on pickets |
| `tyre_pile` | | a few heaped tyres |

## Facades

Wall piece: origin on the wall face, sticks out to +z. No collision. This applies to every piece in this section.

### `house_front`
10.0 x 7.2 x 0.7 m, 3190 triangles. Options: `width`, `storeys`, `colour`.
A whole front's dressing for a plain wall `width` wide: windows with shutters, balconies, shop sign and awning, cornices or tiled eave, drainpipe, washing, air conditioners. Every seed gives a different house. The ground floor keeps a 2 m gap in the middle for the building's own door.

### `church_front`
12.1 x 11.1 x 1.1 m, 2827 triangles. Options: `width`, `high`.
The dressing of a church front `width` wide whose wall is `high`: pilasters, a great door surround, a rose window, a cornice, the bell gable and its cross, two lamps.

### `window`
2.4 x 1.7 x 0.2 m, 240 triangles. Options: `y`, `wide`, `high`, `colour`, `shutters`, `arched`, `flowers`.
A window with a moulded frame, sill, lintel and louvred shutters. shutters: open, closed, ajar, none; arched: True or False; flowers: a box of flowers under the sill.

### `window_grille`
1.6 x 1.8 x 0.3 m, 547 triangles. Options: `y`, `wide`, `high`.
A ground-floor window behind a bellied wrought-iron grille.

### `door_surround`
1.9 x 3.0 x 0.2 m, 193 triangles. Options: `wide`, `high`, `style`, `colour`.
A dressed frame round a doorway already in a wall (nothing blocks the way): 'arch', 'pediment', 'lintel'.

### `iron_balcony`
2.4 x 3.0 x 1.0 m, 1060 triangles. Options: `width`, `y`, `curved`, `awning`, `colour`.
A first-floor balcony: a stone slab on brackets, a bellied or straight iron railing, a shuttered french window behind. curved: True for the bellied front.

### `shop_awning`
3.0 x 0.9 x 1.3 m, 92 triangles. Options: `width`, `y`, `style`, `cloth`, `out`.
A cloth awning with its own sides. style: 'slope' (scalloped edge), 'dome' (a curved hood).

### `shop_sign`
3.1 x 1.2 x 0.4 m, 96 triangles. Options: `name`, `style`, `width`, `y`.
A shop name. style: 'board' (framed, over the door), 'hanging' (double sided on an iron arm), 'painted' (straight on the wall). name: one of the kit's invented names.

### `cornice`
6.0 x 0.3 x 0.2 m, 360 triangles. Options: `length`, `y`, `style`, `colour`.
A moulded band along a wall or its top. style: 'dentil', 'stepped', 'brick'.

### `tile_eave`
6.0 x 0.5 x 0.8 m, 398 triangles. Options: `length`, `y`, `out`.
A row of clay roof tiles over a wall head, with rafter ends under them.

### `drainpipe`
0.3 x 3.0 x 0.3 m, 121 triangles. Options: `high`, `broken`.
A rain pipe down a corner, with its hopper; some have lost their foot.

### `ac_unit`
0.9 x 1.2 x 0.4 m, 154 triangles. Options: `y`.
A rusting window air conditioner on brackets, with its fan cage and drip pipe.

### `laundry_line`
5.0 x 1.0 x 0.7 m, 121 triangles. Options: `length`, `y`, `out`.
Washing on a line between two wall arms: shirts, trousers, sheets.

### `poster_wall`
2.5 x 1.5 x 0.0 m, 8 triangles. Options: `count`, `width`, `y`.
Bills pasted over one another at shoulder height.

### `mural`
3.6 x 2.4 x 0.0 m, 2 triangles. Options: `kind`, `width`, `y`, `high`.
A painted wall. kind: 'coast', 'people'.

### `wall_lamp`
0.3 x 0.5 x 0.7 m, 141 triangles. Options: `y`.
A lantern on a scrolled iron arm.

### `wall_clock`
1.6 x 1.4 x 0.2 m, 166 triangles. Options: `y`, `radius`.
A clock on a house front in a moulded surround.

### `bell_gable`
4.7 x 4.8 x 0.7 m, 560 triangles. Options: `width`, `y`, `bell`.
An espadana to stand on a church front's wall head: two arched openings with bells, a curved top, a cross.

### `rose_window`
2.5 x 2.5 x 0.2 m, 380 triangles. Options: `y`, `radius`.
A round window of coloured glass in a moulded stone ring.

### `pilaster`
0.9 x 6.0 x 0.3 m, 92 triangles. Options: `high`.
A flat column with base and capital, to break up a church or town-hall front.

## Alley and wall dressing

From `kit/urban_props_alley.py`. Blank side walls, back walls and alleys look unfinished; one `dressed_wall` entry
dresses a stretch. Its `paint`, `ground` and `services` set how much of each: 0 turns a part off, 2 crowds it.
It puts graffiti, bills, adverts and fallen render on the wall; pipes, cables, meters or a vent; and bags, bins,
crates, pallets or a skip at the foot, never more than 1.3 m out. Put `at` on the wall face at the middle of the
stretch, with `yaw` so that +z points away from the wall (0 = the wall looks north, 90 east, 180 south, 270 west).

```json
{"asset": "dressed_wall", "at": [12, -8.5], "yaw": 90, "options": {"length": 9, "height": 3}}
```

For both sides of an alley let the kit write the entries (centre line from, to, wall-to-wall width):

```python
import urban_props_alley as alley
layout['place'] += alley.dress_alley((-20, 4), (6, 4), 3.4, seed=5)
```

It does not know where doors and windows are, so keep it off them. Leave ground clutter off (`"ground": 0`) where
an alley is under 3 m wide, then run `python kit/urban_check.py --layout`.

| Piece | Size (m) | Options | What |
|---|---|---|---|
| `graffiti` | 3.0 x 1.5 x 0.0 | `n`, `width`, `y` | A slogan or tag in spray paint or brush. n: which of the eight. |
| `wall_advert` | 3.2 x 1.6 x 0.0 | `n`, `width`, `y` | A faded advert painted on a blank wall. |
| `wall_bills` | 2.0 x 2.0 x 0.0 | `n`, `width`, `y` | A patch of pasted and torn bills. |
| `wall_patch` | 1.8 x 1.8 x 0.0 | `n`, `width`, `y` | Fallen render with the brick showing. |
| `wall_pipes` | 1.0 x 5.4 x 0.2 | `high`, `runs` | Two or three service pipes up a wall with their brackets, elbows and a stopcock. |
| `meter_bank` | 1.1 x 2.0 x 0.1 | `count`, `y` | Electricity meters in steel cases with their conduits and a fuse box: a back-wall clutter. |
| `cable_run` | 8.0 x 1.6 x 0.1 | `length`, `y` | Sagging power and telephone cables stapled along a wall, one of them hanging loose. |
| `vent_duct` | 0.6 x 2.9 x 0.3 | `y`, `high` | A kitchen or workshop extractor: louvred box and a galvanised duct climbing the wall. |
| `skip` | 2.1 x 1.3 x 1.3 | `colour`, `lid` | A wheeled steel refuse container in the town's colours, long side along x: half cover. colour: green, blue, rust; lid: 'shut', 'open' or 'half'. |
| `bin_cluster` | 1.5 x 0.9 x 0.7 | `count` | The game's own dustbins and drums stood by a wall. |
| `bin_bags` | 1.5 x 0.5 x 0.8 | `count` | A heap of tied rubbish bags with litter round them. Walked over. |
| `litter` | 1.4 x 0.0 x 1.2 | `radius` | Loose paper and tins drifted on the ground. Walked over. |
| `pallet_lean` | 1.3 x 1.1 x 0.5 | `count` | Pallets stood on edge against a wall. |
| `dressed_wall` | 9.8 x 3.0 x 1.6 | `length`, `height`, `paint`, `ground`, `services` | A stretch of back wall dressed in one go: paint, bills and patches on it, pipes, meters and cables, and clutter at its foot (never more than 0.9 m out). paint, ground: 0 none, 1 usual, 2 crowded. height: the wall's top, nothing goes above it but the duct. |

Paint, bills and patches are `decal` pieces: cut-out pictures left out of the physics, so they stop neither men nor
bullets. `skip` and `dumpster` give half cover.

## Landmarks

From `kit/urban_props_landmarks.py`: stations, ports, tank farms, cemeteries, stadiums, airfields. Full cover is
over 2 m, waist cover about 1 m. Stairs, never ladders. Pieces lie along x unless said.

| Piece | Size (m) | Options | What |
|---|---|---|---|
| `rail_track` | 24.0 x 0.2 x 3.0 | `length` | Track on the ground, along x. Walked over. |
| `wagon` | 11.9 x 3.9 x 3.1 | `length`, `width`, `kind` | A railway wagon along x. 'box' full cover, 'tank' full, 'cane' full, 'flat' waist high. |
| `locomotive` | 12.4 x 3.7 x 2.9 | `length` | A shunting diesel along x, long hood towards +x. |
| `platform_canopy` | 20.0 x 3.5 x 4.0 | `length`, `width` | A station platform shelter along x: iron posts and a tin roof. Only the posts stop anyone. |
| `boat` | 7.3 x 1.3 x 2.6 | `length`, `width`, `cabin` | A fishing launch drawn up on chocks, bow towards +x: waist-high cover, a wheelhouse on some. |
| `jetty` | 10.0 x 3.2 x 2.8 | `length`, `width` | Planking on piles along x, at ground level, so that it can carry walkers across a dry channel. |
| `lighthouse` | 5.2 x 19.6 x 5.1 | `radius`, `high` | A banded tower with a gallery and lantern. Solid: it cannot be entered. |
| `dock_crane` | 7.8 x 19.1 x 16.9 | `high` | A portal crane: four legs to shoot between, a slewing cab and a jib out towards +z. |
| `storage_tank` | 8.5 x 5.8 x 9.4 | `radius`, `high` | A welded storage tank with stiffening rings, a rail round the lid and its draw-off pipes. Full cover all round; too sheer to climb. |
| `pipe_run` | 6.0 x 1.2 x 1.8 | `length`, `width` | Two big pipes on concrete saddles along x: waist high. |
| `pipe_stack` | 5.6 x 1.4 x 2.5 | `length`, `width` | Loose concrete pipes stacked along x: waist to chest high. |
| `tomb` | 2.4 x 1.4 x 1.1 | `length`, `width`, `kind` | A grave along x, head at -x: a raised stone box to crouch behind, with a slab, cross or figure. |
| `vault` | 3.3 x 3.9 x 3.0 | `width`, `depth` | A family vault: full cover, iron door and pediment on +z. |
| `niche_wall` | 6.2 x 2.4 x 1.0 | `length`, `high` | A wall of burial niches along x: full cover, both faces. |
| `shed` | 4.0 x 2.7 x 3.0 | `w`, `d`, `kind` | A yard shed, store or privy: full cover, shut. |
| `bus` | 10.6 x 3.4 x 3.1 | `length`, `width`, `state`, `colour` | A country bus along x, nose towards +x: full cover. state: 'ok', 'wreck' (on blocks) or 'burnt'; colour: 'yellow', 'blue', 'green', 'red' or 'white'. |
| `car_stack` | 4.6 x 2.5 x 1.9 | `length`, `width` | Wrecks piled up along x in a breaker's yard, the game's own cars in their burnt skins: full cover. |
| `radio_mast` | 13.2 x 34.0 x 9.1 | `high` | A red and white lattice mast with dishes over its equipment cabin. Footprint about 5 x 5 m. |
| `floodlight` | 3.2 x 17.1 x 1.2 | `high` | A stadium or yard floodlight on a lattice leg. |
| `tower_crane` | 31.0 x 29.4 x 4.0 | `high` | A building-site crane: ballast blocks to hide behind, a mast and a long jib along +x. |
| `monument_column` | 8.8 x 14.3 x 8.8 | `size` | A column with a figure on a stepped plinth: the middle of a roundabout. The plinth is waist-high cover. |
| `statue_plinth` | 2.8 x 4.8 x 2.8 | `size` | A figure on a stone plinth: cover on all sides. |
| `chimney_stack` | 6.1 x 24.5 x 6.1 | `size`, `high` | A brick factory chimney on a square base that gives full cover. |
| `headframe` | 5.2 x 14.9 x 9.2 | `high` | A mine shaft head: braced legs, two winding wheels and a shaft collar to crouch behind. |
| `watch_tower` | 4.3 x 7.0 x 10.0 | `high`, `masonry` | A guard post: a stair up its back to a platform with a parapet and a tin roof. About 3.6 m square and a further 7 m of stair towards -z. |
| `prison_wall` | 12.0 x 4.8 x 0.7 | `length`, `high` | A tall concrete wall with coiled wire, along x. |
| `fort_wall` | 10.0 x 4.1 x 1.4 | `length`, `high` | A thick old stone wall with battlements, along x. |
| `hoarding` | 8.0 x 2.5 x 0.1 | `length`, `high` | A building-site fence of mismatched tin sheets, patched with posters. Full cover, thin. |
| `aqueduct_pier` | 19.5 x 7.1 x 6.3 | `w`, `d`, `span`, `arches` | One pier of an old aqueduct with the half arches either side, along x: put piers `w + span` apart and the arches meet. The pier is solid; walk and shoot through the arches. `arches`: `both`, or `left`, `right`, `none` for the end of a run. |
| `arch_fill` | 8.5 x 7.1 x 6.3 | `span`, `low` | Brick wall closing one arch of `aqueduct_pier`, at the middle of the arch, same `span`. `low`: a breast-high wall to shoot over. |
| `bullring_barrier` | 5.0 x 1.4 x 0.3 | `length`, `high` | The red plank fence round the sand, along x: cover to crouch behind. |
| `boom_barrier` | 9.2 x 1.1 x 2.2 | `length`, `raised` | A checkpoint boom along x from its post at -x, with a sandbag sentry post. |
| `goal_posts` | 7.5 x 2.5 x 1.9 | `width` | Goal frame with a torn net, mouth towards +z. |
| `helipad` | 12.0 x 0.0 x 12.0 | `size` | A painted landing circle and H on the ground. |
| `windsock` | 2.7 x 6.4 x 0.7 | none |  |
| `c47_wreck` | 28.0 x 4.6 x 28.3 | none | A crashed C-47 at true size, nose towards +x, broken open behind the wing, a wing and an engine torn off: walk through the break. Model in `models/c47`. |
| `mig23` | 16.7 x 4.9 x 13.9 | none | A parked jet fighter, nose towards +x; walk under the wings. Model in `models/mig23`. |
| `cessna` | 8.3 x 2.7 x 11.0 | none | A parked light aeroplane, nose towards +x. Model in `models/cessna`. |
| `runway` | any x 0.3 x width+1 | `length`, `width`, `marks`, `lamps` | Runway paint and edge lamps along x; lay asphalt paving under it. `marks`: how far out the threshold bars and numbers stand. |
| `taxi_line` | `length` x 0 x 0.24 | `length` | A yellow guide line along x. |
| `parking_bays` | bays*2.8 x 0.1 x 5.5 | `bays` | Marked parking bays with wheel stops, open towards +z. |
| `tent` | 4.4 x 2.3 x 3.6 | `w`, `d`, `collapsed` | A relief tent along x, or what is left of one. Canvas: it hides, it does not stop much. |
| `scaffold` | 8.1 x 6.3 x 6.8 | `length`, `high` | A plank walk on scaffold poles along x, with its stair: a firing step against a wall or a frame. |
| `fallen_span` | 20.4 x 1.3 x 6.1 | `length`, `width` | A blown bridge deck in broken slabs along x: waist-high cover to cross behind. |
| `fuel_pumps` | 8.3 x 4.9 x 6.7 | `length` | A filling-station forecourt along x: a canopy on posts over two pumps on their island. |
| `loading_rack` | 14.4 x 6.0 x 7.5 | `length` | A tanker loading gantry along x: a railed walk with its stair over the bay (+z side free for a lorry), pipes and drop arms. |
| `shed_hall` | 40.7 x 7.6 x 24.7 | `w`, `d`, `high`, `skin`, `free` | A working shed: wide doorways standing open on every free side, a tin gable roof, goods stacked inside. |
| `hangar` | 50.1 x 11.6 x 40.2 | `w`, `d`, `high`, `free` | An aircraft hangar, its big doorway towards +z, barrel roof, workbenches and crates inside. |
| `market_hall` | 16.7 x 6.2 x 40.7 | `w`, `d`, `free` | An open-sided iron market hall: posts, low counters to fight behind, a double tin roof. |
| `market_roof` | 100.7 x 6.6 x 90.0 | `w`, `d`, `bay` | Just the great roof on posts over a yard of stalls (place the stalls separately). |
| `stand` | 60.1 x 6.6 x 18.1 | `w`, `d`, `rooms`, `free`, `shade` | A stand with its terraces facing +z: concrete steps with two stair aisles up to a walk along the top. rooms: changing rooms and offices under the back, with doors (else it is solid). |
| `unfinished_tower` | 36.0 x 20.5 x 36.9 | `w`, `d`, `floors`, `climb`, `bay` | An abandoned concrete frame: columns and bare floors, open all round, stairs to the lower floors, scaffold, tarpaulins and bent rods above. |
| `control_tower` | 13.8 x 19.0 x 14.1 | `w`, `d`, `floors`, `free` | An airfield tower: a walk-in ground floor with a stair to its roof, a shaft and a glass cab above. |
| `civic_hall` | 30.4 x 7.6 x 21.0 | `w`, `d`, `storeys`, `colour`, `free`, `want`, `dome`, `clock`, `stone`, `crosses`, `sign` | A public building on any footprint: a walk-in ground floor with cornices, pilasters and a parapet, and on top of it what tells it apart: a dome, a clock pediment (station) or crosses (tomb house). |
| `station_hall` | 60.4 x 8.9 x 21.0 | `w`, `d`, `storeys`, `free`, `want` |  |
| `signal_cabin` | 10.0 x 6.5 x 10.1 | `w`, `d`, `free` | A railway signal box: walk-in brick base, glazed cabin and lever frame windows above. |
| `boiler_house` | 15.1 x 22.0 x 14.7 | `w`, `d` | A shut brick boiler house with its stack: scenery and full cover. |

## Fitted pieces

From `kit/urban_fit.py`, for any footprint ([URBAN.md](URBAN.md)). `roof_link` is a walking deck between roofs, so
no sample size is given.

| Piece | Size (m) | Options | What |
|---|---|---|---|
| `fit_hall` | 14.0 x 6.6 x 12.9 | `w`, `d`, `storeys`, `colour`, `wear`, `free`, `want`, `sign`, `awning`, `roof`, `upper`, `use`, `gaps`, `doors_at`, `leaf` | An enterable building of any size: a hallway with an exit at each open end (rooms in a row if it is too shallow for one), painted storeys above. roof: 'flat', 'tile', or 'deck' (one storey, walkable, parapet with `gaps` {side: [[from, to]]}). use: 'rooms', 'shop', 'cafe' or 'offices' (the furniture). doors_at {side: [centre]}: doors that must be exactly there. leaf {side: colour}: the doors on that side are that colour ('green', 'blue', 'brown', 'red'), to tell a door by. |
| `fit_church` | 30.1 x 13.6 x 43.0 | `w`, `d`, `colour`, `wear`, `high` | A large church, front = +z: great door, a door in each other wall, two rows of piers, pews, tile roof, curved mission parapet over the front. |
| `fit_tower` | 12.6 x 17.8 x 14.6 | `w`, `d`, `floors`, `colour`, `wear`, `want`, `free` | A bell tower: an enterable room below, blind storeys and an open belfry above. |
| `arcade` | 12.0 x 3.1 x 3.0 | `length`, `depth`, `colour`, `wear`, `high` | A covered walk along x, open to +z: piers with turn points, a beam and a roof. It counts as a building so that the roof lifts when a fighter walks under it. |
| `roof_stair` | 1.4 x 4.0 x 5.9 | `rise`, `width`, `wall` | An outside stair climbing towards -z beside a wall on its +x (wall=1) or -x (wall=-1) side, with a landing whose deck reaches 0.9 m past the wall face (0.7 m from the stair's centre line) onto the roof. |
| `roof_link` | | `length`, `width`, `high`, `rails`, `solid` | A walkway along z at roof height. Joins the roofs of two houses (the parapets need matching gaps); a long one with `rails` is a footbridge over a street, on posts at its quarter points. `solid` gives it closed sides chest high to a crouching man, in place of the bars: cover all the way over. |
| `cafe_table` | 1.6 x 0.8 x 0.8 | none |  |
| `fit_bus` | 3.1 x 3.4 x 10.5 | `colour` | A country bus lying along z (the footprint urban_fit asks for), in place of its plain box. |
| `fit_booth` | 4.5 x 2.9 x 3.5 | `w`, `d`, `colour`, `cloth` | A feast-day booth: painted boarding (full cover) under one sheet of striped canvas, high at the front. |
| `fit_crate` | 4.0 x 2.4 x 3.0 | `w`, `d`, `high`, `texture` | A solid box of any size. Wooden ones are stacks of crates, each face of a crate one picture. |

## Terrain pieces

From `kit/urban_terrain.py`; the mock-up converter places them.

| Piece | Options | What |
|---|---|---|
| `terrain_water` | `faces`, `solid`, `level`, `depth` | A sheet of water over the bed the piece stands on. solid: rectangles nobody can walk in. |
| `terrain_bridge` | `length`, `width`, `high`, `drop`, `rails` | A bridge along x. Stands at its middle on the bed `drop` below the deck; `high` is the deck. |
| `terrain_stair` | `width`, `length`, `rise`, `left`, `right` | Stone treads on a ramp of ground climbing towards +z, with walls up or down to the ground beside it (left, right: that ground at each tread, from the foot). |
| `terrain_retaining` | `length`, `low`, `high` | A stretch of retaining wall along x, 1.5 m in front (+z) of where the piece stands; the ground behind it is at `high`. Its ends are corners to fire round, so it counts as wall; the cliff itself stops walking. |
| `terrain_rail` | `length`, `rise` | A stretch of railway along x: ballast, sleepers and two rails, all low enough to step over. rise: how much higher the far (+x) end is. |
| `terrain_floating` | `of`, `options`, `lift` | Another piece lifted off the water bed it stands on, so that it floats. |

## The game's own models

Read from your copy of the game when the map is built (from the level named). A built level holds a copy: share it
only with people who own the game. They are scenery.

| Piece | Size (m) | From the level |
|---|---|---|
| `game_bench` | 2.6 x 1.3 x 1.2 | CiudadDeOro |
| `game_chair` | 0.8 x 1.1 x 0.9 | Artrigo |
| `game_stool` | 0.5 x 1.1 x 0.6 | Artrigo |
| `game_table` | 1.4 x 0.8 x 0.8 | Artrigo |
| `game_plank_table` | 1.6 x 1.1 x 1.0 | CoCaplant |
| `game_trash_can` | 0.8 x 1.0 x 0.8 | Artrigo |
| `game_fruit_cart_a` | 3.9 x 2.1 x 2.0 | Artrigo |
| `game_fruit_cart_b` | 3.9 x 2.1 x 2.0 | Artrigo |
| `game_hand_cart_a` | 2.7 x 1.0 x 1.3 | Artrigo |
| `game_hand_cart_b` | 2.7 x 1.0 x 1.3 | Artrigo |
| `game_statue_monument` | 3.4 x 9.1 x 3.4 | Artrigo |
| `game_statue_tall` | 4.8 x 10.9 x 2.2 | Kampesino |
| `game_lamp` | 0.6 x 4.8 x 0.6 | Artrigo |
| `game_lamp_arm` | 1.5 x 5.7 x 0.6 | Artrigo |
| `game_basket` | 0.5 x 0.7 x 0.5 | Olvidad |
| `game_pot` | 0.9 x 0.5 x 0.9 | CoCaplant |
| `game_bell` | 2.2 x 2.2 x 2.2 | Olvidad |
| `game_car_sedan` | 1.8 x 1.4 x 4.5 | Artrigo |
| `game_car_hatch` | 1.8 x 1.4 x 3.8 | Artrigo |
| `game_car_hatch_red` | 1.8 x 1.4 x 3.8 | Artrigo |
| `game_car_hatch_blue` | 1.8 x 1.4 x 3.8 | Artrigo |
| `game_car_coupe` | 1.9 x 1.3 x 4.6 | Artrigo |
| `game_police_car` | 1.9 x 1.3 x 4.6 | Kampesino |
| `game_jeep` | 1.9 x 2.2 x 4.2 | Artrigo |
| `game_barrel` | 0.7 x 1.0 x 0.7 | Artrigo |
| `game_wood_barrel` | 0.8 x 1.0 x 0.8 | CiudadDeOro |
| `game_box` | 1.0 x 0.5 x 1.0 | Artrigo |
| `game_box_small` | 0.5 x 0.5 x 0.6 | Artrigo |
| `game_crate_open` | 0.7 x 0.4 x 0.8 | Artrigo |
| `game_weapon_crate` | 2.0 x 1.0 x 1.0 | CiudadDeOro |
| `game_ammo_box` | 0.8 x 0.6 x 0.4 | Artrigo |
| `game_cargo_crate` | 2.2 x 2.2 x 1.8 | Artrigo |
| `game_sandbags` | 2.3 x 0.9 x 3.1 | CoCaplant |
| `game_cargo_bin` | 1.8 x 1.5 x 2.2 | Artrigo |
| `game_container` | 7.6 x 3.0 x 5.2 | CiudadDeOro |
| `game_container_rust` | 7.8 x 3.8 x 4.5 | CiudadDeOro |
| `game_wagon` | 21.9 x 4.4 x 3.4 | Artrigo |

The game's vehicles (`ural`, `hilux` and the rest) are listed in [KIT.md](KIT.md). Several kit pieces are also
built from the game's models or pictures, among them `bench`, `street_lamp`, `dumpster`, `street_cart` and
`burnt_car`.

## Comparing with the game

```
python kit/urban_compare.py --dump before.pkl          # before you change anything
blender --background --factory-startup --python kit/urban_compare.py -- <out dir> --before before.pkl
```

One sheet per class (before, yours, the game's: one camera, one light, one scale) and `model_metrics.md`:
triangles, texels per metre, brightness, saturation and wear, marked against the game's piece. Silhouette is judged
by eye. The sheets show the game's art: keep them out of the repository.

## Arranging a square

A centrepiece (`fountain_grand` or `plaza_monument`) on a `rosette`, `curved_bench` round it, walks to the sides,
`grove_planter` and `planter_large` set so that no lawn can be shot the length of, the market together on one side
with stalls facing each other, and something in every quarter (`bandstand`, a second monument, `garden_border`,
`hedge`, `flowerbed`, `street_clock`, `ornate_lamp`, `litter_bin`). Use `house_front` only on walls that have no
windows of their own, `church_front` on a plain church front (`width`, `high` to match), and `cafe_terrace` before
a cafe front. Then run `python kit/urban_check.py --layout` and `python kit/check_map.py`.
See [AGENT-DESIGN.md](AGENT-DESIGN.md).
