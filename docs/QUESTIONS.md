# Questions modders have asked

Short answers, with where to read more.  **Open** means we have not found out: do not guess, test it and write the
result here.

## Adding maps and testing them

**After a map is installed, what can change without a New Game?**

| Change | New Game? |
|---|---|
| Lines and actions inside a quest step that already exists | No.  Used the next time the step runs.  A timer already waiting is stored in the save. |
| A new conversation reply or step that an existing object calls | No for the step's contents; **Open** for each way of adding one |
| A new map (with the kit), or renaming one | Yes.  Lua `RegisterSector` can register one on an old save, with no way found to send the squad there |
| A new quest object, character or squad, or anything done by start-up code | Yes |
| New Game settings: start map, money, starting gear | Yes, by their nature |
| Geometry, textures and lights of a map that was already installed | **Open.**  Expected not to need one, as the game reads them when the map loads.  People in a save keep their old positions |
| Named places moved or added | **Open** |
| Loot, props and characters on a map the save has already visited | **Open.**  The save keeps a state file for every map |

**Does a new map need a New Game?**  Yes with the kit: the map is registered by script start-up code, which runs only
then ([PIPELINE.md](PIPELINE.md)).  A change to a script *step* does not: saves hold no script code, so it takes
effect the next time the step runs ([AGENT-SCRIPTS.md](AGENT-SCRIPTS.md)).  Changes to a map's own files need
neither once the save knows the map.

**Can testing get to a new map faster?**  Yes: `new_game` in the layout makes New Game start on it
([AGENT-SCRIPTS.md](AGENT-SCRIPTS.md)).  A dialogue reply that sends the squad to another map would also serve.
**Open:** we found no script call for that and have not tried one.

**Can an `.e1plus` patch add a sector?**  An `.e1plus` file is a way to keep quest code in separate pieces instead of
editing the one large file.  Registering a sector is still start-up code, so expect to need a New Game.
**Open:** not tried as a separate patch.

**Can Lua add a sector without the quest script?**  Partly.  `RegisterSector` puts a map on the world map of an
existing save and it can be entered, but no squad interface appears, so it cannot be played
([AGENTS.md](../AGENTS.md), "Lua and registering maps").  **Open:** what brings up the interface, and whether Lua
handlers can do the whole registration.

**Does the console command `ChangeSector` work on an unregistered sector?**  **Open.**

## Building maps

**Can maps be made from ready-made pieces?**  Yes: the kit places buildings and props from its own set
([AGENT-TOWN.md](AGENT-TOWN.md), [URBAN.md](URBAN.md)), and a model made in Blender can be added.  The map is baked
again (lighting, walking routes) after any change.

**Can the game's own objects and textures be catalogued as pieces, with pictures to choose from?**  **Open.**  The
kit uses some of the game's vehicles; we have not taken its maps apart into a catalogue, and some of its object files
are encrypted.

**Is there a manual editor?**  A browser editor moves positions, patrol routes and the ambush list
([EDITOR.md](EDITOR.md)).  **Open:** editing terrain height, painting ground, and placing or turning buildings by
hand.

## Scripted scenes

**Can a fight be timed?**  Yes: script timers start police or reinforcements after a delay
([AGENT-SCRIPTS.md](AGENT-SCRIPTS.md)).  Tell the player with a popup or a line from a character.  **Open:** a
countdown on screen.

**Can a building be blown up, as scripted destruction?**  Objects a script places can be destroyed (a jeep took five
TNT charges at once; see [CAPABILITIES.md](CAPABILITIES.md)).  **Open:** bringing down a building, tower or track
that is part of the map.

**Can a character think out loud when the squad arrives, instead of another conversation?**  A script or Lua can show
a popup or make a character say a line ([CAPABILITIES.md](CAPABILITIES.md)).  Long text is hard to read because it
cannot be formatted.  **Open:** showing a line by itself on arriving at a map, as a reminder of an unfinished job.

**Can information be given without dialogue?**  Journal entries work ([AGENT-SCRIPTS.md](AGENT-SCRIPTS.md)).
**Open:** a paper item whose description carries the information.

## A full map, part by part

**Can a new map be a proper game map, with everything the originals have?**  Much of it: baked lighting and shadows,
lamps, doors, window glass that breaks, roofs that hide when you go in, minimap, walking routes, cover
([KIT.md](KIT.md), [LIGHTING.md](LIGHTING.md), [URBAN.md](URBAN.md)).  Destroyed objects leave their shadow behind.
**Open:** ladders (the file format has a `Ladder` word, [FORMATS.md](FORMATS.md), but the kit uses none) and choosing
which parts of a new building can be shot apart.

**What about the black void past the edge of a map?**  The camera box limits where the camera goes
([FORMATS.md](FORMATS.md)).  **Open:** background scenery outside the walkable area, as the game's own maps have.

**Can there be underground places, such as caves, tunnels and subways?**  **Open.**

**Where do the models come from?  Is there a Blender pipeline?**  The buildings and props are generated by the kit's
scripts, and a model made or edited in Blender can be brought in and baked ([KIT.md](KIT.md)).  An AI agent is not
required: the scripts and the layout files can be written by hand.

**Can a video or an in-engine cutscene be made?**  **Open:** we found no script call that moves the camera.

## Random encounters and the world map

**Can a new map be a random encounter?**  Yes: `"battle": true` in the layout, and the list is edited in the browser
editor ([EDITOR.md](EDITOR.md)).  An ambush picking a kit map has been seen in the game.  A map can also be only a
place on the world map.

**Can an existing encounter map be swapped for a new one, or spare names registered in advance, to avoid a New
Game?**  **Open.**  Both are worth a test.

**Can quest code or a daily timer read Lua files and register maps later?**  **Open.**  See "Adding maps" above for
what `RegisterSector` does today.

**Can the world map be replaced or enlarged, and its squares rearranged?**  Replaced and rearranged: yes, with its
own picture and squares ([WORLDMAP.md](WORLDMAP.md)).  A 4096 picture is needed on a 4K screen.  **Open:** a travel
area larger than the original, and smaller squares.

**Can the world map be dropped, so levels just load one after another?**  **Open.**
