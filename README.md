# mapkit: new maps for 7.62 Hard Life

Scripts that generate an original map, compile it with the compiler still inside the game, and put it on
the world map. The worked example is a close-quarters shanty town.

- **[AGENTS.md](AGENTS.md)**: the complete, step-by-step instructions (written for an AI agent, readable by anyone)
- [docs/FORMATS.md](docs/FORMATS.md): research notes on the file formats

Status: the town compiles, sits on the world map, and the squad can enter it and move around. Arriving at the
chosen entry point, leaving, and a releasable quest registration are not done. See section 1 of AGENTS.md.

You need your own copy of the game. No game files are included. The screenshots in `docs/images` show game
artwork, which belongs to its owners. Licence: GPL v3 (see LICENSE and NOTICES.md).

## Build a map from a layout file

`kit/` turns a short JSON description into a lit, walkable level with its own assets: see [docs/KIT.md](docs/KIT.md).

To give the map its town, a character, a quest and enemies, see [docs/PIPELINE.md](docs/PIPELINE.md).
