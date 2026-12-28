# Agent instructions: splitting the work among subagents

How the town maps and their art were made with Claude Code: one main session that owns the game folder, and
several subagents that each own part of the files. The prompts below are the ones used, with the project's own
story and names taken out.

## What you need installed

| Tool | For |
|---|---|
| Windows and your own copy of 7.62 Hard Life | everything; the level compiler is inside its program |
| [Claude Code](https://claude.com/claude-code) | the agents |
| Python 3, 64-bit (3.13 used), with `numpy` and `pillow` | the kit: `python -m pip install numpy pillow` |
| PowerShell 7 (`pwsh`) | the scripts in `scripts/` |
| Blender (5.x used) | light baking, and renders of props and characters |
| Git | the repository |
| [762-Quest-Editor](https://github.com/dbuffington3/762-Quest-Editor) and Petra's E1PQuestTool | characters, quests, battle map list |
| Microsoft Edge (optional) | turning the plan drawings into pictures |
| A screen-control tool for the agent (optional) | playing a map in the game |

See the [README](../README.md#what-you-need) for setting up the folders.

## How to split it

- **One main session** installs into the game, runs the level compiler, drives the game and commits. No subagent
  does any of those.
- **Each subagent owns named files** and edits nothing else. Two writers never share a file. An agent that needs a
  change elsewhere reports it.
- **They talk through notes files** (`notes/art.md`, `notes/assets.md`, `notes/layouts.md`): the texture agent
  writes its new texture names early, the others read them.
- **Each keeps a table as it goes**, so work survives an interruption.
- **Each looks at its own output** (renders, sheets) and judges it before reporting.
- **Ask for a short final report** (under 250 words): what changed, what is still weak, where to see it.
- Run a handful of agents at once, not dozens: each may start builds and renders of its own, and memory and
  processor are shared with yours.

## Put these lines in every prompt

```
Rules: never run the level compiler or HLA.exe, never write into the game folder, never commit or push,
download nothing. The user's own programs (their Blender window, their game) are theirs: do not drive or stop
them; run Blender headless. Temporary files go in <your scratch folder>.
Anything made from the game's files stays on this machine and out of the repository.
Report what you made, what you checked (with output), and what is untested.
```

## The prompts

Replace `<kit>`, `<game>`, `<world>` (your own folder outside the repository) and `<scratch>`.

### Textures and art direction

```
You are the art director and texture artist for custom town maps for 7.62 Hard Life. The map kit is <kit>;
town layouts are <world>\layouts. Read first: docs\ART-DIRECTION.md, URBAN.md, ASSETS-URBAN.md, STYLE.md,
LIGHTING.md and kit\urban_textures*.py.
The maps must look as if they belong with the game's own towns, each with its own flavour.
1. Study the shipped town maps: extract their textures from <game> (read only) into <world>\game-textures and
   compare palette, brightness, wear, texel density and repetition with ours.
2. Audit every texture and render of ours honestly: repetition, brightness, too clean, too dirty, alignment.
3. Fix them: shop signs with real lettering, pictures, colours and layout variety; graffiti and posters; stains,
   grime, patched plaster; tone variants. Textures are made by code in the kit; no game art.
You own only kit\urban_textures*.py, kit\urban_signs.py, kit\urban_graffiti.py and docs\ART-DIRECTION.md.
Write new texture names and their real sizes to <world>\notes\art.md early.
```

### Props, vehicles and street dressing

```
You build prefabs and props for custom town maps for 7.62 Hard Life. Read first: docs\URBAN.md,
ASSETS-URBAN.md, KIT.md, FORMATS.md and kit\urban_prefabs.py, urban_props*.py, assets.py, geom.py.
1. Render every prop close up (Blender headless, kit\urban_preview*.py) and judge it critically.
2. Fix vehicles: prefer the game's own models (kit\gamevehicles.py reads them from the user's install); give ours
   correct wheels and texture mapping.
3. Fix crate, box, barrel and container textures and scale.
4. Add alley and street dressing: dumpsters, bins, rubbish, air conditioners, pipes, meters, cables, awnings,
   pallets, carts, and a wall decal for graffiti, posters and stains.
Decals and small clutter must not block walking or make wall corners; stay under 65535 walking points.
You own kit\urban_prefabs.py, urban_props*.py, assets.py, geom.py, gamevehicles.py and docs\ASSETS-URBAN.md.
Run kit\urban_check.py on what you change.
```

### Landmarks

```
Build the landmarks each town needs to read as what it is (storage tanks, rail wagons, boats and jetties,
graves, pipe racks, stadium stands, lighthouse, watchtowers, prison wall, cranes, market hall, fort walls),
in new files kit\urban_props_landmarks.py. Cover heights must be real cover; climbable things need stairs.
Expose them to kit\urban_mockup.py through COVER and BUILDINGS tables and document that in the module
docstring early. Check each with kit\urban_check.py and kit\urban_check_props.py, render a preview sheet
headless and fix what looks wrong. Names in the kit stay generic.
```

### Layouts

```
You are the map designer for custom town maps for 7.62 Hard Life. Read first: docs\AGENT-TOWN.md,
AGENT-DESIGN.md, AGENT-CHECKING.md, URBAN.md.
1. Run kit\urban_check.py --layout on every layout in <world>\layouts and fix until it passes.
2. Run kit\build.py (offline geometry only) on each; record walking points and build time.
3. Judge each design: its own flavour, sensible cover, believable streets and alleys. Improve the weak ones.
You own only <world>\layouts. Report code bugs, do not fix them. Keep <world>\notes\layouts.md as a table:
map, check, build, walking points, what is still wrong.
```

To build many new maps, give each agent a range of numbers (say 2 to 22, and 23 to 44) and the plans for them.

### Clothing and faces

```
Get variety into NPC clothing and faces. Read docs\CHARACTERS.md, FORMATS.md, AGENT-SCRIPTS.md.
1. Catalogue how the game picks body, head and textures, and use the variety it already ships first.
2. Prove offline (Blender headless) that new texture variants can sit beside the originals.
3. Write tools that regenerate the variants from the user's own install. Game-derived images never go in the
   repository. Faces must look natural.
You own kit\characters*.py, docs\CHARACTERS.md and <world>\characters.
```
