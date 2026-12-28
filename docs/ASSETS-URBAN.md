# Urban props catalogue

Assets from `kit/urban_props*.py`. `kit/urban_prefabs.py` loads them by itself, so a layout names them like any other piece: `{"asset": "planter_large", "at": [x, z], "yaw": 0, "options": {}}`.

Sizes are width x height x depth in metres for one sample (seed 3); options left out are chosen at random from the layout seed. Heights for cover: a standing fighter is about 1.8 (measured from the body mesh: 1.58 without the head); a crouching one about 1.2 (estimate, not measured). Half cover is 1.05, full 2.1.
Benches, chairs, lamps and the like that stop walking but are not listed as cover are too thin to count on.

Pictures are Blender renders (high camera, then eye level), not game screenshots. They are kept outside the repository because some show the game's textures.

## plaza

### `plaza_floor`
96.0 x 0.3 x 96.0 m, 2100 triangles. Options: size, walk, lawns, medallion, lift.
The whole square's paving: a dark border, two broad crossing walks edged in setts, four lawns with kerbs (walkable), a rosette in the middle. Flat ground only; lay it over any plain paving.
Cover: Walked over.

### `rosette`
23.9 x 0.0 x 23.9 m, 416 triangles. Options: radius, lift.
A round paving medallion with an eight-point star, for the middle of a square or under a monument.
Cover: Walked over.

### `walkway`
16.0 x 0.0 x 4.8 m, 12 triangles. Options: length, width, surface, edge.
A paved walk along x with an edging, to lead across a lawn or an open square.
Cover: Walked over.

