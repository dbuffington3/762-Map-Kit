# The sector editor

A top-down view of a sector in the browser.  Click and drag the things the game reads from
`Data\WorldINI\Sectors\<sector>.ini.places`: where fighters stand, where the squad starts an ambush, entry and
exit points, vehicles, named spots and patrol routes.  It also switches the game's own random battle maps on
and off.

    python kit/editor.py --game "<game>"

It serves `http://127.0.0.1:8765/` to this computer only and opens it.  It needs Python 3 with numpy.  It works on every sector whose level is loose in `Data\Media.pack`, the game's own and the kit's.

## Using it

Choose a sector.  Pick a kind on the left and click the map to add one; drag a marker to move it and its knob
to turn it; Delete removes it; Ctrl+Z undoes.  For a patrol route, click point after point and press Enter.
Right-drag or space-drag pans, the wheel zooms.  Heights are worked out on saving, from the level's surfaces.

**Save** writes the loose `.places` file.  The game reads it the next time that sector is loaded fresh.
**Revert** puts back whatever was there before the editor first touched it (recorded in
`<game>\mapkit_editor.json`).  For a kit map, Save also writes `layouts\<name>.places`, which `make_map.py`
then uses instead of the positions in the layout, so a rebuild keeps the work.  Delete that file to go back to
the layout's `battle_places`.

**That file replaces every position in the layout**: fighters, ambush starts, entry and exit points.  So after
changing a map's ground or buildings in its layout, delete (or redo) `layouts\<name>.places`, or the old positions
will be used on the new ground.

In a layout, `entries` are where a squad arrives and, unless the layout has an `exits` list, also where it leaves.
In the editor, Entry and Exit are separate marks and can be moved apart.  Leaving a kit map through an exit has not
been tried in the game.

Give an ambush map all four ambush starts.  Every one of the game's own maps that has them has exactly four
(18 of its `.places` files); what the game does with fewer has not been tried, and the editor warns.

## What the marks mean

| Mark | In the file | Used for |
|---|---|---|
| Guard, Sniper, Machine gun, Commander | `GuardPlace` and so on | the enemy stands at the kind that suits it |
| Ambush start | `Place "AttackPlace1"` to `4` | the squad starts at one of these in an ambush |
| Defend | `DefendPlace` | where a defending squad starts |
| Exit | `ExitPlace` | leaving the sector; **without one the game crashes on arrival** |
| Entry | `Place "entry"` | arriving (kit maps) |
| Named spot | `Place "<name>"` | quests and jobs find it by name; renaming one of the game's can break a quest |
| Patrol route | `PatrolPath` | fighters told to stand at this *name* walk the route |

## Patrol routes

A route does nothing until a squad is given its name as its place.  Six of the game's sectors ship routes
(airdrome, base, dt_camp, fortress, fuel, radio_hill), and no script in the archives names them.

For a kit map, the editor's **walkers** box puts that many extra bandits on a route; they come back on every visit.  That is part of
the quest script, so run `kit/quest.py` again and start a new game.  One route per map can have walkers.

Tested 2026-12-25: a route drawn in the editor was walked by two bandits in River Village. That test started
them with a temporary script hook, because the save predated the walkers; from a new game they are attached by
`quest.py` and that path has not been played.

## Random battle maps

Every map in the list has a tick box, the kit's added ones first, then the game's.  At least one must stay
ticked.  Unticking a map writes a loose `Data\WorldINI\RandPatterns.ini` without it (the archive is untouched, and
ticking everything again removes the file when the kit has added no maps).  The choice is kept in
`<game>\mapkit_battle.json`.

To take a map out of the random ambushes, untick it; to put it back, tick it.  It saves at once, with the game closed
or not.  When the game re-reads the list, and whether an existing save picks up the change, has not been tried.

The editor cannot create a map in the list or delete one.

**Add a map of your own.**  Its layout needs `"battle": true` under `game`.  Build and install the level, then
install the scripts for every kit town and battle map you want, which writes the list.  Then start a new game.

    python kit/make_map.py layouts/<name>.json --game "<game>" --work <empty folder> --install
    python kit/quest.py layouts/village.json layouts/<name>.json <other maps> --game "<game>" --questkit <folder> --install

(`--fix` or `--no-fixes` as in the README.)

**Delete a kit map for good.**  Run `quest.py --install` again naming only the maps you keep, with `--drop`; that
takes it off the list.  Then `make_map.py layouts/<name>.json --game "<game>" --work <folder> --remove` removes its
files.  Do not use `make_map.py --remove` alone: the name stays in the list, and an ambush that picks it gets
"Jungle Road" instead.  The game's own maps can only be unticked.

Names in `RandPatterns.ini` must be in capitals (`MK_RAVINE`): the game's search is case-sensitive, and a name
that matches nothing is silently replaced by `Random_01` ("Jungle Road").  The kit writes them that way.

The same happens unless the sector's settings file name contains `Random` (the game checks it when it picks a
map), so a battle map's files are `Random_<name>.ini` and `.ini.places`.  A rename needs a new game.
