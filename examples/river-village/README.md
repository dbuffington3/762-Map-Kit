# River Village

A new sector for 7.62 Hard Life with its own character and quest, made with this kit from one file,
[`layouts/village.json`](../../layouts/village.json). The buildings, props and layout are new; the textures are the
ones the game already ships.

![Arriving at night](../../docs/images/village-night.jpg)

## In the game

It sits on the world map next to Forest Camp.

![World map](../../docs/images/village-world-map.jpg)

## The quest: Trouble in River Village

1. Old Tomas, the village elder, says armed men came down from the hills.
2. Accept, and three bandits arrive at the north end of the road.
3. Kill them and report back.
4. He pays 1500, and the journal records each step.

Played from start to finish in a new game on 2026-12-25.

## Play it without building anything

You need your own copy of 7.62 Hard Life. These files were made and tested on version RU_1.11, build 285.

1. **Back up** `Data\HARDLIFE\Quests` if it exists: you will overwrite it, including any quest fixes you installed.
2. Download [`river-village.zip`](river-village.zip) and extract it into the game's folder (the one with `HLA.exe`,
   usually `C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life`). The folders inside already match;
   let Windows merge them and replace files if it asks. [`game/`](game/) holds the same files unzipped.
3. **Start a new game.** The village is registered only then. River Village appears next to Forest Camp.

| In `game/` | What it is |
|---|---|
| `Data\Media.pack`, `Media.pack`, `Data\Media\mk_village` | the level: geometry, light, ground blend |
| `Data\WorldINI\Sectors` | the world-map square, entry points and named spots |
| `Data\ActorsINI\MkElder.ini` | Old Tomas, adapted from one of the game's character files |
| `Data\HARDLIFE\Quests` | the game's HardLife quest module with this quest added, plus the fix for explosions going off away from the base |

To take it out, delete the level, sector and character files listed above, and restore your backup of
`Data\HARDLIFE\Quests` (or delete the five `HardLife.*` files and `questkit_installed.json` there if you had none).
A save made with the village installed refers to it, so keep your earlier saves.

## Or build it yourself

Two commands and a new game: see [PIPELINE.md](../../docs/PIPELINE.md). The script that was added is in
[`quest-additions.e1p.txt`](quest-additions.e1p.txt) to read.
