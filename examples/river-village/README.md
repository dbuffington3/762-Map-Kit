# River Village

A new sector for 7.62 Hard Life with its own character and quest, made with this kit from
[`layouts/village.json`](../../layouts/village.json). The buildings and layout are new; the textures are the ones
the game already ships.

![Arriving at night](../../docs/images/village-night.jpg)

## In the game

It sits on the world map next to Forest Camp.

![World map](../../docs/images/village-world-map.jpg)

## The quest: Trouble in River Village

1. Old Tomas, the village elder, says armed men came down from the hills.
2. Accept, and three bandits arrive at the north end of the road.
3. Kill them and report back.
4. He pays 1500, and the journal records each step.

## Play it without building anything

**The packaged files are behind the current kit.** The zip was built before later changes to the layout and the
level builder, including the fix for the camera not jumping to a character or a noise. For the current village,
build it yourself (below). Extracting the zip into another copy of the game has not been tried.

You need your own copy of 7.62 Hard Life. The files were made on version RU_1.11, build 285.

1. **Back up** `Data\HARDLIFE\Quests` if it exists: you will overwrite it, including any quest fixes you installed.
2. Download [`river-village.zip`](river-village.zip) and extract it into the game's folder (the one with `HLA.exe`,
   usually `C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life`). The folders inside already match; let
   Windows merge them and replace files if it asks. [`game/`](game/) holds the same files unzipped.
3. **Start a new game.** The village is registered only then.

| In `game/` | What it is |
|---|---|
| `Data\Media.pack`, `Media.pack`, `Data\Media\mk_village` | the level: geometry, light, ground blend |
| `Data\WorldINI\Sectors` | the world-map square, entry points and named spots |
| `Data\ActorsINI\MkElder.ini` | Old Tomas, adapted from one of the game's character files |
| `Data\HARDLIFE\Quests` | the game's HardLife quest module with this quest added, plus a fix for explosions going off away from the base |

To take it out, delete the level, sector and character files listed above, and restore your backup of
`Data\HARDLIFE\Quests` (or delete the five `HardLife.*` files there if you had none). A save made with the village
installed refers to it, so keep your earlier saves.

## Build it yourself

Two commands and a new game: see [PIPELINE.md](../../docs/PIPELINE.md). The script that the packaged files add is in
[`quest-additions.e1p.txt`](quest-additions.e1p.txt) to read.
