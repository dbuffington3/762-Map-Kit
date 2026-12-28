# Adding a map, with its town, character and quest

Everything comes from one layout file (`layouts/village.json` is the worked example).

## The steps

1. **Level**: geometry, light and textures, plus the world-map square.

       python kit/make_map.py layouts/village.json --game "<game>" --work <folder without spaces> --install

2. **Game side**: the town's script object, characters, quests and enemies.

       python kit/quest.py layouts/village.json --game "<game>" --questkit <762-Quest-Editor folder> --install

3. **Start a new game.** The town is registered by the script's start-up code, which runs only then.

Needs: the game, Blender, Python 3, [762-Quest-Editor](https://github.com/dbuffington3/762-Quest-Editor)
(set up as its README says, which needs Petra's quest tool).

If you already have quest fixes installed, `quest.py` asks which to keep (`--fix <file>`, repeatable).

## What each part of the game needs

| Part | Where it lives | Made by |
|---|---|---|
| Level | `Data\Media.pack\<name>.azp`, `_geom.mesh`, `_phys.mesh`, `Data\Media\<name>\` | make_map |
| World-map square, entry points, named spots | `Data\WorldINI\Sectors\<name>.ini` and `.ini.places` | make_map |
| Town object (without one: no squad, no HUD) | quest script | quest.py |
| Character | `Data\ActorsINI\<id>.ini` and a script object with a conversation room | quest.py |
| Quest, journal entries, reward, enemies | quest script | quest.py |

## The `game` section of a layout

- `id`: script name of the town. `world`: position on the world map (0 to 500).
- `places`: named spots, `[x, z]` in level units, where characters and enemies stand.
- `npcs`: `id`, `name`, `place`, `greeting`; optional `goodbye`, and `template` (which of the game's own
  character files to copy; default `HoseMendosa`).
- `quests`: `id`, `title`, `giver`, the lines of dialogue and journal (see the example), `reward`,
  optional `reputation`, and `enemies`: the squads that appear when the job is taken (one quest per map may
  spawn them).  Either a number with `enemy_place`, or a list with one entry for each squad:

      "enemies": [{"place": "ambush_north", "count": 3}, {"place": "ambush_east", "count": 3}]

  Every place must be in `places`, and a squad holds 1 to 15.  The job is done when every squad is dead.  Each
  squad is its own script object with its own copy of the game's bandit settings file.  The squads are made
  hostile a moment after they are asked for, because one hears it is under attack only once it has arrived.
  **Not yet tried in the game.**  After adding places, rebuild the map (`make_map.py --install`), run
  `quest.py --install` and start a new game.

Text may not contain double quotes, backslashes or line breaks.

## How the script side works

- A town is a script object with the base sector class (`Object[555]`). Its start-up lines call
  `RegisterMe("<name>.ini")`, `SetOwner(2)` (neutral) and `Show()`.
- A character is an object with the base subject class (`Object[1]`), a room named `<id>Room` (the same as
  `Room` in its `.ini`) and a conversation that calls `MainConv()`.
- A quest is an object with the base quest class (`Object[813]`). For each character who can speak about
  it, it has six methods named `..._<character id>`: `RelatedTo`, `PrintRelatedUserChoices`,
  `RelatedConversationFor`, `CompletedFor`, `PrintCompletedUserChoices`, `ResolveQuestFor`.
  States: -11110 available, -11109 taken, -11108 goal reached, -11106 done.
- Enemies are the game's ordinary bandits, moved to a named spot and made hostile when the quest is
  taken. The goal is reached when they are all dead.

## A scripted story

A layout with a `story_<map name>.py` beside it (or in `kit/`) gets its story from that file as well. `quest.py`
calls its `add` (script) after the layout's own characters and quests, and its `files` (character and inventory
files) at install time. How to write one: [AGENT-STORY.md](AGENT-STORY.md) and
[AGENT-SCRIPTS.md](AGENT-SCRIPTS.md); the worked example is [`examples/story-town`](../examples/story-town/README.md).

**The story layer has not been run in the game.** The example compiles.

### Inventory files

`kit/inventory.py` writes `Data\InventoryINI\*.inv`. Every item is copied out of the inventory files in the player's
own `HardLife.zip`, so the repository holds only names. Pockets: 1 quest, 3 head, 4 face, 5 hands, 6 neck,
7 left shoulder (slung weapon), 8 right shoulder (guitar case), 9 body armour, 10 and 11 legs; 12 belt, 14 vest,
13 bag. `Basic Belt` has pockets 59 (holster) and 60 (magazines) and pouch place 17; `Ammo Cartouche6` 81 to 86;
`VestNew` 31 and 32 (1x2), 37 (3x2), 33 to 36, 38 and 39 (1x1). A file holds 16 lists, one per game level.

A starting kit for the player replaces the eight `InventoryINI\Preset\Player<n>_Inv.inv` files while installed.

## Maps that are not on the world map

"Canyon", "Road to the hills", "The Jungle" and the others are **battle maps**. The game uses one when a
hostile patrol catches the squad on open ground. No quest is involved.

1. `WorldINI\RandPatterns.ini` (in `HardLife.zip`) lists, for each colour, the map names that may be used.
2. A colour picture laid over the world map (`BMP\HUD\E6_StratMap\Map_Rands.tga`) gives the colour where
   the squad is. The position divided by 500 is the point read.
3. The game picks a name from that colour's list by the exact position, so one spot always gives one map.
4. It takes the first registered sector that is hidden, has `Pos Random`, and whose `Pack` contains
   the name.

Each such sector has `Pos Random` and `Visible 0` in its `.ini`, and a script object with the random
sector class (`Object[584]`), registered at start-up. Other ambush maps (the CIA and Fakirov ambushes, the
"signal source" maps) are loaded by particular quests.

(Read from `SMapRandomSelect::GetSector` and `cWorld::GetRandomSectorByPos` in `HLA.exe`.)

**To add one**, put `"battle": true` in the layout's `game` section, with no characters or quests, and run
the same two commands. `quest.py` adds the map to every colour's list in a loose copy of `RandPatterns.ini`.
Only one such map can be added this way at a time.

## Several battle maps

`quest.py` rebuilds the script whole, so name **every** layout that should be in the game, in one call:

    python kit/quest.py layouts/village.json layouts/mk_riverbed.json layouts/mk_ravine.json \
        layouts/mk_mission.json layouts/mk_terraces.json layouts/mk_logging.json layouts/mk_quarry.json \
        --game "<game>" --questkit <762-Quest-Editor folder> --install

It refuses to leave out a map it installed before unless given `--drop`.  Run `make_map.py --install` for each
layout first.  Map names must not contain one another: the game matches a list entry against part of a
sector's pack name.

A battle map's layout needs `"battle": true` in `game` and these sections (see `layouts/mk_*.json`):

| Key | Meaning |
|---|---|
| `battle_places` | `attack` (4 or 5), `guard` (12 or more), `sniper`, `machinegunner`, `commander`, `defend`: lists of `[x, z]`; each is moved to the nearest walking point that can be reached |
| `patrols` | `[{"name", "nodes": [[x, z], ...], "walkers": n}]`; `walkers` adds n bandits who walk it |
| `channels` | a sunk course: `points`, `width`, `bank`, `depth`, `fords` as `[x, z, radius]` |
| `plateaus` | raised (or, with negative `high`, sunk) ground: `area`, `high`, `edge`, `ramps` |
| `rows` | a line of one asset: `asset`, `from`, `to`, `step`, `yaw`, `gaps` in metres along the line |

The positions can be edited afterwards on the map itself: [EDITOR.md](EDITOR.md).

## Sharing it

    python kit/export.py layouts/village.json --game "<game>" --out examples/river-village --questkit <folder>

Run it after both installs. It writes the drop-in folder `game/`, one zip of it to extract into the game, and
`quest-additions.e1p.txt`. The README beside them is written by hand. The quest files replace the player's own
(they are the whole module), so other quest mods are not merged. See [the example](../examples/river-village/README.md).

## Taking it out

    python kit/make_map.py layouts/village.json --game "<game>" --work <folder> --remove
    python kit/quest.py layouts/village.json --game "<game>" --questkit <folder> --remove

The second removes **all** of questkit's quest files, your own fixes included: install those again after.
A save made with the town installed refers to it; keep your earlier saves.

## Tested, 2026-12-25

- The quest script builds with the new town, character and quest, and a new game starts with it.
- In that new game the town's square is on the world map beside Forest Camp.
- A battle map was chosen by the game while travelling (a shipped one, "Road to the hills").
- The village was entered in that game at night, the character was there, the quest was taken and the three
  bandits appeared and fought.
- The quest was handed in: the reward was paid and the quest marked done.

Not yet confirmed in the game: a new battle map, and loading a save made before the install.

If the game ends without an error message, run `python scripts/crashcatch.py <process id> crash.log` while it is
running and repeat the step: the log gets the faulting address and call stack.
