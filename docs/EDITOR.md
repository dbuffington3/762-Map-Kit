# The sector editor

A top-down view of a sector in the browser.  Click and drag the things the game reads from
`Data\WorldINI\Sectors\<sector>.ini.places`: where fighters stand, where the squad starts an ambush, entry and
exit points, vehicles, named spots and patrol routes.  It also switches the game's own random battle maps on
and off.

    python kit/editor.py --game "<game>"

It serves `http://127.0.0.1:8765/` to this computer only and opens it.  Python's standard library is all it
needs.  It works on every sector whose level is loose in `Data\Media.pack`, the game's own and the kit's.

## Using it

Choose a sector.  Pick a kind on the left and click the map to add one; drag a marker to move it and its knob
to turn it; Delete removes it; Ctrl+Z undoes.  For a patrol route, click point after point and press Enter.
Right-drag or space-drag pans, the wheel zooms.  Heights are worked out on saving, from the level's surfaces.

**Save** writes the loose `.places` file.  The game reads it the next time that sector is loaded fresh.
**Revert** puts back whatever was there before the editor first touched it (recorded in
`<game>\mapkit_editor.json`).  For a kit map, Save also writes `layouts\<name>.places`, which `make_map.py`
then uses instead of the positions in the layout, so a rebuild keeps the work.  Delete that file to go back to
the layout's `battle_places`.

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

Names in `RandPatterns.ini` must be in capitals (`MK_RAVINE`): the game's search is case-sensitive, and a name
that matches nothing is silently replaced by `Random_01` ("Jungle Road").  The kit writes them that way.

The same happens unless the sector's settings file name contains `Random` (the game checks it when it picks a
map), so a battle map's files are `Random_<name>.ini` and `.ini.places`.  A rename needs a new game.
