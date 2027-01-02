# Agent instructions: splitting the work among subagents

One main session owns the game folder; several subagents each own part of the files. Suited to large jobs such as
many town maps and their art.

## What you need installed

| Tool | For |
|---|---|
| Windows and your own copy of 7.62 Hard Life | everything; the level compiler is inside its program |
| [Claude Code](https://claude.com/claude-code) | the agents |
| Python 3, 64-bit, with `numpy` and `pillow` | the kit: `python -m pip install numpy pillow` |
| PowerShell 7 (`pwsh`) | the level compiler and viewer scripts |
| Blender | light baking, and renders of props and characters |
| Git | the repository |
| [762-Quest-Editor](https://github.com/dbuffington3/762-Quest-Editor) and Petra's E1PQuestTool | characters, quests, battle map list |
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
4. Add alley and street dressing where it is missing.
Decals and small clutter must not block walking or make wall corners; stay under 65535 walking points.
You own kit\urban_prefabs.py, urban_props*.py, assets.py, geom.py, gamevehicles.py and docs\ASSETS-URBAN.md.
Run kit\urban_check.py and kit\urban_check_props.py on what you change.
```

### Landmarks

```
Build the landmarks each town needs to read as what it is (storage tanks, rail wagons, boats and jetties,
graves, pipe racks, stadium stands, lighthouse, watchtowers, prison wall, cranes, market hall, fort walls),
in kit\urban_props_landmarks.py. Cover heights must be real cover; climbable things need stairs.
Expose them to kit\urban_mockup.py through the COVER and BUILDINGS tables described in the module
docstring. Check each with kit\urban_check.py and kit\urban_check_props.py, render a preview sheet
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

To build many new maps, give each agent a range of the plans.

### Clothing and faces

```
Get variety into NPC clothing and faces. Read docs\CHARACTERS.md, FORMATS.md, AGENT-SCRIPTS.md.
1. Catalogue how the game picks body, head and textures, and use the variety it already ships first.
2. Prove offline (Blender headless) that new texture variants can sit beside the originals.
3. Write tools that regenerate the variants from the user's own install. Game-derived images never go in the
   repository. Faces must look natural.
You own kit\characters*.py, docs\CHARACTERS.md and <world>\characters.
```

## Speed: always ask whether this can run side by side

Standing rule: before starting any long job, ask what in it can run at the same time, and do that.

**What actually needs what**

| Step | The game on screen | HLA.exe | Files in the game folder |
|---|---|---|---|
| Geometry, textures, lighting, Blender bake, pack, renders | no | no | no (reads game data at most) |
| Level compile (`HLA.exe -levelbuild`) | no | yes, minimized | reads; writes logs into `<game>/Log` |
| Quest script build | no | no | no |
| Install (maps, sectors, quest script, townspeople) | must be closed | no | writes |
| Testing what it looks and plays like | yes | yes | reads |

**Already side by side:** `build_all.py --jobs N` builds and lights many maps at once. Several `build_all.py` runs
with different `--work` folders can run together, as long as no map is in two of them. Research, model work,
renders and checks run in helper agents while builds run. Two builds of the same map, or two steps writing the
same shared file (quest script, townspeople), must not overlap: run the shared steps once, after all builds.

**The level compiler: use spare copies.** Set `MAPKIT_COMPILERS` to a folder of spare game copies, one
sub-folder each with the exe renamed `mkc<n>.exe` (here `D:/HL-compile/copies`, five of them), and `build_all.py`
compiles on all of them at once. Without it the kit compiles one map at a time in the game folder. A copy compiles
while other compiles run, and needs neither the real game folder nor the
game closed. What such a copy needs (found by removing files and recompiling, about 230 MB): the renamed exe, its DLLs and MemoryStability.asi, settings.xml and the small config files, `Data/HardLife.zip`, `Data/lang.en.zip` and the `ground_*` and `plant_*` textures in `Data/Media`. A missing piece can raise an error box or open E6Config.

**Other things that save time**
- Use the `[TEST] Map menu` item to jump between maps instead of starting new games.
- Take small screenshots and chain several actions between them.
- Install while the game is closed in one batch, not once per fix.
- Give each build a fresh `--work` folder; maps whose log ends in `done` are skipped, which restarts a stopped run.
- The graphics card is shared: queue heavy ComfyUI model jobs one at a time.

## Which model does what

The aim: instructions good enough that the worker follows them and gets it right every time.

| Model | Role | How much | Does |
|---|---|---|---|
| Fable | manager, director | very little | asks whether the others are doing all they can; reviews and designs, never edits; large story and world building |
| Opus | supervisor | a little | writes and rewrites the instructions; makes the work faster; may write or fix script code; spot checks; quest dialogue and story gaps |
| Sonnet | worker | most of the work | builds and fixes maps, runs the checks, renders |

When the worker gets something wrong, the supervisor fixes the **instructions** (and adds a check), not just the map.

**Anything new** goes to Sonnet first for a quick check.  Opus then looks deeper, and either does the hard part itself
or writes instructions that go back to Sonnet to carry out.
