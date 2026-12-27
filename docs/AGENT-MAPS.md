# Getting an agent to build a map

A coding agent (Claude Code or similar, run in this folder) can rough out a map from a description. You then play
it, say what is wrong, and finish it by hand. Read [KIT.md](KIT.md) for the layout keys and
[../AGENTS.md](../AGENTS.md) for the game's rules.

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
measurement. There is **no automatic height map import**: a grey-scale picture cannot yet be loaded as terrain.

**Revise after playing**

> In mk_ravine, the gully is too hard to get through and there is no cover on the north end of the causeway.
> Widen the gully to 5 m and add two pieces of waist-high cover there. Keep everything else.

**Add things by hand**

> Add a truck across the road at x 0, z -20, and a stone wall 8 m long just north of it, running east-west.

## Adding assets yourself

Add an entry to `place` in the layout. `at` is `[x, z]` in metres from the middle (x east, z north); `yaw` is in
degrees, 0 facing north.

```json
{"asset": "stone_wall", "at": [4, -18], "yaw": 0, "options": {"length": 8}}
```

The assets: `shack house block_house longhouse stall watchtower well container plank_fence tin_fence stone_wall
sandbags ruin_wall ruin column logstack stump boulder rock_cluster pebbles jungle_tree palm banana bush grass_tuft
log crates drums tyres pallets table woodpile washing campfire pickup truck`.

The game's own vehicles, read from your copy when the map is built: `ural ural_tent ural_open willys ford uaz btr
btr40 hilux hummer huey`.  Prefer these to the kit's `pickup` and `truck`.

`python kit/preview.py` draws a sheet of the kit's assets. Then rebuild with `make_map.py --install`.

The sector editor moves fighters, entry and exit points and patrol routes, not scenery ([EDITOR.md](EDITOR.md)).
Reshaping geometry in Blender is described in the [README](../README.md); no level built that way has been loaded
in the game.

## Not done yet

- Cover is not yet graded. Each piece should be either full (hides a standing man) or half (crouch and fire over
  it), with a footprint tight enough to stand against it. Heights today vary and none has been tested in a fight.
- Height map or picture import as terrain.
- Dragging scenery around in the browser editor.
