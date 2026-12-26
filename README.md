# mapkit: new maps for 7.62 Hard Life

Scripts that generate an original map, compile it with the compiler still inside the game, and put it on
the world map. The worked examples are a jungle village with its own quest and an earlier shanty town.

- **[AGENTS.md](AGENTS.md)**: the complete, step-by-step instructions (written for an AI agent, readable by anyone)
- [docs/FORMATS.md](docs/FORMATS.md): research notes on the file formats

Status: a new town with its own character and quest has been played from arrival to reward in a new game. A new
battle map, and loading older saves with the added quest script, have not been tried.

You need your own copy of the game; nothing here runs without it. The one exception to "no game files" is the
ready-made village in `examples/river-village/game`, which includes the quest module and a character file built
on the game's own. The screenshots in `docs/images` show game
artwork, which belongs to its owners. Licence: GPL v3 (see LICENSE and NOTICES.md).

## See it in the game

![River Village at night](docs/images/village-night.jpg)

[River Village](examples/river-village/README.md): a new sector with its own character and quest, built with this kit.

## Edit a map's positions

    python kit/editor.py --game "<game>"

Drag enemy positions, entry points and patrol routes on a top-down map, for the game's sectors too:
[docs/EDITOR.md](docs/EDITOR.md).

## Build a map from a layout file

`kit/` turns a short JSON description into a lit, walkable level with its own assets: see [docs/KIT.md](docs/KIT.md).

To give the map its town, a character, a quest and enemies, see [docs/PIPELINE.md](docs/PIPELINE.md).
