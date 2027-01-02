# Adding a map, with its town, characters and quests

Everything comes from a layout file (`layouts/village.json` is the worked example). The commands below assume the
folders are saved with `kit/settings.py` (see the [README](../README.md#what-you-need)); otherwise pass `--game`,
`--work` and `--questkit`.

## The steps

1. **Level**: geometry, light and textures, plus the world-map square.

       python kit/make_map.py layouts/village.json --install

2. **Game side**: the town's script object, characters, quests and enemies.

       python kit/quest.py layouts/village.json --install

3. **Start a new game.** The town is registered by the script's start-up code, which runs only then.

Close the game first. You need the game, Blender, Python 3 with numpy and Pillow, PowerShell 7 and
[762-Quest-Editor](https://github.com/dbuffington3/762-Quest-Editor) (set up as its README says).

`quest.py` rebuilds the script whole. Name **every** installed layout in one call; it refuses to leave one out
unless given `--drop`. If quest fixes are already installed, name the ones to keep (`--fix <file>`, repeatable) or
pass `--no-fixes`.

## What each part of the game needs

| Part | Where it lives | Made by |
|---|---|---|
| Level | `Data\Media.pack\<name>.azp`, `_geom.mesh`, `_phys.mesh` (and copies in `Media.pack\` for the level viewer), `Data\Media\<name>\` | make_map |
| World-map square, entry points, named spots | `Data\WorldINI\Sectors\<name>.ini` and `.ini.places` (`Random_<name>` for a battle map) | make_map |
| Town object (without one: no squad, no interface) | quest script | quest.py |
| Character | `Data\ActorsINI\<id>.ini` and a script object with a conversation room | quest.py |
| Quest, journal entries, reward, enemies | quest script | quest.py |

## The `game` section of a layout

- `id`: script name of the town. `world`: position on the world map (0 to 500).
- `places`: named spots, `[x, z]` in level units, where characters and enemies stand.
- `npcs`: `id`, `name`, `place`, `greeting`; optional `goodbye`, `template` (which of the game's own character
  files to copy; default `HoseMendosa`) and `actor` (one fixed model, [CHARACTERS.md](CHARACTERS.md)).
- `quests`: `id`, `title`, `giver`, the lines of dialogue and journal (see the example), `reward`, optional
  `reputation`, and `enemies`: squads that appear when the job is taken (one quest per map may spawn them). Either a
  number with `enemy_place`, or one entry per squad:

      "enemies": [{"place": "ambush_north", "count": 3}, {"place": "ambush_east", "count": 3}]

  Every place must be in `places`, and a squad holds 1 to 15. The job is done when every squad is dead. After
  adding places, run both steps again.
- `new_game`: `place`, optional `money`, `journal`, `open_borders`. New Game then starts on this town (one map
  only).

Script text may not contain double quotes, backslashes or line breaks.

## How the script side works

- A town is a script object with the base sector class (`Object[555]`). Its start-up lines call
  `RegisterMe("<name>.ini")`, `SetOwner(2)` (neutral) and `Show()`.
- A character is an object with the base subject class (`Object[1]`), a room named `<id>Room` (the same as `Room`
  in its `.ini`) and a conversation that calls `MainConv()`.
- A quest is an object with the base quest class (`Object[813]`). For each character who can speak about it, it has
  six methods named `..._<character id>`: `RelatedTo`, `PrintRelatedUserChoices`, `RelatedConversationFor`,
  `CompletedFor`, `PrintCompletedUserChoices`, `ResolveQuestFor`. States: -11110 available, -11109 taken, -11108
  goal reached, -11106 done.
- Enemies are the game's ordinary bandits, each squad its own script object with its own copy of their settings
  file, made enemies of the player as they arrive.

## A scripted story

A layout with a `story_<map name>.py` beside it (or in `kit/`) gets its story from that file as well. `quest.py`
calls its `add` (script) after the layout's own characters and quests, and its `files` (character and inventory
files) at install time. See [AGENT-STORY.md](AGENT-STORY.md) and [AGENT-SCRIPTS.md](AGENT-SCRIPTS.md); the small
example [`examples/story-town`](../examples/story-town/README.md) has not been played.

### Inventory files

`kit/inventory.py` writes `Data\InventoryINI\*.inv`. Every item is copied out of the inventory files in the player's
own `HardLife.zip`, so the repository holds only names. Pockets: 1 quest, 2 uniform, 3 head, 4 face, 5 hands, 6
neck, 7 left shoulder, 8 right shoulder, 9 body armour, 10 and 11 legs; 12 belt, 13 bag, 14 vest. `Basic Belt` has
pockets 59 (holster) and 60 (magazines) and pouch place 17; `Ammo Cartouche6` 81 to 86; `VestNew` 31 and 32, 37,
33 to 36, 38 and 39. A file holds 16 lists, one per game level.

### What enemies carry

`kit/loadouts.py` holds tables for seven kinds of soldier: `police`, `army`, `security` (a company's guards), `bandits`,
`militia`, `watchmen` and `doormen`. Each has five tiers, for game levels 1-2, 3-4, 5-7, 8-10 and 11-16. The game
reads the list for its own level when a man is created, and picks one of that level's 12 lists by chance, each as
likely as the next (the weight written after a list's name is not used). So one file, `MkKit_<table>_r<n>.inv`,
serves every squad of a kind; `n` of its 12 lists are "rich" men.

- A man has a gun and 3 to 5 spare magazines (3 boxes for a machine gun), and by the table's share a sidearm with two
  magazines, a vest and a helmet. A grenade and a bandage are each there one time in four; the game rolls that.
- A rich man has the table's best gun with a sight, laser or light, and better armour. A squad of three or more has
  one, of five or more two. Where one character file serves a group too big for that, its men get the chance instead,
  so such a squad can have none or more. Marksmen and machine gunners keep the gun their role names.
- A gun keeps its own butt. Magazines are filled with the rounds the game puts in them most often.
- Things are packed into pockets by size. One that does not fit stops the build; nothing is left out quietly.

| Where | How to ask for it |
|---|---|
| Guards of `population.py` | `"loadout": "police"` in a faction; in a map's entry it overrides the faction's. Without it: the old single gun |
| Squads of a story | `f.soldier(key, name, model=.., loadout='security', rich=1, role='rifle')` |
| `"enemies"` and `"visit_foes"` of `quest.py` | `bandits` unless the quest (or `game`) has `"loadout"`; `"game"` keeps the game's own kit |

After changing a table run `python kit/loadout_check.py --population people.json --wages 9000`. It reads the finished
files back and checks names, magazines, calibres, mounts and pockets, in the plain game and with the mods now switched
on, then prints what a dealer pays. A dealer pays the list price divided by his `PriceCoeff` (4 by default here), times
the condition; damaged armour brings less. The sums are for everything on every man, which no squad can carry.

A starting kit for the player replaces the eight `InventoryINI\Preset\Player<n>_Inv.inv` files while installed.

## Maps that are not on the world map

The game uses a battle map when a hostile patrol catches the squad on open ground.

1. `WorldINI\RandPatterns.ini` (in `HardLife.zip`) lists, for each colour, the map names that may be used.
2. A colour picture laid over the world map (`BMP\HUD\E6_StratMap\Map_Rands.tga`) gives the colour where the squad
   is.
3. The game picks a name from that colour's list by the exact position, so one spot always gives one map.
4. It takes the first registered sector that is hidden, has `Pos Random`, and whose `Pack` contains the name. The
   sector's settings file name must contain `Random`, and names in the list must be upper case.

To add one, put `"battle": true` in the layout's `game` section, with no characters or quests, and run the two
steps. `quest.py` registers it with the random sector class (`Object[584]`) and adds it to every colour's list in a
loose copy of `RandPatterns.ini`. Any number can be added:

    python kit/quest.py layouts/village.json layouts/mk_ford.json layouts/mk_gorge.json --install

Run `make_map.py --install` for each layout first. Map names must not contain one another. The town-map layouts are
built with `kit/urban_make_map.py` or in parallel with `kit/build_all.py` ([AGENT-TOWN.md](AGENT-TOWN.md)).

| Key | Meaning |
|---|---|
| `battle_places` | `attack`, `guard`, `sniper`, `machinegunner`, `commander`, `defend`: lists of `[x, z]` |
| `patrols` | `[{"name", "nodes": [[x, z], ...], "walkers": n}]`; `walkers` adds n bandits who walk it (one route per map; untested from a new game) |
| `channels` | a sunk course: `points`, `width`, `bank`, `depth`, `fords` as `[x, z, radius]` |
| `plateaus` | raised (or, with negative `high`, sunk) ground: `area`, `high`, `edge`, `ramps` |
| `rows` | a line of one asset: `asset`, `from`, `to`, `step`, `yaw`, `gaps` in metres along the line |

In the `game` section, `"visit": [x, y]` adds a visible world-map square over the same level, so the map can also
be walked into, and `"visit_foes": [{"place": "...", "count": 9}]` puts hostile squads on it.

Positions can be edited afterwards on the map itself: [EDITOR.md](EDITOR.md).

## Sharing it

    python kit/export.py layouts/village.json --out examples/river-village

Run it after both installs. It writes the drop-in folder `game/`, one zip of it to extract into the game, and (with
the quest editor folder set) `quest-additions.e1p.txt`. The README beside them is written by hand. The quest files
replace the player's own (they are the whole module), so other quest mods are not merged. It does not package the
battle map list. See [the example](../examples/river-village/README.md).

## Taking it out

    python kit/make_map.py layouts/village.json --remove
    python kit/quest.py layouts/village.json --remove

The second removes **all** of the quest editor's quest files, your own fixes included: install those again after.
A save made with the town installed refers to it; keep your earlier saves.

## If the game dies

If the game ends without an error message, run `python scripts/crashcatch.py <process id> crash.log` while it is
running and repeat the step: the log gets the faulting address and call stack.
