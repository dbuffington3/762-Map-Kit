# Interiors: what to build and how

Work order for the builder of `kit/interiors.py`. The rules for map authors are in
[MAP-BUILD-INSTRUCTIONS.md, 5.2](MAP-BUILD-INSTRUCTIONS.md#52-rooms-inside-a-building); this file says how the kit meets them.
Do the steps of section 9 in order. Where a number here and a check disagree, stop and report; do not loosen the check.

Status 2027-01-01: **design only, no kit code is changed.** The code in sections 10 and 11 was run as a trial on all 1,283 `fit_hall`
buildings of the 60 `mk_*` layouts, with
purposes from the sign and `use` and otherwise by chance, not yet by section 4's map table. It computes plans and furniture as rectangles. It has never been drawn, built into a level or seen in the game.

## 1. What is wrong now

`kit/urban_fit.py`, `fit_hall`: the hallway is 2.2 m between the middles of its walls (`HALL = 1.1`), `_split` cuts each side into equal
slices, and the furnishing loop puts at most one plain box in a room. `use` is mostly picked by chance
(`kit/urban_mockup.py`): 249 halls have `use: rooms` and a shop's sign.

## 2. The design in short

1. **Purpose first.** Every building gets a `purpose` (section 4). It gives the list of rooms, the rooms give the furniture.
2. **Four floor plans**, picked by size and purpose, mirrored and cut by the building's own seed:

| Plan | What it is | Short side needed | Share in the trial |
|---|---|---|---|
| `row` | rooms in a row, no hallway | under 8.8 m always | 10% |
| `front` | one or two large rooms on the street, smaller rooms behind | 8.8 m | about 42% |
| `open` | one great hall, a strip of small rooms at one end | 8.8 m, and 11 m long | about 21% |
| `spine` | hallway with rooms on both sides, one or two deep | **11.4 m** | about 27% |

3. **A hallway only where it earns its place.** 4.4 m from wall middle to wall middle, 4.2 m clear: twice the old one. Below 11.4 m it would
   leave rooms under 3.3 m deep, so those buildings have none. Over 26 m deep, the hallway moves towards the back and great rooms fill the front.
4. **Unequal rooms.** Lots are cut by weights, then shuffled. Trial: the middle building's largest room is 6.9 times its smallest.
   Twins are allowed only where real buildings have them (section 7, rule R4).
5. **Furniture from the game's own models**, stamped like the props in `kit/urban_props_game.py`. Bed, desk, wardrobe, sofa, locker, sink and
   toilet all exist. Nothing needs ComfyUI. Only counters and goods shelves are kit boxes (`_counter`, `_shelves`).
6. **Drawn only from inside.** Furniture is written `INNER`, as the game's own is, so a street full of furnished houses costs nothing to draw from outside.

## 3. Files and functions

### 3.1 New: `kit/interiors.py`

| Function | Does |
|---|---|
| tables `ROOMS`, `PURPOSES`, `F`, `K`, `TOO_DEEP`; `plan`, `doorways`, `furnish`, `reach` | take them from sections 10 and 11 as they stand |
| `apply(layout)` | for each `fit_hall` item without its own value, writes `purpose`, `tier`, `seed`, `mirror`, `clear` into its `options`. Changes nothing else, `use` least of all: population, lamps, light switches and windows read it |
| `purpose_of(item, layout)` | section 4 |
| `build_rooms(p, w, d, doors, free, inside, purpose, tier, seed, mirror, clear, stair)` | calls `plan` and `doorways`, draws the inner walls, calls `furnish` and `draw` for each room, fills `p.rooms`, returns the windows wanted as `[(side, centre)]` |
| `draw(p, thing, cx, cz, q, tier, rng)` | section 5: stamps the parts, turned by `q * pi / 2`, and blocks the thing's rectangle |

`seed` = `zlib.crc32(repr((layout name, at)).encode())`. Never the shared `rng`: one more draw from it would change every later building.

**Neighbours differ.** In `apply`, take the halls in order. Compare each with those already done within 60 m that have the same
purpose and sides within 10%. The n-th such neighbour gets `seed + n` and `mirror = n % 2 == 1`. Mirroring: plan with the outer doors' x negated, then negate
every x of the result.

**`clear`**: `[[x, z], ...]` in the building's own axes. Collect every point of the layout that lies inside the
footprint: `entries`, `exits`, `game.places`, `battle_places`, patrol nodes, and chests, people or props placed there. Turn them back with
`geom.turn(x - at_x, z - at_z, -yaw)`. No furniture within 1.0 m and no inner wall within 0.6 m of one: if a wall falls there, try the next seed (up to 20), then plan `open`, then fail
with the building's position.

### 3.2 `kit/urban_fit.py`

1. `HALL = 2.2`. `PASS` goes: the passages from outer doors to the hallway are replaced by real rooms (lobby, reception, stock) with a 2.6 m opening to the hallway.
2. `fit_hall(..., leaf=None, purpose=None, tier=None, seed=None, mirror=False, clear=None)`. **Append at the end**: five callers in
   `kit/urban_props_landmarks.py` (arena rooms, `control_tower`, `civic_hall` and `station_hall`, `signal_cabin`, `_b_tall`) pass arguments by position.
   With `purpose=None` use the sign's trade, then `use`: `shop`, `cafe`, `offices`, else `house` under 220 m2 and `flats` from there. With `seed=None` draw it from `rng`.
3. The `turned` branch calls `fit_hall` again with a list of arguments. Pass the new ones too. `clear` points turn with it: a map point (x, z) becomes
   `geom.turn(x, z, -pi/2)`. Test with a point near one corner.
4. Replace `_hall_interior`, `_row_interior`, `_split` and the furnishing loop by `interiors.build_rooms`. Keep `_plan_doors` (`halls = d >= 8.0` as now: it only centres
   the end doors), `_fits`, `_shell`, `_floor`, roof, sign and awning.
5. **Windows**: in each room on the front or back wall one per 5 m of its length, evenly, at least 1.6 m from an outer door and only where `_fits`. Front ones are real
   openings, the others painted shutters, as now.
6. **Stair** (`roof: "upper"`, two buildings today: `mk_boulevard` 24 x 22, `mk_dam` 8 x 12). Plan `spine` if the short side is 11.4 m or more, else `row`. Work
   out `_stair_place` first (with `halls` true only for `spine`, and `DOOR_W / 2 + 0.4` in place of `PASS`). Its span `keep` counts as an outer door for `_cuts`: no cross wall inside it. The back strip has
   one row of rooms. Put the flight's rectangle plus `STAIR_FOOT` and `STAIR_HEAD` in the room's list of taken rectangles before furnishing.

### 3.3 `kit/geom.py`

`Piece.rooms = []`: `(kind, x0, z0, x1, z1, purpose, plan, doors, things)`, the inside of the walls; `doors` as `furnish` takes them;
`things` as `furnish` returns them. The hallway is a room of kind `hall`. `Piece.place` turns all of them. `_join` in `kit/urban_prefabs.py` adds them.

### 3.4 `kit/urban_props_game.py`

Add the models of section 5 to a **separate** table `FURNITURE` with the same form as `MODELS` (`MODELS` makes each entry a placeable asset; furniture is
not one). `read` looks in both. `stamp(..., kind=None)`: when given, every part is written with that mesh kind.

### 3.5 `kit/build.py`

In `records()`: `if kind in ('inner', 'furnish'):` adds the `INNER` words. All furniture uses mesh kind **`'furnish'`**, level 1. Do not reuse `'inner'`: many tools
skip that kind or take it as the mark of an enterable building. `'furnish'` gives no turn points, so it adds none to the game's table.
`_counter` and `_shelves` draw as `'solid'`; give them a `kind` argument and pass `'furnish'`.

Then run `grep -n "'inner'\|'trim'" kit/*.py` and decide each place: pictures must draw `'furnish'`; `lamps.py` line 256 must not hang a lamp on it.

### 3.6 `kit/tiers.py` and `kit/urban_mockup.py`

Call `interiors.apply(layout)` as the last line of `tiers.apply`. Every tool that builds a layout already calls that, so all see the same rooms. Add `'purpose'` to the keys
`fit_hall` takes over from a plan in `urban_mockup.py` (the tuple with `'use', 'sign', ...`).

## 4. Purpose of a building

First that fits wins:

1. `options.purpose` in the layout. An author sets it for every named building.
2. The sign's first word:

| Sign | Purpose | Sign | Purpose |
|---|---|---|---|
| PANADERIA, FARMACIA, FERRETERIA, TIENDA, COLMADO, ABASTO, CARNICERIA, PESCADERIA, ZAPATERIA, PELUQUERIA, HELADERIA, DISCOS, RADIOS | `shop` | HOTEL | `hotel` |
| BAR, CANTINA | `bar` | TALLER | `workshop` |
| CAFE | `cafe` | BANCO | `bank` |
| PALACIO, MUNICIPIO | `municipal` | CINE | `cinema` |
| CERVEZA | `warehouse` | GASOLINA | `offices` |

3. `use`: `shop`, `cafe`, `offices` (a barracks', prison's or border post's `offices` is `hq`, or `guardhouse` under 90 m2).
4. The map's type, `cover_check.place_type(layout)[0]`, and the tier, `tiers.tier_of(layout)`. Pick from the list with `tiers._pick`, leaving out those whose
   `TOO_DEEP` is at or under the short side:

| Map type | Under 220 m2 | 220 m2 and more |
|---|---|---|
| town, market, church, anything not below | `house` x3, `shop` | `flats` x3, `rooming`, `shop`, `workshop`, `community`, `offices` |
| slum | `house` x4, `workshop` | `rooming` x3, `flats`, `workshop`, `community` |
| villas | `villa` | `villa` under 500 m2, else `flats` |
| hotels, coast | `house`, `cafe`, `shop` | `hotel` x2, `flats`, `bar` |
| government | `offices` | `offices` x3, `municipal`, `flats` |
| school, university | `offices` | `school` x3, `community`, `offices` |
| hospital | `clinic` | `clinic` x3, `offices` |
| barracks, border | `guardhouse` | `barracks` x3, `mess`, `hq`, `warehouse` |
| prison | `guardhouse` | `cells` x3, `mess`, `barracks` |
| industry, docks, rail, airfield, dam, bus_station, stadium | `offices`, `workshop` | `warehouse` x3, `workshop` x2, `factory`, `offices` |
| rural | `house` x3, `workshop` | `barracks`, `warehouse`, `workshop`, `community` |
| ruins | `house` | `flats`, `warehouse`, `community` |

If everything on the list is too deep, take the first of `shop`, `warehouse`, `community` that the map type names, else `warehouse`.

**A sign that is changed later.** `map_sign` (`kit/urban_textures_art.py`) may swap a sign already used in the map. It must take another of the same trade (same first word, or
another word of the same row above); if there is none, drop the sign. Otherwise a cafe ends up as a repair shop.

**Tier** changes things, not rooms:

| Tier | Change |
|---|---|
| affluent | white bed, red sofa, floor lamp, plant always; no barrel or crate outside `stock`, `parts`, `box_room` |
| ordinary | as the tables |
| poor | `wardrobe` and `dresser` become `goods` or a crate, half the beds a bedroll, no television |
| derelict | optional things left out; each needed one has 1 chance in 2 to be a crate, a pallet or a bedroll, but one true sign of the room stays |
| industrial | metal `cabinet` for `wardrobe` and `dresser`, olive bed |

## 5. Furniture

All from the player's own `Media.pack`, read at build time, as the other game props are. None of it, nor a picture of it, goes into the repository.

**Local axes**: back to the wall at -z, front +z. *Turn* is the yaw in degrees that brings the model into them (`geom.turn`: +90 takes +x to -z and +z to +x). Sizes are width x
height x depth in the model's own axes before turning, in metres. *Scale* as for `stamp`, before turning.

| Name | Level, record | Size x, y, z | Triangles | Turn | Scale |
|---|---|---|---|---|---|
| `bed_blue` | Santa_Mariya `EO1199BED02` | 1.25, 1.03, 2.92 | 256 | 180 | 0.76 all |
| `bed_white` | Artrigo `EO1360Object15` | 2.89, 1.02, 1.24 | 224 | 90 | 0.76 all |
| `bed_olive` | Artrigo `EO1415Object11` | 2.95, 1.04, 1.26 | 256 | -90 | 0.75 all |
| `bunk` | Fuel_Compound `EO661_SleepingPlace` | 2.25, 1.87, 1.07 | 204 | -90 | 1 |
| `bedroll` | Sagrada `EO996SleepingPlace03` | 2.25, 0.26, 1.07 | 70 | -90 | 1 |
| `nightstand` | Las_Vacasiones `EO559tumbochka1` | 0.54, 0.67, 0.61 | 76 | -90 | 1 |
| `wardrobe` | Kampesino `EO248shkaf1_01SHARED` | 1.29, 1.97, 0.57 | 727 | 0 | 1 |
| `dresser` | KaliKantinos `EO688shkaf3SHARED` | 1.59, 2.11, 0.41 | 1,232 | 0 | 1 |
| `sofa_green` | CiudadDeOro `EO704divan_06SHARED` | 1.96, 1.04, 1.15 | 557 | 0 | 1 |
| `sofa_red` | Base `EO704_divan1SHARED` | 2.24, 1.04, 1.13 | 447 | 0 | 0.87 in x |
| `armchair` | `game_chair`, already in the kit | 0.79, 1.11, 0.87 | 560 | 0 | 1 |
| `chair` | `game_stool`, already in the kit | 0.53, 1.12, 0.62 | 327 | 0 | 1 |
| `bench` | `game_bench`, already in the kit | 2.59, 1.31, 1.19 | 328 | look | to 2.05 x 0.95 x 0.60 |
| `desk` | Artrigo `EO238table06` | 1.61, 0.77, 0.82 | 108 | 180 | 1 |
| `table_small` | KaliKantinos `EO688table2SHARED` | 0.98, 0.78, 0.60 | 300 | 0 | 1 |
| `table` | SlaveCamp `EO637table04SHARED` | 1.37, 0.78, 0.82 | 352 | 0 | 1 |
| `table_long` | El_Vertigo `EO2833n_obj_table_001aSHARED` | 3.94, 0.96, 1.54 | 204 | 0 | 0.66, 0.82, 0.58 |
| `work_table` | `game_plank_table`, already in the kit | 1.56, 1.12, 1.05 | 198 | 0 | 1 |
| `stove` | CoCaplant `EO526plita_1` | 0.55, 0.80, 0.67 | 163 | -90 | 1 |
| `fridge` | Santa_Mariya `EO1199Box01` | 0.72, 1.38, 0.87 | 22 | -90 | 1 |
| `kitchen_sink` | Sagrada `EO548Object77` | 0.60, 0.25, 0.66 | 186 | -90 | 1, rim at 0.92 |
| `basin` | CiudadDeOro `EO704sinks_keram2` | 0.62, 0.30, 0.49 | 200 | 180 | 1, rim at 0.85 |
| `toilet` | Sagrada `EO996unitaz` | 0.52, 1.01, 0.98 | 159 | 0 | 1 |
| `bath` | Santa_Mariya `EO1061bath_1` (only the rim) | 1.91, 0.29, 0.96 | 130 | 0 | 1, rim at 0.55 on a plain white box |
| `locker` | Artrigo `EO1360locker01` | 0.30, 1.57, 0.59 | 13 | -90 | 1 |
| `cabinet` | Santa_Mariya `EO481Cylinder01` | 1.25, 1.90, 0.50 | 12 | 0 | 1 |
| `rack` | Santa_Mariya `EO1198Object07` | 0.80, 2.82, 4.31 | 148 | 90 | to 2.7 long, 1.95 high |
| `bar_back` | Artrigo `EO1415Box13` | 1.62, 2.53, 0.61 | 46 | 0 | 1 |
| `bottles` | Artrigo `EO1415Cylinder71` | 0.18, 0.51, 1.94 | 160 | 90 | 0.8 in z, on `bar_back`'s ledge |
| `gurney` | Santa_Mariya `EO1061katalka01` | 2.95, 0.96, 1.41 | 138 | 90 | 0.72 all |
| `surgery` | Sagrada `EO552hirurg01` (lamp and tray) | 3.0, 3.0, 1.26 | 298 | 0 | 0.73 all |
| `television` | CiudadDeOro `EO769televizorSHARED` | 0.79, 0.59, 0.56 | 84 | 0 | 1, on a nightstand |
| `blackboard` | Sagrada `EO548dosk` | 2.52, 1.51, 0.06 | 20 | look | foot at 0.9 m |
| `notice_board` | CiudadDeOro `EO769Plane02` | 2.11 x 1.61 flat | 2 | look | foot at 0.9 m |
| `plant_small` | Las_Vacasiones `EO1471Plane51` | 0.38, 0.64, 0.44 | 44 | 0 | 1 |
| `floor_lamp` | Artrigo `EO238Cylinder02` | 0.51, 1.51, 0.51 | 196 | 0 | 1 |
| `carpet_a`, `carpet_b` | Las_Vacasiones `EO1471carpet_1`, `EO1471carpet_2` | 2.76 x 5.51 flat | 2 | 0 | to the room |
| `papers` | Sagrada `EO548Plane03` | 0.42, 0.01, 0.54 | 14 | 0 | on desks |

"look": the turn was not measured; draw it once and set it. **Draw every one alone first** (step 2): a front turned to the wall is the likeliest fault in this table.

**Things** (table `F`): most are one model. The sets:

| Thing | Made of |
|---|---|
| `desk_set` | `desk` at the back, `chair` in front facing it, `papers` |
| `radio_desk` | `desk_set` and two small boxes as sets on the desk |
| `table_2` | `table_small`, a `chair` at each long side |
| `table_4` | `table`, two `chair`s at each long side |
| `long_table` | `table_long`, a `bench` at each long side |
| `pupil_desk` | `table_small`, one `chair` |
| `tv` | `nightstand` x 1.6 wide, `television` |
| `sink_unit` | `_counter` 1.9 x 0.62, 0.9 high, `kitchen_sink` in its top |
| `bar_shelf` | `bar_back`, `bottles` |
| `lockers_3` | three `locker`s side by side |
| `goods` | `_shelves` 2.4 x 0.45 |
| `goods_island` | two `_shelves` back to back, 1.2 high: one sees over them |
| `counter` | `_counter`, 1.1 high; a bank's or bar's may run 3 to 8 m |
| `crates`, `weapon_crate`, `barrel`, `pallet`, `car_parts` | `game_box` x2 and `game_crate_open`; `game_weapon_crate`; `game_barrel`; Santa_Mariya `EO486Box06` (200) with two `game_box`; a tyre stack and `game_ammo_box` |
| `phone` | leave out in the first version |

- **One solid for each thing**, its whole rectangle, its height from `F`. A chair seat of its own is a step for the game's short-move test. `bedroll`, `carpet`, boards
  on walls: no solid.
- **Carpets** lie 0.01 m over the floor, are part of the building (level 1), and never cross another flat face. A loose rug keeps the roof on (5.1).
- `blackboard`, `notice_board` hang 0.03 m off a wall with no door or window behind them.
- **Cover.** `F` says `low` (crouch), `full` (stand) or none, and whether it stops a bullet: thin wood does not. Counters, metal cabinets, stacked
  crates, drums and fridges do. Whether an `INNER` mesh stops bullets in the built level is **not proven**: step 6.

## 6. How a room is furnished

`furnish(rng, kind, box, doors, windows, cap)`, section 11. In this order:

1. Keep clear: 1.1 m before each inner doorway, 1.5 m before an outer door (its leaf is 1.4 m), 0.9 m before a window.
   A man must be able to stand at each window: that is where he shoots from.
2. The needed things of `K[kind]` (fewest 1 or more), then the others while the triangle allowance lasts.
3. `wall`: back flat to a wall. `corner`. `free`: 0.9 m clear all round. `rows`: an even grid, all facing one way.
4. Between two things: either touching (6 cm or less) or 0.9 m and more. Nothing between: that is a slot nobody fits through, and the walking grid leaves dead pockets there.
5. After each thing, `reach`: from the first doorway one can still get to every other doorway, every window and nine tenths of the free floor.
6. A needed thing that finds no place: try the next of 6 seeds for this room, then give the room another kind from the purpose's list, smallest first. In the trial 1.8% of rooms
   lacked one at the first try. Classrooms were the worst: give up a pupil's desk, not the teacher's.
7. A room with no doorway (2 of 10,457 in the trial): merge it into the room beside it.
8. A room of 20 m2 or more with no cover: add `crates`, `cabinet` or `counter`, whichever `K[kind]` has, else a `bench`. In the trial 13% needed this.

Small buildings cannot hold every room. `must` is in order of need: what comes last is left out (a 9 x 7 m house has no bath). That is right, not a fault.

**The walking grid** has a point every 1 m. A 0.9 m gap has no certain row of points in it; a 1.6 m one has. So `reach` is only the first test, the true grid is the second
(section 7, R6). If R6 finds pockets in many rooms, raise `GAP` and `BODY` in steps of 0.1 and say so in the report.

**Budget** (furniture only)

| | Limit | Trial |
|---|---|---|
| room | `cap` = 150 + 6 per m2, at most 3,000; needed things always stand | |
| building | 12,000 under 1,000 m2, 25,000 above | middle 4,085, nine tenths under 9,700, worst 43,376 (2,332 m2): over |
| map | 250,000 | 11.6 per m2; the most is `mk_ministry` 283,000: over |
| textures | 12 per building | not measured |

Over the limit: first leave out optional `dresser`, `wardrobe`, `armchair`, then turn `table_4` into `table_2`, then share desks. The game's own levels have 450,000 to 1,240,000
triangles and 900 to 3,500 objects. Every texture in a building makes at least one object, one more for each 24 m square. Objects are the likelier limit: compare `python kit/weigh.py <layout>` before and after.

## 7. The check to write: `kit/interior_check.py`

`python kit/interior_check.py <layout> [<layout> ...] [--list] [--test]`. Builds the pieces in memory with `wire_check.as_built` and `_piece` (as `upper_check.py` does), reads `Piece.rooms`.
One line a fault: rule, building's place, room, numbers. Ends `N map(s) fail`, exit code 1 when N is not 0. `--list` prints every building: purpose, plan, rooms with sizes.

| Rule | Fails when |
|---|---|
| R1 purpose | a building or room has no kind, the kind is not in `ROOMS`, or the walls enclose more than 3 m2 that is in no room |
| R2 furniture | a room lacks a needed thing of `K[kind]` (derelict: has none of them), or a front room's kind does not suit the sign |
| R3 hallway | a `hall` is under **4.1 m** clear at any place between its walls, or under 2.0 m clear between its furniture; or a building has a passage (longer than 3 times its width, doors on its long sides) that is not a `hall` |
| R4 same rooms | more than half of a building's rooms have a twin (both sides within 6%). `guest_room`, `one_room`, `cell`, `classroom`, `ward`, `office` do not count. Only buildings with 4 rooms or more. Or largest room under 1.6 times the smallest |
| R5 same neighbours | two halls within 60 m have the same purpose, plan and sizes (within 10%) and their inner walls lie within 0.5 m of each other, mirrored or not |
| R6 doors | a solid in the keep-clear box of a door or window; or, on the true grid (`walk.World`), a doorway cannot be reached from the outer door, or a room has under 80% of its free points reached |
| R7 `clear` | furniture within 1.0 m, or a wall within 0.6 m, of a named place, entry or patrol point |
| R8 budget | section 6 |
| R9 cover | a room of 20 m2 or more with no thing marked `low` or `full` |

`--test` builds made-up halls, each with one fault, and must find just that: a room without kind, a bedroom without bed, a 2.2 m hallway, four equal offices beside four equal shops, two
equal houses side by side, a crate before a door, a shelf on a named place, a 60,000-triangle hall. And one sound building that must pass.

## 8. What must not change

- `use` of any layout item; the number and place of **outer** doors; signs; roofs; footprints. So shops, population, lamps and door numbers stay.
- Named places inside halls (3.1, `clear`). Buildings of your own campaign with their own functions are not `fit_hall` and stay as they are.
- `blank_*` layouts are test maps: build them too, they show faults early.
- Walls, windows and floors of 5.1. Inner walls: 0.2 m, 3.0 m high, level 1, kind `solid`. Every inner wall corner costs turn points: compare A6's count before and after.

Saved games: a changed level has new walking points. Whether a save made inside a changed map still loads well was not looked into. Say so to whoever installs it.

## 9. Order of work

Each step ends with its test. Do not go on while one fails.

1. `git status`: other people have open changes in these files. Do not undo any. Save `weigh.py` and A6 output of the trial map (`mk_downtown`).
2. `FURNITURE` and `stamp(kind=)`. Give `urban_preview_props.py` two switches it lacks: `--options '<json>'` (passed to the asset) and `--no-roof` (leave out
   level 2 and up). Let it draw `FURNITURE` names as well. Draw each model alone, back to a wall, beside a man (`urban_preview_props.py`; pictures outside the repository). Correct *Turn*.
3. `kit/interiors.py` with `plan`, `doorways`, `furnish`; `Piece.rooms`; `fit_hall`. Test: all 1,283 option sets build without an error, and `python kit/urban_check.py fit_hall`.
4. `interior_check.py --test`, then on all `mk_*` layouts. Mend until `0 map(s) fail`.
5. `apply`, `tiers`, `urban_mockup`, `build.py`. On the trial map: A1 to A8a of MAP-BUILD-INSTRUCTIONS section 7, `roof_check.py`, `upper_check.py` (also on `mk_boulevard` and `mk_dam`).
6. Pictures with the roof off: one building of each purpose from above, three at eye level. In the built physics file, confirm that furniture is there and that a line through a `counter` is stopped.
7. Stop. Whoever owns the game folder installs the **one** trial map and looks: does furniture vanish from outside and show inside, does the roof lift, can men walk, does cover work, is it still fast?
8. Only after that, the other maps.

## 10. Reference code: plans

`w >= d`; front is +z. `doors` is what `_plan_doors` returns. `plan` returns (badness, plan name, rooms, hallway or None). Over 4 is a poor fit: 24 of 1,283 in the trial, mostly very long office
blocks. Try 24 more with another seed, keep the best.

```python
"""Floor plans of an enterable building, lying down (w >= d).  Plain rectangles: no drawing here."""
import math, random, itertools
THICK, WALL = 0.2, 0.2           # outer and inner walls
HALL = 2.2                       # half the hallway, middle of wall to middle of wall: 4.2 m clear
DOOR, WIDE = 1.2, 2.6            # a room's doorway; the opening between a hall and a public room
LEAST = 2.6                      # narrowest lot, middle of wall to middle of wall
CLEAR = 1.1                      # a cross wall stays this far from the middle of an outer door

# kind: (area from, to, least side, one of many alike allowed)
ROOMS = dict(
 living=(14,48,3.4), kitchen=(8,26,2.4), bedroom=(9,30,2.6), bath=(4,14,1.6), wc=(3,14,1.4), dining=(14,60,3.4), study=(9,26,2.6),
 one_room=(14,40,3.2), lobby=(12,60,3.0), washroom=(8,45,2.4), box_room=(4,22,1.6), workroom=(10,50,2.6),
 sales=(18,260,3.6), stock=(8,80,2.4), office=(9,34,2.6), barroom=(28,260,4.5), dining_hall=(30,260,4.5), card_room=(12,40,3.2),
 reception=(16,110,3.6), guest_room=(11,34,2.6), laundry=(8,45,2.4), work_bay=(40,400,5.5), parts=(8,60,2.4), locker_room=(8,45,2.4),
 store_hall=(60,900,6.0), machine_hall=(60,900,6.0), canteen=(24,200,4.0), office_open=(28,240,4.5), meeting=(16,80,3.4), archive=(8,70,2.4),
 counter_hall=(30,260,4.5), vault=(6,22,2.2), guard_room=(8,36,2.6), waiting=(16,160,3.6), ward=(28,200,4.5), exam=(9,32,2.6),
 surgery=(16,48,3.6), dispensary=(8,36,2.4), classroom=(28,120,4.5), library=(20,160,3.6), dormitory=(28,220,4.0), arms_store=(8,60,2.4),
 briefing=(18,110,3.6), radio_room=(8,28,2.4), cell=(6,22,2.2), auditorium=(90,900,8.0), projection=(6,30,2.2), meeting_hall=(50,500,6.0))
GREAT = {k for k, v in ROOMS.items() if v[1] >= 160}
# purpose: front door opens on, must have, may repeat, mean area wanted, plans in order of liking
P = lambda entry, must, fill, mean, plans: dict(entry=entry, must=must.split(), fill=fill.split(), mean=mean, plans=plans.split())
PURPOSES = dict(
 house=P('living','kitchen bedroom bath','bedroom dining workroom box_room',18,'front spine'),
 flats=P('lobby','living kitchen bedroom bath','bedroom living kitchen bedroom bath box_room one_room',20,'spine front'),
 rooming=P('lobby','one_room one_room washroom','one_room one_room one_room box_room',20,'spine front'),
 villa=P('living','dining kitchen bath study bedroom','bedroom bath living study workroom',26,'spine front'),
 shop=P('sales','stock office wc','stock living kitchen bedroom workroom',24,'front open spine'),
 bar=P('barroom','kitchen stock wc','card_room office bedroom stock',26,'front open spine'),
 cafe=P('dining_hall','kitchen wc stock','dining_hall office bedroom',26,'front open spine'),
 hotel=P('reception','guest_room kitchen guest_room dining_hall laundry','guest_room guest_room guest_room bath box_room',22,'spine front'),
 workshop=P('work_bay','parts office wc','stock locker_room work_bay workroom',30,'open front'),
 warehouse=P('store_hall','office locker_room','stock store_hall wc',40,'open front'),
 factory=P('machine_hall','parts locker_room office','stock canteen wc workroom machine_hall',40,'open front spine'),
 offices=P('reception','office office_open archive wc','office meeting office office_open stock',24,'spine front'),
 municipal=P('counter_hall','office archive meeting wc','office office waiting office_open archive',30,'spine front'),
 bank=P('counter_hall','vault office guard_room','office archive meeting wc',26,'front spine'),
 clinic=P('waiting','exam ward dispensary wc','ward exam surgery office laundry',26,'spine front'),
 school=P('lobby','classroom classroom office wc','classroom library stock classroom',45,'spine front'),
 barracks=P('guard_room','dormitory washroom locker_room','dormitory office stock arms_store canteen',45,'spine front open'),
 hq=P('reception','briefing radio_room office wc','office archive office_open bedroom meeting',26,'spine front'),
 mess=P('canteen','kitchen stock','canteen washroom stock',40,'front open'),
 guardhouse=P('guard_room','cell wc','dormitory office cell',20,'front open spine'),
 cells=P('guard_room','cell cell cell washroom','cell cell cell office stock',16,'spine front'),
 cinema=P('lobby','auditorium projection wc','office stock',40,'front'),
 community=P('meeting_hall','kitchen stock wc','office classroom',40,'front open spine'),
)

# the shortest side from which a purpose is too small-roomed for the building: give it another
TOO_DEEP = dict(house=16, flats=26, rooming=24, hotel=30, guardhouse=14, cells=30)

class Room:
    def __init__(s, x0, z0, x1, z1, strip, row=0): s.x0,s.z0,s.x1,s.z1,s.strip,s.row=x0,z0,x1,z1,strip,row; s.kind=None; s.doors=[]; s.parent=None; s.outer=[]
    w=property(lambda s:s.x1-s.x0-WALL); d=property(lambda s:s.z1-s.z0-WALL); area=property(lambda s:s.w*s.d)

def _cuts(rng, a, b, n, avoid):
    """n unequal lots from a to b; no boundary within CLEAR of an outer door."""
    n = max(1, min(n, int((b - a) / 3.9)))             # so that the lots can differ
    while n > 1:
        for tries in range(12):
            g = min(1.45, 3.0 ** (1 / (n - 1)))
            ws = [g ** k * rng.uniform(.95, 1.05) for k in range(n)]; rng.shuffle(ws)
            spare, t = (b - a) - n * LEAST, sum(ws)          # every lot has the least width; the rest is shared unequally
            at = [a]
            for v in ws: at.append(at[-1] + LEAST + v / t * spare)
            at[-1] = b
            for i in range(1, n):
                for c in avoid:
                    if abs(at[i] - c) < CLEAR: at[i] = c + (CLEAR if at[i] >= c else -CLEAR)
            if all(y - x >= LEAST - .3 for x, y in zip(at, at[1:])): return at
        n -= 1
    return [a, b]

def _plan(rng, name, w, d, doors, prog):
    X0,X1,Z0,Z1 = -w/2+THICK/2, w/2-THICK/2, -d/2+THICK/2, d/2-THICK/2      # walls' middles
    rooms, hall = [], None
    front=[c for s,c in doors if s=='front']; back=[c for s,c in doors if s=='back']; ends=[c for s,c in doors if s in('left','right')]
    mean=prog['mean']; g=prog['entry'] in GREAT
    def strip(tag, z0, z1, avoid, n=None, rows=None):
        depth=z1-z0
        rows = rows or (2 if 7.4<=depth<=12.5 and mean<32 else 1)
        n = n or max(1, min(int((X1-X0)/LEAST), round((X1-X0)*depth/rows/(mean*(1.5 if rows==1 and depth>7.4 else 1)))))
        if depth>12.5: n=max(1,round((X1-X0)/max(14,depth)))          # very deep: a few great rooms
        at=_cuts(rng,X0,X1,n,avoid)
        for a,b in zip(at,at[1:]):
            cols=rows
            if rows==2 and rng.random()<.22 and b-a>4: cols=1            # one deep room among the pairs
            if cols==2:
                m=rng.uniform(.42,.58); zi=z0+depth*m
                inner,outer=((z0,zi),(zi,z1)) if tag=='front' else ((zi,z1),(z0,zi))
                p=Room(a,inner[0],b,inner[1],tag,0); q=Room(a,outer[0],b,outer[1],tag,1); q.parent=p; rooms.extend([p,q])
            else: rooms.append(Room(a,z0,b,z1,tag,0))
    if name=='row':
        n=max(1,min(int((X1-X0)/3.2),round((X1-X0)*(Z1-Z0)/max(mean,20))))
        at=_cuts(rng,X0,X1,n,front+back)
        rooms=[Room(a,Z0,b,Z1,'row') for a,b in zip(at,at[1:])]
    elif name=='spine':
        hz=0.0 if d<=26 else Z0+rng.uniform(8.5,11)+HALL                   # very deep: the hallway moves back, great rooms in front
        hall=(X0,hz-HALL,X1,hz+HALL); strip('front',hz+HALL,Z1,front+(ends and [])); strip('back',Z0,hz-HALL,back)
    elif name=='front':
        back_deep=max(3.2,min(.42*(Z1-Z0),rng.uniform(3.4,6.5))); split=Z0+back_deep
        if ends and abs(split)<1.3: split=-1.3 if Z1-Z0<14 else (-1.3 if split<0 else 1.3)
        L=X1-X0; side=rng.choice((-1,1)); big=rng.uniform(.58,.78)
        if L*(1-big)<LEAST+.4 or L<9: rooms.append(Room(X0,split,X1,Z1,'front'))
        else:
            v=X0+L*big if side<0 else X1-L*big
            for c in front:
                if abs(v-c)<CLEAR: v=c+(CLEAR if v>=c else -CLEAR)
            rooms.append(Room(X0,split,v,Z1,'front')); rooms.append(Room(v,split,X1,Z1,'front'))
        strip('back',Z0,split,back,rows=1)
    elif name=='open':
        L=X1-X0; deep=max(3.4,min(.3*L,rng.uniform(3.6,6.5))); side=rng.choice((-1,1)); v=X0+deep if side<0 else X1-deep
        for _ in range(2):
            for c in front+back:
                if abs(v-c)<CLEAR: v=c+(CLEAR if v>=c else -CLEAR)
        big=Room(v,Z0,X1,Z1,'row') if side<0 else Room(X0,Z0,v,Z1,'row'); rooms.append(big)
        n=max(1,min(int((Z1-Z0)/LEAST),round(deep*(Z1-Z0)/22)))
        at=_cuts(rng,Z0,Z1,n,ends)
        for a,b in zip(at,at[1:]): rooms.append(Room(*( (X0,a,v,b) if side<0 else (v,a,X1,b)),'side'))
    for r in rooms:
        for s,c in doors:
            if s in('front','back') and r.x0<c<r.x1 and (r.z1==Z1 if s=='front' else r.z0==Z0): r.outer.append((s,c))
            if s in('left','right') and r.z0<c<r.z1 and (r.x0==X0 if s=='left' else r.x1==X1): r.outer.append((s,c))
    return rooms, hall

def misfit(kind, r):
    a0,a1,side=ROOMS[kind]; v=0.0
    if r.area<a0: v+=3*math.log(a0/r.area)
    if r.area>a1: v+=2*math.log(r.area/a1)
    if min(r.w,r.d)<side-.05: v+=3
    return v
STORES={'stock','box_room','archive'}
DEAD_END={'bath','wc','cell','vault','bedroom','guest_room','projection','arms_store'}
PUBLIC={'living','lobby','sales','barroom','dining_hall','reception','work_bay','store_hall','machine_hall','canteen','counter_hall','waiting','guard_room','meeting_hall','office_open','dining','classroom','dormitory','ward'}
SERVICE={'kitchen','stock','laundry','workroom','parts','washroom','locker_room','office','library','box_room','one_room'}
def _passed(r, rooms):
    """Is this room walked through to reach another?"""
    return any(q.parent is r for q in rooms) or (r.strip=='row' and len(rooms)>2 and not any(q.strip=='side' for q in rooms) and r is not rooms[0] and r is not rooms[-1])
def _name(rng, rooms, prog):
    todo=list(rooms); bad=0.0
    def give(r,k):
        nonlocal bad
        r.kind=k; bad+=misfit(k,r); todo.remove(r)
    doors=[r for r in todo if any(s=='front' for s,_ in r.outer)] or [r for r in todo if r.outer] or todo
    give(min(doors,key=lambda r:misfit(prog['entry'],r)-.002*r.area),prog['entry'])
    for k in prog['must']:
        if not todo: bad+=1.0; continue
        def cost(r): return misfit(k,r)+(2.5 if r.outer and k not in PUBLIC|SERVICE else 0)+(4 if k in DEAD_END and _passed(r,rooms) else 0)+(1.2 if r.row==0 and r.parent is None and k=='bath' and any(q.parent is r for q in rooms) else 0)+.15*rng.random()
        give(min(todo,key=cost),k)
    used={}
    for r in rooms: used[r.kind]=used.get(r.kind,0)+1
    while todo:
        r=max(todo,key=lambda r:r.area)
        def cost(k): return misfit(k,r)+(2.5 if r.outer and k not in PUBLIC|SERVICE else 0)+(.9 if k in STORES else .35)*used.get(k,0)+(4 if k in DEAD_END and _passed(r,rooms) else 0)+.3*rng.random()
        k=min(list(dict.fromkeys([prog['entry']]*(prog['entry'] in GREAT)+prog['fill']+prog['must']+['stock','box_room'])),key=cost); used[k]=used.get(k,0)+1; give(r,k)
    return bad

def same(rooms):
    """Share of rooms that have a twin (both sides within 6 %)."""
    t=lambda a,b: abs(a.w-b.w)<.06*max(a.w,b.w) and abs(a.d-b.d)<.06*max(a.d,b.d)
    return sum(any(t(a,b) for b in rooms if b is not a) for a in rooms)/len(rooms)

def plan(seed,w,d,doors,purpose,stair=None):
    rng=random.Random(seed); prog=PURPOSES[purpose]
    if d<8.8: names=['row']
    else:
        names=[n for n in prog['plans'] if not(n=='spine' and d<11.4) and not(n=='open' and w<11)
               and not(n=='front' and d>14 and prog['entry'] not in GREAT and purpose!='cinema')
               and not(n=='front' and purpose in('hotel','flats','rooming') and d>=11.4)] or ['front']
    best=None
    for t in range(24):
        n=names[0] if rng.random()<.6 else rng.choice(names)
        rooms,hall=_plan(rng,n,w,d,doors,prog); bad=_name(rng,rooms,prog)
        bad+=2*max(0,same(rooms)-.25)+sum(.8*max(0,max(r.w,r.d)/min(r.w,r.d)-2.6) for r in rooms)
        if best is None or bad<best[0]: best=(bad,n,rooms,hall)
    return best


def _spot(rng, a, b, avoid=()):
    """Middle of a doorway on a wall from a to b, rather off the middle, away from the places in `avoid`."""
    lo, hi = a + 1.0, b - 1.0
    if hi <= lo: return (a + b) / 2
    c = [lo + (hi - lo) * t for t in (.1, .25, .4, .6, .75, .9)]; rng.shuffle(c)
    return max(c, key=lambda v: min([abs(v - u) for u in avoid] + [1.6]))

def doorways(rng, name, rooms, hall):
    """[(axis, at, middle, width, room, room or None for the hall)]; axis 0: the wall runs along x."""
    out = []
    def put(axis, at, a, b, r, q, avoid=(), wide=False):
        if b - a < 1.6: return False
        width = min(WIDE, b - a - .6) if wide else DOOR
        c = (max(a + width/2 + .3, min(b - width/2 - .3, _spot(rng, a, b, avoid))))
        out.append((axis, at, c, width, r, q)); r.doors.append((axis, at, c, width))
        if q: q.doors.append((axis, at, c, width))
        return True
    for r in rooms:
        if r.parent is not None:
            at = r.z0 if r.strip == 'front' else r.z1
            put(0, at, r.x0, r.x1, r, r.parent, [c for s, c in r.outer])
        elif name == 'spine':
            at = hall[3] if r.strip == 'front' else hall[1]
            outer = [c for s, c in r.outer if s in ('front', 'back')]
            if outer: put(0, at, max(r.x0, outer[0] - 1.8), min(r.x1, outer[0] + 1.8), r, None, (), True)
            else: put(0, at, r.x0, r.x1, r, None, [o[2] for o in out if o[0] == 0 and o[5] is None])
        elif name == 'front' and r.strip == 'back':
            q = max((q for q in rooms if q.strip == 'front'), key=lambda q: min(q.x1, r.x1) - max(q.x0, r.x0))
            put(0, r.z1, max(q.x0, r.x0), min(q.x1, r.x1), r, q, [c for s, c in r.outer])
        elif r.strip == 'side':
            q = rooms[0]; put(2, r.x1 if r.x1 == q.x0 else r.x0, r.z0, r.z1, r, q, ())
    if name in ('row', 'front'):
        line = sorted((r for r in rooms if r.strip == ('row' if name == 'row' else 'front')), key=lambda r: r.x0)
        for r, q in zip(line, line[1:]): put(2, r.x1, r.z0, r.z1, r, q, (), r.kind == q.kind)
    for r in rooms:                                     # a big room has a second way out
        if r.area >= 40 and len(r.doors) + len(r.outer) < 2:
            near = [q for q in rooms if q is not r and q.kind not in DEAD_END and (q.x1 == r.x0 or q.x0 == r.x1) and min(q.z1, r.z1) - max(q.z0, r.z0) > 1.8]
            if near:
                q = max(near, key=lambda q: q.area); put(2, r.x0 if q.x1 == r.x0 else r.x1, max(q.z0, r.z0), min(q.z1, r.z1), r, q, ())
    return out
```

## 11. Reference code: furniture

In `F` the fields are: width along the wall, depth, height, triangles, cover, stops a bullet (1) or not (0). In `K`: thing, square metres for each, fewest, most, where.
`windows` are `(x, z, nx, nz, width)`. Not yet in this code: `clear` points, the taken stair rectangle, the building and map limits, rules 6 to 8 of section 6.

```python
"""What stands in each kind of room and where.  Local: back of a thing at -z, front +z."""
import math, random
# name: (width along the wall, depth, height, triangles, 'low' | 'full' | None, stops bullets)
F = dict(
 bed=(.95,2.22,.78,256,None,0), bunk=(1.07,2.25,1.87,204,'low',0), bedroll=(1.07,2.25,.26,70,None,0), bedside=(.61,.54,.67,76,None,0),
 wardrobe=(1.29,.60,1.97,727,'low',0), dresser=(1.59,.43,2.11,1232,'full',0), sofa=(1.96,1.15,1.04,557,'low',0), armchair=(.79,.87,1.11,560,'low',0),
 desk=(1.61,.82,.77,108,None,0), desk_set=(1.61,1.45,.77,435,None,0), table_2=(.98,1.75,.78,954,None,0), table_4=(1.37,2.0,.78,1660,None,0), long_table=(2.6,2.3,.96,860,'low',0),
 bench=(2.05,.60,.95,328,'low',0), bench_row=(2.05,.60,.95,328,'low',0), stove=(.67,.55,.80,163,None,1), fridge=(.87,.72,1.38,22,'low',1), sink_unit=(1.9,.62,.92,200,'low',1), basin=(.62,.49,.85,200,None,0),
 toilet=(.52,.98,1.01,159,None,1), bath=(1.91,.96,.55,140,None,1), locker=(.59,.30,1.57,13,'low',1), lockers_3=(1.77,.30,1.57,39,'low',1), cabinet=(1.25,.50,1.90,12,'low',1),
 rack=(2.7,.80,1.95,148,'low',0), bar_shelf=(1.62,.61,2.53,210,'full',0), counter=(3.2,.62,1.10,14,'low',1), goods=(2.4,.45,2.0,14,'low',0), goods_island=(2.4,.90,1.20,28,'low',0),
 workbench=(1.56,1.05,1.12,198,'low',0), crates=(1.3,1.1,1.0,300,'low',1), weapon_crate=(1.99,1.02,.98,170,'low',1), barrel=(.72,.72,1.0,200,'low',1), pallet=(1.3,1.2,1.25,430,'low',1),
 tv=(1.0,.62,1.26,160,None,0), blackboard=(2.52,.06,1.6,20,None,0), map_board=(2.1,.05,1.6,2,None,0), gurney=(1.0,2.12,.70,138,None,0), surgery_set=(2.2,2.2,2.2,298,'low',0), plant=(.5,.5,.64,44,None,0),
 phone=(1.0,1.0,2.8,138,'full',1), pupil_desk=(.98,1.15,.78,627,None,0), generator=(.71,.41,.49,0,None,1), stall_wall=(.1,1.5,2.0,10,None,0), extinguisher=(.27,.27,.7,196,None,0), radio_desk=(1.61,1.45,1.1,520,None,0), vault_boxes=(1.25,.5,1.9,12,'low',1), car_parts=(1.2,.8,.9,250,'low',1))
# kind: [(thing, square metres to each, fewest, most, where)], the needed ones first (fewest >= 1)
K = dict(
 living=[('sofa',40,1,1,'wall'),('tv',60,1,1,'wall'),('table_2',16,0,1,'free'),('dresser',60,0,1,'wall'),('plant',20,0,2,'corner')],
 kitchen=[('stove',60,1,1,'wall'),('sink_unit',60,1,1,'wall'),('fridge',60,1,1,'wall'),('table_2',14,0,1,'free'),('goods',14,0,1,'wall')],
 bedroom=[('bed',13,1,2,'wall'),('wardrobe',60,1,1,'wall'),('bedside',14,0,2,'wall'),('desk',20,0,1,'wall')],
 bath=[('toilet',60,1,1,'wall'),('basin',60,1,1,'wall'),('bath',60,0,1,'wall'),('cabinet',20,0,1,'wall')], wc=[('toilet',6,1,3,'wall'),('basin',8,1,2,'wall'),('cabinet',20,0,1,'wall')],
 dining=[('table_4',22,1,3,'free'),('dresser',60,0,1,'wall'),('plant',20,0,2,'corner')], study=[('desk_set',60,1,1,'wall'),('dresser',18,1,2,'wall'),('armchair',60,0,1,'corner')],
 one_room=[('bed',20,1,2,'wall'),('stove',60,1,1,'wall'),('table_2',60,0,1,'free'),('wardrobe',60,0,1,'wall'),('basin',60,0,1,'wall')],
 lobby=[('bench',16,1,4,'wall'),('plant',14,1,4,'corner'),('cabinet',60,1,1,'wall'),('phone',60,0,1,'corner'),('counter',60,0,1,'free')],
 washroom=[('basin',5,2,6,'wall'),('toilet',9,1,5,'wall'),('bath',14,0,3,'wall'),('lockers_3',20,0,2,'wall')], box_room=[('crates',7,1,3,'wall'),('goods',10,0,2,'wall')],
 workroom=[('workbench',14,1,4,'wall'),('goods',20,1,2,'wall'),('crates',20,0,2,'wall'),('bench',60,0,1,'wall')],
 sales=[('counter',110,1,2,'free'),('goods',13,2,12,'wall'),('goods_island',26,0,8,'rows'),('crates',40,0,4,'wall'),('fridge',80,0,2,'wall')],
 stock=[('goods',9,1,6,'wall'),('crates',11,1,6,'wall'),('pallet',25,0,3,'free'),('barrel',20,0,3,'corner')],
 office=[('desk_set',16,1,2,'free'),('cabinet',14,1,3,'wall'),('plant',30,0,1,'corner'),('dresser',60,0,1,'wall')],
 barroom=[('counter',90,1,2,'free'),('bar_shelf',45,1,4,'wall'),('table_2',16,2,8,'free'),('bench',40,0,3,'wall'),('plant',50,0,3,'corner')],
 dining_hall=[('table_2',15,2,8,'free'),('counter',90,1,2,'wall'),('bar_shelf',90,1,2,'wall'),('plant',40,0,4,'corner'),('bench',50,0,3,'wall')],
 card_room=[('table_4',24,1,1,'free'),('sofa',30,1,1,'wall'),('bar_shelf',60,1,1,'wall')], reception=[('counter',90,1,2,'free'),('sofa',45,1,2,'wall'),('plant',25,1,4,'corner'),('bench',40,0,2,'wall'),('cabinet',50,0,2,'wall'),('phone',90,0,1,'corner')],
 guest_room=[('bed',15,1,2,'wall'),('wardrobe',60,1,1,'wall'),('bedside',60,0,1,'wall'),('basin',60,0,1,'wall'),('armchair',24,0,1,'corner')], laundry=[('bath',12,1,3,'wall'),('sink_unit',60,1,1,'wall'),('goods',15,0,2,'wall'),('workbench',20,0,1,'free')],
 work_bay=[('workbench',50,1,5,'wall'),('goods',50,1,4,'wall'),('car_parts',45,1,5,'wall'),('barrel',45,1,5,'corner'),('pallet',60,0,4,'free'),('crates',60,1,4,'wall')],
 parts=[('goods',8,1,6,'wall'),('crates',16,0,3,'wall'),('car_parts',20,0,2,'wall')], locker_room=[('lockers_3',7,1,6,'wall'),('bench',14,0,3,'free')],
 store_hall=[('goods_island',45,2,14,'rows'),('pallet',45,2,14,'rows'),('crates',40,2,8,'wall'),('weapon_crate',150,0,3,'wall'),('barrel',90,0,5,'corner')],
 machine_hall=[('workbench',40,2,14,'rows'),('pallet',80,1,8,'rows'),('goods',60,1,6,'wall'),('crates',70,1,5,'wall'),('barrel',90,0,5,'corner')],
 canteen=[('long_table',18,1,8,'rows'),('counter',100,1,2,'wall'),('fridge',100,0,1,'wall')], office_open=[('desk_set',13,1,12,'rows'),('cabinet',20,1,8,'wall'),('plant',50,0,3,'corner'),('bench',60,0,2,'wall')],
 meeting=[('table_4',24,1,4,'free'),('map_board',60,1,1,'wall'),('cabinet',40,0,2,'wall'),('plant',30,0,2,'corner')], archive=[('goods',7,1,8,'wall'),('cabinet',8,1,6,'wall'),('desk_set',40,0,1,'free')],
 counter_hall=[('counter',45,1,4,'free'),('bench',35,1,4,'wall'),('plant',40,1,4,'corner'),('desk_set',60,1,4,'free'),('cabinet',50,1,4,'wall')], vault=[('vault_boxes',5,2,4,'wall'),('desk',60,0,1,'wall')],
 guard_room=[('desk_set',60,1,1,'free'),('lockers_3',16,1,2,'wall'),('bench',18,1,2,'wall'),('bunk',30,0,1,'wall')], waiting=[('bench',13,2,8,'rows'),('counter',100,1,1,'wall'),('plant',40,1,3,'corner')],
 ward=[('bed',13,2,12,'wall'),('bedside',26,1,6,'wall'),('basin',80,1,2,'wall'),('cabinet',50,1,3,'wall'),('gurney',90,0,1,'free')], exam=[('gurney',60,1,1,'wall'),('desk_set',60,1,1,'wall'),('cabinet',20,1,2,'wall'),('basin',60,0,1,'wall')],
 surgery=[('surgery_set',60,1,1,'free'),('cabinet',20,1,2,'wall'),('basin',30,1,2,'wall')], dispensary=[('goods',9,2,4,'wall'),('counter',60,1,1,'free'),('fridge',60,0,1,'wall')],
 classroom=[('blackboard',200,1,1,'wall'),('pupil_desk',7,4,12,'rows'),('desk_set',200,1,1,'wall'),('goods',60,0,1,'wall')], library=[('goods',9,2,10,'wall'),('goods_island',30,0,4,'rows'),('long_table',50,1,2,'free')],
 dormitory=[('bunk',9,3,14,'wall'),('lockers_3',20,1,6,'wall'),('long_table',80,0,1,'free')], arms_store=[('weapon_crate',12,1,4,'wall'),('cabinet',8,1,4,'wall'),('goods',20,0,2,'wall')],
 briefing=[('map_board',60,1,1,'wall'),('bench_row',14,1,5,'rows'),('desk',60,1,1,'free')], radio_room=[('radio_desk',60,1,1,'wall'),('cabinet',14,1,2,'wall'),('bunk',24,0,1,'wall')],
 cell=[('bunk',60,1,1,'wall'),('toilet',60,1,1,'wall')], auditorium=[('bench_row',11,8,40,'rows')], projection=[('desk',60,1,1,'wall'),('cabinet',60,1,1,'wall')],
 meeting_hall=[('bench_row',20,4,20,'rows'),('desk',200,1,1,'free'),('cabinet',90,1,2,'wall'),('plant',90,0,4,'corner')],
 hall=[('bench',45,1,5,'wall'),('plant',50,0,4,'wall'),('cabinet',70,0,3,'wall')])
TOUCH, GAP, AISLE, BODY = .06, .90, 1.3, .35

def furnish(rng, kind, box, doors, windows, cap=2200):
    """box (x0,z0,x1,z1) inside the walls; doors [(x, z, nx, nz, width, leaf)] with n pointing into the room; windows [(x, z, nx, nz, width)].
    Returns ([(thing, cx, cz, yaw in quarter turns, rect)], [needed things that found no place], triangles)."""
    x0,z0,x1,z1=box; keep=[]
    for x,z,nx,nz,wide,leaf in doors:
        h,t=wide/2+.15,(1.5 if leaf else 1.1); keep.append((x-h,min(z,z+nz*t),x+h,max(z,z+nz*t)) if nz else (min(x,x+nx*t),z-h,max(x,x+nx*t),z+h))
    for x,z,nx,nz,wide in windows:
        h,t=wide/2+.1,.9; keep.append((x-h,min(z,z+nz*t),x+h,max(z,z+nz*t)) if nz else (min(x,x+nx*t),z-h,max(x,x+nx*t),z+h))
    put,tris,miss=[],0,[]
    hit=lambda a,b,g=0: a[0]<b[2]+g and b[0]<a[2]+g and a[1]<b[3]+g and b[1]<a[3]+g
    def ok(r,wall):
        if r[0]<x0+.01 or r[1]<z0+.01 or r[2]>x1-.01 or r[3]>z1-.01: return False
        if any(hit(r,k) for k in keep): return False
        for _,_,_,_,q in put:
            if hit(r,q,-.005): return False
            if hit(r,q,GAP) :                                    # near: only flush beside it, along the same wall
                dx=max(q[0]-r[2],r[0]-q[2]); dz=max(q[1]-r[3],r[1]-q[3])
                if not (wall and max(dx,dz)<=TOUCH): return False
        for lo,hi in ((r[0]-x0,x1-r[2]),(r[1]-z0,z1-r[3])):      # nothing leaves a slot nobody fits through
            for g in (lo,hi):
                if TOUCH+.03<g<GAP: return False
        return True
    def size(t,q): w,d=F[t][0],F[t][1]; return (w,d) if q%2==0 else (d,w)
    def wallspots(t,corner):
        s=[]
        for q in range(4):                                       # yaw q quarter turns: front looks +z, +x, -z, -x
            w,d=size(t,q); a,b=((x0,x1) if q%2==0 else (z0,z1)); L=w if q%2==0 else d; n=int((b-a-L-.04)/.2)
            us=[a+.02+L/2,b-.02-L/2]+([] if corner else [a+.02+L/2+.2*i for i in range(1,n)])
            for _,_,_,_,r in put:                                # flush beside what stands there
                lo,hi=(r[0],r[2]) if q%2==0 else (r[1],r[3]); us+=[hi+.03+L/2,lo-.03-L/2]
            for u in us:
                if b-a<L+.04: continue
                cx,cz={0:(u,z0+.02+d/2),2:(u,z1-.02-d/2),1:(x0+.02+w/2,u),3:(x1-.02-w/2,u)}[q]; s.append((cx,cz,q))
        rng.shuffle(s); return s
    def freespots(t,rows,want=0):
        s=[]
        for q in ((0,1) if not rows else ((0,) if x1-x0>=z1-z0 else (1,))):
            w,d=size(t,q); sx,sz=(w+AISLE,d+AISLE) if rows else (.5,.5); nx,nz=int((x1-x0-w-2*GAP)/sx),int((z1-z0-d-2*GAP)/sz)
            if x1-x0<w+2*GAP or z1-z0<d+2*GAP: continue
            ox,oz=(x1-x0-nx*sx)/2,(z1-z0-nz*sz)/2
            for i in range(nx+1):
                for j in range(nz+1): s.append((x0+ox+i*sx,z0+oz+j*sz,q))
        if not rows: rng.shuffle(s)
        elif want and len(s)>want: k=len(s)/want; first=[int((i+.5)*k) for i in range(want)]; s=[s[i] for i in first]+[v for i,v in enumerate(s) if i not in first]
        return s
    area=(x1-x0)*(z1-z0)
    for needed in (1,0):
        for t,per,least,most,where in K[kind]:
            n=max(least,min(most,int(area/per))); got=sum(1 for p in put if p[0]==t)
            goal=least if needed else n
            tr=F[t][3]
            while got<goal:
                if not needed and tris+tr>cap: break
                spots=(wallspots(t,where=='corner') if where in('wall','corner') else freespots(t,where=='rows',n))
                if where=='corner' and needed: spots+=wallspots(t,False)
                if where in('free','rows') : spots+=[] if not needed else wallspots(t,False)
                for cx,cz,q in spots:
                    w,d=size(t,q); r=(cx-w/2,cz-d/2,cx+w/2,cz+d/2)
                    if ok(r,True) and reach(box,doors,windows,[p[4] for p in put]+[r]): put.append((t,cx,cz,q,r)); tris+=tr; got+=1; break
                else:
                    if needed: miss.append(t)
                    break
    return put,miss,tris

def reach(box,doors,windows,rects,c=.2):
    """Can a body of radius BODY get from every doorway to every other, to every window and to nine tenths of the free floor?"""
    x0,z0,x1,z1=box; nx,nz=max(1,int((x1-x0)/c)),max(1,int((z1-z0)/c)); free=[[True]*nz for _ in range(nx)]
    for i in range(nx):
        x=x0+(i+.5)*c
        if x<x0+.25 or x>x1-.25: free[i]=[False]*nz; continue
        for j in range(nz):
            z=z0+(j+.5)*c
            if z<z0+.25 or z>z1-.25: free[i][j]=False
    for a in rects:
        for i in range(max(0,int((a[0]-BODY-x0)/c)),min(nx,int((a[2]+BODY-x0)/c)+1)):
            for j in range(max(0,int((a[1]-BODY-z0)/c)),min(nz,int((a[3]+BODY-z0)/c)+1)): free[i][j]=False
    def at(x,z,ix,iz): i=min(nx-1,max(0,int((x+ix*.5-x0)/c))); j=min(nz-1,max(0,int((z+iz*.5-z0)/c))); return i,j
    goals=[at(*d[:4]) for d in doors]+[at(*w[:4]) for w in windows]
    if not goals: return True
    s=goals[0]
    if any(not free[i][j] for i,j in goals): return False
    seen={s}; todo=[s]
    while todo:
        i,j=todo.pop()
        for a,b in ((i+1,j),(i-1,j),(i,j+1),(i,j-1)):
            if 0<=a<nx and 0<=b<nz and free[a][b] and (a,b) not in seen: seen.add((a,b)); todo.append((a,b))
    return all(g in seen for g in goals) and len(seen)>=.9*sum(map(sum,free))
```
