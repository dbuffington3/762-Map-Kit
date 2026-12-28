# Agent instructions: making a map look and play right

Lessons from owners playing and reviewing maps made with the kit. Apply them before showing a map. Pieces and
their options: [URBAN.md](URBAN.md) (buildings, doors, windows) and [ASSETS-URBAN.md](ASSETS-URBAN.md) (props).

## Composition

- **A square needs structure.** Little huts dotted about read as haphazard. Give it a centre (fountain, monument,
  statue), paved walks that cross it, planted beds, benches that face something, lamps in rows, and a market
  gathered in one place with its stalls facing each other. Symmetry about the walks helps.
- **Give every front something.** A storefront wants an awning, a sign, a door surround, tables, a menu board,
  flower boxes (`shop_awning`, `shop_sign`, `cafe_terrace`, `cafe_umbrella_table`, `house_front`).
- **Avoid sameness.** Simple repeated shapes were noticed even where textures were liked. Vary height, colour,
  wear, roof and seed; add balconies, cornices, drainpipes, washing and posters. Power lines and street lamps were
  liked.
- **Roads have two lanes:** `street` with `width` 7 and `asphalt_line`, pavements both sides.
- **Use the game's own vehicles** (`ural`, `willys`, `ford`, `uaz`, `hilux`, `hummer` ...) rather than home-made
  ones, and its own furniture (`game_*`) where one fits.
- **Kiosks and stalls have one sloped roof,** high at the front, low at the back. The walls run up to the roof:
  make the box's front face taller (`news_kiosk`, `stall_slope`). No posts needed, and **no gap** between walls
  and roof: a roof that seems to hang in the air is the first thing seen. Check every roof from eye level.
- **Doors and windows** everywhere a building is meant to be lived in. Every enterable urban prefab has working
  doors and glass; blank wall can be dressed with `window`, `window_grille`, `house_front`, `church_front`.

## Cover and sight

- **Trees stand in planters.** One tree in a raised bed is half cover all round (`planter_small`). Two to five in a
  long bed (`grove_planter`, `planter_large`) give half cover along each side and full cover at the corner piers.
- Cover is **half** (1.05 m: crouch and fire over it) or **full** (2.1 m). Make each piece clearly one.
- **No long sight lines** unless you mean one. Break streets with a bend, a vehicle or a block across the end.
  Run `python kit/check_map.py`.
- Wood lets bullets through more readily than metal or stone; a single wooden panel does not stop them (read from
  the program, not tried). Do not rely on planks as cover.
- A firefight wants cover where the squad starts and at every crossing, and two or three ways past each obstacle,
  each with a cost.

## Raised ways players cross under fire

A footbridge, roof link or catwalk that is meant as a way round a fight needs closed sides, high enough to cover a
crouching man.  Bars do not stop bullets: a barred bridge is a killing ground even crawling.  `roof_link` takes
`solid=True`.

## Movement

- **A fast turn at every corner sharper than about 80 degrees.** The build places turn points from level-1 solid
  walls. Cover meant to be leaned round must be solid, not `trim`. Check `urban_check.py --layout`.
- **Stairs, not ladders.** The computer's fighters use ladders badly and can stick at the top or bottom.
- Under a deck or catwalk the ground should stay walkable.
- Every door and yard should have a way in and, for buildings that matter, more than one.
- Keep about 1.5 m clear at the foot of a stair.

## Doors

The rule for any map:

1. **Every doorway to the outside of a building has a door.**
2. **A doorway that a script would gain from** (someone bursts in, a room kept shut until a moment) **has one too.**
3. Inner doorways need none. An open doorway is fine, above all in a hot country: not every room wants a door that
   can or must be opened. A building with no door at all is fine as well.

**How many doors can work is not established.** The most seen in one of the game's own levels is 91. No higher
number has been tried, and no level with kit-made doors has been stress tested. The kit sets no cap of its own:
every door works unless the layout says `"working_doors": [x, z, radius]`, and then doors further than `radius` from
that point stand open. Raise the number by widening the radius (or removing the line). The build prints
`working doors: N`. The choice is by distance only; the kit cannot yet pick outer or script doors one by one, and
the urban prefabs hang a leaf in inner openings too. So when you have to limit them, centre the circle on the
buildings whose outside and script doors matter most.

To test for instability (**not done yet**): install with a moderate number, then raise it in steps. At each step
load the map, open and shut doors in several buildings, run a fight with computer fighters going through them,
save and load during it, leave the sector and come back, and read the log (`docs/AGENT-CHECKING.md`). Note the last
number that behaved and the first that did not. A shot breaks a window pane and goes on ([URBAN.md](URBAN.md)).

## Size

- Too small and too flat was the common complaint. The game's own maps have about 200 x 200 m of walkable ground
  ([STYLE.md](STYLE.md)).
- A very large indoor map reads better as one great hall with catwalks and open bays than as many sheds; a freight
  yard as clusters that break sight and make corners, not long straight rows.