### `plaza_monument`
7.1 x 9.3 x 7.1 m, 1844 triangles. Options: figure, chain.
The square's centrepiece. figure: 'statue' (the game's own bronze on its pedestal, 10 m), 'obelisk' (9 m), 'column' (a victory column, 8 m), 'bust' (a founder's bust, 3 m). Half cover round the plinth, full cover behind the shaft.
Cover: Plinth 1.05 (half) with 8 turn points; shaft, column or statue blocks to 5-6 (full).

### `stele`
3.7 x 3.1 x 1.1 m, 90 triangles. Options: width.
A memorial wall with a bronze plaque and a moulded top: full cover in the open.
Cover: Full (2.3), turn points at both ends.

### `fountain_grand`
9.7 x 4.7 x 9.7 m, 2026 triangles. Options: radius, style.
A large fountain, about 10 m across: a stepped basin with 1.0 m walls (half cover all round) and a high centre. style: 'tiered' (two bowls, 4.6 m), 'figure' (a bronze on a rock of pedestals), 'column'.
Cover: Basin wall 1.0 (half) all round; centre full. Octagon, so no turn points.

### `fountain_small`
3.5 x 2.2 x 3.5 m, 424 triangles. Options: radius.
A small fountain for a patio or a street corner: an eight-sided basin and one bowl.
Cover: 0.8 (low).

### `bandstand`
7.5 x 6.4 x 7.5 m, 3026 triangles. Options: radius, colour.
An eight-sided bandstand at ground level: a tiled floor, a 1.05 m balustrade (half cover) with four ways in, turned columns and a tin dome, 6 m.
Cover: Balustrade 1.05 on four sides (half), four ways in; columns.

## planting

### `planter_large`
9.2 x 6.5 x 6.1 m, 2441 triangles. Options: trees, tree, stone, finial.
A big grove_planter (three to five trees), what a layout gets when it asks for 'a large planter'.
Cover: Walls 1.05 (half), corner piers 2.1 (full), turn points at the corners.

### `grove_planter`
9.2 x 6.5 x 6.1 m, 2441 triangles. Options: trees, tree, w, d, stone, finial.
A long raised bed holding two to five trees: walls 1.05 high (half cover along every side) between corner piers 2.1 high (full standing cover), turn points at the corners. finial: ball, urn, lamp.
Cover: Walls 1.05 (half), corner piers 2.1 (full), turn points at the corners.

### `planter_small`
5.4 x 5.6 x 5.8 m, 385 triangles. Options: shape, tree, stone, size.
One tree in a raised planter, 1.05 high: half cover all round. shape: square (turn points at its four corners), octagon, round. tree: ceiba, laurel, almond, flame, palm.
Cover: 1.05 (half). Square: turn points at its corners; octagon and round: none.

### `palm_planter`
4.4 x 5.9 x 4.5 m, 471 triangles. Options: stone.
A palm in a turned stone pot. Stops walking; the pot is half cover.
Cover: 1.05 pot (half, small).

### `urn_planter`
1.2 x 1.7 x 1.2 m, 276 triangles. Options: bloom, tall.
A stone urn of flowers on a plinth: marks a path's end. Stops walking, not cover.
Cover: Stops walking; not meant as cover.

### `flowerbed`
5.2 x 0.6 x 2.6 m, 170 triangles. Options: shape, w, d, bloom.
A low bed with a stone kerb, 0.3 high: colour and pattern, walked over. shape: rect, round, diamond.
Cover: Walked over.

### `hedge`
4.0 x 1.1 x 1.1 m, 100 triangles. Options: length, high, flowers.
A clipped garden border along x, 1.05 high: hides a crouching fighter; bullets go through leaves and the stone footing.
Cover: Hides to 1.05; turn points at the ends.

### `garden_border`
10.4 x 6.6 x 8.4 m, 1255 triangles. Options: w, d, gap, flowers.
A parterre: hedges round a rectangle with a way in on each side, a tree planter in the middle.
Cover: Hedges 0.95 (half) and a small planter.

### `shade_tree`
5.5 x 6.6 x 5.3 m, 393 triangles. Options: kind, size.
A broadleaf tree standing on its own. kind: ceiba, laurel, almond, flame.
Cover: Stops walking; not meant as cover.

### `palm_tree`
5.8 x 6.6 x 5.8 m, 283 triangles. Options: high.
A tall palm standing on its own.
Cover: Stops walking; not meant as cover.

## seating and cafe

### `park_bench`
2.6 x 0.9 x 0.7 m, 314 triangles. Options: style, length, colour.
A bench, front +z. style: 'iron' (cast ends, slats), 'stone', 'wood', 'double' (back to back).
Cover: Stops walking (0.8); thin.

### `curved_bench`
6.6 x 0.9 x 1.4 m, 360 triangles. Options: radius, degrees, colour.
A bench bent round part of a circle, facing its centre: set four round a fountain. Origin at the centre of the circle; the seat is at z = -radius.
Cover: Stops walking (0.7).

### `cafe_set`
1.5 x 1.0 x 1.8 m, 638 triangles. Options: seats, chair, table, umbrella, colour.
A cafe table with two to four chairs, with or without an umbrella. chair: bentwood, iron, slat; table: round, square; umbrella: True or False; colour: cream red green blue yellow.
Cover: Stops walking; not meant as cover.

### `cafe_umbrella_table`
2.5 x 2.8 x 2.5 m, 766 triangles. Options: cloth, chair.
A cafe table with chairs and an umbrella of the given colour.
Cover: Stops walking; not meant as cover.

### `cafe_terrace`
9.2 x 2.8 x 5.1 m, 2510 triangles. Options: w, d, colour, planters.
A cafe's pavement terrace to lay in front of a shop front (the front of the house at -z): tables in a row under matching umbrellas, a tiled floor, flower boxes at the outer edge with a way through, a menu board.
Cover: Stops walking; not meant as cover.

### `menu_board`
0.7 x 1.0 x 0.5 m, 48 triangles. Options: none.
A chalkboard on an A frame.
Cover: Walked over.

### `flower_box`
2.2 x 1.0 x 0.7 m, 60 triangles. Options: length.
A long wooden trough of flowers on feet: the edge of a terrace.
Cover: Stops walking; not meant as cover.

## market

### `news_kiosk`
2.6 x 2.9 x 2.1 m, 274 triangles. Options: colour, sign.
A newsstand booth, 2.2 x 1.6: one box, front wall 2.75, back 2.25 (full cover), one sloped tin roof, a selling window with a shutter frame, counter, jars, name board and posters.
Cover: Full (2.25), turn points.

### `stall_slope`
2.7 x 2.9 x 2.2 m, 868 triangles. Options: cloth, wide, goods.
A market stall: canvas roof sloping from 2.75 at the front to 2.2 at the back, canvas back and side walls up to it, a counter of goods. goods: fruit, vegetables, cloth, pottery, fish, hats.
Cover: Counter 0.85; back canvas stops walking.

### `market_row`
11.8 x 2.9 x 2.5 m, 4170 triangles. Options: count, spacing, goods.
A row of stalls side by side, no two selling the same thing next to each other.
Cover: Stops walking; not meant as cover.

### `umbrella_stall`
2.8 x 2.6 x 2.9 m, 679 triangles. Options: colour, goods.
A trader's low table under a big umbrella.
Cover: Stops walking; not meant as cover.

### `produce_cart`
1.5 x 1.1 x 2.2 m, 710 triangles. Options: goods.
A two-wheeled barrow heaped with fruit, shafts resting on a leg.
Cover: 1.0 (half).

### `ice_cream_cart`
1.7 x 2.4 x 1.7 m, 596 triangles. Options: colour.
A pushcart freezer under a small umbrella.
Cover: 1.05 (half).

### `shoeshine`
1.2 x 2.2 x 1.1 m, 200 triangles. Options: none.
A shoe shiner's high chair and box.
Cover: Stops walking; not meant as cover.

## street

### `street_clock`
1.1 x 5.0 x 0.6 m, 584 triangles. Options: colour.
A four-metre iron clock post with two faces.
Cover: Stops walking; not meant as cover.

### `ornate_lamp`
0.6 x 4.3 x 0.6 m, 288 triangles. Options: arms, colour.
A cast-iron plaza lamp, one lantern on top or three.
Cover: Stops walking; not meant as cover.

### `flagpole`
2.3 x 7.2 x 1.2 m, 108 triangles. Options: flag.
A flag on a stepped base.
Cover: Stops walking; not meant as cover.

### `litter_bin`
0.6 x 1.1 x 0.6 m, 333 triangles. Options: style.
A bin: 'iron' (slatted on a post), 'barrel' (a painted drum), 'game' (the game's own can).
Cover: Stops walking; not meant as cover.

### `bollard_chain`
6.2 x 0.9 x 0.2 m, 648 triangles. Options: length, style, chain.
Turned bollards along x with chains slung between. style: 'iron', 'stone'. Walked between.
Cover: Stops walking; not meant as cover.

### `poster_column`
1.4 x 3.4 x 1.4 m, 300 triangles. Options: none.
A round advertising column with a domed cap: full cover, small.
Cover: Full (2.6), narrow.

## facades

### `house_front`
10.0 x 7.2 x 0.7 m, 3190 triangles. Options: width, storeys, colour.
A whole front's dressing for a plain wall `width` wide: windows with shutters, balconies, shop sign and awning, cornices or tiled eave, drainpipe, washing, air conditioners. Every seed gives a different house. The ground floor keeps a 2 m gap in the middle for the building's own door.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `church_front`
12.1 x 11.1 x 1.1 m, 2827 triangles. Options: width, high.
The dressing of a church front `width` wide whose wall is `high`: pilasters, a great door surround, a rose window, a cornice, the bell gable and its cross, two lamps.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `window`
2.4 x 1.7 x 0.2 m, 240 triangles. Options: y, wide, high, colour, shutters, arched, flowers.
A window with a moulded frame, sill, lintel and louvred shutters. shutters: open, closed, ajar, none; arched: True or False; flowers: a box of flowers under the sill.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `window_grille`
1.6 x 1.8 x 0.3 m, 547 triangles. Options: y, wide, high.
A ground-floor window behind a bellied wrought-iron grille.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `door_surround`
1.9 x 3.0 x 0.2 m, 193 triangles. Options: wide, high, style, colour.
A dressed frame round a doorway already in a wall (nothing blocks the way): 'arch', 'pediment', 'lintel'.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `iron_balcony`
2.4 x 3.0 x 1.0 m, 1060 triangles. Options: width, y, curved, awning, colour.
A first-floor balcony: a stone slab on brackets, a bellied or straight iron railing, a shuttered french window behind. curved: True for the bellied front.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `shop_awning`
3.0 x 0.9 x 1.3 m, 92 triangles. Options: width, y, style, cloth, out.
A cloth awning with its own sides. style: 'slope' (scalloped edge), 'dome' (a curved hood).
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `shop_sign`
3.1 x 1.2 x 0.4 m, 96 triangles. Options: name, style, width, y.
A shop name. style: 'board' (framed, over the door), 'hanging' (double sided on an iron arm), 'painted' (straight on the wall). name: one of the kit's invented names.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `cornice`
6.0 x 0.3 x 0.2 m, 360 triangles. Options: length, y, style, colour.
A moulded band along a wall or its top. style: 'dentil', 'stepped', 'brick'.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `tile_eave`
6.0 x 0.5 x 0.8 m, 398 triangles. Options: length, y, out.
A row of clay roof tiles over a wall head, with rafter ends under them.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `drainpipe`
0.3 x 3.0 x 0.3 m, 121 triangles. Options: high, broken.
A rain pipe down a corner, with its hopper; some have lost their foot.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `ac_unit`
0.8 x 2.4 x 0.3 m, 47 triangles. Options: y.
A rusting window air conditioner on brackets, with its drip hose.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `laundry_line`
5.0 x 1.0 x 0.7 m, 121 triangles. Options: length, y, out.
Washing on a line between two wall arms: shirts, trousers, sheets.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `poster_wall`
2.5 x 1.5 x 0.0 m, 8 triangles. Options: count, width, y.
Bills pasted over one another at shoulder height.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `mural`
3.6 x 2.4 x 0.0 m, 2 triangles. Options: kind, width, y, high.
A painted wall. kind: 'coast', 'people'.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `wall_lamp`
0.3 x 0.5 x 0.7 m, 141 triangles. Options: y.
A lantern on a scrolled iron arm.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `wall_clock`
1.6 x 1.4 x 0.2 m, 166 triangles. Options: y, radius.
A clock on a house front in a moulded surround.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `bell_gable`
4.7 x 4.8 x 0.7 m, 560 triangles. Options: width, y, bell.
An espadana to stand on a church front's wall head: two arched openings with bells, a curved top, a cross.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `rose_window`
2.5 x 2.5 x 0.2 m, 380 triangles. Options: y, radius.
A round window of coloured glass in a moulded stone ring.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

### `pilaster`
0.9 x 6.0 x 0.3 m, 92 triangles. Options: high.
A flat column with base and capital, to break up a church or town-hall front.
Cover: Wall piece: origin on the wall face, sticks out to +z. No collision.

## game's own

### `game_bench`
2.6 x 1.3 x 1.2 m, 328 triangles. Options: none.
The game's own model (level CiudadDeOro), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_chair`
0.8 x 1.1 x 0.9 m, 560 triangles. Options: none.
The game's own model (level Artrigo), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_stool`
0.5 x 1.1 x 0.6 m, 327 triangles. Options: none.
The game's own model (level Artrigo), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_table`
1.4 x 0.8 x 0.8 m, 308 triangles. Options: none.
The game's own model (level Artrigo), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_plank_table`
1.6 x 1.1 x 1.0 m, 198 triangles. Options: none.
The game's own model (level CoCaplant), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_trash_can`
0.8 x 1.0 x 0.8 m, 274 triangles. Options: none.
The game's own model (level Artrigo), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_fruit_cart_a`
3.9 x 2.1 x 2.0 m, 2153 triangles. Options: none.
The game's own model (level Artrigo), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_fruit_cart_b`
3.9 x 2.1 x 2.0 m, 2153 triangles. Options: none.
The game's own model (level Artrigo), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_hand_cart_a`
2.7 x 1.0 x 1.3 m, 1451 triangles. Options: none.
The game's own model (level Artrigo), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_hand_cart_b`
2.7 x 1.0 x 1.3 m, 1256 triangles. Options: none.
The game's own model (level Artrigo), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_statue_monument`
3.4 x 9.1 x 3.4 m, 2480 triangles. Options: none.
The game's own model (level Artrigo), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_statue_tall`
4.8 x 10.9 x 2.2 m, 1710 triangles. Options: none.
The game's own model (level Kampesino), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_lamp`
0.6 x 4.8 x 0.6 m, 198 triangles. Options: none.
The game's own model (level Artrigo), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_lamp_arm`
1.5 x 5.7 x 0.6 m, 348 triangles. Options: none.
The game's own model (level Artrigo), read from your copy.
Cover: Stops walking; not meant as cover.

### `game_basket`
0.5 x 0.7 x 0.5 m, 146 triangles. Options: none.
The game's own model (level Olvidad), read from your copy.
Cover: Walked over.

### `game_pot`
0.9 x 0.5 x 0.9 m, 88 triangles. Options: none.
The game's own model (level CoCaplant), read from your copy.
Cover: Walked over.

### `game_bell`
2.2 x 2.2 x 2.2 m, 144 triangles. Options: none.
The game's own model (level Olvidad), read from your copy.
Cover: Walked over.

## Alley and wall dressing

From `kit/urban_props_alley.py`. Blank side walls, back walls and alleys look unfinished; one entry dresses a stretch.

### `dressed_wall`
Options: `length` (10), `height` (3.0, the wall's top), `paint` (1), `ground` (1), `services` (true). 0 turns a part
off, 2 crowds it. Graffiti, bills, painted adverts and fallen render on the wall; pipes, cables, meters or a vent;
bags, bins, crates, pallets or a skip at its foot, never more than 1.3 m out. Put `at` on the wall face, at the
middle of the stretch, with `yaw` so that +z points away from the wall (0 = the wall looks north, 90 = east,
180 = south, 270 = west).

```json
{"asset": "dressed_wall", "at": [12, -8.5], "yaw": 90, "options": {"length": 9, "height": 3}}
```

For both sides of an alley let the kit write the entries (centre line from, to, wall-to-wall width):

```python
import urban_props_alley as alley
layout['place'] += alley.dress_alley((-20, 4), (6, 4), 3.4, seed=5)
```

Rules: do not put it across a door or a window (it does not know where they are); leave ground clutter off
(`"ground": 0`) where an alley is under 3 m wide, then run `python kit/urban_check.py --layout`.

### Single pieces

| Piece | Options | What | Walking |
|---|---|---|---|
| `graffiti` | `n` (0-7), `width`, `y` | spray paint or brush lettering | free |
| `wall_advert` | `n` (0-7), `width`, `y` | faded painted advert | free |
| `wall_bills` | `n` (0-3), `width`, `y` | pasted and torn bills | free |
| `wall_patch` | `n` (0-3), `width`, `y` | fallen render, brick showing | free |
| `wall_pipes`, `meter_bank`, `cable_run`, `vent_duct` | `high`, `count`, `length`/`y` | services | free |
| `skip` | `colour` green/blue/rust, `lid` shut/open/half | wheeled steel container, 2 x 1.25 x 1.2 m | half cover |
| `dumpster` | `open` | the game's own lidded bin | half cover |
| `bin_cluster` | `count` | the game's dustbins and drums | stops |
| `bin_bags`, `litter` | `count`, `radius` | refuse on the ground | free |
| `pallet_lean` | `count` | pallets stood against a wall | free |

The paint, bills and patches are `decal` pieces: cut-out pictures written the way the shipped levels write wire
fences (`ONEBIT`, `Transparent`) and left out of the physics, so they stop neither men nor bullets.  Not yet looked
at in the game.

Signs: two houses of one map never carry the same shop sign; a second use, even one a layout names, is swapped for
the least used one (the fuel company's excepted).  `python kit/urban_check.py --text` lists any lettering that would
read backwards.

## The game's own models

Also placeable by name, read from your copy at build time: `game_car_sedan`, `game_car_hatch`,
`game_car_hatch_red`, `game_car_hatch_blue`, `game_car_coupe`, `game_police_car`, `game_jeep`, `game_barrel`,
`game_wood_barrel`, `game_box`, `game_box_small`, `game_crate_open`, `game_weapon_crate`, `game_ammo_box`,
`game_cargo_crate`, `game_cargo_bin`, `game_sandbags`, `game_container`, `game_container_rust`, `game_wagon` (a
22 m passenger railcar). The vehicles `hilux`, `ural`, `uaz`, `gaz`, `benz`, `chevi`, `willys`, `unimog` and the
rest of `gamevehicles.MODELS` are the game's too.

Several of the kit's own names are now built from them: `burnt_car` and `car_stack` (cars in their wrecked skins),
`pickup`, `truck`, `crates`, `crate_row`, `rack`, `drums`, `bench`, `street_lamp`, `dumpster`, `street_cart`.
`bus`, `wagon`, `tyres`, `sandbags` and the shipping containers use the game's wheel, container and sandbag
pictures, mapped as the game maps them.

## Comparing with the game

```
python kit/urban_compare.py --dump before.pkl          # before you change anything
blender --background --factory-startup --python kit/urban_compare.py -- <out dir> --before before.pkl
```

One sheet per class (before, yours, the game's: one camera, one light, one scale) and `model_metrics.md`: triangles,
texels per metre, brightness, saturation and wear, with marks against the game's piece. Silhouette is judged by
eye. The sheets show the game's art: keep them out of the repository.

## Arranging a square

A centrepiece (`fountain_grand` or `plaza_monument`) on a `rosette`, curved benches round it, walks to the sides,
`grove_planter` and `planter_large` set so that no lawn can be shot the length of, the market together on one side
with stalls facing each other, and something in every quarter (`bandstand`, a second monument, `garden_border`,
`hedge`, `flowerbed`, `street_clock`, `ornate_lamp`, `litter_bin`). Use `house_front` only on walls that have no
windows of their own, `church_front` on a plain church front (`width`, `high` to match), and `cafe_terrace` before
a cafe front. Then run `python kit/urban_check.py --layout` and `python kit/check_map.py`.
See [AGENT-DESIGN.md](AGENT-DESIGN.md).
