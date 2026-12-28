# Getting an agent to build a map

A coding agent (Claude Code or similar, run in this folder) can rough out a map from a description. You then play
it, say what is wrong, and finish it by hand. Read [KIT.md](KIT.md) for the layout keys and
[../AGENTS.md](../AGENTS.md) for the game's rules.

## The whole job, in order

| Step | Do | Read |
|---|---|---|
| 1 | Agree a plan picture with the owner: routes, cover, sight lines, size, battle map or town | below |
| 2 | Write the layout: copy `layouts/village.json` or `examples/story-town/ex_town.json`. Set `name` (contained in no other), `size`, `place`, `scatter`, `lamps`, `start`, `entries`, `game` | [KIT.md](KIT.md), [URBAN.md](URBAN.md) |
| 3 | Design pass | [AGENT-DESIGN.md](AGENT-DESIGN.md) |
| 4 | Offline checks, then show a plan or render | [AGENT-CHECKING.md](AGENT-CHECKING.md) |
| 5 | People, quests, fights | [AGENT-STORY.md](AGENT-STORY.md), [AGENT-SCRIPTS.md](AGENT-SCRIPTS.md) |
| 6 | With the game closed and backed up: install the map (`make_map.py`, or `urban_make_map.py` for a town of urban prefabs), then `quest.py --install` with every layout, then a new game | [PIPELINE.md](PIPELINE.md) |
| 7 | Test in the game in order; fix; repeat | [AGENT-CHECKING.md](AGENT-CHECKING.md) |
| 8 | Package | [AGENT-CHECKING.md](AGENT-CHECKING.md#packaging-for-other-players) |

Say which parts you have only checked offline. A build that compiles has not been played.

## What to tell it

A map is judged by how it plays, so describe the fight, not only the scenery:

- **Where the squad starts, and where it must get to.**
- **What stands in the way** (ravine, river, wall, open road) and **the two or three ways past it**, each with a
  cost: fast but exposed, covered but overlooked, narrow and easy to hold.
- **Who holds what:** where the enemy is, and any overlooking spot.
- **Cover:** what kind and how much, especially where the squad starts and at each crossing.
- **Sight lines:** mostly short to medium; name the one or two long ones you want.
- **Size** (96 m is small, 200 m is large) and **battle map or town**.

Ask for a plan picture first. Changing a drawing is much quicker than rebuilding a level.

## Sample prompts

**Start from an idea**

> Read AGENTS.md, docs/KIT.md and docs/AGENT-MAPS.md. Design a 200 m ambush map: a farm on both sides of a wide
> road. My squad starts in the south and must cross the road. Give me three ways across. Draw a top-down plan with
> cover and long sight lines marked, and wait for my changes before building.

**Build from the plan**

> Build the plan. Check that each way across works on its own, that no enemy position is unreachable and that the
> ground has no places where walkers float or sink. Do not install until I have seen a render.

**Work from a sketch or photo**

> The attached picture is a hand sketch of a map, north up. Brown is cliff, blue is water, squares are houses,
> the line is a road. The sheet is 150 m wide. Turn it into a layout, draw your reading of it as a plan so I can
> check it, then build.

An agent that can see images can read a sketch this way. The distances are its estimate, so give one known
measurement. There is no automatic height map import: a grey-scale picture cannot be loaded as terrain.

**Revise after playing**

> In mk_gorge, the gully is too hard to get through and there is no cover on the north end of the causeway.
> Widen the gully to 5 m and add two pieces of waist-high cover there. Keep everything else.

**Add things by hand**

> Add a truck across the road at x 0, z -20, and a stone wall 8 m long just north of it, running east-west.

## Adding assets yourself

Add an entry to `place` in the layout. `at` is `[x, z]` in metres from the middle (x east, z north); `yaw` is in
degrees, 0 facing north.

```json
{"asset": "stone_wall", "at": [4, -18], "yaw": 0, "options": {"length": 8}}
```

The plain assets (`kit/assets.py`): `shack house block_house longhouse stall watchtower well container plank_fence
tin_fence stone_wall sandbags ruin_wall ruin column logstack stump boulder rock_cluster pebbles jungle_tree palm
banana bush grass_tuft log crates stash_crate drums tyres pallets table woodpile washing campfire pickup truck`,
and for decks and halls `stairs catwalk catwalk_stairs perch hall warehouse rack crate_row barrier stack open_box
gantry ship forklift`. The town pieces are in [URBAN.md](URBAN.md) and [ASSETS-URBAN.md](ASSETS-URBAN.md).

The game's
own vehicles (`ural ural_tent ural_open willys ford uaz btr btr40 hilux hummer huey`) are read from your copy when
the map is built; prefer them to the kit's `pickup` and `truck`.

A contact sheet of the assets:

```
blender --background --factory-startup --python kit/preview.py -- <game> <texture cache folder> <out.png>
```

The sector editor moves fighters, entry and exit points and patrol routes, not scenery ([EDITOR.md](EDITOR.md)).
Reshaping geometry in Blender is described in the [README](../README.md); no level built that way has been loaded
in the game.

## Whole towns, and many maps

Town maps from street plans, parallel builds, the full rebuild and blanking a story town for sharing are in
[AGENT-TOWN.md](AGENT-TOWN.md). Splitting that work among subagents, with the prompts and the tools to install,
is in [AGENT-TEAM.md](AGENT-TEAM.md).
