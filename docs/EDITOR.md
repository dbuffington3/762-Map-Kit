# The sector editor

A top-down view of a sector in the browser. Click and drag the things the game reads from
`Data\WorldINI\Sectors\<sector>.ini.places`: where fighters stand, where the squad starts an ambush, entry and
exit points, vehicles, named spots and patrol routes. It also switches the game's random battle maps on and off.

    python kit/editor.py --game "<game>"

It serves `http://127.0.0.1:8765/` to this computer only and opens it (`--port`, `--no-browser`). It needs
Python 3 with numpy. It works on every sector whose level is loose in `Data\Media.pack`, the game's own and the
kit's. `--game` may be left out if the folder is saved ([KIT.md](KIT.md)).

## Using it

Choose a sector. Pick a kind on the left and click the map to add one; drag a marker to move it and its knob to
turn it; Delete or Backspace removes it; Ctrl+Z undoes. For a patrol route, click point after point and press
Enter or Esc. Right-drag or space-drag pans, the wheel zooms. Heights are worked out on saving, from the level's
surfaces.

**Save** writes the loose `.places` file. The game reads it the next time that sector is loaded fresh.
**Revert** puts back whatever was there before the editor first touched it (recorded in
`<game>\mapkit_editor.json`). For a kit map, Save also writes `layouts\<name>.places`, which `make_map.py` then
uses instead of the positions in the layout, so a rebuild keeps the work. Delete that file to go back to the
layout's own positions.

**That file replaces every position in the layout**: fighters, ambush starts, entry and exit points and named
spots. After changing a map's ground or buildings, redo or delete `layouts\<name>.places`, or the old positions
are used on the new ground.

In a layout, `entries` are where a squad arrives and, unless the layout has an `exits` list, also where it leaves.
In the editor, Entry and Exit are separate marks.

Give an ambush map all four ambush starts: the 18 `.places` files of the game that have any have exactly four.
What the game does with fewer is untested. The editor warns about that, a missing exit, fewer than 8 guard places
and no defend place.

## What the marks mean

| Mark | In the file | Used for |
|---|---|---|
| Guard, Sniper, Machine gun, Commander | `GuardPlace` and so on | the enemy stands at the kind that suits it |
| Ambush start | `Place "AttackPlace1"` to `4` | the squad starts at one of these in an ambush |
| Defend | `DefendPlace` | where a defending squad starts |
| Exit | `ExitPlace` | leaving the sector; **without one the game crashes on arrival** |
| Entry | `Place "entry"` | arriving (kit maps) |
| Vehicle | `CarPlace` | where a vehicle stands |
| Named spot | `Place "<name>"` | quests and jobs find it by name; renaming one of the game's can break a quest |
| Patrol route | `PatrolPath` | fighters told to stand at this *name* walk the route |

## Patrol routes

A route does nothing until a squad is given its name as its place. Six of the game's sectors ship routes
(airdrome, base, dt_camp, fortress, fuel, radio_hill).

For a kit map, the editor's **walkers** box (0 to 6) puts extra bandits on a route. They are part of the town
script, so run `kit/quest.py` again and start a new game. One route per map can have walkers. A route drawn in the
editor has been seen walked in the game; walkers created by `quest.py` from a new game are untested.

## Random battle maps

Every map in the list has a tick box, the kit's added ones first, then the game's. At least one must stay ticked.
Unticking writes a loose `Data\WorldINI\RandPatterns.ini` without that map (the archive is untouched; ticking
everything again removes the file when the kit has added no maps). The choice is kept in
`<game>\mapkit_battle.json` and saved at once. When a running game or an existing save picks up the change is
untested.

The editor cannot create or delete a map in the list.

**Add a map of your own.** Its layout needs `"battle": true` under `game`. Build and install the level, then
install the scripts for every kit town and battle map you want, which writes the list. Then start a new game.

    python kit/make_map.py layouts/<name>.json --game "<game>" --work <empty folder> --install
    python kit/quest.py layouts/village.json layouts/<name>.json <other maps> --game "<game>" --questkit <folder> --install

If quest fixes of your own are installed, add `--fix <file>` (repeatable) or `--no-fixes`.

**Delete a kit map for good.** Run `quest.py --install` again naming only the maps you keep, with `--drop`; that
takes it off the list. Then `make_map.py layouts/<name>.json --game "<game>" --remove` removes its files. Do not
use `--remove` alone: the name stays in the list, and an ambush that picks it gets "Jungle Road" instead. The
game's own maps can only be unticked.

Names in `RandPatterns.ini` must be in capitals: the game's search is case-sensitive, and a name that matches
nothing is silently replaced by `Random_01` ("Jungle Road"). The same happens unless the sector's settings file
name contains `Random`, so a battle map's files are `Random_<name>.ini` and `.ini.places`. The kit does both.
A rename needs a new game.
